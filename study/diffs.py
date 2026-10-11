"""Measure 5: do breaking-change detectors agree on real version pairs?

    python -m study.diffs <APIs directory> <corpus.jsonl> <output.jsonl> [--jobs N] [--budget SECONDS]

Pairs are consecutive versions of the same API in the directory. Only versions named as plain
numbers (3, 1.2.3, v2) are used, so that which version is older is never a guess. Writes one
JSON line per pair and resumes from its output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections import defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from itertools import pairwise
from pathlib import Path
from typing import Any

from oas_conformance.runner import Tool, invoke, load_tools

_NUMERIC = re.compile(r"^v?(\d+(?:\.\d+)*)$")
TOOL_SECONDS = 120


def pairs(rows: Sequence[dict[str, Any]]) -> list[tuple[str, str]]:
    """(older id, newer id) for consecutive numeric versions of each API with an OAS 3.x description."""
    by_api: dict[str, list[tuple[tuple[int, ...], str]]] = defaultdict(list)
    for row in rows:
        match = _NUMERIC.match(row["version"])
        if "constructs" in row and match:
            by_api[row["api"]].append((tuple(int(part) for part in match.group(1).split(".")), row["id"]))
    found = []
    for versions in by_api.values():
        found += [(older, newer) for (_, older), (_, newer) in pairwise(sorted(versions))]
    return sorted(found)


def compare(root: Path, tools: Sequence[Tool], older: str, newer: str) -> dict[str, Any]:
    body = {
        "kind": "diff",
        "old": str(root / older / "openapi.yaml"),
        "new": str(root / newer / "openapi.yaml"),
    }
    verdicts = {}
    for tool in tools:
        output = invoke(tool, body, timeout=TOOL_SECONDS)
        verdicts[tool.name] = output["breaking"] if isinstance(output.get("breaking"), bool) else None
    return {"old": older, "new": newer, "breaking": verdicts}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    parser.add_argument("--budget", type=float, default=float("inf"), help="stop after this many seconds")
    parser.add_argument("--tools-dir", type=Path, default=Path(os.environ.get("OAC_TOOLS", ".tools")))
    args = parser.parse_args()

    tools = [t for t in load_tools(Path("tools.json"), args.tools_dir) if "diff" in t.kinds]
    todo = pairs([json.loads(line) for line in args.corpus.read_text().splitlines() if line])
    if args.output.exists():
        done = {(r["old"], r["new"]) for r in map(json.loads, args.output.read_text().splitlines()) if r}
        todo = [pair for pair in todo if pair not in done]
    print(f"{len(todo)} pairs left", flush=True)
    start = time.monotonic()
    # The tools are separate processes, so threads are enough to run them in parallel.
    chunk = args.jobs * 2
    # The tools are separate processes, so threads are enough to run them in parallel.
    with ThreadPoolExecutor(args.jobs) as pool, args.output.open("a") as out:
        for first in range(0, len(todo), chunk):
            if time.monotonic() - start > args.budget:
                break
            for result in pool.map(
                lambda pair: compare(args.root, tools, *pair), todo[first : first + chunk]
            ):
                out.write(json.dumps(result) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
