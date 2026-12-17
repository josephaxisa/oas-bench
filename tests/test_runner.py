from __future__ import annotations

import json
import sys
from pathlib import Path

from oasbench.cases import load_case
from oasbench.judge import Outcome
from oasbench.runner import Tool, invoke, load_tools, request, run
from tests.conftest import MakeCase


def tool(script: str, kinds: tuple[str, ...] = ("diff",)) -> Tool:
    return Tool("t", "T", "1", frozenset(kinds), (sys.executable, "-c", script))


def test_load_tools_fills_placeholders(tmp_path: Path) -> None:
    entry = {
        "name": "a",
        "label": "A",
        "version": "1",
        "kinds": ["diff"],
        "command": ["{python}", "{tools}/x"],
    }
    (tmp_path / "tools.json").write_text(json.dumps({"tools": [entry]}))

    [loaded] = load_tools(tmp_path / "tools.json", tmp_path / "t")

    assert loaded.command == (sys.executable, f"{(tmp_path / 't').resolve()}/x")
    assert loaded.kinds == {"diff"}


def test_request_lists_codegen_instances(make_case: MakeCase) -> None:
    case = load_case(make_case("gen-001-example"))

    body = request(case)

    assert body["kind"] == "codegen"
    assert body["probes"] == [{"model": "A", "instances": [{}]}]
    assert Path(body["entry"]).is_absolute()


def test_diff_requests_ask_for_change_ids_only_when_the_case_names_one(make_case: MakeCase) -> None:
    named = [{"id": "x-removed", "claim": "paths.*.*:remove"}]
    claim_only = [{"claim": "paths.*.*:remove"}]

    def body(case_id: str, changes: list[dict[str, str]]) -> dict[str, object]:
        return request(load_case(make_case(case_id, expect={"breaking": True, "changes": changes})))

    assert "changes" not in body("dif-001-none", [])
    assert "changes" not in body("dif-002-claim-only", claim_only)
    assert body("dif-003-named", named)["changes"] is True


def test_invoke_reads_the_last_json_line() -> None:
    script = "import sys, json; json.load(sys.stdin); print('log'); print(json.dumps({'breaking': True}))"

    assert invoke(tool(script), {"kind": "diff"}) == {"breaking": True}


def test_invoke_reports_stderr_when_there_is_no_json() -> None:
    assert invoke(tool("import sys; sys.exit('broken')"), {}) == {"error": "broken"}


def test_invoke_times_out() -> None:
    assert invoke(tool("import time; time.sleep(5)"), {}, timeout=0.2) == {"error": "timed out after 0.2 s"}


def test_run_scores_unsupported_kinds_as_not_applicable(make_case: MakeCase) -> None:
    diff = load_case(make_case("dif-001-example", expect={"breaking": True}))
    resolve = load_case(make_case("res-001-example"))
    adapter = tool("import json; print(json.dumps({'breaking': True}))")

    verdicts = run([diff, resolve], [adapter], jobs=2)

    assert verdicts[diff.id]["t"].outcome is Outcome.PASS
    assert verdicts[resolve.id]["t"].outcome is Outcome.NOT_APPLICABLE


def test_serve_strips_local_checkout_prefix_from_case_paths(monkeypatch: object, capsys: object) -> None:
    import io

    from oasbench.adapters import serve

    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))  # type: ignore[attr-defined]

    def fail(_request: dict[str, object]) -> dict[str, object]:
        raise RuntimeError(
            'Cannot resolve "file:///tmp/work/oas-bench/cases/resolve/res-008/spec/openapi.yaml#/A"'
        )

    serve(fail)
    out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert out == {"error": 'RuntimeError: Cannot resolve "cases/resolve/res-008/spec/openapi.yaml#/A"'}
