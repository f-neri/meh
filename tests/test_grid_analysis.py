from functools import partial

import pandas as pd
import pytest

from meh.grid_analysis import add_input, add_step, failed


@pytest.fixture
def analysis():
    return pd.DataFrame({"x": [1, 0, 2]})


def inverse(x):
    return 1 / x


# Inputs multiply the rows, and list/None/DataFrame values stay one per row
def test_add_input_crosses_and_keeps_objects(analysis):
    df = pd.DataFrame({"a": [1, 2]})
    out = add_input(analysis, "value", [["p", "q"], None, df])
    assert len(out) == 9
    assert out["x"].tolist() == [1, 1, 1, 0, 0, 0, 2, 2, 2]
    assert out["value"][0] == ["p", "q"]
    assert out["value"][1] is None
    assert out["value"][2] is df


def test_add_input_rejects_existing_column(analysis):
    with pytest.raises(ValueError, match="already exists"):
        add_input(analysis, "x", [1])


# The caller's DataFrame is left alone, and its index is kept
def test_add_step_returns_copy_and_keeps_index(analysis):
    analysis.index = [10, 20, 30]
    out = add_step(analysis, "y", partial(pow, exp=2), base="x")
    assert out["y"].to_dict() == {10: 1, 20: 0, 30: 4}
    assert list(analysis.columns) == ["x"]


# DataFrames can be stored as outputs and read back by a later step
def test_dataframe_outputs(analysis):
    out = add_step(analysis, "df", lambda n: pd.DataFrame({"a": range(n)}), n="x")
    out = add_step(out, "n_rows", len_of, df="df")
    assert out["n_rows"].tolist() == [1, 0, 2]


def len_of(df):
    return len(df)


# A failed row stores its error, and later steps pass the same error along
def test_errors_are_stored_and_passed_along(analysis):
    calls = []

    def split(value):
        calls.append(value)
        return value, value * 10

    out = add_step(analysis, "inv", inverse, x="x")
    out = add_step(out, ["a", "b"], split, value="inv")
    assert failed(out, "inv").tolist() == [False, True, False]
    assert isinstance(out["inv"][1], ZeroDivisionError)
    assert out["a"][1] is out["inv"][1] and out["b"][1] is out["inv"][1]
    assert calls == [1.0, 0.5]
    assert out["b"][2] == 5.0


def test_raise_errors_crashes_normally(analysis):
    with pytest.raises(ZeroDivisionError):
        add_step(analysis, "inv", inverse, raise_errors=True, x="x")


# Wrong number of outputs, or not a tuple, is an error rather than lost data
@pytest.mark.parametrize("result", [(1,), (1, 2, 3), "ab"])
def test_output_count_mismatch(analysis, result):
    out = add_step(analysis, ["a", "b"], lambda x: result, x="x")
    assert failed(out, "a").all() and failed(out, "b").all()
    with pytest.raises(ValueError, match="tuple of 2 items"):
        add_step(analysis, ["a", "b"], lambda x: result, raise_errors=True, x="x")
