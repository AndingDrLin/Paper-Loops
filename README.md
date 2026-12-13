# Paper Loops

[中文使用指南](README.zh-CN.md) · [Response workflow](response.md) · [Writing workflow](writing.md) · [MIT](LICENSE)

Plan a study from a rough idea, turn evidence into a manuscript, or answer reviewers. Use the skill directly for a complete draft or run the local Python CLI for per-item decisions, evidence checks and version history.

## Install for Codex and Claude Code

Run from this checkout, then open a new session in your paper directory.

```sh
python3 install.py --user
```

For one project use `python3 install.py --project /path/to/paper`. The installer copies a self-contained skill to `.agents/skills/paper-loops` and `.claude/skills/paper-loops`. Use `--host codex` or `--host claude` to select one. Re-run to update. The installer saves a changed previous installation in the host's `paper-loops-backups` directory.

Start with `$paper-loops` in Codex or `/paper-loops` in Claude Code. The current assistant handles generation. For example

> Given notes.md and the pilot data, propose the main argument and the cheapest experiment that could distinguish the mechanism from extra compute. Then draft the supported Results paragraphs.

> Use reviews.txt and paper.tex to write a 500-word rebuttal. Budget space across reviewers, identify the strongest objection and keep a session for item-by-item review.

> Illustrate the method with native PowerPoint objects. Keep the same labels and series colors across the method, plots and tables. Check the captions against results.csv.

## Plan the whole argument

The skill can prepare an index from scratch. For manual use, run either command from the paper project with real inputs.

```sh
loop=/path/to/paper-loops/loop.py
python3 "$loop" design --idea "Reduce error at equal cost" --context results.csv --out job.json
python3 "$loop" design --mode rebuttal --source reviews.txt --context paper.tex --words 500 --out review-job.json
```

Ask a file-aware assistant to complete the job's schema as `index.json`. With a signed-in Codex CLI use `--auto --out index.json` in place of the output option to generate the completed index directly. Use `--goal` for constraints and repeat `--context` for source files. Design defaults to Markdown. Choose `--format tex` for attached artwork or `--mode response` for a journal letter.

```sh
python3 "$loop" init --index index.json
python3 "$loop" strategy
python3 "$loop" run
```

The [design example](examples/strategy.json) links each proposed experiment to sections through `tests`. The CLI validates these links and includes the relevant tests in each job. The [planning guide](planning.md) covers alternatives, matched protocols, established endpoints, uncertainty, budgets and how conflicting outcomes change the claim. Verify results against primary records before drafting.

The [paper study](references/papers.md) draws on 23 examples from seven CCF-A AI conferences in 2025–2026. It includes reported nominations, official award distinctions and a dated OpenAlex snapshot. The [editor guide](references/editor.md) turns those patterns into writing decisions. See also the [tool comparison in Chinese](references/tools.md).

## Versioned workflows

| Workflow | Index | Output |
| --- | --- | --- |
| Respond to reviews | [response](examples/response.json) | Point-by-point letter with original comments, replies and optional revised passages |
| Respond under a limit | [rebuttal](examples/rebuttal.json) | Compact answers grouped by reviewer, with an optional word or character budget |
| Write a paper | [writing](examples/writing.json) | Sections in outline order, with a private claim-to-evidence record and tracked dependencies |

## Try the offline demos

In the synthetic [demo.csv](examples/demo.csv), budget counts training steps, error is the fraction of incorrect predictions and time is runtime in seconds. Each row represents one observation per method and budget. A blank indicates a missing measurement.

Python 3.10+ on Linux, macOS or WSL. The Markdown workflows use the standard library. Run the following from this repository.

```sh
python3 demo.py
```

This exercises planning, writing and rebuttal in temporary projects, including a budget overrun, a changed review, an invalid source number and a results edit that invalidates an approved abstract. The script simulates author decisions for these examples.

For the illustrated revision letter, install Matplotlib 3.6+ and a TeX distribution with pdfLaTeX, amsmath, amssymb, booktabs, graphicx, xcolor, colortbl and geometry. The optional run also tests anchored edits, evidence drift, table polishing and PDF compilation.

```sh
python3 -m pip install "matplotlib>=3.6"
python3 demo.py --tex
```

## Start your own project

Keep private materials and sessions in your paper directory. Copy one example index, replace its inputs, then run the CLI from that directory. Set `loop` to the location of this checkout.

```sh
loop=/path/to/paper-loops/loop.py
python3 "$loop" init --index writing.json
python3 "$loop" align "Use English prose. Explain strategy options in Chinese."
python3 "$loop" status
python3 "$loop" run
```

`init` reads the index once. Project paths are relative to `--root` (default current directory). The session lives in `.paper-loops/` under the working directory. Use `python3 "$loop" --work .paper-loops/round2 init --index response.json` for another round and pass the same `--work` before every subcommand in it. Keep sessions, job packets, notes and source data out of public repositories.

### Work with an assistant

Give a file-aware assistant the applicable workflow and ask it to run the CLI, inspect the sources and submit a strategy for the first eligible item. Example request:

> Read writing.md. Use my outline and local evidence to prepare the first strategy card. Present the options to me. Record my choice verbatim, then draft that section and show the claims, sources, caveats and prose for review.

`run` prints a JSON job at plan or draft, and the current card at choose or review. Select an item with `run --id results`. Return a JSON object with `id`, `version`, any `dependencies` copied exactly, and the requested `schema` fields. Save it as `packet.json` and use `submit`. At an evidence gap, submit `id`, `version` and a nonempty `blocked` reason. The optional `run --auto` and `polish ID --auto` use a signed-in Codex CLI in read-only mode to generate and submit one packet. The model receives the job and can read project files. Decisions belong to the author.

