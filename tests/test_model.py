from __future__ import annotations

from pathlib import Path

from oasbench.cases import Case, Citation, ExpectedChange
from oasbench.model import edits, parse, problems

R = "paths.*.*.requestBody.content.*.schema"
MODEL = parse(
    {
        "generated_from": "oasdiff v0",
        "changes": [
            {"id": "required", "level": "error", "claims": [f"{R}.required:add"]},
            {"id": "enum-added", "level": "info", "claims": [f"{R}.enum:add"]},
            {"id": "type-changed", "level": "error", "claims": [f"{R}.type:add,remove"]},
        ],
        "coverage": [
            {"location": f"{R}.required", "action": "add", "status": "covered", "checks": ["required"]},
            {"location": "paths.*.q", "action": "remove", "status": "waived", "category": "open"},
            {
                "location": f"{R}.allOf.*.required",
                "action": "add",
                "status": "covered",
                "checks": ["required"],
            },
        ],
    }
)


def case(breaking: bool, *changes: ExpectedChange) -> Case:
    cite = (Citation("s", "q"),)
    return Case("dif-001-x", "diff", "t", "r", "derived", "3.1.1", cite, Path("."), (), breaking, changes)


def test_a_claim_is_one_edit_per_action() -> None:
    assert edits("a.b:add,remove") == {("a.b", "add"), ("a.b", "remove")}


def test_agreeing_cases_have_no_problems() -> None:
    cases = [
        case(True, ExpectedChange(f"{R}.required:add", "required")),
        case(True, ExpectedChange(f"{R}.type:remove", "type-changed")),
        case(False, ExpectedChange(f"{R}.enum:add", "enum-added")),
        case(True, ExpectedChange("paths.*.q:remove")),
        case(True, ExpectedChange(f"{R}.allOf.*.required:add", "required")),
    ]

    assert list(problems(cases, MODEL)) == []


def test_reports_unknown_ids_and_claims_the_change_does_not_make() -> None:
    cases = [
        case(True, ExpectedChange(f"{R}.required:add", "missing")),
        case(True, ExpectedChange(f"{R}.required:remove", "required")),
    ]

    assert list(problems(cases, MODEL)) == [
        "dif-001-x: missing is not a change in the model",
        f"dif-001-x: required does not claim {R}.required:remove",
    ]


def test_reports_a_level_that_contradicts_the_verdict() -> None:
    cases = [
        case(True, ExpectedChange(f"{R}.enum:add", "enum-added")),
        case(False, ExpectedChange(f"{R}.required:add", "required")),
    ]

    assert list(problems(cases, MODEL)) == [
        "dif-001-x: breaking, but names no change of level error",
        "dif-001-x: not breaking, but names a change of level error",
    ]


def test_reports_a_claim_without_an_id_that_the_model_now_covers() -> None:
    found = list(problems([case(True, ExpectedChange(f"{R}.required:add"))], MODEL))

    assert found == [f"dif-001-x: {R}.required:add is now claimed by required"]
