# -*- coding: utf-8 -*-
"""汇总页：读 summary_data.json，生成说人话评估汇总 HTML"""
import json, os, statistics

os.chdir("/home/admin/work/pmo-qe-20261126")
rows = json.load(open("summary_data.json", encoding="utf-8"))

# ── 分析 ──
cases = sorted(set(r["cid"] for r in rows))
pa = {r["cid"]: r["score"] for r in rows if r["side"] == "a"}
pb = {r["cid"]: r["score"] for r in rows if r["side"] == "b"}
avg_a = round(statistics.mean(pa.values()), 1)
avg_b = round(statistics.mean(pb.values()), 1)
up = [c for c in cases if pb.get(c, 0) > pa.get(c, 0)]
down = [c for c in cases if pb.get(c, 0) < pa.get(c, 0)]
flat = [c for c in cases if pb.get(c, 0) == pa.get(c, 0)]
# 各维度问题数（有数据的 case 求和）
EVAL_DIMS = ["A2", "B1", "B5", "B7", "B8"]
dim_total_a = {d: 0 for d in EVAL_DIMS}
dim_total_b = {d: 0 for d in EVAL_DIMS}
for r in rows:
    for d in EVAL_DIMS:
        v = r[d]
        if v is not None:
            (dim_total_a if r["side"] == "a" else dim_total_b)[d] += v

# 类型前缀分组
def cat(cid):
    return cid.split("-")[1] if "-" in cid else cid
cat_cases = {}
for c in cases:
    cat_cases.setdefault(cat(c), []).append(c)

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def fmt(v):
    if v is None:
        return '<span class="na">待建清单</span>'
    return str(v)

def fmt_pct(v):
    if v is None:
        return '<span class="na">—</span>'
    return f"{v:.1f}%"

# 分数单元格 + 进步退步色
def score_cell(cid, side):
    r = next((x for x in rows if x["cid"] == cid and x["side"] == side), None)
    if not r:
        return '<td class="na">—</td>'
    s = r["score"]
    cls = ""
    return f'<td class="num {cls}">{s}</td>'

def delta(cid):
    if cid not in pb or cid not in pa:
        return ""
    d = pb[cid] - pa[cid]
    if d > 0:
        return f'<span class="up">+{d:g}</span>'
    elif d < 0:
        return f'<span class="down">{d:g}</span>'
    return '<span class="flat">0</span>'

# ── 表格行 ──
def case_row(cid):
    a = next((x for x in rows if x["cid"] == cid and x["side"] == "a"), None)
    b = next((x for x in rows if x["cid"] == cid and x["side"] == "b"), None)
    name = a2_name.get(cid, "")
    out = [f'<tr><td class="cid" rowspan="2">{esc(cid)}<div class="cname">{esc(name)}</div></td>']
    for side, r in (("旧版", a), ("新版", b)):
        if r is None:
            out.append('<td class="na" colspan="11">缺数据</td></tr><tr>')
            continue
        b5 = f'{r["B5"]}<sup class="cand" title="初筛候选数，待人工复核">初筛</sup>' if r["b5_src"] == "candidate" else str(r["B5"])
        cells = [f'<td class="ver">{side}</td>',
                 f'<td class="num score">{r["score"]}</td>',
                 f'<td class="num">{fmt(r["A2"])}</td>',
                 f'<td class="num">{r["B1"]}</td>',
                 f'<td class="num">{b5}</td>',
                 f'<td class="num">{r["B7"]}</td>',
                 f'<td class="num">{r["B8"]}</td>',
                 f'<td class="num">{r["A1_msttr"]:.3f}</td>',
                 f'<td class="num">{r["A3_len"]:.1f}</td>',
                 f'<td class="num">{fmt_pct(r["B2_pos"])}</td>',
                 f'<td class="num">{r["B3_cont"]:.3f}</td>',
                 f'<td class="num">{r["B4_blk"]}</td>']
        out.append("".join(cells) + "</tr><tr>")
    # 删掉最后一个多余的 <tr>
    out.pop()
    return "".join(out)

# a2_all 的 caseName
a2all = json.load(open("a2_all.json", encoding="utf-8"))
a2_name = {c: v.get("caseName", "") for c, v in a2all.items()}

# 生成明细表（每 case 两行：旧版/新版）
trs = []
for cid in cases:
    trs.append(case_row(cid))

# ── 结论（详细深入）──
# 各维度问题集中度：哪个维度问题最多
dim_rank = sorted(EVAL_DIMS, key=lambda d: -(dim_total_a[d] + dim_total_b[d]))
DIM_NAME = {"A2": "用词不熟悉", "B1": "覆盖缺失", "B5": "状态不清", "B7": "指代不清", "B8": "序数孤立"}
dim_desc = "、".join(f"{DIM_NAME[d]}（旧版累计 {dim_total_a[d]} / 新版累计 {dim_total_b[d]}）" for d in dim_rank)

# 分类统计
cat_stat = []
for c, cl in sorted(cat_cases.items()):
    a_avg = round(statistics.mean([pa[x] for x in cl if x in pa]), 1)
    b_avg = round(statistics.mean([pb[x] for x in cl if x in pb]), 1)
    cat_stat.append(f"{c} 类平均 旧版 {a_avg} / 新版 {b_avg}")

