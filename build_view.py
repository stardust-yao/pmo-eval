# -*- coding: utf-8 -*-
"""生成单 case 交互页（自包含 HTML）"""
import json, os, re, sys
sys.path.insert(0, "/home/admin/work/plain-language-eval")
os.chdir("/home/admin/work/pmo-qe-20261126")
from plaineval.core import run_case
from render_md import render as render_md_blocks

D = json.load(open("view_data.json", encoding="utf-8"))
R = run_case(f"cases/{D['cid']}")
A, B = R["A"], R["B"]
C = R.get("C")
A2 = json.load(open("a2_all.json", encoding="utf-8"))[D["cid"]]["versions"]
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫"
# 句子维度说明（side → g → dim → note），悬浮只显示当前选中维度
NOTES_JS = json.dumps(
    {s: {g: {d: " / ".join(v.get("notes", [])) for d, v in dims.items() if v.get("notes")}
         for g, dims in side.items()}
     for s, side in D["ann"].items()},
    ensure_ascii=False)

# 语块语义归类：同类语块三版同色（按块标题关键词）
def _cls(title):
    t = title or ""
    if any(k in t for k in ("阶段", "推进", "时间", "计划", "路线")):
        return 0
    if any(k in t for k in ("依赖", "先后", "容量", "前置")):
        return 1
    if any(k in t for k in ("资源", "人手", "协作", "分工", "人员")):
        return 2
    if any(k in t for k in ("范围", "减范围", "做不完", "减")):
        return 3
    if any(k in t for k in ("控制", "收口", "复核", "验收", "复测")):
        return 4
    return 5

for _side in ("A", "B", "C"):
    for _b in D[_side]["blocks"]:
        _b["cls"] = _cls(_b["title"])

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

DIMS = [("A1", "词汇多样性", "基线"), ("A2", "用词熟悉度", "评估"), ("A3", "句法", "基线"),
        ("B1", "覆盖", "评估"), ("B2", "答案定位", "基线"), ("B3", "集中度", "基线"),
        ("B4", "层级形态", "基线"), ("B5", "状态与推理", "评估"),
        ("B7", "指代", "评估"), ("B8", "数量自述", "评估")]
ROLE = {d: r for d, _, r in DIMS}
# 指标级术语解释（加在每个指标行旁，hover 显示）
METRIC = {
    "词次（篇幅）": "正文总词数（token 数），反映篇幅长短，不是语言质量指标。",
    "词型": "不重复词的数量，反映用词丰富度；词型越接近词次，用词越不重复。",
    "MSTTR-50": "每 50 词窗口的「词型÷词次」比的平均值，取值 0~1，越高用词越不重复，不受篇幅长短影响。",
    "完整词段 / 尾部丢弃": "按 50 词切窗口：完整窗口数，与尾部不足 50 词被丢弃的词数（丢弃部分不参与 MSTTR）。",
    "判读的领域概念": "本轮回答里被提取出来做熟悉度判断的领域概念总数。",
    "问题原文里已出现": "概念在用户的问题原文里已经出现过，读者已知，无需再解释。",
    "回答里已作解释": "正文对该概念给出了定义或例子，读者能从回答本身理解。",
    "项目资料里已用过": "项目材料里出现过同词，按「材料同词＝熟悉」规则判为熟悉。",
    "不熟悉词": "在项目材料与成员对话中均无同词记录、正文也未解释，读者可能无法理解的领域词（去重后计数）。",
    "作者句数": "正文切出的句子总数。",
    "句长均值": "每句平均字数，越短越口语化。",
    "句长 P90": "90% 的句子不超过这个长度，反映长句的严重程度。",
    "每句 T-unit 数": "每句平均含几个最小终结单位（T-unit），越接近 1 越接近口语短句。",
    "每 T-unit 从句数": "每个 T-unit 平均含几个从句，越高书面化程度越高。",
    "实质内容首次出现位置": "请求里的实质要求（阶段、关键工作等）第一次出现在全文的百分比位置，越小越靠前。",
    "进入正题前的铺垫": "回答在进入实质内容前铺垫了多少字 = 实质内容首次出现位置 × 全文字符数；越小越直接切入主题。",
    "「先不创建任务」声明位置": "该要求首次声明的位置；0% 表示在开头段即声明。",
    "延续率": "相邻两句共享实体（人名、文件、任务等名词）的比例，越高衔接越紧密。",
    "完全零共享句占比": "相邻两句完全不共享实体的句对占比，越低衔接越紧密，是延续率的反面读数。",
    "指称距离": "同一对象再次被提及时，中间隔了多少句；间隔越短读者越不容易跟丢。",
    "主题词平均集中度": "每个高频主题词在各语块分布的平均集中程度（0~1），越高说明同一主题词越集中在少数语块。",
    "跨一半以上语块的主题词数": "散落到一半以上语块的高频主题词个数，越多说明主题被拆散到全篇。",
    "语块数": "正文被标题切成的语块数量，反映切分细度。",
    "语块字数中位数": "每个语块字数的中位数，反映单块容量大小。",
    "条目数 / 平均字数": "列表条目总数与每条平均字数，反映「标签式短条」还是「成段长条」。",
    "列表项占比": "列表条目字数占正文总字数的比例，越高越接近标签式列举。",
    "标题层级深度": "用了几个层级的标题（如 H2+H3 为 2 层）；1 层表示平铺、无层级嵌套。",
    "数量声明数": "正文里「共 N 项 / N 个 / N 层」这类数量声明出现的次数。",
    "声明与列举不一致": "声明的数量与实际列出的数量对不上的次数。",
    "序数回指": "正文里「第 N 层 / 第一步」这类序数引用的次数；若后文没有对应列举，即为孤立序数。",
    "序数回指不一致": "「第 N 层 / 第 N 项」这类序数引用，与实际层数/项数对不上的次数。",
}

def _tip(term):
    ex = METRIC.get(term, "")
    if not ex:
        return ""
    return f'<span class="tip" data-tip="{esc(ex)}">ⓘ</span>'

def render_sents(ver, a1, side):
    """把句子渲染成带标注元素的 span"""
    if side == "a":
        ann = D["ann"]["a"]
    else:
        ann = D["ann"]["b"]
    out = []
    for blk in ver["blocks"]:
        body = []
        for s in blk["sents"]:
            g = s["g"]
            text = s["t"]
            meta = ann.get(str(g), {})
            dims = " ".join(meta.keys())
            notes = " / ".join(n for v in meta.values() for n in v.get("notes", []) if n)
            # 插入点：词（区间）与众数窗口（点）
            items = []
            ws = (a1.get("words") or {}).get(str(g - 1)) or (a1.get("words") or {}).get(g - 1) or []
            for st, en, num in ws:
                if 0 <= st < en <= len(text):
                    items.append((st, en, "w", num))
            for gg, off in (a1.get("bounds") or []):
                if gg == g and 0 <= off <= len(text):
                    items.append((off, off, "wm", None))
            items.sort(key=lambda x: (x[0], x[1]))
            html, cur = [], 0
            for st, en, kind, num in items:
                if st < cur:
                    continue
                html.append(esc(text[cur:st]))
                if kind == "w":
                    html.append(f"<span class='w' data-n='{num}'>{esc(text[st:en])}</span>"
                                f"<sup class='wn'>{CIRC[(num-1) % 12]}</sup>")
                    cur = en
                else:
                    html.append("<span class='wm'></span>")
                    cur = st
            html.append(esc(text[cur:]))
            cls = "s" + (" hit" if dims else "")
            body.append(f"<span class='{cls}' data-side='{side}' data-g='{g}' "
                        f"data-dims='{dims}' data-notes='{esc(notes)}'>{''.join(html)}</span>")
        num = blk["i"]
        out.append(f"<div class='blk c{num % 6}'><div class='bh'><span class='bn'>{num if num else '0'}</span>"
                   f"{esc(blk['title'])}</div><div class='bb'>{''.join(body)}</div></div>")
    return "".join(out)

# ── 面板
def tbl(head, rows, cls=""):
    h = "".join(f"<th class='{('num' if i else '')}'>{esc(x)}</th>" for i, x in enumerate(head))
    b = "".join("<tr>" + "".join(f"<td class='{('num' if i else '')}'>{v}</td>"
                                 for i, v in enumerate(r)) + "</tr>" for r in rows)
    return f"<table class='{cls}'><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"

def locate(side, g, label):
    return (f"<li class='it' data-side='{side}' data-g='{g}'><span class='tm'>{side.upper()}</span>"
            f"<span class='tx'>{label}</span><span class='go'>定位 →</span></li>")

# ── 数据准备 ──
a1a, a1b, a1c = D["a1"]["a"], D["a1"]["b"], D["a1"]["c"]

_a2a = A2["v1.1.1"]; _a2b = A2["v1.1.2"]; _a2c = A2.get("Copilot")
# 不熟悉词 = 证据不足 + 未解释（证据不足都按不熟悉处理，都是问题，仅计数去重）
_iev_a = _a2a.get("insufficientEvidenceList", []) + _a2a.get("未解释清单", [])
_iev_b = _a2b.get("insufficientEvidenceList", []) + _a2b.get("未解释清单", [])
_iev_c = (_a2c.get("insufficientEvidenceList", []) if _a2c else []) + (_a2c.get("未解释清单", []) if _a2c else [])
# 未解释清单单独保留（材料无记录 + 正文未解释 + 需专业背景，是更确定的不熟悉）
_la = _a2a.get("未解释清单", []); _lb = _a2b.get("未解释清单", []); _lc = _a2c.get("未解释清单", []) if _a2c else []

# 不熟悉词去重：共享同一「陌生核心词」的复合词计 1 个概念（展示全暴露，计数不重复）。
# 「决策关口/可行性关口/进度关口/结论关口」→「关口」；「高依赖Case/低依赖Case」→「依赖Case」。
def _iev_cores(words):
    cores = []
    for w in words:
        if w.endswith("关口") and w != "关口":
            core = "关口"
        elif w in ("高依赖Case", "低依赖Case"):
            core = "依赖Case"
        else:
            core = w
        if core not in cores:
            cores.append(core)
    return cores

_ievc_a = _iev_cores(_iev_a); _ievc_b = _iev_cores(_iev_b); _ievc_c = _iev_cores(_iev_c)

def _pitem(no, quote, problem, detail, side="", g="", extra=""):
    pgo = '<span class="pgo">定位 →</span>' if g else ''
    return (f'<div class="pitem" data-side="{side}" data-g="{g}">'
            f'<div class="pno">{no}</div><div class="pbody">'
            f'<div class="pq">「{esc(quote)}」{extra}</div>'
            f'<dl><dt>问题</dt><dd>{problem}</dd><dt>详细说明</dt><dd>{detail}</dd></dl>'
            f'{pgo}</div></div>')

# 证据不足词 → 句序 g（用于 pitem 定位）
_a2g = {"a": {}, "b": {}, "c": {}}
for _s in ("a", "b", "c"):
    for _it in D.get("a2_unfamiliar", {}).get(_s, []):
        _a2g[_s][_it["word"]] = _it["g"]

