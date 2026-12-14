"""只从课程文书提取训练标签。从 case_text 提取预测时允许使用的字段。"""
import re
import unicodedata
from decimal import Decimal

BANK, LOAN, SALE, PROPERTY, LABOUR, CAR, INJURY, FAMILY = (
    '金融借款合同纠纷 民间借贷纠纷 买卖合同纠纷 物业服务合同纠纷 劳动争议 '
    '机动车交通事故责任纠纷 提供劳务者受害责任纠纷 离婚纠纷'
).split()
TOPICS = (BANK, LOAN, SALE, PROPERTY, LABOUR, CAR, INJURY, FAMILY)
DIRECTIONS = ('支持', '部分支持', '驳回')
TOPIC_RE = re.compile('|'.join(TOPICS))

def clean(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s)).replace('﹑','、')

def explicit(s):
    match = TOPIC_RE.search(s[:1800])
    return match[0] if match else ''

def label_topic(x, reason):
    # 少数标题使用旧称、简写或省略案由。先用裁判理由补全训练标签。
    named = explicit(x) or explicit(reason)
    if named:
        return named
    text = x + reason
    for clue, topic in [
        ('物业费|物业服务|物业管理费|物管费', PROPERTY),
        ('交强险|交通事故认定书|道路交通安全法', CAR),
        ('夫妻感情|婚姻法|婚生子|离婚', FAMILY),
        ('劳动仲裁|劳动争议|劳动合同法|劳动关系|劳动人事', LABOUR),
        ('金融借款|银行.{0,12}(?:支行|分行)|信用合作|信用社|贷款合同|小额贷款公司', BANK),
        ('借条|民间借贷|借贷纠纷|借款|借据', LOAN),
        ('货款|买卖合同|买卖关系|供货|送货单', SALE),
    ]:
        if re.search(clue, text):
            return topic
    return INJURY

def main_text(tail):
    v = tail.rsplit('判决如下', 1)[-1].lstrip(':,。')
    return re.split(r'如(?:果)?(?:未按|不服)|案件受理费|本案受理费|受理费[人民币\d]|本判决为终审|审判[员长]|诉讼费(?:用)?\d|未按本判决',v)[0]

def label_direction(v):
    if re.match(r'(?:一[、.])?(?:不准|不予准|不许|不支持|不予支持|不予解除|驳回)', v):
        if not re.search(r'[二三][、.](?!驳回)',v):
            return '驳回'
    if re.search(r'不准.{0,55}离婚|不予准许.{0,55}离婚',v):
        return '驳回'
    if re.search('驳回|不予支持|不予准许', v):
        return '部分支持'
    return '支持'

