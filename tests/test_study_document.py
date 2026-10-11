from __future__ import annotations

from pathlib import Path
from typing import Any

from oasbench.pointer import resolve
from study.document import constructs, examples, load

DOCUMENT = {
    "openapi": "3.1.1",
    "paths": {
        "/pets": {
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/Pet"},
                            "example": {"name": "Rex"},
                            "examples": {
                                "a": {"value": {"name": "A"}},
                                "b": {"$ref": "#/components/examples/B"},
                            },
                        }
                    }
                }
            }
        }
    },
    "components": {
        "examples": {"B": {"value": {"name": "B"}}},
        "schemas": {
            "Pet": {
                "type": "object",
                "example": {"name": "Tom"},
                "properties": {
                    "name": {"type": ["string", "null"], "examples": ["x"]},
                    "schema": {"type": "object", "example": {"not": "a media type"}},
                    "kind": {"$ref": "#/components/schemas/Kind", "required": ["x"]},
                },
            },
            "Kind": {"const": "cat"},
            "Node": {"properties": {"next": {"$ref": "#/components/schemas/Node"}}},
            "Cat": {"properties": {"kind": {"const": "cat"}}},
            "Dog": {"properties": {"kind": {"const": "dog"}}},
            "Animal": {"oneOf": [{"$ref": "#/components/schemas/Cat"}, {"$ref": "#/components/schemas/Dog"}]},
        },
    },
}
BODY = "/paths/~1pets/post/requestBody/content/application~1json/schema"


def test_examples_cover_schemas_media_types_and_named_examples() -> None:
    found = sorted((target, str(instance)) for target, instance in examples(DOCUMENT))

    assert found == sorted(
        [
            ("/components/schemas/Pet", "{'name': 'Tom'}"),
            ("/components/schemas/Pet/properties/name", "x"),
            ("/components/schemas/Pet/properties/schema", "{'not': 'a media type'}"),
            (BODY, "{'name': 'Rex'}"),
            (BODY, "{'name': 'A'}"),
            (BODY, "{'name': 'B'}"),
        ]
    )


def test_constructs_counts_what_the_cases_test() -> None:
    counts = constructs(DOCUMENT)

    assert counts["ref_with_constraint_siblings"] == 1
    assert counts["type_array_with_null"] == 1
    assert counts["const"] == 3
    assert counts["oneof_tagged_by_const"] == 1
    assert counts["recursive_schema"] == 1


def test_load_keeps_yaml_scalars_as_json_sees_them(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("responses:\n  200: {description: ok}\ncreated: 2020-01-02\non: yes\n")

    assert load(str(tmp_path / "a.yaml")) == {
        "responses": {"200": {"description": "ok"}},
        "created": "2020-01-02",
        "true": True,
    }


def test_translate_matches_parameters_by_name_and_location() -> None:
    from study.differential import translate

    original = {
        "paths": {"/a": {"get": {"parameters": [{"name": "x", "in": "query"}, {"name": "y", "in": "query"}]}}}
    }
    reordered = {
        "paths": {"/a": {"get": {"parameters": [{"name": "y", "in": "query"}, {"name": "x", "in": "query"}]}}}
    }

    def lookup(at: str) -> Any:
        return resolve(original, at)

    assert (
        translate(lookup, reordered, "/paths/~1a/get/parameters/0/schema")
        == "/paths/~1a/get/parameters/1/schema"
    )
    assert translate(lookup, original, "/components/schemas/A") == "/components/schemas/A"


def test_translate_follows_internal_references_in_the_output() -> None:
    from study.differential import translate

    original = {"paths": {"/a": {"get": {"parameters": [{"name": "x", "in": "query"}]}}}}
    bundled = {
        "paths": {
            "/a": {
                "get": {"parameters": [{"name": "w", "in": "query"}, {"$ref": "#/components/parameters/X"}]}
            }
        },
        "components": {"parameters": {"X": {"name": "x", "in": "query"}}},
    }
    assert (
        translate(lambda at: resolve(original, at), bundled, "/paths/~1a/get/parameters/0/schema")
        == "/paths/~1a/get/parameters/1/schema"
    )
