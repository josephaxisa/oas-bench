from study.attribute import (
    boolean_bounds,
    empty_one_of,
    null_as_nullable,
    object_type_added,
    object_type_dropped,
)


def test_null_as_nullable_allows_null_again() -> None:
    document = {
        "a": {"type": "string", "nullable": True},
        "b": {"allOf": [{"$ref": "#/c"}], "nullable": True},
    }
    null_as_nullable(document)
    assert document["a"] == {"anyOf": [{"type": "null"}, {"type": "string"}]}
    assert document["b"] == {"anyOf": [{"type": "null"}, {"allOf": [{"$ref": "#/c"}]}]}


def test_boolean_bounds_become_numeric() -> None:
    schema = {
        "type": "number",
        "minimum": 0,
        "exclusiveMinimum": True,
        "maximum": 9,
        "exclusiveMaximum": False,
    }
    boolean_bounds(schema)
    assert schema == {"type": "number", "exclusiveMinimum": 0, "maximum": 9}


def test_object_type_dropped_and_added() -> None:
    dropped = {"properties": {"a": {}}}
    object_type_dropped(dropped)
    assert dropped == {"properties": {"a": {}}, "type": "object"}
    added = {"type": "object", "description": "any"}
    object_type_added(added)
    assert added == {"description": "any"}


def test_empty_one_of_members_are_removed() -> None:
    schema = {"allOf": [{"nullable": True, "oneOf": []}, {"type": "object"}]}
    empty_one_of(schema)
    assert schema == {"allOf": [{"type": "object"}]}
