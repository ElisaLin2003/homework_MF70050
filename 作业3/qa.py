"""中文财报问答。检索、数值抽取与证据选择均在本地完成。"""

import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np

from build import DATA, Encoder, chunks, tokens

REPORTS = {r["name"]: r for r in json.loads(Path("reports.json").read_text("utf8"))}
ALIASES = {
    "贵州茅台": "茅台",
    "山西汾酒": "汾酒",
    "洋河股份": "洋河",
    "舍得酒业": "舍得",
    "迎驾贡酒": "迎驾",
    "老白干酒": "老白干",
    "泸州老窖": "老窖",
}
# 检索词和原表行名。只在第二节主要会计数据表中套用统一口径。
FIELDS = {
    "扣非归母净利润": ("归属于上市公司股东的扣除非经常性损益的净利润", r"扣非|扣除非经常"),
    "归母净利润": ("归属于上市公司股东的净利润", r"归母净利|归属于上市公司股东的净利润|净利润"),
    "营业收入": ("营业收入", r"营收|营业收入"),
    "经营活动现金流净额": (
        "经营活动产生的现金流量净额",
        r"经营.{0,9}现金流|经营净现金流|经营性净现金|经营净流量",
    ),
    "利润总额": ("利润总额", r"(?<!净)利润总额|税前利润"),
    "总资产": ("总资产", r"总资产|资产总额"),
    "归母净资产": ("归属于上市公司股东的净资产", r"净资产(?!收益率)"),
    "基本每股收益": ("基本每股收益", r"(?<!稀释)每股收益|eps"),
    "稀释每股收益": ("稀释每股收益", r"稀释每股收益"),
}
DATE = "2025 年上半年"


def field_names(q):
    result = [key for key, (_, pat) in FIELDS.items() if re.search(pat, q, re.I)]
    if "扣非归母净利润" in result and "归母净利润" in result and q.count("净利") < 2:
        result.remove("归母净利润")
    return result


def number(s):
    return Decimal(s.replace(",", "").replace("%", "").replace("％", ""))


def metric(c, key):
    if not c["section"].startswith("第二节") or not c.get("headers"):
        return
    h = c["rows"][: c["headers"]]
    if len(h[0]) < 4 or "本报告期" not in (h[0][1] or ""):
        return
    for r in c["rows"][len(h) :]:
        label = re.split("[（(]", r[0] or "")[0]
        if label != FIELDS[key][0] or not r[1] or not r[2]:
            continue
        after = next((i for i, x in enumerate(h[-1]) if x == "调整后"), 2)
        before = next((i for i, x in enumerate(h[-1]) if x == "调整前"), None)
        yoy = (r[-1] or "不适用").rstrip("%％")
        return dict(
            current=r[1],
            prior=r[after],
            before=r[before] if before else "",
            change=yoy + "%" if re.fullmatch(r"[-+\d,.]+", yoy) else yoy,
            end="末" in h[0][1],
            row=r[0],
        )


def display(s, field):
    if "每股" in field:
        return s + " 元/股"
    return f"{number(s) / Decimal('100000000'):,.2f} 亿元"


def concise(text, query):
    # 取与问题重合度最高的句子。跨句解释最多扩展两句，原始块可另行核对。
    text = re.sub(r"单位：元币种：人民币|√适用□不适用|□适用√不适用", "\n", text)
    text = re.sub(r"(?<![。！？；])\n(?![一二三四五六七八九十]+、)", "", text)
    parts = [s for s in re.split(r"(?<=[。！？；])|\n", text) if s.strip()]
    words = {w for w in tokens(query) if len(w) > 1}
    if not parts:
        return ""
    i = max(range(len(parts)), key=lambda n: len(words.intersection(tokens(parts[n]))))
    s = "".join(parts[i : i + 3])
    s = re.sub(r"^公司主要会计数据和财务指标的说明", "", s)
    if "变动原因" in query and "变动原因" in s:
        first = re.search(r"[^。；]{1,32}变动原因", s)
        if first:
            s = s[first.start() :]
        s = re.split(r"(?<=。)(?=[^。]{2,30}变动原因)", s)[0]
    s = re.split(r"(?<=。)[一二三四五六七八九十]+、", s)[0]
    return s[:280] + ("…" if len(s) > 280 else "")


