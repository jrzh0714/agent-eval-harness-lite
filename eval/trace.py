"""Redact sensitive text and write local UTF-8 output."""

import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile


MARKER = "[REDACTED]"
JUDGE_KEY_NAMES = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")
SECRET = re.compile(
    r"sk-(?:ant-|proj-)[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}"
    r"|\d(?:[ \t.\-\r\n]?\d){15,}"
)


class Redactor:
    def __init__(self, environ):
        spellings = set()
        for name in JUDGE_KEY_NAMES:
            value = environ.get(name)
            if value:
                spellings.update((value, ascii(value)[1:-1], json.dumps(value)[1:-1]))
        self.exact = tuple(re.compile(re.escape(value)) for value in sorted(spellings))

    def text(self, value):
        spans = sorted(match.span() for pattern in (SECRET, *self.exact) for match in pattern.finditer(value))
        merged = []
        for start, end in spans:
            if merged and start < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        cursor = 0
        parts = []
        for start, end in merged:
            parts.extend((value[cursor:start], MARKER))
            cursor = end
        parts.append(value[cursor:])
        return "".join(parts)

    def values(self, value):
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.values(item) for item in value]
        if isinstance(value, dict):
            # The harness supplies the keys. User-controlled diagnostic field
            # names and JSON replies are represented as string values.
            return {key: self.values(item) for key, item in value.items()}
        return value


def _replace_file(path: Path, chunks):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", errors="backslashreplace", newline="\n",
            dir=path.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.writelines(chunks)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_trace(path, records, redactor):
    def lines():
        for record in records:
            safe = redactor.values(record)
            if safe["judge_result"] is not None:
                safe["judge_result"]["rationale"] = safe["judge_result"]["rationale"][:500]
            yield json.dumps(safe, allow_nan=False) + "\n"

    _replace_file(path, lines())


def write_summary(path, summary):
    _replace_file(path, ("# Eval summary\n\n", summary, "\n"))
