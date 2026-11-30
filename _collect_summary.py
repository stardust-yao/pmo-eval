# -*- coding: utf-8 -*-
"""汇总页数据收集：跑所有 case 的 run_case + a2_all.json，按扣分制打分，输出 summary_data.json"""
import sys, os, json
sys.path.insert(0, "/home/admin/work/plain-language-eval")
os.chdir("/home/admin/work/pmo-qe-20261126")
from plaineval.core import run_case

# 打分规则（与 build_view 一致：扣分制，只看评估项 A2/B1/B5/B7/B8）
DIM_WEIGHT = {"A2": 10, "B1": 10, "B5": 15, "B7": 5, "B8": 5}
ITEM_PENALTY = 2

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

def b1_issues(b1):
    return len(b1.get("partial", [])) + len(b1.get("missing", []))

a2all = json.load(open("a2_all.json", encoding="utf-8"))
cases = sorted(d for d in os.listdir("cases") if d.startswith("L0-") and os.path.isdir(f"cases/{d}"))

rows = []
for cid in cases:
    r = run_case(f"cases/{cid}")
    vers = a2all.get(cid, {}).get("versions", {})
    # B5 人工判定（judgments.json 只在当前 C001 有）
    jud = None
    jpath = f"cases/{cid}/judgments.json"
    if os.path.exists(jpath):
        jud = json.load(open(jpath, encoding="utf-8"))
    for side, tag, vname in (("a", "A", "v1.1.1"), ("b", "B", "v1.1.2")):
        d = r.get(tag)
        if not d:
            continue
        av = vers.get(vname, {})
        a2_words = av.get("insufficientEvidenceList", []) + av.get("未解释清单", [])
        a2n = len(_iev_cores(a2_words)) if av else None  # None = 缺清单
        b1n = b1_issues(d["B1_覆盖"])
        if jud:
            b5n = len(jud.get("B5", {}).get(side, []))  # 已人工判定
            b5_src = "judged"
        else:
            b5n = d["B5_状态vs推理"].get("候选数", 0)  # 初筛候选
            b5_src = "candidate"
        b7n = d["B7_指代"].get("需配对数", 0)
        b8n = d["B8_数量自述"].get("序数回指数", 0)
        # 基线数值
        a1_msttr = d["A1_词汇多样性"].get("MSTTR50")
        a3_len = d["A3_句法"].get("句长均值")
        b2 = d["B2_在哪"]
        b2_pos = min([x["position_pct"] for x in b2.get("诉求位置", [])
                      if x.get("position_pct") is not None and x.get("position_pct") > 0], default=None)
        b4_blk = d["B4_层级"].get("标题块数")
        b3_cont = d["B3_散不散"]["微观"].get("延续率_CONTINUE")
        # 打分
        issues = {}
        if a2n is not None:
            issues["A2"] = a2n
        issues["B1"] = b1n
        issues["B5"] = b5n
        issues["B7"] = b7n
        issues["B8"] = b8n
        dim_ded = sum(DIM_WEIGHT[dd] for dd in issues if issues[dd] > 0)
        item_ded = sum(issues.values()) * ITEM_PENALTY
        score = round(100 - dim_ded - item_ded, 1)
        rows.append({
            "cid": cid, "side": side, "score": score,
            "A2": a2n, "B1": b1n, "B5": b5n, "B7": b7n, "B8": b8n, "b5_src": b5_src,
            "A1_msttr": a1_msttr, "A3_len": a3_len, "B2_pos": b2_pos, "B4_blk": b4_blk, "B3_cont": b3_cont,
        })

json.dump(rows, open("summary_data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("收集完成:", len(rows), "行")
for row in rows:
    print(f"{row['cid']} {row['side']} 分={row['score']} A2={row['A2']} B1={row['B1']} B5={row['B5']}({row['b5_src']}) B7={row['B7']} B8={row['B8']} | A1={row['A1_msttr']} A3句长={row['A3_len']} B2铺垫%={row['B2_pos']} B4块={row['B4_blk']}")
