"""Check the changes diff cases name against the OpenAPI Changes Model.

The model (https://github.com/oasdiff/openapi-changes-model) names every change to an OpenAPI
description and claims the edits each one covers, as ``location:action`` patterns. A diff case
lists the edits it demonstrates in ``expect.changes``, with the model's change id when the model
has one. This module checks those entries against one pinned export of the model:

- an id must name a change in the model, and every edit of its claim must be one the change
  claims, or one the model's coverage listing assigns to it;
- a case whose expectation is breaking must name at least one change of level ``error`` when it
  names any, and a case that is not breaking must name none;
- an entry without an id must not be claimed by a change: when a newer export covers it, the
  case should name that change.
"""

from __future__ import annotations

import urllib.request
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from oasbench.cases import Case

COMMIT = "9ae31a6647305f0704c03e8a376c47f5a317329f"  # generated from oasdiff v1.44.0
SOURCE = "https://raw.githubusercontent.com/oasdiff/openapi-changes-model/{commit}/openapi-changes-model.yaml"


@dataclass(frozen=True)
class Change:
    id: str
    level: str
    claims: frozenset[tuple[str, str]]


@dataclass(frozen=True)
class Model:
    generated_from: str
    changes: dict[str, Change]
    covered: dict[tuple[str, str], tuple[str, ...]]


def edits(claim: str) -> frozenset[tuple[str, str]]:
    """The ``(location, action)`` pairs of a claim: ``a.b:add,remove`` is two edits."""
    location, _, actions = claim.rpartition(":")
    return frozenset((location, action) for action in actions.split(","))


def parse(data: dict[str, Any]) -> Model:
    changes = {
        entry["id"]: Change(
            entry["id"],
            entry["level"],
            frozenset(edit for claim in entry.get("claims", []) for edit in edits(claim)),
        )
        for entry in data["changes"]
    }
    covered = {
        (row["location"], row["action"]): tuple(row.get("checks", []))
        for row in data.get("coverage", [])
        if row.get("status") == "covered"
    }
    return Model(str(data.get("generated_from", "")), changes, covered)


def load(cache: Path, commit: str = COMMIT) -> Model:
    """The model at ``commit``, downloaded once into ``cache``."""
    path = cache / f"openapi-changes-model-{commit}.yaml"
    if not path.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        with urllib.request.urlopen(SOURCE.format(commit=commit), timeout=60) as response:
            partial.write_bytes(response.read())
        partial.replace(path)
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    with path.open(encoding="utf-8") as handle:
        return parse(yaml.load(handle, Loader=loader))


def problems(cases: Iterable[Case], model: Model) -> Iterator[str]:
    for case in cases:
        levels = []
        for change in case.changes:
            if change.id is None:
                for edit in sorted(edits(change.claim)):
                    if checks := model.covered.get(edit):
                        yield f"{case.id}: {':'.join(edit)} is now claimed by {', '.join(checks)}"
                continue
            known = model.changes.get(change.id)
            if known is None:
                yield f"{case.id}: {change.id} is not a change in the model"
                continue
            if not all(
                edit in known.claims or change.id in model.covered.get(edit, ())
                for edit in edits(change.claim)
            ):
                yield f"{case.id}: {change.id} does not claim {change.claim}"
            levels.append(known.level)
        if not levels:
            continue
        if case.breaking and "error" not in levels:
            yield f"{case.id}: breaking, but names no change of level error"
        if not case.breaking and "error" in levels:
            yield f"{case.id}: not breaking, but names a change of level error"
