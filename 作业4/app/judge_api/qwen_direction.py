"""Qwen2.5-0.5B-Instruct：用原模型词表中 A/B/C 三个允许的 token 生成方向。
本地按层读取 BF16，计算用 FP32。训练和推理共享同一个因果前向过程。
"""
from pathlib import Path
import hashlib, re
from functools import lru_cache
import numpy as np
from fields import explicit,claims,LOAN,SALE,BANK,PROPERTY,LABOUR,INJURY,CAR,FAMILY,DIRECTIONS

NAME='Qwen/Qwen2.5-0.5B-Instruct'
REV='7ae557604adf67be50417f59c2c2f167def9a775'
SHA256='fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe'
BASE=Path(__file__).resolve().parents[2]/'work'/'qwen'
PREFIX='<|im_start|>user\n模拟民事判决，A支持，B部分支持，C驳回。仅选一个字母。\n'
SUFFIX='<|im_end|>\n<|im_start|>assistant\n'
ALLOWED=(32,33,34)
RANK=8
ALPHA=16
BLEND=0.20

# 仅提取案情中的概括性信息，去掉姓名、身份证和绝对金额，压缩输入。
def digest(x):
    topic=explicit(x)
    c=claims(x)
    tags=[]
    def add(s,patterns):
        for key,pattern in patterns:
            if re.search(pattern,s):
                tags.append(key)
    if topic in (SALE,LOAN,BANK,PROPERTY,''):
        add(c,[('利息','利息|利率|月息|资金占用'),('违约金','违约金|滞纳金'),('律师费','律师费|代理费'),
               ('担保','担保|保证|连带'),('抵押','抵押|优先受偿'),('罚息','罚息|复利'),('解除','解除')])
        add(x,[('已还部分','部分偿还|已归还|已偿还'),('未约定','没[有]?约定|未约定'),('质量争议','质量问题|不到位|服务质量')])
    elif topic==FAMILY:
        add(c,[('财产分割','分割|财产|房产|债务'),('抚养','抚养|抚育'),('抚养费','抚养费|生活费'),('赔偿','赔偿')])
        if re.search('不同意离婚|不愿离婚|不想离婚|不同意.{0,6}离婚|感情未破裂',x):
            tags.append('反对离婚')
        elif re.search('同意离婚|双方均同意|同意.{0,8}离婚',x):
            tags.append('同意离婚')
        add(x,[('再诉','第二次|再次起诉|再次诉|第三次|判决不准|曾.{0,20}起诉离婚'),('分居','分居')])
    elif topic==LABOUR:
        add(c,[('确认','认定|确认'),('无需支付','无需|无须|不应|不支付|不存在|不予支付|不承担'),
               ('工资','工资'),('加班费','加班'),('赔偿','赔偿'),('经济补偿','经济补偿'),('关系','劳动关系')])
        add(x,[('工伤','工伤'),('未签合同','未签订|未签署'),('仲裁时效','仲裁时效')])
    else:
        add(x,[('全责','全部责任|全责'),('部分责任','次要责任|主要责任|同等责任'),('伤残','伤残'),
               ('住院','住院'),('保险','交强险|三者险'),('垫付','已赔偿|垫付'),('承揽','承揽|分包|承包')])
        add(c,[('精神损害','精神'),('误工','误工|护理|营养')])
    add(x,[('缺席','未到庭|不到庭|未参加诉讼|缺席|未出庭'),('无异议','无异议|没有异议|予以认可'),
           ('举证不足','未能举证|未能提供|未能证明'),('反诉','反诉原告|反诉被告'),('时效','诉讼时效')])
    if c.count('元')>=3 or re.search('[三3][、.]',c):
        tags.append('多项请求')
    return (topic or '民事纠纷')+'，'+'、'.join(tags[:10])

@lru_cache(maxsize=1)
def tokenizer():
    from tokenizers import Tokenizer
    t=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    assert tuple(t.token_to_id(s) for s in 'ABC')==ALLOWED
    return t

def ids(s):
    return tokenizer().encode(s,add_special_tokens=False).ids

def verify():
    source=BASE/'model.safetensors'
    with source.open('rb') as f:
        h=hashlib.file_digest(f,'sha256')
    if h.hexdigest()!=SHA256:
        raise ValueError('基础模型校验失败')

def rms(t,weight):
    import torch
    return t*torch.rsqrt(t.square().mean(dim=-1,keepdim=True)+1e-6)*weight

