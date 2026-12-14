"""一项生成任务的监督微调：给定案情摘要，生成表示裁判方向的 A/B/C。
构建离线数据时仅缓存冻结层的前向值。训练、留出比较与部署均使用同一个分词器。
"""
import argparse,json,random,time,hashlib
from pathlib import Path
from train import read
from fields import DIRECTIONS
import numpy as np
import torch
from qwen_direction import (NAME,REV,BASE,ALPHA,RANK,BLEND,ids,SUFFIX,digest,forward,
                            logits,verify,PREFIX,tokenizer)

def cache_features(records,save):
    verify()
    prompts=[digest(x) for x,_ in records]
    distinct=sorted(set(prompts),key=lambda p:(len(ids(p+SUFFIX)),p))
    to_id={v:i for i,v in enumerate(distinct)}
    assert all(ids(PREFIX+s+SUFFIX)==ids(PREFIX)+ids(s+SUFFIX) for s in distinct)
    print('案例与不同摘要数量',len(records),len(distinct),flush=True)
    start=time.perf_counter()
    def log(i):
        print('冻结层前向计算',i,'/ 24',round(time.perf_counter()-start,1),'秒',flush=True)
    vals=forward(distinct,progress=log)
    idx=[to_id[p] for p in prompts]
    targets=[DIRECTIONS.index(y['direction']) for x,y in records]
    np.savez(save,**{k:a.numpy() for k,a in zip(('res','hidden','norm','head'),vals)},
             idx=np.array(idx),targets=np.array(targets),revision=np.array(REV))
    print('已写入本地缓存',save,flush=True)

def fit(tensors,idx,targets,indices,epochs=9):
    from torch.nn import functional as F
    torch.manual_seed(70050)
    a=torch.nn.Parameter(torch.empty(RANK,4864))
    b=torch.nn.Parameter(torch.zeros(896,RANK))
    torch.nn.init.kaiming_uniform_(a,a=5**.5)
    opt=torch.optim.AdamW([a,b],lr=.0016,weight_decay=.01)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,epochs,eta_min=.00015)
    res,h,norm,head=tensors
    def predict(ids):
        select=idx[ids]
        return logits(res[select],h[select],norm,head,a,b)
    history=[]
    for epoch in range(epochs):
        losses=[]
        for group in indices[torch.randperm(len(indices))].split(64):
            opt.zero_grad(set_to_none=True)
            # 受限词表的下一 token 交叉熵。仅更新 LoRA 矩阵，未添加新分类头。
            loss=F.cross_entropy(predict(group),targets[group],label_smoothing=.025)
            loss.backward()
            torch.nn.utils.clip_grad_norm_([a,b],1.)
            opt.step()
            losses.append(float(loss.detach())*len(group))
        history.append(round(sum(losses)/len(indices),5))
        schedule.step()
    assert torch.isfinite(a).all() and torch.isfinite(b).all() and torch.count_nonzero(b)>0
    print('样本量及训练损失',len(indices),history,flush=True)
    return a.detach(),b.detach(),history

def evaluate(records,train_ids,test_ids,probs,base,output):
    import tempfile
    from model import build,Engine
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder=Path(tmp)
        build([records[int(i)] for i in train_ids],folder)
        baseline=Engine(folder)
        n=0
        summary=dict(complete=0,cause=0,base_qwen=0,tuned_qwen=0,retrieval=0,combined=0,
                     changed=0,law_f1=0.)
        for ii in test_ids:
            i=int(ii)
            x,label=records[i]
            raw=baseline.predict(x)
            pred=baseline.predict(x,validation_probs=probs[i])
            assert len(pred)==4 and all(pred.values())
            summary['complete']+=1
            summary['cause']+=int(pred['cause']==label['topic'])
            summary['retrieval']+=int(raw['direction']==label['direction'])
            summary['base_qwen']+=int(DIRECTIONS[base[i].argmax()]==label['direction'])
            summary['tuned_qwen']+=int(DIRECTIONS[probs[i].argmax()]==label['direction'])
            summary['combined']+=int(pred['direction']==label['direction'])
            summary['changed']+=int(pred['direction']!=raw['direction'])
            summary['law_f1']+=2*len(set(label['laws'])&set(pred['laws']))/(len(label['laws'])+len(pred['laws']))
            n+=1
        summary['law_f1']=round(summary['law_f1']/n,5)
        summary['size']=n
        return summary

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--cache',type=Path,default=BASE.parent/'qcache.npz')
    parser.add_argument('--cache-only',action='store_true')
    parser.add_argument('--reuse-cache',action='store_true')
    args=parser.parse_args()
    torch.set_num_threads(6)
    records=read(args.source)
    if not args.reuse_cache:
        cache_features(records,args.cache)
    if args.cache_only:
        return
    torch.set_num_threads(3)
    args.output.mkdir(parents=True,exist_ok=True)
    with np.load(args.cache,allow_pickle=False) as cache:
        assert cache['revision'].item()==REV
        tensors=tuple(torch.from_numpy(cache[k]) for k in ('res','hidden','norm','head'))
        idx,targets=(torch.from_numpy(cache[k]).long() for k in ('idx','targets'))
        assert [DIRECTIONS[int(i)] for i in targets]==[y['direction'] for x,y in records]
        prompts=[digest(x) for x,y in records]
        ordered=sorted(set(prompts),key=lambda p:(len(ids(p+SUFFIX)),p))
        assert [ordered[int(i)] for i in idx]==prompts
    test=set(random.Random(70050).sample(range(len(records)),352))
    train_ids=torch.tensor([i for i in range(len(records)) if i not in test])
    test_ids=torch.tensor(sorted(test))
    a,b,val_history=fit(tensors,idx,targets,train_ids)
    base=logits(*tensors)[idx].softmax(-1).numpy()
    tuned=logits(*tensors,a,b)[idx].softmax(-1).numpy()
    stats=evaluate(records,train_ids,test_ids,tuned,base,args.output)
    print('验证集',stats,flush=True)
    a,b,history=fit(tensors,idx,targets,torch.arange(len(records)))
    np.savez(args.output/'qwen_lora.npz',A=a.numpy(),B=b.numpy(),revision=REV,classes=DIRECTIONS)
    report=dict(model=NAME,revision=REV,target='model.layers.23.mlp.down_proj',rank=RANK,alpha=ALPHA,
                trainable=a.numel()+b.numel(),frozen_embedding=True,epochs=len(history),samples=len(records),
                prompt_count=len(ordered),weight=BLEND,seed=70050,validation=stats,
                validation_training_loss=val_history,final_training_loss=history)
    (args.output/'qwen_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('LoRA 权重已保存',flush=True)

if __name__=='__main__':
    main()
