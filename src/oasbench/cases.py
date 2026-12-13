"""Load and check conformance cases.

A case is a directory holding ``case.json`` and the OpenAPI documents under test: ``spec/`` for
resolve and codegen cases, ``old/`` and ``new/`` for diff cases. Each of those directories has an
entry document named ``openapi.yaml`` and may hold other files it references.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CASE_FILE = "case.json"
ENTRY = "openapi.yaml"
KINDS = ("resolve", "codegen", "diff")
STATUSES = ("normative", "derived")
SPEC_VERSIONS = ("3.0.4", "3.1.1", "3.2.0")

_ID = re.compile(r"^(res|gen|dif)-\d{3}(-[a-z0-9]+)+$")
_PREFIX = {"res": "resolve", "gen": "codegen", "dif": "diff"}
# A claim in the OpenAPI Changes Model: a location, a colon and one or more comma-separated actions.
_ACTION = "(add|remove|set|unset|increase|decrease|change)"
_CLAIM = re.compile(rf"^[^\s:]+:{_ACTION}(,{_ACTION})*$")
Check = Callable[[str], None]
_KEYS = {"id", "title", "rule", "status", "oas", "citations", "rationale", "expect"}


class CaseError(ValueError):
    def __init__(self, path: Path, problems: list[str]) -> None:
        super().__init__(f"{path}: " + "; ".join(problems))
        self.path = path
        self.problems = problems


@dataclass(frozen=True)
class Citation:
    section: str
    quote: str


@dataclass(frozen=True)
class Probe:
    """Instances one schema must accept, and for resolve cases instances it must reject.

    ``target`` is a JSON pointer into the resolved document for resolve cases, and a schema name
    under ``components/schemas`` for codegen cases.
    """

    target: str
    accept: tuple[Any, ...]
    reject: tuple[Any, ...] = ()


@dataclass(frozen=True)
class ExpectedChange:
    """A change a diff case demonstrates, in the terms of the OpenAPI Changes Model.

    ``claim`` is the edit, as the model writes it: ``location:action``. ``id`` names the model's
    change for that edit, and is None when the model has no change for it yet.
    """

    claim: str
    id: str | None = None


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    title: str
    rule: str
    status: str
    oas: str
    citations: tuple[Citation, ...]
    directory: Path
    probes: tuple[Probe, ...] = ()
    breaking: bool | None = None
    changes: tuple[ExpectedChange, ...] = ()
    rationale: str | None = None

    def document(self, name: str = "spec") -> Path:
        """The entry document of ``spec``, ``old`` or ``new``."""
        return self.directory / name / ENTRY


def load_case(directory: Path) -> Case:
    path = directory / CASE_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CaseError(path, [str(exc)]) from exc
    if not isinstance(data, dict):
        raise CaseError(path, ["case.json must hold an object"])

    problems: list[str] = []
    check = problems.append
    title, rule = _text(data, "title", check), _text(data, "rule", check)
    if unknown := sorted(set(data) - _KEYS):
        check(f"unknown keys: {', '.join(unknown)}")
    case_id = _text(data, "id", check)
    kind = _PREFIX.get(case_id.split("-", 1)[0], "")
    if not _ID.match(case_id):
        check(f"id {case_id!r} must look like 'res-001-short-name'")
    if case_id != directory.name:
        check(f"id {case_id!r} does not match the directory name {directory.name!r}")
    if kind and directory.parent.name != kind:
        check(f"a {kind} case must live under cases/{kind}/")
    status = _text(data, "status", check)
    if status not in STATUSES:
        check(f"status must be one of {', '.join(STATUSES)}")
    oas = _text(data, "oas", check)
    if oas not in SPEC_VERSIONS:
        check(f"oas must be one of {', '.join(SPEC_VERSIONS)}")
    citations = _citations(data.get("citations"), check)
    if status == "derived" and not data.get("rationale"):
        check("a derived case needs a rationale")
    expect = data.get("expect")
    if not isinstance(expect, dict):
        check("expect must be an object")
        expect = {}

    probes: tuple[Probe, ...] = ()
    breaking = None
    changes: tuple[ExpectedChange, ...] = ()
    if kind == "diff":
        breaking = expect.get("breaking")
        if not isinstance(breaking, bool):
            check("expect.breaking must be true or false")
        if unknown := sorted(set(expect) - {"breaking", "changes"}):
            check(f"expect: unknown keys {', '.join(unknown)}")
        changes = _changes(expect.get("changes", []), check)
        for name in ("old", "new"):
            if not (directory / name / ENTRY).is_file():
                check(f"missing {name}/{ENTRY}")
    elif kind:
        probes = _probes(expect.get("probes"), kind, check)
        if not (directory / "spec" / ENTRY).is_file():
            check(f"missing spec/{ENTRY}")

    if problems:
        raise CaseError(path, problems)
    return Case(
        id=case_id,
        kind=kind,
        title=title,
        rule=rule,
        status=status,
        oas=oas,
        citations=citations,
        directory=directory,
        probes=probes,
        breaking=breaking,
        changes=changes,
        rationale=data.get("rationale"),
    )


def iter_case_dirs(root: Path) -> Iterator[Path]:
    yield from sorted(path.parent for path in root.glob(f"*/*/{CASE_FILE}"))


def load_cases(root: Path) -> list[Case]:
    """Every case under ``root``, in id order. Raises the first CaseError found."""
    return sorted((load_case(directory) for directory in iter_case_dirs(root)), key=lambda c: c.id)


def _text(data: dict[str, Any], key: str, check: Check) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        check(f"{key} must be a non-empty string")
        return ""
    return value


def _citations(raw: Any, check: Check) -> tuple[Citation, ...]:
    if not isinstance(raw, list) or not raw:
        check("citations must be a non-empty list")
        return ()
    citations = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict) or set(item) != {"section", "quote"}:
            check(f"citations[{i}] must have exactly 'section' and 'quote'")
            continue
        citations.append(Citation(str(item["section"]), str(item["quote"])))
    return tuple(citations)


def _changes(raw: Any, check: Check) -> tuple[ExpectedChange, ...]:
    if not isinstance(raw, list):
        check("expect.changes must be a list")
        return ()
    changes = []
    for i, item in enumerate(raw):
        where = f"expect.changes[{i}]"
        if not isinstance(item, dict) or not set(item) <= {"id", "claim"}:
            check(f"{where} must be an object with 'claim' and optionally 'id'")
            continue
        claim, change_id = item.get("claim"), item.get("id")
        if not isinstance(claim, str) or not _CLAIM.match(claim):
            check(f"{where}.claim must look like 'location:action'")
            continue
        if change_id is not None and (not isinstance(change_id, str) or not change_id.strip()):
            check(f"{where}.id must be a non-empty string")
            continue
        changes.append(ExpectedChange(claim, change_id))
    return tuple(changes)


def _probes(raw: Any, kind: str, check: Check) -> tuple[Probe, ...]:
    key = "at" if kind == "resolve" else "model"
    if not isinstance(raw, list) or not raw:
        check("expect.probes must be a non-empty list")
        return ()
    probes = []
    for i, item in enumerate(raw):
        where = f"expect.probes[{i}]"
        if not isinstance(item, dict):
            check(f"{where} must be an object")
            continue
        allowed = {key, "accept", "reject"} if kind == "resolve" else {key, "accept"}
        if unknown := sorted(set(item) - allowed):
            check(f"{where}: unknown keys {', '.join(unknown)}")
        target = item.get(key)
        if not isinstance(target, str) or (kind == "resolve" and not target.startswith("/")):
            check(f"{where}.{key} must be " + ("a JSON pointer" if kind == "resolve" else "a schema name"))
            continue
        accept, reject = item.get("accept", []), item.get("reject", [])
        if not isinstance(accept, list) or not isinstance(reject, list) or not (accept or reject):
            check(f"{where} needs instances to accept or reject")
            continue
        probes.append(Probe(target, tuple(accept), tuple(reject)))
    return tuple(probes)
