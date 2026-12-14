"""仅开放 GET /health 和带 Bearer 凭据的 POST /judge。无静态目录或请求日志。"""
import asyncio, hmac, json

LIMIT=1024*1024
class API:
    def __init__(self,engine,token):
        self.engine=engine
        self.token=token.encode('ascii')
        self.slots=asyncio.Semaphore(2)

    async def __call__(self,scope,receive,send):
        async def respond(code,obj):
            body=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode('utf-8')
            headers=[(b'content-type',b'application/json; charset=utf-8'),(b'cache-control',b'no-store'),
                     (b'content-length',str(len(body)).encode())]
            if code==401:
                headers.append((b'www-authenticate',b'Bearer'))
            await send(dict(type='http.response.start',status=code,headers=headers))
            await send(dict(type='http.response.body', body=body))
        if scope['type']!='http':
            return
        path=scope['path']
        if path=='/health' and scope['method']=='GET':
            return await respond(200,{'ok':True})
        if path!='/judge' or scope['method']!='POST':
            return await respond(404,{'error':'not_found'})
        auth=[v for k,v in scope['headers'] if k.lower()==b'authorization']
        parts=auth[0].split() if len(auth)==1 else []
        if len(parts)!=2 or parts[0].lower()!=b'bearer' or not hmac.compare_digest(parts[1],self.token):
            return await respond(401,{'error':'unauthorized'})
        body=bytearray()
        try:
            while True:
                data=await asyncio.wait_for(receive(),timeout=15)
                if data['type']=='http.disconnect':
                    return
                body.extend(data.get('body',b''))
                if len(body)>LIMIT:
                    return await respond(413,{'error':'too_large'})
                if not data.get('more_body'):
                    break
            obj=json.loads(body)
            x=obj.get('case_text') if isinstance(obj,dict) else None
            if not isinstance(x,str) or not x.strip():
                raise ValueError()
            x.encode('utf-8')
        except (ValueError,RecursionError):
            return await respond(400,{'error':'invalid_case_text'})
        except asyncio.TimeoutError:
            return await respond(408,{'error':'timeout'})
        async with self.slots:
            result=await asyncio.to_thread(self.engine.predict,x)
        await respond(200,result)
