# 论文写作工具调研

调研日期为 2026-12-13。以下链接指向各项目自己的说明或技能文件。Paper Loops 在现有 CLI 上实现这些工作方式，安装时只分发本仓库的文件。

| 工具 | 适用场景及可借鉴的设计 | 在 Paper Loops 中的落点 |
| --- | --- | --- |
| [Orchestra ML Paper Writing](https://github.com/Orchestra-Research/AI-Research-SKILLs/blob/main/20-ml-paper-writing/ml-paper-writing/SKILL.md) | 面向机器学习会议的写作技能，覆盖贡献组织、引文验证和投稿检查 | 用编辑指南检查论文主线，要求论点对应原文、数据或推导位置 |
| [GPT Academic](https://github.com/binary-husky/gpt_academic/blob/master/docs/README.English.md) | 面向作者的中英文论文阅读、整篇 LaTeX 翻译和润色 | 讨论语言与正文语言独立，精修工单约束改动范围，保留引用和表中数字 |
| [academic-paper-skill](https://github.com/xiaoshuntian/academic-paper-skill) | Claude Code 内的双语写作助手，支持多种模型与论文格式 | 共用一套 SKILL.md 和本地工单，复用当前助手的模型 |
| [PaperOrchestra 技能实现](https://github.com/oceangis/skill_PaperOrchestra) | 从想法、实验记录和模板生成提纲，再安排图、文献和章节工作 | design 先生成全篇策略，按证据依赖分发任务，最后按阅读顺序装配 |
| [The AI Scientist](https://github.com/SakanaAI/AI-Scientist) | 从研究构想到实验、写作、评审的自动化原型 | 实验方案预先声明替代解释和反证条件，写作阶段回查实际记录 |
| [Academic Diagram](https://github.com/plbbl/academic-diagram-skill) | 从论文图例选构图，保留图形对象，按印刷尺寸检查渲染结果 | 以点、矩阵、轨迹和原始图像呈现机制，共用布局生成可编辑源件与印刷稿 |

## 从材料到交付

如果现有证据只支持三步预算的比较，就把“三步时误差更低”作为观察结果。若主张提升来自新模块，补充同预算移除模块的比较。若审稿人怀疑训练更久，把相同步数和相同实际时间作为两种对照。只在实验完成、有对应记录之后，把机制和因果推断写入正文。

示例 CSV 里一步和三步的排序相反，B 在第二步缺测。图上保留断点，正文报告反向结果，回复逐条回应最大预算和完整性，补实验先核对日志，再区分恢复原记录与独立重复。这套例子可以从 [示例索引](../examples/strategy.json) 和 [离线演示](../demo.py) 复查。
