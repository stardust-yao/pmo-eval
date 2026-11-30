# -*- coding: utf-8 -*-
"""单 case 交互页数据准备：把原文切成块/句，并算出各维度的标注位置"""
import json, os, re, sys
sys.path.insert(0, "/home/admin/work/plain-language-eval")
os.chdir("/home/admin/work/pmo-qe-20261126")
from plaineval.units import sections, clean_units, cjk_len
from plaineval.entities import entity_set, entity_roles
from plaineval.b7_anaphora import scan as b7_scan
import jieba
jieba.setLogLevel(60)

CID = "L0-PLN-001-C001"
NAME = "推进方案"
STOP = set("的了是在和与及或而但也就都还很更最不没有这那一个些个上下来去说要会能可对为以由于等"
           "如果因为所以可以需要应该已经目前现在今天明天本轮一些这些那些其中以及包括例如".split())

def demd(x):
    return re.sub(r"\*\*|__|`", "", x)

def build(side):
    raw = open(f"cases/{CID}/{side}", encoding="utf-8").read()
    secs = sections(raw)
    blocks, gidx = [], 0
    # 首个标题之前的内容（通常是结论段）单独成块
    pre_end = secs[0]["start_char"] if secs else len(raw)
    pre = raw[:pre_end]
    pre_units, _ = clean_units(pre)
    pre_sents = [{"g": None, "t": re.sub(r"\s+", " ", demd(u)).strip()}
                 for u in pre_units if re.sub(r"\s+", " ", u).strip()]
    if pre_sents:
        blocks.append({"i": 0, "title": "（开头段）", "sents": pre_sents,
                       "lines": pre.split("\n")})
    for k, s in enumerate(secs):
        units, _ = clean_units(s["body"])
        sents = []
        seen_title = False
        for u in units:
            t = re.sub(r"\s+", " ", demd(u)).strip()
            if not t:
                continue
            sents.append({"g": None, "t": t})
        if not sents:
            # 无作者句的块（如纯表格块）：body 非空就保留，渲染表格/结构，只是无句子标注。
            # 只有 body 也空的真空块（is_heading 误判的相邻标题）才丢弃。
            if s["body"].strip():
                blocks.append({"i": s["index"], "title": s["title"][:60], "sents": [],
                               "lines": s["body"].split("\n")})
            continue
        blocks.append({"i": s["index"], "title": s["title"][:60], "sents": sents,
                       "lines": s["body"].split("\n")})
    return {"blocks": blocks, "n": gidx}

A = build("a.md")
B = build("b.md")
C = build("c.md")
_ua, _ = clean_units(open(f"cases/{CID}/a.md", encoding="utf-8").read())
_ub, _ = clean_units(open(f"cases/{CID}/b.md", encoding="utf-8").read())
_uc, _ = clean_units(open(f"cases/{CID}/c.md", encoding="utf-8").read())

def align(ver, units):
    """把块内句子对齐到 doc 句序（顺序双指针）"""
    pos = 0
    for b in ver["blocks"]:
        for s in b["sents"]:
            n = re.sub(r"\s+", "", s["t"])
            hit = None
            for j in range(pos, len(units)):
                if re.sub(r"\s+", "", units[j]) == n:
                    hit = j; break
            if hit is None:
                s["g"] = (pos + 1) if pos < len(units) else len(units)
            else:
                s["g"] = hit + 1; pos = hit + 1
    ver["n"] = len(units)
    return ver

A = align(A, _ua); B = align(B, _ub); C = align(C, _uc)
for V in (A, B, C):
    for n, b in enumerate(V["blocks"], 1):
        b["d"] = n

# ── A2 概念词位置
import zipfile
inv = None
try:
    z = zipfile.ZipFile("/tmp/a2/PMO_A2_Cases_20261126/%s_A2结果_两版_20261126.zip" % CID)
    inv = json.loads(z.read(f"{CID}_A2/method/inventory.json").decode("utf-8"))
except Exception as e:
    print("inventory 读取失败", e)
