import pandas as pd
import pytest

from ae_toolkit.expression import probes_to_genes


@pytest.fixture
def annot():
    return pd.DataFrame(
        {
            "ProbeName": ["p1", "p2", "p3", "p4", "p5"],
            "GeneName": ["A", "A", "B", None, "C"],
        }
    )


@pytest.fixture
def expr():
    return pd.DataFrame(
        {
            "RID": ["s1", "s2", "s3"],
            "p1": [1.0, 2.0, 3.0],  # A, low variance
            "p2": [0.0, 10.0, 20.0],  # A, high variance
            "p3": [5.0, 5.0, 5.0],  # B
            "p4": [9.0, 9.0, 9.0],  # unannotated, dropped
            "unknown": [7.0, 7.0, 7.0],  # not in annotation, dropped
        }
    )


def test_mean_is_default(expr, annot):
    out = probes_to_genes(expr, annot, verbose=False)
    assert list(out.columns) == ["RID", "A", "B"]
    assert out["A"].tolist() == [0.5, 6.0, 11.5]
    assert out["B"].tolist() == [5.0, 5.0, 5.0]


def test_maxvar_keeps_most_variable_probe(expr, annot):
    out = probes_to_genes(expr, annot, collapse="maxvar", verbose=False)
    assert out["A"].tolist() == [0.0, 10.0, 20.0]


def test_preserves_sample_ids(expr, annot):
    out = probes_to_genes(expr, annot, verbose=False)
    assert out["RID"].tolist() == ["s1", "s2", "s3"]


def test_reads_annotation_file(tmp_path, expr, annot):
    path = tmp_path / "annot.txt"
    annot.assign(Extra=1).to_csv(path, sep="\t", index=False)
    out = probes_to_genes(expr, path, verbose=False)
    assert set(out.columns) == {"RID", "A", "B"}


def test_duplicate_probe_rows_use_first(expr, annot):
    dup = pd.concat([annot, pd.DataFrame({"ProbeName": ["p3"], "GeneName": ["Z"]})])
    out = probes_to_genes(expr, dup, verbose=False)
    assert "Z" not in out.columns


def test_invalid_collapse(expr, annot):
    with pytest.raises(ValueError, match="collapse"):
        probes_to_genes(expr, annot, collapse="median")


def test_missing_id_col(expr, annot):
    with pytest.raises(KeyError):
        probes_to_genes(expr, annot, id_col="sample")


def test_no_probes_matched(annot):
    bad = pd.DataFrame({"RID": ["s1"], "x": [1.0]})
    with pytest.raises(ValueError, match="no probes"):
        probes_to_genes(bad, annot, verbose=False)
