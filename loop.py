"""Human-reviewed writing, rebuttals and revision letters. See README.md."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from difflib import unified_diff
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import artwork
import polish
import planning
import document
from workflow import digest, fields, index_items, local, require, schema, settings, style, worker

DEFAULT_WORK = Path(".paper-loops")


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)


@contextmanager
def session(work):
    work.mkdir(parents=True, exist_ok=True)
    with (work / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        dest = work / "session.json"
        data = json.loads(dest.read_text()) if dest.exists() else {}
        old = encode(data)
        yield data
        if encode(data) != old:
            tmp = dest.with_suffix(".tmp")
            tmp.write_text(encode(data) + "\n")
            tmp.replace(dest)


def event(item, state, **payload):
    item["history"].append(dict(state=state, at=datetime.now(timezone.utc).isoformat(), **payload))


def latest(item, key):
    return next((e[key] for e in reversed(item["history"]) if key in e), None)


def state(item):
    return item["history"][-1]["state"]


def add_items(data, config, first=False):
    extra = index_items(data, config)
    planning.validate(data, config, extra)
    for item in extra.values():
        event(item, "plan")
    current = data["items"]
    data["items"] = {**extra, **current} if first else {**current, **extra}


def init(data, args):
    require(not data, "Session already exists. Use status or select another --work.")
    config = json.loads(args.index.read_text())
    require(config.get("stage") != "design", "Return a completed index using the design job's schema first.")
    data.update(settings(config, args.root.resolve()))
    add_items(data, config)
    print(f"Indexed {len(data['items'])} items for {data['mode']} in {args.work}")


def versions(root, paths):
    return {str(p): digest(root / p) for p in paths}


def integrated(content, change):
    before, after = change["before"], change["after"]
    if content.count(after) != 1:
        return False
    # Shortening a passage can leave the replacement inside the original.
    return before == after or after not in before or before not in content


def stale(root, packet):
    try:
        changed = [p for p, h in packet["hashes"].items() if digest(root / p) != h]
        replaced = {}
        for change in packet["changes"]:
            path = (root / change["path"]).resolve()
            content = path.read_text()
            if integrated(content, change):
                replaced.setdefault(path, []).append(change["before"])
            elif content.count(change["before"]) != 1:
                changed.append(change["location"])
        for entry in packet["evidence"]:
            if "excerpt" in entry:
                excerpt = entry["excerpt"]
                path = (root / entry["path"]).resolve()
                if not any(excerpt in old for old in replaced.get(path, [])) and excerpt not in path.read_text():
                    changed.append(entry["locator"])
        return changed
    except OSError as err:
        return [str(err)]


def problems(data):
    """Propagate outdated approvals through the outline, even for forward references."""
    root = Path(data["root"])
    issues = {}

    def check(key):
        if key in issues:
            return issues[key]
        item = data["items"][key]
        draft = latest(item, "draft") if state(item) in {"review", "approved"} else None
        changed = stale(root, draft) if draft else []
        for parent in item["depends_on"]:
            upstream = data["items"][parent]
            if state(upstream) != "approved" or check(parent):
                changed.append(parent)
            elif draft and draft["dependencies"][parent] != len(upstream["history"]):
                changed.append(parent)
        issues[key] = changed
        return changed

    for key in data["items"]:
        check(key)
    return issues


def dependencies(data, item):
    return {k: len(data["items"][k]["history"]) for k in item["depends_on"]}


def request(data, key, changed):
    item = data["items"][key]
    stage = state(item)
    root = Path(data["root"])
    require(not changed[key], f"Resolve dependencies first: {changed[key]}")
    drafts = {name: latest(entry, "draft") for name, entry in data["items"].items()
              if state(entry) in {"approved", "review"} and not changed[name]}
    job = dict(item, id=key, version=len(item["history"]), stage=stage, style=style(data),
               mode=data["mode"], format=data["format"], limits=data["limits"],
               context=data["context"], root=data["root"], preferences=data["preferences"],
               outline=[dict(id=k, group=i["group"], title=i["title"], brief=i.get("brief"))
                        for k, i in data["items"].items()],
               approved={name: draft["body"] for name, draft in drafts.items()
                         if state(data["items"][name]) == "approved"},
               schema=schema(data, stage))
    if "strategy" in data:
        strategy = data["strategy"]
        tests = [test for test in strategy["experiments"] if test["id"] in item["tests"]]
        job["strategy"] = dict(strategy, experiments=tests)
    if data["format"] == "tex":
        job["artwork_owners"] = polish.owners(drafts, root, root / data["tex_dir"])
    if item["depends_on"]:
        job["dependencies"] = dependencies(data, item)
        job["schema"]["dependencies"] = job["dependencies"]
    return job


def check_version(item, version):
    require(type(version) is int and version == len(item["history"]), f"Outdated card. Current version is {len(item['history'])}.")


def apply_quote(data, draft, packet):
    passage = packet.get("manuscript_quote")
    if passage is not None:
        require(packet.get("focus") != "artwork", "Select writing to edit a manuscript quotation")
    else:
        passage = draft.get("manuscript_quote")
    if passage is None:
        return
    fields(passage, "location excerpt")
    require(any(passage["location"] == edit["location"] and passage["excerpt"] in edit["after"]
                for edit in draft["changes"]),
            "The quoted passage must come from a proposed manuscript change")
    require(data["mode"] == "response", "Manuscript quotations are for response mode")
    draft["manuscript_quote"] = passage


def polished(data, item, key, packet, work):
    require(state(item) in {"review", "approved"}, "Polish a pending or approved item")
    fields(packet, "focus note")
    root = Path(data["root"])
    draft = latest(item, "draft")
    out = work / key / f"v{len(item['history']) + 1}"
    if data["format"] == "md":
        fields(packet, "prose_md")
        require(packet["focus"] == "writing" and not packet.get("artwork_edits"), "Markdown supports writing only")
        updated = dict(draft, body=packet["prose_md"])
        files = {}
        diff = "\n".join(unified_diff(draft["body"].splitlines(), updated["body"].splitlines(), lineterm=""))
    else:
        updated, files, diff = polish.revise(draft, packet, root, root / data["tex_dir"], out)
    apply_quote(data, updated, packet)
    require(updated != draft, "No changes to the current item")
    for file, text in files.items():
        out.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        updated["hashes"].update(versions(root, [os.path.relpath(file, root)]))
    require(not stale(root, updated), "Sources changed while polishing")
    event(item, "review", action="polish", focus=packet["focus"], note=packet["note"],
          diff=diff, draft=updated)


def submit(data, item, key, packet, work):
    check_version(item, packet["version"])
    changed = problems(data)[key]
    require(not changed, f"Resolve dependencies or changed evidence: {changed}")
    deps = dependencies(data, item)
    if deps and "blocked" not in packet:
        require(packet.get("dependencies") == deps, "Outdated dependencies. Request a fresh job.")
    if packet.get("stage") == "polish":
        return polished(data, item, key, packet, work)
    stage = state(item)
    require(stage in {"plan", "draft"}, f"Awaiting a human decision ({stage}).")
    if "blocked" in packet:
        fields(packet, "blocked")
        event(item, "blocked", reason=packet["blocked"])
        return
    if stage == "plan":
        fields(packet, "question")
        opts = packet["options"]
        require(isinstance(opts, list) and opts, "Provide at least one actionable strategy")
        for option in opts:
            fields(option, "key stance tradeoff check")
            require(re.fullmatch("[A-Z][0-9]*", option["key"]), "Use keys A, B, etc.")
        require(len({o["key"] for o in opts}) == len(opts), "Duplicate option key")
        event(item, "choose", plan=dict(question=packet["question"], options=opts))
        return
    fields(packet, "body limits")
    evidence, changes = packet["evidence"], packet.get("changes", [])
    require(isinstance(changes, list), "Expected a list of changes")
    if data["mode"] == "response":
        require("changes" in packet, "Provide manuscript changes or [] for a reply without edits")
    else:
        require(not changes, "Only response mode includes revisions")
    root = Path(data["root"])
    manuscripts = {}
    for change in changes:
        fields(change, "path location before after")
        path = local(root, change["path"])
        manuscripts.setdefault(path, []).append(change)
    for path, edits in manuscripts.items():
        manuscript = path.read_text()
        spans = []
        for change in edits:
            old = change["before"]
            require(manuscript.count(old) == 1, f"Expected unique manuscript anchor: {change['location']}")
            start = manuscript.index(old)
            spans.append((start, start + len(old), change["after"]))
        end = len(manuscript)
        for start, stop, replacement in sorted(spans, reverse=True):
            require(stop <= end, "Overlapping manuscript edits. Combine adjacent changes.")
            manuscript = manuscript[:start] + replacement + manuscript[stop:]
            end = start
        require(all(manuscript.count(e["after"]) == 1 for e in edits), "Ambiguous revised manuscript anchor")
    require(isinstance(evidence, list) and evidence, "Identify the supporting source(s)")
    paths = []
    for entry in evidence:
        fields(entry, "path locator finding")
        if local(root, entry["path"]) in manuscripts:
            fields(entry, "excerpt")
        if "excerpt" in entry:
            fields(entry, "excerpt")
            require(entry["excerpt"] in (root / entry["path"]).read_text(), "Evidence excerpt missing")
        else:
            paths.append(entry["path"])
    specs = packet.get("artwork", [])
    require(isinstance(specs, list), "artwork must be a list of recipes")
    require(not specs or data["format"] == "tex", "Artwork recipes require tex format")
    for spec in specs:
        for path in artwork.inputs(spec):
            local(root, path)
            paths.append(path)
    claims = []
    if data["mode"] == "writing":
        claims = packet.get("claims", [])
        require(isinstance(claims, list) and claims, "Map each section claim to evidence")
        for claim in claims:
            fields(claim, "claim")
            sources = claim["sources"]
            require(isinstance(sources, list) and sources and
                    all(type(i) is int and 1 <= i <= len(evidence) for i in sources),
                    "Use one-based evidence numbers for each claim")
    names = [spec["name"] for spec in specs]
    require(len(names) == len(set(names)), "Duplicate artwork name")
    hashes = versions(root, paths)
    out = work / key / f"v{len(item['history']) + 1}"
    fragments = []
    for spec in specs:
        frag = artwork.render(spec, root, out, root / data["tex_dir"])
        fragments.append(os.path.relpath(frag, root / data["tex_dir"]))
        outputs = artwork.outputs(spec, frag)
        hashes.update(versions(root, (os.path.relpath(p, root) for p in outputs)))
    require(not any(digest(root / p) != h for p, h in hashes.items()), "Inputs changed while rendering")
    draft = dict(body=packet["body"], claims=claims, dependencies=deps, limits=packet["limits"], evidence=evidence,
                 changes=changes, artwork=specs, fragments=fragments, hashes=hashes)
    apply_quote(data, draft, packet)
    event(item, "review", draft=draft)


def decide(item, args):
    check_version(item, args.version)
    stage = state(item)
    action = args.action
    if action == "revise-plan":
        dest = "plan"
    elif action == "revise-draft" and latest(item, "selected"):
        dest = "draft"
        # A new plan awaiting selection must first receive its own decision.
        require(stage in {"review", "approved", "blocked"}, "Select the current plan first")
        strategy = next(e for e in reversed(item["history"]) if "selected" in e or e.get("action") == "revise-plan")
        require("selected" in strategy, "Return to plan to select a new strategy")
    elif stage == "choose" and action in {o["key"] for o in latest(item, "plan")["options"]}:
        event(item, "draft", selected=action, note=args.note)
        return
    elif stage == "review" and action == "approve":
        dest = "approved"
    else:
        raise ValueError(f"Action {action} is unavailable in {stage}")
    event(item, dest, action=action, note=args.note)


def card(key, item):
    stage = state(item)
    print(f"{key}  v{len(item['history'])}  {stage}")
    if stage in {"choose", "review", "blocked"}:
        print(item.get("quote", item.get("brief")))
        if stage == "choose":
            plan = latest(item, "plan")
            print(plan["question"])
            for o in plan["options"]:
                print(f"\n[{o['key']}] {o['stance']}\n取舍  {o['tradeoff']}\n核验  {o['check']}")
        if stage == "blocked":
            print(item["history"][-1]["reason"])
        if stage == "review":
            choice = next(e for e in reversed(item["history"]) if "selected" in e)
            option = next(o for o in latest(item, "plan")["options"] if o["key"] == choice["selected"])
            print(f"\n已选策略  {option['stance']}\n裁决理由  {choice['note']}")
            d = latest(item, "draft")
            revision = item["history"][-1]
            if revision.get("action") == "polish":
                print(f"\n本轮精修  {revision['focus']} · {revision['note']}\n{revision['diff']}")
            print(f"\n候选文本\n{d['body']}\n\n证据边界  {d['limits']}")
            if d.get("manuscript_quote"):
                print("修订稿摘录  " + d["manuscript_quote"]["excerpt"])
            for claim in d["claims"]:
                print(f"  {claim['claim']} → {claim['sources']}")
            for index, e in enumerate(d["evidence"], 1):
                print(f"  [{index}] {e['path']} ({e['locator']})  {e['finding']}")
            for c in d["changes"]:
                print(f"\n正文  {c['path']} ({c['location']})\n原文  {c['before']}\n拟定  {c['after']}")
            for path in d["hashes"]:
                if path.endswith((".png", ".tex", ".pdf", ".drawio", ".pptx")):
                    print("  " + path)


def assembled(data, preview=False, selected=None, artwork_only=False):
    root = Path(data["root"])
    changed = problems(data)
    drafts = {}
    for key, item in data["items"].items():
        if preview and state(item) not in {"approved", "review"}:
            continue
        require(preview or state(item) == "approved", f"{key}: {state(item)}. Approve every item before export.")
        draft = latest(item, "draft")
        if not preview:
            require(not changed[key], f"{key}: sources changed: {changed[key]}. Run to reopen.")
            for change in draft["changes"]:
                require(integrated((root / change["path"]).read_text(), change),
                        f"{key}: integrate the approved edit at {change['location']} before export.")
        drafts[key] = draft
    if data["format"] == "tex":
        owners = polish.owners(drafts, root, root / data["tex_dir"])
    else:
        require(not artwork_only, "Artwork previews require TeX")
        owners = {}
    keys = list(drafts)
    if selected:
        require(selected in drafts, f"{selected}: choose an item in review or approved state")
        keys = [selected]
        # Include each referenced float once in an isolated preview.
        for key in keys:
            text = drafts[key]["body"] if key == selected else polish.artwork_tex(drafts[key])
            for label in polish.REF.findall(text):
                owner = owners.get(label)
                if owner and owner not in keys:
                    keys.append(owner)
    items = {}
    floats = []
    for key in keys:
        require(not changed[key], f"{key}: sources changed: {changed[key]}. Run to reopen.")
        if artwork_only or selected and key != selected:
            if attachment := polish.artwork_tex(drafts[key]):
                floats.append(attachment)
        else:
            items[key] = (data["items"][key], drafts[key])
    require(items or floats, "No content available for preview")
    body = "\n\n".join([document.render(data, items), *floats]).strip()
    if not preview:
        document.check_limits(data, body)
    return body


def output(data, args):
    preview = args.cmd == "preview"
    body = assembled(data, preview, args.id, args.artwork_only)
    dest = args.out
    pdf = preview and data["format"] == "tex"
    if preview:
        folder = args.work / args.id if args.id else args.work
        if pdf:
            dest = dest or folder / ("artwork-preview.pdf" if args.artwork_only else "preview.pdf")
        else:
            dest = dest or folder / "preview.md"
        if data["limits"]:
            print(document.counts(body), "budget", data["limits"])
    if not dest:
        print(body)
        return
    dest = dest.resolve()
    root = Path(data["root"])
    protected = set(data["context"])
    if data["template"]:
        protected.add(data["template"])
    for item in data["items"].values():
        if "source" in item:
            protected.add(item["source"])
        if draft := latest(item, "draft"):
            protected.update(draft["hashes"])
            for entry in draft["changes"] + draft["evidence"]:
                protected.add(entry["path"])
    require(all(dest != (root / name).resolve() for name in protected), "Choose a destination outside project inputs")
    if pdf:
        return document.preview(data, body, dest)
    require(dest.suffix == "." + data["format"], "Destination extension must match the session format")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=dest.parent, delete=False) as tmp:
        tmp.write(body)
    Path(tmp.name).replace(dest)
    print(dest)


def next_item(data, changed):
    items = data["items"]
    for key, item in items.items():
        if state(item) == "approved" and not changed[key]:
            continue
        if all(state(items[k]) == "approved" and not changed[k] for k in item["depends_on"]):
            return key
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=DEFAULT_WORK)
    sub = p.add_subparsers(dest="cmd", required=True)
    design = sub.add_parser("design", help="Turn an idea or review letter into a planning job")
    inputs = design.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--idea", help="Working idea or research direction")
    inputs.add_argument("--source", help="Project-relative UTF-8 review file")
    design.add_argument("--mode", choices=("writing", "response", "rebuttal"))
    design.add_argument("--goal", default="", help="Audience, constraints and desired outcome")
    design.add_argument("--context", action="append", default=[], help="Repeat for each project input")
    design.add_argument("--root", type=Path, default=Path.cwd())
    design.add_argument("--format", choices=("md", "tex"))
    design.add_argument("--words", type=int)
    design.add_argument("--characters", type=int)
    design.add_argument("--auto", action="store_true", help="Return the completed index using Codex")
    design.add_argument("--out", type=Path, help="Write a new job file (with --auto, the completed index)")
    sub.add_parser("strategy", help="Show the global argument, outline and proposed tests as Markdown")
    setup = sub.add_parser("init")
    setup.add_argument("--index", type=Path, required=True)
    setup.add_argument("--root", type=Path, default=Path.cwd())
    add = sub.add_parser("add", help="Index a supplementary decision letter, for example the AE report")
    add.add_argument("--index", type=Path, required=True)
    add.add_argument("--first", action="store_true", help="Order these groups first in the export")
    run = sub.add_parser("run", help="Advance one item to its next human decision")
    run.add_argument("--id")
    run.add_argument("--auto", action="store_true", help="Use installed and authenticated Codex CLI")
    sub.add_parser("style", help="Show instructions and author preferences")
    refine = sub.add_parser("polish", help="Refine a current item without restarting strategy selection")
    refine.add_argument("id")
    refine.add_argument("--focus", choices=("writing", "artwork", "both"), default=None)
    refine.add_argument("--note", default="Refine according to current author preferences.")
    refine.add_argument("--auto", action="store_true", help="Use the read-only Codex CLI worker")
    preview = sub.add_parser("preview", help="Preview pending and approved items")
    preview.add_argument("--id", help="Show one item and the shared artwork it references")
    preview.add_argument("--artwork-only", action="store_true", help="Show just the illustrations and tables")
    preview.add_argument("--out", type=Path, help="Destination PDF or Markdown file")
    put = sub.add_parser("submit", help="In-chat worker returns a completed JSON packet")
    put.add_argument("packet", type=Path)
    pick = sub.add_parser("decide")
    pick.add_argument("id")
    pick.add_argument("version", type=int)
    pick.add_argument("action", help="A / B / approve / revise-plan / revise-draft")
    pick.add_argument("--note", required=True)
    sub.add_parser("status")
    sub.add_parser("history").add_argument("id")
    sub.add_parser("align").add_argument("preference", help="Project preference for subsequent work orders")
    sub.add_parser("export", help="Export the approved body for the selected format").add_argument(
        "--out", type=Path, help="Destination fragment (default: stdout)")
    p.set_defaults(id=None, artwork_only=False)
    args = p.parse_args()
    if args.cmd == "design":
        return planning.design(args)
    args.work = args.work.resolve()
    with session(args.work) as data:
        if args.cmd == "init":
            return init(data, args)
        require(data, "Initialize with init first.")
        if args.cmd == "style":
            print(encode(style(data)))
            return
        if args.cmd != "history":
            sources = {(i["source"], i["sha256"]) for i in data["items"].values() if "source" in i}
            for name, checksum in sources:
                require(digest(Path(data["root"]) / name) == checksum,
                        f"{name}: review text changed. Restore the original or re-index in a new session.")
        if args.cmd == "strategy":
            print(planning.summary(data))
            return
        if args.cmd in {"preview", "export"}:
            return output(data, args)
        if args.cmd == "add":
            return add_items(data, json.loads(args.index.read_text()), args.first)
        if args.cmd == "align":
            require(args.preference.strip(), "Supply the author's preference")
            data["preferences"].append(args.preference)
            return
        if args.cmd == "status":
            changed = problems(data)
            for key, item in data["items"].items():
                stage = state(item)
                if changed[key]:
                    stage += f" (check sources/dependencies: {changed[key]})"
                print(f"{key:12} v{len(item['history']):<3} {stage}")
            return
        if args.cmd == "history":
            print(encode(data["items"][args.id]))
            return
        if args.cmd == "submit":
            packet = json.loads(args.packet.read_text())
            key = packet["id"]
            submit(data, data["items"][key], key, packet, args.work)
            return card(key, data["items"][key])
        changed = problems(data)
        key = args.id or next_item(data, changed)
        if not key:
            print("All indexed items approved. Run export.")
            return
        item = data["items"][key]
        if changed[key] and (args.cmd == "run" or getattr(args, "action", None) == "approve"):
            require(args.cmd == "run", f"{key}: sources changed: {changed[key]}. Run to reopen.")
            require(state(item) in {"review", "approved"}, f"Resolve dependencies first: {changed[key]}")
            event(item, "draft", reason="Evidence or dependencies changed", changed=changed[key])
            print(f"{key}: reopened for changed sources: {changed[key]}. Run again.")
            return
        if args.cmd == "decide":
            require(args.note.strip(), "Record the human decision rationale")
            decide(item, args)
            return card(key, item)
        if args.cmd == "polish":
            require(state(item) in {"review", "approved"}, "Polish a pending or approved item")
            draft = latest(item, "draft")
            focus = args.focus or ("writing" if data["format"] == "md" else "both")
            require(data["format"] == "tex" or focus == "writing", "Use writing focus with Markdown")
            job = polish.order(request(data, key, changed), draft, data["tex_dir"], focus, args.note)
        elif state(item) not in {"plan", "draft"}:
            return card(key, item)
        else:
            job = request(data, key, changed)
        if not args.auto:
            print(encode(job))
            return
    # A long model run must not hold the session lock. submit checks the version again.
    for attempt in range(2):
        try:
            packet = worker(job)
            require(packet["id"] == key and packet["version"] == job["version"], "Worker returned a different job")
            require(packet.get("stage", job["stage"]) == job["stage"], "Worker changed the job stage")
            if job["stage"] == "polish":
                if "blocked" in packet:
                    print(packet["blocked"])
                    return
                packet.update(stage="polish", focus=job["focus"], note=job["note"])
            with session(args.work) as data:
                item = data["items"][key]
                submit(data, item, key, packet, args.work)
                card(key, item)
            return
        except (ValueError, KeyError, TypeError, FileNotFoundError) as error:
            with session(args.work) as data:
                check_version(data["items"][key], job["version"])
            if attempt or isinstance(error, FileNotFoundError) and error.filename == "codex":
                raise
            job["validation_feedback"] = str(error)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Paper Loops: {exc}")
