"""仅在用户双击时运行。验证公网接口后复制当前三行，不自动提交。"""
import http.client
import time
import urllib.request
from urllib.parse import urlsplit
import control
from check import check

def ready():
    print('正在启动服务。如已有作业隧道，将保留原地址。')
    control.start('http2')
    deadline=time.monotonic()+180
    proxy=urllib.request.getproxies().get('https','')
    endpoint=urlsplit(proxy)
    # 部分 Windows 网络把系统 HTTPS 代理显示成 https://127.0.0.1:端口，
    # 实际使用本地 HTTP CONNECT。仅对本机代理做此项回退。
    local_proxy=None
    if endpoint.hostname in ('127.0.0.1','localhost') and endpoint.port:
        local_proxy='http://127.0.0.1:'+str(endpoint.port)
    while time.monotonic()<deadline:
        if not control.STATE.exists():
            raise RuntimeError('服务已退出。请检查 work/service.log 和 work/tunnel.log。')
        url=control.status().get('url')
        if url:
            for proxy in ([None,local_proxy] if local_proxy else [None]):
                try:
                    print('正在验证公网健康检查、鉴权与 10 个虚构案例。')
                    check(url,proxy)
                except (OSError,ValueError,AssertionError,http.client.HTTPException) as e:
                    print('网络或响应暂未通过检查。',type(e).__name__)
                    continue
                if control.status().get('url')!=url:
                    break
                print('公网测试通过。请将三行内容粘贴到 eLearning 并提交。')
                control.copy()
                return
        print('等待隧道就绪，将复用同一地址重试。')
        time.sleep(7)
    raise RuntimeError('公网测试未通过，未复制内容。请检查网络后重新双击启动脚本。若放弃本次提交，请双击关闭脚本。')

if __name__=='__main__':
    try:
        ready()
    except Exception as error:
        print('未完成。',str(error))
        raise SystemExit(1)
