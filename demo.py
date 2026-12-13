"""Exercise writing and rebuttal locally, plus an optional illustrated response."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def client(root):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit("Choose an empty directory for the synthetic demonstration.")
    work = root / "work"
    command = [sys.executable, str(HERE / "loop.py"), "--work", str(work)]

    def invoke(*args, ok=True):
        result = subprocess.run([*command, *map(str, args)], cwd=root, text=True, capture_output=True)
        if (result.returncode == 0) != ok:
            raise RuntimeError(f"{args}: {result.stdout}\n{result.stderr}")
        return result.stdout if ok else result.stderr

    def put(packet, ok=True):
        path = root / "reply.json"
        path.write_text(json.dumps(packet))
        return invoke("submit", path, ok=ok)

    def check(condition, message):
        if not condition:
            raise RuntimeError(message)

    for src in (HERE / "examples").iterdir():
        shutil.copy(src, root / src.name)
    return invoke, put, check


def response(root):
    work = root / "work"
    invoke, put, check = client(root)
    source = root / "review.txt"
    source.write_text("How does the synthetic error vary with budget at each setting?\n")
    manuscript = root / "manuscript.tex"
    manuscript.write_text("Error was measured.\nTime is measured in seconds.\n")
    index = dict(source=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                 tex_dir=".", items=[dict(id="R1-D1", group="Reviewer 1", lines=[[1, 1]])])
    (root / "index.json").write_text(json.dumps(index))
    invoke("init", "--root", root, "--index", "index.json")
    invoke("align", "In this synthetic example, preserve missing values.")
    plan = dict(id="R1-D1", version=1, question="How should coverage be disclosed?", options=[
        dict(key="A", stance="Show all budgets", tradeoff="One incomplete series", check="Missing error at step two"),
        dict(key="B", stance="Discuss the common subset", tradeoff="Narrower coverage", check="Matched budgets")])
    put(plan)
    invoke("decide", "R1-D1", 2, "A", "--note", "Synthetic decision: show all budgets.")
    job = json.loads(invoke("run"))
    check(job["stage"] == "draft" and job["preferences"], "Lost strategy or preference")
    specs = [json.loads((root / f"{name}.json").read_text()) for name in ("line", "scatter", "table", "panels")]
    draft = dict(id="R1-D1", version=job["version"], artwork=specs,
                 evidence=[dict(path="demo.csv", locator="Variant B, budget 2", finding="Error missing."),
                           dict(path=manuscript.name, locator="Results", finding="Original reporting scope.",
                                excerpt="Error was measured.")],
                 body=(r"In this synthetic example, Variant A's error decreases from 0.42 to 0.34. "
                             r"Variant B has no error measurement at two steps "
                             r"(Fig.~\ref{fig:demo-sensitivity}, Table~\ref{tab:demo-comparison}). "
                             r"Figure~\ref{fig:demo-tradeoff} shows the paired runtime observations. "
                             r"The revised Results paragraph identifies the gap."),
                 limits="Illustrative values only. One missing observation.",
                 changes=[dict(path=manuscript.name, location="Results paragraph",
                               before="Error was measured.", after="The two-step error for Variant B is unavailable."),
                          dict(path=manuscript.name, location="Timing protocol", before="Time is measured in seconds.",
                               after="Time is measured in seconds.")])
    draft["manuscript_quote"] = dict(location="Results paragraph", excerpt=draft["changes"][0]["after"])
    put(draft)
    invoke("decide", "R1-D1", 4, "revise-draft", "--note", "State the number of complete pairs.")
    check("Outdated" in put(draft, ok=False), "Accepted outdated draft")
    draft["version"] = 5
    draft["body"] += " Five of six settings have both measurements."
    put(draft)
    invoke("decide", "R1-D1", 6, "approve", "--note", "Synthetic decision: accept the scoped answer.")
    check("integrate" in invoke("export", ok=False), "Exported a pending manuscript change")
    csv_path = root / "demo.csv"
    csv_path.write_text(csv_path.read_text().replace("1.4", "1.5"))
    check("changed" in invoke("export", ok=False), "Exported obsolete evidence")
    invoke("run")
    check("draft" in invoke("status"), "Did not reopen stale approval")
    draft["version"] = 8
    put(draft)
    invoke("decide", "R1-D1", 9, "approve", "--note", "Synthetic decision: reviewed corrected input.")
    manuscript.write_text("\n".join(c["after"] for c in draft["changes"]) + "\n")
    body = invoke("export")
    (root / "reviewers.tex").write_text(body)
    invoke("preview")
    # Test refinement from an approved reply and the new version boundary.
    job = json.loads(invoke("polish", "R1-D1", "--focus", "writing", "--note", "Shorten the opening."))
    check(job["style"]["instructions"] and job["focus"] == "writing", "Missing reference or focus")
    prose = job["current"]["prose_tex"].replace("In this synthetic example, ", "")
    update = dict(id=job["id"], version=job["version"], stage="polish",
                  focus=job["focus"], note=job["note"], prose_tex=prose)
    put(update)
    check("review" in invoke("status"), "Polishing silently approved a candidate")
    check("Outdated" in put(update, ok=False), "Accepted an obsolete polish packet")
    art = json.loads(invoke("polish", "R1-D1", "--focus", "artwork"))
    panels = next(text for k, text in art["current"]["attachments"].items() if k.endswith("demo-panels.tex"))
    check(panels.count(r"\multicolumn{2}") == 2 and r"\cellcolor[HTML]" in panels and
          r"\textbf{0.34}" in panels and r"\textbf{0.31}" in panels, "Bad within-panel ranking")
    table = next(k for k in art["current"]["attachments"] if k.endswith("demo-comparison.tex"))
    original = (root / table).read_text()
    fix = dict(id=art["id"], version=art["version"], stage="polish", focus="artwork",
               note="Update table header only.", artwork_edits=[dict(target=table, before="2.5", after="5.0")])
    check("measurements" in put(fix, ok=False), "A style edit altered data")
    fix["artwork_edits"] = [dict(target=table, before="Time (s)", after="Runtime (s)")]
    put(fix)
    check((root / table).read_text() == original, "Prior table overwritten")
    invoke("preview", "--id", "R1-D1", "--artwork-only")
    invoke("preview")
    output = work / "R1-D1" / f"v{art['version']+1}" / "demo-comparison.tex"
    check("Runtime (s)" in output.read_text(), "Missing versioned table")
    invoke("decide", "R1-D1", art["version"]+1, "approve", "--note", "Reviewed the polished example.")
    revised = invoke("export")
    check(prose in revised and str(output.relative_to(root)) in revised,
          "Final export omitted a polished reply or attachment")
    print(f"Verified review, export, polishing and preview: {work / 'preview.pdf'}")


def markdown(root, mode):
    invoke, put, check = client(root)
    invoke("init", "--index", mode + ".json")
    writing = mode == "writing"
    if writing:
        check("dependencies" in invoke("run", "--id", "abstract", ok=False), "Started abstract too early")
    else:
        source = root / "reviews.txt"
        original = source.read_text()
        source.write_text(original + "Added question.\n")
        check("changed" in invoke("run", ok=False), "Missed review drift")
        source.write_text(original)

    comparison = "At three steps, Variant B had lower error than Variant A (0.31 versus 0.34)."
    coverage = "Variant B lacks a two-step error measurement."
    sections = {"results": comparison + " " + coverage,
                "abstract": "Variant B had lower error at the largest budget. One intermediate result was missing."}
    replies = {"R1-1": comparison, "R1-2": coverage}
    for key, body in (sections if writing else replies).items():
        job = json.loads(invoke("run"))
        check(job["id"] == key and job["stage"] == "plan", "Incorrect work order")
        packet = dict(id=key, version=job["version"])
        if "dependencies" in job:
            packet["dependencies"] = job["dependencies"]
            check("results" in job["approved"], "Missing prerequisite prose")
        put(dict(packet, question=job.get("brief", job.get("quote")), options=[
            dict(key="A", stance="Use observed pairs", tradeoff="Incomplete coverage",
                 check="Verify each method and budget in the table")]))
        invoke("decide", key, 2, "A", "--note", "Scope the claim to the observed budgets.")
        draft = dict(packet, version=3, body=body, limits="One missing measurement.",
                     evidence=[dict(path="demo.csv", locator="Rows for steps two and three",
                                    finding=comparison + " " + coverage)])
        if writing:
            draft["claims"] = [dict(claim=body, sources=[2])]
            check("one-based" in put(draft, ok=False), "Invalid source accepted")
            draft["claims"][0]["sources"] = [1]
            if key == "abstract":
                check("Outdated" in put(dict(draft, dependencies={"results": 1}), ok=False),
                      "Accepted stale prerequisites")
        elif key == "R1-2":
            draft["body"] += " Extra detail." * 30
        put(draft)
        invoke("decide", key, 4, "approve", "--note", "Verified the synthetic table.")

    invoke("preview")
    if writing:
        first = invoke("export")
        check(first.index("## Abstract") < first.index("## Results"), "Wrong reading order")
        key = "results"
    else:
        check("Over budget" in invoke("export", ok=False), "Exceeded rebuttal budget")
    job = json.loads(invoke("polish", key, "--note", "Shorten the prose."))
    prose = coverage
    if writing:
        prose = "Three-step error was 0.31 for B and 0.34 for A. " + coverage
    put(dict(id=key, version=job["version"], stage="polish", focus="writing", note=job["note"], prose_md=prose))
    invoke("decide", key, 6, "approve", "--note", "Verified the edit.")
    if writing:
        check("changed" in invoke("export", ok=False), "Stale abstract exported")
        check("reopened" in invoke("run"), "Dependent draft stayed approved")
        job = json.loads(invoke("run"))
        put(dict(draft, version=job["version"], dependencies=job["dependencies"]))
        invoke("decide", "abstract", 7, "approve", "--note", "Checked against the updated results.")
    output = root / (mode + ".md")
    invoke("export", "--out", output)
    text = output.read_text()
    check(prose in text and "How did" not in text and "brief" not in text, "Unexpected final prose")
    print(f"Verified {mode}: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Parent directory for fresh demo projects")
    parser.add_argument("--tex", action="store_true", help="Also run the Matplotlib and pdfLaTeX example")
    args = parser.parse_args()
    root = args.out.resolve() if args.out else Path(tempfile.mkdtemp(prefix="paper-loops-"))
    for mode in ("writing", "rebuttal"):
        markdown(root / mode, mode)
    if args.tex:
        response(root / "response")
