"""Validate instances against schemas inside one OpenAPI document."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

from openapi_schema_validator import OAS30Validator, OAS31Validator, OAS32Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT4, DRAFT202012

from oasbench import pointer

ROOT = "urn:oasbench:document"
_SAFE = "/~"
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

    def __init__(
        self, document: Any, oas: str, *, base: str = ROOT, files: Mapping[str, Any] | None = None
    ) -> None:
        """``files`` maps the URI of each other file of a description to its contents; ``base`` is
        the URI of ``document`` itself, against which relative references resolve."""
        validator_class, specification = _VALIDATORS[oas[:3]]
        # OAS 3.0 Reference Objects ignore sibling keys, as JSON Schema draft 4 does; the 3.0
        # validator of openapi-schema-validator applies them, so they are dropped first.
        prepare = _without_ref_siblings if oas.startswith("3.0") else _same
        self.base = base
        self.document = prepare(document)
        self._documents = {base: self.document, **{uri: prepare(c) for uri, c in (files or {}).items()}}
        resources = [
            item
            for uri, contents in self._documents.items()
            for item in [(uri, contents), *_identified_schemas(contents)]
        ]
        self._registry: Registry[Any] = Registry().with_resources(
            (uri, Resource.from_contents(contents, default_specification=specification))
            for uri, contents in resources
        )
        self._class = validator_class
        self._validators: dict[tuple[str, str], Any] = {}

    def accepts(self, target: str, instance: Any) -> bool:
        """Whether the schema at ``target`` in the document accepts ``instance``.

        Validation starts where the pointer lands: a tool may have moved an inline schema behind a
        ``$ref``.
        """
        return self.accepts_at(self.base, pointer.locate(self.document, target), instance)

    def accepts_at(self, uri: str, at: str, instance: Any) -> bool:
        """Whether the schema at pointer ``at`` in the file ``uri`` accepts ``instance``."""
        validator = self._validators.get((uri, at))
        if validator is None:
            entry = _entry(self._documents[uri], at, uri)
            validator = self._class({"$ref": entry}, registry=self._registry)
            self._validators[(uri, at)] = validator
        return bool(validator.is_valid(instance))


def _entry(document: Any, target: str, base: str) -> str:
    """A URI for the schema at ``target``, relative to the nearest enclosing absolute ``$id``.

    Validation must start from that resource so relative references inside it use its base URI.
    The fragment is percent-encoded, because the registry percent-decodes it before splitting it.
    """
    tokens = pointer.parse(target)
    start, node = 0, document
    for depth, token in enumerate(tokens, 1):
        try:
            node = node[int(token)] if isinstance(node, list) else node[token]
        except (KeyError, IndexError, TypeError, ValueError):
            # The pointer passes through a $ref (bundled output); the registry follows it from the root.
            return f"{base}#{quote(target, safe=_SAFE)}"
        if isinstance(node, dict) and isinstance(node.get("$id"), str) and "://" in node["$id"]:
            base, start = node["$id"].rstrip("#"), depth
    rest = "".join("/" + t.replace("~", "~0").replace("/", "~1") for t in tokens[start:])
    return f"{base}#{quote(rest, safe=_SAFE)}"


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


def _same(node: Any) -> Any:
    return node
