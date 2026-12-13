"""Booktabs layout and within-panel ranking for response and manuscript tables."""
from decimal import Decimal
import re
from palette import COLORS, tint

RANK_COLORS = tuple(tint(COLORS[0], amount) for amount in (0.32, 0.19, 0.08))
PANEL_BREAK = "\n" + r"\par\vspace{1em}" + "\n"


def rank_legend():
    first, second, third = [
        rf"\colorbox[HTML]{{{color}}}{{{label}}}"
        for color, label in zip(RANK_COLORS, (r"\textbf{first}", "second", "third"))
    ]
    return f"Colors indicate {first}, {second}, and {third} place per column."


def display_number(cell):
    # Rank the displayed precision, including the paper's footnoted estimates.
    match = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)(?:\\%|\\textsuperscript\{\*\})?", cell)
    return Decimal(match[1]) if match else None


def decorate(entries, directions, colored=True):
    """Rank independent numeric columns within one comparable set, preserving ties."""
    result = [list(row) for row in entries]
    for index, order in directions.items():
        values = [display_number(row[index]) for row in entries]
        measured = [value for value in values if value is not None]
        if len(measured) < 2:
            continue
        levels = sorted(set(measured), reverse=order is max)
        places = {value: i for i, value in enumerate(levels[:3])}
        for row, value in zip(result, values):
            if value not in places:
                continue
            place = places[value]
            if place == 0:
                row[index] = rf"\textbf{{{row[index]}}}"
            if colored and len(levels) >= 3:
                row[index] = rf"\cellcolor[HTML]{{{RANK_COLORS[place]}}}" + row[index]
    return result


def tabular(layout, headers, body, pad):
    return "\n".join([
        r"\begingroup", rf"\setlength{{\tabcolsep}}{{{pad}pt}}",
        r"\renewcommand{\arraystretch}{1.07}", r"\begin{tabular}{@{}" + layout + "@{}}",
        r"\toprule", *headers, r"\midrule", *body, r"\bottomrule", r"\end{tabular}", r"\endgroup",
    ])
