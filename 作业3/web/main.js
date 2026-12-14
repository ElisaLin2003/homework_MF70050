const $ = (id) => document.getElementById(id);
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const fmt = (x) => x.toLocaleString("en-US");
const link = (url, label) =>
  '<a href="' +
  esc(url) +
  '" target="_blank" rel="noopener">' +
  esc(label) +
  " ↗</a>";
const local = (c) => "/pdf/" + c.code + ".pdf#page=" + c.page;
const card = (title, suffix, inside) =>
  '<div class="card"><div class="head"><h2>' +
  title +
  "</h2>" +
  suffix +
  "</div>" +
  inside +
  "</div>";
const pad = (x) => '<div class="pad">' + x + "</div>";
const tag = (x) => '<span class="tag">' + esc(x) + "</span>";
const sub = (x) => '<span class="dim">' + esc(x) + "</span>";
const tone = (x) => (x.startsWith("-") ? "neg" : "green");
const num = (s) => Number(s.replaceAll(",", ""));
let library,
  qs,
  current,
  sequence = 0;
function tab(id) {
  for (const el of document.querySelectorAll("section"))
    el.hidden = el.id !== id;
  for (const el of document.querySelectorAll("nav button"))
    el.classList.toggle("on", el.dataset.page === id);
}
function grid(c, focus) {
  if (!c.rows) return '<div class="source">' + esc(c.text) + "</div>";
  const rows = c.rows
    .map((r, n) => {
      const cell = n < c.headers ? "th" : "td";
      return (
        '<tr class="' +
        (focus && r[0] === focus ? "sel" : "") +
        '">' +
        r
          .map((s, i) => {
            let span = "";
            if (cell === "th" && r[i + 1] === null && s === "上年同期")
              span = ' colspan="2"';
            if (cell === "th" && s === null && r[i - 1] === "上年同期")
              return "";
            if (cell === "th" && i === 0 && !s && n === 0) s = "项目";
            return "<" + cell + span + ">" + esc(s) + "</" + cell + ">";
          })
          .join("") +
        "</tr>"
      );
    })
    .join("");
  return '<div class="scroll"><table>' + rows + "</table></div>";
}
function proof(c) {
  return (
    '<div class="cap"><strong>' +
    esc(c.name) +
    "　" +
    esc(c.code) +
    "</strong>" +
    link(local(c), "查看 PDF 第 " + c.page + " 页") +
    "</div>" +
    '<div class="sub">2025 年半年度报告　/　' +
    esc(c.section.replace("节", "节 ")) +
    "　/　" +
    (c.table ? "表 " + c.table : "正文") +
    "</div>" +
    grid(c, current.focus) +
    '<div class="sourcefoot"><span>' +
    esc(c.id) +
    "</span><span>BM25 " +
    c.bm25.toFixed(2) +
    "</span><span>向量相似度 " +
    c.cosine.toFixed(3) +
    "</span>" +
    link(library.reports[c.name].url + "#page=" + c.page, "巨潮原文") +
    "</div>"
  );
}
function source(id) {
  const a = current,
    c = a.hits.find((x) => x.id === id) || a.hits[0];
  if (!c) return "";
  const more = a.hits.filter((x) => x.id !== c.id && x.name === c.name);
  const rows = more
    .map(
      (x, i) =>
        '<details><summary><span class="index">' +
        String(i + 2).padStart(2, "0") +
        "</span><b>第 " +
        x.page +
        " 页</b><span>" +
        esc(x.section.slice(3)) +
        "</span>" +
        sub(x.table ? "表格" : "正文") +
        "</summary>" +
        pad(proof(x)) +
        "</details>",
    )
    .join("");
  const title = a.refs.includes(c.id) ? "引用原文" : "相关片段";
  return (
    card(title, tag(c.table ? "表格还原" : "正文"), pad(proof(c))) +
    (rows
      ? '<div class="card"><details><summary><b>其他召回块</b>' +
        sub(c.name + " · 另 " + more.length + " 块") +
        "</summary>" +
        rows +
        "</details></div>"
      : "")
  );
}
function chart(a) {
  const eps = a.field.includes("每股");
  const ns = a.values.map((v) => num(v.current) / (eps ? 1 : 1e8));
  const min = Math.min(0, ...ns),
    max = Math.max(0, ...ns),
    scale = max - min || 1;
  const rows = a.values
    .map((v, i) => {
      let b = ns[i];
      const style =
        "left:" +
        (100 * (Math.min(b, 0) - min)) / scale +
        "%;width:" +
        (100 * Math.abs(b)) / scale +
        "%";
      return (
        '<button class="rank ' +
        (v.selected ? "picked" : "") +
        '" data-id="' +
        v.id +
        '"><span class="num">' +
        String(i + 1).padStart(2, "0") +
        "</span><span>" +
        esc(v.name) +
        '</span><span class="track"><i class="' +
        (b < 0 ? "minus" : "") +
        '" style="' +
        style +
        '"></i></span><b>' +
        b.toFixed(eps ? 4 : 2) +
        '</b><span class="' +
        tone(v.change) +
        '">' +
        esc(v.change) +
        '</span><span class="page">p. ' +
        v.page +
        " ›</span></button>"
      );
    })
    .join("");
  return (
    '<div class="rankhead"><span>#</span><span>公司</span><span>' +
    esc(a.field) +
    "（" +
    (eps ? "元/股" : "亿元") +
    "）</span><span>本期</span><span>" +
    (a.values[0].end ? "较上年末" : "同比") +
    "</span><span>出处</span></div>" +
    rows +
    '<div class="note">点击各行可查看对应原表。按原始数值排序，显示值四舍五入。</div>'
  );
}
function draw(a) {
  current = a;
  const v = a.values[0];
  let body = '<div class="answer">' + esc(a.summary) + "</div>";
  if (a.values.length === 1 && a.mode === "单家查数") {
    const eps = a.field.includes("每股");
    body +=
      '<div class="numbers"><div class="dim">' +
      esc(a.field) +
      (v.end ? " · 2025 年 6 月末" : " · 2025 年上半年") +
      '</div><div class="big">' +
      esc(v.current) +
      " <small>" +
      (eps ? "元 / 股" : "元") +
      '</small></div><div class="between"><span>' +
      (v.end ? "上年末" : "上年同期") +
      (v.before ? "（调整后）" : "") +
      "<b>" +
      v.prior +
      "</b></span><span>" +
      (v.end ? "较上年末" : "同比") +
      '<b class="' +
      tone(v.change) +
      '">' +
      esc(v.change) +
      "</b></span></div></div>";
  }
  if (a.values.length > 1 && a.mode === "跨公司比较") body += chart(a);
  if (a.refs.length === 1) {
    const c = a.hits.find((h) => h.id === a.refs[0]);
    body +=
      '<a class="cite" target="_blank" rel="noopener" href="' +
      local(c) +
      '">[1] ' +
      esc(c.name) +
      " · 2025 年半年报 · 第 " +
      c.page +
      " 页 ↗</a>";
  }
  let extra = "";
  if (a.refs.length === 1) {
    let c = a.hits.find((h) => h.id === a.refs[0]);
    extra = card(
      "检索过程",
      sub("公司内重排"),
      pad(
        '<div class="between"><b>' +
          esc(c.name) +
          '</b><span class="dim">BM25 第 ' +
          c.bm_rank +
          " 位　·　向量第 " +
          c.vec_rank +
          ' 位</span></div><div class="note">两路排名融合后，该块排第 ' +
          c.fusion_rank +
          " 位。" +
          (v
            ? "核对第二节表头和指标行，提取原表数值。"
            : "从相关段落选取与问题匹配的原句。") +
          "</div>",
      ),
    );
  }
  if (!a.hits.length) {
    $("res").innerHTML = card("提示", "", pad(body));
    return;
  }
  const text =
    a.count > 1 && v
      ? a.count + " 家公司 · " + a.hits.length + " 个候选块"
      : a.hits.length + " 个候选块";
  $("res").innerHTML =
    '<div class="stack">' +
    card(
      "回答",
      "<div>" + sub(text + "　") + tag(a.mode) + "</div>",
      pad(body),
    ) +
    extra +
    '</div><div class="stack" id="evidence"></div>';
  focusEvidence(
    a.values.find((x) => x.selected)?.id || a.refs[0] || a.hits[0].id,
  );
}
function focusEvidence(id, move = false) {
  $("evidence").innerHTML = source(id);
  for (const el of document.querySelectorAll(".rank"))
    el.classList.toggle("active", el.dataset.id === id);
  if (move && window.innerWidth <= 1040)
    $("evidence").scrollIntoView({ behavior: "smooth" });
}
async function ask(q) {
  if (!q.trim()) return;
  const k = ++sequence;
  tab("qa");
  $("q").value = q;
  for (const el of document.querySelectorAll("#examples button"))
    el.classList.toggle("active", qs[el.dataset.q] === q);
  $("res").classList.add("muted");
  try {
    const resp = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ q }),
    });
    if (!resp.ok) throw Error();
    const a = await resp.json();
    if (k === sequence) draw(a);
  } catch (err) {
    if (k === sequence)
      $("res").innerHTML =
        '<div class="card error">检索未能完成，请确认本地服务正在运行。</div>';
    console.error(err);
  } finally {
    if (k === sequence) $("res").classList.remove("muted");
  }
}
async function start() {
  library = await (await fetch("/about")).json();
  qs = await (await fetch("/questions.json")).json();
  const st = library.stats,
    total = (i) => fmt(st.reduce((s, r) => s + r[i], 0));
  $("stats").innerHTML =
    "<b>" +
    st.length +
    "</b> 家公司　 /　 <b>" +
    total(1) +
    "</b> 页全文　 /　 <b>" +
    total(3) +
    "</b> 个检索块";
  $("examples").innerHTML =
    "试试这些问题　" +
    [
      [0, "茅台营业收入"],
      [3, "迎驾贡酒追溯调整"],
      [4, "茅台现金流变动原因"],
      [7, "营收前三名"],
      [8, "经营现金流为负的公司"],
    ]
      .map(([n, t]) => '<button data-q="' + n + '">' + t + "</button>")
      .join("");
  $("catalog").innerHTML = st
    .map(([n, p, t, b]) => {
      const r = library.reports[n];
      return (
        '<div class="card pad"><h2>' +
        esc(n) +
        "　" +
        sub(r.code) +
        "</h2>" +
        sub(p + " 页　" + t + " 个表格区域　" + b + " 个检索块") +
        '<div class="between" style="margin-top:12px">' +
        link("/pdf/" + r.code + ".pdf", "阅读全文") +
        link(r.url, "巨潮资讯") +
        "</div></div>"
      );
    })
    .join("");
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.page) {
      tab(b.dataset.page);
      return;
    }
    if (b.dataset.q !== undefined) {
      ask(qs[b.dataset.q]);
      window.scrollTo(0, 0);
      return;
    }
    if (b.dataset.id) focusEvidence(b.dataset.id, true);
  });
  $("form").onsubmit = (e) => {
    e.preventDefault();
    ask($("q").value);
  };
  const t = await (await fetch("/results.json")).json();
  $("tests").innerHTML = t
    .map(
      (r, i) =>
        '<div class="card pad"><div class="between"><button class="testq" data-q="' +
        i +
        '">Q' +
        String(i + 1).padStart(2, "0") +
        "　" +
        esc(r.question) +
        "</button>" +
        (r.ok ? tag("通过") : '<b class="neg">未通过</b>') +
        "</div><p>实答　" +
        esc(r.summary) +
        "</p><p>核对　" +
        esc(r.check) +
        "</p></div>",
    )
    .join("");
  await ask(qs[0]);
}
start().catch((e) => {
  $("res").textContent = "请先完成索引构建并运行 evaluate.py。";
  console.error(e);
});
