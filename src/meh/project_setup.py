"""Set up a project so data/ and output/ stay out of git."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

# Folders whose contents should never be committed.
IGNORED_FOLDERS = ("data", "output")

# How many untracked paths to list in the warning before truncating.
MAX_LISTED = 5


class GitError(RuntimeError):
    """A git command failed; the message is git's own error output."""


# Run git inside `root`. Paths are passed as bytes so any file name works.
def _git(root: Path, *args: str, stdin: bytes | None = None) -> bytes:
    try:
        result = subprocess.run(["git", *args], cwd=root, input=stdin, capture_output=True, check=False)
    except FileNotFoundError as e:
        raise GitError("git is not installed") from e
    if result.returncode != 0:
        raise GitError(os.fsdecode(result.stderr).strip())
    return result.stdout


# Index of the last line that fully matches `pattern`, or -1. The last one is
# what counts, because later .gitignore lines override earlier ones.
def _last(pattern: str, lines: list[str]) -> int:
    return max((i for i, line in enumerate(lines) if re.fullmatch(pattern, line.strip())), default=-1)


# Add whatever is missing to ignore the folder's contents but not its
# .gitkeep. Edits `lines` in place and returns the added lines.
def _add_rules(folder: str, lines: list[str]) -> list[str]:
    added = []

    def insert(at: int, line: str) -> None:
        lines.insert(at, line)
        added.append(line)

    # Rules for the folder itself (data, data/, /data, /data/) make git skip it
    # entirely, so exceptions inside have no effect. Re-include the folder right
    # after such a rule. The rule stays, as `data/` also covers nested folders.
    whole = _last(rf"/?{folder}/?", lines)
    if whole > _last(rf"!/?{folder}/?", lines):
        insert(whole + 1, f"!/{folder}/")

    # Ignore the contents (data/* or data/**; partial rules like data/*.csv
    # don't count), above any exceptions that are already there.
    contents = rf"/?{folder}/\*\*?"
    if _last(contents, lines) < 0:
        at = _last(rf"!/?{folder}/?", lines) + 1
        if at == 0:
            exceptions = (f"!{folder}/", f"!/{folder}/")
            at = next((i for i, line in enumerate(lines) if line.startswith(exceptions)), len(lines))
        insert(at, f"{folder}/*")

    # Keep .gitkeep trackable; the exception only works below the contents rule.
    ignored = _last(contents, lines)
    if _last(rf"!/?{folder}/\.gitkeep", lines) < ignored:
        insert(ignored + 1, f"!{folder}/.gitkeep")
    return added


def create_folders(root: Path) -> list[Path]:
    """Create data/ and output/ in root, each with a .gitkeep. Returns what was created."""
    created = []
    for name in IGNORED_FOLDERS:
        folder = Path(root) / name
        if not folder.is_dir():
            folder.mkdir()  # raises FileExistsError if a file has this name
            created.append(folder)

        # Git doesn't store empty folders; committing this empty file makes
        # the folder exist in fresh clones.
        gitkeep = folder / ".gitkeep"
        if not gitkeep.exists():
            gitkeep.touch()
            created.append(gitkeep)
    return created


def update_gitignore(root: Path) -> list[str]:
    """Add missing data/ and output/ rules to root/.gitignore. Returns the added lines."""
    # Read and write bytes, so existing line endings and characters are kept.
    path = Path(root) / ".gitignore"
    text = os.fsdecode(path.read_bytes()) if path.exists() else ""
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()

    added = []
    for folder in IGNORED_FOLDERS:
        added += _add_rules(folder, lines)

    if added:
        path.write_bytes(os.fsencode(eol.join(lines) + eol))
    return added


