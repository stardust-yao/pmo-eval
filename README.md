# PMO Agent「说人话」评估

PMO Agent（v1.1.1 / v1.1.2 / Copilot）输出的「说人话 / 软质量」评估：
产出可公开分享、可复现、面向业务读者的交互式报告 + 跨 case 汇总页。

## 依赖

- Python 3 + jieba
- 评测方法库 `plaineval`：见 `stardust-yao/soft-quality-eval`（public 仓库）
  - 运行前把 soft-quality-eval 的 `plaineval/` 加入 `sys.path`（脚本内已 `sys.path.insert`，路径需按环境调整），或把两个仓库放在同一父目录

## 文件结构

```
├── build_view.py        # 单个 case 的交互式报告页（结论/原文对照/详细说明/附录）
├── build_summary.py     # 跨 case 汇总页（分数总览 + 结论 + 明细表）
├── prep_view.py         # 单 case 数据准备：切块/切句 + 各维度标注
├── render_md.py         # Markdown → HTML 渲染（句级 span/词级高亮/块级标注）
├── _collect_summary.py  # 汇总数据收集：跑所有 case 打分，输出 summary_data.json
├── cases/               # 真实 case 数据（a/b/c 三版原文 + aspects.json + judgments.json）
├── a2_all.json          # 各 case 的 A2 用词熟悉度判定结果（15 case）
├── summary_data.json    # 汇总打分数据（_collect_summary.py 输出）
└── HANDOFF.md           # 交接说明（任务背景 + 诉求 + 文件清单 + 脱敏）
```

## 打分规则（扣分制）

只看评估项 A2/B1/B5/B7/B8；基线项 A1/A3/B2/B3/B4 只看数值、不参与打分。

```
总分 = 100 − Σ(问题维度的维度分) − Σ(问题数 × 细项分)
维度分：A2=10、B1=10、B5=15、B7=5、B8=5（维度出问题即扣）
细项分：每条问题 2 分
```

问题跨维度越多扣越多（触发多个维度分）。

## 运行

```bash
# 单个 case 报告页（默认 L0-PLN-001-C001）
python build_view.py

# 汇总页：先跑数据收集，再生成 HTML
python _collect_summary.py
python build_summary.py
```

生成物部署在 `https://learn.yaolib.cc/teaching/eval/`（阿里云服务器 + Cloudflare tunnel）。
