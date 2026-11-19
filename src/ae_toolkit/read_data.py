from pathlib import Path


def check_paths_exist(file_paths: list[str]) -> None:

    paths = [Path(str) for str in file_paths]
    dont_exist = [str(path) for path in paths if not path.exists()]
    if dont_exist:
        raise FileNotFoundError(
            f"The following paths do not exist:\n{'\n'.join(dont_exist)}"
        )