def untrack_ignored(root: Path) -> list[str]:
    """Stop tracking ignored files in data/ and output/, keeping them on disk.

    The removal is staged, not committed. Returns the untracked paths, relative
    to root. Raises GitError if git refuses.
    """
    # Tracked files (-c) that match an ignore rule (-i). Git applies the rules
    # itself, so files covered by an exception are not listed.
    out = _git(root, "ls-files", "-z", "-c", "-i", "--exclude-standard", "--", *IGNORED_FOLDERS)
    paths = [p for p in dict.fromkeys(out.split(b"\0")) if p]
    if paths:
        # Paths go through stdin (no command-line length limit) and are taken
        # literally, so names containing * or [ can't match other files.
        # git rejects --pathspec-from-file in a subfolder, so run this from the
        # repo root (--show-cdup is the way up to it), with paths to match.
        prefix = _git(root, "rev-parse", "--show-prefix").rstrip(b"\r\n")
        cdup = os.fsdecode(_git(root, "rev-parse", "--show-cdup")).rstrip("\r\n")
        _git(
            Path(root) / cdup, "--literal-pathspecs", "rm", "--cached", "--quiet",
            "--pathspec-from-file=-", "--pathspec-file-nul",
            stdin=b"\0".join(prefix + p for p in paths),
        )
    return [os.fsdecode(p) for p in paths]


def untracked_warning(paths: list[str], prefix: str = "") -> str:
    """Explain what was untracked and how to remove it from the git history.

    prefix is the project's path inside the repo ("" when it is the repo root).
    """
    # Only mention the folders that actually had tracked files.
    counts = {f: sum(p.startswith(f"{f}/") for p in paths) for f in IGNORED_FOLDERS}
    counts = {f: n for f, n in counts.items() if n}
    folders = " ".join(counts)
    summary = ", ".join(f"{n} in {f}/" for f, n in counts.items())
    listed = "\n".join(f"  {p}" for p in paths[:MAX_LISTED])
    if len(paths) > MAX_LISTED:
        listed += f"\n  ... and {len(paths) - MAX_LISTED} more"

    # filter-repo needs paths relative to the repo root, not the project.
    purge = " ".join(f'--path "{prefix}{f}/"' for f in counts)

    return f"""\
these files were tracked by git and no longer are ({summary}):
{listed}
They are still on your disk. The removal is staged but not committed;
to undo it: git restore --staged {folders}

THIS DOES NOT MAKE THE DATA PRIVATE: anyone who can see the repo can still get
these files from the git history. If the repo is already public, make it private
now and treat the data as exposed.

To remove them from the history (back up your files first):
  1. Commit and push the removal:
       git add .gitignore
       git commit -m "Stop tracking {folders}"
       git push
  2. Make a fresh clone and clean its history
     (install the tool with: pip install git-filter-repo):
       git clone <repo-url> cleaned-repo
       cd cleaned-repo
       git filter-repo --invert-paths {purge}
     This changes all commit hashes and also removes exceptions such as
     .gitkeep; add those back and commit them.
  3. Push to a NEW, empty GitHub repo (GitHub can keep old commits reachable
     in the original one, so delete that or keep it private):
       git remote add origin <new-repo-url>
       git push -u origin --all
       git push origin --tags

Collaborators should not pull: git would delete their copies of these files.
They should clone the new repo into a new folder, copy {folders} over from the
old one, and never push from the old one, which could bring the data back.
If someone already pulled, they can recover the files right after with:
  git restore --source=ORIG_HEAD -- {folders}"""


def setup_project(root: Path) -> list[str]:
    """Create data/ and output/ in root and keep them out of git. Returns warnings."""
    for path in create_folders(root):
        print(f"created {path}")

    # Rules first: they decide which tracked files count as ignored.
    added = update_gitignore(root)
    gitignore = Path(root) / ".gitignore"
    if added:
        print(f"added to {gitignore}: {', '.join(added)}")
    else:
        print(f"skip  {gitignore} (data/ and output/ rules already present)")

    # Outside a git repo there is nothing to untrack; say so and stop.
    try:
        prefix = os.fsdecode(_git(root, "rev-parse", "--show-prefix")).rstrip("\r\n")
    except GitError as e:
        return [f"skipped checking for tracked files: {e}"]

    paths = untrack_ignored(root)
    if not paths:
        print("ok    no ignored files in data/ or output/ are tracked by git")
        return []
    return [untracked_warning(paths, prefix)]
