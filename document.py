"""Assemble review letters, compact rebuttals and manuscripts in outline order."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from artwork import tex


def render(data, items):
    markdown = data["format"] == "md"
    writing = data["mode"] == "writing"
    compact = data["mode"] == "rebuttal"
    blocks = []
    group = None
    for key, (item, draft) in items.items():
        if group != item["group"]:
            group = item["group"]
            if group:
                blocks.append("## " + group if markdown else r"\section{" + tex(group) + "}")
        title = item["title"]
        if title:
            blocks.append("### " + title if markdown else r"\subsection{" + tex(title) + "}")
        if not writing and not compact:
            if markdown:
                blocks.append("\n".join("> " + line for line in item["quote"].splitlines()))
            else:
                blocks.append(r"{\itshape " + tex(item["quote"]) + "}")
        body = draft["body"]
        if not writing and not compact:
            body = ("**Response:** " if markdown else r"\noindent\textbf{Response:} ") + body
        blocks.append(body)
        if passage := draft.get("manuscript_quote"):
            if markdown:
                blocks.append(passage["location"] + "\n\n" + "\n".join(
                    "> " + line for line in passage["excerpt"].splitlines()))
            else:
                blocks.append(r"\begin{quote}\textbf{" + tex(passage["location"]) + "} "
                              + passage["excerpt"] + r"\end{quote}")
        blocks.extend(r"\input{" + name + "}" for name in draft["fragments"])
    return "\n\n".join(blocks)


def counts(body):
    return {"words": len(body.split()), "characters": len(body)}


def check_limits(data, body):
    for unit, total in counts(body).items():
        limit = data["limits"].get(unit)
        if limit and total > limit:
            raise ValueError(f"Over budget: {total}/{limit} {unit} including headings")


def preview(data, fragment, dest):
    if dest.suffix.lower() != ".pdf":
        raise ValueError("TeX preview output must be a PDF")
    tex_dir = Path(data["root"]) / data["tex_dir"]
    if data.get("template"):
        template = (Path(data["root"]) / data["template"]).read_text()
        if template.count("%PAPER_LOOPS_BODY%") != 1:
            raise ValueError("Preview template needs one %PAPER_LOOPS_BODY% marker")
        source = template.replace("%PAPER_LOOPS_BODY%", fragment)
    else:
        source = r"""\documentclass{article}
\usepackage{amsmath,amssymb,booktabs,graphicx,xcolor,colortbl}
\usepackage[margin=1in]{geometry}
\begin{document}
""" + fragment + "\n" + r"\end{document}" + "\n"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as scratch:
        tmp = Path(scratch)
        path = tmp / "preview.tex"
        path.write_text(source)
        latex = ["pdflatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                 f"-output-directory={tmp}", str(path)]
        commands = [(latex, tex_dir)]
        if r"\bibliography{" in source:
            commands.extend([(["bibtex", path.stem], tmp), (latex, tex_dir)])
        commands.append((latex, tex_dir))
        env = os.environ.copy()
        for name in ("BIBINPUTS", "BSTINPUTS"):
            env[name] = str(tex_dir) + os.pathsep + env.get(name, "")
        for command, cwd in commands:
            result = subprocess.run(command, cwd=cwd, env=env, text=True, errors="replace",
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode:
                raise ValueError(result.stdout[-2000:])
        log = path.with_suffix(".log").read_text(errors="replace")
        warnings = [line for line in log.splitlines()
                    if any(issue in line for issue in ("Overfull", "undefined references",
                                                       "undefined citations", "multiply defined"))]
        if warnings:
            raise ValueError("\n".join(warnings))
        path.with_suffix(".pdf").replace(dest)
    print(dest)
