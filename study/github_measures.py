"""Measures 1 to 4 on the GitHub corpus (study/README, second corpus).

    python -m study.github_measures pool <out dir> [--jobs N] [--budget SECONDS]
    python -m study.github_measures sample <out dir>
    python -m study.github_measures resolve <out dir> [--tool NAME ...] [--jobs N] [--budget SECONDS]
    python -m study.github_measures codegen <out dir> [--jobs N] [--budget SECONDS]

``pool`` runs measures 1 and 2 on every description of the pool (pool-measures.jsonl); ``sample``
writes the descriptions measures 3 and 4 use (sample.json); ``resolve`` and ``codegen`` run
measures 3 and 4 (resolve.jsonl, codegen.jsonl) and keep each tool's raw output under outputs/.
Every command resumes from its output.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from functools import partial
from multiprocessing import Pool, TimeoutError
from pathlib import Path
from typing import Any

from oasbench import pointer
from oasbench.runner import Tool, invoke, load_tools
from oasbench.validation import DocumentValidator
from study.check import accepts, accepts_at
from study.closure import Description, Walk
from study.codegen import MAX_INSTANCES, becomes_a_class
from study.differential import TOOL_SECONDS, translate
from study.document import CONSTRAINTS, load

STRATA = {"3.1 single-file": ("3.1", False), "3.1 multi-file": ("3.1", True), "3.0 multi-file": ("3.0", True)}
PER_STRATUM = 40
MAX_BYTES = 1024 * 1024
CODEGEN_SECONDS = 600


class Opened:
    """A pool description loaded from the store, with the reference validator for it."""

    def __init__(self, out: Path, row: dict[str, Any]) -> None:
        chosen = row["description"]
        self.row, self.oas = row, chosen["oas"]
        self.directory = (out / "files" / row["repo"] / row["commit"]).resolve()
        files = {f["path"]: load(str(self.directory / f["path"])) for f in chosen["files"]}
        self.description = Description(chosen["path"], files, self.oas)
        self.entry = self.directory / chosen["path"]
        root = self.uri(chosen["path"])
        others = {self.uri(path): contents for path, contents in files.items() if path != chosen["path"]}
        self.reference = DocumentValidator(files[chosen["path"]], self.oas, base=root, files=others)

    def uri(self, path: str) -> str:
        return str((self.directory / path).as_uri())

    def verdicts(self, walk: Walk) -> list[bool | None]:
        return [accepts_at(self.reference, self.uri(e.file), e.at, e.instance) for e in walk.examples]


def pool(out: Path) -> list[dict[str, Any]]:
    """Pool rows with a description, without copies (step 9), ordered by repository name."""
    rows = [json.loads(line) for line in (out / "pool.jsonl").read_text().splitlines()]
    rows = sorted((r for r in rows if r["description"]), key=lambda r: r["repo"])
    best: dict[str, dict[str, Any]] = {}
    for row in rows:  # in name order, so on equal stars the first name stays
        blob = root_blob(row)
        if blob not in best or row["stars"] > best[blob]["stars"]:
            best[blob] = row
    kept = {row["repo"] for row in best.values()}
    return [row for row in rows if row["repo"] in kept]


def root_blob(row: dict[str, Any]) -> str:
    chosen = row["description"]
    return str(next(f["blob"] for f in chosen["files"] if f["path"] == chosen["path"]))


def constructs(opened: Opened, walk: Walk) -> dict[str, int]:
    """Measure 1 over every file of the description."""
    counts: Counter[str] = Counter()
    for _, _, schema in walk.schemas:
        counts["schemas"] += 1
        counts["id"] += "$id" in schema
        counts["const"] += "const" in schema
        counts["nullable"] += schema.get("nullable") is True
        counts["type_array"] += isinstance(schema.get("type"), list)
        counts["type_array_with_null"] += isinstance(schema.get("type"), list) and "null" in schema["type"]
        counts["prefix_items"] += "prefixItems" in schema
        counts["discriminator"] += "discriminator" in schema
        counts["oneof"] += isinstance(schema.get("oneOf"), list)
    for document in opened.description.files.values():
        for node in _dicts(document):
            if isinstance(node.get("$ref"), str):
                counts["ref"] += 1
                counts["external_ref"] += not node["$ref"].startswith("#")
                counts["ref_with_constraint_siblings"] += bool(CONSTRAINTS & set(node))
    counts["unresolved_refs"] = walk.unresolved
    return dict(counts)


def _dicts(node: Any) -> Iterable[dict[str, Any]]:
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            yield current
            stack.extend(v for k, v in current.items() if k != "example" and not k.startswith("x-"))
        elif isinstance(current, list):
            stack.extend(current)


def measure_pool(out: Path, row: dict[str, Any]) -> dict[str, Any]:
    chosen = row["description"]
    result: dict[str, Any] = {
        "repo": row["repo"],
        "oas": chosen["oas"],
        "files": len(chosen["files"]),
        "operations": chosen["operations"],
        "bytes": chosen["bytes"],
    }
    try:
        opened = Opened(out, row)
        walk = opened.description.walk()
        verdicts = opened.verdicts(walk)
    except Exception as exc:  # recorded per description so the run continues
        return {**result, "error": f"{type(exc).__name__}: {exc}"[:200]}
    return {
        **result,
        "constructs": constructs(opened, walk),
        "examples": {
            "valid": verdicts.count(True),
            "invalid": verdicts.count(False),
            "unevaluated": verdicts.count(None),
        },
    }


def stratum(row: dict[str, Any]) -> str | None:
    chosen = row["description"]
    key = (chosen["oas"][:3], len(chosen["files"]) > 1)
    return next((name for name, value in STRATA.items() if value == key), None)


def sample(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    """The 40 repositories with the most stars in each stratum, ties by name, under 1 MB in total."""
    chosen: dict[str, list[str]] = {}
    for name in STRATA:
        members = [r for r in rows if stratum(r) == name and r["description"]["bytes"] <= MAX_BYTES]
        members.sort(key=lambda r: (-r["stars"], r["repo"]))
        chosen[name] = [r["repo"] for r in members[:PER_STRATUM]]
    return chosen


def measure_resolve(out: Path, tools: list[Tool], row: dict[str, Any]) -> list[dict[str, Any]]:
    """Measure 3 for one description: one row per tool."""
    opened = Opened(out, row)
    walk = opened.description.walk()
    expected = opened.verdicts(walk)
    results = []
    for tool in tools:
        result: dict[str, Any] = {"repo": row["repo"], "tool": tool.name, "oas": opened.oas}
        output = invoke(tool, {"kind": "resolve", "entry": str(opened.entry)}, timeout=TOOL_SECONDS)
        saved = out / "outputs" / tool.name / f"{row['repo'].replace('/', '__')}.json"
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(output))
        document = output.get("document")
        if not isinstance(document, dict):
            results.append({**result, "error": str(output.get("error", "no document"))[:300]})
            continue
        resolved = DocumentValidator(document, opened.oas)
        rejects_valid: list[int] = []
        accepts_invalid: list[int] = []
        unevaluated = 0
        for index, (example, want) in enumerate(zip(walk.examples, expected, strict=True)):
            if want is None:
                continue
            got = accepts(
                resolved, translate(opened.description.resolve, document, example.logical), example.instance
            )
            if got is None:
                unevaluated += 1
            elif got != want:
                (rejects_valid if want else accepts_invalid).append(index)
        results.append(
            {
                **result,
                "examples": len(walk.examples),
                "compared": sum(w is not None for w in expected) - unevaluated,
                "rejects_valid": rejects_valid,
                "accepts_invalid": accepts_invalid,
                "unevaluated": unevaluated,
            }
        )
    return results


def probes(opened: Opened, walk: Walk, verdicts: list[bool | None]) -> list[dict[str, Any]]:
    """Valid examples of root component schemas that become classes, grouped by schema name."""
    by_model: dict[str, list[Any]] = defaultdict(list)
    count = 0
    for example, valid in zip(walk.examples, verdicts, strict=True):
        tokens = pointer.parse(example.logical)
        if len(tokens) != 3 or tokens[:2] != ["components", "schemas"] or not valid or count >= MAX_INSTANCES:
            continue
        if becomes_a_class(opened.description.node(example.file, example.at)):
            by_model[tokens[2]].append(example.instance)
            count += 1
    return [{"model": name, "instances": instances} for name, instances in by_model.items()]


def measure_codegen(out: Path, tool: Tool, row: dict[str, Any]) -> dict[str, Any]:
    """Measure 4 for one description."""
    opened = Opened(out, row)
    walk = opened.description.walk()
    requested = probes(opened, walk, opened.verdicts(walk))
    result: dict[str, Any] = {"repo": row["repo"], "oas": opened.oas}
    if not requested:
        return {**result, "skipped": "no component examples"}
    output = invoke(
        tool, {"kind": "codegen", "entry": str(opened.entry), "probes": requested}, timeout=CODEGEN_SECONDS
    )
    saved = out / "outputs" / "codegen" / f"{row['repo'].replace('/', '__')}.json"
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps({"probes": requested, "output": output}))
    if not isinstance(output.get("results"), list):
        return {**result, "error": str(output.get("error", "no results"))[:300]}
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


def run(
    work: Sequence[tuple[str, Callable[[], Any]]], output: Path, jobs: int, budget: float, many: bool = False
) -> None:
    """Run ``work`` in a process pool within ``budget`` seconds, appending results to ``output``."""
    start = time.monotonic()
    with Pool(jobs, maxtasksperchild=5) as processes, output.open("a") as out:
        pending = [(key, processes.apply_async(call)) for key, call in work]
        for key, job in pending:
            remaining = budget - (time.monotonic() - start)
            if remaining <= 0:
                break
            try:
                result = job.get(timeout=remaining)
            except TimeoutError:
                break  # the next run resumes here
            except Exception as exc:  # recorded so the description is not retried forever
                result = {"repo": key, "error": f"{type(exc).__name__}: {exc}"[:300]}
            for item in result if many and isinstance(result, list) else [result]:
                out.write(json.dumps(item) + "\n")
            out.flush()
        processes.terminate()


def _done(output: Path, *fields: str) -> set[tuple[Any, ...]]:
    if not output.exists():
        return set()
    return {tuple(row.get(f) for f in fields) for row in map(json.loads, output.read_text().splitlines())}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=["pool", "sample", "resolve", "codegen"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--tool", action="append")
    parser.add_argument("--jobs", type=int, default=max((os.cpu_count() or 2) - 1, 1))
    parser.add_argument("--budget", type=float, default=float("inf"))
    parser.add_argument("--tools-dir", type=Path, default=Path(os.environ.get("OAC_TOOLS", ".tools")))
    args = parser.parse_args()
    out: Path = args.out
    rows = pool(out)
    if args.command == "sample":
        chosen = sample(rows)
        (out / "sample.json").write_text(json.dumps(chosen, indent=2) + "\n")
        print({name: len(repos) for name, repos in chosen.items()})
        return
    if args.command == "pool":
        target = out / "pool-measures.jsonl"
        done = {key for (key,) in _done(target, "repo")}
        todo = [r for r in rows if r["repo"] not in done]
        print(f"{len(rows)} descriptions in the pool, {len(todo)} left", flush=True)
        run([(r["repo"], partial(measure_pool, out, r)) for r in todo], target, args.jobs, args.budget)
        return
    selected = {repo for repos in json.loads((out / "sample.json").read_text()).values() for repo in repos}
    rows = [r for r in rows if r["repo"] in selected]
    tools = load_tools(Path("tools.json"), args.tools_dir)
    if args.command == "resolve":
        tools = [t for t in tools if "resolve" in t.kinds and (not args.tool or t.name in args.tool)]
        target = out / "resolve.jsonl"
        done_pairs = _done(target, "repo", "tool")
        work = []
        for row in rows:
            missing = [t for t in tools if (row["repo"], t.name) not in done_pairs]
            if missing:
                work.append((row["repo"], partial(measure_resolve, out, missing, row)))
        print(f"{len(rows)} sampled, {len(work)} with tools left", flush=True)
        run(work, target, args.jobs, args.budget, many=True)
    else:
        [tool] = [t for t in tools if t.name == "openapi-generator"]
        target = out / "codegen.jsonl"
        done = {key for (key,) in _done(target, "repo")}
        todo = [r for r in rows if r["repo"] not in done]
        print(f"{len(rows)} sampled, {len(todo)} left", flush=True)
        run(
            [(r["repo"], partial(measure_codegen, out, tool, r)) for r in todo],
            target,
            args.jobs,
            args.budget,
        )


if __name__ == "__main__":
    main()
