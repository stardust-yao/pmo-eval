# -*- coding: utf-8 -*-
"""原文渲染：保留分段、加粗、序号、表格，同时挂上句子级标注"""
import re, sys
sys.path.insert(0, "/home/admin/work/plain-language-eval")
from plaineval.units import cjk_len, LINK, MD_HEAD, NOISE

SENT_KEEP = re.compile(r"(?<=[。！？])")
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫"


def demd(x):
    return re.sub(r"\*\*|__|`", "", x).replace("\ufeff", "").replace("", "")


def norm(x):
    return re.sub(r"\s+", "", demd(x))


def mnorm(x):
    """匹配用：去掉行首序号与句末标点（clean_units 切句时会丢弃句末标点）"""
    x = re.sub(r"^\d+[.、]", "", norm(x))
    return re.sub(r"[。！？；：,，.]+$", "", x)


def inline_md(t):
    """粗体 → <strong>，链接 → 纯文字，去掉残留装饰符"""
    t = LINK.sub(r"\1", t)
    t = re.sub(r"\[\[reply_to_current\]\]", "", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"__(.+?)__", r"<strong>\1</strong>", t)
    t = t.replace("**", "").replace("__", "")
    return t


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_only(t):
    return esc(t)


def _balanced(x):
    return (x.count("<span") == x.count("</span>")
            and x.count("<sup") == x.count("</sup>"))


def boldify(html):
    """加粗：只包裹内部标签配平的区间，保证嵌套合法"""
    out, i, marks = [], 0, [m.start() for m in re.finditer(r"\*\*", html)]
    if len(marks) >= 2:
        pos = 0
        for k in range(0, len(marks) - 1, 2):
            a, b = marks[k], marks[k + 1]
            if a < pos:
                continue
            inner = html[a + 2:b]
            if _balanced(inner) and "**" not in inner:
                out.append(html[pos:a])
                out.append("<strong>" + inner + "</strong>")
                pos = b + 2
        out.append(html[pos:])
        html = "".join(out)
    return html.replace("**", "").replace("__", "")


def inline_safe(t):
    """转义 + 加粗"""
    return boldify(esc(t))


def _place(core, st, en, word):
    """按词形校验位置；不符则按词重新查找"""
    if 0 <= st < en <= len(core) and core[st:en] == word:
        return st
    k = core.find(word)
    return k if k >= 0 else None


def mark_words(core, g, a1, a2_words=None, b7_words=None):
    """句内插入高频词标记、实体标记与 50 词窗口线"""
    items, taken = [], []
    # 1. A1 高频词
    for st, en, num, word in ((a1.get("words") or {}).get(str(g - 1)) or []):
        p = _place(core, st, en, word)
        if p is None:
            continue
        items.append((p, p + len(word), "w", num))
        taken.append((p, p + len(word)))
    # 2. A2 不熟悉词（证据不足/未解释）——先于实体，避免被实体占用
    for it in (a2_words or []):
        if it.get("g") != g:
            continue
        w = it.get("word", "")
        if not w:
            continue
        p = core.find(w)
        if p < 0:
            continue
        if any(p < y and x < p + len(w) for x, y in taken):
            continue
        items.append((p, p + len(w), "uf", it.get("kind", "")))
        taken.append((p, p + len(w)))
    # 3. B7 指代词词级高亮（含前文指代对象 target）——先于实体
    for it in (b7_words or []):
        if it.get("g") != g:
            continue
        w = it.get("word", "")
        if not w:
            continue
        p = core.find(w)
        if p < 0:
            continue
        if any(p < y and x < p + len(w) for x, y in taken):
            continue
        items.append((p, p + len(w), "ref", it.get("target", "")))
        taken.append((p, p + len(w)))
    # 4. 实体（后于指代词/不熟悉词，遇到重叠跳过）
    for st, en, word in ((a1.get("ents") or {}).get(str(g)) or []):
        p = _place(core, st, en, word)
        if p is None:
            continue
        if any(p < y and x < p + len(word) for x, y in taken):
            continue
        items.append((p, p + len(word), "e", None))
        taken.append((p, p + len(word)))
    # 5. 窗口线
    for gg, off in (a1.get("bounds") or []):
        if gg == g and 0 <= off <= len(core):
            items.append((off, off, "wm", None))
    if not items:
        return esc(core)
    items.sort(key=lambda x: (x[0], x[1]))
    html, cur = [], 0
    for st, en, kind, num in items:
        if st < cur:
            continue
        html.append(esc_only(core[cur:st]))
        if kind == "w":
            html.append(f"<span class='w' data-n='{num}'>{esc(core[st:en])}</span>"
                        f"<sup class='wn'>{CIRC[(num-1) % 12]}</sup>")
            cur = en
        elif kind == "e":
            html.append(f"<span class='e'>{esc(core[st:en])}</span>")
            cur = en
        elif kind == "uf":
            html.append(f"<span class='uf' data-kind='{num}'>{esc(core[st:en])}</span>")
            cur = en
        elif kind == "ref":
            html.append(f"<span class='ref' data-target='{esc(num)}'>{esc(core[st:en])}</span>")
            cur = en
        else:
            html.append("<span class='wm'></span>")
            cur = st
    html.append(esc_only(core[cur:]))
    return "".join(html)


