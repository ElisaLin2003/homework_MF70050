"""训练、评估与产物校验。可通过 --validate 先留出 352 份文书检验。"""
import argparse, json, random, tempfile, time, gc
from collections import Counter
from pathlib import Path
from model import Engine,row,build
from fields import TOPICS, DIRECTIONS
def read(path):
    with path.open(encoding='utf-8-sig') as file:
        data=[json.loads(s) for s in file if s.strip()]
    if len(data)!=3520 or len(set(r['id'] for r in data))!=3520 or len(set(r['text'] for r in data))!=3520:
        raise ValueError('请核实数据文件，需有 3520 份不同的判决书')
    return [row(r['text']) for r in data]

def evaluate(records,folder):
    test=set(random.Random(70050).sample(range(len(records)),352))
    build([r for i,r in enumerate(records) if i not in test],folder)
    model=Engine(folder)
    result=Counter()
    tests=[]
    for i in sorted(test):
        x,y=records[i]
        start=time.perf_counter()
        p=model.predict(x)
        seconds=time.perf_counter()-start
        assert set(p)=={'cause','direction','laws','verdict'} and all(p.values())
        assert p['direction'] in DIRECTIONS and p['cause'] in TOPICS
        result['complete']+=1
        result['cause']+=int(p['cause']==y['topic'])
        result['direction']+=int(p['direction']==y['direction'])
        result['law_f1']+=2*len(set(p['laws'])&set(y['laws']))/(len(p['laws'])+len(y['laws']))
        result['ms_max']=max(result['ms_max'],seconds*1000)
        tests.append((x,y,p))
    return dict(result,law_f1=round(result['law_f1']/len(test),4),ms_max=round(result['ms_max'],2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--validate',action='store_true')
    args=p.parse_args()
    start=time.perf_counter()
    records=read(args.source)
    report={'count':len(records),'groups':Counter(y['topic'] for _,y in records),
            'laws_extracted':sum(bool(y['laws']) for _,y in records)}
    args.folder.mkdir(parents=True,exist_ok=True)
    print(report,flush=True)
    if args.validate:
        with tempfile.TemporaryDirectory(dir=args.folder.parent) as temp:
            report['validation']=evaluate(records,Path(temp))
        print(report['validation'],flush=True)
        gc.collect()
    build(records,args.folder)
    report['build_seconds']=round(time.perf_counter()-start,1)
    (args.folder/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('模型已就绪',report['build_seconds'],flush=True)
if __name__=='__main__':
    main()
