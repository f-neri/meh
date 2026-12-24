"""Grid analysis: run workflow steps across a grid of input combinations.

Each row of the analysis DataFrame is one combination of inputs. Each column
holds either an input (added with `add_input`) or the output of a workflow
step (added with `add_step`). Steps that fail store the raised exception as
their output, so one bad combination doesn't stop the whole workflow.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd

# Public API: names exported by `from meh.grid_analysis import *`
__all__ = ["add_input", "add_step", "failed"]


# Add a new input dimension by cross-joining, so every existing row is
# repeated once per value and each combination of inputs gets its own row
def add_input(analysis: pd.DataFrame, col: str, values: list) -> pd.DataFrame:
    """Add an input column, one row per (existing row x value) combination.

    Parameters
    ----------
    analysis : the analysis DataFrame.
    col : name of the new input column.
    values : the values to try. Any objects are allowed (strings, lists,
        dicts, functions, DataFrames, ...).

    Returns
    -------
    A new DataFrame with ``len(analysis) * len(values)`` rows.
    """
    # merge would silently rename a repeated column to <col>_x and <col>_y
    if col in analysis.columns:
        raise ValueError(f"Column '{col}' already exists in the analysis DataFrame")
    return analysis.merge(
        pd.DataFrame({col: pd.Series(values, dtype=object)}), how="cross"
    )


# Call func for one row, returning the exception instead of raising it.
# If an earlier step already failed for this row, pass that error along
# instead of calling func, so failures don't cascade into new confusing ones
def _safe_call(func: Callable, kwargs: dict) -> Any:
    for value in kwargs.values():
        if isinstance(value, Exception):
            return value
    try:
        return func(**kwargs)
    except Exception as e:  # noqa: BLE001 (an instruction to the linter (ruff); prevents it from reporting a "blind except" warning on this line, since that's exactly what we want)
        return e


# Call func for one row and let any error crash normally (for debugging)
def _raising_call(func: Callable, kwargs: dict) -> Any:
    return func(**kwargs)


# Call func and check it returns a tuple with one item per output column, so
# a mismatch is an error instead of silently dropping or misplacing outputs
def _call_multi_output(func: Callable, out_cols: list[str], kwargs: dict) -> tuple:
    result = func(**kwargs)
    if not isinstance(result, tuple) or len(result) != len(out_cols):
        got = (
            f"{len(result)} items"
            if isinstance(result, tuple)
            else type(result).__name__
        )
        raise ValueError(
            f"Expected a tuple of {len(out_cols)} items for {out_cols}, got {got}"
        )
    return result


# Run one workflow step row by row: read the step's arguments from input
# columns, call func, and store each result in new output column(s)
def add_step(
    analysis: pd.DataFrame,
    out_col: str | list[str],
    func: Callable,
    raise_errors: bool = False,
    **arg_cols: str,
) -> pd.DataFrame:
    """Apply `func` to every row and store the results in `out_col`.

    Parameters
    ----------
    analysis : the analysis DataFrame.
    out_col : name of the new output column. Pass a list of names when
        `func` returns a tuple, to store each item in its own column (one
        name per item). If the step fails, every output column gets the
        exception.
    func : the step function. Use ``functools.partial`` to fix arguments
        shared by all rows (e.g. a metadata table).
    raise_errors : if False (default), an exception raised by `func` is
        stored as that row's output. Set True while developing a step to
        get the normal crash and traceback.
    **arg_cols : ``func_argument="column_name"`` pairs saying which column
        each argument of `func` is read from.

    Returns
    -------
    A copy of `analysis` with the new output column(s).

    Examples
    --------
    >>> analysis = add_step(analysis, "cohort_expr", select_cohort,
    ...                     expression="expression_df", rule="cohort_rule")
    >>> analysis = add_step(analysis, ["expr_out", "safety_out"], split_step,
    ...                     expression="expression_df")
    """
    out_cols = [out_col] if isinstance(out_col, str) else list(out_col)
    call = _raising_call if raise_errors else _safe_call

    # With several outputs, check each row's result before splitting it
    if len(out_cols) > 1:
        step_func = func

        def func(**kwargs):
            return _call_multi_output(step_func, out_cols, kwargs)

    # One dict per row; swap each column name for that row's value
    results = [
        call(func, {arg: row[col] for arg, col in arg_cols.items()})
        for row in analysis.to_dict("records")
    ]

    # Copy so the caller's DataFrame isn't modified; dtype=object stores
    # results (DataFrames, models, exceptions, ...) as-is
    analysis = analysis.copy()
    if len(out_cols) == 1:
        analysis[out_cols[0]] = pd.Series(results, index=analysis.index, dtype=object)
        return analysis

    # Multiple outputs: split each returned tuple across the output columns;
    # a failed row stores its exception in every output column
    for i, col in enumerate(out_cols):
        values = [r if isinstance(r, Exception) else r[i] for r in results]
        analysis[col] = pd.Series(values, index=analysis.index, dtype=object)
    return analysis


# Boolean mask of rows whose value in `col` is an error, for filtering
def failed(analysis: pd.DataFrame, col: str) -> pd.Series:
    """Return True for rows where `col` holds an exception.

    Examples
    --------
    >>> analysis[failed(analysis, "cohort_expr")]
    >>> import traceback
    >>> traceback.print_exception(analysis.loc[0, "cohort_expr"])
    """
    return analysis[col].map(lambda x: isinstance(x, Exception))
