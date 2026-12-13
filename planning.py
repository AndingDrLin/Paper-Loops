"""Prepare a whole-paper design job and keep its proposed tests linked to the outline."""
import json

from workflow import HERE, digest, fields, index_items, local, require, settings, worker


def design(args):
    root = args.root.resolve()
    mode = args.mode or ("response" if args.source else "writing")
    require((mode == "writing" and args.idea and args.idea.strip()) or (mode != "writing" and args.source),
            "Use --idea for writing and --source for response/rebuttal")
    fmt = args.format or "md"
    limits = {k: v for k, v in vars(args).items() if k in ("words", "characters") and v is not None}
    config = dict(mode=mode, format=fmt, limits=limits, context=args.context)
    settings(config, root)
    job = dict(stage="design", root=str(root), **config, goal=args.goal,
               instructions=(HERE / "planning.md").read_text(),
               patterns=(HERE / "references" / "papers.md").read_text())
    if args.source:
        path = local(root, args.source)
        config.update(source=args.source, sha256=digest(path))
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        require(any(line.strip() for line in lines), "Empty review source")
        job["review_lines"] = dict(enumerate(lines, 1))
        item = dict(id="R1-1", group="Reviewer 1", title="Concern", lines=[[1, 1]],
                    purpose="Answer, evidence priority and space allocation", tests=["E1"])
    else:
        job["idea"] = args.idea
        item = dict(id="results", group="Results", brief="Reader question, evidence and transition",
                    depends_on=[], tests=["E1"])
    test = dict(id="E1", claim="Falsifiable prediction", rival="Strongest alternative explanation",
                protocol="Data, split, intervention and matched baseline",
                metric="Established outcome, units and direction or proof obligation",
                analysis="Independent unit, replication, uncertainty and exclusions",
                decision="Support, ambiguity, reversal and resulting scope",
                budget="Priority, cost, feasibility and stopping rule")
    strategy = dict(question="Decision the reader must make", thesis="Bounded working answer",
                    argument="Reasoning across items in reading order",
                    risks="Contradictions, missing evidence and scope", experiments=[test])
    job["schema"] = dict(**config, strategy=strategy, items=[item])
    if args.auto:
        result = worker(job)
        for key, value in config.items():
            require(result.get(key) == value, f"Design changed {key}")
        require(isinstance(result.get("strategy"), dict), "Missing strategy")
        data = settings(result, root)
        validate(data, result, index_items(data, result))
    else:
        result = job
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(text + "\n")
        print(args.out)
    else:
        print(text)


def validate(data, config, items):
    """Resolve experiment references before mutating a session."""
    strategy = config.get("strategy", data.get("strategy"))
    if strategy is None:
        require(not any(entry.get("tests") for entry in config["items"]), "Tests require a strategy")
        return
    if data["items"]:
        require(strategy == data.get("strategy"), "Use the existing strategy when adding items")
    fields(strategy, "question thesis argument risks")
    tests = strategy.get("experiments")
    require(isinstance(tests, list), "Supply experiments (use [] for a clarification)")
    available = set()
    for test in tests:
        fields(test, "id claim rival protocol metric analysis decision budget")
        require(test["id"] not in available, f"Duplicate experiment {test['id']}")
        available.add(test["id"])
    used = set()
    for entry in config["items"]:
        refs = entry.get("tests", [])
        require(isinstance(refs, list) and all(isinstance(k, str) and k in available for k in refs),
                f"{entry['id']}: unknown experiment or invalid tests")
        require(len(set(refs)) == len(refs), f"{entry['id']}: repeated experiment")
        used.update(refs)
        item = items[entry["id"]]
        item["tests"] = refs
        if "purpose" in entry:
            fields(entry, "purpose")
            item["purpose"] = entry["purpose"]
    if not data["items"]:
        require(used == available, f"Experiments without a target item: {sorted(available - used)}")
    data["strategy"] = strategy


def summary(data):
    plan = data.get("strategy")
    require(plan, "This index has no strategy. Use design to prepare a new index.")
    parts = [f"## {field.title()}\n\n{plan[field]}" for field in ("question", "thesis", "argument", "risks")]
    parts.append("## Reading order")
    for key, item in data["items"].items():
        purpose = item.get("brief") or item.get("purpose") or item.get("quote")
        refs = ", ".join(item["tests"])
        parts.append(f"**{key}** {purpose}" + (f" ({refs})" if refs else ""))
    for test in plan["experiments"]:
        parts.append(f"## Proposed test {test['id']}\n\n{test['claim']}")
        for field in ("rival", "protocol", "metric", "analysis", "decision", "budget"):
            parts.append(f"**{field.title()}** {test[field]}")
    return "\n\n".join(parts)
