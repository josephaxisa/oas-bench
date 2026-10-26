import importlib.util
import sys
from pathlib import Path
from typing import Any

from oasbench import pointer
from study.differential import internal
from study.providers import changes

_SPEC = importlib.util.spec_from_file_location(
    "rescore", Path(__file__).parent.parent / "scripts" / "rescore.py"
)
assert _SPEC and _SPEC.loader
rescore = importlib.util.module_from_spec(_SPEC)
sys.modules["rescore"] = rescore
_SPEC.loader.exec_module(rescore)


def _changes(document: Any, output: Any, oas: str) -> dict[str, dict[str, int]]:
    return changes(document, output, oas, lambda at: internal(document, pointer.resolve(document, at)))


def test_changes_counts_each_generator_change_in_3_1() -> None:
    document = {
        "components": {
            "schemas": {
                "A": {"type": "object", "properties": {"n": {"type": ["string", "null"]}}},
                "B": {"type": "number", "exclusiveMinimum": 0},
                "C": {"oneOf": [{"required": ["a"]}, {"required": ["b"]}]},
                "D": {"description": "anything"},
            }
        }
    }
    output = {
        "components": {
            "schemas": {
                "A": {"properties": {"n": {"type": "string", "nullable": True}}},
                "B": {"type": "number", "minimum": 0, "exclusiveMinimum": True},
                "C": {"oneOf": []},
                "D": {"type": "object", "description": "anything"},
            }
        }
    }
    found = _changes(document, output, "3.1.0")
    assert found["G1"] == {"of": 1, "changed": 1}
    assert found["G2"] == {"of": 1, "changed": 1}
    assert found["G6"] == {"of": 1, "changed": 1}
    assert found["G8"] == {"of": 1, "changed": 1}
    assert found["G7"]["changed"] == 1  # D; the oneOf branches of C have no type either


def test_changes_follow_a_schema_moved_into_a_component() -> None:
    document = {
        "paths": {
            "/a": {
                "get": {
                    "responses": {
                        "200": {
                            "content": {"application/json": {"schema": {"type": "object", "properties": {}}}}
                        }
                    }
                }
            }
        }
    }
    output = {
        "paths": {
            "/a": {
                "get": {
                    "responses": {
                        "200": {
                            "content": {
                                "application/json": {"schema": {"$ref": "#/components/schemas/inline"}}
                            }
                        }
                    }
                }
            }
        },
        "components": {"schemas": {"inline": {"properties": {}}}},
    }
    assert _changes(document, output, "3.1.0")["G1"] == {"of": 1, "changed": 1}
    assert _changes(document, output, "3.0.3")["G1"] == {"of": 0, "changed": 0}


def test_rescore_compares_outcomes_per_case() -> None:
    def card(**outcomes: str) -> dict[str, Any]:
        return {
            "results": [
                {"case": case, "kind": "diff", "verdicts": {"t": {"outcome": o}, "u": {"outcome": "n/a"}}}
                for case, o in outcomes.items()
            ]
        }

    before, after = card(a="pass", b="fail"), card(a="pass", b="pass", c="fail")
    assert rescore.scores(after, "t") == {"diff": [2, 3]}
    assert rescore.scores(after, "u") == {}
    assert rescore.changed(before, after, "t") == [
        {"case": "b", "from": "fail", "to": "pass"},
        {"case": "c", "from": "absent", "to": "fail"},
    ]


def test_rescore_orders_versions() -> None:
    assert rescore.newer("1.34.1", "1.33.0")
    assert not rescore.newer("26.7.19.0", "26.7.19.0")
    assert rescore.newer("10.0.0", "9.1.0")
