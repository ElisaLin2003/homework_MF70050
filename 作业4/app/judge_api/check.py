"""使用虚构案情检查服务；不上传数据集，不打印 Key。"""
import http.client, json, os, re, ssl, sys, time
from urllib.parse import urlsplit
from control import LOCAL,key,status
from fields import DIRECTIONS
CASES=[
    ('民间借贷纠纷','判令被告偿还原告借款本金80000元及利息。事实和理由：原告向被告转账80000元，被告出具借条，约定借期一年。经审理查明，借款到期后，被告尚未归还。'),
    ('买卖合同纠纷','判令被告支付货款32000元。被告答辩称对金额无异议。原告提交了送货单和结算清单。'),
    ('物业服务合同纠纷','请求判令被告向原告支付物业服务费3000元，违约金1000元。事实和理由：被告拖欠两年物业费。被告辩称服务不到位，违约金过高。'),
    ('离婚纠纷','判令原、被告离婚。事实与理由：双方登记结婚后常发生争执。被告辩称不同意离婚，夫妻感情未破裂，双方有和好可能。'),
    ('劳动争议','判令被告支付拖欠的工资5000元。事实和理由：双方签订了劳动合同，被告认可考勤及工资表。'),
    ('机动车交通事故责任纠纷','被告赔偿原告医疗费、护理费等各项损失共计26000元。事实和理由：两车发生碰撞，交警认定被告负全部责任。'),
    ('提供劳务者受害责任纠纷','被告赔偿原告各项损失共计60000元。事实与理由：原告受雇为被告工作时摔伤，现已出院。'),
    ('金融借款合同纠纷','判令被告归还贷款本金200000元及利息、罚息。事实和理由：借款合同约定按月还息。被告未到庭，亦未提交答辩意见。'),
    ('民间借贷纠纷','判令被告偿还借款本金3万元。事实和理由：被告向原告借款3万元。借条和银行流水均经双方确认。'),
    ('买卖合同纠纷','判令被告支付货款12800.50元。事实和理由：被告购买原告材料，签收后一直未支付货款。被告未到庭。'),
]
def check(url,proxy=None,verbose=False):
    endpoint=urlsplit(url)
    def connect():
        if url==LOCAL:
            return http.client.HTTPConnection(endpoint.hostname,endpoint.port,timeout=10)
        if proxy:
            p=urlsplit(proxy)
            conn=http.client.HTTPSConnection(p.hostname,p.port,timeout=22)
            conn.set_tunnel(endpoint.hostname,443)
            return conn
        return http.client.HTTPSConnection(endpoint.hostname,timeout=22)
    con=connect()
    token=key()
    def request(path,code,body=None,bearer=None):
        headers={'Content-Type':'application/json'}
        if bearer:
            headers['Authorization']='Bearer '+bearer
        start=time.perf_counter()
        con.request('POST' if body is not None else 'GET',path,body,headers)
        res=con.getresponse()
        data=res.read()
        elapsed=time.perf_counter()-start
        assert res.status==code,(path,res.status,code)
        if code==200:
            return json.loads(data),elapsed
        return code
    assert request('/health',200)[0]=={'ok':True}
    print('health=200', 'missing=',request('/judge',401,b'{}'), 'wrong=',request('/judge',401,b'{}','invalid'),
          'invalid_body=',request('/judge',400,b'{}',token),'root=',request('/',404),flush=True)
    times=[]
    for i,(cause,claim) in enumerate(CASES,1):
        case=f'某市人民法院 民事判决书 （2020）模拟民初{i}号 原告：甲某。被告：乙某。原告甲某与被告乙某{cause}一案，本院依法审理。原告向本院提出诉讼请求：{claim}'
        data,elapsed=request('/judge',200,json.dumps({'case_text':case},ensure_ascii=False).encode(),token)
        assert set(data)=={'cause','laws','direction','verdict'} and all(data.values())
        assert data['cause']==cause and data['direction'] in DIRECTIONS
        assert isinstance(data['laws'],list) and all(re.fullmatch(r'《[^《》]+》第[零一二三四五六七八九十百千万〇\d]+条(?:之[一二三四五六七八九十\d]+)?',k) for k in data['laws'])
        assert isinstance(data['verdict'],str) and elapsed<120
        print(i,cause,data['direction'],len(data['laws']),f'{elapsed:.3f}s',data['verdict'] if verbose else '',flush=True)
        times.append(elapsed)
    print(f'{len(times)} cases passed. max={max(times):.3f}s, mean={sum(times)/len(times):.3f}s')
    con.close()

if __name__=='__main__':
    local='--local' in sys.argv
    check(LOCAL if local else status()['url'],None if local else os.environ.get('CHECK_PROXY'),'--verbose' in sys.argv)
