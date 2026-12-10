"""Check that a project's _quarto.yml points at the copied meh Quarto assets."""
from __future__ import annotations

import os
from pathlib import Path


# Walk up from `start` to find the project's _quarto.yml, so the check works
# even when dest is nested (e.g. _meh/quarto) below the project root.
def find_quarto_yml(start: Path) -> Path | None:
    """Return the nearest _quarto.yml at or above `start`, or None."""
    start = start.resolve()
    for d in (start, *start.parents):
        f = d / "_quarto.yml"
        if f.is_file():
            return f
    return None


# Quarto accepts either a single string or a list for these fields;
# normalise to a list so both forms are checked the same way.
def _as_list(x) -> list:
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


# Normalise paths so "./_meh/quarto/x" and "_meh/quarto/x" compare equal,
# and always use forward slashes (as written in YAML) on every OS.
def _norm(p: str) -> str:
    return os.path.normpath(p).replace(os.sep, "/")


# The YAML block printed in warnings, ready to paste into _quarto.yml.
def snippet(meta: str, css: str) -> str:
    return (
        f"metadata-files:\n  - {meta}\n"
        f"format:\n  html:\n    css: {css}"
    )


def check_quarto_config(dest: Path) -> list[str]:
    """Return warning messages (empty list if _quarto.yml is correctly set up)."""
    # Locate _quarto.yml, starting from dest itself, then its parents
    dest = Path(dest).resolve()
    qfile = find_quarto_yml(dest)

    # No _quarto.yml at all: tell the user to create one, with paths
    # relative to the current directory (assumed to be the project root).
    if qfile is None:
        meta, css = (_norm(os.path.relpath(dest / n)) for n in ("defaults.yml", "styles.css"))
        return [f"No _quarto.yml found. Create one in the project root with:\n{snippet(meta, css)}"]

    # Expected paths, written relative to _quarto.yml's folder, because
    # that is how Quarto resolves them.
    root = qfile.parent
    meta = _norm(os.path.relpath(dest / "defaults.yml", root))
    css = _norm(os.path.relpath(dest / "styles.css", root))

    # PyYAML is optional: without it, skip the check but still show the
    # expected settings so the command never fails.
    try:
        import yaml
    except ImportError:
        return [f"PyYAML not installed; skipped checking {qfile}. It should contain:\n{snippet(meta, css)}"]

    # Parse _quarto.yml safely; an empty or non-mapping file is treated as
    # having no settings, and a broken file is reported rather than raised.
    try:
        cfg = yaml.safe_load(qfile.read_text()) or {}
    except yaml.YAMLError as e:
        return [f"Could not parse {qfile}: {e}"]
    if not isinstance(cfg, dict):
        cfg = {}

    # Check 1: metadata-files must include the copied defaults.yml.
    warnings = []
    if meta not in {_norm(str(p)) for p in _as_list(cfg.get("metadata-files"))}:
        warnings.append(f"`metadata-files` in {qfile} should include: {meta}")

    # Check 2: format > html > css must include the copied styles.css.
    # `format` may be a plain string (e.g. "format: html"), which has no css.
    fmt = cfg.get("format")
    html = fmt.get("html") if isinstance(fmt, dict) else None
    css_list = _as_list(html.get("css")) if isinstance(html, dict) else []
    if css not in {_norm(str(p)) for p in css_list}:
        warnings.append(f"`format > html > css` in {qfile} should include: {css}")

    # If anything is wrong, finish with the full snippet to copy-paste.
    if warnings:
        warnings.append(f"Expected settings:\n{snippet(meta, css)}")
    return warnings