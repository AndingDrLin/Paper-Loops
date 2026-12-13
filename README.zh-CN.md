# Paper Loops 中文指南

[English](README.md) · [逐点回复流程](response.md) · [论文写作流程](writing.md) · [MIT 许可证](LICENSE)

从一句研究想法、已有稿件或审稿原文开始。助手负责设计可检验的实验、串联证据、写作和出图。需要逐项把关时，CLI 保存作者裁决、证据和版本历史。

## 直接在 Codex 或 Claude Code 里用

在仓库根目录运行一次，随后在论文目录启动新会话。

```sh
python3 install.py --user
```

只装进某篇论文的目录可以用 `python3 install.py --project /path/to/paper`。默认同时安装到 `.agents/skills/paper-loops` 和 `.claude/skills/paper-loops`。可加 `--host codex` 或 `--host claude`。更新时重跑原命令，有改动的旧版本移入相应宿主目录下的 `paper-loops-backups`。技能复用当前会话的模型。文字工单和 Markdown 导出只需 Python 3.10+，支持 Linux、macOS 和 WSL。

在 Codex 输入 `$paper-loops`，在 Claude Code 输入 `/paper-loops`，再接自然语言需求。例如

> 我想让稀疏注意力在长上下文下更省时，只有一张卡。根据 notes.md 和已有日志给我论文主线、最小对照实验、预算和什么结果会推翻主张。

> 读 paper.tex、results.csv 和引用笔记。按领域主席的标准检查论证，为 Results 和 Abstract 写英文候选稿。用中文单列缺证据的结论。

> 读 reviews.txt 和投稿稿件。设计 500 词 rebuttal 的篇幅分配，写出全文，标出需要补的实验。保留逐点审阅会话。

> 用期刊 response 模式逐条回应编辑和审稿人，给出证据位置、拟修改原句和新句。再为方法绘制可编辑 PPTX，按同一配色重画误差曲线。

用户可以直接要成稿，也可以进入逐条审阅。下方索引由助手生成，或使用已有文件启动。

| 用途 | 起步文件 | 交付内容 |
| --- | --- | --- |
| 期刊 response | [response.json](examples/response.json) | 保留审稿原话、逐条答复，可附修订稿原句。导出前核对改稿是否合入 |
| 会议 rebuttal | [rebuttal.json](examples/rebuttal.json) | 按审稿人组织短答，可设置整篇词数或字符上限 |
| 论文写作 | [writing.json](examples/writing.json) | 按提纲顺序汇编正文，内部记录论点、证据和章节依赖 |

## 从构思到实验方案

助手把研究问题、工作假设、全篇论证、反例和实验写入 [strategy 索引](examples/strategy.json)。每项实验写清替代解释、对照、数据划分、常用指标、统计单位、不确定性、停止条件和结果反转时如何修改论断。章节或审稿意见用 `tests` 引用相应实验。计划只用于指导验证，撰写结果时另查真实记录。

在命令行也能单独生成规划工单。下面任选一种输入，从论文目录运行。

```sh
loop=/path/to/paper-loops/loop.py
python3 "$loop" design --idea "同预算下减少误差" --context results.csv --out job.json
python3 "$loop" design --source reviews.txt --mode rebuttal --words 500 --context paper.tex --out review-job.json
```

将工单交给能读文件的助手，按 `schema` 返回填好的 `index.json`。已登录 Codex CLI 时，可在上述命令中改用 `--auto --out index.json` 直接生成索引。默认 Markdown，使用 `--format tex` 可在工单中附图。期刊回复使用 `--mode response`。用 `--goal` 描述刊会、语言、算力和时间约束。

```sh
python3 "$loop" init --index index.json
python3 "$loop" strategy
python3 "$loop" run
```

规划参考按 2026 年 CCF 第七版人工智能 A 类名单回看 2025 年以来的主会论文。23 篇案例覆盖 7 个会议，含研究团队公布的 5 篇提名或候选，以及 8 篇单条 OpenAlex 记录被引至少 500 次的论文。样本之间有重叠。选取口径、会议公告、图表定位和引用快照见[论文案例](references/papers.md)。另见[同类工具调研](references/tools.md)和[编辑指南](references/editor.md)。

## 方法图与图表

![图中橙色节点对应矩阵第 5 行，蓝色邻居决定特征空间中的均值](examples/neighbor-mean.png)

下载可编辑示例 [PowerPoint](examples/neighbor-mean.pptx) · [draw.io](examples/neighbor-mean.drawio) · [绘图配方](examples/method.json)

```sh
python3 -m pip install "matplotlib>=3.6" "python-pptx>=1.0"
python3 artwork.py examples/method.json --pptx --out figures
python3 artwork.py examples/line.json --out figures
python3 artwork.py examples/panels.json --out figures
```

方法图默认生成 draw.io、PDF、PNG 和 TeX，加 `--pptx` 同时生成 PowerPoint，只有这一步需要 python-pptx。用真实图像、采样点、轨迹或矩阵展示机制，禁止纯矩形箭头流程图。图表共享配色，指定 `series_order` 可固定跨图顺序。用 `lower`、`upper` 指定已有区间端点列。caption 保留主要发现和必要读图信息。[绘图与图注规范](references/figures.md)

## 本地试跑

