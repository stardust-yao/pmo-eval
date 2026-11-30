**Project Repo 专项评估已明确方法和分工，目前能确认的是“方案已有、测试数据与用例在推进”，还没有足够证据认定本轮 1.1.2 专项评估完成或通过。** 我核对了保留的原始讨论和最新正式任务；11 月 24–26 日的讨论补查未成功，下面把已确认事项和仍待核实的进展分开说明。

### 目前确认的决定

- **按完整链路分段评估**：覆盖 **8 类数据源、新项目 Day0／Day1／Day3**。核心指标包括 Import 的采集率、原文保存正确率；Briefing 的召回率、准确率、原文保存正确率；资料检索率，以及端到端事实正确率。Mengmeng 还要求在检索和端到端环节记录耗时，Hongxiang 回复“耗时在的”。  
  来源：[11 月 17 日评测计划转发（包含原消息正文）](<https://teams.microsoft.com/l/message/19%3Ad575679be30941d393a1c3ab64f5f771%40thread.v2/1794895697512?tenantId=72f988bf-86f1-41af-91ab-2d7cd011db47&context=%7B%22contextType%22%3A%22chat%22%7D>) · [耗时要求及确认](<https://teams.microsoft.com/l/message/19%3Ad575679be30941d393a1c3ab64f5f771%40thread.v2/1794895740400?tenantId=72f988bf-86f1-41af-91ab-2d7cd011db47&context=%7B%22contextType%22%3A%22chat%22%7D>)

- **先准备数据，开始推进 Repo 测试**：11 月 17 日计划原本要求等待 QA 完成一轮完整测试并取得修复包；11 月 23 日讨论已转向不继续等待、先造数据并开测。Hongxiang 明确说“今天造数据明天我测repo”。**这能证明执行安排发生变化，但不能证明 QA 前置条件已经满足或测试已经跑完。**  
  来源：[11 月 23 日执行承诺](<https://teams.microsoft.com/l/message/19%3Ad575679be30941d393a1c3ab64f5f771%40thread.v2/1795421295232?tenantId=72f988bf-86f1-41af-91ab-2d7cd011db47&context=%7B%22contextType%22%3A%22chat%22%7D>)

### 谁负责、当前到哪里了

**Hongxiang｜Repo 测试数据、用例准备及测试执行**

- 11 月 16 日已提交《Project Repo流程测评与指标指南》。
- 11 月 23 日安排准备会议、GitHub、Slack、Email、Teams 群聊等场景，目标为 **100 个题目**；这是计划规模，不是已完成数量。Mengmeng 在同条消息中明确自己负责 Repo 的 benchmark 项目测试。  
  来源：[指南提交消息](<https://teams.microsoft.com/l/message/19%3Ad575679be30941d393a1c3ab64f5f771%40thread.v2/1794824602046?tenantId=72f988bf-86f1-41af-91ab-2d7cd011db47&context=%7B%22contextType%22%3A%22chat%22%7D>) · [11 月 23 日分工原文](<https://teams.microsoft.com/l/message/19%3Ad575679be30941d393a1c3ab64f5f771%40thread.v2/1795407064872?tenantId=72f988bf-86f1-41af-91ab-2d7cd011db47&context=%7B%22contextType%22%3A%22chat%22%7D>)
- **最新正式任务为“进行中”**，要求 **2026 年 11 月 26 日（周四）下班前**完成数据整理与交接。当前任务尚未登记成果链接或具体完成内容，不能据此认定线下没有做。  
  来源：[Repo 数据交接任务](<https://teams.microsoft.com/l/message/19%3Ameeting_YTg5OTA2MmItYzRhOC00NTBkLTgyMDYtOWQzMGQyMmQ2MDcz%40thread.v2/1795666798374?context=%7B%22contextType%22%3A%22chat%22%7D>)

**Mengmeng｜评测方案、项目测试及本轮材料／基线统筹**

- 已明确上述指标和测试分工。
- 当前“固定本轮 benchmark 评测用例、资料与 Cowork 基线”正式任务仍为 **open，未设截止时间，尚无交付记录**。交付要求包括 case、输入资料、预期结果、Concordia log、Cowork 基线及比较边界。  
  来源：[本轮材料与基线任务](<https://teams.microsoft.com/l/message/19%3Ameeting_YTg5OTA2MmItYzRhOC00NTBkLTgyMDYtOWQzMGQyMmQ2MDcz%40thread.v2/1795666765406?context=%7B%22contextType%22%3A%22chat%22%7D>)

### 当前最关键的问题

**已有明确反馈：问答绕过 Repo，直接调用 WorkIQ。** Mengmeng 于 **11 月 23 日**指出自己的问答“没有用到repo”。这意味着即使回答正确，也不能证明 Repo 的检索和事实利用能力通过评估；需要核对实际执行链路。**目前未取得该问题已修复并复测通过的证据。**  
来源：[问题原始消息](<https://teams.microsoft.com/l/message/19%3Ad575679be30941d393a1c3ab64f5f771%40thread.v2/1795421331290?tenantId=72f988bf-86f1-41af-91ab-2d7cd011db47&context=%7B%22contextType%22%3A%22chat%22%7D>)

**下一步应收口的是**：定位已有数据与 case 清单、确认本轮版本和实际是否经过 Repo、提交分段指标及失败样例，再核验交接与评测结果。你已提交的回归 Excel 不需要重复提交，但“回归结果已归档”不能替代“Repo 专项评估通过”。本次没有提醒成员或修改任务。