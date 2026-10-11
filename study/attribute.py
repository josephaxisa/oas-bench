"""Which change in a tool's output explains each disagreement of measure 3.

    python -m study.attribute <out dir> <tool>

Each candidate cause is undone in a copy of the tool's output, one at a time and then all
together, and the disagreeing examples are validated again. A disagreement is attributed to a
cause when undoing that cause alone makes the tool's verdict match the reference. Prints one JSON
line per disagreement.
"""

from __future__ import annotations

import argparse
import copy
import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from oasbench.validation import DocumentValidator
from study.check import accepts
from study.differential import translate
from study.github_measures import Opened, pool


def _schemas(node: Any) -> Iterator[dict[str, Any]]:
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            yield current
            stack.extend(current.values())  # example values are visited too; nothing validates them
        elif isinstance(current, list):
            stack.extend(current)


def null_as_nullable(document: Any) -> None:
    """Undo ``nullable: true`` written into a 3.1 document: allow null explicitly."""
    for schema in list(_schemas(document)):
        if schema.get("nullable") is True and ("type" in schema or "allOf" in schema or "$ref" in schema):
            rest = {k: v for k, v in schema.items() if k != "nullable"}
            schema.clear()
            schema["anyOf"] = [{"type": "null"}, rest]


def boolean_bounds(document: Any) -> None:
    """Undo 3.0-style ``exclusiveMinimum: true`` with ``minimum``: make the bound numeric again."""
    for schema in _schemas(document):
        for exclusive, inclusive in (("exclusiveMinimum", "minimum"), ("exclusiveMaximum", "maximum")):
            if schema.get(exclusive) is True and inclusive in schema:
                schema[exclusive] = schema.pop(inclusive)
            elif schema.get(exclusive) is False:
                del schema[exclusive]


def object_type_dropped(document: Any) -> None:
    """Restore ``type: object`` on schemas that list properties but have no type."""
    for schema in _schemas(document):
        if isinstance(schema.get("properties"), dict) and "type" not in schema and "$ref" not in schema:
            schema["type"] = "object"


def object_type_added(document: Any) -> None:
    """Remove ``type: object`` from schemas that say nothing else about objects."""
    shape = {"properties", "additionalProperties", "patternProperties", "required", "allOf", "oneOf", "anyOf"}
    for schema in _schemas(document):
        if schema.get("type") == "object" and not shape & set(schema) and "$ref" not in schema:
            del schema["type"]


def empty_one_of(document: Any) -> None:
    """Drop ``allOf`` members whose ``oneOf`` is empty (no instance can match them)."""
    for schema in _schemas(document):
        members = schema.get("allOf")
        if isinstance(members, list):
            kept = [m for m in members if not (isinstance(m, dict) and m.get("oneOf") == [])]
            if len(kept) != len(members):
                schema["allOf"] = kept


CAUSES: dict[str, Callable[[Any], None]] = {
    "null written as nullable": null_as_nullable,
    "numeric exclusive bounds written as booleans": boolean_bounds,
    "type: object dropped": object_type_dropped,
    "type: object added": object_type_added,
    "oneOf emptied": empty_one_of,
}


def attribute(out: Path, tool: str) -> Iterator[dict[str, Any]]:
    rows = {r["repo"]: r for r in pool(out)}
    for result in map(json.loads, (out / "resolve.jsonl").read_text().splitlines()):
        if result["tool"] != tool or "error" in result:
            continue
        disagreements = [(i, True) for i in result["rejects_valid"]] + [
            (i, False) for i in result["accepts_invalid"]
        ]
        if not disagreements:
            continue
        opened = Opened(out, rows[result["repo"]])
        walk = opened.description.walk()
        saved = out / "outputs" / tool / f"{result['repo'].replace('/', '__')}.json"
        output = json.loads(saved.read_text())["document"]
        variants = {}
        for name, undo in [*CAUSES.items(), ("all", lambda d: [f(d) for f in CAUSES.values()])]:
            changed = copy.deepcopy(output)
            undo(changed)
            variants[name] = (changed, DocumentValidator(changed, opened.oas))
        for index, want in disagreements:
            example = walk.examples[index]
            fixed_by = []
            for name, (changed, validator) in variants.items():
                target = translate(opened.description.resolve, changed, example.logical)
                if accepts(validator, target, example.instance) == want:
                    fixed_by.append(name)
            yield {
                "repo": result["repo"],
                "example": index,
                "reference_accepts": want,
                "logical": example.logical,
                "explained_by": [n for n in fixed_by if n != "all"],
                "explained_by_all": "all" in fixed_by,
            }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("tool")
    args = parser.parse_args()
    for row in attribute(args.out, args.tool):
        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