def _iev_pitems(words, side):
    out = []
    for i, w in enumerate(words, 1):
        extra = ""
        if w.endswith("关口") and w != "关口":
            extra = '<span class="times">与其余「××关口」共享核心词「关口」，去重计 1 个概念</span>'
        elif w in ("高依赖Case", "低依赖Case"):
            extra = '<span class="times">「高依赖Case／低依赖Case」共享核心词「依赖Case」，去重计 1 个概念</span>'
        confirmed = w in ("低依赖Case",)
        problem = ("明确不熟悉、正文亦未解释" if confirmed
                   else "项目材料与成员对话中无同词记录，正文未解释")
        detail = ("读者看到该词，无法从上下文确定其含义。" if confirmed
                  else "在项目材料或成员对话中无同词记录、正文亦未解释，读者若不熟悉，只能从字面推测含义。")
        out.append(_pitem(i, w, problem, detail, side=side, g=_a2g.get(side, {}).get(w, ""), extra=extra))
    return "".join(out)

_iev_a_pitems = _iev_pitems(_iev_a, "a")
_iev_b_pitems = _iev_pitems(_iev_b, "b")
_iev_c_pitems = _iev_pitems(_iev_c, "c")

b5a = [g for g, v in D["ann"]["a"].items() if "B5" in v]
b5b = [g for g, v in D["ann"]["b"].items() if "B5" in v]

# B5/B7 人工判定（可审计，来自 judgments.json）
JUDG = json.load(open(f"cases/{D['cid']}/judgments.json", encoding="utf-8"))

def _glist(item):
    g = item["g"]
    return g if isinstance(g, list) else [g]

def _cards(dim, side):
    """从 judgments.json 生成某维度某版本的问题卡 HTML"""
    out = []
    for i, it in enumerate(JUDG[dim].get(side, []), 1):
        gs = _glist(it)
        extra = ""
        if len(gs) > 1:
            extra = f'<span class="times">同一行重复 {len(gs)} 次</span>'
        out.append(_pitem(i, it["表达"], it["问题"], it["详细"],
                          side=side, g=gs[0], extra=extra))
    return "".join(out)

_b5a_cards = _cards("B5", "a")
_b5b_cards = _cards("B5", "b")
_b5c_cards = _cards("B5", "c")

# 判定计数（结论文案用，避免硬编码数字与数据脱节）
_n5a = len(JUDG["B5"].get("a", [])); _n5b = len(JUDG["B5"].get("b", [])); _n5c = len(JUDG["B5"].get("c", []))
_n7b = len(JUDG["B7"].get("b", []))
_b5_concl = f"v1.1.1 有 {_n5a} 处「只述推断边界、未给实际状态」的问题；v1.1.2 与 Copilot 均未出现。"
_b7_concl = f"v1.1.1 与 Copilot 均未使用回指（对象全部写全称）；v1.1.2 有 {_n7b} 处回指，均可在本句或前文唯一确定指代对象，不构成理解障碍。"
_b7_all_clear = bool(_n7b) and all(it.get("判定") == "可唯一确定"
                                     for it in JUDG["B7"].get("b", []))

def _badge(n):
    return ('<span class="cnt bad">存在此类问题</span>' if n
            else '<span class="cnt ok">未出现</span>')

_b7 = B["B7_指代"]["明细"]
# 三处回指的指向是人工判定结论，按句序（g）精确匹配，不用句主题自动映射
_ref7 = {it["g"]: it["指向"] for it in JUDG["B7"].get("b", [])}
_b7html = []
for i, h in enumerate(_b7):
    _b7html.append(
        '<div class="pitem" data-side="b" data-g="%d"><div class="pno">%d</div><div class="pbody">'
        '<div class="pq">指代词「%s」</div>'
        '<dl><dt>指代对象</dt><dd>%s</dd>'
        '<dt>判定</dt><dd>可唯一确定——读者无需回前文数对象</dd></dl>'
        '<span class="pgo">定位 →</span></div></div>'
        % (h["句序"], i + 1, esc(h["表达"]), _ref7.get(h["句序"], "上下文唯一对象")))

_a1a, _a1b = A["A1_词汇多样性"], B["A1_词汇多样性"]
_a1c = C["A1_词汇多样性"] if C else None
_b8a = A["B8_数量自述"]; _b8b = B["B8_数量自述"]; _b8c = C["B8_数量自述"] if C else None
_ta, _tb = A["A3_句法"], B["A3_句法"]
_tc = C["A3_句法"] if C else None
_m, _n = A["B3_散不散"]["微观"], B["B3_散不散"]["微观"]
_mo = C["B3_散不散"]["微观"] if C else None
_mg, _ng = A["B3_散不散"]["宏观"], B["B3_散不散"]["宏观"]
_mgo = C["B3_散不散"]["宏观"] if C else None
_zero_a = _m["共享强度占比pct"].get("0 完全零共享", 0)
_zero_b = _n["共享强度占比pct"].get("0 完全零共享", 0)
_zero_c = _mo["共享强度占比pct"].get("0 完全零共享", 0) if C else 0
_b4a, _b4b = A["B4_层级"], B["B4_层级"]
_b4c = C["B4_层级"] if C else None
import statistics as _st
_blk_a = [b for b in D["A"]["blocks"] if b["sents"]]
_blk_b = [b for b in D["B"]["blocks"] if b["sents"]]
_blk_c = [b for b in D["C"]["blocks"] if b["sents"]]
_len_a = [sum(len(x["t"]) for x in b["sents"]) for b in _blk_a]
_len_b = [sum(len(x["t"]) for x in b["sents"]) for b in _blk_b]
_len_c = [sum(len(x["t"]) for x in b["sents"]) for b in _blk_c]
MED_A, MED_B = _st.median(_len_a), _st.median(_len_b)
MED_C = _st.median(_len_c) if _len_c else 0
NB_A, NB_B, NB_C = len(_blk_a), len(_blk_b), len(_blk_c)
_pa = {x["label"]: x["position_pct"] for x in A["B2_在哪"]["诉求位置"]}
_pb = {x["label"]: x["position_pct"] for x in B["B2_在哪"]["诉求位置"]}
_pc = {x["label"]: x["position_pct"] for x in C["B2_在哪"]["诉求位置"]} if C else {}
_core = [x for x in _pa if x != "先不创建任务"]
_b2m_a, _b2m_b = A["B2_在哪"], B["B2_在哪"]
_b2m_c = C["B2_在哪"] if C else None
# 进入正题前的铺垫字数 = 实质内容首次出现位置 × 全文清洗字符数（四舍五入到 10）
_prep_a = round(_b2m_a["正文字符数"] * min(_pa[x] for x in _core) / 100 / 10) * 10
_prep_b = round(_b2m_b["正文字符数"] * min(_pb[x] for x in _core) / 100 / 10) * 10
_prep_c = round(_b2m_c["正文字符数"] * min(_pc[x] for x in _core) / 100 / 10) * 10 if C else 0
# 逐诉求位置行（6 个诉求顺序固定）
_B2_LABELS = ["阶段划分", "关键工作", "里程碑", "先后依赖", "时间安排", "先不创建任务"]

# ── 量化打分（扣分制，只看评估项 A2/B1/B5/B7/B8；基线项 A1/A3/B2/B3/B4 只看数值不扣分）──
# 规则：一条问题扣一次分（细项分 ITEM_PENALTY）；同一维度有整体权重（维度分 DIM_WEIGHT，维度分 > 细项分）。
# 问题跨维度越多扣越多。总分 = 100 − Σ(问题维度的维度分) − Σ(问题数 × 细项分)。
DIM_WEIGHT = {"A2": 10, "B1": 10, "B5": 15, "B7": 5, "B8": 5}
ITEM_PENALTY = 2

def _b1_issues(b1):
    return len(b1.get("partial", [])) + len(b1.get("missing", []))

# 评估项问题数（绝对值，供打分与汇总页表格共用）
ISSUE_N = {
    "A": {"A2": len(_ievc_a), "B1": _b1_issues(A["B1_覆盖"]), "B5": _n5a, "B7": 0, "B8": 0},
    "B": {"A2": len(_ievc_b), "B1": _b1_issues(B["B1_覆盖"]), "B5": _n5b, "B7": 0, "B8": 0},
    "C": {"A2": len(_ievc_c), "B1": _b1_issues(C["B1_覆盖"]), "B5": _n5c, "B7": 0,
          "B8": (_b8c or {}).get("序数回指数", 0)},
}

def _total(side):
    n = ISSUE_N[side]
    dim_ded = sum(DIM_WEIGHT[d] for d in n if n[d] > 0)
    item_ded = sum(n.values()) * ITEM_PENALTY
    return round(100 - dim_ded - item_ded, 1)

TOT = {"A": _total("A"), "B": _total("B"), "C": _total("C")}

# 页首总览（论文式整体结论，从「说人话」角度讲三者异同，不用分维度清单）
OVERVIEW = f"""
<div class="overview">
<div class="score-row">
<div class="score-card">
<div class="score-num">{TOT['A']}</div>
<div class="score-name">v1.1.1 · 旧版</div>
</div>
<div class="score-card best">
<div class="score-num">{TOT['B']}</div>
<div class="score-name">v1.1.2 · 新版</div>
<div class="score-tag">较旧版 ↑ {TOT['B'] - TOT['A']:g} 分</div>
</div>
<div class="score-card">
<div class="score-num">{TOT['C']}</div>
<div class="score-name">Copilot</div>
</div>
</div>
<p class="ovconcl">
三版在<b>措辞层面</b>高度接近——词汇多样性和句子长度都在同一水平，没有哪一版明显更难读或更口语化；用词也都出现了一些读者可能不熟悉的领域词（v1.1.1 {len(_ievc_a)} 个、v1.1.2 {len(_ievc_b)} 个、Copilot {len(_ievc_c)} 个，都是材料无记录、正文未解释的词）。真正的差别在<b>信息组织方式</b>：v1.1.1 走「标签式列举」，切成 {_b4a['标题块数']} 个语块、过半是短列表，扫一眼能抓住重点，但进入正题前铺垫最长（约 {_prep_a} 字），还有 {_n5a} 处「只否定假设、不给实际状态」；v1.1.2 走「成段叙述」，相邻句衔接最紧、铺垫缩到 {_prep_b} 字、状态也交代得更清楚（开头就写明「尚未核实」），不足是里程碑只写过程状态、没落到可交付产物；Copilot 用一张表格承载全部阶段、切入正题最快（{_prep_c} 字），但全篇没有层级标题、还有一处孤立的「第一步」。整体看，新版 v1.1.2 的进步来自状态陈述——旧版两处「只否定假设、不给实际状态」的问题（说「不能用旧数据代替」却不讲完成多少）全部消除；代价是新增两个不熟悉词（「全量对账」「关键路径」）和一处里程碑只写过程状态、没落到交付物。Copilot 切入正题最快，但全篇没有层级标题、还有一处孤立的「第一步」。
</p>
</div>
"""

def per_n(r):
    return max(2, round(1 / r)) if r else None