DIGITS = '零〇一二三四五六七八九十百千万两0-9'
ART = rf'第([{DIGITS}]+)条(?:之[{DIGITS}]+)?'
TITLE = re.compile(r'《([^《》]{2,80})》')
FULL = re.compile(r'^(?:中华人民共和国|最高人民法院|国务院|[一-龥]{2,10}(?:省|市|自治区))')
def numeral(n):
    if n < 10:
        return '零一二三四五六七八九'[n]
    for unit, name in [(1000, '千'),(100,'百'),(10,'十')]:
        if n >= unit:
            a,b = divmod(n,unit)
            return ('' if n in range(10,20) else numeral(a))+name+('零' if 0<b<unit//10 else '')+(numeral(b) if b else '')

def cited(reason):
    # 仅在裁判理由中识别引文，去掉款项与迟延履行告知。
    reason = re.sub(r'《([^《》]*)《([^《》]+)》([^《》]*)》',r'《\1〈\2〉\3》',reason)
    reason = reason.replace('<','〈').replace('>','〉')
    laws = []
    for m in TITLE.finditer(reason):
        name = m[1].strip('、,')
        if not (FULL.match(name) or name in ('物业管理条例','工伤保险条例','诉讼费用交纳办法','机动车交通事故责任强制保险条例','女职工劳动保护特别规定','劳动保障监察条例')):
            if name.startswith('关于') and '最高人民法院' in reason[max(0,m.start()-12):m.start()]:
                name = '最高人民法院' + name
            else:
                continue
        if '关于适用的' in name or '关于适用若干' in name or not re.search(r'法|规定|条例|解释|意见|办法|通知|批复|决定|规则|标准',name):
            continue
        remain = reason[m.end():m.end()+500].lstrip('的,、')
        # 并列条款可跨越“第一款第（二）项”等修饰。
        part = re.match(rf'[{DIGITS}第条款项至之及和与、,()或〈〉]+',remain)
        if not part or not remain.startswith('第'):
            continue
        for article in re.finditer(ART,part[0]):
            no = article[0]
            if article[1].isdigit() and 0<int(article[1])<10000:
                no = '第'+numeral(int(article[1]))+'条'
            laws.append('《'+name+'》'+no)
    return list(dict.fromkeys(laws))

def split_doc(text):
    s = clean(text)
    x, delimiter, tail = s.partition('本院认为')
    if not delimiter or '判决如下' not in tail:
        raise ValueError('文书缺少裁判分隔符')
    reason = tail.rsplit('判决如下',1)[0]
    v = main_text(tail)
    return x, label_topic(x,reason), label_direction(v), cited(reason), v

def parties(x, role):
    head = re.split('一案|诉称|提出诉讼|本院于|本院受理',x[:1600])[0]
    names = []
    for m in re.finditer(role+r'(?:\((?:反诉[原被]告|[一二三四五六七八九\d]+|原审[原被]告)\))?(?:[一二三四五六七八九\d][,:、.]|:)?([^,、。;:()与诉及]{2,46})(?=[,。;:(])',head):
        name=m[1].strip()
        if re.search(r'本院|纠纷|一案|代理|法定|被告|原告|辩称|住所|举证|住址|认为|公司称|签订|支付|判令|请求|出生|汉族|性别|住[一-龥]|应当|偿还|欠款|借款|返还|系|于\d', name):
            continue
        if len(name)>6 and not re.search('公司|厂|部|社|行|店|局|中心|委员会|院|站|所|队|场|合作社|学校|分理处|商场|超市|商贸|集团|物业|商铺|合伙企业|村|政府|馆|宾馆|公寓|分会|支队|协会|食堂|酒店|经营户|商号|商店|银行|商行|矿|室|园|坊|庄|大厦|分局|支局|大队|办事处|处|分店|分厂|分部|保险|路桥|门市|门诊|大药房|大酒店|旅馆|车行|社区|工作室|市场|工地|维修点|大药店|门市部|建筑队|作业队|养殖场|管理处|集团|商贸城|小吃店|宾馆|车队|基金会|公司|银行|小学|大学|中学|医院|[X×某*·]',name):
            continue
        if name not in names:
            names.append(name)
    return names[:6]

START=re.compile(r'(?:提出|变更|增加)?诉讼请求(?:为|如下|是|变更为)?[:,]|(?:起诉|诉)称[:,]?|诉请[:为]|(?:请求|要求)(?:人民法院|法院|依法)?判令')
END=re.compile(r'事实(?:与|和|及)?理由|事实及?依据|事实如下|被告[^,。;]{0,30}?(?:答辩|辩称|辩解|未作|未到庭|未提交)|本院(?:经审理|认定|查明)|经审理|另查明|本院组织|当事人围绕|原告为证明|[。;]经查|为支持.{0,10}诉讼请求')
def claims(x):
    m=START.search(x)
    s=x[m.end():] if m else x
    s=END.split(s,maxsplit=1)[0][:1500]
    if not m or '诉称' in m[0] or '起诉称' in m[0]:
        q=re.search(r'(?:现|故)?(?:诉至法院|诉至本院|诉请|诉求|请求|要求|判令|请求法院判决|请求依法判决)', s)
        if q and len(s)-q.start()>8:
            s=s[q.start():]
    return s[:1000]

MONEY = re.compile(r'(?<![\d.])(\d{1,12}(?:\.\d{1,5})?)(万?)元')
TARGET = {
    LOAN:'借款本金|本金|借款|借贷本金|欠款|借款本息|归还|偿还',
    BANK:'贷款本金|借款本金|本金|贷款|借款|欠款|借款本息',
    PROPERTY:'物业管理服务费|物业管理费|物业服务费|物业费|物业服务费用|物管费|物业管理费用|服务费',
    SALE:'货款|货物款|欠款|材料款|购货款|价款|货物价款|工程款|余款|货款本金|款项',
    LABOUR:'工资|工资款|劳动报酬|经济补偿金|经济赔偿金|赔偿金|加班费|补偿金|工伤待遇|工伤保险待遇',
    CAR:'赔偿|损失|赔偿款', INJURY:'赔偿|损失|赔偿款'
}
def amounts(s,topic):
    s=re.sub(r'(?<=\d),(?=\d{3}(?:[,元万.]|$))','',s)
    found=[]
    for m in MONEY.finditer(s):
        n=Decimal(m[1])*(10000 if m[2] else 1)
        if n<=0 or n>10**11:
            continue
        before=s[max(0,m.start()-50):m.start()]
        if re.search(r'诉讼费|受理费|保全费|律师费|担保费|每月|每年|每天|每平方米|每平米|每平方|鉴定费|每人|每天',before[-7:]):
            continue
        if s[m.end():m.end()+2] in ('/月','/天','/年','/㎡','/日','/平'):
            continue
        kind=re.search(r'('+TARGET.get(topic,'(?!)')+r')(?:为|共|合计|计|为人民币|人民币|共计|合共|计人民币|共人民币|共计人民币|共为|:|尚欠|共欠|尚有|金额为|合计人民币|款|计为|损失|总计|共为人民币|总额为|共计为|暂计|及利息){0,3}$',before)
        total=bool(re.search(r'(?:共|合|总|合共|以上|各项|一共|总额)(?:款|计|计为|计款|金额|额|为|人民币|共计|总计|损失|费用|元|:){0,4}$',before))
        score=0
        if kind:score=5
        if total:score=8 if topic in (CAR,INJURY,LABOUR) else 1
        if '本金' in before[-6:] and topic in (BANK,LOAN):score=9
        if re.search(r'利息|违约金|滞纳金|罚息|已还|已支付|已付|已经支付|已偿还|已垫付|已归还',before[-8:]) and not kind:score=-2
        if score>=0:
            found.append((score, n, kind[1] if kind else '',m.start()))
    return found

def principal(s,topic):
    found=amounts(s,topic)
    if not found:
        return None,''
    if topic in (CAR,INJURY):
        # 人身损害优先取请求总额，避免把第一笔医疗费当作总损失。
        _,amount,kind,_=max(found,key=lambda z:(z[0]==8,z[1]))
    else:
        _,amount,kind,_=max(found,key=lambda z:z[0])
    return amount,kind

def compensation_ratio(claim,topic,v):
    if topic not in (CAR,INJURY,LABOUR):
        return 0
    original=principal(claim,topic)[0]
    if not original:
        return 0
    awarded=principal(v,topic)[0]
    if not awarded or not 0.03<awarded/original<1:
        return 0
    return round(float(awarded/original),4)
