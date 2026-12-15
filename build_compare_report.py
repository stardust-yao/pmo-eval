"""build_compare_report.py — 多组分数对比 + 原文问题标注报告生成。

输入：strict_eval.evaluate 输出的 findings（含 reason）+ 各模型原文 + 原版分数。
输出：单文件 HTML——三组分数对比表（差值红绿着色）+ 每 case 左右两栏原文标注。

标注：问题段落统一红色高亮，悬停显示具体 reason（哪个词没解释／哪个指代不明）。
tooltip 用 JS 动态定位（clientWidth 不含滚动条 + 双向 clamp + 最高 z-index），
靠左/靠右/靠上/靠下都不会被视口边缘或旁边元素遮挡。

依赖：markdown（三方库）+ plaineval（soft-quality-eval 方法库，用于 source_units 句子切分）。
不依赖 LLM。

用法：
    python build_compare_report.py --scores models_scores.json \
        --orig orig_scores.json --dir models --out report.html

scores JSON 结构：
    { "<model>": { "<case>": {"score", "affected", "total", "problems",
                               "findings": [{"module","rule","g","quote","reason"}, ...]},
                   ... }, ... }
原文目录：--dir/<model>/<case>/out.md
"""
from __future__ import annotations

import argparse
import html as H
import json
import re
from pathlib import Path

import markdown

RED, REDBG = "#b3261e", "#fdecea"


def strip_md(s: str) -> str:
    return re.sub(r"[\*\#\>`\|]", "", s).strip()


def affected_spans(raw, rows, findings):
    """受影响区间（词→片段，句/语段→完整句），每个区间带去重后的 reason 列表。"""
    spans = []
    sent_by_g = {r["g"]: r for r in rows if r.get("g") is not None}
    for f in findings:
        g = f.get("g")
        reason = (f.get("reason") or "").strip()
        if f.get("module") == "familiarity" or g is None:
            q = strip_md(f.get("quote", ""))
            if " / " in q:
                q = q.split(" / ")[0].strip()
            if len(q) < 2:
                continue
            # 优先用 start/end（discover 词边界定位），否则 raw.find（会误定位到同词首现位置）
            if f.get("start") is not None and f.get("end") is not None:
                start, end = f["start"], f["end"]
            else:
                start = raw.find(q)
                if start < 0:
                    continue
                end = start + len(q)
            spans.append((start, end, reason))
        else:
            row = sent_by_g.get(g)
            if row:
                spans.append((row["start"], row["start"] + len(row["text"]), reason))
    spans.sort(key=lambda x: x[0])
    merged = []
    for s, e, r in spans:
        if merged and s < merged[-1][1]:
            ms, me, mrs = merged[-1]
            new = mrs + ([r] if r and r not in mrs else [])
            merged[-1] = (ms, max(me, e), new)
        else:
            merged.append((s, e, [r] if r else []))
    return merged


def annotate_red(raw, rows, findings):
    """给原文插入统一红色 <mark data-tip=reason>，返回 (annotated_md, 标注块数)。"""
    merged = affected_spans(raw, rows, findings)
    for start, end, reasons in sorted(merged, key=lambda x: -x[0]):
        tip = H.escape("；".join(reasons) if reasons else "问题段落")
        raw = (raw[:start]
               + f'<mark class="mk" data-tip="{tip}">{raw[start:end]}</mark>'
               + raw[end:])
    return raw, len(merged)


def diff_cell(d):
    if d > 0.005:
        return f'<td class="d up">+{d:.2f} ▲</td>'
    if d < -0.005:
        return f'<td class="d down">{d:.2f} ▼</td>'
    return '<td class="d flat">0.00 —</td>'


