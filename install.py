"""Install a self-contained Paper Loops skill into a paper project or user profile."""
from argparse import ArgumentParser
from pathlib import Path
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
HOSTS = {"codex": ".agents", "claude": ".claude"}
FILES = (
    "SKILL.md", "LICENSE", "agents/openai.yaml", "planning.md", "response.md", "writing.md",
    "references/editor.md", "references/figures.md", "references/papers.md",
    "loop.py", "workflow.py", "planning.py", "document.py", "polish.py", "artwork.py",
    "method.py", "palette.py", "table_style.py",
    "examples/writing.json", "examples/response.json", "examples/rebuttal.json",
    "examples/strategy.json", "examples/demo.csv", "examples/reviews.txt", "examples/paper.tex",
    "examples/line.json", "examples/scatter.json", "examples/table.json", "examples/panels.json",
    "examples/method.json",
)


def install(parent):
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / "paper-loops"
    if dest.is_symlink() or dest.exists() and not (dest / "SKILL.md").is_file():
        raise ValueError(f"Existing unrelated destination: {dest}")
    with tempfile.TemporaryDirectory(dir=parent) as staging:
        bundle = Path(staging) / "paper-loops"
        for name in FILES:
            target = bundle / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE / name, target)
        backup = None
        if dest.exists():
            if all((dest / name).is_file() and (dest / name).read_bytes() == (bundle / name).read_bytes()
                   for name in FILES):
                print(f"Already installed: {dest}")
                return
            # Keep previous local edits outside the host's skill discovery path.
            backups = parent.parent / "paper-loops-backups"
            backups.mkdir(exist_ok=True)
            backup = Path(tempfile.mkdtemp(dir=backups)) / "paper-loops"
            dest.rename(backup)
        try:
            bundle.rename(dest)
        except OSError:
            if backup:
                backup.rename(dest)
            raise
        if backup:
            print(f"Saved previous version: {backup}")
        print(f"Installed: {dest}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--project", type=Path, help="Existing paper project directory")
    scope.add_argument("--user", action="store_true", help="Install for all projects of the current user")
    parser.add_argument("--host", choices=(*HOSTS, "both"), default="both")
    args = parser.parse_args()
    base = Path.home() if args.user else args.project.expanduser().resolve()
    if not base.is_dir():
        parser.error(f"Project directory does not exist: {base}")
    try:
        for name, folder in HOSTS.items():
            if args.host in (name, "both"):
                install(base / folder / "skills")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