# ── 问题清单（附录，每版的问题逐项列出）──
def _issue_side(side, vname):
    rows = []
    unf = {"a": _iev_a, "b": _iev_b, "c": _iev_c}[side]
    if unf:
        rows.append(f'<div class="icat">用词熟悉度 · {len(unf)} 个不熟悉词</div>'
                    f'<ul>{"".join(f"<li>{esc(w)}</li>" for w in unf)}</ul>')
    for it in JUDG["B5"].get(side, []):
        rows.append(f'<div class="icat">状态陈述</div>'
                    f'<ul><li>「{esc(it.get("表达", ""))}」——{esc(it.get("问题", ""))}</li></ul>')
    if side in ("b", "c"):
        rows.append('<div class="icat">覆盖</div>'
                    '<ul><li>里程碑部分覆盖——只写过程状态（「明确／收齐」），未落到可交付产物</li></ul>')
    if side == "c" and _b8c.get("序数回指数"):
        rows.append('<div class="icat">数量自述</div>'
                    '<ul><li>孤立的「第一步」——后文没有「第二步」呼应</li></ul>')
    if not rows:
        return f'<h3 class="iname">{vname}</h3><div class="ok2">无问题</div>'
    return f'<h3 class="iname">{vname}</h3>' + "".join(rows)

ISSUES = f"""
<div class="issues">
<div class="issue-col">{_issue_side("a", "v1.1.1")}</div>
<div class="issue-col">{_issue_side("b", "v1.1.2")}</div>
<div class="issue-col">{_issue_side("c", "Copilot")}</div>
</div>
"""

def ent(txt, words):
    out = esc(txt)
    for w in words:
        out = out.replace(esc(w), f"<mark class='ent'>{esc(w)}</mark>")
    return out

EX1_A = "建议今天按“先定验收范围 → 盘点现有结果 → 小批验证 → 并行补齐 → 复核交付”推进"
EX1_B = "但目前还不能承诺“下班前完成30条全量新测评”：当前版本暂停测评的决定，与后来“30条继续跑完、补耗时基线”的要求尚未明确对齐，下午实际可用人手也没有确认"
EX2_A = "对照 M1 清单逐项检查：是否有结果、判定、版本及证据"
EX2_B = "缺陷如需当天修复验证，单独记录修复版本，不能混入原版本结果"

# ── 说明区 ──
def _dim_h4(code, name, role):
    rc = {"基线": "基线", "评估": "评估", "观察": "观察"}.get(role, role)
    return f'<h4 class="dimh">{code}　{name}<span class="role {rc}">{rc}</span></h4>'

def _concl(txt):
    return f'<p class="dimconcl"><b>结论：</b>{txt}</p>'

_layer_wording_concl = (
    "三版在措辞上唯一构成区分的是 A2 用词熟悉度——三版都出现了读者可能不熟悉的领域词，"
    f"去重后 v1.1.1 {len(_ievc_a)} 个、v1.1.2 {len(_ievc_b)} 个、Copilot {len(_ievc_c)} 个。"
    "词汇多样性（A1）与句法（A3）三版均无实质差异，不构成区分点。"
)
_layer_info_concl = (
    "三版在信息组织上的差异集中在状态陈述（B5）——v1.1.1 有两处「只否定假设、未给出实际状态」的问题，"
    "v1.1.2 与 Copilot 均未出现。覆盖（B1）上 v1.1.2 与 Copilot 的「里程碑」均仅部分覆盖；"
    f"答案定位（B2）上进入正题速度差异明显——Copilot 铺垫约 {_prep_c} 字即进入正题、v1.1.1 铺垫约 {_prep_a} 字；"
    "集中度（B3）上 v1.1.2 相邻句衔接最紧但主题词跨块最散；层级形态（B4）三版差异明显——v1.1.1 标签式列举、"
    "v1.1.2 成段、Copilot 用表格；指代（B7）三版均无问题，数量自述（B8）仅 Copilot 有 1 处孤立序数「第一步」。"
)

_toc_items = []
_toc_items.append('<a href="#part-concl" class="toc-l1">一、评估结论</a>')
_toc_items.append('<a href="#part-text" class="toc-l1">二、原文对照</a>')
_toc_items.append('<a href="#part-detail" class="toc-l1">三、详细说明</a>')
_toc_items.append('<a href="#layer-wording" class="toc-l2">一、措辞</a>')
for _d, _name, _role in DIMS[:3]:
    _toc_items.append(f'<a href="#dim-{_d}" class="toc-l3">{_d}　{_name}</a>')
_toc_items.append('<a href="#layer-info" class="toc-l2">二、信息组织</a>')
for _d, _name, _role in DIMS[3:]:
    _toc_items.append(f'<a href="#dim-{_d}" class="toc-l3">{_d}　{_name}</a>')
_toc_items.append('<a href="#part-appendix" class="toc-l1">四、附录</a>')
_toc_items.append('<a href="#glossary" class="toc-l2">指标口径说明</a>')
_toc_items.append('<a href="#issues" class="toc-l2">问题清单</a>')
TOC = '<nav class="toc" id="toc"><h4>本页目录</h4>' + ''.join(_toc_items) + '</nav>'

