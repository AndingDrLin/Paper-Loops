"""Render one CSV figure or booktabs table. See examples/ for complete recipes."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import re

from table_style import PANEL_BREAK, decorate, rank_legend, tabular

LINE_MARKERS = (("-", "o"), ("--", "s"), ("-.", "^"), (":", "D"))
COLORS = ("#4E79A7", "#D96B6E", "#6BAF92", "#9C9BE9", "#D4A76A")


def tex(value):
    chars = {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
             "<": r"\textless{}", ">": r"\textgreater{}"}
    chars.update({c: "\\" + c for c in "&%$#_{}"})
    return str(value).translate(str.maketrans(chars))


def number(value):
    if value.strip().lower() in {"", "na", "n/a", "nan", "--"}:
        return math.nan
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite measurement: {value}")
    return result


def caption_tex(caption, ranked=False):
    """New recipes supply three sentences. Preserve existing free-text captions."""
    if isinstance(caption, str):
        parts = re.split(r"(?<=[.!?])\s+", caption.strip(), maxsplit=1)
        if not parts[0]:
            raise ValueError("Supply a self-contained caption")
        summary = parts[0]
        description = parts[1] if len(parts) > 1 else ""
        conclusion = ""
    elif isinstance(caption, dict):
        keys = ("summary", "description", "conclusion")
        if not all(isinstance(caption.get(k), str) and caption[k].strip() for k in keys):
            raise ValueError("A structured caption needs summary, description and conclusion")
        summary, description, conclusion = (caption[k].strip() for k in keys)
    else:
        raise ValueError("Expected a text or structured caption")
    parts = [r"\textbf{" + tex(summary) + "}", tex(description)]
    if ranked:
        parts.append(rank_legend())
    parts.append(tex(conclusion))
    return " ".join(part for part in parts if part)


def table_cells(row, columns):
    cells = []
    for col in columns:
        raw = row[col["key"]]
        if "digits" in col:
            val = number(raw)
            suffix = r"\%" if col.get("unit") == "%" else ""
            cells.append("---" if math.isnan(val) else f"{val:.{col['digits']}f}{suffix}")
        else:
            cells.append(tex(col.get("labels", {}).get(raw, raw)) if raw.strip() else "---")
    return cells


def table_tex(spec, rows):
    columns = spec["columns"]
    if not columns:
        raise ValueError("Supply at least one table column")
    labels, directions = [], {}
    for index, col in enumerate(columns):
        direction = col.get("direction")
        if direction:
            if direction not in {"up", "down"} or "digits" not in col:
                raise ValueError("Use up/down on a numeric column with digits")
            directions[index] = max if direction == "up" else min
        name = col["label"].strip()
        unit = col.get("unit")
        label = tex(name)
        if unit and unit != "%":
            label += " (" + tex(unit) + ")"
        arrow = {None: "", "up": r" $\uparrow$", "down": r" $\downarrow$"}[direction]
        labels.append(r"\textbf{" + label + arrow + "}")

    panel, block = spec.get("panel"), spec.get("block")
    layout = "".join("c" if "digits" in c else "l" for c in columns)
    if panel and (len(columns) < 2 or layout[0] != "l"):
        raise ValueError("A multi-scene table needs a text row key followed by metrics")
    # Keep CSV order. Compare only within a single protocol and scene.
    groups = {}
    for row in rows:
        groups.setdefault(row.get(block, ""), {}).setdefault(row.get(panel, ""), []).append(row)
    per_row = spec.get("panels_per_row", 2)
    if type(per_row) is not int or per_row < 1:
        raise ValueError("panels_per_row must be a positive integer")
    tables = []
    for title, scenes in groups.items():
        names = list(scenes)
        for start in range(0, len(names), per_row):
            pair = names[start:start + per_row]
            span = len(columns) - 1
            shape = layout + layout[1:] * (len(pair) - 1)
            headers = []
            if title:
                headers += [rf"\multicolumn{{{len(shape)}}}{{c}}{{{tex(title)}}} \\", r"\midrule"]
            if panel:
                headings = [tex(spec.get("panel_labels", {}).get(s, s)) for s in pair]
                headers.append(" & ".join([""] + [rf"\multicolumn{{{span}}}{{c}}{{{s}}}"
                                                   for s in headings]) + r" \\")
                headers.append("".join(rf"\cmidrule(lr){{{2+i*span}-{1+(i+1)*span}}}"
                                       for i in range(len(pair))))
            headers.append(" & ".join([labels[0]] + labels[1:] * len(pair)) + r" \\")
            aligned = {}
            for i, scene in enumerate(pair):
                entries = [table_cells(row, columns) for row in scenes[scene]]
                ranked = decorate(entries, directions, spec.get("colored", True))
                seen = set()
                for j, cells in enumerate(ranked):
                    key = cells[0] if panel else j
                    if key in seen:
                        raise ValueError(f"Duplicate row {key} in {scene}. Filter or split the protocol.")
                    seen.add(key)
                    line = aligned.setdefault(key, [cells[0]] + ["---"] * (len(shape) - 1))
                    line[1 + i*span:1 + (i+1)*span] = cells[1:]
            body = [" & ".join(cells) + r" \\" for cells in aligned.values()]
            pad = 2.5 if len(shape) > 8 else 4
            tables.append(tabular(shape, headers, body, pad))
    return PANEL_BREAK.join(tables)


def render(spec, root, out, tex_dir):
    """Resolve CSV against root, and graphic includes against the TeX compile directory."""
    name, kind, width = spec["name"], spec["kind"], spec["width"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]*", name):
        raise ValueError("Use letters, digits and hyphens in asset names")
    if kind not in {"line", "scatter", "table"} or width not in {"single", "double"}:
        raise ValueError("Expected line/scatter/table and single/double")
    with (root / spec["csv"]).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        required = list(spec.get("where", {}))
        if kind == "table":
            required.extend(col["key"] for col in spec["columns"])
            required.extend(spec[k] for k in ("panel", "block") if spec.get(k))
        else:
            required.extend(spec[k] for k in ("group", "x", "y"))
        if set(required) - set(fields) or len(fields) != len(set(fields)):
            raise ValueError(f"Missing or duplicate CSV headers. Available: {fields}")
        rows = [row for row in reader if all(row[k] == v for k, v in spec.get("where", {}).items())]
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{name}: empty selection or ragged CSV rows")
    out.mkdir(parents=True, exist_ok=True)
    env = ("table" if kind == "table" else "figure") + ("*" if width == "double" else "")
    label = ("tab:" if kind == "table" else "fig:") + name
    table = table_tex(spec, rows) if kind == "table" else ""
    caption = caption_tex(spec["caption"], ranked=r"\cellcolor" in table)
    heading = [r"\caption{" + caption + "}", r"\label{" + label + "}"]
    lines = [r"\begin{" + env + "}[t]", r"\centering"]
    if kind == "table":
        lines += heading + [r"\footnotesize", table]
    else:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams.update({"font.family": "serif", "font.size": 9, "legend.fontsize": 8.5,
                             "pdf.fonttype": 42, "savefig.dpi": 300})
        inches = spec.get("inches", 3.5 if width == "single" else 7.16)
        fig, ax = plt.subplots(figsize=(inches, spec.get("height", 2.55)), layout="constrained")
        groups = {}
        for row in rows:
            groups.setdefault(row[spec["group"]], []).append((number(row[spec["x"]]), number(row[spec["y"]])))
        try:
            for index, (group, points) in enumerate(groups.items()):
                if any(math.isnan(x) for x, y in points):
                    raise ValueError(f"{group}: missing x coordinate")
                if not any(math.isfinite(y) for x, y in points):
                    raise ValueError(f"{group}: all y values are missing")
                if kind == "line" and len(set(x for x, y in points)) != len(points):
                    raise ValueError(f"{group}: repeated x values. Select one condition or aggregate first.")
                x, y = zip(*sorted(points))
                line, marker = LINE_MARKERS[index % len(LINE_MARKERS)]
                ax.plot(x, y, linestyle=line if kind == "line" else "none", marker=marker,
                        color=COLORS[index % len(COLORS)], markersize=4, label=group)
            ax.set(xlabel=spec["xlabel"], ylabel=spec["ylabel"])
            ax.spines[["top", "right"]].set_visible(False)
            ax.legend(frameon=False)
            fig.savefig(out / (name + ".pdf"))
            fig.savefig(out / (name + ".png"))
        finally:
            plt.close(fig)
        pdf = os.path.relpath(out / (name + ".pdf"), tex_dir)
        lines += [r"\includegraphics[width=\linewidth]{\detokenize{" + pdf + "}}"] + heading
    lines += [r"\end{" + env + "}", ""]
    fragment = out / (name + ".tex")
    fragment.write_text("\n".join(lines), encoding="utf-8")
    return fragment


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--root", type=Path, help="CSV base (default: recipe directory)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tex-dir", type=Path, help="Directory where LaTeX runs (default: output)")
    args = parser.parse_args()
    print(render(json.loads(args.spec.read_text()), args.root or args.spec.parent,
                 args.out, args.tex_dir or args.out))
