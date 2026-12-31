import subprocess

import pytest

from meh.cli import main
from meh.project_setup import update_gitignore

RULES = "data/*\n!data/.gitkeep\noutput/*\n!output/.gitkeep\n"


def git(root, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=root, check=True, capture_output=True, text=True,
    ).stdout


def write(root, *names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)


def commit_all(root):
    git(root, "add", "-A", "-f")
    git(root, "commit", "-m", "x")


# A fresh git repo, isolated from the user's own git configuration.
@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "no-config"))
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init")
    return root


# Missing .gitignore: created with both rules; running again changes nothing.
def test_creates_gitignore_once(tmp_path):
    update_gitignore(tmp_path)
    assert (tmp_path / ".gitignore").read_text() == RULES
    assert update_gitignore(tmp_path) == []
    assert (tmp_path / ".gitignore").read_text() == RULES


# Existing content is kept, including a last line without a newline and CRLF.
@pytest.mark.parametrize("before, eol", [(b"*.pyc", b"\n"), (b"a\r\n*.pyc\r\n", b"\r\n")])
def test_appends_to_existing(tmp_path, before, eol):
    path = tmp_path / ".gitignore"
    path.write_bytes(before)
    update_gitignore(tmp_path)
    assert path.read_bytes() == before.rstrip() + eol + RULES.encode().replace(b"\n", eol)


# Whether git ignores each path, according to git itself.
def ignored(root, *paths):
    result = subprocess.run(["git", "check-ignore", "--no-index", *paths], cwd=root, capture_output=True, text=True, check=False)
    return set(result.stdout.split())


# Every whole-folder spelling is kept, and only what .gitkeep needs is added.
@pytest.mark.parametrize("rule, extra", [
    ("{}/*", []),
    ("/{}/*", []),
    ("{}/**", []),
    ("{}", ["!/{}/", "{}/*"]),
    ("{}/", ["!/{}/", "{}/*"]),
    ("/{}", ["!/{}/", "{}/*"]),
    ("/{}/", ["!/{}/", "{}/*"]),
])
def test_existing_rules_get_gitkeep_exception(repo, rule, extra):
    folders = ("data", "output")
    (repo / ".gitignore").write_text("".join(rule.format(f) + "\n" for f in folders))
    added = update_gitignore(repo)
    assert added == [x.format(f) for f in folders for x in [*extra, "!{}/.gitkeep"]]
    assert update_gitignore(repo) == []

    write(repo, "data/a.csv", "data/sub/b.csv", "output/c.png", "data/.gitkeep", "output/.gitkeep", "src/data/x.py")
    private = {"data/a.csv", "data/sub/b.csv", "output/c.png"}
    assert ignored(repo, *private, "data/.gitkeep", "output/.gitkeep") == private
    # `data` and `data/` also cover nested folders; that must not change.
    assert bool(ignored(repo, "src/data/x.py")) == (rule in ("{}", "{}/"))


# Complete rules, in either spelling, are left byte-for-byte alone.
@pytest.mark.parametrize("text", [RULES, "/data/**\n!/data/.gitkeep\n/output/*\n!output/.gitkeep\n"])
def test_complete_rules_are_left_alone(tmp_path, text):
    (tmp_path / ".gitignore").write_text(text)
    assert update_gitignore(tmp_path) == []
    assert (tmp_path / ".gitignore").read_text() == text


# Exceptions in the wrong place (above the rule) or below plain `data/` have no
# effect in git; afterwards .gitkeep is trackable and the data still ignored.
@pytest.mark.parametrize("text", [
    "!data/.gitkeep\ndata/*\n",
    "data/\n!data/.gitkeep\n",
    "data/*\n!data/.gitkeep\ndata/\n",
    "data/\ndata/*\n",
])
def test_ineffective_exceptions_are_fixed(repo, text):
    (repo / ".gitignore").write_text(text)
    update_gitignore(repo)
    assert update_gitignore(repo) == []
    write(repo, "data/a.csv", "data/.gitkeep")
    assert ignored(repo, "data/a.csv", "data/.gitkeep") == {"data/a.csv"}


