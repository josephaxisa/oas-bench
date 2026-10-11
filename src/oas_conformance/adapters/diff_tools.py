"""Diff adapters for breaking-change detectors shipped as binaries.

    python -m oas_conformance.adapters.diff_tools {oasdiff | openapi-changes} <binary>

oasdiff: breaking when ``oasdiff breaking`` reports a change at level ERR (3). WARN marks a
change as potentially breaking and is not counted.
openapi-changes: breaking when its report counts a breaking change in any section.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from typing import Any

from oas_conformance.adapters import serve


def oasdiff(binary: str, old: str, new: str) -> bool:
    changes = json.loads(_run([binary, "breaking", old, new, "--format", "json"]) or "[]")
    return any(change.get("level") == 3 for change in changes)


def openapi_changes(binary: str, old: str, new: str) -> bool:
    report = json.loads(_run([binary, "report", "--no-logo", old, new]))
    return any(section.get("breakingChanges", 0) > 0 for section in report.get("reportSummary", {}).values())


def _run(command: list[str]) -> str:
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    if done.returncode and not done.stdout.strip():
        lines = done.stderr.strip().splitlines() or [f"exit status {done.returncode}"]
        raise RuntimeError(lines[-1])
    return done.stdout


TOOLS: dict[str, Callable[[str, str, str], bool]] = {"oasdiff": oasdiff, "openapi-changes": openapi_changes}


def main() -> None:
    tool, binary = sys.argv[1], sys.argv[2]

    def handle(request: dict[str, Any]) -> dict[str, Any]:
        return {"breaking": TOOLS[tool](binary, request["old"], request["new"])}

    serve(handle)


if __name__ == "__main__":
    main()
