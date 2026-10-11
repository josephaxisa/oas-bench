"""Measure 3: do resolvers agree with the reference on real descriptions?

    python -m study.differential <APIs directory> <corpus.jsonl> <output.jsonl>
        [--tool NAME ...] [--jobs N] [--budget SECONDS]

Each sampled description is resolved by each resolver, and every example is validated against
the schema at the same pointer in the tool's output. Writes one JSON line per (description, tool);
pairs already in the output are skipped, so the run can be repeated until it is complete.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Callable, Sequence
from multiprocessing import Pool, TimeoutError
from pathlib import Path
from typing import Any

from oasbench import pointer
from oasbench.runner import Tool, invoke, load_tools
from oasbench.validation import DocumentValidator
from study.check import accepts
from study.document import escape, examples, load

MAX_BYTES = 1024 * 1024
TOOL_SECONDS = 120


def sample(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """All 3.1 descriptions, and one 3.0 description per provider (the last id), as in the protocol.

    Only descriptions under 1 MB with at least one example the reference accepts are kept.
    """
    usable = [r for r in rows if "constructs" in r and r["bytes"] < MAX_BYTES]
    chosen = [r for r in usable if r["oas"].startswith("3.1")]
    last_by_provider: dict[str, dict[str, Any]] = {}
    for row in sorted((r for r in usable if r["oas"].startswith("3.0")), key=lambda r: r["id"]):
        last_by_provider[row["provider"]] = row
    chosen += last_by_provider.values()
    return sorted((r for r in chosen if r["examples"]["valid"]), key=lambda r: r["id"])


def translate(original: Callable[[str], Any], resolved: Any, target: str) -> str:
    """``target`` in the tool's output, where a parameter may sit at another index.

    ``original`` returns the value at a pointer of the original description with references
    followed. Parameters are identified by name and location, not position, and some tools reorder
    them or move path-level parameters into each operation.
    """
    tokens = pointer.parse(target)
    if "parameters" not in tokens[:-1] or tokens[0] != "paths":
        return target
    at = tokens.index("parameters")
    index = tokens[at + 1]
    if not index.isdigit():
        return target
    try:
        wanted = _parameter_key(original("/" + "/".join(map(escape, tokens[: at + 2]))))
        for candidate_list in (tokens[:at], tokens[:2]):  # the same object, then the path item
            listed = pointer.resolve(resolved, "/" + "/".join(map(escape, [*candidate_list, "parameters"])))
            for position, parameter in enumerate(listed):
                if _parameter_key(internal(resolved, parameter)) == wanted:
                    rest = [*candidate_list, "parameters", str(position), *tokens[at + 2 :]]
                    return "/" + "/".join(map(escape, rest))
    except (LookupError, TypeError):
        pass
    return target


def internal(document: Any, node: Any) -> Any:
    """``node``, or what its internal ``$ref`` points to."""
    if isinstance(node, dict) and isinstance(node.get("$ref"), str) and node["$ref"].startswith("#"):
        return pointer.resolve(document, node["$ref"][1:])
    return node


def _parameter_key(parameter: Any) -> tuple[str, str] | None:
    if not isinstance(parameter, dict):
        return None
    return str(parameter.get("name")), str(parameter.get("in"))


def compare(root: Path, tools: Sequence[Tool], row: dict[str, Any]) -> list[dict[str, Any]]:
    """One result per tool for one description."""
    path = root / row["id"] / "openapi.yaml"
    document = load(str(path))
    pairs = examples(document)
    reference = DocumentValidator(document, row["oas"])
    expected = [accepts(reference, target, instance) for target, instance in pairs]

    def original(at: str) -> Any:
        return internal(document, pointer.resolve(document, at))

    results = []
    for tool in tools:
        result: dict[str, Any] = {"id": row["id"], "tool": tool.name, "oas": row["oas"]}
        output = invoke(tool, {"kind": "resolve", "entry": str(path)}, timeout=TOOL_SECONDS)
        if not isinstance(output.get("document"), dict):
            results.append({**result, "error": str(output.get("error", "no document"))[:200]})
            continue
        resolved = DocumentValidator(output["document"], row["oas"])
        rejects_valid: list[int] = []
        accepts_invalid: list[int] = []
        unevaluated = 0
        for index, ((target, instance), want) in enumerate(zip(pairs, expected, strict=True)):
            if want is None:
                continue
            got = accepts(resolved, translate(original, output["document"], target), instance)
            if got is None:
                unevaluated += 1
            elif got != want:
                (rejects_valid if want else accepts_invalid).append(index)
        results.append(
            {
                **result,
                "compared": sum(w is not None for w in expected) - unevaluated,
                "rejects_valid": rejects_valid,
                "accepts_invalid": accepts_invalid,
                "unevaluated": unevaluated,
            }
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tool", action="append", help="resolver to run (default: every resolve tool)")
    parser.add_argument("--jobs", type=int, default=max((os.cpu_count() or 2) - 1, 1))
    parser.add_argument("--budget", type=float, default=float("inf"), help="stop after this many seconds")
    parser.add_argument("--tools-dir", type=Path, default=Path(os.environ.get("OAC_TOOLS", ".tools")))
    args = parser.parse_args()

    tools = [t for t in load_tools(Path("tools.json"), args.tools_dir) if "resolve" in t.kinds]
    tools = [t for t in tools if not args.tool or t.name in args.tool]
    rows = sample([json.loads(line) for line in args.corpus.read_text().splitlines() if line])
    done: set[tuple[str, str]] = set()
    if args.output.exists():
        done = {(r["id"], r["tool"]) for r in map(json.loads, args.output.read_text().splitlines()) if r}
    work = [(row, [t for t in tools if (row["id"], t.name) not in done]) for row in rows]
    work = [(row, missing) for row, missing in work if missing]
    print(f"{len(rows)} descriptions sampled, {len(work)} with tools left to run", flush=True)

    start = time.monotonic()
    with Pool(args.jobs, maxtasksperchild=10) as pool, args.output.open("a") as out:
        jobs = [pool.apply_async(compare, (args.root, missing, row)) for row, missing in work]
        for job in jobs:
            remaining = args.budget - (time.monotonic() - start)
            if remaining <= 0:
                break
            try:
                results = job.get(timeout=remaining)
            except TimeoutError:
                break  # budget spent; the next run resumes here
            except Exception as exc:  # recorded per description; the run continues
                print(f"failed: {type(exc).__name__}: {exc}", flush=True)
                continue
            for result in results:
                out.write(json.dumps(result) + "\n")
            out.flush()
        pool.terminate()


if __name__ == "__main__":
    main()
