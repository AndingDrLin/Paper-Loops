# Paper Loops

**简体中文** · [English](README.en.md) · [适用场景](#什么时候用这个技能) · [安装](#安装) · [使用方法](#使用方法) · [命令行指南](README.zh-CN.md)

Paper Loops 是给 **Codex 和 Claude Code** 用的论文写作技能。你可以带着一句研究想法、一份实验记录、一篇初稿，或一封审稿信开始，随时请它设计实验、写正文、画方法图或起草回复。

## 为什么叫 Paper Loops

写论文时，一句“我们的方法更好”常常会引出三个问题。在哪些条件下更好？什么实验能排除其他解释？**如果结果反过来，这句话该怎么改？**

Paper Loops 把这三个问题带进每一轮写作。先想清楚要验证的主张，再选能区分不同解释的实验。拿到结果后，回到原始记录，决定正文能写到哪一步。审稿人提出新的解释时，就从那个问题开始下一轮。

## 示例一 从一个想法到审稿回复

**研究想法**　同样的训练预算下，方法 B 能否降低错误率？

先看仓库自带的六次合成实验。每个方法在每个步数下各跑一次。[原始数据](examples/demo.csv)

| 训练步数 | A 的错误率 | B 的错误率 | 观察结果 |
| ---: | ---: | ---: | --- |
| 1 | 42% | 48% | A 低 6 个百分点 |
| 2 | 36% | 缺测 | 这一步无法比较 |
| 3 | 34% | 31% | B 低 3 个百分点 |

**实验怎么补？** 先查日志，确认 B 在第二步的记录能否恢复。要判断第三步的优势是否稳定，可以固定数据划分，用相同的一组随机种子分别运行 A 和 B，报告配对差值及其置信区间。如果“预算”指实际耗时，还需要在相同运行时间下比较。[完整实验方案](examples/strategy.json)

**正文怎么写？** 写明 B 在第三步的优势，也交代第一步出现的相反结果。

> At three training steps, B’s error rate was 3 percentage points lower than A’s (31% vs. 34%). At one step, B’s error rate was higher (48% vs. 42%).

**审稿人追问“每次实验都记录了错误率吗？”** 原稿声称每次都有记录，表里却有一个空值。回复时，先回答最大预算下的比较，再更正原稿对记录完整性的描述。[审稿原文](examples/reviews.txt) · [投稿原句](examples/paper.tex)

> At the largest budget (three steps), B had a lower error rate than A (31% vs. 34%). Our manuscript overstates coverage. We recorded error rates for five of six runs. The two-step measurement for B is missing.

## 示例二 画清楚一次特征更新

**给助手的要求**　以节点 5 为例，画出哪些邻居参与计算、它们对应矩阵的哪些位置，以及新特征怎么算出来。保留可编辑的文字和图形。

![橙色节点 5 在邻接矩阵第 5 行选中蓝色邻居 2、4、6、8。右图中四个特征向量的均值给出更新结果。](examples/neighbor-mean.png)

[PowerPoint 源文件](examples/neighbor-mean.pptx) · [draw.io 源文件](examples/neighbor-mean.drawio) · [绘图配方](examples/method.json)

## 什么时候用这个技能

| 你现在遇到的问题 | 提供什么 | 可以让它交付什么 |
| --- | --- | --- |
| 只有一个方向，算力有限 | 想法、目标、时间或显存限制 | 可检验的假设、优先做的对照、会推翻假设的结果 |
| 实验跑完了，论文主线还不清楚 | 实验日志、CSV、文献笔记 | 论点与证据的对应关系、章节提纲、正文和摘要 |
| 方法图难读，图表风格不一致 | 方法描述、输入样例、原始数据 | 可编辑方法图、统一配色的数据图表、简短图注 |
| 会议 rebuttal 有字数限制 | 投稿稿件、评审意见、投稿系统限额 | 按争议重要性分配篇幅的英文短答、待核实的问题 |
| 期刊要求逐条修订 | 决定信、审稿原文、工作稿 | 逐点 response、修改位置、原句及拟改句 |
| 新实验改变了结论 | 已有审阅会话、更新后的结果文件 | 标出需要复核的正文、摘要和回复，保留历史版本 |

## 安装

使用 Python 3.10 及以上版本，支持 Linux、macOS 和 Windows 下的 WSL。技能使用当前 Codex 或 Claude Code 会话的模型。文本工作流只依赖 Python 标准库。

```sh
git clone https://github.com/AndingDrLin/Paper-Loops.git
cd Paper-Loops
python3 install.py --user
```

默认同时安装到两个客户端。完成后，切换到**你自己的论文目录**，打开新的 Codex 或 Claude Code 会话。

<details>
<summary>只装一个客户端、仅在某个项目中使用，或更新技能</summary>

从仓库根目录按需选择一条命令。项目路径需指向已有目录。

```sh
python3 install.py --user --host codex
python3 install.py --user --host claude
python3 install.py --project /path/to/paper
```

Codex 和 Claude Code 分别从 `.agents/skills/paper-loops` 和 `.claude/skills/paper-loops` 加载技能。更新仓库后，重跑原安装命令即可。安装器会将有差异的旧版本备份到对应客户端目录下的 `paper-loops-backups`。

</details>

<details>
<summary>绘图、PowerPoint 和 LaTeX 预览依赖</summary>

绘制方法图和数据图需要 Matplotlib，导出 PowerPoint 还需要 python-pptx。

```sh
python3 -m pip install "matplotlib>=3.6" "python-pptx>=1.0"
```

在仓库根目录运行以下命令，可以在 `figures/` 中得到上面示例的 `.drawio`、`.pptx`、`.pdf`、`.png` 和 `.tex` 文件。

```sh
python3 artwork.py examples/method.json --pptx --out figures
```

编译 TeX 预览还需 pdfLaTeX 及 amsmath、amssymb、booktabs、graphicx、xcolor、colortbl 和 geometry 宏包。[图表与图注指南](references/figures.md)

</details>

## 使用方法

在 **Codex** 输入 `$paper-loops`，在 **Claude Code** 输入 `/paper-loops`。后面直接写你的问题、可读取的文件、希望收到的成果和限制。只有想法时，可以直接从第一条开始。

### 只有想法，先定实验

```text
$paper-loops 我想用稀疏注意力降低长上下文推理耗时，只有一张 GPU。
请设计一组最小对照，区分算法带来的收益和算子实现带来的收益。
列出要记录的指标、先跑哪一组，以及什么结果会让我修改论文主张。
```

### 已有数据，直接写正文

```text
/paper-loops 阅读 paper.tex、results.csv 和 notes.md。
先写英文 Results，再根据结果重写 Abstract，沿用稿件中的术语。
把每个关键数字对应的 CSV 行和还缺证据的说法单独列给我，用中文解释。
```

### 准备投稿，统一方法图和数据图

```text
$paper-loops 读 method.tex 和 results.csv。选一个样例，画出输入、关键操作和输出之间的对应关系。
交付可编辑的 PPTX 和论文用 PDF。用同一套颜色画各方法的错误率曲线，缺测处留空。
每张图写一句英文结论，再解释必要的符号和实验条件。
```

### 收到审稿意见，准备限字回复

```text
$paper-loops 阅读 reviews.txt 和 paper.tex，写一份含标题不超过 500 词的英文 rebuttal。
优先回应可能改变审稿结论的问题，逐条检查有没有遗漏。
把建议补做的实验单独列出，标明每项实验能回答哪个问题。
```

### 期刊返修，逐条把关

```text
/paper-loops 根据 decision.txt 和 manuscript.tex 建立逐条审阅会话。
先给出整封 response 的思路，再从编辑的第一条意见开始。
等我选定策略后，给出英文回复、证据位置和正文修改前后的对照。
```

**想一次拿到完整草稿**，在请求里写明交付文件和语言即可。**想逐条决定怎么改**，请助手建立审阅会话。进度保存在论文目录的 `.paper-loops/`，下次可以说“继续上次的审阅，先检查哪些证据变了”。[审阅与导出命令](README.zh-CN.md)

## 用示例试跑

想先体验一次，可以在本仓库打开助手，用下面的请求复现第一个例子。Claude Code 用户把开头换成 `/paper-loops`。

```text
$paper-loops 读取 examples/demo.csv、examples/paper.tex 和 examples/reviews.txt。
以 budget 为训练步数，error 为错误率。核对原稿，写一份不超过 55 词的英文 rebuttal。
用中文单独说明哪些记录支持回复、还需要补做什么实验。
```

也可以从仓库根目录运行离线演示。脚本使用合成数据和预设的作者决定，验证规划、写作和短答流程，并打印临时目录中的成稿路径。

```sh
python3 demo.py
```

装好绘图和 TeX 依赖后，运行 `python3 demo.py --tex` 可一并检查方法图、数据图表和回复信 PDF。

## 参考资料

- **研究设计**　从 2025–2026 年七个 CCF-A 人工智能会议的 23 篇论文中，按问题查找对照设计、图表和证据边界。[论文案例与来源](references/papers.md) · [实验设计指南](planning.md)
- **写作与回复**　检查论点、出处、限制和审稿问题的覆盖情况。[编辑指南](references/editor.md) · [论文写作](writing.md) · [审稿回复](response.md)
- **项目资料**　[技能说明](SKILL.md) · [同类工具调研](references/tools.md) · [MIT 许可证](LICENSE)
