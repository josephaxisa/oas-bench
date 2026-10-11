import pytest

from oas_conformance import pointer

DOC = {
    "paths": {"/a/b": {"post": {"requestBody": {"$ref": "#/components/requestBodies/R"}}}},
    "components": {"requestBodies": {"R": {"content": {"x": 1}}}, "t~n": [10, 20]},
}


def test_unescapes_tokens() -> None:
    assert pointer.parse("/paths/~1a~1b/~0x") == ["paths", "/a/b", "~x"]
    assert pointer.resolve(DOC, "/components/t~0n/1") == 20


def test_follows_internal_references() -> None:
    assert pointer.resolve(DOC, "/paths/~1a~1b/post/requestBody/content/x") == 1


@pytest.mark.parametrize("bad", ["/missing", "/components/t~0n/5"])
def test_missing_values_raise(bad: str) -> None:
    with pytest.raises(LookupError):
        pointer.resolve(DOC, bad)


def test_external_reference_is_not_followed() -> None:
    with pytest.raises(LookupError, match="cannot follow"):
        pointer.resolve({"a": {"$ref": "other.yaml#/x"}}, "/a/b")
