"""Verify the unpacked source in a fresh environment with no installed packages."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib


ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = (
    ".gitattributes", ".gitignore", "DATASET-LICENSE.md", "LICENSE", "MANIFEST.in",
    "README.md", "pyproject.toml", "requirements.txt",
)


def copy_source(destination):
    destination.mkdir()
    for filename in ROOT_FILES:
        shutil.copyfile(ROOT / filename, destination / filename)
    for component in (".github", "data", "eval", "examples", "scripts", "tests"):
        shutil.copytree(
            ROOT / component, destination / component,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
        )


def verify():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    if any(line.strip() and not line.lstrip().startswith("#") for line in requirements.splitlines()):
        raise RuntimeError("requirements.txt declares a runtime dependency")
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if metadata["project"].get("dependencies"):
        raise RuntimeError("pyproject.toml declares a runtime dependency")
    with TemporaryDirectory(prefix="b1-clean-") as directory:
        destination = Path(directory) / "clone"
        copy_source(destination)
        venv = Path(directory) / "venv"
        env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
        env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True, env=env)
        interpreter = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        for agent, expected_code, expected_count in (("stub-pass", 0, 10), ("stub-mixed", 1, 3)):
            trace = Path(directory) / f"{agent}.jsonl"
            command = [
                str(interpreter), "-m", "eval", "run", "--dataset", "data/lite.jsonl",
                "--agent", agent, "--judge", "none", "--output", str(trace), "--threshold", "1.0",
            ]
            result = subprocess.run(
                command, cwd=destination, capture_output=True, encoding="utf-8", env=env,
            )
            print(result.stdout, end="")
            if result.returncode != expected_code:
                raise RuntimeError(f"{agent} exited {result.returncode}: {result.stderr.strip()}")
            records = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
            if len(records) != 10 or sum(row["deterministic"]["passed"] for row in records) != expected_count:
                raise RuntimeError(f"wrong trace counts for {agent}")
    print("CLEAN INSTALL OK")


if __name__ == "__main__":
    verify()
