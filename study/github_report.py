"""Summarise the GitHub corpus run: funnel, measures and manifest.

    python -m study.github_report <out dir> <summary.json> <manifest.jsonl>

Every number in RESULTS-github.md comes from the summary this writes. The manifest lists each pool
description and its files, so the bytes can be fetched again and checked by blob SHA-1.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from study.fetch import repository_exclusion
from study.github_measures import pool, stratum


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def summary(out: Path) -> dict[str, Any]:
    repos = _lines(out / "repos.jsonl")
    examined = _lines(out / "pool.jsonl")
    kept = pool(out)
    kept_names = {r["repo"] for r in kept}
    with_description = [r for r in examined if r["description"]]
    measures = [r for r in _lines(out / "pool-measures.jsonl") if r["repo"] in kept_names]
    fetched = sorted(r["fetched_at"] for r in repos)

    by_version: Counter[str] = Counter()
    examples: Counter[str] = Counter()
    constructs: Counter[str] = Counter()
    using: Counter[str] = Counter()
    for row in measures:
        version = row["oas"][:3]
        by_version[f"{version} {'multi' if row['files'] > 1 else 'single'}-file"] += 1
        for key, value in row.get("examples", {}).items():
            examples[f"{version} {key}"] += value
        for key, value in row.get("constructs", {}).items():
            constructs[f"{version} {key}"] += value
            using[f"{version} {key}"] += value > 0
        examples[f"{version} descriptions with examples"] += sum(row.get("examples", {}).values()) > 0

    resolve: dict[str, Counter[str]] = defaultdict(Counter)
    for row in _lines(out / "resolve.jsonl"):
        tally = resolve[row["tool"]]
        tally["descriptions"] += 1
        if "error" in row:
            tally["errors"] += 1
            continue
        tally["compared"] += row["compared"]
        tally["unevaluated"] += row["unevaluated"]
        tally["rejects_valid"] += len(row["rejects_valid"])
        tally["accepts_invalid"] += len(row["accepts_invalid"])
        tally["descriptions_with_disagreement"] += bool(row["rejects_valid"] or row["accepts_invalid"])

    codegen = Counter(
        "skipped" if "skipped" in r else "error" if "error" in r else "generated"
        for r in _lines(out / "codegen.jsonl")
    )
    loaded = [r for r in _lines(out / "codegen.jsonl") if "loaded" in r]
    attribution = Counter(
        " + ".join(r["explained_by"]) or "unexplained" for r in _lines(out / "attribution.jsonl")
    )
    sample = json.loads((out / "sample.json").read_text())
    return {
        "snapshot": json.loads((out / "snapshot.json").read_text()),
        "candidates": json.loads((out / "candidates.json").read_text()),
        "metadata_fetched": {"first": fetched[0], "last": fetched[-1], "repositories": len(repos)},
        "repositories": dict(Counter(repository_exclusion(r) or "kept" for r in repos)),
        "candidate_outcomes": dict(Counter(o for r in examined for o in r["outcomes"].values())),
        "repositories_examined": len(examined),
        "repositories_with_a_description": len(with_description),
        "pool_after_removing_copies": len(kept),
        "pool_by_kind": dict(by_version),
        "pool_measured": len(measures),
        "pool_measure_errors": sum("error" in r for r in measures),
        "examples": dict(examples),
        "constructs_total": dict(constructs),
        "constructs_descriptions_using": dict(using),
        "sample": {name: len(repos) for name, repos in sample.items()},
        "sample_strata_available": dict(Counter(stratum(r) or "3.0 single-file (not sampled)" for r in kept)),
        "resolve": {tool: dict(tally) for tool, tally in resolve.items()},
        "codegen": {
            **codegen,
            "instances_loaded": sum(r["loaded"] for r in loaded),
            "instance_failures": sum(len(r["failures"]) for r in loaded),
        },
        "attribution": dict(attribution),
    }


def manifest(out: Path) -> list[dict[str, Any]]:
    """One row per pool description: where it is pinned and the blob SHA-1 of each of its files."""
    rows = []
    for row in pool(out):
        chosen = row["description"]
        rows.append(
            {
                "repo": row["repo"],
                "commit": row["commit"],
                "root": chosen["path"],
                "oas": chosen["oas"],
                "stars": row["stars"],
                "pushed_at": row["pushed_at"],
                "license": row["license"],
                "files": [[f["path"], f["blob"]] for f in chosen["files"]],
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    args.summary.write_text(json.dumps(summary(args.out), indent=2, sort_keys=True) + "\n")
    with args.manifest.open("w") as handle:
        for row in manifest(args.out):
            handle.write(json.dumps(row, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