terms = []
if inv:
    raw_inv = inv if isinstance(inv, list) else (inv.get("inventory") or inv.get("items") or [])
    for it in raw_inv:
        if isinstance(it, (list, tuple)) and len(it) >= 2:
            terms.append(str(it[0]))
        elif isinstance(it, dict):
            terms.append(str(it.get("term") or it.get("concept") or ""))
terms = [t for t in terms if t]

# ── A1：高频词 + 50 词窗口
def word_stats(side):
    raw = open(f"cases/{CID}/{side}", encoding="utf-8").read()
    units, _ = clean_units(raw)
    units = [demd(u) for u in units]
    text = "".join(units)
    toks = list(jieba.tokenize(text))
    freq = {}
    for w, s, e in toks:
        if len(w) < 2 or w in STOP or not re.search(r"[\u4e00-\u9fa5]", w):
            continue
        freq[w] = freq.get(w, 0) + 1
    top = sorted([(w, c) for w, c in freq.items() if c >= 3], key=lambda x: -x[1])[:12]
    rank = {w: i + 1 for i, (w, _) in enumerate(top)}
    # 每句的词位置
    off = 0
    per_sent = {}
    for si, u in enumerate(units):
        loc = []
        for w, s, e in jieba.tokenize(demd(u)):
            if w in rank:
                loc.append([s, e, rank[w], w])
        per_sent[si] = loc
    ents = {}
    for gi, u in enumerate(units, 1):
        rs = []
        for w in entity_roles(u):
            st = 0
            while True:
                k = u.find(w, st)
                if k < 0:
                    break
                rs.append([k, k + len(w), w]); st = k + len(w)
        if rs:
            ents[str(gi)] = rs

    # 50 词窗口边界（按 token 计数），并映射到 (句序, 句内偏移)
    offsets, acc = [], 0
    for u in units:
        u = demd(u)
        offsets.append(acc); acc += len(u)
    bounds, cnt = [], 0
    for w, s, e in toks:
        cnt += 1
        if cnt % 50 == 0:
            gi = 1
            for k in range(len(units)):
                if offsets[k] <= e:
                    gi = k + 1
                else:
                    break
            bounds.append([gi, e - offsets[gi-1]])
    # 每个窗口的不重复词数
    cnt2, seen, v = 0, set(), []
    for w, s, e in toks:
        cnt2 += 1; seen.add(w)
        if cnt2 % 50 == 0:
            v.append(len(seen)); seen = set()
    return {"top": [[w, c] for w, c in top], "words": per_sent, "bounds": bounds,
            "ents": ents,
            "v": v, "ntok": len(toks)}

A1A = word_stats("a.md")
A1B = word_stats("b.md")
A1C = word_stats("c.md")

# ── 标注
def sent_by_g(ver, g):
    for b in ver["blocks"]:
        for s in b["sents"]:
            if s["g"] == g:
                return b["i"], s
    return None, None

def gmap(ver, side):
    """按块内顺序拿句子，返回 {g: sentence dict}"""
    m = {}
    for b in ver["blocks"]:
        for s in b["sents"]:
            m[s["g"]] = s
    return m

GA, GB = gmap(A, "a"), gmap(B, "b")
GC = gmap(C, "c")

def make_mapper(ver, units):
    """doc 级句序 → 渲染用 g（顺序匹配，容忍少量差异）"""
    flat = [(s["g"], re.sub(r"\s+", "", s["t"])) for b in ver["blocks"] for s in b["sents"]]
    mapping, cur, last = {}, 0, None
    for i, u in enumerate(units, 1):
        n = re.sub(r"\s+", "", u)
        found = None
        for j in range(cur, min(cur + 8, len(flat))):
            if flat[j][1] == n or (len(n) > 12 and flat[j][1][:12] == n[:12]):
                found = j; break
        if found is not None:
            mapping[i] = flat[found][0]; cur = found + 1; last = flat[found][0]
        else:
            fb = flat[cur][0] if cur < len(flat) else last
            mapping[i] = fb
    return mapping

# B5 / B7 人工判定（judgments.json，句序 = doc 级 clean_units 索引）
JUDG = json.load(open(f"cases/{CID}/judgments.json", encoding="utf-8"))

