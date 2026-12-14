"""Windows 本机进程管理。凭据用当前 Windows 账户的 DPAPI 加密保存。"""
import ctypes as ct
from ctypes import wintypes as wt
import json, os, re, secrets, subprocess, sys, threading, time, urllib.request
from pathlib import Path

HERE=Path(__file__).resolve().parent
RUNTIME=HERE.parents[1]/'work'
STATE=RUNTIME/'status.json'
STOP=RUNTIME/'stop.flag'
LOG=RUNTIME/'tunnel.log'
PORT=18084
LOCAL='http://127.0.0.1:'+str(PORT)
HOW='从3,520份判决书提取案由、法条和裁判结果，用案情摘要与方向标签对Qwen2.5-0.5B-Instruct做LoRA微调，结合同类案检索和核岭回归预测方向与法条，再按新案诉请生成主文。'

class Blob(ct.Structure):
    _fields_=[('size',wt.DWORD),('ptr',ct.POINTER(ct.c_ubyte))]

def protect(raw,encrypt=True):
    src=Blob(len(raw),ct.cast(ct.c_char_p(raw),ct.POINTER(ct.c_ubyte)))
    dst=Blob()
    fn=ct.windll.crypt32.CryptProtectData if encrypt else ct.windll.crypt32.CryptUnprotectData
    if not fn(ct.byref(src),None,None,None,None,1,ct.byref(dst)):
        raise ct.WinError()
    try:
        return ct.string_at(dst.ptr,dst.size)
    finally:
        ct.windll.kernel32.LocalFree(dst.ptr)

def status():
    return json.loads(STATE.read_text(encoding='ascii'))

def key():
    return protect(bytes.fromhex(status()['protected']),False).decode('ascii')

def save(data):
    tmp=STATE.with_suffix('.tmp')
    tmp.write_text(json.dumps(data),encoding='ascii')
    tmp.replace(STATE)

def health():
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(LOCAL+'/health',timeout=2) as r:
            return r.status==200 and json.load(r)=={'ok':True}
    except Exception:
        return False

def run(protocol):
    import uvicorn
    from model import Engine
    from service import API
    model=Engine(RUNTIME/'model')
    assert len(model.topics)==3520
    if model.qwen is None:
        raise RuntimeError('缺少方向微调权重，请检查 work/model/qwen_lora.npz')
    from qwen_direction import digest
    test=model.qwen.probabilities(digest('买卖合同纠纷。原告请求支付货款。被告未到庭。'))
    if not (len(test)==3 and abs(float(test.sum())-1)<.0001):
        raise RuntimeError('模型预热失败')
    token=secrets.token_urlsafe(24)
    app=API(model,token)
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=PORT,ws='none',
        access_log=False,proxy_headers=False,server_header=False,lifespan='off',
        log_level='warning',timeout_keep_alive=5,timeout_graceful_shutdown=8,limit_concurrency=48))
    done=threading.Event()
    def supervise():
        p=None
        try:
            while not server.started:
                if done.wait(.1):
                    return
            STOP.unlink(missing_ok=True)
            data=dict(pid=os.getpid(),run_id=os.environ.get('JUDGE_RUN_ID'),local=LOCAL,
                      protected=protect(token.encode('ascii')).hex())
            save(data)
            if protocol!='local':
                args=[str(RUNTIME/'tunnel.exe'),'tunnel','--no-autoupdate','--url',LOCAL,
                      '--metrics','127.0.0.1:0','--protocol',protocol]
                with LOG.open('wb') as f:
                    p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW,cwd=RUNTIME)
                data['tunnel_pid']=p.pid
                save(data)
            while not done.wait(.4):
                if STOP.exists():
                    break
                if p is None:
                    continue
                if p.poll() is not None:
                    print('Cloudflare 进程已退出，请检查 work/tunnel.log',flush=True)
                    break
                if 'url' not in data:
                    msg=LOG.read_text(encoding='utf-8',errors='ignore')
                    match=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com\b',msg)
                    if match:
                        data['url']=match[0]
                        save(data)
        finally:
            if p and p.poll() is None:
                p.terminate()
                p.wait(timeout=8)
            server.should_exit=True
    t=threading.Thread(target=supervise)
    t.start()
    try:
        # 仅在服务运行期间请求系统免于自动睡眠，仍允许屏幕关闭。
        ct.windll.kernel32.SetThreadExecutionState(0x80000001)
        server.run()
    finally:
        done.set()
        t.join(timeout=10)
        ct.windll.kernel32.SetThreadExecutionState(0x80000000)
        if STATE.exists() and status()['pid']==os.getpid():
            STATE.unlink(missing_ok=True)
            STOP.unlink(missing_ok=True)

def start(protocol):
    if health():
        print('本地服务正在运行，已保留原服务。')
        if STATE.exists():
            print(status().get('url','等待隧道连接'))
        return
    run_id=secrets.token_hex(8)
    with (RUNTIME/'service.log').open('wb') as log:
        cmd=[sys.executable,'-B','-u',str(HERE/'control.py'),'host',protocol]
        p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
            creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP,cwd=RUNTIME,
            env={**os.environ,'JUDGE_RUN_ID':run_id})
    for _ in range(90):
        time.sleep(.5)
        if p.poll() is not None:
            raise RuntimeError('启动失败，请检查 work/service.log 和 work/tunnel.log')
        if STATE.exists():
            s=status()
            if s.get('run_id')==run_id and ('url' in s or protocol=='local') and health():
                print(s.get('url',LOCAL))
                return
    print('隧道尚未就绪，请检查 work/tunnel.log')

def stop():
    if STATE.exists():
        STOP.touch()
        for _ in range(30):
            time.sleep(.4)
            if not STATE.exists():
                print('已关闭本次作业的隧道和 API。')
                return
        print('等待关闭超时，请检查 work/service.log。')
    else:
        print('没有正在运行的作业服务。')

def submission():
    if not STATE.exists() or not health():
        raise RuntimeError('请先启动判案服务')
    url=status().get('url')
    if not url:
        raise RuntimeError('隧道仍未就绪，请稍后重试')
    return f'API 地址：{url}\r\nKey：{key()}\r\n方法：{HOW}'

def copy():
    import tkinter as tk
    from tkinter import messagebox
    window=tk.Tk()
    window.withdraw()
    try:
        payload=submission()
        window.clipboard_clear()
        window.clipboard_append(payload)
        window.update()
        messagebox.showinfo('作业 4','已将地址、Key 和方法三行复制到剪贴板。\n请直接粘贴到课程提交框，看到测试评论后再关闭服务。')
    except Exception as err:
        messagebox.showerror('作业 4',str(err))
    finally:
        window.destroy()

if __name__=='__main__':
    action=sys.argv[1] if len(sys.argv)>1 else 'status'
    protocol=sys.argv[2] if len(sys.argv)>2 else 'http2'
    if action=='host':
        run(protocol)
    elif action=='start':
        start(protocol)
    elif action=='stop':
        stop()
    elif action=='copy':
        copy()
    else:
        print('local',health(),'public',status().get('url') if STATE.exists() else None)
