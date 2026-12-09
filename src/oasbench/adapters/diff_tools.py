"""Diff adapters for breaking-change detectors shipped as binaries.

    python -m oasbench.adapters.diff_tools {oasdiff | openapi-changes} <binary>

oasdiff: breaking when ``oasdiff breaking`` reports a change at level ERR (3). WARN marks a
change as potentially breaking and is not counted. Default flags are used, except that
``--auto-upgrade`` is passed when the two specs declare different OAS minor versions (e.g. 3.0
against 3.1), as oasdiff's docs/OPENAPI-31.md requires for cross-version comparisons.
openapi-changes: breaking when its report counts a breaking change in any section.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from typing import Any

import yaml

from oasbench.adapters import serve


def oas_minor_version(path: str) -> tuple[int, int] | None:
    """The (major, minor) of a description's top-level ``openapi`` field, or None if absent."""
    with open(path, encoding="utf-8") as handle:
        document = yaml.safe_load(handle)
    version = document.get("openapi") if isinstance(document, dict) else None
    parts = str(version).split(".") if version is not None else []
    try:
        return int(parts[0]), int(parts[1])
    except (IndexError, ValueError):
        return None


def oasdiff_command(binary: str, old: str, new: str) -> list[str]:
    command = [binary, "breaking", old, new, "--format", "json"]
    if oas_minor_version(old) != oas_minor_version(new):
        command.append("--auto-upgrade")
    return command


def oasdiff(binary: str, old: str, new: str) -> bool:
    changes = json.loads(_run(oasdiff_command(binary, old, new)) or "[]")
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
