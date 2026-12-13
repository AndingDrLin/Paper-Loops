"""Focused revisions to an existing reply, with versioned TeX attachments."""
from collections import defaultdict
from copy import deepcopy
from difflib import unified_diff
import os
from pathlib import Path
import re

from artwork import caption_tex

ATTACHMENT = re.compile(r"\\(?:input\{|begin\{(?:figure|table)\*?\})")
INPUT = re.compile(r"\\input\{([^{}]+)\}")
REF = re.compile(r"\\(?:ref|cref|Cref|eqref|autoref|pageref)\{([^{}]+)\}")
LABEL = re.compile(r"\\label\{((?:fig|tab):[^{}]+)\}")
RESOURCE = re.compile(r"\\(?:label|input|includegraphics(?:\[[^\]]*\])?)\{(?:\\detokenize\{)?([^{}]+)")
CAPTION = re.compile(r"(?m)^[ \t]*\\caption\{(.+)\}[ \t]*$")


def split_answer(answer):
    attachment = ATTACHMENT.search(answer)
    if not attachment:
        return answer, ""
    end = len(answer[:attachment.start()].rstrip())
    return answer[:end], answer[end:]


def attachments(root, tex_dir, draft):
    """Only expose files actually included by this reply, never unrelated evidence files."""
    sources = {}
    _, inline = split_answer(draft["body"])
    if inline:
        sources["inline"] = inline
    locked = {(root / path).resolve() for path in draft["hashes"]}
    for name in INPUT.findall(inline) + draft["fragments"]:
        path = (tex_dir / name).resolve()
        if path.suffix == ".tex" and path in locked and path.is_file():
            sources[name] = path.read_text()
    return sources


def owners(drafts, root, tex_dir):
    """Index actual attachment labels, including shared legacy TeX and inline floats."""
    result = {}
    for key, draft in drafts.items():
        for source in attachments(root, tex_dir, draft).values():
            for label in LABEL.findall(source):
                if label in result:
                    raise ValueError(f"Duplicate attachment {label} in {result[label]} and {key}")
                result[label] = key
    return result


def artwork_tex(draft):
    _, inline = split_answer(draft["body"])
    return "\n\n".join([inline, *(r"\input{" + name + "}" for name in draft["fragments"])]).strip()


def order(job, draft, tex_dir, focus, note):
    root = Path(job["root"])
    prose, _ = split_answer(draft["body"])
    sources = attachments(root, root / tex_dir, draft)
    if focus == "artwork" and not sources:
        shared = {job["artwork_owners"][label] for label in REF.findall(prose)
                  if label in job["artwork_owners"]}
        if shared:
            raise ValueError("Edit the shared artwork at " + ", ".join(sorted(shared)))
        raise ValueError("This item has no attached illustration. Use revise-draft to add new artwork.")
    schema = {"stage": "polish", "focus": focus, "note": note}
    if focus != "artwork":
        schema["prose_tex"] = "Revised prose only. The loop retains the attached tables and figures."
        if job["mode"] == "response":
            schema["manuscript_quote"] = "Optional object: location and verbatim excerpt from changes[].after"
    if focus != "writing":
        schema["artwork_edits"] = [
            {"target": "key in current.attachments", "before": "unique original TeX",
             "after": "replacement TeX, or use caption instead of before/after"}
        ]
    # The current version and latest instruction take precedence over earlier rewrites.
    job.update(stage="polish", focus=focus, note=note, schema=schema,
               current=dict(prose_tex=prose, attachments=sources, limits=draft["limits"],
                            evidence=draft["evidence"], changes=draft["changes"],
                            manuscript_quote=draft.get("manuscript_quote")))
    if draft["claims"]:
        job["current"]["claims"] = draft["claims"]
    if job.get("dependencies"):
        schema["dependencies"] = job["dependencies"]
    if job["format"] == "md":
        schema["prose_md"] = schema.pop("prose_tex")
        job["current"].pop("prose_tex")
        job["current"]["prose_md"] = draft["body"]
        schema.pop("artwork_edits", None)
    job["history"] = [{k: event[k] for k in ("state", "selected", "action", "note") if k in event}
                      for event in job["history"] if "note" in event]
    return job


def table_values(source):
    """Preserve the order of displayed measurements, including explicit missing cells."""
    for body in re.findall(r"\\begin\{tabular\}(.*?)\\end\{tabular\}", source, re.S):
        body = re.sub(r"\\cellcolor(?:\[[^\]]*\])?\{[^{}]*\}", "", body)
        body = re.sub(r"\\(?:textbf|underline)\{([^{}]*)\}", r"\1", body)
        for line in body.splitlines():
            cells = re.split(r"(?<!\\)&", line)
            values = []
            for value in cells[1:]:
                value = value.strip().removesuffix(r"\\").strip()
                # Some columns report two errors on one common mask (baseline / ours).
                for part in value.split("/"):
                    number = part.strip().removesuffix(r"\%")
                    if re.fullmatch(r"---?|[+-]?[\d,.]+(?:\\textsuperscript\{\*\})?", number):
                        values.append(number)
            if values:
                yield values


