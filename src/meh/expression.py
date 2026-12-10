"""Expression matrix utilities."""

from __future__ import annotations

from os import PathLike
from pathlib import Path

import pandas as pd

from .read_data import read_file

# Public API: names exported by `from meh.expression import *`
__all__ = ["probes_to_genes"]


def probes_to_genes(
    expr: pd.DataFrame,
    annot: str | PathLike | pd.DataFrame,
    id_col: str = "RID",
    collapse: str = "mean",
    probe_col: str = "ProbeName",
    gene_col: str = "GeneName",
    verbose: bool = True,
) -> pd.DataFrame:
    """Convert a samples x probes matrix to samples x gene symbols.

    Parameters
    ----------
    expr : samples in rows, probes in columns, plus an `id_col` column.
    annot : path to an annotation file (any format supported by
        `meh.read_data.read_file`: .parquet, .csv, .tsv, .txt, .xlsx, .xls),
        or a DataFrame, with `probe_col` and `gene_col` columns.
    collapse : "mean" (average probes per gene) or "maxvar"
        (keep the most variable probe per gene).
    """
    # Validate arguments up front so errors are clear and fail fast
    if collapse not in ("mean", "maxvar"):
        raise ValueError("collapse must be 'mean' or 'maxvar'")
    if id_col not in expr.columns:
        raise KeyError(f"id_col '{id_col}' not in expr")

    # Load the annotation via read_file, reading only the two needed columns
    # (parquet uses `columns=`, the other readers use `usecols=`)
    if not isinstance(annot, pd.DataFrame):
        cols = [probe_col, gene_col]
        is_parquet = Path(annot).suffix.lower() == ".parquet"
        annot = read_file(annot, **({"columns": cols} if is_parquet else {"usecols": cols}))

    # Build a probe -> gene lookup, dropping missing values and duplicate probes
    annot = annot[[probe_col, gene_col]].dropna().drop_duplicates(probe_col)
    p2g = annot.set_index(probe_col)[gene_col]

    # Keep only probes present in the annotation, and report how many mapped
    X = expr.set_index(id_col)
    probes = X.columns.intersection(p2g.index)
    if verbose:
        print(f"{len(probes)}/{X.shape[1]} probes mapped")
    if len(probes) == 0:
        raise ValueError("no probes matched the annotation")
    X = X[probes]
    genes = p2g[probes]

    # Collapse multiple probes per gene: average them, or keep the most variable
    if collapse == "mean":
        out = X.T.groupby(genes.values).mean().T
    else:
        best = X.var().groupby(genes.values).idxmax()
        out = X[best.values]
        out.columns = best.index

    # Tidy up: clear column-axis name and return id_col as a regular column
    out.columns.name = None
    out.index.name = id_col
    return out.reset_index()