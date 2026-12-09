"""Scorecards: verdicts per case and tool, as JSON and Markdown."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from oasbench.cases import KINDS, Case
from oasbench.judge import Outcome, Verdict
from oasbench.runner import Tool

SYMBOLS = {Outcome.PASS: "✅", Outcome.FAIL: "❌", Outcome.ERROR: "⚠️", Outcome.NOT_APPLICABLE: "N/A"}


@dataclass(frozen=True)
class Scorecard:
    date: str
    tools: Sequence[Tool]
    cases: Sequence[Case]
    verdicts: Mapping[str, Mapping[str, Verdict]]

    def tally(self, tool: str, kind: str | None = None) -> tuple[int, int]:
        """Passed and applicable cases for ``tool``, optionally of one kind."""
        outcomes = [self.verdicts[case.id][tool].outcome for case in self.cases if kind in (None, case.kind)]
        applicable = [o for o in outcomes if o is not Outcome.NOT_APPLICABLE]
        return sum(o is Outcome.PASS for o in applicable), len(applicable)

    def failed(self) -> bool:
        return any(
            v.outcome in (Outcome.FAIL, Outcome.ERROR) for row in self.verdicts.values() for v in row.values()
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "tools": [{"name": t.name, "label": t.label, "version": t.version} for t in self.tools],
            "results": [
                {
                    "case": case.id,
                    "kind": case.kind,
                    "status": case.status,
                    "verdicts": {
                        name: {"outcome": v.outcome.value, "reasons": list(v.reasons)}
                        for name, v in self.verdicts[case.id].items()
                    },
                }
                for case in self.cases
            ],
        }


def render_markdown(scorecard: Scorecard) -> str:
    tools = scorecard.tools
    kinds = [k for k in KINDS if any(c.kind == k for c in scorecard.cases)]
    lines = [
        f"# oasbench scorecard, {scorecard.date}",
        "",
        "✅ pass · ❌ fail · ⚠️ tool error · N/A the tool does not do this kind of work.",
        "",
        "## Summary (passed / applicable)",
        "",
        _row(["Tool", "Version", *kinds, "All"]),
        _row(["---"] * (len(kinds) + 3)),
    ]
    for tool in tools:
        cells = [_fraction(*scorecard.tally(tool.name, kind)) for kind in kinds]
        lines.append(
            _row([tool.label, f"`{tool.version}`", *cells, f"**{_fraction(*scorecard.tally(tool.name))}**"])
        )
    lines += [
        "",
        "## Results",
        "",
        _row(["Case", *(t.label for t in tools)]),
        _row(["---"] * (len(tools) + 1)),
    ]
    for case in scorecard.cases:
        lines.append(
            _row([f"`{case.id}`", *(SYMBOLS[scorecard.verdicts[case.id][t.name].outcome] for t in tools)])
        )
    details = [
        f"- `{case.id}` · **{tool.label}**: " + _escape("; ".join(verdict.reasons))
        for case in scorecard.cases
        for tool in tools
        if (verdict := scorecard.verdicts[case.id][tool.name]).outcome in (Outcome.FAIL, Outcome.ERROR)
    ]
    if details:
        lines += ["", "## Failure details", "", *details]
    return "\n".join(lines) + "\n"


def render_text(scorecard: Scorecard) -> str:
    width = max(len(t.name) for t in scorecard.tools)
    return "\n".join(
        f"{tool.name:<{width}}  "
        + "  ".join(f"{kind} {_fraction(*scorecard.tally(tool.name, kind))}" for kind in KINDS)
        for tool in scorecard.tools
    )


def _escape(text: str) -> str:
    """Keep tool messages literal: GitHub reads ``~`` (as in JSON Pointer ``~1``) as strikethrough."""
    return text.replace("~", "\\~")


def _fraction(passed: int, applicable: int) -> str:
    return f"{passed} / {applicable}" if applicable else "N/A"


def _row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(cells) + " |"