def _gs(item):
    g = item["g"]
    return g if isinstance(g, list) else [g]

# 验证句序一致
ua, _ = clean_units(open(f"cases/{CID}/a.md", encoding="utf-8").read())
ub, _ = clean_units(open(f"cases/{CID}/b.md", encoding="utf-8").read())
uc, _ = clean_units(open(f"cases/{CID}/c.md", encoding="utf-8").read())
print("句数 doc:", len(ua), len(ub), len(uc), "| 块内:", sum(len(b["sents"]) for b in A["blocks"]), sum(len(b["sents"]) for b in B["blocks"]), sum(len(b["sents"]) for b in C["blocks"]))

def ann(side, g, dim, typ, note=""):
    return {"g": g, "dim": dim, "typ": typ, "note": note}

ANN = {"a": [], "b": [], "c": []}
# B5：问题句标 bad（红），note=问题；B7：需配对标 bad（红），可唯一确定标 ok（绿），note=判定+指向
for side, tag in (("a", "a"), ("b", "b"), ("c", "c")):
    for item in JUDG["B5"].get(side, []):
        for g in _gs(item):
            ANN[tag].append(ann(tag, g, "B5", "bad", item.get("问题", item["类型"])))
    for item in JUDG["B7"].get(side, []):
        v = item.get("判定", "")
        typ = "bad" if v == "需配对" else "ok"
        note = v if v else "可唯一确定"
        if item.get("指向"):
            note += f"：{item['指向']}"
        for g in _gs(item):
            ANN[tag].append(ann(tag, g, "B7", typ, note))

# B7 指代词词级标注：指代词文本 + 前文指代对象（指向），写进 view_data 的 b7_refs
B7_REFS = {"a": [], "b": [], "c": []}  # {side: [{g, word, target}]}
_ref_target = {}
for side, tag in (("a", "a"), ("b", "b"), ("c", "c")):
    for item in JUDG["B7"].get(side, []):
        for g in _gs(item):
            _ref_target[(tag, g)] = item.get("指向", "")
for side, tag in (("a", "a"), ("b", "b"), ("c", "c")):
    try:
        _det = b7_scan(open(f"cases/{CID}/{side}.md", encoding="utf-8").read()).get("明细", [])
    except Exception as _e:
        _det = []
    for _d in _det:
        _g = _d.get("句序")
        _w = _d.get("表达", "")
        _tgt = _ref_target.get((tag, _g), "")
        if _w:
            B7_REFS[tag].append({"g": _g, "word": _w, "target": _tgt})

# A3 长句（>=50 字）
for key, units in (("a", ua), ("b", ub), ("c", uc)):
    for i, u in enumerate(units, 1):
        if cjk_len(u) >= 50:
            ANN[key].append(ann(key, i, "A3", "box", f"{cjk_len(u)} 字"))

# B3 断链：与前句零共享
for key, units in (("a", ua), ("b", ub), ("c", uc)):
    sets = [entity_set(u) for u in units]
    for i in range(1, len(units)):
        if not (sets[i] and sets[i-1] and sets[i] & sets[i-1]):
            ANN[key].append(ann(key, i + 1, "B3", "tick", "与前句无共享实体"))

# B8 数量自述：孤立序数（用了「第 N / 第一步」但前文无对应列举）
from plaineval.core import run_case as _run_case
_RC = _run_case(f"cases/{CID}")
for side, tag in (("a", "A"), ("b", "B"), ("c", "C")):
    _b8 = _RC[tag].get("B8_数量自述", {})
    for _x in _b8.get("序数明细", []):
        _g = _x.get("句序")
        _w = _x.get("表达", "")
        if not _g or not _w:
            continue
        if _x.get("前文列举块数", 0) == 0:
            ANN[side].append(ann(side, _g, "B8", "bad", f"孤立的「{_w}」——用了序数，前文没有对应的列举"))

