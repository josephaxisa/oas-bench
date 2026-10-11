"""Scan the corpus: constructs and example validity per OpenAPI 3.x description (measures 1 and 2).

    python -m study.corpus <APIs directory> <output.jsonl> [--jobs N]

Writes one JSON line per description. Rows already in the output are kept, so an interrupted scan
resumes where it stopped.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from referencing.exceptions import Unresolvable

from oas_conformance.validation import DocumentValidator
from study.document import constructs, examples, load

MAX_BYTES = 8 * 1024 * 1024
EXAMPLE_SECONDS = 1


def _timeout(signum: int, frame: object) -> None:
    raise TimeoutError


def scan(root: Path, path: Path) -> dict[str, Any]:
    parts = path.parent.relative_to(root).parts
    row: dict[str, Any] = {
        "id": "/".join(parts),
        "provider": parts[0],
        "api": "/".join(parts[:-1]),
        "version": parts[-1],
        "bytes": path.stat().st_size,
    }
    if row["bytes"] > MAX_BYTES:
        return {**row, "skipped": "larger than 8 MB"}
    try:
        document = load(str(path))
        oas = str(document["openapi"])
    except Exception as exc:  # unparseable descriptions are recorded, not fatal
        return {**row, "skipped": f"cannot parse: {type(exc).__name__}"}
    row["oas"] = oas
    row["operations"] = sum(
        1
        for item in (document.get("paths") or {}).values()
        if isinstance(item, dict)
        for method in item
        if method in {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
    )
    try:
        row["constructs"] = dict(constructs(document))
        row["examples"] = _validate_examples(document, oas)
    except Exception as exc:  # one malformed description must not stop the scan; it is recorded
        row["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return row


def _validate_examples(document: Any, oas: str) -> dict[str, int]:
    # uncheckable: the reference validator cannot evaluate the schema, e.g. an ECMA-262 regex
    # feature such as \p{L} that Python's re does not support, or a reference it cannot follow.
    counts = {"valid": 0, "invalid": 0, "uncheckable": 0}
    if not oas.startswith(("3.0", "3.1", "3.2")):
        return counts
    validator = DocumentValidator(document, oas)
    # A pattern with catastrophic backtracking can stall re for minutes; each example gets a limit.
    signal.signal(signal.SIGALRM, _timeout)
    for target, instance in examples(document):
        signal.alarm(EXAMPLE_SECONDS)
        try:
            counts["valid" if validator.accepts(target, instance) else "invalid"] += 1
        except (Unresolvable, LookupError, RecursionError, re.error, TimeoutError):
            counts["uncheckable"] += 1
        finally:
            signal.alarm(0)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    args = parser.parse_args()
    done = set()
    if args.output.exists():
        done = {json.loads(line)["id"] for line in args.output.read_text().splitlines() if line}
    paths = [
        p
        for p in sorted(args.root.rglob("openapi.yaml"))
        if "/".join(p.parent.relative_to(args.root).parts) not in done
    ]
    # A fresh worker every 20 descriptions keeps memory bounded on large documents.
    with Pool(args.jobs, maxtasksperchild=20) as pool, args.output.open("a") as out:
        for row in pool.imap_unordered(partial(scan, args.root), paths):
            out.write(json.dumps(row) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
