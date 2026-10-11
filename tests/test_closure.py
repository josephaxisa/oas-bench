from typing import Any

import pytest

from oasbench.validation import DocumentValidator
from study.closure import Description, closure, external, references, target_file


def test_references_skip_example_values_and_extensions() -> None:
    document = {
        "a": {"$ref": "x.yaml"},
        "example": {"$ref": "not-a-reference.yaml"},
        "x-tool": {"$ref": "nor-this.yaml"},
        "schema": {"examples": [{"$ref": "data.yaml"}]},
        "content": {"examples": {"one": {"$ref": "example.yaml"}}},
    }
    assert sorted(references(document)) == ["example.yaml", "x.yaml"]


@pytest.mark.parametrize(
    ("referrer", "ref", "expected"),
    [
        ("api/openapi.yaml", "#/components/schemas/A", "api/openapi.yaml"),
        ("api/openapi.yaml", "schemas/a.yaml", "api/schemas/a.yaml"),
        ("api/openapi.yaml", "./schemas/a.yaml#/A", "api/schemas/a.yaml"),
        ("api/paths/pets.yaml", "../schemas/my%20pet.yaml", "api/schemas/my pet.yaml"),
        ("openapi.yaml", "../outside.yaml", None),
        ("openapi.yaml", "/etc/a.yaml", None),
        ("openapi.yaml", "https://example.com/a.yaml", None),
    ],
)
def test_target_file(referrer: str, ref: str, expected: str | None) -> None:
    assert target_file(referrer, ref) == expected


def test_external_separates_files_and_remote_references() -> None:
    document = {"a": {"$ref": "b.yaml"}, "c": {"$ref": "https://x.test/s.json"}, "d": {"$ref": "#/a"}}
    assert external("openapi.yaml", document) == ({"b.yaml"}, {"https://x.test/s.json"})


def test_closure_follows_references_between_files() -> None:
    files = {
        "openapi.yaml": {"paths": {"/p": {"$ref": "paths/p.yaml"}}},
        "paths/p.yaml": {"get": {"schema": {"$ref": "../schemas/s.yaml"}}},
        "schemas/s.yaml": {"type": "object", "properties": {"me": {"$ref": "s.yaml"}}},
    }
    loaded, remote = closure("openapi.yaml", lambda paths: {path: files[path] for path in paths})
    assert set(loaded) == set(files)
    assert remote == set()


def _description(files: dict[str, Any], oas: str = "3.0.3") -> Description:
    return Description("openapi.yaml", files, oas)


MULTI = {
    "openapi.yaml": {
        "openapi": "3.0.3",
        "paths": {
            "/pets": {
                "get": {
                    "responses": {
                        "200": {"$ref": "#/components/responses/Pets"},
                        "default": {"$ref": "#/components/responses/Pets"},
                    }
                }
            }
        },
        "components": {
            "responses": {
                "Pets": {
                    "description": "pets",
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "schemas/pet.yaml#/Pet"},
                            "example": {"name": "Rex"},
                        }
                    },
                }
            }
        },
    },
    "schemas/pet.yaml": {
        "Pet": {
            "type": "object",
            "required": ["name"],
            "properties": {"name": {"type": "string", "example": "Rex"}, "next": {"$ref": "#/Pet"}},
        }
    },
}


def test_walk_follows_files_and_counts_each_example_once() -> None:
    walk = _description(MULTI).walk()
    examples = [(e.logical, e.file, e.at, e.instance) for e in walk.examples]
    assert examples == [
        (
            "/components/responses/Pets/content/application~1json/schema",
            "schemas/pet.yaml",
            "/Pet",
            {"name": "Rex"},
        ),
        (
            "/components/responses/Pets/content/application~1json/schema/properties/name",
            "schemas/pet.yaml",
            "/Pet/properties/name",
            "Rex",
        ),
    ]
    assert [(file, at) for file, at, _ in walk.schemas] == [
        ("schemas/pet.yaml", "/Pet"),
        ("schemas/pet.yaml", "/Pet/properties/name"),
    ]
    assert walk.unresolved == 0


def test_walk_keeps_a_31_schema_with_ref_siblings_in_place() -> None:
    files = {
        "openapi.yaml": {
            "components": {
                "schemas": {
                    "A": {"$ref": "#/components/schemas/B", "description": "x", "example": 1},
                    "B": {"type": "integer"},
                }
            }
        }
    }
    walk = _description(files, "3.1.0").walk()
    assert [(e.logical, e.at) for e in walk.examples] == [("/components/schemas/A", "/components/schemas/A")]


def test_walk_follows_percent_encoded_fragments_and_counts_unresolved() -> None:
    files = {
        "openapi.yaml": {
            "paths": {
                "/a/{id}": {"get": {"parameters": [{"schema": {"type": "string"}, "example": "x"}]}},
                "/b": {
                    "get": {"parameters": [{"$ref": "#/paths/~1a~1%7Bid%7D/get/parameters/0"}]},
                    "put": {"parameters": [{"$ref": "missing.yaml"}]},
                },
            }
        }
    }
    walk = _description(files).walk()
    assert [e.logical for e in walk.examples] == ["/paths/~1a~1{id}/get/parameters/0/schema"]
    assert walk.unresolved == 1


def test_reference_validates_across_files() -> None:
    files = {f"file:///repo/{path}": contents for path, contents in MULTI.items() if path != "openapi.yaml"}
    validator = DocumentValidator(
        MULTI["openapi.yaml"], "3.0.3", base="file:///repo/openapi.yaml", files=files
    )
    assert validator.accepts_at(
        "file:///repo/schemas/pet.yaml", "/Pet", {"name": "Rex", "next": {"name": "Ace"}}
    )
    assert not validator.accepts_at("file:///repo/schemas/pet.yaml", "/Pet", {"next": {"name": "Ace"}})
    assert validator.accepts(
        "/paths/~1pets/get/responses/200/content/application~1json/schema", {"name": "R"}
    )


def test_reference_percent_encodes_the_entry_pointer() -> None:
    document = {"components": {"schemas": {"100%": {"type": "integer"}}}}
    validator = DocumentValidator(document, "3.1.0")
    assert validator.accepts("/components/schemas/100%", 1)
    assert not validator.accepts("/components/schemas/100%", "one")


def test_resolve_follows_references_across_files() -> None:
    description = _description(MULTI)
    assert description.resolve(
        "/paths/~1pets/get/responses/200/content/application~1json/schema/required"
    ) == ["name"]
    with pytest.raises(LookupError):
        description.resolve("/paths/~1pets/get/responses/404")
