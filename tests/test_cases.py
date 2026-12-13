from __future__ import annotations

import json
from pathlib import Path

import pytest

from oasbench.cases import Case, CaseError, load_case, load_cases
from tests.conftest import MakeCase


def problems(directory: Path) -> list[str]:
    with pytest.raises(CaseError) as info:
        load_case(directory)
    return info.value.problems


def test_loads_a_resolve_case(make_case: MakeCase) -> None:
    case = load_case(make_case(expect={"probes": [{"at": "/x", "accept": [1], "reject": ["a"]}]}))

    assert isinstance(case, Case)
    assert (case.kind, case.oas, case.status) == ("resolve", "3.1.1", "normative")
    assert case.probes[0].target == "/x"
    assert case.probes[0].reject == ("a",)
    assert case.document().name == "openapi.yaml"


def test_loads_diff_and_codegen_cases(make_case: MakeCase) -> None:
    diff = load_case(make_case("dif-001-example", expect={"breaking": True}))
    codegen = load_case(make_case("gen-001-example"))

    assert diff.breaking is True
    assert codegen.probes[0].target == "A"


def test_loads_the_changes_a_diff_case_names(make_case: MakeCase) -> None:
    changes = [{"id": "x-removed", "claim": "paths.*.*:remove"}, {"claim": "paths.*.q.*:increase,decrease"}]
    case = load_case(make_case("dif-001-example", expect={"breaking": True, "changes": changes}))

    assert [(c.id, c.claim) for c in case.changes] == [
        ("x-removed", "paths.*.*:remove"),
        (None, "paths.*.q.*:increase,decrease"),
    ]


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"claim": "paths.*.*:remove"}, "expect.changes must be a list"),
        ([{"claim": "paths.*.*"}], "claim must look like"),
        ([{"claim": "paths.*.*:delete"}], "claim must look like"),
        ([{"id": "x"}], "claim must look like"),
        ([{"claim": "paths.*.*:remove", "id": ""}], "id must be a non-empty string"),
        ([{"claim": "paths.*.*:remove", "why": "x"}], "must be an object with 'claim'"),
    ],
)
def test_rejects_malformed_changes(make_case: MakeCase, changes: object, problem: str) -> None:
    found = problems(make_case("dif-001-example", expect={"breaking": True, "changes": changes}))

    assert any(problem in p for p in found), found


def test_rejects_unknown_diff_expectations(make_case: MakeCase) -> None:
    found = problems(make_case("dif-001-example", expect={"breaking": True, "reason": "x"}))

    assert any("expect: unknown keys reason" in p for p in found), found


@pytest.mark.parametrize(
    ("fields", "problem"),
    [
        ({"status": "maybe"}, "status must be one of"),
        ({"oas": "3.1.0"}, "oas must be one of"),
        ({"citations": []}, "citations must be a non-empty list"),
        ({"citations": [{"quote": "q"}]}, "exactly 'section' and 'quote'"),
        ({"title": ""}, "title must be a non-empty string"),
        ({"extra": 1}, "unknown keys: extra"),
        ({"status": "derived"}, "a derived case needs a rationale"),
        ({"expect": {"probes": [{"at": "x", "accept": [1]}]}}, "must be a JSON pointer"),
        ({"expect": {"probes": [{"at": "/x"}]}}, "needs instances"),
    ],
)
def test_reports_problems(make_case: MakeCase, fields: dict[str, object], problem: str) -> None:
    assert any(problem in p for p in problems(make_case(**fields)))


def test_codegen_probes_take_accept_only(make_case: MakeCase) -> None:
    probes = [{"model": "A", "accept": [{}], "reject": [1]}]
    directory = make_case("gen-001-example", expect={"probes": probes})

    assert any("unknown keys reject" in p for p in problems(directory))


def test_diff_case_needs_both_documents(make_case: MakeCase) -> None:
    directory = make_case("dif-001-example", documents={"old/openapi.yaml": "x"})

    assert "missing new/openapi.yaml" in problems(directory)


def test_id_must_match_directory_and_kind(make_case: MakeCase) -> None:
    directory = make_case()
    data = json.loads((directory / "case.json").read_text())
    data["id"] = "res-002-other"
    (directory / "case.json").write_text(json.dumps(data))

    assert any("does not match the directory name" in p for p in problems(directory))


def test_load_cases_orders_by_id(make_case: MakeCase) -> None:
    make_case("res-002-b")
    make_case("dif-001-a")
    root = make_case("res-001-a").parent.parent

    assert [c.id for c in load_cases(root)] == ["dif-001-a", "res-001-a", "res-002-b"]
