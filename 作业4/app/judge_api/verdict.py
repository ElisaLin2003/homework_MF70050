"""把新案中的角色、实际诉请、金额填入从八类判决归纳出的主文格式。"""
import re
from decimal import Decimal, ROUND_HALF_UP
from fields import (parties, claims, principal, amounts, numeral, BANK, LOAN,
                    PROPERTY, SALE, FAMILY, CAR, INJURY, LABOUR)

WHEN='于本判决生效之日起十日内'
def money(n):
    if n is None:
        return ''
    return format(Decimal(n).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP),'f').rstrip('0').rstrip('.')+'元'

def borrower(names, claim):
    if not names:
        return '被告', []
    lead=re.split(r'本金|偿还|返还|归还|借款|清偿|支付|给付',claim,maxsplit=1)[0]
    persons=[n for n in names if n in lead and not re.search(re.escape(n)+'.{0,6}(?:担保|保证)',lead)]
    if not persons:
        persons=names[:1]
    return '被告'+'、'.join(persons), [n for n in names if n not in persons]

def debt_lines(c,topic,full,p,names,amount):
    d,others=borrower(names,c)
    if topic==PROPERTY:
        obj='物业服务费'
    elif topic==SALE:
        obj='货款'
        for item in ('材料款','设备款','工程款','租金','购房款','购车款','定金','保证金','货款'):
            if item in c:
                obj=item
                break
    else:
        obj='贷款本金' if topic==BANK else '借款本金'
    pay='偿还' if topic in (LOAN,BANK) else '支付'
    if re.search('返还|退还',c) and topic==SALE:
        pay='返还'
    if amount is None:
        obj='尚欠的'+obj
    line=f'{d}{WHEN}{pay}{p}{obj}{money(amount)}'
    interest=re.search('利息|利率|逾期付款损失|资金占用|罚息|复利',c)
    penalty=re.search('违约金|滞纳金',c)
    if interest and (full or topic==BANK):
        fixed=re.search(r'(?:利息|罚息)(?:人民币|合计|共计|为|计|暂计)?(\d+(?:\.\d+)?)(万?)元', c)
        if fixed:
            line+='及利息'+fixed[1]+fixed[2]+'元'
        ongoing=re.search('付清|还清|清偿|清结|结清|实际履行',c)
        if not fixed or ongoing:
            rate=re.search(r'(?:按|以)?((?:年|月|日)(?:利率|息|利息)(?:为)?\d+(?:\.\d+)?[%‰])',c)
            date=re.search(r'(?:自|从)(\d{4}年\d{1,2}月\d{1,2}日|起诉之日)起?',c)
            basis=rate[1] if rate else ('合同约定的利率' if topic==BANK or '约定' in c else '')
            if not basis and '贷款市场报价利率' in c:
                basis='同期贷款市场报价利率'
            if not basis and '基准利率' in c:
                basis='同期同类贷款基准利率'
            line+=('，并支付' if fixed else '及')+('逾期利息' if '逾期' in c else '利息')
            if topic==BANK:
                line+=''.join('、'+k for k in ['罚息','复利'] if k in c)
            if basis or date:
                line+='（以未付'+('本金' if topic in (BANK,LOAN) else '款项')+'为基数，'
                line+=('自'+date[1]+'起' if date else '')+('按'+basis if basis else '')+'计算至实际清偿之日止）'
    if penalty and full:
        amt=re.search(r'(?:违约金|滞纳金)(?:人民币|为|共计|计)?(\d+(?:\.\d+)?)(万?)元',c)
        line+='及'+penalty[0]+(amt[1]+amt[2]+'元' if amt else '')
    lines=[line]
    if full and others and re.search(r'连带.{0,10}(?:责任|清偿|还款)|承担连带',c):
        liable=[n for n in others if n in c]
        if liable:
            lines.append('被告'+'、'.join(liable)+'对上述债务承担连带清偿责任')
    if full and '优先受偿' in c and '抵押' in c:
        lines.append(p+'对案涉抵押物折价或者拍卖、变卖所得价款在抵押担保范围内享有优先受偿权')
    return lines

def render(x,topic,direction,ratio):
    c=claims(x)
    ps,ds=parties(x,'原告'),parties(x,'被告')
    p='原告'+'、'.join(ps[:3])
    d='被告'+(ds[0] if ds else '')
    if direction=='驳回':
        if topic==FAMILY:
            return f'不准{p}与{d}离婚。'
        return f'驳回{p}的全部诉讼请求。'
    full=direction=='支持'
    amount,kind=principal(c,topic)
    if topic==FAMILY:
        lines=[f'准予{p}与{d}离婚']
        custody=re.search(r'(婚生子女|婚生子|婚生女|儿子|女儿|子女)[^。;]{0,32}?由(原告|被告)(?:直接|负责|自行)?抚养',c)
        if custody:
            guardian,other=(p,d) if custody[2]=='原告' else (d,p)
            item='双方'+custody[1]+'由'+guardian+'直接抚养'
            pay=re.search(r'(?:抚养费|抚育费)(?:人民币|每月|为)?(\d+(?:\.\d+)?)元',c)
            if full and pay and '每月' in c and not re.search('不(?:需|用|承担|支付)',c):
                item+='，'+other+'每月支付抚养费'+pay[1]+'元'
            lines.append(item)
    elif topic in (CAR,INJURY):
        if amount and not full:
            amount*=Decimal(str(ratio))
        insurers=[n for n in ds if '保险' in n]
        if topic==CAR and insurers and re.search('交强险|商业险|第三者责任险|三者险',x):
            who='被告'+insurers[0]+WHEN+'在保险责任限额内'
        else:
            who=d+WHEN
        lines=[who+'赔偿'+p+'各项经济损失'+('共计'+money(amount) if amount else '')]
    elif topic==LABOUR:
        lines=[]
        if re.search(r'(?:确认|认定|判令).{0,50}(?:存在|建立|形成|解除|不存在|没有).{0,8}劳动关系',c):
            how='不存在' if '不存在' in c or '没有劳动关系' in c else '存在'
            lines.append(f'确认{p}与{d}之间{how}劳动关系')
        if amount:
            what=kind or '劳动报酬'
            if re.search(r'无需|无须|不应|不用|不予支付|不支付',c):
                lines.append(f'{p}无需向{d}支付{what}{money(amount)}')
            else:
                if not full and not kind:
                    amount*=Decimal(str(ratio))
                if not kind and re.search('补偿|赔偿',c):
                    what='经济补偿金' if '补偿' in c else '赔偿金'
                lines.append(f'{d}{WHEN}支付{p}{what}{money(amount)}')
        if not lines:
            if '解除' in c and '劳动合同' in c:
                lines=[f'确认{p}与{d}之间的劳动合同解除']
            elif '劳动关系' in c:
                lines=[f'确认{p}与{d}之间存在劳动关系']
            else:
                lines=[f'{d}{WHEN}向{p}支付拖欠的劳动报酬']
    else:
        lines=debt_lines(c,topic,full,p,ds,amount)
    if not full:
        lines.append('驳回'+p+'的其他诉讼请求')
    if len(lines)==1:
        return lines[0]+'。'
    return '；'.join(numeral(i)+'、'+z for i,z in enumerate(lines,1))+'。'
