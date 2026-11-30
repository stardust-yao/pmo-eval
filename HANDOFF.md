# 交接说明 · PMO Agent 输出质量评估报告

> 最后更新：2026-11-29
> 原会话：`20261021_061724_e41cd53d`（weixin，deepseek-v4-flash）
> 工作目录：`/home/admin/work/pmo-qe-20261126`

---

## 一、任务是什么

给 PMO Agent 的两个版本 **v1.1.1** 与 **v1.1.2** 做「说人话 / 软质量」评估，
产出一份**可公开分享、可复现、面向业务读者的交互式报告**。

最终交付形态：**一个静态网站**
- 索引页：整体结论 + 15 个 case 对照
- 每个 case 一个独立页：左右两版原文 + 维度 tab + 问题定位 + 形态分析
- 部署在 `https://learn.yaolib.cc/teaching/eval/`（走已有 Cloudflare tunnel，无需改配置）

**当前只完成 1 个 case 的原型**：`L0-PLN-001-C001`（推进方案）。

---

## 二、用户的核心诉求（反复强调，务必遵守）

1. **报告是报告，不是聊天。** 术语保留原名，加「口径」列说明，不用口语、不打比方、不用问句做标题。
2. **不要堆中间过程的计数。** 「多 5 处标签、少 2 处状态」这类话术一律禁止——读者不关心计数，
   只关心：两份输出分别呈现什么形态、暴露出什么问题。
3. **打分为形态服务，不是目的。** 已按用户要求删掉整个计分区。
4. **每个抽象指标必须能落到原句。** 表格 → 逐项说明 → 原文示例，编号一一对应。
5. **进扣分项须零争议**；方向不稳定的项只列不计分。
6. **交付前必须查脱敏**（见第六节，当前未解决）。

---

## 三、当前页面结构

```
顶部    维度 tab（11 个：A1 A2 A3 │ B1–B8），切换驱动正文高亮
中间    左右两栏原文（v1.1.1 左 / v1.1.2 右）
          · 保留原排版：分段、加粗、无序/有序列表、子标题、表格
          · 语块底色 + 块号（连续编号）
          · 句子级 span，带 data-g / data-dims / data-notes
右侧    图例区（固定）+ 当前维度面板
          · 基线维度（A1/A3/B2/B3/B4）面板只显示「见下方基线表」+ 跳转
          · 评估维度（A2/B1/B5/B6/B7/B8）面板列问题：问题 + 详细说明 + 定位
下方    表 1 形态指标（编号 1–7 + 口径 + 两版数值 + 差异）
          → 逐项说明 1–7（每项：数值差异 → 原文呈现 / 示例）
          → 8 结构概括与各版暴露的问题
       表 2 指标口径说明（10 条：语块/条目/实体/延续率/指称距离/MSTTR-50/句长/T-unit/主体内容/空实体句）
```

---

## 四、文件清单

```
/home/admin/work/pmo-qe-20261126/
├── cases/<15 个 case>/        case.md / a.md / b.md / aspects.json
├── filter.json                27→15 的筛选结果
├── a2_all.json                15 个 case 的 A2 结果（来自官方 A2 独立包）
├── problems.json              逐 case 问题清单（带原句）
├── prep_view.py               数据准备：切块/切句、标注位置、词频、实体、窗口边界
├── view_data.json             ← prep_view.py 产出（A/B 块与句、ann、a1）
├── view_units.json            ← prep_view.py 产出（全文句列表 a/b）
├── render_md.py               原文渲染器：保留排版 + 句子级标注 + 加粗 + 词/实体标记
├── build_view.py              交互页生成器（内联 CSS/JS，输出单文件）
├── build_readable.py          早期静态版报告（已过时，可忽略）
├── build_one_case.py          早期单 case 静态报告（已过时）
└── view_L0-PLN-001-C001.html  ← 当前成品
```

**生成链**：`prep_view.py` → `view_data.json` + `view_units.json` → `build_view.py` → `view_<cid>.html`

**部署**：`cp view_<cid>.html ~/.hermes/teaching/eval/case-<cid>.html`
（`/teaching/` 前缀由 learning_workbench.py 在 8787 端口提供静态服务）