concl = f"""
<div class="concl">
<h2>整体结论</h2>
<p>共 {len(cases)} 个 case、{len(rows)} 个版本样本。整体分数：旧版平均 <b>{avg_a} 分</b>，新版平均 <b>{avg_b} 分</b>；{len(up)} 个 case 新版进步、{len(down)} 个退步、{len(flat)} 个持平。</p>
<p><b>问题集中度</b>：{dim_desc}。其中 B5「状态不清」因候选数为初筛结果（召回高、精度低），存在误报，需逐句复核后再定论；B1「覆盖缺失」和 A2「用词不熟悉」是较确定的扣分来源。</p>
<p><b>分类表现</b>：{('；'.join(cat_stat))}。</p>
<p class="note">注：A2 用词熟悉度 {sum(1 for r in rows if r['A2'] is None)} 个版本缺概念清单（L0-BRF-001-C001、L0-CON-004-C002），暂不计入 A2 扣分；B5 除 L0-PLN-001-C001 外均为初筛候选数，标注「初筛」。</p>
</div>
"""

# ── 分数总览卡片 ──
score_cards = ""
for cid in cases:
    name = a2_name.get(cid, "")
    score_cards += f"""
<div class="sc">
<div class="sc-name">{esc(cid)}</div>
<div class="sc-sub">{esc(name)}</div>
<div class="sc-nums"><span class="old">{pa.get(cid, '—')}</span> → <span class="new">{pb.get(cid, '—')}</span> {delta(cid)}</div>
</div>"""

html = f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>说人话评估汇总</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f6f4ee;color:#2b2822;
font:15px/1.7 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.wrap{{max-width:1400px;margin:0 auto;padding:28px 24px 80px;}}
h1{{font-size:24px;margin:0 0 6px;color:#191813;}}
.sub{{color:#7a746c;font-size:13px;margin:0 0 20px;}}
.rule{{background:#fff;border:1px solid #e4ddd0;border-radius:8px;padding:14px 18px;margin:0 0 22px;font-size:13px;color:#4d493f;}}
.rule b{{color:#191813;}}
.sc-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px;margin:0 0 26px;}}
.sc{{background:#fff;border:1px solid #e4ddd0;border-radius:8px;padding:10px 14px;}}
.sc-name{{font:600 13px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#191813;}}
.sc-sub{{font-size:11.5px;color:#a39b8c;margin:1px 0 6px;}}
.sc-nums{{font-size:13px;}}
.sc-nums .old{{color:#8a3a1e;font-weight:600;}}
.sc-nums .new{{color:#2f5d3a;font-weight:600;}}
.up{{color:#2f7d4f;font-weight:600;margin-left:6px;}}
.down{{color:#a32b2b;font-weight:600;margin-left:6px;}}
.flat{{color:#a39b8c;font-weight:600;margin-left:6px;}}
.concl{{background:#fff;border:1px solid #e4ddd0;border-radius:8px;padding:18px 22px;margin:0 0 26px;}}
.concl h2{{font-size:17px;margin:0 0 10px;color:#191813;}}
.concl p{{font-size:13.5px;line-height:1.9;color:#3c3931;margin:0 0 10px;}}
.concl .note{{font-size:12px;color:#a39b8c;}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:12.5px;}}
th,td{{border:1px solid #e4ddd0;padding:6px 8px;text-align:center;}}
th{{background:#efe9dc;font-weight:600;color:#4d493f;font-size:12px;}}
th.grp{{background:#e4ddd0;}}
td.cid{{text-align:left;font-weight:600;color:#191813;font-family:ui-monospace,Menlo,monospace;font-size:11.5px;}}
.cname{{font-size:11px;color:#a39b8c;font-weight:400;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
td.ver{{font-size:11.5px;color:#7a746c;}}
td.score{{font-weight:700;color:#2f5d3a;}}
td.num{{font-variant-numeric:tabular-nums;}}
.na{{color:#c0b9aa;font-size:11px;}}
sup.cand{{font-size:9px;color:#c07a2b;cursor:help;}}
</style></head><body>
<div class="wrap">
<h1>PMO Agent「说人话」评估汇总</h1>
<p class="sub">扣分制 · 只看评估项 A2/B1/B5/B7/B8 · 生成于 2026-11-30</p>
<div class="rule"><b>打分规则：</b>总分 = 100 − Σ(问题维度的维度分) − Σ(问题数 × 细项分)。维度分 A2=10、B1=10、B5=15、B7=5、B8=5（维度出问题即扣）；细项分每条问题 2 分；问题跨维度越多扣越多。基线项（A1 词汇多样性、A3 句法、B2 答案定位、B3 集中度、B4 层级）只看数值、不参与打分。</div>

<h2 style="font-size:18px;margin:0 0 12px;color:#191813;">分数总览（旧版 → 新版）</h2>
<div class="sc-grid">{score_cards}</div>

{concl}

<h2 style="font-size:18px;margin:0 0 12px;color:#191813;">明细表</h2>
<table>
<thead>
<tr>
<th rowspan="2" style="min-width:150px">Case</th>
<th rowspan="2">版本</th>
<th rowspan="2">分数</th>
<th colspan="5" class="grp">评估项（问题绝对值数量）</th>
<th colspan="5" class="grp">基线（指标数值）</th>
</tr>
<tr>
<th>A2<br>不熟悉词</th><th>B1<br>覆盖</th><th>B5<br>状态</th><th>B7<br>指代</th><th>B8<br>序数</th>
<th>A1<br>MSTTR50</th><th>A3<br>句长均值</th><th>B2<br>铺垫%</th><th>B3<br>延续率</th><th>B4<br>语块数</th>
</tr>
</thead>
<tbody>
{''.join(trs)}
</tbody>
</table>
</div>
</body></html>"""

out = "summary.html"
open(out, "w", encoding="utf-8").write(html)
print("已生成", out, len(html), "字节")
