"""分案由的核岭回归。特征仅来自「本院认为」之前，同案由训练并检索。"""
import os
for lib in ('OPENBLAS','OMP','MKL','BLIS'):
    os.environ[lib+'_NUM_THREADS']='1'
import json, re
from collections import Counter
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.linalg import solve
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize
from fields import (TOPICS,DIRECTIONS,claims,explicit,clean,compensation_ratio,
                    split_doc,LABOUR,INJURY,CAR,BANK,FAMILY,PROPERTY,SALE,LOAN)

HASHER = HashingVectorizer(analyzer='char', ngram_range=(2,3), n_features=2**19,
                           norm=None, alternate_sign=False, dtype=np.float32, lowercase=False)
def terms(s):
    return re.sub(r'[,。;:、?!()《》%×*#]', ' ', re.sub(r'\d+(?:\.\d+)?','#',s))
def hashes(xs):
    raw=HASHER.transform(terms(x+' '+claims(x)*2+' '+x[-400:]) for x in xs)
    np.log(raw.data,out=raw.data)
    raw.data+=1
    return raw
def tfidf(raw, idf):
    return normalize(raw.multiply(idf).tocsr(), copy=False)

# 下列特征记录诉请范围、到庭情况、证据及争议焦点。在训练集上拟合各项权重。
CLAIM_FLAGS = [
    '利息|利率|资金占用','利息损失|逾期|利息','违约金|滞纳金','违约金|滞纳金|罚息|利息|损失','律师|代理费',
    '担保|保证|连带','优先受偿|抵押','解除|终止','罚息|复利','物业费|服务费|货款',
    '共同|连带','分割|财产|债务|房产','抚养费|生活费|抚育费','抚养|婚生','探望|探视',
    '赔偿|损失','精神|伤残','误工|护理|营养','工伤','经济补偿|赔偿金','工资|加班',
    '劳动关系','确认|认定','无需|无须|不应|不予支付|不存在|不支付|不承担',
    '百分之|%|分之|月息','[三3][、.]','[四4][、.]','[五5][、.]','起诉之日|起诉之日起',
    '逾期付款|利息损失|逾期支付','违约金','物业管理费|物业服务费|物业费|物管费','滞纳金|滞纳费',
    '欠款|本金|本息','损害赔偿|赔偿金|补偿款','交通费|鉴定费','精神损害|精神抚慰',
]
CASE_FLAGS = [
    '未到庭|不到庭|未出庭|拒不到|未参加诉讼|缺席','未答辩|未作答辩|未提供证据|未提交答辩','简易程序|小额诉讼','普通程序|合议庭','小额诉讼|一审终审',
    '无异议|予以认可|没有异议','均无异议|对.{0,15}没有异议','部分偿还|已归还|已偿还','原告.{0,5}未提供|未能举证|未能提供|未能证明',
    '不同意离婚|不愿离婚|不想离婚|不同意与.{0,8}离婚|不同意原告.{0,5}离婚','同意离婚|同意与.{0,8}离婚',
    '(?<!不)(?<!没)同意离婚|双方均同意|感情确已破裂','再次起诉|再次诉|第二次|第三次|曾.{0,20}起诉离婚|不准.{0,30}离婚|判决不准','有和好|和好可能|没有破裂|未破裂|没有破裂',
    '分居','分居.{0,8}[两二2三3四4五5六6七7八8九9十]年','共同财产|房产|共同债务','婚生|生育|子女',
    '缺乏依据|驳回|时效|诉讼主体','诉讼时效|仲裁时效','保证人|保证责任|担保人','抵押权|抵押登记','连带责任',
    '罚息|复利','借条|借据','欠条|欠据','现金|转账','利息|年利率|月利率|月息','违约金|滞纳金',
    '未约定|未明确约定|没有约定','质量问题|服务不到位|管理不到位|服务质量','交强险','第三者|商业险|三者险','全部责任|全责',
    '主要责任|次要责任|同等责任','伤残','鉴定','被扶养人|被抚养人','医疗费|住院','垫付|已赔偿',
    '雇佣|雇员|雇主','承揽|分包|承包','工伤','双倍工资|二倍工资','解除劳动','加班','未签订|未签署','仲裁裁决|仲裁委',
    '达成协议|调解协议','共同债务|夫妻','变更诉讼请求|变更诉请|变更为|放弃','反诉原告|反诉被告','被告.{0,50}辩称',
]
AFLAGS=[re.compile(z) for z in CLAIM_FLAGS]
BFLAGS=[re.compile(z) for z in CASE_FLAGS]
def extra(x):
    c=claims(x)
    bits=[int(bool(p.search(c))) for p in AFLAGS]+[int(bool(p.search(x))) for p in BFLAGS]
    time=re.search('20(1[0-9]|2[0-9])',x[:120])
    year=int(time[1]) if time else 18
    return bits+[
        min(c.count('元'),6)/2, min(len(c),550)/180, min(len(x),4000)/1500, min(x[:500].count('被告'),5)/2,
        min(x.count('诉讼请求'),5)/2, min(c.count('、'),8)/3, (year-17)/2, int(year>=19), int(year>=20)
    ]
