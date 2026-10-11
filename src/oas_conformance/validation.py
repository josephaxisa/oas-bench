"""Validate instances against schemas inside one OpenAPI document."""

from __future__ import annotations

from typing import Any

from openapi_schema_validator import OAS30Validator, OAS31Validator, OAS32Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT4, DRAFT202012

from oas_conformance import pointer

ROOT = "urn:oas-conformance:document"
_VALIDATORS = {
    "3.0": (OAS30Validator, DRAFT4),
    "3.1": (OAS31Validator, DRAFT202012),
    "3.2": (OAS32Validator, DRAFT202012),
}


class DocumentValidator:
    """Validates instances against the schema at a JSON pointer, following references in the document.

    Raises ``referencing.exceptions.Unresolvable`` for a reference that leaves the document and
    ``LookupError`` for a pointer that is not in it.
    """

    def __init__(self, document: Any, oas: str) -> None:
        validator_class, specification = _VALIDATORS[oas[:3]]
        if oas.startswith("3.0"):
            # OAS 3.0 Reference Objects ignore sibling keys, as JSON Schema draft 4 does; the 3.0
            # validator of openapi-schema-validator applies them, so they are dropped first.
            document = _without_ref_siblings(document)
        self.document = document
        resources = [(ROOT, document), *_identified_schemas(document)]
        self._registry: Registry[Any] = Registry().with_resources(
            (uri, Resource.from_contents(contents, default_specification=specification))
            for uri, contents in resources
        )
        self._class = validator_class
        self._validators: dict[str, Any] = {}

    def accepts(self, target: str, instance: Any) -> bool:
        validator = self._validators.get(target)
        if validator is None:
            # Start where the pointer lands: a tool may have moved an inline schema behind a $ref.
            location = pointer.locate(self.document, target)
            validator = self._class({"$ref": _entry(self.document, location)}, registry=self._registry)
            self._validators[target] = validator
        return bool(validator.is_valid(instance))


def _entry(document: Any, target: str) -> str:
    """A URI for the schema at ``target``, relative to the nearest enclosing absolute ``$id``.

    Validation must start from that resource so relative references inside it use its base URI.
    """
    tokens = pointer.parse(target)
    base, start, node = ROOT, 0, document
    for depth, token in enumerate(tokens, 1):
        try:
            node = node[int(token)] if isinstance(node, list) else node[token]
        except (KeyError, IndexError, TypeError, ValueError):
            # The pointer passes through a $ref (bundled output); the registry follows it from the root.
            return f"{ROOT}#{target}"
        if isinstance(node, dict) and isinstance(node.get("$id"), str) and "://" in node["$id"]:
            base, start = node["$id"].rstrip("#"), depth
    rest = "".join("/" + t.replace("~", "~0").replace("/", "~1") for t in tokens[start:])
    return f"{base}#{rest}"


def _identified_schemas(node: Any) -> list[tuple[str, Any]]:
    """Schemas with an absolute ``$id``, so references to them resolve without a document base."""
    found: list[tuple[str, Any]] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            if isinstance(current.get("$id"), str) and "://" in current["$id"]:
                found.append((current["$id"].rstrip("#"), current))
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    return found


def _without_ref_siblings(node: Any) -> Any:
    if isinstance(node, dict):
        if isinstance(node.get("$ref"), str):
            return {"$ref": node["$ref"]}
        return {key: _without_ref_siblings(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_without_ref_siblings(item) for item in node]
    return node