# B1/B2 诉求落点句（块内首句）
# A 阶段1-5 = 5-9，三关键依赖 = 10；B 阶段1-5 = 2-6；C 阶段表格 = 1，依赖 = 3
ASPECTS = [
    ("阶段划分", 5, 2, 1), ("关键工作", 5, 2, 1), ("里程碑", 5, 2, 1),
    ("先后依赖", 5, 2, 3), ("时间安排", 5, 2, 1), ("先不创建任务", 0, 0, 0),
]
# 读 aspects.json 的 verdict（有=绿 ok，部分/缺失=红 bad）
_ASPJ = json.load(open(f"cases/{CID}/aspects.json", encoding="utf-8"))
_verdict = {}
for _sk, _ak in (("a", "aspects_a"), ("b", "aspects_b"), ("c", "aspects_c")):
    for _a in _ASPJ.get(_ak, []):
        _verdict[(_sk, _a["label"])] = _a.get("verdict", "有")

def first_sent_of_block(ver, bi):
    for b in ver["blocks"]:
        if b["i"] == bi and b["sents"]:
            return b["sents"][0]["g"]
    return None

def block_has_sents(ver, bi):
    for b in ver["blocks"]:
        if b["i"] == bi:
            return bool(b["sents"])
    return True  # 块不存在时不加块级标注

BLK_ANN = {"a": {}, "b": {}, "c": {}}  # {side: {blk_i: typ}} bad/ok
MILESTONE_G = {"a": 23, "b": 11, "c": None}  # 里程碑句本身（B1 覆盖落点用里程碑句，非块首句）
for lab, ba, bb, bc in ASPECTS:
    # B2（答案定位）落点 = 块首句（诉求首次出现的块起始）
    ga2 = first_sent_of_block(A, ba)
    gb2 = first_sent_of_block(B, bb)
    gc2 = first_sent_of_block(C, bc)
    # B1（覆盖）落点：里程碑用里程碑句本身，其余用块首句
    if lab == "里程碑":
        ga, gb, gc = MILESTONE_G["a"], MILESTONE_G["b"], MILESTONE_G["c"]
    else:
        ga, gb, gc = ga2, gb2, gc2
    # 三档：有=ok（绿），部分=partial（橙），缺失/无=bad（红）
    def _typ(verdict):
        v = verdict if verdict else "有"
        if v == "有":
            return "ok"
        if v in ("部分", "partial"):
            return "partial"
        return "bad"
    ta = _typ(_verdict.get(("a", lab), "有"))
    tb = _typ(_verdict.get(("b", lab), "有"))
    tc = _typ(_verdict.get(("c", lab), "有"))
    # B1 句子级标注（note = 诉求名 + 判定说明）
    def _vnote(lab, side, verdict):
        v = verdict if verdict else "有"
        if v == "有":
            return f"{lab}：已回应"
        if v == "缺失":
            return f"{lab}：未回应"
        if lab == "里程碑":
            return f"{lab}：部分回应——只写过程状态描述（明确/锁定/收齐），未落到可交付产物"
        return f"{lab}：部分回应"
    if ga: ANN["a"].append(ann("a", ga, "B1", ta, _vnote(lab, "a", _verdict.get(("a", lab), "有"))))
    if gb: ANN["b"].append(ann("b", gb, "B1", tb, _vnote(lab, "b", _verdict.get(("b", lab), "有"))))
    if gc: ANN["c"].append(ann("c", gc, "B1", tc, _vnote(lab, "c", _verdict.get(("c", lab), "有"))))
    # B2 句子级标注（块首句）
    if ga2: ANN["a"].append(ann("a", ga2, "B2", "under", lab))
    if gb2: ANN["b"].append(ann("b", gb2, "B2", "under", lab))
    if gc2: ANN["c"].append(ann("c", gc2, "B2", "under", lab))
    # 块级标注（sents=0 的块，如 Copilot 表格/箭头图）：{typ, notes}，严重度 bad>partial>ok
    for sk, bi, typ in (("a", ba, ta), ("b", bb, tb), ("c", bc, tc)):
        ver = {"a": A, "b": B, "c": C}[sk]
        if not block_has_sents(ver, bi):
            note = _vnote(lab, sk, _verdict.get((sk, lab), "有"))
            if bi not in BLK_ANN[sk]:
                BLK_ANN[sk][bi] = {"typ": typ, "notes": [note]}
            else:
                BLK_ANN[sk][bi]["notes"].append(note)
                _order = {"ok": 0, "partial": 1, "bad": 2}
                if _order.get(typ, 0) > _order.get(BLK_ANN[sk][bi]["typ"], 0):
                    BLK_ANN[sk][bi]["typ"] = typ

