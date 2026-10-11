from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

MakeCase = Callable[..., Path]

MINIMAL_SPEC = "openapi: 3.1.1\ninfo: {title: t, version: '1'}\npaths: {}\n"


@pytest.fixture
def make_case(tmp_path: Path) -> MakeCase:
    """Write a case directory and return it. Keyword arguments override case.json keys."""

    def make(
        case_id: str = "res-001-example", documents: dict[str, str] | None = None, **fields: Any
    ) -> Path:
        kind = {"res": "resolve", "gen": "codegen", "dif": "diff"}[case_id[:3]]
        directory = tmp_path / "cases" / kind / case_id
        default_docs = (
            {"old/openapi.yaml": MINIMAL_SPEC, "new/openapi.yaml": MINIMAL_SPEC}
            if kind == "diff"
            else {"spec/openapi.yaml": MINIMAL_SPEC}
        )
        for name, text in (documents or default_docs).items():
            (directory / name).parent.mkdir(parents=True, exist_ok=True)
            (directory / name).write_text(text, encoding="utf-8")
        expect: dict[str, Any] = (
            {"breaking": False}
            if kind == "diff"
            else {"probes": [{"at": "/components/schemas/A", "accept": [1]}]}
            if kind == "resolve"
            else {"probes": [{"model": "A", "accept": [{}]}]}
        )
        data = {
            "id": case_id,
            "title": "t",
            "rule": "r",
            "status": "normative",
            "oas": "3.1.1",
            "citations": [{"section": "Schema Object", "quote": "q"}],
            "expect": expect,
            **fields,
        }
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "case.json").write_text(json.dumps(data), encoding="utf-8")
        return directory

    return make
