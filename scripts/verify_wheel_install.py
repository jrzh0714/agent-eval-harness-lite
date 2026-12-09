"""Build and install a wheel with local tools and no package-index access."""

import json
import os
import shutil
import subprocess
import sys
import tomllib
from email import message_from_bytes
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from verify_clean_install import ROOT, copy_source


def venv_executable(venv, name):
    return venv / ("Scripts" if os.name == "nt" else "bin") / (name + (".exe" if os.name == "nt" else ""))


def run(command, *, cwd, env, expected=0):
    args = [str(part) for part in command]
    print(f"Run: {args}", flush=True)
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=120)
    print(result.stdout, end="", flush=True)
    print(result.stderr, end="", file=sys.stderr, flush=True)
    print(f"Exit: {result.returncode}", flush=True)
    if result.returncode != expected:
        raise RuntimeError(f"expected exit {expected}, got {result.returncode}")
    return result.stdout


def verify_wheel(wheel):
    with ZipFile(wheel) as archive:
        metadata_path, = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
        metadata = message_from_bytes(archive.read(metadata_path))
        if metadata.get("License-Expression") != "MIT AND CC-BY-4.0":
            raise RuntimeError("wheel licence expression differs from the approved distribution terms")
        if set(metadata.get_all("License-File", [])) != {"LICENSE", "DATASET-LICENSE.md"}:
            raise RuntimeError("wheel metadata must identify both licence notices")
        dependencies = metadata.get_all("Requires-Dist", [])
        if any('extra == "dev"' not in dep for dep in dependencies):
            raise RuntimeError("wheel declares a runtime dependency")
        for filename in ("lite.jsonl", "rubrics.json"):
            if archive.read(f"eval/data/{filename}") != (ROOT / "data" / filename).read_bytes():
                raise RuntimeError(f"included {filename} differs from source")
        licenses = metadata_path.removesuffix("METADATA") + "licenses/"
        for filename in ("LICENSE", "DATASET-LICENSE.md"):
            if archive.read(licenses + filename) != (ROOT / filename).read_bytes():
                raise RuntimeError(f"wheel does not preserve {filename}")
    print("Wheel metadata, bundled data bytes, and licence notices verified")


def verify():
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    # Keep PYTHONPATH for the caller's offline build tools, then remove it for the installed CLI.
    tooling_env = {
        key: value for key, value in os.environ.items()
        if not key.startswith("PIP_") and key not in {"PYTHONHOME", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"}
    }
    tooling_env.update(
        PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PIP_CONFIG_FILE=os.devnull,
        PIP_NO_INDEX="1", PIP_NO_CACHE_DIR="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
    )
    runtime_env = dict(tooling_env)
    runtime_env.pop("PYTHONPATH", None)

    with TemporaryDirectory(prefix="b1-wheel-") as temporary:
        workspace = Path(temporary)
        source = workspace / "source"
        copy_source(source)
        wheelhouse = workspace / "wheelhouse"
        run(
            [sys.executable, "-m", "pip", "wheel", "--no-index", "--no-deps", "--no-build-isolation",
             "--wheel-dir", wheelhouse, "."],
            cwd=source, env=tooling_env,
        )
        wheel, = wheelhouse.glob("*.whl")
        verify_wheel(wheel)
        venv = workspace / "venv"
        run([sys.executable, "-m", "venv", "--without-pip", venv], cwd=workspace, env=runtime_env)
        run(
            [sys.executable, "-m", "pip", "--python", venv_executable(venv, "python"),
             "install", "--no-index", "--no-deps", wheel],
            cwd=workspace, env=tooling_env,
        )

        # The working directory contains no eval package or adjacent rubric file.
        dataset = workspace / "case-input.jsonl"
        shutil.copyfile(ROOT / "data" / "lite.jsonl", dataset)
        cli = venv_executable(venv, "eval")
        if run([cli, "--version"], cwd=workspace, env=runtime_env).strip() != metadata["project"]["version"]:
            raise RuntimeError("installed console script reports an incorrect version")
        for agent, exit_code, passed in (("stub-pass", 0, 10), ("stub-mixed", 1, 3)):
            trace = workspace / f"{agent}.jsonl"
            run(
                [cli, "run", "--dataset", dataset, "--judge", "none", "--agent", agent, "--output", trace],
                cwd=workspace, env=runtime_env, expected=exit_code,
            )
            rows = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
            if len(rows) != 10 or sum(row["deterministic"]["passed"] for row in rows) != passed:
                raise RuntimeError(f"incorrect installed CLI result for {agent}")
        print("WHEEL INSTALL SMOKE OK")


if __name__ == "__main__":
    verify()
