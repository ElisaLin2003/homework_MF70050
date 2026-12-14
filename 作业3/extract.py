"""逐页保存可审计的全文和二维表，并按章节生成检索块。"""

import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf as fitz

DATA = Path("data")
REPORTS = json.loads(Path("reports.json").read_text("utf8"))
SECTION = re.compile(
    r"第[一二三四五六七八九十]+节(?:重要提示、目录和释义|释义|公司简介和主要财务指标|管理层讨论与分析|公司治理、环境和社会|重要事项|股份变动及股东情况|债券相关情况|财务报告)"
)


def compact(s):
    return re.sub(r"\s+", "", s or "")


def page_events(page):
    # 以行中心点过滤已落在表格内部的文字，防止同一行被二次索引。
    tables, events = [], []
    for t in page.find_tables().tables:
        if t.col_count < 2:
            continue
        rows = [[compact(c) if c is not None else None for c in r] for r in t.extract()]
        if not any(any(r) for r in rows):
            continue
        tables.append(dict(bbox=t.bbox, rows=rows))
        events.append((t.bbox[1], "table", len(tables)))
    for b in page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)[
        "blocks"
    ]:
        lines = []
        for line in b.get("lines", []):
            x, y, x2, y2 = line["bbox"]
            s = compact("".join(z["text"] for z in line["spans"]))
            if not s or (y < 65 and re.search(r"2025年半年度报告(全文)?$", s)):
                continue
            if y > page.rect.height * 0.89 and re.fullmatch(r"\d+(/\d+)?", s):
                continue
            if any(
                a <= (x + x2) / 2 <= c and u <= (y + y2) / 2 <= v
                for a, u, c, v in (t["bbox"] for t in tables)
            ):
                continue
            lines.append((y, s))
        if lines:
            s = "".join(z[1] for z in lines)
            if s.endswith("第二节公司简介和主要财务指标") and not s.startswith("第二节"):
                events.append((lines[0][0], "text", s.split("第二节")[0]))
                events.append((lines[-1][0], "text", "第二节公司简介和主要财务指标"))
            else:
                events.append((lines[0][0], "text", s))
    return sorted(events), tables


def table_parts(rows, previous):
    """不拆单行。保留首行、常见多层表头和本报告期末子表头。"""
    lead = rows[0]
    continued = (
        previous
        and len(previous[0]) == len(lead)
        and any(re.search(r"\d,\d{3}", c or "") for c in lead[1:])
    )
    if continued:
        head, start = previous, 0
    elif len(rows) > 1 and not any(re.search(r"\d,\d{3}", c or "") for c in lead[1:]):
        start = 2 if any(c in ("调整后", "调整前") for c in rows[1]) else 1
        head = rows[:start]
    else:
        head, start = [], 0
    body = []
    for i, row in enumerate(rows[start:], start):
        if "本报告期末" in row and not row[0]:
            if body:
                yield head, body
            head, body = [row], []
            continue
        if not body and head and any(c in ("调整前", "调整后") for c in row):
            head = head + [row]
            continue
        if body and sum(len(c or "") for r in body + [row] for c in r) > 330:
            yield head, body
            body = []
        body.append(row)
    if head or body:
        yield head, body


def extract(report):
    code, name = report["code"], report["name"]
    doc = fitz.open(DATA / "pdf" / (code + ".pdf"))
    chunks, pages, chapters = [], [], []
    section, previous = "封面与重要提示", None
    for page in doc:
        no = page.number + 1
        events, tables = page_events(page)
        pages.append(dict(page=no, text=page.get_text(), tables=tables))
        buffer = ""
        seq = 0

        def emit(s, **kw):
            nonlocal seq
            if not s:
                return
            seq += 1
            chunks.append(
                dict(
                    id=f"{code}-P{no:03}-{seq:02}",
                    code=code,
                    name=name,
                    page=no,
                    section=section,
                    text=s,
                    **kw,
                )
            )

        last_head = None
        for y, typ, obj in events:
            if typ == "table":
                emit(buffer)
                buffer = ""
                rows = tables[obj - 1]["rows"]
                prev = previous if obj == 1 and y < 150 else None
                for head, body in table_parts(rows, prev):
                    matrix = head + body
                    s = "\n".join(" | ".join(c or "" for c in r) for r in matrix)
                    emit(s, table=obj, rows=matrix, headers=len(head))
                    last_head = head
            else:
                match = SECTION.match(obj)
                if match and "..." not in obj and "……" not in obj and no > 1 and len(obj) < 100:
                    emit(buffer)
                    buffer = ""
                    section = match.group()
                    chapters.append((no, section))
                for piece in re.split(r"(?<=[。！？])", obj):
                    if not piece:
                        continue
                    if len(piece) + len(buffer) > 330:
                        emit(buffer)
                        buffer = ""
                    while len(piece) > 360:
                        emit(piece[:340])
                        piece = piece[310:]
                    buffer += piece
                if buffer:
                    buffer += "\n"
        emit(buffer.strip())
        previous = last_head
    for folder, items in [("pages", pages), ("parts", chunks)]:
        (DATA / folder / (code + ".jsonl")).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items), "utf8"
        )
    return name, len(pages), sum(len(p["tables"]) for p in pages), len(chunks), chapters


if __name__ == "__main__":
    for folder in ("pages", "parts"):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        stats = list(pool.map(extract, REPORTS))
    assert all(len(x[4]) == 8 for x in stats), stats
    with (DATA / "chunks.jsonl").open("w", encoding="utf8") as f:
        for rep, st in zip(REPORTS, stats):
            print(st, flush=True)
            f.write((DATA / "parts" / (rep["code"] + ".jsonl")).read_text("utf8"))
    (DATA / "stats.json").write_text(json.dumps(stats, ensure_ascii=False), "utf8")
