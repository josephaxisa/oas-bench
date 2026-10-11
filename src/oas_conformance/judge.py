"""Compare a tool's output with a case's expectations."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any

from openapi_schema_validator import OAS30Validator, OAS31Validator, OAS32Validator
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT4, DRAFT202012

from oas_conformance import pointer
from oas_conformance.cases import Case

ROOT = "urn:oas-conformance:document"
_VALIDATORS = {
    "3.0": (OAS30Validator, DRAFT4),
    "3.1": (OAS31Validator, DRAFT202012),
    "3.2": (OAS32Validator, DRAFT202012),
}


class Outcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"
    NOT_APPLICABLE = "n/a"


@dataclass(frozen=True)
class Verdict:
    outcome: Outcome
    reasons: tuple[str, ...] = ()


def judge(case: Case, output: Mapping[str, Any]) -> Verdict:
    if output.get("error") is not None:
        return Verdict(Outcome.ERROR, (str(output["error"]),))
    reasons = tuple(_CHECKS[case.kind](case, output))
    return Verdict(Outcome.FAIL, reasons) if reasons else Verdict(Outcome.PASS)


def _check_resolve(case: Case, output: Mapping[str, Any]) -> Iterator[str]:
    document = output.get("document")
    if not isinstance(document, dict):
        yield "the tool returned no document"
        return
    validator_class, specification = _VALIDATORS[case.oas[:3]]
    if case.oas.startswith("3.0"):
        # OAS 3.0 Reference Objects ignore sibling keys, as JSON Schema draft 4 does; the 3.0
        # validator of openapi-schema-validator applies them, so the judge drops them first.
        document = _without_ref_siblings(document)
    resources = [(ROOT, document), *_identified_schemas(document)]
    registry: Registry[Any] = Registry().with_resources(
        (uri, Resource.from_contents(contents, default_specification=specification))
        for uri, contents in resources
    )
    for probe in case.probes:
        try:
            pointer.resolve(document, probe.target)
        except LookupError as exc:
            yield f"{probe.target}: {exc}"
            continue
        validator = validator_class({"$ref": _entry(document, probe.target)}, registry=registry)
        for instance, expected in [*((i, True) for i in probe.accept), *((i, False) for i in probe.reject)]:
            try:
                valid = validator.is_valid(instance)
            except Unresolvable as exc:
                yield f"{probe.target}: reference left unresolved: {exc.ref}"
                break
            if valid != expected:
                verb, must = ("accepts", "reject") if valid else ("rejects", "accept")
                yield f"{probe.target}: {verb} {_short(instance)}, which it must {must}"


def _check_codegen(case: Case, output: Mapping[str, Any]) -> Iterator[str]:
    results = output.get("results")
    if not isinstance(results, list) or len(results) != len(case.probes):
        yield "the tool returned no result per probe"
        return
    for probe, errors in zip(case.probes, results, strict=True):
        if not isinstance(errors, list) or len(errors) != len(probe.accept):
            yield f"{probe.target}: the tool returned no result per instance"
            continue
        for instance, error in zip(probe.accept, errors, strict=True):
            if error is not None:
                yield f"{probe.target}: cannot load {_short(instance)}: {error}"


def _check_diff(case: Case, output: Mapping[str, Any]) -> Iterator[str]:
    breaking = output.get("breaking")
    if not isinstance(breaking, bool):
        yield "the tool returned no verdict"
    elif breaking != case.breaking:
        yield f"reported {'breaking' if breaking else 'not breaking'}, expected the opposite"


_CHECKS: dict[str, Callable[[Case, Mapping[str, Any]], Iterator[str]]] = {
    "resolve": _check_resolve,
    "codegen": _check_codegen,
    "diff": _check_diff,
}


def _entry(document: Any, target: str) -> str:
    """A URI for the schema at ``target``, relative to the nearest enclosing absolute ``$id``.

    Validation must start from that resource so relative references inside it use its base URI.
    """
    tokens = pointer.parse(target)
    base, start, node = ROOT, 0, document
    for depth, token in enumerate(tokens, 1):
        try:
            node = node[int(token)] if isinstance(node, list) else node[token]
        except (KeyError, IndexError, TypeError, ValueError):
            # The pointer passes through a $ref (bundled output); the registry follows it from the root.
            return f"{ROOT}#{target}"
        if isinstance(node, dict) and isinstance(node.get("$id"), str) and "://" in node["$id"]:
            base, start = node["$id"].rstrip("#"), depth
    rest = "".join("/" + t.replace("~", "~0").replace("/", "~1") for t in tokens[start:])
    return f"{base}#{rest}"


def _identified_schemas(node: Any) -> Iterator[tuple[str, Any]]:
    """Schemas with an absolute ``$id``, so references to them resolve without a document base."""
    if isinstance(node, dict):
        if isinstance(node.get("$id"), str) and "://" in node["$id"]:
            yield node["$id"].rstrip("#"), node
        for value in node.values():
            yield from _identified_schemas(value)
    elif isinstance(node, list):
        for item in node:
            yield from _identified_schemas(item)


def _without_ref_siblings(node: Any) -> Any:
    if isinstance(node, dict):
        if isinstance(node.get("$ref"), str):
            return {"$ref": node["$ref"]}
        return {key: _without_ref_siblings(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_without_ref_siblings(item) for item in node]
    return node


def _short(instance: Any, limit: int = 80) -> str:
    text = json.dumps(instance, separators=(",", ":"))
    return text if len(text) <= limit else text[: limit - 3] + "..."
