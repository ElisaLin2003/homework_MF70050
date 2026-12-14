"""冻结题集，逐题重新提问。下列对照值仅用于评分，问答服务不加载本模块。"""

import json
import re
from decimal import Decimal
from pathlib import Path

import pymupdf as fitz

from qa import REPORTS, Engine

# 对照第二节原表录入。依次为营收页、营业收入、经营现金流页、经营现金流净额，单位元。
CONTROL = {
    "贵州茅台": (5, "89,389,354,416.84", 5, "13,119,061,031.33"),
    "山西汾酒": (5, "23,963,969,151.59", 5, "5,980,102,739.72"),
    "泸州老窖": (7, "16,453,732,904.65", 7, "6,064,470,030.15"),
    "洋河股份": (7, "14,795,651,340.14", 7, "616,044,153.37"),
    "今世缘": (5, "6,950,338,546.11", 5, "1,075,151,797.42"),
    "迎驾贡酒": (5, "3,160,331,278.53", 5, "316,646,801.16"),
    "舍得酒业": (5, "2,701,201,938.60", 6, "67,367,446.31"),
    "口子窖": (5, "2,530,980,655.68", 5, "-382,934,622.95"),
    "老白干酒": (5, "2,481,485,505.53", 5, "-45,801,526.78"),
    "金徽酒": (7, "1,759,457,579.86", 7, "321,073,025.90"),
    "水井坊": (5, "1,497,801,534.15", 5, "-505,402,972.27"),
    "伊力特": (5, "1,070,249,800.78", 5, "-212,163,720.76"),
}
# 期望公司、PDF 物理页、原页锚点、答案必含的信息、判读
RUBRIC = [
    (
        "贵州茅台",
        5,
        ["营业收入", "89,389,354,416.84", "9.10"],
        ["89,389,354,416.84", "增长 9.10%"],
        "查营业收入，不能用管理层讨论中的营业总收入代替。",
    ),
    (
        "洋河股份",
        7,
        ["4,343,649,032.11", "-45.34%"],
        ["4,343,649,032.11", "下降 45.34%"],
        "核对归母行和同比方向，排除紧邻的扣非行。",
    ),
    (
        "舍得酒业",
        6,
        ["67,367,446.31", "-20,553,173.30"],
        ["67,367,446.31", "-20,553,173.30"],
        "表头在第 5 页，续表在第 6 页。两个期间一正一负。",
    ),
    (
        "迎驾贡酒",
        5,
        ["3,785,405,284.83", "3,802,684,482.59"],
        ["调整前为 3,785,405,284.83", "调整后）为 3,802,684,482.59"],
        "按双层表头核对调整前后两列，不能按问题中的先后顺序配数。",
    ),
    (
        "贵州茅台",
        7,
        ["吸收集团公司成员单位存款减少", "存放中央银行法定准备金和不可提前支取的同业存款增加"],
        ["成员单位存款减少", "法定准备金", "不可提前支取的同业存款增加"],
        "管理层解释涉及吸收存款减少、准备金及特定同业存款增加。",
    ),
    (
        "泸州老窖",
        9,
        ["五码合一", "经销商门户系统上线运行", "营销服务平台搭建运营"],
        ["五码合一", "全国推广", "经销商门户系统上线", "营销服务平台搭建运营"],
        "核对活动范围及两个平台的上线、运营情况。",
    ),
    (
        "水井坊",
        5,
        ["宴席等传统消费场景持续承压", "收入下滑对利润造成的影响更为显著"],
        ["商务宴请", "宴席", "收入同比下降", "毛利率较高"],
        "核对消费场景、收入下降及高毛利对利润降幅的影响。",
    ),
    (
        None,
        None,
        [],
        ["贵州茅台", "山西汾酒", "泸州老窖"],
        "用 12 家营业收入原值排序，前三名依次为贵州茅台、山西汾酒、泸州老窖。",
    ),
    (
        None,
        None,
        [],
        ["老白干酒", "口子窖", "水井坊", "伊力特"],
        "核对 12 个本期数的符号。只筛现金流净额为负的公司，不看同比。",
    ),
    (
        "贵州茅台",
        28,
        ["91,093,762,553.97", "89,389,354,416.84", "利息收入", "1,704,408,137.13"],
        ["1,704,408,137.13", "利息收入"],
        "第 28 页合并利润表中两项相减，差额为利息收入 1,704,408,137.13 元。",
    ),
]