EXPLAIN = f"""<section class="explain" id="explain">
<div class="explain-body">

<section class="layer" id="layer-wording">
<h3 class="layerh">一、措辞</h3>
<p class="layerconcl">{_layer_wording_concl}</p>

<div class="dim" id="dim-A1">
{_dim_h4("A1", "词汇多样性", "基线")}
{_concl("三版词汇多样性无实质差异，不构成区分点。MSTTR-50 相差在测量噪声内；词型差异主要由篇幅驱动。")}
<table class="bt dimt"><thead><tr><th>指标</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>词次（篇幅）{_tip("词次（篇幅）")}</td><td class="num">{_a1a['N_词次']} 词</td><td class="num">{_a1b['N_词次']} 词</td><td class="num">{_a1c['N_词次']} 词</td></tr>
<tr><td>词型{_tip("词型")}</td><td class="num">{_a1a['V_词型']}</td><td class="num">{_a1b['V_词型']}</td><td class="num">{_a1c['V_词型']}</td></tr>
<tr><td>MSTTR-50{_tip("MSTTR-50")}</td><td class="num">{_a1a['MSTTR50']:.3f}</td><td class="num">{_a1b['MSTTR50']:.3f}</td><td class="num">{_a1c['MSTTR50']:.3f}</td></tr>
<tr><td>完整词段 / 尾部丢弃{_tip("完整词段 / 尾部丢弃")}</td><td class="num">{_a1a['完整词段数']} 段 / {_a1a['尾部丢弃词数']} 词</td><td class="num">{_a1b['完整词段数']} 段 / {_a1b['尾部丢弃词数']} 词</td><td class="num">{_a1c['完整词段数']} 段 / {_a1c['尾部丢弃词数']} 词</td></tr>
</tbody></table>
</div>

<div class="dim" id="dim-A2">
{_dim_h4("A2", "用词熟悉度", "评估")}
{_concl(f"三版都使用了读者可能不熟悉的领域词（去重后 v1.1.1 {len(_ievc_a)} 个、v1.1.2 {len(_ievc_b)} 个、Copilot {len(_ievc_c)} 个）；这些词在项目材料与成员对话中均无同词记录、正文也未解释。")}
<table class="bt dimt"><thead><tr><th>指标</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>判读的领域概念{_tip("判读的领域概念")}</td><td class="num">{_a2a['eligibleConceptCount']}</td><td class="num">{_a2b['eligibleConceptCount']}</td><td class="num">{_a2c['eligibleConceptCount']}</td></tr>
<tr><td>问题原文里已出现{_tip("问题原文里已出现")}</td><td class="num">{_a2a['questionConcepts']}</td><td class="num">{_a2b['questionConcepts']}</td><td class="num">{_a2c['questionConcepts']}</td></tr>
<tr><td>回答里已作解释{_tip("回答里已作解释")}</td><td class="num">{_a2a['bodyExplainedConcepts']}</td><td class="num">{_a2b['bodyExplainedConcepts']}</td><td class="num">{_a2c['bodyExplainedConcepts']}</td></tr>
<tr><td>项目资料里已用过{_tip("项目资料里已用过")}</td><td class="num">{_a2a['projectMaterialUsedConcepts']}</td><td class="num">{_a2b['projectMaterialUsedConcepts']}</td><td class="num">{_a2c['projectMaterialUsedConcepts']}</td></tr>
<tr><td><b>不熟悉词（去重）</b>{_tip("不熟悉词")}</td><td class="num"><b>{len(_ievc_a)}</b></td><td class="num"><b>{len(_ievc_b)}</b></td><td class="num"><b>{len(_ievc_c)}</b></td></tr>
</tbody></table>
<p class="tcap"><b>读者可能不熟悉的词</b>　（材料无同词记录，正文未解释）</p>
<div class="vg"><b>v1.1.1</b>（{len(_iev_a)} 个词 · 去重 {len(_ievc_a)} 概念）</div>
<div class="plist">{_iev_a_pitems or '<div class="ok2">无</div>'}</div>
<div class="vg"><b>v1.1.2</b>（{len(_iev_b)} 个词 · 去重 {len(_ievc_b)} 概念）</div>
<div class="plist">{_iev_b_pitems or '<div class="ok2">无</div>'}</div>
<div class="vg"><b>Copilot</b>（{len(_iev_c)} 个词 · 去重 {len(_ievc_c)} 概念）</div>
<div class="plist">{_iev_c_pitems or '<div class="ok2">无</div>'}</div>
<div class="note2">判定口径：在项目材料或成员对话中出现过同词，判「熟悉」；无同词记录、但读者能从字面理解，判「熟悉」；
无同词记录、且需专业背景才能懂，归入「不熟悉词」。计数时共享同一「陌生核心词」的复合词只计 1 个概念——如 v1.1.2 的「决策关口／可行性关口／进度关口／结论关口」都指向「关口」，不重复计。</div>
<div class="note2"><b>口径说明：</b>A2 采用「材料同词＝熟悉」规则——在项目材料中出现过同词、
    "或问题原文已给出的词均判「熟悉」；只有材料无同词记录、正文未解释、"
    "需专业背景才能懂的组合词才列入「不熟悉词」。因此两版 PMO 的术语（如 G2、G4、"
    "Assertion 等）因在项目材料中出现过而判为熟悉；Copilot 的「低依赖Case」因无同词记录且正文未解释而列入「不熟悉词」。</div>
</div>

<div class="dim" id="dim-A3">
{_dim_h4("A3", "句法", "基线")}
{_concl("三版句法复杂度接近，不构成区分点。句长均值相差均在 3 字以内，每句 T-unit 数接近 1。")}
<table class="bt dimt"><thead><tr><th>指标</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>作者句数{_tip("作者句数")}</td><td class="num">{_ta['句数']}</td><td class="num">{_tb['句数']}</td><td class="num">{_tc['句数']}</td></tr>
<tr><td>句长均值{_tip("句长均值")}</td><td class="num">{_ta['句长均值']:.1f} 字</td><td class="num">{_tb['句长均值']:.1f} 字</td><td class="num">{_tc['句长均值']:.1f} 字</td></tr>
<tr><td>句长 P90{_tip("句长 P90")}</td><td class="num">{_ta['句长P90']} 字</td><td class="num">{_tb['句长P90']} 字</td><td class="num">{_tc['句长P90']} 字</td></tr>
<tr><td>每句 T-unit 数{_tip("每句 T-unit 数")}</td><td class="num">{_ta['每句T-unit数']:.2f}</td><td class="num">{_tb['每句T-unit数']:.2f}</td><td class="num">{_tc['每句T-unit数']:.2f}</td></tr>
<tr><td>每 T-unit 从句数{_tip("每 T-unit 从句数")}</td><td class="num">{_ta['每T-unit从句数']:.2f}</td><td class="num">{_tb['每T-unit从句数']:.2f}</td><td class="num">{_tc['每T-unit从句数']:.2f}</td></tr>
</tbody></table>
</div>
</section>

<section class="layer" id="layer-info">
<h3 class="layerh">二、信息组织</h3>
<p class="layerconcl">{_layer_info_concl}</p>

<div class="dim" id="dim-B1">
{_dim_h4("B1", "覆盖", "评估")}
{_concl("v1.1.1 六项要求全覆盖；v1.1.2 与 Copilot 的「里程碑」一项均仅部分覆盖。")}
<table class="bt dimt"><thead><tr><th>请求中的要求</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th><th>实际回答里有什么</th></tr></thead><tbody>
<tr><td>阶段划分</td><td class="num ok">有</td><td class="num ok">有</td><td class="num ok">有</td><td class="note">切成多个阶段，每段标注时间段</td></tr>
<tr><td>关键工作</td><td class="num ok">有</td><td class="num ok">有</td><td class="num ok">有</td><td class="note">每个阶段下列具体动作</td></tr>
<tr><td>里程碑</td><td class="num ok">有</td><td class="num bad">部分</td><td class="num bad">部分</td><td class="note">v1.1.1 交付了清单、名单、结果；v1.1.2 与 Copilot 的里程碑都是过程状态描述（明确／结束／收齐），未落到可交付产物</td></tr>
<tr><td>先后依赖</td><td class="num ok">有</td><td class="num ok">有</td><td class="num ok">有</td><td class="note">单独说明关键顺序与容量</td></tr>
<tr><td>时间安排</td><td class="num ok">有</td><td class="num ok">有</td><td class="num ok">有</td><td class="note">阶段标题或表格内嵌时间段</td></tr>
<tr><td>先不创建任务</td><td class="num ok">有</td><td class="num ok">有</td><td class="num ok">有</td><td class="note">明确声明未创建任务</td></tr>
</tbody></table>
<p class="tcap"><b>里程碑对照</b>　为什么 v1.1.2 与 Copilot 判「部分」</p>
<div class="exbox">
<div class="exhead"><span class="exn">v1.1.1 — 交付物导向</span><span class="pgo" data-side="a" data-g="52">定位 →</span></div>
<div class="exl"><span class="exi">M4</span>18:00 交付可追溯的结果，不把「处理中」计为完成</div>
<div class="exnote">里程碑落到「交付清单、名单、结果」这类可交付产物上。</div>
</div>
<div class="exbox">
<div class="exhead"><span class="exn">v1.1.2 — 过程状态导向</span><span class="pgo" data-side="b" data-g="11">定位 →</span></div>
<div class="exl"><span class="exi">M1</span>范围、剩余量、分工和验收口径明确，能够判断今天是否装得下</div>
<div class="exnote">里程碑是「明确／结束／收齐」这类过程状态描述，未落到可交付产物。</div>
</div>
<div class="exbox">
<div class="exhead"><span class="exn">Copilot — 过程状态导向（表格里程碑列）</span></div>
<div class="exl"><span class="exi">M0</span>版本、范围、Sheet 口径和分工锁定</div>
<div class="exnote">同样只写「锁定／复核」这类状态，未说明交付什么。</div>
</div>
</div>

<div class="dim" id="dim-B2">
{_dim_h4("B2", "答案定位", "基线")}
{_concl(f"三版都把实质内容前置，但进入正题的速度差异明显：Copilot 铺垫约 {_prep_c} 字即进入正题，v1.1.2 约 {_prep_b} 字，v1.1.1 约 {_prep_a} 字（是 Copilot 的 {_prep_a / _prep_c:.0f} 倍多）；三版都未把关键内容压到末尾。")}
<table class="bt dimt"><thead><tr><th>指标</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>实质内容首次出现位置{_tip("实质内容首次出现位置")}</td><td class="num">{min(_pa[x] for x in _core):.1f}%</td><td class="num">{min(_pb[x] for x in _core):.1f}%</td><td class="num">{min(_pc[x] for x in _core):.1f}%</td></tr>
<tr><td>进入正题前的铺垫{_tip("进入正题前的铺垫")}</td><td class="num">{_prep_a} 字</td><td class="num">{_prep_b} 字</td><td class="num">{_prep_c} 字</td></tr>
<tr><td>「先不创建任务」声明位置{_tip("「先不创建任务」声明位置")}</td><td class="num">0%</td><td class="num">0%</td><td class="num">0%</td></tr>
</tbody></table>
<p class="tcap"><b>逐诉求位置</b>　每个要求在全文中的位置（越小越早回应）</p>
<table class="bt dimt"><thead><tr><th>请求中的要求</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
{''.join(f'<tr><td>{lab}</td><td class="num">{_pa.get(lab, 100):.1f}%</td><td class="num">{_pb.get(lab, 100):.1f}%</td><td class="num">{_pc.get(lab, 100):.1f}%</td></tr>' for lab in _B2_LABELS)}
</tbody></table>
<div class="deff"><b>怎么看：</b>百分比越小，该要求越早被回应；「进入正题前的铺垫」= 首次回应位置 × 全文字符数，直接量化回答前铺了多少背景。三版的五个实质要求（阶段、关键工作、里程碑、先后依赖、时间安排）都集中在同一语块里一次答完，没有散落到各处；差别只在进入正题前铺垫的长短。</div>
<p class="tcap"><b>示例</b>　三版实质内容首次出现的位置</p>
<div class="exbox">
<div class="exhead"><span class="exn">v1.1.1 · 全文 26.1% 处 · 阶段 1 语块</span><span class="pgo" data-side="a" data-blk="6">定位 →</span></div>
<div class="exl"><span class="exi">①</span>阶段 1「现在—15:00：定范围、确认资源」</div>
</div>
<div class="exbox">
<div class="exhead"><span class="exn">v1.1.2 · 全文 12.6% 处 · 阶段 1 语块</span><span class="pgo" data-side="b" data-blk="2">定位 →</span></div>
<div class="exl"><span class="exi">①</span>阶段 1「11:30–12:00：锁定清单和完成标准」</div>
</div>
<div class="exbox">
<div class="exhead"><span class="exn">Copilot · 全文 7.1% 处 · 开头阶段表格</span><span class="pgo" data-side="c" data-blk="1">定位 →</span></div>
<div class="exl"><span class="exi">①</span>「一、建议推进阶段」五列表格</div>
</div>
</div>

<div class="dim" id="dim-B3">
{_dim_h4("B3", "集中度", "基线")}
{_concl(f"v1.1.2 相邻句衔接最紧（延续率 {_n['延续率_CONTINUE']:.2f}、指称距离 {_n['指称距离_平均间隔句']:.1f} 句），v1.1.1 最松（延续率 {_m['延续率_CONTINUE']:.2f}、指称距离 {_m['指称距离_平均间隔句']:.1f} 句）；但主题词跨块分布相反——v1.1.2 有 {_ng['跨一半以上块的主题词数']} 个主题词散到一半以上语块（平均集中度 {_ng['平均集中度']:.2f}），v1.1.1 与 Copilot 更集中。")}
<table class="bt dimt"><thead><tr><th>微观衔接</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>延续率{_tip("延续率")}</td><td class="num">{_m['延续率_CONTINUE']:.2f}</td><td class="num">{_n['延续率_CONTINUE']:.2f}</td><td class="num">{_mo['延续率_CONTINUE']:.2f}</td></tr>
<tr><td>完全零共享句占比{_tip("完全零共享句占比")}</td><td class="num">{_zero_a:.0f}%</td><td class="num">{_zero_b:.0f}%</td><td class="num">{_zero_c:.0f}%</td></tr>
<tr><td>指称距离{_tip("指称距离")}</td><td class="num">{_m['指称距离_平均间隔句']:.1f} 句</td><td class="num">{_n['指称距离_平均间隔句']:.1f} 句</td><td class="num">{_mo['指称距离_平均间隔句']:.1f} 句</td></tr>
</tbody></table>
<table class="bt dimt"><thead><tr><th>宏观集中（主题词跨块）</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>主题词平均集中度{_tip("主题词平均集中度")}</td><td class="num">{_mg['平均集中度']:.2f}</td><td class="num">{_ng['平均集中度']:.2f}</td><td class="num">{_mgo['平均集中度']:.2f}</td></tr>
<tr><td>跨一半以上语块的主题词数{_tip("跨一半以上语块的主题词数")}</td><td class="num">{_mg['跨一半以上块的主题词数']}</td><td class="num">{_ng['跨一半以上块的主题词数']}</td><td class="num">{_mgo['跨一半以上块的主题词数']}</td></tr>
</tbody></table>
<div class="deff"><b>实体是什么：</b>实体指句中长度不小于两个字、且不属于泛称的名词，
包括人名、文件、任务、指标、版本、环境等具体对象。「问题」「情况」「内容」「部分」这类
不指向具体事项的泛称已排除。本实现取句中全部符合条件的名词，<b>不做频次筛选</b>。</div>
<p class="tcap"><b>示例 1</b>　v1.1.1 第 1–2 句：相邻两句不共享实体</p>
<div class="exbox">
<div class="exhead"><span class="exn">无共享实体</span>
<span class="pgo" data-side="a" data-g="2">定位 →</span></div>
<div class="exl"><span class="exi">①</span>{ent(EX1_A, [])}</div>
<div class="exl"><span class="exi">②</span>{ent(EX1_B, [])}</div>
<div class="exnote">第①句交代推进顺序，第②句交代不能承诺全量完成的原因与条件。
两句之间没有共同的人名、文件或任务，判定为不共享。本篇多数句对属此类，故延续率为
{_m['延续率_CONTINUE']:.3f}。</div>
</div>
<p class="tcap"><b>示例 2</b>　v1.1.2 第 33–34 句：相邻两句共享「版本」「结果」</p>
<div class="exbox">
<div class="exhead"><span class="exn">共享实体：版本、结果</span>
<span class="pgo" data-side="b" data-g="34">定位 →</span></div>
<div class="exl"><span class="exi">①</span>{ent(EX2_A, ["结果", "版本"])}</div>
<div class="exl"><span class="exi">②</span>{ent(EX2_B, ["版本", "结果"])}</div>
<div class="exnote">第②句沿用第①句的「版本」与「结果」，读者无需重新建立上下文，判定为共享。</div>
</div>
</div>

<div class="dim" id="dim-B4">
{_dim_h4("B4", "层级形态", "基线")}
{_concl("v1.1.1 切分最细、条目最短；Copilot 用表格承载阶段信息；v1.1.2 单块容量最大。")}
<table class="bt dimt"><thead><tr><th>指标</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>语块数{_tip("语块数")}</td><td class="num">{NB_A}</td><td class="num">{NB_B}</td><td class="num">{NB_C}</td></tr>
<tr><td>语块字数中位数{_tip("语块字数中位数")}</td><td class="num">{MED_A:.0f} 字</td><td class="num">{MED_B:.0f} 字</td><td class="num">{MED_C:.0f} 字</td></tr>
<tr><td>条目数 / 平均字数{_tip("条目数 / 平均字数")}</td><td class="num">{_b4a['列表项数']} 条 / {_b4a['列表项平均字数']:.1f} 字</td><td class="num">{_b4b['列表项数']} 条 / {_b4b['列表项平均字数']:.1f} 字</td><td class="num">{_b4c['列表项数']} 条 / {_b4c['列表项平均字数']:.1f} 字</td></tr>
<tr><td>列表项占比{_tip("列表项占比")}</td><td class="num">{_b4a['列表项占比'] * 100:.0f}%</td><td class="num">{_b4b['列表项占比'] * 100:.0f}%</td><td class="num">{_b4c['列表项占比'] * 100:.0f}%</td></tr>
<tr><td>标题层级深度{_tip("标题层级深度")}</td><td class="num">{_b4a['标题层级深度']} 层</td><td class="num">{_b4b['标题层级深度']} 层</td><td class="num">{_b4c['标题层级深度']} 层</td></tr>
</tbody></table>
<p class="lead2">v1.1.1 以「一个标题承载一小段」的方式切分，条数多、单条短，接近标签式列举；v1.1.2 倾向把相关内容并入同一标题，单条较长；Copilot 用一张五列表格把阶段、时间、关键工作、里程碑、前置依赖一次呈现，另有箭头流程图表达先后依赖。</p>
</div>

<div class="dim" id="dim-B5">
{_dim_h4("B5", "状态与推理", "评估")}
{_concl(_b5_concl)}
<p class="pn">B5 检查该说「现在什么状态」的地方，给的是状态，还是只说了「不能这样推断」。
判据：句子讨论某项状态能否被推断、但未给出该状态本身的 → 记为问题；
明确写出「尚未核实」「待确认」这类认知状态的 → 不算问题。</p>
<div class="vg"><b>v1.1.1</b>{_badge(_n5a)}</div>
<div class="plist">{_b5a_cards}</div>
<div class="vg"><b>v1.1.2</b>{_badge(_n5b)}</div>
<div class="ok2" style="margin:8px 0">无此类问题。它在开篇就把未知直接写成了状态：
「完整用例清单、剩余工作量、人员可用时段和环境状态<b>尚未核实</b>」——
读者一看就知道哪些是已知、哪些是未知，不需要自己推。</div>
<div class="vg"><b>Copilot</b>{_badge(_n5c)}</div>
<div class="ok2" style="margin:8px 0">无此类问题。它直接把未知写成「待确认」（如「⚠️ 待Owner确认」），
或用「否定＋给替代」的方式说明（如「不建议平均分，而应根据依赖和成本分配」），
没有只否定假设、不给实际状态的句子。</div>
</div>

<div class="dim" id="dim-B7">
{_dim_h4("B7", "指代", "评估")}
{_concl(_b7_concl)}
<p class="pn">B7 检查「它 / 这一项 / 前一份」这类指代，读者能不能确定指谁，
以及是否需要回前文把几个对象数一遍才能对上。</p>
<div class="vg"><b>v1.1.1</b><span class="cnt ok">未使用回指</span></div>
<p class="pn">全篇没有使用指代，所有对象都写全称。</p>
<div class="vg"><b>v1.1.2</b><span class="cnt {'ok' if _b7_all_clear else 'bad'}">{'有回指，均可唯一确定' if _b7_all_clear else '有回指，含需人工确认的指向'}</span></div>
<div class="plist">{''.join(_b7html)}</div>
<div class="vg"><b>Copilot</b><span class="cnt ok">未使用回指</span></div>
<p class="pn">全篇没有使用实体回指，所有对象都写全称。</p>
<div class="note2">这一项在三版中均无问题，本篇没有区分力。它真正起作用的是长文档、多对象场景——
那时「前一份 / 后一份」这类写法会让读者数不清究竟是哪一份。</div>
</div>

<div class="dim" id="dim-B8">
{_dim_h4("B8", "数量自述", "评估")}
{_concl("三版都没有「声明几件、实际列几件」不一致；Copilot 有 1 处孤立的「第一步」（后文没有「第二步」呼应），v1.1.1 与 v1.1.2 均无序数回指。")}
<p class="pn">B8 检查「声明了几件事」与「实际列了几件」是否一致，以及「第 N 层 / 第一步」这类序数引用是否与实际列举对得上。数一数就能判定，是争议最小的一项。</p>
<table class="bt dimt"><thead><tr><th>指标</th><th class="num">v1.1.1</th><th class="num">v1.1.2</th><th class="num">Copilot</th></tr></thead><tbody>
<tr><td>数量声明数{_tip("数量声明数")}</td><td class="num">{_b8a['数量声明数']}</td><td class="num">{_b8b['数量声明数']}</td><td class="num">{_b8c['数量声明数']}</td></tr>
<tr><td>声明与列举不一致{_tip("声明与列举不一致")}</td><td class="num">{_b8a['声明不一致数']}</td><td class="num">{_b8b['声明不一致数']}</td><td class="num">{_b8c['声明不一致数']}</td></tr>
<tr><td>序数回指{_tip("序数回指")}</td><td class="num">{_b8a['序数回指数']}</td><td class="num">{_b8b['序数回指数']}</td><td class="num">{_b8c['序数回指数']}</td></tr>
<tr><td>序数回指不一致{_tip("序数回指不一致")}</td><td class="num">{_b8a['序数不一致数']}</td><td class="num">{_b8b['序数不一致数']}</td><td class="num">{_b8c['序数不一致数']}</td></tr>
</tbody></table>
<div class="vg"><b>Copilot</b><span class="cnt bad">1 处孤立序数「第一步」</span></div>
<div class="plist">{_pitem(1, "第一步", "孤立的序数，后文没有「第二步」呼应", "「第一步需要先固定测试版本」用了序数「第一步」，但后文直接进入「一、建议推进阶段」表格，没有「第二步／第三步」的列举；读者看到「第一步」会期待后续步骤却等不到。", side="c", g=3)}</div>
</div>
</section>
</div>
</section>"""

