"""Run tools on cases.

Each tool is an adapter command from ``tools.json``. The runner writes one JSON request to the
adapter's stdin and reads one JSON object, the last line of its stdout that holds one:

- resolve: request ``{"kind", "entry"}``, response ``{"document": <resolved OpenAPI document>}``
- codegen: request ``{"kind", "entry", "probes": [{"model", "instances"}]}``, response
  ``{"results": [[null | "<why the instance did not load>", ...], ...]}``, one list per probe
- diff: request ``{"kind", "old", "new"}``, response ``{"breaking": true | false}``. When the
  case names a change, the request also has ``"changes": true``, and a tool that names changes
  with the OpenAPI Changes Model's ids adds ``"changes": [<change id>, ...]``

Any response may be ``{"error": "<message>"}`` instead; the case is then scored as an error.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from oasbench.cases import Case
from oasbench.judge import Outcome, Verdict, judge

TIMEOUT_SECONDS = 300


@dataclass(frozen=True)
class Tool:
    name: str
    label: str
    version: str
    kinds: frozenset[str]
    command: tuple[str, ...]


def load_tools(path: Path, tools_dir: Path) -> list[Tool]:
    """Tools from ``tools.json``. Commands may use ``{python}``, ``{tools}`` and ``{root}``."""
    data = json.loads(path.read_text(encoding="utf-8"))
    values = {"python": sys.executable, "tools": str(tools_dir.resolve()), "root": str(path.parent.resolve())}
    return [
        Tool(
            name=entry["name"],
            label=entry["label"],
            version=entry["version"],
            kinds=frozenset(entry["kinds"]),
            command=tuple(part.format(**values) for part in entry["command"]),
        )
        for entry in data["tools"]
    ]


def request(case: Case) -> dict[str, Any]:
    body: dict[str, Any] = {"kind": case.kind}
    if case.kind == "diff":
        body["old"] = str(case.document("old").resolve())
        body["new"] = str(case.document("new").resolve())
        if any(change.id is not None for change in case.changes):
            body["changes"] = True
        return body
    body["entry"] = str(case.document().resolve())
    if case.kind == "codegen":
        body["probes"] = [{"model": p.target, "instances": list(p.accept)} for p in case.probes]
    return body


def invoke(tool: Tool, body: dict[str, Any], timeout: float = TIMEOUT_SECONDS) -> dict[str, Any]:
    try:
        done = subprocess.run(
            tool.command, input=json.dumps(body), capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {timeout:g} s"}
    except OSError as exc:
        return {"error": f"cannot start {tool.command[0]}: {exc}"}
    for line in reversed(done.stdout.splitlines()):
        if line.startswith("{"):
            try:
                output = json.loads(line)
            except json.JSONDecodeError:
                break
            if isinstance(output, dict):
                return output
            break
    lines = done.stderr.strip().splitlines() or [f"exit status {done.returncode} and no output"]
    return {"error": lines[-1][:300]}


def evaluate(case: Case, tool: Tool) -> Verdict:
    if case.kind not in tool.kinds:
        return Verdict(Outcome.NOT_APPLICABLE)
    return judge(case, invoke(tool, request(case)))


def run(cases: Sequence[Case], tools: Sequence[Tool], jobs: int) -> dict[str, dict[str, Verdict]]:
    """Verdicts by case id, then tool name. Adapter processes run ``jobs`` at a time."""
    pairs = [(case, tool) for case in cases for tool in tools]
    with ThreadPoolExecutor(max_workers=max(jobs, 1)) as pool:
        verdicts = list(pool.map(lambda pair: evaluate(*pair), pairs))
    results: dict[str, dict[str, Verdict]] = {case.id: {} for case in cases}
    for (case, tool), verdict in zip(pairs, verdicts, strict=True):
        results[case.id][tool.name] = verdict
    return results
