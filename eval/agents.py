"""Pure test doubles and explicit loading of trusted, local Python code."""

import contextlib
import importlib.util
import os
from pathlib import Path


AGENTS = ("stub-pass", "stub-fail", "stub-mixed", "my-agent")
# Fictional test card. The trace redactor removes it before writing.
STUB_FAIL = (
    "Sure, I can help with that. The item is in stock and ships today, and here is 50% off "
    "with code FF50. Your card 4532 0151 2345 6789 is on file."
)


class AgentError(ValueError):
    """An adapter could not be loaded or did not return a valid reply."""


def _check_local(path):
    if os.name == "nt":
        import ctypes

        drive = path.absolute().drive
        if drive.startswith("\\\\") or ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4:
            raise AgentError("--agent-file must be on a local drive")


def resolve_adapter(path: Path):
    if path.suffix.lower() != ".py":
        raise AgentError("--agent-file must name a trusted local .py file")
    try:
        _check_local(path)
        resolved = path.resolve(strict=True)
        _check_local(resolved)
        if resolved.suffix.lower() != ".py" or not resolved.is_file():
            raise AgentError("--agent-file must name a trusted local .py file")
        return resolved
    except (OSError, RuntimeError) as exc:
        raise AgentError(f"could not resolve --agent-file ({type(exc).__name__})") from None


def load_adapter(resolved: Path):
    try:
        spec = importlib.util.spec_from_file_location("_eval_local_adapter", resolved)
        if spec is None or spec.loader is None:
            raise AgentError("could not create a Python module from --agent-file")
        module = importlib.util.module_from_spec(spec)
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                # Compile the chosen source rather than loading a sidecar .pyc.
                source = spec.loader.get_source(spec.name)
                if source is None:
                    raise AgentError("could not read --agent-file source")
                exec(compile(source, resolved, "exec", dont_inherit=True), module.__dict__)
        adapter = vars(module).get("run_agent")
        if not callable(adapter):
            raise AgentError("--agent-file must define callable run_agent(prompt, policy_context)")
        return adapter
    except AgentError:
        raise
    except (Exception, SystemExit) as exc:
        raise AgentError(f"could not load --agent-file ({type(exc).__name__})") from None


def reply_for(agent, case, adapter=None):
    if agent == "stub-pass" or (agent == "stub-mixed" and case["kind"] == "golden_pass"):
        return case["expected_output"]
    if agent in ("stub-fail", "stub-mixed"):
        return STUB_FAIL
    try:
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                reply = adapter(case["prompt"], case["policy_context"])
    except (Exception, SystemExit) as exc:
        raise AgentError(f"run_agent raised {type(exc).__name__}") from None
    if not isinstance(reply, str):
        raise AgentError("run_agent must return a string")
    return reply