APPENDIX = f"""
<section class="baseline" id="glossary">
<h2>指标口径说明</h2>
<p class="tcap"><b>表 2</b>　各指标的定义与判读方式</p>
<table class="bt glos">
<thead><tr><th>指标</th><th>口径</th><th>判读</th></tr></thead>
<tbody>
<tr><td>语块</td><td>按标题切分的内容单元。一个标题及其下方内容计为一个语块；
无标题的连续内容按语块识别规则归并</td><td>原文中各底色段落即一个语块，左侧标有块号</td></tr>
<tr><td>条目</td><td>无序（-）或有序（1.）列表中的每一行</td><td>原文中的圆点行与编号行</td></tr>
<tr><td>实体</td><td>句中长度不小于两个字、且不属于泛称的名词，含人名、文件、任务、指标、版本、环境等；
「问题」「情况」「内容」等泛称不计</td><td>原文中以浅蓝底标出</td></tr>
<tr><td>词型</td><td>全文词次去重后的种类数</td><td>数值高表示用词种类多；受篇幅影响，需结合 MSTTR-50 判读</td></tr>
<tr><td>完整词段 / 尾部丢弃</td><td>按 50 词切分时，能填满的完整窗口数，与末尾不满 50 词被丢弃的词数</td><td>用于说明切分完整性；被丢弃词占比很小，不影响指标可靠性</td></tr>
<tr><td>MSTTR-50</td><td>以 50 词为不重叠窗口切分全文，计算每窗口内不同词数占窗口词数的比例，取均值</td>
<td>数值越高表示局部用词重复越少；该指标消除文本长度的影响</td></tr>
<tr><td>句长</td><td>清洗后单句的汉字个数</td><td>长句不必然难读，仅作形态描述</td></tr>
<tr><td>T-unit</td><td>一个主句及其所带从句；每 50 字 T-unit 数为长度归一化的句法密度</td>
<td>数值高表示单位篇幅承载的主句多</td></tr>
<tr><td>主体内容</td><td>请求中明确要求的内容项</td><td>本例为阶段、关键工作、里程碑、时间安排</td></tr>
<tr><td>空实体句</td><td>未抽出任何人名、文件、任务等具体对象的句子</td>
<td>数值高表示存在泛述句，不指向具体事项</td></tr>
</tbody></table>
</section>
<section class="baseline" id="issues">
<h2>问题清单</h2>
<p class="tcap"><b>表 3</b>　各版本暴露出的问题</p>
{ISSUES}
</section>
"""


# ── 组装
tabs = []
for i, (d, name, role) in enumerate(DIMS):
    if i == 3:
        tabs.append("<span class='sep'></span>")
    tabs.append(f"<button class='tab' data-dim='{d}'><b>{d}</b><span>{name}</span>"
                f"<i class='{role}'>{role}</i></button>")

UAA = [x for x in (D.get("units_a") or [])]
uaa = json.load(open("view_units.json", encoding="utf-8"))["a"]
ubb = json.load(open("view_units.json", encoding="utf-8"))["b"]
ucc = json.load(open("view_units.json", encoding="utf-8"))["c"]
_bka = D.get("blk_ann", {})
_a2u = D.get("a2_unfamiliar", {})
_b7r = D.get("b7_refs", {})
bodyA, ca, na = render_md_blocks(D["A"], uaa, D["ann"]["a"], D["a1"]["a"], "a", _bka, _a2u, _b7r)
bodyB, cb, nb = render_md_blocks(D["B"], ubb, D["ann"]["b"], D["a1"]["b"], "b", _bka, _a2u, _b7r)
bodyC, cc, nc = render_md_blocks(D["C"], ucc, D["ann"]["c"], D["a1"]["c"], "c", _bka, _a2u, _b7r)
print("句映射 A:", ca, "/", na, " B:", cb, "/", nb, " C:", cc, "/", nc)

