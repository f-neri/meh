"""Expression matrix utilities."""

from __future__ import annotations

from os import PathLike

import pandas as pd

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
    annot : path to a tab-separated annotation file, or a DataFrame,
        with `probe_col` and `gene_col` columns.
    collapse : "mean" (average probes per gene) or "maxvar"
        (keep the most variable probe per gene).
    """
    if collapse not in ("mean", "maxvar"):
        raise ValueError("collapse must be 'mean' or 'maxvar'")
    if id_col not in expr.columns:
        raise KeyError(f"id_col '{id_col}' not in expr")

    if not isinstance(annot, pd.DataFrame):
        annot = pd.read_csv(annot, sep="\t", usecols=[probe_col, gene_col])
    annot = annot[[probe_col, gene_col]].dropna().drop_duplicates(probe_col)
    p2g = annot.set_index(probe_col)[gene_col]

    X = expr.set_index(id_col)
    probes = X.columns.intersection(p2g.index)
    if verbose:
        print(f"{len(probes)}/{X.shape[1]} probes mapped")
    if len(probes) == 0:
        raise ValueError("no probes matched the annotation")
    X = X[probes]
    genes = p2g[probes]

    if collapse == "mean":
        out = X.T.groupby(genes.values).mean().T
    else:
        best = X.var().groupby(genes.values).idxmax()
        out = X[best.values]
        out.columns = best.index

    out.columns.name = None
    out.index.name = id_col
    return out.reset_index()