def verify(name, page, anchors):
    with fitz.open("data/pdf/" + REPORTS[name]["code"] + ".pdf") as d:
        s = re.sub(r"\s+", "", d[page - 1].get_text())
        assert all(a in s for a in anchors), (name, page, anchors)


def link(name, page):
    return f"[{name} p.{page}]({REPORTS[name]['url']}#page={page})"


def run():
    engine = Engine()
    questions = json.loads(Path("questions.json").read_text("utf8"))
    assert len(questions) == len(RUBRIC) == 10
    assert Decimal("91093762553.97") - Decimal("89389354416.84") == Decimal("1704408137.13")
    records = []
    for n, (q, (name, page, anchors, expect, note)) in enumerate(zip(questions, RUBRIC), 1):
        ans = engine.ask(q)
        cited = [c for c in ans["hits"] if c["id"] in ans["refs"]]
        ok = all(k in ans["summary"] for k in expect)
        if name:
            verify(name, page, anchors)
            sources = [(name, page)]
            ok &= any(
                c["page"] == page
                and c["name"] == name
                and all(k in re.sub(r"\s+", "", c["text"]) for k in anchors)
                for c in cited
            )
        else:
            j = 0 if n == 8 else 2
            sources = [(k, x[j]) for k, x in CONTROL.items()]
            for k, x in CONTROL.items():
                verify(k, x[j], [x[j + 1]])
            ok &= {v["name"]: (v["page"], v["current"]) for v in ans["values"]} == {
                k: (x[j], x[j + 1]) for k, x in CONTROL.items()
            }
            selected = [v["name"] for v in ans["values"] if v["selected"]]
            ok &= selected == expect if n == 8 else set(selected) == set(expect)
            ok &= sorted((c["name"], c["page"]) for c in cited) == sorted(sources)
            ok &= {k for k in CONTROL if k in ans["summary"]} == set(expect)
        why = "通过。" + note if ok else "未通过。" + note
        if not ok and name and all(c["page"] != page for c in ans["hits"]):
            why += " 召回的前五块均未命中目标页。"
        if not ok and n == 10:
            why += " 营业收入和营业成本附注排在前面，系统也没有自动完成差额计算。"
        record = dict(n=n, ok=ok, expected=expect, check=why, sources=sources, **ans)
        records.append(record)
        print(f"Q{n:02}", ok, ans["mode"], ans["summary"][:46])
    out = Path("evaluation")
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), "utf8")
    md = [
        "# 10 题实测记录",
        "",
        f"共 {sum(r['ok'] for r in records)} / 10 题通过。题目和对照值来自同一批材料，属于开发样例。没有独立盲测。",
        "",
        "使用同一问答入口，对命名公司先过滤，对全景题逐家公司检索。每家公司保留重排后的前 5 块。下列粗体块用于作答，点击对照页可查原件。完整原文、两路分数和排名见 [results.json](results.json)。",
        "",
        "数值题核对原表数值、符号、期间与引用。解释题要求原文要点和证据块均命中。全景题还要核对 12 家的本期数与来源、排名或筛选集合。未生成答案计错。",
        "",
    ]
    for r in records:
        md += [
            f"## Q{r['n']:02}　{r['question']}",
            "",
            f"**实答**　{r['summary']}",
            "",
            "**判读**　" + r["check"],
            "",
            "**对照原页**　" + " · ".join(link(*x) for x in r["sources"]),
            "",
            "| 公司 | 召回块（按返回顺序） |",
            "|---|---|",
        ]
        for name in dict.fromkeys(x["name"] for x in r["hits"]):
            ids = [x["id"] for x in r["hits"] if x["name"] == name]
            md.append(
                "| "
                + name
                + " | "
                + " · ".join("**" + k + "**" if k in r["refs"] else k for k in ids)
                + " |"
            )
        md += [""]
    (out / "评测记录.md").write_text("\n".join(md), "utf8")


if __name__ == "__main__":
    run()