# A2 不熟悉词（证据不足 + 未解释）：全部记录（含表格词，g 可为 None），用于词级高亮
A2_UNF = {"a": [], "b": [], "c": []}  # {side: [{g, word, kind}]}
try:
    _a2all = json.load(open("a2_all.json", encoding="utf-8"))[CID]["versions"]
except Exception as _e:
    print("a2_all.json 读取失败", _e)
    _a2all = {}
for key, sk, units in (("a", "v1.1.1", ua), ("b", "v1.1.2", ub), ("c", "Copilot", uc)):
    _v = _a2all.get(sk, {})
    _unf = [("证据不足", w) for w in _v.get("insufficientEvidenceList", [])] + \
           [("未解释", w) for w in _v.get("未解释清单", [])]
    for kind, t in _unf:
        if len(t) < 2:
            continue
        _g = None
        for i, u in enumerate(units, 1):
            if t in u:
                _g = i
                break
        A2_UNF[key].append({"g": _g, "word": t, "kind": kind})

# 聚合：{g: {dim: {typ, notes}}}；同一句承载多个诉求时 bad（部分/缺失）优先标红
OUT = {}
for key, ver, units in (("a", A, ua), ("b", B, ub), ("c", C, uc)):
    per = {}
    for a in ANN[key]:
        if a["g"] is None: continue
        dm = per.setdefault(a["g"], {})
        if a["dim"] not in dm:
            dm[a["dim"]] = {"typ": a["typ"], "notes": []}
        else:
            _order = {"ok": 0, "partial": 1, "bad": 2}
            if _order.get(a["typ"], 0) > _order.get(dm[a["dim"]]["typ"], 0):
                dm[a["dim"]]["typ"] = a["typ"]
        d = dm[a["dim"]]
        if a["note"] and a["note"] not in d["notes"]:
            d["notes"].append(a["note"])
    OUT[key] = per

data = {
    "cid": CID, "name": NAME,
    "query": re.sub(r"【v1\.1\.\d query】", "\n",
                    open(f"cases/{CID}/case.md", encoding="utf-8").read().split("\n", 1)[1]).strip(),
    "A": A, "B": B, "C": C, "ann": OUT, "blk_ann": BLK_ANN, "a2_unfamiliar": A2_UNF, "b7_refs": B7_REFS,
    "a1": {"a": A1A, "b": A1B, "c": A1C},
    "aspects": ASPECTS,
    "terms": terms,
}
json.dump(data, open("view_data.json", "w", encoding="utf-8"), ensure_ascii=False)
json.dump({"a": [demd(x) for x in ua], "b": [demd(x) for x in ub], "c": [demd(x) for x in uc]},
          open("view_units.json", "w", encoding="utf-8"), ensure_ascii=False)
print("已写 view_data.json")
print("标注数 A:", sum(len(v) for v in OUT['a'].values()), "B:", sum(len(v) for v in OUT['b'].values()), "C:", sum(len(v) for v in OUT['c'].values()))
print("A3 长句:", [a["g"] for a in ANN["a"] if a["dim"] == "A3"], [a["g"] for a in ANN["b"] if a["dim"] == "A3"], [a["g"] for a in ANN["c"] if a["dim"] == "A3"])
print("A2 命中:", len([a for a in ANN["a"] if a["dim"] == "A2"]), len([a for a in ANN["b"] if a["dim"] == "A2"]), len([a for a in ANN["c"] if a["dim"] == "A2"]))
print("高频词 A:", A1A["top"][:5])
print("C 块结构:")
for b in C["blocks"]:
    print("  块", b["i"], b["title"], "句数", len(b["sents"]))