def render(ver, units, ann, a1, side, blk_ann=None, a2_unf=None, b7_refs=None):
    """把语块渲染成保留原排版的 HTML；句子挂 data-g 与标注"""
    pats = [p for p in (a1.get("_pats") or [])]
    a2_words = (a2_unf or {}).get(side, [])
    b7_words = (b7_refs or {}).get(side, [])
    cur = 0                      # units 游标
    g_of = {}
    for i, u in enumerate(units):
        g_of.setdefault(mnorm(u), i + 1)
    used = {}
    out_blocks = []
    _uf_kind = {it.get("word"): it.get("kind", "") for it in a2_words if it.get("word")}

    def mark_uf(text):
        """对不熟悉词做词级高亮（用于表格等无句序的内容）"""
        esc_text = esc(text)
        for w in sorted(_uf_kind, key=len, reverse=True):
            if w in esc_text:
                esc_text = esc_text.replace(w, f"<span class='uf' data-kind='{_uf_kind[w]}'>{w}</span>")
        return esc_text

    def _mk(g, core, notes_lead=""):
        meta = ann.get(str(g), {})
        dims = " ".join(meta.keys())
        notes = " / ".join(x for v in meta.values() for x in v.get("notes", []) if x)
        # 区分问题（bad=红块）与正常（ok=绿块）的维度
        bad = " ".join(d for d, v in meta.items() if v.get("typ") == "bad")
        partial = " ".join(d for d, v in meta.items() if v.get("typ") == "partial")
        ok = " ".join(d for d, v in meta.items() if v.get("typ") == "ok")
        inner = boldify(mark_words(core, g, a1, a2_words, b7_words))
        return (notes_lead + f"<span class='s' data-side='{side}' data-g='{g}' "
                f"data-dims='{dims}' data-notes='{esc(notes)}' "
                f"data-partial='{partial}' data-bad='{bad}' data-ok='{ok}'>" + inner + "</span>")

    def sent_span(txt):
        """把一段文字按句切开，逐句挂 g"""
        nonlocal cur
        # 整行/整项优先匹配（列表项、无句末标点的短句）
        whole = txt.strip()
        if cjk_len(whole) >= 4:
            nw = mnorm(whole)
            for j in range(cur, min(cur + 6, len(units))):
                if mnorm(units[j]) == nw:
                    cur = j + 1
                    lead = re.match(r"^(\s*)", txt).group(1)
                    return _mk(j + 1, whole, lead)
        parts = [p for p in SENT_KEEP.split(txt) if p.strip()]
        if not parts:
            return inline_safe(txt)
        html = []
        for p in parts:
            p_lead = re.match(r"^(\s*)", p).group(1)
            core = p.strip()
            if cjk_len(core) < 4:
                html.append(boldify(esc(p)))
                continue
            n = mnorm(core)
            g = None
            for j in range(cur, min(cur + 6, len(units))):
                uj = mnorm(units[j])
                if uj == n or (len(n) > 14 and uj[:14] == n[:14]):
                    g = j + 1; cur = j + 1; break
            if g is None:
                g = g_of.get(n)
            if g is None:
                html.append(mark_uf(p))
                continue
            html.append(_mk(g, core, p_lead))
        return "".join(html)

    for blk in ver["blocks"]:
        segs, buf = [], []
        mode = None            # 'p' | 'ul' | 'ol' | 'table'
        rows = []

        def flush():
            nonlocal buf, mode, rows
            if mode == "table" and rows:
                w = max(len(r) for r in rows)
                body = []
                for ri, r in enumerate(rows):
                    cells = "".join(f"<td>{sent_span(c)}</td>" for c in r + [""] * (w - len(r)))
                    tag = "th" if ri == 0 else "td"
                    cells = "".join(f"<{tag}>{sent_span(c)}</{tag}>" for c in r + [""] * (w - len(r)))
                    body.append(f"<tr>{cells}</tr>")
                segs.append(f"<table class='mt'>{''.join(body)}</table>")
            elif mode in ("ul", "ol") and buf:
                tag = mode
                segs.append(f"<{tag}>" + "".join(f"<li>{sent_span(x)}</li>" for x in buf) + f"</{tag}>")
            elif mode == "p" and buf:
                segs.append("<p>" + "<br>".join(sent_span(x) for x in buf) + "</p>")
            buf, mode, rows = [], None, []

        for ln in blk["lines"]:
            s = ln.strip()
            if not s or NOISE.match(s):
                flush(); continue
            # 标题行：按 # 级别决定样式（## 及裸标题=大号，###+=子标题）
            m = re.match(r"^(#{1,6})\s+(.*)$", s)
            if m:
                lvl = len(m.group(1))
                htxt = m.group(2)
                flush()
                cls = "blktitle" if lvl <= 2 else "h5"
                segs.append("<div class='" + cls + "'>" + inline_safe(htxt) + "</div>")
                continue
            # 裸标题（无 # 前缀，sections 识别为标题）
            if norm(s) == norm(blk["title"]):
                flush()
                segs.append("<div class='blktitle'>" + inline_safe(s) + "</div>")
                continue
            if s.startswith("|") and s.count("|") >= 2:
                if mode != "table":
                    flush()
                mode = "table"
                rows.append([c.strip() for c in s.strip("|").split("|")])
                continue
            if re.match(r"^[-•*·]\s+", s):
                if mode != "ul":
                    flush()
                mode = "ul"; buf.append(re.sub(r"^[-•*·]\s+", "", s))
                continue
            m = re.match(r"^(\d+)[.、]\s*(.*)$", s)
            if m:
                if mode != "ol":
                    flush()
                mode = "ol"; buf.append(m.group(2))
                continue
            if mode not in (None, "p"):
                flush()
            mode = "p"; buf.append(s)
        flush()

        segs_html = "".join(segs)
        _bi = blk["i"]
        _bann = (blk_ann or {}).get(side, {}).get(str(_bi))
        _btyp = _bann.get("typ") if isinstance(_bann, dict) else _bann
        _bbad = "B1" if _btyp == "bad" else ""
        _bpar = "B1" if _btyp == "partial" else ""
        _bok = "B1" if _btyp == "ok" else ""
        _bnotes = " / ".join(_bann.get("notes", [])) if isinstance(_bann, dict) else ""
        out_blocks.append(
            f"<div class='blk c{blk.get('cls', blk.get('d', blk['i']) % 6)}' data-side='{side}' data-blk='{_bi}'"
            f" data-partial='{_bpar}' data-bad='{_bbad}' data-ok='{_bok}' data-notes='{esc(_bnotes)}'>"
            f"<div class='bh'><span class='bn'>{blk.get('d', blk['i'])}</span></div>"
            f"<div class='bb'>{segs_html}</div></div>")
    return "".join(out_blocks), cur, len(units)
