"""Command-line entry point."""

import argparse
import math
import os
import sys
from pathlib import Path

from . import __version__
from .agents import AGENTS, AgentError, load_adapter, resolve_adapter
from .judge import PROVIDERS, Judge, JudgeError
from .loader import InputError, load_dataset, load_rubrics
from .report import summarize
from .runner import run_cases
from .trace import Redactor, write_summary, write_trace


PACKAGE = Path(__file__).resolve().parent
SOURCE_RUBRICS = PACKAGE.parent / "data" / "rubrics.json"
BUNDLED_RUBRICS = PACKAGE / "data" / "rubrics.json"


def _print(message, stream):
    try:
        print(message, file=stream)
    except UnicodeEncodeError:
        safe = message.encode(stream.encoding, errors="backslashreplace").decode(stream.encoding)
        print(safe, file=stream)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        redacted = Redactor(os.environ).text(message)
        redacted = "".join(char if char.isprintable() else ascii(char)[1:-1] for char in redacted)
        super().error(redacted)


def _threshold(raw):
    try:
        value = float(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("threshold must be a finite number from 0 to 1") from None
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise argparse.ArgumentTypeError("threshold must be a finite number from 0 to 1")
    return value


def _parser():
    parser = Parser(
        prog="eval", allow_abbrev=False,
        description="Evaluate with eval run --dataset PATH --agent AGENT --judge MODE "
        "--output PATH [--threshold RATE]. See eval run --help for all options.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    run = subcommands.add_parser("run", help="evaluate a dataset", allow_abbrev=False)
    run.add_argument("--dataset", type=Path, required=True)
    run.add_argument("--agent", choices=AGENTS, required=True)
    run.add_argument("--agent-file", type=Path, help="trusted local Python file for my-agent")
    run.add_argument("--judge", choices=("none", *PROVIDERS), default="none")
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--threshold", type=_threshold, default=1.0)
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--model", help="override the opted-in judge's model")
    run.add_argument("--summary", type=Path)
    return parser


def _protect_inputs(args, rubric_path, adapter_path):
    inputs = [args.dataset, rubric_path]
    for path in (SOURCE_RUBRICS, BUNDLED_RUBRICS, adapter_path):
        if path is not None:
            inputs.append(path)
    destinations = [args.output]
    if args.summary is not None:
        destinations.append(args.summary)
    for destination in destinations:
        for path in inputs:
            same_path = destination.resolve() == path.resolve()
            same_file = destination.exists() and path.exists() and destination.samefile(path)
            if same_path or same_file:
                raise InputError("output and summary must use separate paths from inputs and each other")
        inputs.append(destination)


def main(argv=None):
    args = _parser().parse_args(argv)
    redactor = Redactor(os.environ)

    def warn(message):
        safe = redactor.text(message)
        safe = "".join(char if char.isprintable() else ascii(char)[1:-1] for char in safe)
        _print(safe, sys.stderr)

    try:
        if (args.agent == "my-agent") != (args.agent_file is not None):
            raise AgentError("--agent my-agent and --agent-file must be provided together")
        if redactor.text(str(args.seed)) != str(args.seed):
            raise InputError("seed must not contain a card-like number or configured secret")
        adapter_path = resolve_adapter(args.agent_file) if args.agent_file is not None else None
        # Use an adjacent rubric file when present so a copied dataset and
        # customized rubrics work from the same directory.
        local_rubrics = args.dataset.with_name("rubrics.json")
        rubric_path = next(
            (path for path in (local_rubrics, BUNDLED_RUBRICS) if path.is_file()), SOURCE_RUBRICS,
        )
        _protect_inputs(args, rubric_path, adapter_path)
        rubrics, family = load_rubrics(rubric_path)
        cases = load_dataset(args.dataset, rubrics)
        if args.judge == "none":
            judge = None
            if args.model is not None:
                warn("warning: --model ignored with judge=none")
        else:
            judge = Judge(args.judge, args.model, redactor, warn)
        adapter = load_adapter(adapter_path) if adapter_path is not None else None
        records = run_cases(
            cases, dataset=args.dataset, agent=args.agent, adapter=adapter, judge=judge,
            rubrics=rubrics, family=family, seed=args.seed,
        )
        gate_passed, summary = summarize(records, args.threshold, redactor)
        write_trace(args.output, records, redactor)
        if args.summary is not None:
            write_summary(args.summary, summary)
        _print(summary, sys.stdout)
        return 0 if gate_passed else 1
    except AgentError as exc:
        warn(f"agent error: {exc}")
    except JudgeError as exc:
        warn(f"judge error: {exc}")
    except InputError as exc:
        warn(str(exc))
    except (OSError, ValueError, RuntimeError) as exc:
        warn(f"run error: {exc}")
    return 2
