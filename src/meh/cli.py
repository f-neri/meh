"""Command-line entry point for meh."""
import argparse
import sys
from importlib.resources import files
from pathlib import Path

from meh.project_setup import GitError, setup_project
from meh.quarto_check import check_quarto_config

# Files shipped in the package's quarto/ folder that `meh quarto` copies.
QUARTO_ASSETS = ("defaults.yml", "styles.css")


def copy_quarto_assets(dest: Path, force: bool = False) -> list[Path]:
    """Copy meh's Quarto assets into dest. Skips existing files unless force."""
    # Create dest if needed and locate the assets inside the installed package
    # (importlib.resources works whether meh is installed or run from source).
    dest.mkdir(parents=True, exist_ok=True)
    src = files("meh") / "quarto"

    # Copy each asset, skipping files that already exist so local edits
    # aren't overwritten unless --force is given.
    written = []
    for name in QUARTO_ASSETS:
        target = dest / name
        if target.exists() and not force:
            print(f"skip  {target} (exists; use --force to overwrite)")
            continue
        target.write_bytes((src / name).read_bytes())
        written.append(target)
        print(f"wrote {target}")
    return written


def main(argv: list[str] | None = None) -> None:
    # Build the CLI: one subcommand per task (`quarto`, `setup`).
    parser = argparse.ArgumentParser(prog="meh")
    sub = parser.add_subparsers(dest="command", required=True)
    q = sub.add_parser("quarto", help="Copy Quarto defaults.yml and styles.css into a project")
    q.add_argument("dest", nargs="?", default="_meh/quarto", help="target folder (default: _meh/quarto)")
    q.add_argument("--force", action="store_true", help="overwrite existing files")
    s = sub.add_parser("setup", help="Create data/ and output/ and keep them out of git")
    s.add_argument("path", nargs="?", default=".", help="project root (default: current folder)")
    args = parser.parse_args(argv)

    # `meh quarto`: copy the assets, then check that _quarto.yml points at
    # them and print warnings (to stderr) with the settings to fix.
    if args.command == "quarto":
        dest = Path(args.dest)
        copy_quarto_assets(dest, force=args.force)
        for warning in check_quarto_config(dest):
            print(f"\nWarning: {warning}", file=sys.stderr)

    # `meh setup`: create and ignore data/ and output/, untrack files already committed
    # there, and explain (on stderr) how to remove them from the history.
    if args.command == "setup":
        root = Path(args.path)
        if not root.is_dir():
            parser.error(f"not a folder: {root}")
        try:
            warnings = setup_project(root)
        except FileExistsError as e:
            sys.exit(f"\nError: {e.filename} exists but is not a folder; rename it and try again.")
        except GitError as e:
            sys.exit(f"\nError: git could not untrack the files; nothing was untracked.\n{e}")
        for warning in warnings:
            print(f"\nWarning: {warning}", file=sys.stderr)


if __name__ == "__main__":
    main()