示例数据 [demo.csv](examples/demo.csv) 中，budget 是训练步数，error 是预测错误数占评估样本的比例，time 是运行秒数。每一行代表一个方法在某个预算下的一次合成观测，空值表示缺测。

在本仓库运行 `python3 demo.py`，用标准库试跑规划、写作和短答，程序打印临时目录里的成稿路径。加 `--tex` 可以同时试跑方法图、数据图表、改稿核对、精修和回复信 PDF 编译，需要 Matplotlib 3.6 及以上和 pdfLaTeX，依赖见[英文说明](README.md)。

## 用在自己的论文上

把对应的 JSON 索引复制到论文目录，换成自己的文件、意见或提纲。索引在初始化时读入。以下命令从论文目录执行，把第一行改为工具实际位置。

```sh
loop=/path/to/paper-loops/loop.py
python3 "$loop" init --index writing.json
python3 "$loop" align "用中文讨论策略，英文写正文。所有比较写明统计范围。"
python3 "$loop" status
python3 "$loop" run
```

默认会话在当前目录的 `.paper-loops/`。同一篇论文另开一轮时，用 `python3 "$loop" --work .paper-loops/round2 init --index response.json`，后续命令也在子命令之前加同一个 `--work`。原始材料、会话和工单留在个人论文目录。

### 直接交给助手

把工具目录和论文目录告诉能访问本地文件的助手，按需要使用下面任一段指令。

> 阅读 response.md。根据决定信和投稿稿件整理逐条索引，保留子问题的父问题，核对有无遗漏。按期刊 response 模式运行，从第一条开始，只给我策略卡。等我选择后再起草，给出英文答复、证据位置、反例、改稿前后和预览。按我的原话记录决定。

> 阅读 response.md，按 rebuttal 模式处理评审意见。按投稿系统限额分配各条篇幅，优先解决影响判断的疑问。每条先给我策略，再按我的选择起草。最后一起核对全文长度和证据。

> 阅读 writing.md。根据研究问题、现有数据和文献笔记，先和我确定主张、章节提纲和依赖。按 writing 模式从证据最完整的部分开始，每节先给论证方案，再交英文草稿、论点与证据的对应关系、限制和反例。最后写摘要，通读全文核对术语、数字和结论。

### 如何推进一轮

1. `run` 选取依赖已满足的条目，`run --id results` 指定条目。在 `plan` 或 `draft` 阶段会输出 JSON 工单。助手读取本地材料，保留 `id`、`version` 和工单含有的 `dependencies`，按 `schema` 填写其余内容，保存为 `packet.json`，执行 `submit packet.json`。已登录 Codex CLI 时，`run --auto` 可以调用只读助手生成并提交一份工单。模型会接收工单并可读取项目文件。
2. `choose` 时作者选方案，例如 `decide results 2 A --note "只比较最大预算，写明缺测"`。再执行 `run` 获取起草工单。证据不足时提交 `id`、`version` 和 `blocked`，说明缺口及解决办法。
3. `review` 时核对草稿、证据和图表。用 `preview --id results` 看单条，`preview` 看整稿。认可后执行 `decide results 4 approve --note "已复核两行数据"`。版本号以实际卡片为准。用 `revise-plan` 返回策略，用 `revise-draft` 修改已选策略下的草稿。`history results` 可以查历次裁决。
4. 已有草稿可用 `polish results --focus writing --note "缩短首段"` 精修。TeX 还可指定 `artwork` 或 `both`。按工单提交修改后看差异并重新裁决。证据、数据或主张有变动时走 `revise-draft`。
5. 所有条目通过且证据有效后，运行 `export --out manuscript.md` 或 `export --out body.tex`。TeX 输出是正文片段，放入目标模板用 `\input{body.tex}` 引用。图表路径相对 `tex_dir`，编译时保留会话内被引用的附件。遇到来源或依赖变更，执行 `run` 重新打开受影响的条目，再执行一次取得工单。

## 设置索引和证据

- `context` 是助手查阅的文件或目录，均相对论文根目录。`format` 可选 `md` 或 `tex`。短答默认 Markdown，另外两种默认 TeX。`limits` 可设为 `{"words": 500, "characters": 3000}`。按汇编源码的空白分词及 Unicode 码点计数，包含标题和标记，最后按投稿系统复核。
- 回复索引以 UTF-8 原信为 `source`。`lines` 是从 1 开始、包含两端的行号区间，例如 `[[5,6],[9,9]]`。初始化时锁定原信 SHA-256。补充编辑意见可用 `add --index editor.json --first` 插到前面。
- 写作索引按阅读顺序列出各 `id`、章节名 `group` 和写作目标 `brief`。`title` 可指定小节标题。`depends_on` 声明前置条目，比如摘要依赖结果。修改上游后，下游旧稿需要复核。写作草稿的 `claims[].sources` 用从 1 开始的序号对应 `evidence`。
- 草稿提供 `body`、`limits` 和证据数组 `evidence`。每项记录 `path`、`locator` 和 `finding`，默认校验整个文件。局部文本可给逐字 `excerpt`。期刊回复用 `changes` 登记 `path/location/before/after`，原文锚点须唯一。纯回复可填空数组。改稿文件作为证据时需要摘录。先在工作稿合入作者批准的修改，再导出。
- 完整工单示例见 [README](README.md)，可执行示例见 [demo.py](demo.py)。程序检查文件、锚点、版本和证据编号，作者负责核实证据是否支持论断。