def row(text):
    x,topic,target,law,v=split_doc(text)
    return x,dict(topic=topic,direction=target,laws=law,ratio=compensation_ratio(claims(x),topic,v))
def kernel(gram, f, g):
    return gram + 0.035*(f@g.T)
def fit_group(x, features, labels, folder, topic):
    # 候选法条均有原文依据，过滤只出现一次的噪声。
    vocab=[k for k,n in Counter(k for r in labels for k in r['laws']).most_common() if n>=2]
    if not vocab:raise ValueError('训练集法条不足')
    d=np.array([[r['direction']==z for z in DIRECTIONS] for r in labels],dtype='f')
    law=np.array([[k in r['laws'] for k in vocab] for r in labels],dtype='f')
    Y=np.hstack([d,law])
    mean=features.mean(axis=0)
    f=features-mean
    sim=(x@x.T).toarray()
    K=kernel(sim,f,f).astype('d')
    baseline=Y.mean(axis=0)
    # 每列代表一个方向或一条法条，使用共享的相似度矩阵。
    coef=solve(K+np.eye(len(labels))*.85, Y-baseline, assume_a='pos').astype('f')
    np.savez(folder/(str(TOPICS.index(topic))+'.npz'), features=f, mean=mean, coef=coef,
             baseline=baseline, y=Y, ratios=np.array([r['ratio'] for r in labels]),
             vocab=np.array(vocab))
def build(records,folder):
    folder.mkdir(exist_ok=True,parents=True)
    xs=[r[0] for r in records]
    topics=np.array([r[1]['topic'] for r in records])
    extra_features=np.array([extra(x) for x in xs],dtype='f')
    raw=hashes(xs)
    freq=np.bincount(raw.indices,minlength=raw.shape[1])
    idf=(np.log((len(xs)+1)/(freq+1))+1).astype('f')
    x=tfidf(raw,idf)
    del raw
    for topic in TOPICS:
        ids=np.flatnonzero(topics==topic)
        fit_group(x[ids],extra_features[ids],[records[i][1] for i in ids],folder,topic)
    # 倒排的稀疏矩阵只包含散列权重，服务运行时不加载或保存原始文书。
    sparse.save_npz(folder/'index.npz',x.T.tocsr(),compressed=False)
    np.savez(folder/'params.npz',topics=topics,idf=idf)

class Engine:
    def __init__(self,folder):
        self.qwen=None
        if (folder/'qwen_lora.npz').is_file():
            from qwen_direction import QwenJudge
            self.qwen=QwenJudge(folder)
        self.index=sparse.load_npz(folder/'index.npz')
        with np.load(folder/'params.npz',allow_pickle=False) as p:
            self.topics,self.idf=p['topics'],p['idf']
        self.groups={}
        for i,t in enumerate(TOPICS):
            with np.load(folder/(str(i)+'.npz'),allow_pickle=False) as p:
                self.groups[t]=dict(p)
    def predict(self,text,*,validation_probs=None):
        from verdict import render
        x=clean(text).split('本院认为',1)[0][:15000]
        sim=(tfidf(hashes([x]),self.idf)@self.index).toarray()[0]
        topic=explicit(x)
        if not topic:
            ids=sim.argsort()[-15:]
            topic=max(TOPICS,key=lambda z:np.sum(sim[ids][self.topics[ids]==z]**3))
        ss=sim[self.topics==topic]
        model=self.groups[topic]
        f=np.array(extra(x),dtype='f')-model['mean']
        gram=kernel(ss,f,model['features'])
        est=model['baseline']+gram@model['coef']
        order=np.argsort(ss)[::-1][:28]
        near=ss[order]
        weights=np.exp((near-near[0])*11)
        neighbors=np.average(model['y'][order],axis=0,weights=weights)
        # 对高度相似的文书，适当提高近邻投票权重。
        blend=min(.55,.10+max(0.,float(near[0])-.48))
        score=(1-blend)*est+blend*neighbors
        # 预计算的留出集概率仅用于本地评估。线上使用当前案情实时运行 Qwen。
        votes=score[:3]
        if self.qwen is not None or validation_probs is not None:
            from qwen_direction import BLEND,digest
            probs_q=validation_probs if validation_probs is not None else self.qwen.probabilities(digest(x))
            votes=(1-BLEND)*votes+BLEND*probs_q
        direction=DIRECTIONS[votes.argmax()]
        probs=score[3:]
        rank=probs.argsort()[::-1]
        count=int(np.clip((probs>.26).sum(),1,13))
        laws=[str(model['vocab'][i]) for i in rank[:count]]
        ratio_ids=np.argsort(ss)[::-1]
        ratios=model['ratios'][ratio_ids]
        valid=ratios[ratios>0][:21]
        proportion=float(np.median(valid)) if len(valid) else 1
        verdict=render(x,topic,direction,proportion)
        return dict(cause=topic,laws=laws,direction=direction,verdict=verdict)