def edit_attachment(source, edits):
    text = source
    for edit in edits:
        if "caption" in edit:
            matches = list(CAPTION.finditer(text))
            if len(matches) != 1:
                raise ValueError("Select one caption with an exact before/after edit")
            match = matches[0]
            caption = caption_tex(edit["caption"], ranked=r"\cellcolor" in text)
            text = text[:match.start(1)] + caption + text[match.end(1):]
        else:
            before, after = edit["before"], edit["after"]
            if not before or text.count(before) != 1:
                raise ValueError("Artwork edit needs a unique original TeX anchor")
            text = text.replace(before, after, 1)
    if RESOURCE.findall(text) != RESOURCE.findall(source) or REF.findall(text) != REF.findall(source):
        raise ValueError("Keep existing labels, inputs, graphics and references when polishing")
    if list(table_values(text)) != list(table_values(source)):
        raise ValueError("Table measurements or their order changed. Use revise-draft for data changes.")
    if r"\rowcolor" in text or r"\columncolor" in text:
        raise ValueError("Use cell-level ranking only")
    if re.search(r"\\caption\{(?!\\textbf\{)", text):
        raise ValueError("Bold the opening summary of the caption")
    return text


def revise(draft, packet, root, tex_dir, out):
    """Return a copy of the draft. Only changed attachments get new paths."""
    focus = packet["focus"]
    if focus not in {"writing", "artwork", "both"}:
        raise ValueError("Unknown polish focus")
    old, tail = split_answer(draft["body"])
    prose = packet.get("prose_tex", old)
    edits = packet.get("artwork_edits", [])
    if not isinstance(prose, str) or not isinstance(edits, list):
        raise ValueError("Expected prose_tex text and an artwork_edits list")
    if (not prose.strip() or ATTACHMENT.search(prose) or RESOURCE.findall(old) != RESOURCE.findall(prose)
            or sorted(REF.findall(old)) != sorted(REF.findall(prose))):
        raise ValueError("Provide prose with the existing references, without attached floats or inputs")
    if (focus == "writing" and edits) or (focus == "artwork" and prose != old):
        raise ValueError("The revision exceeds the selected polish focus")
    sources = attachments(root, tex_dir, draft)
    grouped = defaultdict(list)
    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError("Each artwork edit must be a JSON object")
        target = edit["target"]
        if target not in sources:
            raise ValueError(f"Unknown attachment {target}. Choose a key from current.attachments")
        grouped[target].append(edit)
    files = {}
    revised = deepcopy(draft)
    changes = list(unified_diff(old.splitlines(), prose.splitlines(), "prose", "prose", lineterm=""))
    # Apply inline changes against the original answer before rebasing any input paths.
    for target in sorted(grouped, key=lambda name: name != "inline"):
        source = sources[target]
        text = edit_attachment(source, grouped[target])
        if text == source:
            continue
        changes.extend(unified_diff(source.splitlines(), text.splitlines(), target, target, lineterm=""))
        if target == "inline":
            tail = text
        else:
            dest = out / Path(target).name
            if dest in files:
                raise ValueError(f"Conflicting output names: {dest.name}")
            files[dest] = text
            name = os.path.relpath(dest, tex_dir)
            tail = tail.replace(r"\input{" + target + "}", r"\input{" + name + "}")
            revised["fragments"] = [name if f == target else f for f in revised["fragments"]]
            # A response and its manuscript edit may include the same table from different directories.
            original = (tex_dir / target).resolve()
            for change in revised["changes"]:
                manuscript = root / change["path"]
                old_input = r"\input{" + os.path.relpath(original, manuscript.parent) + "}"
                if old_input not in change["after"]:
                    continue
                if change["after"] in manuscript.read_text():
                    change["before"] = change["after"]
                new_input = r"\input{" + os.path.relpath(dest, manuscript.parent) + "}"
                change["after"] = change["after"].replace(old_input, new_input)
            for path in list(revised["hashes"]):
                if (root / path).resolve() == original:
                    del revised["hashes"][path]
            for entry in revised["evidence"]:
                if (root / entry["path"]).resolve() == original:
                    entry["path"] = os.path.relpath(dest, root)
    revised["body"] = prose + tail
    return revised, files, "\n".join(changes)
