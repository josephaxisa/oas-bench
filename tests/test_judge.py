from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from oasbench.cases import Case, Citation, ExpectedChange, Probe
from oasbench.judge import Outcome, judge


def case(kind: str, oas: str = "3.1.1", probes: tuple[Probe, ...] = (), breaking: bool | None = None) -> Case:
    return Case("x", kind, "t", "r", "normative", oas, (Citation("s", "q"),), Path("."), probes, breaking)


def document(schema: dict[str, Any], **schemas: Any) -> dict[str, Any]:
    return {"components": {"schemas": {"S": schema, **schemas}}}


S = "/components/schemas/S"


def test_resolve_passes_when_instances_match() -> None:
    probes = (Probe(S, accept=({"a": 1},), reject=({},)),)
    output = {"document": document({"type": "object", "required": ["a"]})}

    assert judge(case("resolve", probes=probes), output).outcome is Outcome.PASS


def test_resolve_reports_each_wrong_instance() -> None:
    probes = (Probe(S, accept=("x",), reject=(1,)),)
    verdict = judge(case("resolve", probes=probes), {"document": document({"type": "integer"})})

    assert verdict.outcome is Outcome.FAIL
    assert verdict.reasons == (
        f'{S}: rejects "x", which it must accept',
        f"{S}: accepts 1, which it must reject",
    )


def test_resolve_follows_internal_references_in_bundled_output() -> None:
    probes = (Probe(S, reject=({},), accept=()),)
    output = {"document": document({"$ref": "#/components/schemas/T"}, T={"required": ["a"]})}

    assert judge(case("resolve", probes=probes), output).outcome is Outcome.PASS


def test_resolve_fails_on_a_reference_to_another_file() -> None:
    probes = (Probe(S, accept=(1,)),)
    verdict = judge(case("resolve", probes=probes), {"document": document({"$ref": "other.yaml"})})

    assert verdict.outcome is Outcome.FAIL
    assert "reference left unresolved" in verdict.reasons[0]


@pytest.mark.parametrize(("oas", "outcome"), [("3.0.4", Outcome.PASS), ("3.1.1", Outcome.FAIL)])
def test_ref_siblings_apply_in_31_only(oas: str, outcome: Outcome) -> None:
    probes = (Probe(S, accept=({"a": 1},)),)
    schema = {"$ref": "#/components/schemas/T", "required": ["b"]}
    output = {"document": document(schema, T={"required": ["a"]})}

    assert judge(case("resolve", oas, probes), output).outcome is outcome


def test_codegen_reports_instances_that_do_not_load() -> None:
    probes = (Probe("Pet", accept=({"a": 1}, {"a": None})),)
    verdict = judge(case("codegen", probes=probes), {"results": [[None, "ValidationError"]]})

    assert verdict.reasons == ('Pet: cannot load {"a":null}: ValidationError',)


@pytest.mark.parametrize(("reported", "outcome"), [(True, Outcome.PASS), (False, Outcome.FAIL)])
def test_diff_compares_the_verdict(reported: bool, outcome: Outcome) -> None:
    assert judge(case("diff", breaking=True), {"breaking": reported}).outcome is outcome


REQUIRED = ExpectedChange(
    "paths.*.*.requestBody.content.*.schema.required:add", "request-property-became-required"
)


def diff_case(*changes: ExpectedChange) -> Case:
    cite = (Citation("s", "q"),)
    return Case("x", "diff", "t", "r", "derived", "3.1.1", cite, Path("."), (), True, changes)


def test_diff_passes_when_the_expected_change_is_named() -> None:
    output = {"breaking": True, "changes": ["request-property-became-required", "other"]}

    assert judge(diff_case(REQUIRED), output).outcome is Outcome.PASS


def test_diff_fails_a_right_verdict_for_the_wrong_change() -> None:
    verdict = judge(diff_case(REQUIRED), {"breaking": True, "changes": ["request-body-all-of-added"]})

    assert verdict.outcome is Outcome.FAIL
    assert verdict.reasons == (
        "did not report request-property-became-required for "
        "paths.*.*.requestBody.content.*.schema.required:add (reported request-body-all-of-added)",
    )


def test_diff_checks_only_the_verdict_of_tools_that_name_no_changes() -> None:
    assert judge(diff_case(REQUIRED), {"breaking": True}).outcome is Outcome.PASS


def test_diff_claims_without_a_model_id_check_only_the_verdict() -> None:
    claim_only = ExpectedChange("paths.*.additionalOperations.*:remove")

    assert judge(diff_case(claim_only), {"breaking": True, "changes": []}).outcome is Outcome.PASS


def test_tool_error_is_an_error() -> None:
    assert judge(case("diff", breaking=True), {"error": "boom"}).outcome is Outcome.ERROR


def test_resolve_follows_references_to_identified_schemas() -> None:
    pet = {"$id": "https://example.com/schemas/pet", "properties": {"tag": {"$ref": "tag"}}}
    tag = {"$id": "https://example.com/schemas/tag", "required": ["label"]}
    probes = (Probe(S, accept=({"tag": {"label": "a"}},), reject=({"tag": {}},)),)

    assert judge(case("resolve", probes=probes), {"document": document(pet, T=tag)}).outcome is Outcome.PASS
