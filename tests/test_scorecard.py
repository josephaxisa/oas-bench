from __future__ import annotations

from pathlib import Path

from oas_conformance.cases import Case, Citation
from oas_conformance.judge import Outcome, Verdict
from oas_conformance.runner import Tool
from oas_conformance.scorecard import Scorecard, render_markdown, render_text


def scorecard() -> Scorecard:
    cases = [
        Case("res-001-a", "resolve", "t", "r", "normative", "3.1.1", (Citation("s", "q"),), Path(".")),
        Case(
            "dif-001-b", "diff", "t", "r", "derived", "3.1.1", (Citation("s", "q"),), Path("."), breaking=True
        ),
    ]
    tools = [Tool("x", "Tool X", "1.0", frozenset({"resolve"}), ("x",))]
    verdicts = {
        "res-001-a": {"x": Verdict(Outcome.FAIL, ("/a: rejects 1",))},
        "dif-001-b": {"x": Verdict(Outcome.NOT_APPLICABLE)},
    }
    return Scorecard("2026-10-11", tools, cases, verdicts)


def test_tally_counts_applicable_cases_only() -> None:
    assert scorecard().tally("x") == (0, 1)
    assert scorecard().tally("x", "diff") == (0, 0)
    assert scorecard().failed()


def test_markdown_has_summary_matrix_and_details() -> None:
    text = render_markdown(scorecard())

    assert "| Tool X | `1.0` | 0 / 1 | N/A | **0 / 1** |" in text
    assert "| `res-001-a` | ❌ |" in text
    assert "- `res-001-a` · **Tool X**: /a: rejects 1" in text


def test_text_summary() -> None:
    assert render_text(scorecard()) == "x  resolve 0 / 1  codegen N/A  diff N/A"


def test_json_round_trips_outcomes() -> None:
    data = scorecard().to_dict()

    assert data["results"][0]["verdicts"]["x"] == {"outcome": "fail", "reasons": ["/a: rejects 1"]}
