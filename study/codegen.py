"""Measure 4: can generated clients load the examples their own descriptions give?

    python -m study.codegen <APIs directory> <corpus.jsonl> <output.jsonl> [--jobs N] [--budget SECONDS]

For each sampled description, every example attached to a schema under components/schemas that
the reference accepts is passed to the Python model openapi-generator generates for that schema.
Writes one JSON line per description and resumes from its output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections import defaultdict
from multiprocessing import Pool, TimeoutError
from pathlib import Path
from typing import Any

from oas_conformance.runner import Tool, invoke, load_tools
from oas_conformance.validation import DocumentValidator
from study.check import accepts
from study.differential import sample
from study.document import examples, load

TOOL = "openapi-generator"
TOOL_SECONDS = 600
MAX_INSTANCES = 50
_COMPONENT = re.compile(r"^/components/schemas/([^/]+)$")


def becomes_a_class(schema: Any) -> bool:
    """Whether openapi-generator makes a class for this component schema.

    Primitive aliases such as ``Currency: {type: string}`` are inlined as plain types instead.
    """
    if not isinstance(schema, dict):
        return False
    composed = any(key in schema for key in ("properties", "allOf", "oneOf", "anyOf", "enum"))
    return composed or schema.get("type") == "object"


def probes(document: Any, oas: str) -> list[dict[str, Any]]:
    """Valid examples of component schemas that become classes, grouped by schema name.

    At most MAX_INSTANCES in all.
    """
    reference = DocumentValidator(document, oas)
    components = (document.get("components") or {}).get("schemas") or {}
    by_model: dict[str, list[Any]] = defaultdict(list)
    count = 0
    for target, instance in examples(document):
        match = _COMPONENT.match(target)
        if not match or count >= MAX_INSTANCES:
            continue
        name = match.group(1).replace("~1", "/").replace("~0", "~")
        if becomes_a_class(components.get(name)) and accepts(reference, target, instance):
            by_model[name].append(instance)
            count += 1
    return [{"model": name, "instances": instances} for name, instances in by_model.items()]


def generate(root: Path, tool: Tool, row: dict[str, Any]) -> dict[str, Any] | None:
    path = root / row["id"] / "openapi.yaml"
    requested = probes(load(str(path)), row["oas"])
    if not requested:
        return None
    result: dict[str, Any] = {"id": row["id"], "oas": row["oas"]}
    output = invoke(tool, {"kind": "codegen", "entry": str(path), "probes": requested}, timeout=TOOL_SECONDS)
    if not isinstance(output.get("results"), list):
        return {**result, "error": str(output.get("error", "no results"))[:200]}
    failures = [
        {"model": probe["model"], "instance": index, "error": error}
        for probe, errors in zip(requested, output["results"], strict=True)
        for index, error in enumerate(errors)
        if error is not None
    ]
    return {
        **result,
        "loaded": sum(len(p["instances"]) for p in requested) - len(failures),
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=max((os.cpu_count() or 2) - 1, 1))
    parser.add_argument("--budget", type=float, default=float("inf"), help="stop after this many seconds")
    parser.add_argument("--tools-dir", type=Path, default=Path(os.environ.get("OAC_TOOLS", ".tools")))
    args = parser.parse_args()

    [tool] = [t for t in load_tools(Path("tools.json"), args.tools_dir) if t.name == TOOL]
    rows = sample([json.loads(line) for line in args.corpus.read_text().splitlines() if line])
    done: set[str] = set()
    if args.output.exists():
        done = {json.loads(line)["id"] for line in args.output.read_text().splitlines() if line}
    work = [row for row in rows if row["id"] not in done]
    print(f"{len(rows)} descriptions sampled, {len(work)} left", flush=True)

    start = time.monotonic()
    with Pool(args.jobs, maxtasksperchild=5) as pool, args.output.open("a") as out:
        jobs = [(row, pool.apply_async(generate, (args.root, tool, row))) for row in work]
        for row, job in jobs:
            remaining = args.budget - (time.monotonic() - start)
            if remaining <= 0:
                break
            try:
                result = job.get(timeout=remaining)
            except TimeoutError:
                break  # budget spent; the next run resumes here
            except Exception as exc:  # recorded so the description is not retried forever
                result = {"id": row["id"], "oas": row["oas"], "error": f"{type(exc).__name__}: {exc}"[:200]}
            # Descriptions without component examples are recorded too, so they are not retried.
            out.write(
                json.dumps(result or {"id": row["id"], "oas": row["oas"], "skipped": "no component examples"})
                + "\n"
            )
            out.flush()
        pool.terminate()


if __name__ == "__main__":
    main()
