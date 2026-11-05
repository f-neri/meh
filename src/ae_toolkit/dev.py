import os
import subprocess
import sys
from pathlib import Path


def check_project(project_path: str | Path = ".") -> bool:
    """Sync a uv project, run checks, and print results. Return True if all pass.

    The target project must include ae-toolkit (or the checking tools) in its
    dependencies. Output is printed for use in terminals and notebooks.
    """

    project = Path(project_path).expanduser().resolve()

    if not (project / "pyproject.toml").is_file():
        raise FileNotFoundError(f"No pyproject.toml found in {project}")

    # Make the current Python environment's executables available to subprocesses
    env = os.environ.copy()
    env["PATH"] = f"{Path(sys.executable).parent}{os.pathsep}{env.get('PATH', '')}"

    checks = {
        "Dependency lockfile": ["uv", "lock", "--check"],
        "Environment synchronization": ["uv", "sync", "--locked"],
        "Linting": ["uv", "run", "--locked", "ruff", "check", "."],
        "Formatting": ["uv", "run", "--locked", "ruff", "format", "--check", "."],
        "Dependencies": ["uv", "run", "--locked", "deptry", "."],
    }

    if (project / "tests").is_dir():
        checks["Unit tests"] = [
            "uv",
            "run",
            "--locked",
            "pytest",
            "-p",
            "no:platformdirs",
        ]

    results = {}

    for name, command in checks.items():
        print(f"\nRunning: {name}", flush=True)

        try:
            result = subprocess.run(
                command,
                cwd=project,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                errors="replace",
            )
            for output in (result.stdout, result.stderr):
                if output:
                    print(output, end="" if output.endswith("\n") else "\n")
            results[name] = result.returncode == 0

        except OSError as exc:
            print(f"Unable to run {name}: {exc}")
            results[name] = False

    # Print summary
    print("\n" + "=" * 45)
    print("PROJECT CHECK SUMMARY")
    print("=" * 45)

    for name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{name:<32} {status}")

    passed_count = sum(results.values())
    total_count = len(results)

    print("-" * 45)
    print(f"Passed: {passed_count}/{total_count}")

    return passed_count == total_count