The following example uses the [writing index](examples/writing.json) and its [synthetic CSV](examples/demo.csv). From a fresh session, save this strategy as `packet.json`.

```json
{
  "id": "results", "version": 1,
  "question": "Which budgets support a paired comparison?",
  "options": [{
    "key": "A", "stance": "Compare at three steps and disclose the gap.",
    "tradeoff": "The comparison is local to the largest budget.",
    "check": "Verify the two three-step rows and the blank two-step value."
  }]
}
```

```sh
python3 "$loop" submit packet.json
python3 "$loop" decide results 2 A --note "Keep the comparison local."
python3 "$loop" run
```

Replace `packet.json` with the draft below.

```json
{
  "id": "results", "version": 3,
  "body": "At three steps, error was 0.31 for B and 0.34 for A. B lacks a two-step measurement.",
  "limits": "One incomplete budget and two synthetic variants.",
  "evidence": [{
    "path": "demo.csv", "locator": "budgets 2 and 3",
    "finding": "B has no two-step error. At three steps the errors are 0.34 for A and 0.31 for B."
  }],
  "claims": [{"claim": "B has lower observed error at three steps.", "sources": [1]}]
}
```

```sh
python3 "$loop" submit packet.json
python3 "$loop" preview --id results
python3 "$loop" decide results 4 approve --note "Checked both rows and the gap."
python3 "$loop" run
```

The next job is the abstract. Complete its cycle with the dependency versions in its job. Use the actual version shown on every card. Once all items are current and approved, run `python3 "$loop" export --out manuscript.md`.

## Index and review rules

- Set `mode` to `response`, `rebuttal` or `writing`. Set `format` to `md` or `tex`. Rebuttals default to Markdown, the others to TeX. `context` lists project files or directories for the assistant. Use `align` for terminology, author preferences and project instructions. `style` shows the active guide.
- For reviews, `source` is a UTF-8 text file. Each item's `lines` lists inclusive, one-based spans. Use multiple spans to include a parent question. The session pins the source SHA-256 at initialization. Supply `sha256` to verify the index up front. Use `add --index editor.json --first` for a supplementary group in the same mode.
- For writing, specify a `brief` per item. Map claims to one-based evidence indices. Use `group` for a section heading and optional `title` for a subsection. On review items `title` defaults to the ID. Set it to an empty string to omit the subheading.
- Use `depends_on` for prerequisites in either workflow. The scheduler follows dependencies, while export follows index order. When a prerequisite is revised, `status` flags dependent drafts, `export` blocks and `run` reopens affected work. Re-run after a reopening notice.
- Each draft needs `body`, `limits` and at least one evidence entry. Files are hashed in full. For local textual evidence use an exact `excerpt`, required for files also targeted by edits. In response mode supply `changes`, using `[]` for a pure reply. Each edit needs `path`, `location`, unique `before` and proposed `after`. Apply approved edits in the manuscript before export. An optional `manuscript_quote` has the same `location` and a verbatim `excerpt` from `after`.
- `decide ID VERSION revise-plan --note "..."` reopens strategy. Use `revise-draft` after selecting a strategy to change the draft or resolve a block. `history ID` shows the audit trail. `polish ID --focus writing --note "..."` prepares a focused edit. For TeX, `artwork` and `both` are available too. Submit the requested fields including `stage`, `focus` and `note`. Each edit returns to review.
- `preview` assembles pending review and approved items. `export` requires current approvals, integrated edits and compliance with optional `limits` such as `{"words": 500, "characters": 3000}`. Counts use whitespace-separated tokens and Unicode code points in the assembled source including headings and markup. Verify the final count at the venue. The author checks scientific support, attribution and meaning.

## TeX and artwork

![One graph neighborhood, its matrix row and the corresponding feature update](examples/neighbor-mean.png)

[PowerPoint](examples/neighbor-mean.pptx) · [draw.io](examples/neighbor-mean.drawio) · [Method recipe](examples/method.json) · [Figure guide](references/figures.md)

```sh
python3 -m pip install "matplotlib>=3.6" "python-pptx>=1.0"
python3 artwork.py examples/method.json --pptx --out figures
```

Method recipes show the mechanism with local images, spatial samples, trajectories and matrices. They emit editable draw.io objects plus PDF, PNG and TeX. PowerPoint export is optional and uses python-pptx. In a TeX draft set `"pptx": true` inside the method recipe to include it in source tracking. Use `series_order` to lock group colors and markers across plots and `lower` and `upper` for measured interval endpoints. Captions accept free text or a summary and description with an optional conclusion.

Export a body fragment with `export --out body.tex`. Compile from `tex_dir` (default project root). Use `\input{body.tex}` in the main file. Generated figures and tables reference versioned files in the session. Keep these paths available when compiling. For custom PDF previews, set `template` to a trusted project-relative TeX document containing one `%PAPER_LOOPS_BODY%` marker. A traditional `\bibliography{...}` triggers BibTeX. The default preview uses the article class. Inspect TeX before compiling. For other engines compile the exported fragment in the venue project.

Use a recipe object in a TeX draft's `artwork` array, or render it separately. Examples cover a [line plot](examples/line.json), [scatter plot](examples/scatter.json), [table](examples/table.json) and [panels](examples/panels.json). CSV paths in jobs are relative to the project root. Standalone recipes use their own directory by default.

```sh
python3 artwork.py examples/table.json --out /tmp/paper-table
python3 artwork.py examples/line.json --out /tmp/paper-plot
```

Use `\ref{fig:name}` or `\ref{tab:name}`. Attach a shared display once and reference its label elsewhere. Use `preview --id ID --artwork-only` for isolated inspection. Explicit missing values create gaps or dashes. Numeric ranking respects direction, panel and displayed precision. The [full demo](demo.py) shows the complete packet sequence.