_TEMPLATE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
:root{{color-scheme:light;--fg:#202b36;--muted:#66727d;--stroke:#dbe1e6;--accent:#176678}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth;scroll-padding-top:16px}}
body{{margin:0;background:#f5f7f8;color:var(--fg);
font:15px/1.8 system-ui,-apple-system,"Microsoft YaHei",sans-serif}}
.layout{{max-width:1500px;margin:0 auto;display:grid;grid-template-columns:230px minmax(0,1fr);
gap:24px;padding:28px 22px}}
.sidebar{{position:sticky;top:16px;align-self:start;max-height:calc(100vh - 32px);
overflow:auto;padding-right:4px}}
.sidebar>p{{text-transform:uppercase;letter-spacing:1px;font-size:12px;color:var(--muted);margin:0 0 10px}}
.sidebar a{{display:block;color:var(--muted);text-decoration:none;padding:8px 10px;
border-left:2px solid transparent;font-size:12px;line-height:1.5}}
.sidebar a span{{display:block;font-size:13px;color:var(--fg)}}
.sidebar a:hover{{background:#fff;border-left-color:var(--accent);color:var(--accent)}}
main{{min-width:0}}h1{{font-size:23px;margin:0 0 4px}}
.sub{{color:var(--muted);font-size:13px;margin:0 0 14px}}
.legend{{display:flex;gap:14px;flex-wrap:wrap;margin:0 0 10px;font-size:12.5px;color:var(--muted)}}
.lg{{display:flex;align-items:center;gap:6px}}
.lg i{{width:12px;height:12px;border-radius:3px;display:inline-block;border:1px solid}}
.scorewrap{{background:#fff;border:1px solid var(--stroke);border-radius:8px;padding:16px 20px;margin:0 0 16px}}
.summary{{background:#fff;border:1px solid var(--stroke);border-radius:8px;padding:16px 20px;margin:0 0 16px;border-left:4px solid var(--accent)}}
.summary h2{{font-size:15px;margin:0 0 8px}}
.summary p{{font-size:13.5px;line-height:1.85;margin:0;color:var(--fg)}}
.summary b{{color:var(--accent)}}
.scorewrap h2{{font-size:15px;margin:0 0 2px}}
.scsub{{font-size:12.5px;color:var(--muted);margin:0 0 10px}}
.scsub .up{{color:#2f7d4f;font-weight:650}}
.scsub .down{{color:#b3261e;font-weight:650}}
.score{{width:100%;border-collapse:collapse;font-size:13px}}
.score th,.score td{{border:1px solid var(--stroke);padding:6px 10px;text-align:left}}
.score th{{background:#f1f3f4}}
.score td.n{{font-weight:650;color:#176678}}
.score td.o{{color:var(--muted);font-weight:650}}
.score td.d{{font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:650}}
.score td.d.up{{color:#2f7d4f}}
.score td.d.down{{color:#b3261e}}
.score td.d.flat{{color:var(--muted);font-weight:400}}
.case{{background:#fff;border:1px solid var(--stroke);border-radius:8px;margin:0 0 16px;
padding:18px 22px 22px;scroll-margin-top:16px}}
.case header{{display:flex;align-items:baseline;gap:10px;border-bottom:1px solid var(--stroke);
padding-bottom:10px;margin-bottom:12px}}
.case header .num{{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}}
.case h2{{font-size:15px;margin:0}}
.case h2 em{{font-style:normal;font-weight:400;color:var(--muted);font-size:13px;margin-left:4px}}
.pair{{display:grid;grid-template-columns:repeat(var(--cols,2),minmax(0,1fr));gap:16px}}
.col{{min-width:0;border:1px solid var(--stroke);border-radius:6px;overflow:hidden}}
.colhd{{display:flex;align-items:baseline;justify-content:space-between;gap:10px;
padding:8px 12px;background:#f1f3f4;border-bottom:1px solid var(--stroke);font-size:13px}}
.colhd .cscore{{color:var(--muted);font-size:12px;white-space:nowrap}}
.doc{{font-size:13.5px;line-height:1.8;padding:4px 12px 12px}}
.doc h1,.doc h2{{font-size:16px;margin:18px 0 8px}}
.doc h3,.doc h4{{font-size:14px;margin:14px 0 6px}}
.doc p{{margin:0 0 8px}}
.doc ul,.doc ol{{padding-left:20px;margin:6px 0 10px}}
.doc li{{margin:3px 0}}
.doc table{{width:100%;border-collapse:collapse;font-size:12.5px;margin:8px 0}}
.doc th,.doc td{{border:1px solid var(--stroke);padding:5px 8px;text-align:left;vertical-align:top}}
.doc th{{background:#f7f9fa}}
.doc code{{background:#f1f3f4;padding:1px 4px;border-radius:3px;font:12px/1.6 ui-monospace,monospace}}
.doc a{{color:var(--accent);word-break:break-all}}
.doc blockquote{{margin:8px 0;padding:2px 12px;border-left:3px solid var(--stroke);color:var(--muted)}}
.mk{{background:{redbg};border-bottom:2px solid {red};padding:0 2px;border-radius:2px;cursor:help}}
.mk-tip{{position:fixed;z-index:2147483647;background:#202b36;color:#fff;padding:9px 13px;
border-radius:6px;font-size:12.5px;line-height:1.6;max-width:400px;
box-shadow:0 6px 18px rgba(0,0,0,.22);pointer-events:none;font-weight:400}}
@media(max-width:1100px){{.pair{{grid-template-columns:1fr}}}}
@media(max-width:860px){{.layout{{grid-template-columns:1fr;display:block}}
.sidebar{{position:static;max-height:none;margin-bottom:16px}}}}
</style></head><body><div class="layout">
<nav class="sidebar"><p>10 CASES</p>{sidebar}</nav>
<main>
<h1>{title}</h1>
<p class="sub">{subtitle}</p>
<div class="legend"><span class="lg"><i style="background:{redbg};border-color:{red}"></i>问题段落（悬停看说明）</span></div>
{summary}
{score_table}
{sections}
</main></div>
<script>
(function(){{
  var tip = null;
  function show(mark){{
    var text = mark.getAttribute('data-tip');
    if(!text) return;
    hide();
    tip = document.createElement('div');
    tip.className = 'mk-tip';
    tip.textContent = text;
    document.body.appendChild(tip);
    var r = mark.getBoundingClientRect();
    var vw = document.documentElement.clientWidth;
    var vh = document.documentElement.clientHeight;
    var tw = tip.offsetWidth;
    var th = tip.offsetHeight;
    var left = r.left + r.width/2 - tw/2;
    left = Math.max(8, Math.min(left, vw - tw - 8));
    var top = r.top - th - 8;
    if(top < 8){{ top = r.bottom + 8; }}
    if(top + th > vh - 8){{ top = Math.max(8, vh - th - 8); }}
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
  }}
  function hide(){{
    if(tip){{ tip.remove(); tip = null; }}
  }}
  document.addEventListener('mouseover', function(e){{
    var mk = e.target.closest ? e.target.closest('.mk') : null;
    if(mk){{ hide(); show(mk); }}
  }});
  document.addEventListener('mouseout', function(e){{
    var mk = e.target.closest ? e.target.closest('.mk') : null;
    if(mk){{ hide(); }}
  }});
  window.addEventListener('scroll', hide, true);
}})();
</script>
</body></html>"""


def build_report(scores, orig_scores, model_dirs, model_labels, title, subtitle, out_path, summary=""):
    """生成对比报告 HTML。model_dirs: {model_key: 原文目录 Path}。"""
    cases = sorted(next(iter(scores.values())).keys())
    from plaineval.case.linguistics import source_units

    # 三组分数表（以原版为基准，差值红绿着色）+ 模型间对比列
    model_keys = list(scores.keys())
    pair_diff = len(model_keys) >= 2
    score_rows = []
    for case in cases:
        cells = "".join(f'<td class="n">{scores[m][case]["score"]:.2f}</td>'
                        for m in model_keys)
        o = orig_scores.get(case)
        o_cell = f'<td class="o">{o}</td>' if o is not None else '<td class="o">—</td>'
        d_cells = ""
        if o is not None:
            d_cells = "".join(diff_cell(scores[m][case]["score"] - o) for m in model_keys)
        if pair_diff:
            # 模型间对比：第 2 个模型 − 第 1 个模型
            d_cells += diff_cell(scores[model_keys[1]][case]["score"] - scores[model_keys[0]][case]["score"])
        score_rows.append(f'<tr><td>{case}</td>{cells}{o_cell}{d_cells}</tr>')
    avg = {m: sum(scores[m][c]["score"] for c in cases) / len(cases) for m in model_keys}
    head_cols = "".join(f'<th>{model_labels.get(m, m)}</th>' for m in model_keys)
    orig_head = "<th>原版</th>" if orig_scores else ""
    diff_cols = ""
    if orig_scores:
        diff_cols = "".join(f'<th>{model_labels.get(m, m)}−原版</th>' for m in model_keys)
    if pair_diff:
        diff_cols += f'<th>{model_labels.get(model_keys[1], model_keys[1])}−{model_labels.get(model_keys[0], model_keys[0])}</th>'
    score_table = (
        f'<div class="scorewrap"><h2>三组分数对比（总分 = 100 ×（1 − 受影响字数/回答总字数））</h2>'
        f'<p class="scsub">{" · ".join(f"{model_labels.get(m,m)} <b>{avg[m]:.2f}</b>" for m in model_keys)}'
        f'{(" · 原版 <b>%.2f</b>" % (sum(orig_scores[c] for c in cases)/len(cases))) if orig_scores else ""}'
        f' · <span class="up">▲ 分高 = 问题少</span> / <span class="down">▼ 分低 = 问题多</span></p>'
        f'<table class="score"><thead><tr><th>Case</th>{head_cols}'
        f'{orig_head}{diff_cols}</tr></thead>'
        f'<tbody>{"".join(score_rows)}</tbody></table></div>')

    # 每 case 左右两栏标注
    sidebar_items, sections = [], []
    for i, case in enumerate(cases, 1):
        sidebar_items.append(f'<a href="#{case}"><span>{i:02d}　{case}</span></a>')
        cols = []
        for m in model_keys:
            raw = (model_dirs[m] / case / "out.md").read_text(encoding="utf-8")
            rows = source_units(raw)
            findings = scores[m][case]["findings"]
            annotated, hits = annotate_red(raw, rows, findings)
            body = markdown.markdown(annotated, extensions=["tables", "fenced_code", "sane_lists"])
            sc = scores[m][case]
            cols.append(
                f'<div class="col"><div class="colhd"><b>{model_labels.get(m, m)}</b>'
                f'<span class="cscore">{sc["score"]:.2f} 分 · {hits} 处标注'
                f'（受影响 {sc["affected"]} 字）</span></div><div class="doc">{body}</div></div>')
        sections.append(
            f'<section class="case" id="{case}"><header><span class="num">{i:02d}</span>'
            f'<h2>{case}</h2></header><div class="pair" style="--cols:{len(model_keys)}">{"".join(cols)}</div></section>')

    html = _TEMPLATE.format(
        title=title, subtitle=subtitle, sidebar="".join(sidebar_items),
        score_table=score_table, sections="".join(sections),
        summary=(f'<div class="summary"><h2>结论摘要</h2><p>{summary}</p></div>' if summary else ""),
        red=RED, redbg=REDBG,
    )
    Path(out_path).write_text(html, encoding="utf-8")
    return out_path


def main():
    ap = argparse.ArgumentParser(description="多组分数对比 + 原文标注报告生成")
    ap.add_argument("--scores", required=True, help="评估结果 JSON（strict_eval 输出）")
    ap.add_argument("--orig", default="", help="原版分数 JSON {case: score}，可选")
    ap.add_argument("--dir", required=True, help="原文目录，内含 <model>/<case>/out.md")
    ap.add_argument("--labels", default="", help="模型显示名 JSON {model_key: 显示名}，可选")
    ap.add_argument("--out", default="report.html")
    ap.add_argument("--title", default="多模型对比报告")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--summary", default="", help="结论摘要 HTML 片段（可选，插入分数表之前）")
    args = ap.parse_args()

    scores = json.load(open(args.scores, encoding="utf-8"))
    orig = json.load(open(args.orig, encoding="utf-8")) if args.orig else {}
    labels = json.load(open(args.labels, encoding="utf-8")) if args.labels else {}
    root = Path(args.dir)
    model_dirs = {m: root / m for m in scores}
    out = build_report(scores, orig, model_dirs, labels, args.title, args.subtitle, args.out, args.summary)
    print(f"报告已生成 → {out}")


if __name__ == "__main__":
    main()