def forward(prompts,progress=None):
    """共享指令前缀的 KV；只需保存最后一层 down_proj 的输入和残差。
    前层完全冻结，因此每条不同的摘要只需前向计算一次。
    """
    import torch
    from torch.nn import functional as F
    from safetensors import safe_open
    prefix=ids(PREFIX)
    rows=[ids(s+SUFFIX) for s in prompts]
    ends=torch.tensor([len(r)-1 for r in rows],dtype=torch.long)
    width=max(map(len,rows))
    tokens=torch.tensor([r+[0]*(width-len(r)) for r in rows],dtype=torch.long)
    n=len(rows)
    length=len(prefix)
    pos=torch.arange(length+width).float()
    freq=1.0/(1_000_000**(torch.arange(0,64,2).float()/64))
    angles=torch.outer(pos,freq).repeat(1,2)
    cos,sin=angles.cos(),angles.sin()
    def rope(y,start):
        a,b=y.chunk(2,dim=-1)
        return y*cos[start:start+y.size(2)]+torch.cat((-b,a),dim=-1)*sin[start:start+y.size(2)]
    with torch.inference_mode(),safe_open(str(BASE/'model.safetensors'),framework='pt',device='cpu') as f:
        embed=f.get_tensor('model.embed_tokens.weight')
        head=embed[list(ALLOWED)].float().clone()
        norm=f.get_tensor('model.norm.weight').float().clone()
        pre=embed[prefix].float().unsqueeze(0)
        h=embed[tokens].float()
        residual=torch.empty(n,896)
        hidden=torch.empty(n,4864)
        mask=torch.ones(width,length+width,dtype=torch.bool).tril(diagonal=length)
        for index in range(24):
            name=f'model.layers.{index}.'
            w={key[len(name):]:f.get_tensor(key).float() for key in f.keys() if key.startswith(name)}
            def dense(t,key):
                return F.linear(t,w[key+'.weight'],w.get(key+'.bias'))
            def qkv(t,offset):
                z=rms(t,w['input_layernorm.weight'])
                q,k,v=[dense(z,'self_attn.'+key+'_proj').view(t.size(0),t.size(1),-1,64).transpose(1,2) for key in 'qkv']
                return rope(q,offset),rope(k,offset),v
            def attention(t,q,k,v,attn_mask=None):
                out=F.scaled_dot_product_attention(q,k.repeat_interleave(7,dim=1),v.repeat_interleave(7,dim=1),
                        attn_mask=attn_mask,is_causal=attn_mask is None)
                return t+dense(out.transpose(1,2).reshape(t.shape),'self_attn.o_proj')
            def mlp(t):
                z=rms(t,w['post_attention_layernorm.weight'])
                mid=F.silu(dense(z,'mlp.gate_proj'))*dense(z,'mlp.up_proj')
                return t+dense(mid,'mlp.down_proj'),mid
            pq,pk,pv=qkv(pre,0)
            if index<23:
                pre=mlp(attention(pre,pq,pk,pv))[0]
            for start in range(0,n,32):
                sl=slice(start,start+32)
                size=h[sl].size(0)
                subseq=int(ends[sl].max())+1
                t=h[sl,:subseq]
                q,k,v=qkv(t,length)
                k=torch.cat([pk.expand(size,-1,-1,-1),k],dim=2)
                v=torch.cat([pv.expand(size,-1,-1,-1),v],dim=2)
                t=attention(t,q,k,v,mask[:subseq,:length+subseq])
                if index==23:
                    residual[sl],hidden[sl]=mlp(t[torch.arange(size),ends[sl]])
                else:
                    h[sl,:subseq]=mlp(t)[0]
            del w
            if progress:
                progress(index+1)
    return tuple(z.clone() for z in (residual,hidden,norm,head))

def logits(residual,hidden,norm,head,a=None,b=None):
    # LoRA on model.layers.23.mlp.down_proj, ΔW = (α/r) BA
    if a is not None:
        residual=residual+((hidden@a.T)@b.T)*(ALPHA/RANK)
    return rms(residual,norm)@head.T

class QwenJudge:
    def __init__(self,folder):
        import torch
        torch.set_num_threads(4)
        with np.load(folder/'qwen_lora.npz',allow_pickle=False) as ckpt:
            assert str(ckpt['revision'])==REV and tuple(ckpt['classes'])==DIRECTIONS
            self.a,self.b=torch.from_numpy(ckpt['A']),torch.from_numpy(ckpt['B'])
        assert self.a.shape==(8,4864) and self.b.shape==(896,8)
        tokenizer()
    @lru_cache(maxsize=256)
    def probabilities(self,prompt):
        import torch
        with torch.no_grad():
            return logits(*forward([prompt]),self.a,self.b)[0].softmax(-1).numpy()