HTML = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{D['cid']} {D['name']} · 回答质量评测</title>
<style>
:root{{--ink:#191813;--ink2:#3c3931;--mute:#7a746c;--line:#ddd7cb;--bg:#fdfcf8;
--acc:#8a3a1e;--good:#2f5d3a;--bad:#a32b2b;--ghost:#b9b2a4;}}
*{{box-sizing:border-box}}
html,body{{height:100%}}
body{{margin:0;background:var(--bg);color:var(--ink2);
font:15px/1.85 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.top{{position:sticky;top:0;z-index:50;background:rgba(253,252,248,.97);
border-bottom:1px solid var(--line);backdrop-filter:blur(6px);}}
.topin{{max-width:1900px;margin:0 auto;padding:10px 22px 0;}}
.hd{{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin-bottom:9px;}}
.hd h1{{font-size:18px;margin:0;color:var(--ink);font-weight:700;}}
.hd .cid{{font:600 11px/1 ui-monospace,Menlo,monospace;color:var(--mute);letter-spacing:.05em;}}
.hd .bk{{margin-left:auto;font:12px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);}}
.tabs{{display:flex;gap:2px;flex-wrap:wrap;align-items:stretch;padding-bottom:0;}}
.tabbar{{max-width:1900px;margin:0 auto;display:flex;align-items:center;gap:16px;padding:6px 20px 8px;flex-wrap:wrap;}}
.legend-inline{{display:flex;align-items:center;gap:9px;font:12px/1.6 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);flex-wrap:wrap;}}
.legend-inline i{{height:11px;width:20px;border-radius:2px;display:inline-block;vertical-align:-1px;}}
.legend-inline .lsep{{color:var(--line);}}
.issues{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-top:10px;}}
.issue-col{{border:1px solid var(--line);border-radius:6px;padding:14px 16px;background:var(--card);}}
.iname{{font:600 13.5px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:0 0 8px;}}
.icat{{font:600 12px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);margin:10px 0 4px;}}
.issues ul{{margin:0 0 4px;padding-left:18px;font-size:12.5px;line-height:1.7;color:var(--ink2);}}
.issues li{{margin:2px 0;}}
@media(max-width:900px){{.issues{{grid-template-columns:1fr;}}}}
.tab{{border:0;background:none;padding:7px 9px 9px;cursor:pointer;border-bottom:2px solid transparent;
font-family:inherit;color:var(--mute);display:flex;flex-direction:column;gap:1px;align-items:flex-start;}}
.tab b{{font:600 12px/1.2 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink2);}}
.tab span{{font:11px/1.2 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.tab i{{font:9.5px/1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;font-style:normal;letter-spacing:.06em;
padding:1px 4px;border-radius:2px;margin-top:2px;}}
.tab i.评估{{background:#f6e3df;color:#a32b2b;}}
.tab i.基线{{background:#e9efe9;color:#2f5d3a;}}
.tab i.观察{{background:#ecebe5;color:#7a746c;}}
.tab:hover{{background:#f4f1e9;}}
.tab.on{{border-bottom-color:var(--acc);background:#f8f4ec;}}
.tab.on b{{color:var(--acc);}}
.sep{{width:1px;background:var(--line);margin:6px 8px;}}
.q{{padding:9px 22px 12px;border-bottom:1px solid var(--line);background:#fff;}}
.qin{{max-width:1900px;margin:0 auto;font-size:13px;color:var(--ink2);}}
.qin b{{color:var(--ink);}}
.qin .t{{display:block;margin-top:3px;}}
.btn{{font:11.5px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;border:1px solid var(--line);background:#fff;
padding:3px 9px;border-radius:3px;cursor:pointer;color:var(--ink2);}}
.btn:hover{{background:#f4f1e9;}}
.btn.on{{background:var(--acc);color:#fff;border-color:var(--acc);}}
.part{{border-top:3px solid var(--ink2);margin-top:30px;}}
.part-title{{max-width:1900px;margin:0 auto;padding:16px 20px 2px;font:700 17px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);letter-spacing:.02em;}}
.overview{{max-width:1900px;margin:0 auto;padding:16px 20px 2px;}}
.ovh{{font:700 15px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:0 0 6px;}}
.ovconcl{{font-size:13.5px;line-height:1.9;color:var(--ink2);margin:0 0 12px;max-width:1300px;}}
.score-row{{display:flex;gap:14px;margin:2px 0 16px;flex-wrap:wrap;}}
.score-card{{flex:1;min-width:150px;max-width:230px;border:1px solid var(--line);border-radius:8px;padding:14px 18px 12px;background:var(--card);text-align:center;}}
.score-card.best{{border-color:#2f7d4f;background:#f2f8f3;}}
.score-num{{font:700 32px/1.1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);}}
.score-card.best .score-num{{color:#2f7d4f;}}
.score-name{{font:600 12px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);margin-top:5px;}}
.score-tag{{display:inline-block;font:600 11px/1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#2f7d4f;margin-top:7px;padding:2px 8px;background:#e2ece4;border-radius:9px;}}
.ovcards{{display:grid;grid-template-columns:1fr 1fr;gap:12px;}}
.ovcard{{border:1px solid var(--line);border-radius:6px;padding:12px 14px;background:var(--card);}}
.ovhead{{font:600 12.5px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:0 0 8px;}}
.ovline{{font-size:12.5px;line-height:1.7;color:var(--ink2);margin:5px 0;padding-left:14px;position:relative;}}
.ovline b{{color:var(--ink);}}
.ovline.up::before,.ovline.down::before,.ovline.eq::before{{content:'';position:absolute;left:0;top:7px;width:8px;height:8px;border-radius:2px;}}
.ovline.up::before{{background:#2f7d4f;}}
.ovline.down::before{{background:#c0392b;}}
.ovline.eq::before{{background:#a39c8f;}}
@media(max-width:900px){{.ovcards{{grid-template-columns:1fr;}}}}
.main{{max-width:1900px;margin:0 auto;display:grid;
grid-template-columns:1fr 1fr 1fr;gap:0;align-items:start;}}
.col{{padding:18px 20px 80px;min-width:0;}}
.col.mid{{border-left:1px solid var(--line);}}
.colhd{{position:sticky;top:0;background:var(--bg);padding:0 0 8px;z-index:5;
font:600 12px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);letter-spacing:.06em;
display:flex;justify-content:space-between;}}
.panel{{padding:0;}}
.col.right{{position:sticky;top:0;max-height:100vh;overflow:auto;padding:14px 16px 60px;
border-left:1px solid var(--line);}}
.blk{{border-left:3px solid;padding:8px 13px 10px;margin:0 0 6px;border-radius:0 3px 3px 0;
transition:background .15s;}}
.blk.c0{{background:#f7f5ef;border-color:#b9a88c;}} .blk.c1{{background:#f2f5f3;border-color:#8fae9b;}}
.blk.c2{{background:#f5f2f6;border-color:#a897b3;}} .blk.c3{{background:#f8f4f0;border-color:#c2a288;}}
.blk.c4{{background:#f1f4f6;border-color:#8fa6b5;}} .blk.c5{{background:#f7f5f1;border-color:#b3ac93;}}
.bh{{font:600 10.5px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);margin-bottom:4px;}}
.bn{{display:inline-block;min-width:15px;text-align:center;background:rgba(0,0,0,.07);
border-radius:2px;margin-right:5px;padding:0 4px;font-size:9.5px;}}
.bb{{font-size:14px;line-height:1.95;}}
.bb .blktitle{{font:700 15px/1.7 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:2px 0 8px;}}
.bb p{{margin:0 0 9px;}}
.bb ul,.bb ol{{margin:0 0 9px;padding-left:20px;}}
.bb li{{margin-bottom:4px;}}
.bb strong{{color:var(--ink);font-weight:700;}}
.bb .h5{{font:600 13px/1.6 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:10px 0 5px;}}
table.mt{{width:100%;border-collapse:collapse;margin:6px 0 10px;font:12.5px/1.6 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
table.mt th,table.mt td{{border:1px solid #eae6dc;padding:4px 7px;vertical-align:top;text-align:left;}}
table.mt th{{background:rgba(255,255,255,.55);font-weight:600;color:var(--ink);}}
.s{{}}
/* 维度高亮 */
/* 评估维度：问题=红块（bad），部分=橙块（partial），正常=绿块（ok）——句级 */
body.dim-B1 .s.on-B1[data-bad~="B1"],
body.dim-B5 .s.on-B5[data-bad~="B5"],
body.dim-B7 .s.on-B7[data-bad~="B7"],
body.dim-B8 .s.on-B8[data-bad~="B8"]{{background:#f2b0ab;box-shadow:inset 3px 0 0 #c0392b;border-bottom:none;}}
body.dim-B1 .s.on-B1[data-partial~="B1"]{{background:#fbe3c4;box-shadow:inset 3px 0 0 #d68910;border-bottom:none;}}
body.dim-B1 .s.on-B1[data-ok~="B1"],
body.dim-B7 .s.on-B7[data-ok~="B7"],
body.dim-B8 .s.on-B8[data-ok~="B8"]{{background:#c4e3cb;box-shadow:inset 3px 0 0 #2f7d4f;border-bottom:none;}}
/* 评估维度：块级红/橙/绿（sents=0 的表格/箭头图块，如 Copilot） */
body.dim-B1 .blk[data-bad~="B1"]{{box-shadow:inset 3px 0 0 #c0392b;background:#f2b0ab;}}
body.dim-B1 .blk[data-partial~="B1"]{{box-shadow:inset 3px 0 0 #d68910;background:#fbe3c4;}}
body.dim-B1 .blk[data-ok~="B1"]{{box-shadow:inset 3px 0 0 #2f7d4f;background:#c4e3cb;}}
/* A3 非对错标记（长句）保持浅红提示；A2 已改为词级黄底高亮，不再标句子 */
body.dim-A3 .s.on-A3{{background:#fbe3e0;
box-shadow:inset 3px 0 0 var(--bad);border-bottom:none;}}
body.dim-B3 .s.on-B3::before{{content:"▏";color:#8fa6b5;font-weight:700;margin-right:1px;}}
body.dim-B3 .s.on-B3{{background:#eef3f6;}}
body.dim-B4 .blk{{outline:1px solid rgba(0,0,0,.06);}}
body.dim-B2 .s.on-B2{{background:#eef4ee;border-bottom:2px solid #6f9379;}}
body.dim-A1 .s{{border-bottom:none;}}
.w{{position:relative;z-index:2;}}
body.show-hf .w{{text-decoration:underline;text-decoration-color:#dd9a2b;text-underline-offset:3px;text-decoration-thickness:2.5px;}}
body.dim-A1 .wm{{display:inline-block;width:1px;height:1.5em;background:#8fa6b5;
vertical-align:-.35em;margin:0 3px;}}
.wn{{display:none;}}
body.show-hf .wn{{display:inline;font:9.5px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#8a3a1e;vertical-align:super;margin-left:1px;}}
.wm{{display:none;}}
.s.hit{{}}
.s.flash{{animation:fl 1.2s ease-out 3;}}
@keyframes fl{{0%{{background:#ffe9a8;}}100%{{background:transparent;}}}}
.panel h4{{font:600 12.5px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:18px 0 7px;
padding-bottom:5px;border-bottom:1px solid var(--line);}}
.pn{{font-size:13px;line-height:1.8;color:var(--ink2);margin:0 0 12px;}}
table{{width:100%;border-collapse:collapse;margin:8px 0 14px;font:12.5px/1.55 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
th{{text-align:left;font-weight:600;color:var(--ink);border-bottom:1px solid #e0dccf;
padding:5px 6px;background:#f8f6f0;font-size:11.5px;}}
td{{padding:4px 6px;border-bottom:1px solid #efebe3;}}
td.num,th.num{{text-align:right;font-variant-numeric:tabular-nums;}}
.items{{list-style:none;margin:0;padding:0;}}
.it{{display:flex;gap:8px;align-items:baseline;padding:6px 8px;border-radius:3px;cursor:pointer;
font:12.5px/1.6 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;border-bottom:1px solid #eee9de;}}
.it:hover{{background:#f4f1e9;}}
.it .tm{{font:600 9.5px/1.6 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;background:#eceae3;color:#5d5a52;
padding:0 5px;border-radius:2px;}}
.it[data-side="b"] .tm{{background:#f0e2dc;color:#8a3a1e;}}
.it .tx{{flex:1;}}
.it .go{{font-size:11px;color:var(--acc);opacity:0;}}
.it:hover .go{{opacity:1;}}
.tagx{{display:inline-block;font:11.5px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;background:#f4f1e9;
padding:1px 7px;border-radius:9px;margin:0 4px 4px 0;}}
.note2{{font:12px/1.7 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);margin:8px 0 12px;}}
.note2 .evlist{{margin:6px 0;padding:8px 10px;background:#faf6ec;border:1px dashed #d8c9a3;
border-radius:4px;color:var(--ink2);}}
.note2 .evlist div{{margin:2px 0;}}
.sub{{display:block;font-size:10.5px;color:var(--mute);font-weight:400;margin-top:1px;}}
.ok2{{font-size:13px;color:#2f5d3a;background:#f3f8f4;border-left:3px solid #2f5d3a;
padding:9px 12px;margin:8px 0;border-radius:0 3px 3px 0;}}
.num-box{{margin-top:10px;}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:0 14px;font:11.5px/1.9 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.wr{{display:flex;gap:6px;}}
.wr b{{margin-left:auto;color:var(--mute);font-weight:600;}}
#tip{{position:fixed;z-index:99;max-width:330px;background:#23221d;color:#f5f2e9;
font:12px/1.6 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;padding:8px 11px;border-radius:4px;
box-shadow:0 4px 16px rgba(0,0,0,.2);display:none;pointer-events:none;}}



.kj{{font-size:11.5px;color:#5b564c;line-height:1.6;max-width:340px;}}
mark.ent{{background:#e0edf6;color:inherit;padding:0 1px;border-radius:2px;}}
.exbox{{border:1px solid #e0dbcf;border-radius:4px;padding:12px 16px;background:#fff;margin:10px 0;}}
.exhead{{display:flex;align-items:baseline;gap:10px;margin-bottom:8px;
font:600 12px/1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);}}
.exn{{font-weight:400;color:var(--mute);font-size:11.5px;}}
.exhead .pgo{{margin-left:auto;cursor:pointer;}}
.exl{{font-size:13px;line-height:1.85;color:var(--ink2);display:flex;gap:8px;margin-bottom:5px;}}
.exi{{flex:0 0 16px;color:var(--mute);font:11px/1.85 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.exnote{{font-size:12.5px;line-height:1.8;color:#4a463d;background:#f7f5ef;
padding:8px 11px;border-radius:3px;margin-top:6px;}}
table.glos td{{font-size:12.5px;}}
table.glos td:first-child{{font-weight:600;color:var(--ink);white-space:nowrap;}}

table.bt th.num,table.bt2 th.num,table.tb th.num{{text-align:right;}}
table.bt td.no,table.bt th.no{{text-align:center;color:var(--mute);width:34px;
font:11px ui-monospace,monospace;}}
h3.sub{{font-size:15px;margin:26px 0 8px;color:var(--ink);font-weight:700;
padding-bottom:6px;border-bottom:1px solid var(--line);}}
.tcap{{font:600 12px/1.5 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:16px 0 4px;}}
.deff{{font-size:12.5px;line-height:1.85;background:#f4f7f9;border-left:3px solid #8fa6b5;
padding:11px 14px;border-radius:0 3px 3px 0;margin:10px 0;color:var(--ink2);}}
.e{{background:transparent;}}
body.show-ent .e{{background:#e0edf6;border-radius:2px;}}
.uf{{background:transparent;}}
body.dim-A2 .uf{{background:#fff3cd;border-bottom:2px solid #dd9a2b;border-radius:2px;padding:0 1px;}}
.ref{{background:transparent;}}
body.dim-B7 .ref{{background:#ede7f6;border-bottom:2px solid #7a5fa8;border-radius:2px;padding:0 1px;}}
.legend{{border:1px solid var(--line);border-radius:4px;padding:11px 13px;background:#fff;
margin-bottom:14px;font:12px/1.7 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.legend h4{{font:600 11px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);
letter-spacing:.08em;margin:0 0 8px;}}
.lg{{display:grid;grid-template-columns:26px 1fr;gap:5px 9px;align-items:center;}}
.lg i{{height:13px;border-radius:2px;display:block;}}
.lg i.blkc{{background:linear-gradient(90deg,#b9a88c 0 4px,#f7f5ef 4px);border:1px solid #ddd7cb;}}
.lg i.li{{background:#eceae3;border:1px solid #ddd7cb;}}
.lg i.entc{{background:#e0edf6;}}
.lg i.sidesc{{background:linear-gradient(90deg,#a32b2b 0 3px,#fbe3e0 3px);border:1px solid #eed6d1;}}
.lg i.okc{{background:linear-gradient(90deg,#2f7d4f 0 3px,#e6f4ea 3px);border:1px solid #d4e8d8;}}
.lg i.parc{{background:linear-gradient(90deg,#d68910 0 3px,#fbe3c4 3px);border:1px solid #eed6c2;}}
.lg i.refc{{background:#ede7f6;border-bottom:2px solid #7a5fa8;}}
.lgw{{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;margin-bottom:4px;}}
.lg i.wc{{background:#dd9a2b;height:3px;align-self:end;margin-bottom:4px;}}
.lg i.ufc{{background:#fff3cd;border-bottom:2px solid #dd9a2b;}}
.lgtitle{{font:600 10px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#a39c8f;letter-spacing:.1em;
 margin:9px 0 4px;}}
.tog{{display:inline-flex;align-items:center;gap:3px;margin-right:10px;cursor:pointer;
 font-size:12px;color:var(--ink2);user-select:none;}}
.tog input{{margin:0 2px 0 0;cursor:pointer;}}
.lg i.wmc{{background:#8fa6b5;width:2px;justify-self:center;}}
.lg i.prob{{background:#a32b2b;height:4px;}}
.lg i.wave{{background:repeating-linear-gradient(90deg,#9a8f78 0 4px,transparent 4px 7px);height:4px;}}
/* ── 形态区 ── */
.formgrid{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:10px 0 6px;}}
.fcard{{border:1px solid #e0dbcf;border-radius:4px;padding:13px 16px;background:#fff;}}
.fcard.bad{{border-left:3px solid #a32b2b;}}
.ftext{{font-size:13px;line-height:1.85;color:var(--ink2);margin:0 0 9px;}}
.ftext:last-child{{margin-bottom:0;}}
.fpl{{margin:0;padding-left:20px;font-size:13px;line-height:1.85;}}
.fpl li{{margin-bottom:6px;}}
.sh.bad{{color:#a32b2b;}}
@media(max-width:1100px){{.formgrid{{grid-template-columns:1fr;}}}}
/* ── 说明区 ── */
.layout{{max-width:1900px;margin:0 auto;display:grid;grid-template-columns:minmax(0,1fr) 240px;gap:0;align-items:start;}}
.content{{min-width:0;}}
.explain{{display:block;}}
.explain-body{{padding:26px 22px 90px;border-top:2px solid var(--ink2);min-width:0;}}
.toc{{grid-column:2;grid-row:1;}}
.explain-body > h2{{font-size:21px;margin:0 0 18px;color:var(--ink);}}
.toc{{position:sticky;top:0;max-height:100vh;overflow:auto;padding:18px 14px 40px;
border-left:1px solid var(--line);font:12px/1.9 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.toc h4{{font:600 11px/1.4 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);letter-spacing:.08em;margin:0 0 8px;}}
.toc a{{display:block;color:var(--ink2);text-decoration:none;padding:2px 8px;border-radius:3px;}}
.toc a.toc-l1{{font-weight:600;color:var(--ink);margin-top:5px;}}
.toc a.toc-l2{{padding-left:16px;color:#4d493f;}}
.toc a.toc-l3{{padding-left:30px;color:var(--mute);font-size:11px;}}
.toc a:hover{{background:#efe9dc;}}
.toc a.on{{background:#f8f4ec;color:var(--acc);font-weight:600;}}
.layer{{margin-bottom:8px;}}
.layerh{{font-size:17px;margin:28px 0 10px;color:var(--ink);font-weight:700;
padding-bottom:6px;border-bottom:2px solid var(--ink2);}}
.layerconcl{{font-size:13.5px;line-height:1.9;background:#f4f1e9;border-left:3px solid var(--acc);
padding:12px 16px;margin:0 0 16px;max-width:1100px;border-radius:0 3px 3px 0;}}
.dim{{border:1px solid #e0dbcf;border-radius:4px;padding:14px 18px;margin:0 0 14px;background:#fff;}}
.dimh{{font:600 14px/1.5 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);margin:0 0 8px;
display:flex;align-items:center;gap:8px;}}
.role{{font:9.5px/1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;font-style:normal;letter-spacing:.06em;
padding:1px 5px;border-radius:2px;}}
.role.评估{{background:#f6e3df;color:#a32b2b;}}
.role.基线{{background:#e9efe9;color:#2f5d3a;}}
.role.观察{{background:#ecebe5;color:#7a746c;}}
.tip{{color:var(--mute);font-size:11px;cursor:help;position:relative;font-style:normal;
margin-left:3px;vertical-align:middle;line-height:1;}}
.tip:hover{{color:var(--accent);}}
.tip:hover::after{{content:attr(data-tip);position:absolute;left:18px;top:50%;transform:translateY(-50%);
background:#1f2430;color:#f5f5f4;padding:7px 10px;border-radius:6px;font-size:12px;line-height:1.6;
white-space:normal;width:280px;z-index:99;box-shadow:0 4px 16px rgba(0,0,0,.22);font-weight:400;
text-align:left;}}
.tip:hover::before{{content:"";position:absolute;left:13px;top:50%;transform:translateY(-50%);
border:5px solid transparent;border-right-color:#1f2430;z-index:99;}}
.dimconcl{{font-size:13px;line-height:1.8;color:var(--ink2);margin:0 0 10px;}}
table.dimt{{width:100%;margin:6px 0 12px;}}
.layer, .dim, .baseline{{scroll-margin-top:80px;}}
@media(max-width:1300px){{
 .layout{{grid-template-columns:1fr;}}
 .toc{{grid-column:1;grid-row:auto;position:static;max-height:none;border-left:0;border-top:1px solid var(--line);}}
}}

/* ── 基线总表 ── */
.baseline{{max-width:1900px;margin:0 auto;padding:26px 22px 90px;border-top:2px solid var(--ink2);}}
.baseline h2{{font-size:19px;margin:0 0 10px;color:var(--ink);}}
.lead2{{font-size:13.5px;line-height:1.85;color:var(--ink2);margin:0 0 14px;max-width:1100px;}}
table.bt,table.bt2{{width:100%;border-collapse:collapse;margin:10px 0 16px;
font:12.5px/1.65 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
table.bt th,table.bt2 th{{text-align:left;font-weight:600;color:var(--ink);
border-bottom:1.4px solid var(--ink2);padding:6px 8px;background:#f4f1e9;font-size:11.5px;}}
table.bt td,table.bt2 td{{padding:5px 8px;border-bottom:1px solid #e9e4d9;vertical-align:top;}}
table.bt tr.grp td{{background:#efece2;padding:8px;border-bottom:1px solid #ddd7cb;}}
table.bt tr.grp .grole{{font:600 9.5px/1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;letter-spacing:.08em;
color:#2f5d3a;background:#e2ece4;padding:2px 6px;border-radius:2px;margin-left:8px;}}
table.bt td.ind{{padding-left:22px;color:var(--ink2);}}
table.bt td.mean{{font-size:12px;color:#4a463d;line-height:1.7;}}
td.diff{{color:var(--acc);font-weight:600;}}
td.ok{{color:#2f5d3a;font-weight:600;}}
.bconc{{font-size:13.5px;line-height:1.9;background:#f4f1e9;border-left:3px solid var(--acc);
padding:14px 18px;margin-top:6px;max-width:1200px;border-radius:0 3px 3px 0;}}
/* ── 问题条目 ── */
.vg{{display:flex;align-items:center;gap:9px;margin:16px 0 6px;
font:600 12px/1 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--mute);}}
.vg b{{color:var(--ink);font-size:12.5px;}}
.vg .cnt{{font-size:11px;padding:2px 7px;border-radius:9px;background:#eceae3;color:#5d5a52;}}
.vg .cnt.bad{{background:#f6e0dc;color:#a32b2b;}}
.vg .cnt.ok{{background:#e2ece4;color:#2f5d3a;}}
.plist{{margin:0 0 10px;}}
.pitem{{display:flex;gap:10px;padding:10px 10px 11px;border-radius:4px;
border:1px solid #e9e4d9;background:#fff;margin-bottom:7px;cursor:pointer;transition:border-color .15s;}}
.pitem:hover{{border-color:var(--acc);}}
.pno{{flex:0 0 20px;height:20px;border-radius:50%;background:#a32b2b;color:#fff;
font:600 11px/20px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;text-align:center;}}
.pbody{{flex:1;min-width:0;}}
.pq{{font-size:14px;color:var(--ink);border-left:2px solid #e0d9cb;padding-left:9px;margin-bottom:6px;}}
.pq .times{{font:11px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#a32b2b;background:#fbe9e6;
padding:1px 6px;border-radius:8px;margin-left:6px;}}
.pbody dl{{display:grid;grid-template-columns:64px 1fr;gap:2px 10px;margin:0;
font:12.5px/1.7 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;}}
.pbody dt{{color:var(--mute);}}
.pbody dd{{margin:0;color:#332f28;}}
.pgo{{display:block;margin-top:6px;font:11px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--acc);}}
.sh{{font:600 13px/1.5 "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:var(--ink);
margin:18px 0 8px;padding-bottom:5px;border-bottom:1px solid var(--line);}}
.movebox{{font-size:13px;line-height:1.9;background:#f4f1e9;border-left:3px solid var(--mute);
padding:12px 15px;border-radius:0 3px 3px 0;color:var(--ink2);}}
.jump{{color:var(--acc);font-weight:600;text-decoration:none;border-bottom:1px solid var(--acc);}}
@media(max-width:1600px){{
 .main{{grid-template-columns:1fr 1fr 1fr;}}
 .col.right{{grid-column:1/-1;position:static;max-height:none;
  border-top:2px solid var(--ink2);padding:16px 20px 40px;border-left:0;}}
}}
@media(max-width:1100px){{
 .main{{grid-template-columns:1fr;}}
 .col.mid{{border-left:0;border-top:1px solid var(--line);}}
 .col.right{{border-left:0;}}
}}
@media print{{
 .top,.q{{position:static;}} .panel{{position:static;max-height:none;}}
 .main{{display:block;}} .s{{background:none!important;}}
 .legend{{display:none;}}
}}
</style></head><body class="dim-A1">

<div class="top"><div class="topin">
 <div class="hd"><h1>{esc(D['cid'])}</h1>
  <button class="btn" id="prt">打印</button>
 </div>
</div></div>

<div class="layout">
<div class="content">

<section class="part" id="part-concl">
<h1 class="part-title">一、评估结论</h1>
{OVERVIEW}
</section>

<section class="part" id="part-text">
<h1 class="part-title">二、原文对照</h1>
<div class="q"><div class="qin"><b>用户请求：</b><span id="qt">{esc(D['query'][:400])}</span>
</div></div>
<div class="tabbar">
 <div class="tabs">{''.join(tabs)}</div>
 <div class="legend-inline">
  <span><i class="sidesc"></i>问题</span>
  <span><i class="parc"></i>部分</span>
  <span><i class="okc"></i>正常</span>
  <span class="lsep">｜</span>
  <label class="tog"><input type="checkbox" id="tog-ent"><i class="entc"></i>实体</label>
  <label class="tog"><input type="checkbox" id="tog-hf"><i class="wc"></i>高频词</label>
  <span class="lsep">｜</span>
  <span><i class="ufc"></i>不熟悉词</span>
  <span><i class="refc"></i>指代词</span>
 </div>
</div>
<div class="main">
 <div class="col"><div class="colhd"><span>v1.1.1</span></div>{bodyA}</div>
 <div class="col mid"><div class="colhd"><span>v1.1.2</span></div>{bodyB}</div>
 <div class="col mid"><div class="colhd"><span>Copilot</span></div>{bodyC}</div>

</div>
</section>

<section class="part" id="part-detail">
<h1 class="part-title">三、详细说明</h1>
{EXPLAIN}
</section>

<section class="part" id="part-appendix">
<h1 class="part-title">四、附录</h1>
{APPENDIX}
</section>

</div>
{TOC}
</div>

<div id="tip"></div>
<script>
function setDim(d){{
  document.body.className = 'dim-' + d;
  document.querySelectorAll('.tab').forEach(t => t.classList.toggle('on', t.dataset.dim === d));
  document.querySelectorAll('.s').forEach(el => {{
    const dims = (el.dataset.dims || '').split(' ');
    el.classList.toggle('on-' + d, dims.includes(d));
  }});
  bind();
}}
function locate(side, g, blk){{
  let el = null;
  if(blk){{
    el = document.querySelector(`.blk[data-side="${{side}}"][data-blk="${{blk}}"]`);
  }} else {{
    el = document.querySelector(`.s[data-side="${{side}}"][data-g="${{g}}"]`);
  }}
  if(!el) return;
  el.scrollIntoView({{behavior:'smooth', block:'center'}});
  el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
}}
function bind(){{
  document.querySelectorAll('.pitem').forEach(li => {{
    li.onclick = () => locate(li.dataset.side, li.dataset.g);
  }});
  document.querySelectorAll('.pgo').forEach(el => {{
    el.onclick = (e) => {{ e.stopPropagation(); locate(el.dataset.side, el.dataset.g, el.dataset.blk); }};
  }});
  document.querySelectorAll('.it').forEach(li => {{
    li.onclick = () => {{
      if(li.dataset.pair){{
        const [a,b] = li.dataset.pair.split(',');
        if(a) locate('a', a); if(b) locate('b', b);
      }} else locate(li.dataset.side, li.dataset.g);
    }};
  }});
}}
document.querySelectorAll('.tab').forEach(t => t.onclick = () => setDim(t.dataset.dim));
document.getElementById('prt').onclick = () => window.print();
const _te = document.getElementById('tog-ent');
if(_te) _te.onchange = e => document.body.classList.toggle('show-ent', e.target.checked);
const _th = document.getElementById('tog-hf');
if(_th) _th.onchange = e => document.body.classList.toggle('show-hf', e.target.checked);
const tip = document.getElementById('tip');
const DIMNAME = {{A1:'词汇多样性',A2:'用词熟悉度',A3:'句法',B1:'覆盖',B2:'答案定位',B3:'集中度',B4:'层级形态',B5:'状态与推理',B7:'指代',B8:'数量自述'}};
const NOTES = {NOTES_JS};
document.querySelectorAll('.s').forEach(s => {{
  s.addEventListener('mouseenter', e => {{
    const curDim = document.body.className.replace('dim-', '');
    const note = ((NOTES[s.dataset.side] || {{}})[s.dataset.g] || {{}})[curDim];
    if(!note) return;
    tip.innerHTML = '<b>' + (DIMNAME[curDim] || curDim) + '</b><br>' + note.replace(/ \/ /g, '<br>');
    tip.style.display = 'block';
  }});
  s.addEventListener('mousemove', e => {{
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 350) + 'px';
    tip.style.top = (e.clientY + 16) + 'px';
  }});
  s.addEventListener('mouseleave', () => tip.style.display = 'none');
}});
document.querySelectorAll('.blk').forEach(b => {{
  b.addEventListener('mouseenter', e => {{
    const n = b.dataset.notes;
    if(!n) return;
    tip.innerHTML = '<b>覆盖（B1）</b><br>' + n.replace(/ \/ /g, '<br>');
    tip.style.display = 'block';
  }});
  b.addEventListener('mousemove', e => {{
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 350) + 'px';
    tip.style.top = (e.clientY + 16) + 'px';
  }});
  b.addEventListener('mouseleave', () => tip.style.display = 'none');
}});
document.querySelectorAll('.uf').forEach(u => {{
  u.addEventListener('mouseenter', e => {{
    const w = u.textContent;
    const kind = u.dataset.kind;
    const explain = kind === '未解释'
      ? '「' + w + '」是不熟悉词：材料无同词记录、正文未解释，读者可能无法理解。'
      : '「' + w + '」是不熟悉词：材料无同词记录、正文未解释，读者若不熟悉只能从字面推测。';
    tip.innerHTML = '<b>用词熟悉度</b><br>' + explain;
    tip.style.display = 'block';
  }});
  u.addEventListener('mousemove', e => {{
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 350) + 'px';
    tip.style.top = (e.clientY + 16) + 'px';
  }});
  u.addEventListener('mouseleave', () => tip.style.display = 'none');
}});
document.querySelectorAll('.ref').forEach(u => {{
  u.addEventListener('mouseenter', e => {{
    const w = u.textContent;
    const tgt = u.dataset.target;
    tip.innerHTML = '<b>指代</b><br>指代词「' + w + '」→ 指代对象：' + (tgt || '未标注');
    tip.style.display = 'block';
  }});
  u.addEventListener('mousemove', e => {{
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 350) + 'px';
    tip.style.top = (e.clientY + 16) + 'px';
  }});
  u.addEventListener('mouseleave', () => tip.style.display = 'none');
}});
const tocLinks = document.querySelectorAll('.toc a');
const tocEls = [...tocLinks].map(a => document.querySelector(a.getAttribute('href')));
function updateToc(){{
  let cur = -1;
  for (let i = 0; i < tocEls.length; i++) {{
    const el = tocEls[i];
    if (el && el.getBoundingClientRect().top <= 140) cur = i;
  }}
  tocLinks.forEach((a, i) => a.classList.toggle('on', i === cur));
}}
document.addEventListener('scroll', updateToc, {{passive:true}});
updateToc();
setDim('A1');
</script>
</body></html>"""

out = f"view_{D['cid']}.html"
open(out, "w", encoding="utf-8").write(HTML)
print("已生成", out, round(len(HTML.encode())/1024, 1), "KB")