# Partial rules, comments and similar names don't count; only the missing
# folder is added.
def test_only_missing_folder_is_added(tmp_path):
    (tmp_path / ".gitignore").write_text("output/*\n!output/.gitkeep\ndata/*.csv\n# data/\nmydata/\n")
    assert update_gitignore(tmp_path) == ["data/*", "!data/.gitkeep"]


# Files are untracked but stay on disk; exceptions (also those written before
# the rule existed) and same-named nested folders stay tracked.
def test_untracks_and_warns(repo, capsys):
    (repo / ".gitignore").write_text("!data/ref.csv\n")
    names = ["data/a.csv", "data/sub/é [1]*.csv", "output/fig.png"]
    kept = ["data/.gitkeep", "data/ref.csv", "src/data/x.py"]
    write(repo, *names, *kept)
    commit_all(repo)

    main(["setup", str(repo)])

    tracked = git(repo, "ls-files", "-z").split("\0")
    assert set(tracked) - {""} == {".gitignore", *kept}
    assert all((repo / n).exists() for n in names)
    err = capsys.readouterr().err
    assert "2 in data/, 1 in output/" in err and "data/a.csv" in err
    assert '--path "data/" --path "output/"' in err

    # Second run: nothing left to untrack, no warning.
    main(["setup", str(repo)])
    assert capsys.readouterr().err == ""


# Only affected folders are mentioned, and purge paths start at the repo root
# when the project is a subfolder.
def test_project_in_subfolder(repo, capsys):
    write(repo, "proj/data/a.csv", "data/other.csv")
    commit_all(repo)
    main(["setup", str(repo / "proj")])
    err = capsys.readouterr().err
    assert '--invert-paths --path "proj/data/"\n' in err
    assert git(repo, "ls-files").split() == ["data/other.csv"]


# git refuses to drop staged content that exists nowhere else: report it,
# exit non-zero and leave the index alone.
def test_git_refusal_is_reported(repo):
    write(repo, "data/a.csv")
    commit_all(repo)
    (repo / "data/a.csv").write_text("staged")
    git(repo, "add", "-f", "data/a.csv")
    (repo / "data/a.csv").write_text("on disk")
    with pytest.raises(SystemExit) as e:
        main(["setup", str(repo)])
    assert "data/a.csv" in str(e.value)
    assert "data/a.csv" in git(repo, "ls-files")


# Not a git repo: .gitignore is still written and the skipped check is reported.
def test_outside_git_repo(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    main(["setup", str(tmp_path)])
    assert (tmp_path / ".gitignore").read_text() == RULES
    assert "skipped checking" in capsys.readouterr().err


def test_missing_folder(tmp_path):
    with pytest.raises(SystemExit):
        main(["setup", str(tmp_path / "nope")])


# Missing folders are created; an existing one keeps its contents.
def test_creates_missing_folders(repo, capsys):
    write(repo, "data/a.csv")
    main(["setup", str(repo)])
    assert (repo / "output").is_dir()
    # The .gitkeep files are the only thing git offers to add from the folders.
    new = git(repo, "ls-files", "--others", "--exclude-standard").split()
    assert new == [".gitignore", "data/.gitkeep", "output/.gitkeep"]
    assert (repo / "data/a.csv").read_text() == "data/a.csv"
    out = capsys.readouterr().out
    assert f"created {repo / 'output'}" in out and f"created {repo / 'data'}\n" not in out

    # Second run: nothing new is created and an existing .gitkeep is kept as is.
    (repo / "data/.gitkeep").write_text("note")
    main(["setup", str(repo)])
    assert "created" not in capsys.readouterr().out
    assert (repo / "data/.gitkeep").read_text() == "note"


# A file named like one of the folders is reported and left alone.
def test_file_in_place_of_folder(repo):
    write(repo, "data")
    with pytest.raises(SystemExit) as e:
        main(["setup", str(repo)])
    assert "not a folder" in str(e.value)
    assert (repo / "data").is_file()
