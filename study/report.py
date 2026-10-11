"""Summarize the study's outputs as Markdown tables.

python -m study.report <directory with corpus.jsonl, differential.jsonl, codegen.jsonl, diffs.jsonl>
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

CONSTRUCTS = {
    "ref_with_constraint_siblings": "$ref with constraint keywords beside it",
    "nullable": "nullable: true",
    "type_array_with_null": "type array including null",
    "recursive_schema": "recursive component schema",
    "discriminator": "discriminator",
    "const": "const",
    "oneof_tagged_by_const": "oneOf told apart by const",
    "id": "$id",
    "prefix_items": "prefixItems",
}


def read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line] if path.exists() else []


def table(header: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(" --- " for _ in header) + "|"]
    return "\n".join([*lines, *("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows)])


def pct(part: int, whole: int) -> str:
    return f"{part} ({100 * part / whole:.1f}%)" if whole else "0"


def prevalence(corpus: list[dict[str, Any]]) -> str:
    scanned = [r for r in corpus if "constructs" in r]
    groups = {v: [r for r in scanned if r["oas"].startswith(v)] for v in ("3.0", "3.1")}
    rows = [
        [label, *(pct(sum(1 for r in g if r["constructs"].get(key)), len(g)) for g in groups.values())]
        for key, label in CONSTRUCTS.items()
    ]
    skipped = Counter(r["skipped"].split(":")[0] for r in corpus if "skipped" in r)
    head = (
        f"{len(scanned)} of {len(corpus)} descriptions scanned "
        f"({', '.join(f'{n} {why}' for why, n in skipped.items())}). "
        f"OAS 3.0: {len(groups['3.0'])} from {len({r['provider'] for r in groups['3.0']})} providers; "
        f"OAS 3.1: {len(groups['3.1'])} from {len({r['provider'] for r in groups['3.1']})} providers."
    )
    return head + "\n\n" + table(["Construct", "OAS 3.0 descriptions", "OAS 3.1 descriptions"], rows)


def example_validity(corpus: list[dict[str, Any]]) -> str:
    rows = []
    for version in ("3.0", "3.1"):
        group = [r for r in corpus if "examples" in r and r["oas"].startswith(version)]
        counts: Counter[str] = Counter()
        for row in group:
            counts.update(row["examples"])
        total = sum(counts.values())
        with_examples = [r for r in group if sum(r["examples"].values())]
        with_invalid = sum(1 for r in with_examples if r["examples"]["invalid"])
        rows.append(
            [
                version,
                total,
                pct(counts["invalid"], total),
                counts["uncheckable"],
                f"{with_invalid} of {len(with_examples)}",
            ]
        )
    header = [
        "OAS",
        "Examples",
        "Rejected by their own schema",
        "Not evaluated",
        "Descriptions with a rejected example",
    ]
    return table(header, rows)


def resolvers(differential: list[dict[str, Any]]) -> str:
    rows = []
    for tool in sorted({r["tool"] for r in differential}):
        results = [r for r in differential if r["tool"] == tool]
        ran = [r for r in results if "error" not in r]
        disagreeing = [r for r in ran if r["rejects_valid"] or r["accepts_invalid"]]
        rows.append(
            [
                tool,
                pct(len(results) - len(ran), len(results)),
                sum(r["compared"] for r in ran),
                sum(len(r["rejects_valid"]) for r in ran),
                sum(len(r["accepts_invalid"]) for r in ran),
                len(disagreeing),
            ]
        )
    header = [
        "Resolver",
        "Descriptions it failed on",
        "Examples compared",
        "Valid rejected",
        "Invalid accepted",
        "Descriptions with a disagreement",
    ]
    descriptions = len({r["id"] for r in differential})
    return f"{descriptions} descriptions sampled.\n\n" + table(header, rows)


def clients(codegen: list[dict[str, Any]]) -> str:
    ran = [r for r in codegen if "loaded" in r]
    errors = [r for r in codegen if "error" in r]
    failures = [f for r in ran for f in r["failures"] if not f["error"].startswith("no model named")]
    no_class = sum(1 for r in ran for f in r["failures"] if f["error"].startswith("no model named"))
    tried = sum(r["loaded"] + len(r["failures"]) for r in ran) - no_class
    affected = sum(1 for r in ran if any(not f["error"].startswith("no model named") for f in r["failures"]))
    return (
        table(
            [
                "Descriptions with component examples",
                "Client failed to generate or import",
                "Examples loaded",
                "Examples that failed to load",
                "Descriptions with a failed load",
            ],
            [[len(ran) + len(errors), len(errors), tried, pct(len(failures), tried), affected]],
        )
        + f"\n\n{no_class} examples were skipped because the generator made no class for their schema."
    )


def breaking(diffs: list[dict[str, Any]]) -> str:
    verdicts = Counter(tuple(r["breaking"].values()) for r in diffs)
    names = list(diffs[0]["breaking"]) if diffs else []
    rows = [
        [*("error" if v is None else ("breaking" if v else "not breaking") for v in key), n]
        for key, n in verdicts.most_common()
    ]
    return (
        f"{len(diffs)} version pairs from {len({r['old'].rsplit('/', 1)[0] for r in diffs})} APIs.\n\n"
        + table([*names, "Pairs"], rows)
    )


def main() -> None:
    directory = Path(sys.argv[1])
    corpus = read(directory / "corpus.jsonl")
    sections = [
        ("1. Prevalence", prevalence(corpus)),
        ("2. Examples against their own schemas", example_validity(corpus)),
        ("3. Resolver agreement", resolvers(read(directory / "differential.jsonl"))),
        ("4. Generated Python clients (openapi-generator)", clients(read(directory / "codegen.jsonl"))),
        ("5. Breaking-change verdicts", breaking(read(directory / "diffs.jsonl"))),
    ]
    print("\n\n".join(f"### {title}\n\n{body}" for title, body in sections))


if __name__ == "__main__":
    main()
