from pathlib import Path

import pandas as pd


def check_paths_exist(file_paths: list[str]) -> None:

    paths = [Path(str) for str in file_paths]
    dont_exist = [str(path) for path in paths if not path.exists()]
    if dont_exist:
        raise FileNotFoundError(
            f"The following paths do not exist:\n{'\n'.join(dont_exist)}"
        )

def read_file(
    file_path: str | Path,
    *,
    delimiter: str | None = None,
    **kwargs,
) -> pd.DataFrame:
    """Read a CSV, TSV, TXT, or Excel file into a pandas DataFrame."""
    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".parquet":
        return pd.read_parquet(file_path, **kwargs)

    if extension == ".csv":
        return pd.read_csv(file_path, **kwargs)

    if extension in {".tsv", ".txt"}:
        if delimiter is None:
            delimiter = "\t"
        return pd.read_csv(file_path, delimiter=delimiter, **kwargs)

    if extension in {".xlsx", ".xls"}:
        return pd.read_excel(file_path, **kwargs)

    raise ValueError(
        f"Unsupported file format: '{extension or '(no extension)'}'. "
        "Supported formats are .parquet, .csv, .tsv, .txt, .xlsx, and .xls."
    )