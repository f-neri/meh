from pathlib import Path

import pytest

from meh.quarto_check import check_quarto_config

# A correctly configured _quarto.yml for the default dest (_meh/quarto).
GOOD = """
project:
  type: default
metadata-files:
  - _meh/quarto/defaults.yml
format:
  html:
    css: _meh/quarto/styles.css
"""


# Each test runs in a fresh temp folder used as the project root (cwd),
# matching how `meh quarto` is run from a project.
@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


# No _quarto.yml: a single warning that includes the expected paths.
def test_no_quarto_yml(proj):
    w = check_quarto_config(proj / "_meh/quarto")
    assert len(w) == 1 and "No _quarto.yml" in w[0]
    assert "_meh/quarto/defaults.yml" in w[0]


# Correct config: no warnings.
def test_correct_config(proj):
    (proj / "_quarto.yml").write_text(GOOD)
    assert check_quarto_config(proj / "_meh/quarto") == []


# List-valued fields and "./" prefixes are still recognised as correct.
def test_list_css_and_dot_prefix(proj):
    (proj / "_quarto.yml").write_text(
        "metadata-files: [./_meh/quarto/defaults.yml]\n"
        "format:\n  html:\n    css: [other.css, _meh/quarto/styles.css]\n"
    )
    assert check_quarto_config(proj / "_meh/quarto") == []


# Both settings missing: both warnings are produced.
def test_missing_both(proj):
    (proj / "_quarto.yml").write_text("project:\n  type: default\n")
    w = check_quarto_config(proj / "_meh/quarto")
    assert any("metadata-files" in x for x in w)
    assert any("format > html > css" in x for x in w)


# Only css is wrong: only the css warning is produced.
def test_wrong_css(proj):
    (proj / "_quarto.yml").write_text(GOOD.replace("_meh/quarto/styles.css", "styles.css"))
    w = check_quarto_config(proj / "_meh/quarto")
    assert any("format > html > css" in x for x in w)
    assert not any(x.startswith("`metadata-files`") for x in w)


# "format: html" (a plain string) has no css, so it should warn, not crash.
def test_format_as_string(proj):
    (proj / "_quarto.yml").write_text("metadata-files: [_meh/quarto/defaults.yml]\nformat: html\n")
    w = check_quarto_config(proj / "_meh/quarto")
    assert any("format > html > css" in x for x in w)


# Dest inside a subfolder: _quarto.yml is found in the parent and the
# expected paths are reported relative to the project root.
def test_quarto_yml_in_parent(proj):
    (proj / "_quarto.yml").write_text(GOOD)
    sub = proj / "sub"
    sub.mkdir()
    assert check_quarto_config(proj / "_meh/quarto") == []
    w = check_quarto_config(sub / "_meh/quarto")
    assert any("sub/_meh/quarto/defaults.yml" in x for x in w)


# dest is the project root itself (`meh quarto .`): _quarto.yml in that same
# folder must be found, with paths written without any folder prefix.
def test_dest_is_project_root(proj):
    (proj / "_quarto.yml").write_text(
        "metadata-files: [defaults.yml]\nformat:\n  html:\n    css: styles.css\n"
    )
    assert check_quarto_config(proj) == []