class Engine:
    def __init__(self):
        self.docs = chunks()
        self.enc = Encoder()
        self.vec = np.load(DATA / "vectors.npy")
        self.post = json.loads((DATA / "bm25.json").read_text("utf8"))
        self.scope = defaultdict(list)
        assert len(self.vec) == len(self.docs)
        for i, c in enumerate(self.docs):
            self.scope[c["name"]].append(i)

    def rank(self, query, names, key=None, cause=False):
        bm = np.zeros(len(self.docs))
        for t in set(tokens(query)):
            for i, v in self.post.get(t, ()):
                bm[i] += v
        cosine = self.vec @ self.enc.query(query)
        # 对每家公司独立计算两路排名及倒数排名融合，避免一家占满所有名额。
        groups = {}
        for name in names:
            scope = self.scope[name]

            def ranks(scores):
                return {i: j + 1 for j, i in enumerate(sorted(scope, key=lambda i: -scores[i]))}

            rb, rv = ranks(bm), ranks(cosine)
            fused = {i: 1 / (60 + rv[i]) + (1 / (60 + rb[i]) if bm[i] > 0 else 0) for i in scope}
            order = sorted(scope, key=lambda i: -fused[i])[:60]
            raw_rank = {i: j + 1 for j, i in enumerate(order)}

            def priority(i):
                c = self.docs[i]
                if key and not cause:
                    return int(bool(metric(c, key)))
                if cause:
                    t = c["text"].replace("\n", "")
                    return int(
                        bool(re.search("变动原因|主要系|主要是|主要原因", t))
                        and (not key or FIELDS[key][0] in t)
                    )
                return 0

            order.sort(key=priority, reverse=True)
            groups[name] = [
                dict(
                    **self.docs[i],
                    bm25=round(float(bm[i]), 3),
                    cosine=round(float(cosine[i]), 4),
                    rrf=round(fused[i], 6),
                    bm_rank=rb[i],
                    vec_rank=rv[i],
                    fusion_rank=raw_rank[i],
                )
                for i in order[:5]
            ]
        return groups

    def ask(self, question):
        q = re.sub(r"\s+", "", question)
        chosen = [
            n for n, r in REPORTS.items() if n in q or r["code"] in q or ALIASES.get(n, n) in q
        ]
        names = chosen or list(REPORTS)
        keys = field_names(q)
        key = keys[0] if len(keys) == 1 else None
        cause = bool(re.search("为什么|为何|原因|归因|缘何|导致|解释|怎么回事", q))
        complex_q = bool(
            re.search(
                "占比|毛利率|净利率|比重|多少倍|差额|相差|多多少|少多少|母公司口径|主营业务收入|平均值|平均数|相差多少|之和|差多少",
                q,
            )
        )
        if complex_q:
            key = None
        result = dict(
            question=question,
            summary="",
            mode="原文摘录",
            hits=[],
            refs=[],
            values=[],
            focus="",
            count=len(names),
            field=key or "",
        )
        if (
            re.search(
                r"20(?!25|24)\d\d年|2025年?(?:全年|年报|年度报告|下半年|[一二三四]季度)|股价预测|目标价",
                q,
            )
            or re.search(r"2024年", q)
            and not re.search("2025|同期", q)
        ):
            result.update(
                mode="范围提示", summary="本库只收录 2025 年半年报。请限定在该报告期内提问。"
            )
            return result
        if (
            not chosen
            and key
            and not re.search(
                "哪|谁|几家|各家|全|样本|排名|排第|最|前|家|企业|公司|行业|白酒|对比|排行|高低", q
            )
        ):
            result.update(
                mode="范围提示",
                summary="请注明库内公司简称或股票代码，也可以提问“12 家公司的营业收入排名”。",
            )
            return result
        clean = q
        for n in chosen:
            clean = clean.replace(n, "").replace(REPORTS[n]["code"], "")
        clean = re.sub(r"2025年?|上半年|半年度报告|半年报|[？?，。]", "", clean)
        query = clean
        if key:
            query = (
                FIELDS[key][0]
                + (" 变动原因说明 " if cause else " 本报告期 上年同期 主要会计数据 ")
                + clean
            )
        groups = self.rank(query, names, key, cause)
        hits = [c for group in groups.values() for c in group]
        result["hits"] = hits
        if key and not cause:
            return self.numbers(q, key, groups, result)
        candidates = sorted([g[0] for g in groups.values()], key=lambda c: -c["cosine"])
        best = candidates[0]
        if not chosen:
            # 未指定公司时，各公司的首条证据再按相似度排一次。
            result["hits"] = candidates
        if len(keys) > 1 or complex_q:
            result.update(
                mode="待核算",
                summary="检索到了相关原文。这个问题需要核对多个指标或额外计算，当前未生成可验证的数值结论。",
            )
        elif (
            best["bm25"] <= 0
            or best["cosine"] < 0.34
            or not {
                w
                for w in tokens(query)
                if len(w) > 1
                and w
                not in {
                    "多少",
                    "哪些",
                    "什么",
                    "如何",
                    "怎么",
                    "为何",
                    "原因",
                    "是否",
                    "情况",
                    "公司",
                    "报告",
                    "的是",
                    "业务",
                    "主要",
                }
            }.intersection(tokens(best["text"].replace("\n", "")))
        ):
            result.update(
                mode="证据不足", summary="未找到足以回答问题的依据，请调整关键词或指定公司。"
            )
        elif "rows" in best:
            result.update(
                mode="原表定位",
                summary=f"{best['name']}的相关表格见第 {best['page']} 页。请在下方原表核对行列和单位。",
                refs=[best["id"]],
            )
        else:
            result.update(summary=concise(best["text"], query), refs=[best["id"]])
        return result

    def numbers(self, q, key, groups, result):
        values = []
        for name, hits in groups.items():
            for c in hits:
                x = metric(c, key)
                if x:
                    values.append(
                        dict(
                            **x,
                            name=name,
                            id=c["id"],
                            page=c["page"],
                            pretty=display(x["current"], key),
                        )
                    )
                    break
        if len(values) != len(groups):
            missing = "、".join(n for n in groups if not any(x["name"] == n for x in values))
            result.update(
                mode="证据不足",
                summary=f"未核实{missing}的{key}。暂不生成完整比较。",
                values=values,
                refs=[v["id"] for v in values],
            )
            return result
        result.update(values=values, refs=[v["id"] for v in values], focus=values[0]["row"])
        if len(values) == 1:
            v = values[0]
            unit = "元/股" if "每股" in key else "元"
            when, prior, base = (
                ("2025 年 6 月末", "上年末", "较上年末") if v["end"] else (DATE, "上年同期", "同比")
            )
            if v["before"]:
                prior += "（调整后）"
            s = f"{v['name']} {when}{key}为 {v['current']} {unit}，{prior}为 {v['prior']} {unit}。"
            if v["before"]:
                s += f"调整前为 {v['before']} {unit}。"
            if v["change"].endswith("%"):
                move = "下降" if v["change"].startswith("-") else "增长"
                s += f"{base}{move} {v['change'].lstrip('-')}。"
            else:
                s += f"原表列示的变动比例为“{v['change']}”。"
            result.update(mode="单家查数", summary=s)
            return result
        growth_filter = (
            re.search("增长|上升|增加|下降|下滑|减少|下跌|下行", q)
            if re.search("哪些|几家|多少家|列出", q)
            else None
        )
        by_growth = bool(
            growth_filter
            or re.search(
                "增速|增幅|增长率|降幅|同比.{0,4}(增长|下降|下滑|排名|最高|最低|为负|为正)", q
            )
        )
        if by_growth and any(not v["change"].endswith("%") for v in values):
            result.update(
                mode="证据不足", summary="部分公司的变动比例标为不适用，无法对全样本做增速排名。"
            )
            return result
        sortkey = "change" if by_growth else "current"
        low = bool(re.search("最低|最少|最小|降幅|倒数|从低到高", q))
        values.sort(key=lambda v: number(v[sortkey]), reverse=not low)
        result.update(refs=[v["id"] for v in values], mode="跨公司比较", growth=by_growth)
        label = key + ("增速" if by_growth else "")
        if (
            re.search("合计|加总|总共|总计|合起来|净利润总额", q)
            and not by_growth
            and "每股" not in key
        ):
            total = sum(number(v["current"]) for v in values)
            result["summary"] = f"{len(values)} 家公司的{key}合计 {total:,.2f} 元。"
            return result
        if growth_filter or re.search("为负|负数|小于0|低于零|为正|正数|大于0", q):
            positive = (
                bool(re.search("为正|正数|大于0|增长|上升|增加", q))
                if growth_filter
                else bool(re.search("为正|正数|大于0", q))
            )
            subset = [v for v in values if number(v[sortkey]) * (1 if positive else -1) > 0]
            lead = f"{len(values)} 家中有 {len(subset)} 家{label}为" + ("正" if positive else "负")
        else:
            m = re.search(r"(?:前|倒数|top)(\d+|[一二三四五六七八九十两])", q.lower())
            n = min(3, len(values))
            if m:
                token = m[1].replace("两", "二")
                n = min(
                    len(values),
                    int(token) if token.isdigit() else "零一二三四五六七八九十".index(token),
                )
            elif re.search("最|第一", q):
                n = 1
            subset = values[:n]
            lead = f"{label}{'最低' if low else '最高'}的 {n} 家" + ("依次为" if n > 1 else "是")
        for v in values:
            v["selected"] = v in subset
        names = "、".join(
            v["name"] + "（" + (v["change"] if by_growth else v["pretty"]) + "）" for v in subset
        )
        result["summary"] = (
            lead + ("，" if names and lead.endswith(("正", "负")) else "") + names + "。"
        )
        return result
