"""Compare a tool's output with a case's expectations."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any

from referencing.exceptions import Unresolvable

from oasbench.cases import Case
from oasbench.validation import DocumentValidator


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
    validator = DocumentValidator(document, case.oas)
    for probe in case.probes:
        expected = [*((i, True) for i in probe.accept), *((i, False) for i in probe.reject)]
        for instance, should_accept in expected:
            try:
                accepted = validator.accepts(probe.target, instance)
            except LookupError as exc:
                yield f"{probe.target}: {exc}"
                break
            except Unresolvable as exc:
                yield f"{probe.target}: reference left unresolved: {exc.ref}"
                break
            if accepted != should_accept:
                verb, must = ("accepts", "reject") if accepted else ("rejects", "accept")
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
    # Tools that name changes with the OpenAPI Changes Model's ids must also name the right one:
    # a correct verdict reached through a different change is right for the wrong reason.
    reported = output.get("changes")
    if not isinstance(reported, list):
        return
    for change in case.changes:
        if change.id is not None and change.id not in reported:
            named = ", ".join(sorted(set(map(str, reported)))) or "no change"
            yield f"did not report {change.id} for {change.claim} (reported {named})"


_CHECKS: dict[str, Callable[[Case, Mapping[str, Any]], Iterator[str]]] = {
    "resolve": _check_resolve,
    "codegen": _check_codegen,
    "diff": _check_diff,
}


def _short(instance: Any, limit: int = 80) -> str:
    text = json.dumps(instance, separators=(",", ":"))
    return text if len(text) <= limit else text[: limit - 3] + "..."