---

## 五、踩过的坑（改之前先看，别重犯）

| 坑 | 症状 | 解法 |
|---|---|---|
| 块内句子与全文句偏移不同 | 实体/词标注框错位置（圈到 `→` 上） | `_place()` 按词形校验，不符则 `core.find(word)` 重定位 |
| 加粗跨句子标签 | HTML 嵌套非法（曾 44 处） | `boldify()` 只包裹标签配平的区间；在句子内做，不做块级 |
| f-string 里写 CSS/JSON | `SyntaxError: empty expression` | 所有 `{` `}` 双写为 `{{ }}` |
| 正则替换面板时 `.*?` 越过边界 | 误删 B6/B7/B8 三个面板 | 替换前先 `grep -c 'panels\['`，替换后核对 11 个 |
| 块号跳号 | 显示 1,2,3,5,6… | `sections()` 序号 ≠ 显示序号；用 `d` 字段重新连续编号 |
| 表头左对齐、数据右对齐 | 看不出数据属哪版 | `table.bt th{text-align:left}` 优先级高于 `th.num`，需加 `table.bt th.num{text-align:right}` |
| 首个标题之前的内容丢失 | 开头的结论段没渲染 | `sections()` 从标题起算，需单独补「（开头段）」块 |
| clean_units 与逐块切分句数不等 | 67 vs 63 | 用 `align()` 按顺序匹配回填 `g`，不要按索引硬算 |
| 序号前缀导致匹配失败 | 列表项 `1. xxx` 对不上 `xxx` | `mnorm()` 去行首序号 + 去句末标点 |

---

## 六、未完成 / 待决策

### 6.1 隐私（最急）

页面已部署到**公网** `learn.yaolib.cc`，扫出：
- 真人名：Yao ×3、Hongxiang ×3、Mengmeng ×4
- 内部产品名：Concordia ×1、Cowork ×1

三条路待用户拍板：
1. `/teaching/eval/` 前加访问密码
2. 正文替换为角色名（Yao → 执行负责人 A）
3. 只本地看，撤下公网

**用户尚未选择。**

### 6.2 剩余的 14 个 case

模板已定稿，套用即可。需为每个 case 补：
- `aspects.json` 中的诉求清单（已有）
- 形态区的原文示例句对（当前是手挑的，需为每个 case 自动挑：
  v1.1.1 取首个零共享句对，v1.1.2 取共享度最高的句对）
- 各版暴露的问题条目（需读原文写，不能套模板）

### 6.3 索引页

未做。计划：整体结论 + 15 行形态对照 + 各 case 链接。

### 6.4 其他

- A2 结果来自官方 16 case 包，`CON-004-C002` 缺包，需标注
- 实体目前是全量名词，未做频次筛选；用户曾误记为「取前 10 个」，已在页面更正
- 加粗保留 46/67（跨句边界的不加粗），如需全量需另做解析器

---

## 七、新会话接手时的第一步

```bash
cd /home/admin/work/pmo-qe-20261126
ls -la view_*.html                      # 确认成品
/tmp/finalenv/bin/python prep_view.py   # 重跑数据（约 10 秒）
/tmp/finalenv/bin/python build_view.py  # 重新生成页面
```

注意：`prep_view.py` / `build_view.py` 依赖 `/tmp/finalenv`（只装了 jieba 的 venv）。
若 `/tmp` 被清空，重建：

```bash
python3 -m venv /tmp/finalenv && /tmp/finalenv/bin/pip install jieba
```

依赖仓库：`/home/admin/work/plain-language-eval`（包名 `plaineval`，11 项指标实现）。

---

## 八、用户沟通风格（重要）

- 说「不纠结了」「就这么定」= 立即停止论证、执行
- 说「你又走极端了」= 上一版偏离了正式规范，往回收
- 会追问依据（「这个判断的依据是？」），要求事实/推断/因果分开
- 会抽查记忆（「你还记得我之前说过…吗」）——答不上就如实说，不许编
- 交付物偏好单文件 HTML、可双击打开、可打印
- 不接受「多 X 处、少 Y 处」这类中间态计数作为结论
