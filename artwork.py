"""Render a CSV figure, booktabs table or editable method illustration."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import re

from table_style import PANEL_BREAK, decorate, rank_legend, tabular
from palette import COLORS, INK, TONES
from method import render_method

LINE_MARKERS = (("-", "o"), ("--", "s"), ("-.", "^"), (":", "D"), ("-", "v"), ("--", "P"), ("-.", "X"))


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
    """Allow a short takeaway without forcing a redundant conclusion."""
    if isinstance(caption, str):
        parts = re.split(r"(?<=[.!?])\s+", caption.strip(), maxsplit=1)
        if not parts[0]:
            raise ValueError("Supply a self-contained caption")
        summary = parts[0]
        description = parts[1] if len(parts) > 1 else ""
        conclusion = ""
    elif isinstance(caption, dict):
        if not all(isinstance(caption.get(k), str) and caption[k].strip() for k in ("summary", "description")):
            raise ValueError("A structured caption needs summary and description")
        summary, description = caption["summary"].strip(), caption["description"].strip()
        conclusion = caption.get("conclusion", "")
        if not isinstance(conclusion, str):
            raise ValueError("Use text for the optional caption conclusion")
        conclusion = conclusion.strip()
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


def inputs(spec):
    if spec["kind"] == "method":
        return [part["path"] for part in spec["parts"] if part["type"] == "image"]
    return [spec["csv"]]


def outputs(spec, fragment):
    yield fragment
    if spec["kind"] != "table":
        yield fragment.with_suffix(".pdf")
        yield fragment.with_suffix(".png")
    if spec["kind"] == "method":
        yield fragment.with_suffix(".drawio")
        if spec.get("pptx"):
            yield fragment.with_suffix(".pptx")


def read_rows(spec, root):
    with (root / spec["csv"]).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        required = list(spec.get("where", {}))
        if spec["kind"] == "table":
            required.extend(col["key"] for col in spec["columns"])
            required.extend(spec[k] for k in ("panel", "block") if spec.get(k))
        else:
            required.extend(spec[k] for k in ("group", "x", "y"))
            if ("lower" in spec) != ("upper" in spec):
                raise ValueError("Supply both lower and upper interval columns")
            if "lower" in spec:
                required.extend([spec["lower"], spec["upper"]])
        if set(required) - set(fields) or len(fields) != len(set(fields)):
            raise ValueError(f"Missing or duplicate CSV headers. Available: {fields}")
        rows = [row for row in reader if all(row[k] == v for k, v in spec.get("where", {}).items())]
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{spec['name']}: empty selection or ragged CSV rows")
    return rows


def plot(spec, rows, out):
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    groups = {}
    interval = "lower" in spec
    keys = ["x", "y", "lower", "upper"] if interval else ["x", "y"]
    for row in rows:
        group = row[spec["group"]]
        values = tuple(number(row[spec[k]]) for k in keys)
        if not group.strip() or math.isnan(values[0]):
            raise ValueError("Each measurement needs a group and x coordinate")
        if interval:
            _, y, low, high = values
            if not (low <= y <= high or all(math.isnan(v) for v in (low, y, high))):
                raise ValueError(f"{group}: interval must bracket the estimate or all three must be missing")
        groups.setdefault(group, []).append(values)
    order = spec.get("series_order", sorted(groups))
    if not isinstance(order, list) or len(set(order)) != len(order) or not set(groups).issubset(order):
        raise ValueError("series_order must list every plotted group once")
    inches = spec.get("inches", 3.5 if spec["width"] == "single" else 7.16)
    fig = Figure(figsize=(inches, spec.get("height", 2.55)), layout="constrained")
    ax = fig.subplots()
    for index, group in enumerate(order):
        if group not in groups:
            continue
        x, y, *bounds = zip(*sorted(groups[group]))
        if not any(math.isfinite(v) for v in y):
            raise ValueError(f"{group}: all y values are missing")
        line, marker = LINE_MARKERS[index % len(LINE_MARKERS)]
        if spec["kind"] == "line" and len(set(x)) != len(x):
            raise ValueError(f"{group}: repeated x values. Select one condition or aggregate first.")
        color = COLORS[index % len(COLORS)]
        ax.plot(x, y, linestyle=line if spec["kind"] == "line" else "none", marker=marker, lw=1.5,
                color=color, markersize=5, markeredgecolor="white", markeredgewidth=0.6, label=group)
        if interval:
            low, high = bounds
            ax.vlines(x, low, high, color=color, lw=1)
            ax.plot(x, low, "_", color=color)
            ax.plot(x, high, "_", color=color)
    if all(point[0].is_integer() for points in groups.values() for point in points):
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    ax.set_xlabel(spec["xlabel"], fontsize=9, color=INK)
    ax.set_ylabel(spec["ylabel"], fontsize=9, color=INK)
    ax.tick_params(labelsize=8, colors=INK, length=3)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(TONES["muted"])
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=TONES["pale"], lw=0.7)
    ax.legend(frameon=False, fontsize=8, labelcolor=INK)
    fig.savefig(out / (spec["name"] + ".pdf"))
    fig.savefig(out / (spec["name"] + ".png"))


def render(spec, root, out, tex_dir):
    """Resolve inputs against root, and graphic includes against the TeX compile directory."""
    name, kind, width = spec["name"], spec["kind"], spec["width"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]*", name):
        raise ValueError("Use letters, digits and hyphens in asset names")
    if kind not in {"line", "scatter", "table", "method"} or width not in {"single", "double"}:
        raise ValueError("Expected line/scatter/table/method and single/double")
    rows = [] if kind == "method" else read_rows(spec, root)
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
        try:
            import matplotlib
        except ImportError as error:
            raise ValueError("Install matplotlib>=3.6 to render figures") from error
        with matplotlib.rc_context({"pdf.fonttype": 42, "savefig.dpi": 300}):
            if kind == "method":
                render_method(spec, root.resolve(), out)
            else:
                plot(spec, rows, out)
        pdf = os.path.relpath(out / (name + ".pdf"), tex_dir)
        lines += [r"\includegraphics[width=\linewidth]{\detokenize{" + pdf + "}}"] + heading
    lines += [r"\end{" + env + "}", ""]
    fragment = out / (name + ".tex")
    fragment.write_text("\n".join(lines), encoding="utf-8")
    return fragment


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--root", type=Path, help="Input base (default: recipe directory)")
    parser.add_argument("--pptx", action="store_true", help="Also export native PowerPoint objects for a method")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tex-dir", type=Path, help="Directory where LaTeX runs (default: output)")
    args = parser.parse_args()
    try:
        recipe = json.loads(args.spec.read_text())
        if args.pptx:
            if recipe["kind"] != "method":
                parser.error("--pptx requires a method illustration")
            recipe["pptx"] = True
        print(render(recipe, args.root or args.spec.parent, args.out, args.tex_dir or args.out))
    except (KeyError, OSError, TypeError, ValueError, ImportError) as exc:
        parser.error(str(exc))
