"""Walk an OpenAPI document: its schemas, the examples attached to them, and constructs to count."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from typing import Any

import yaml

from oas_conformance.pointer import resolve as resolve_pointer

# Keywords whose value is one schema, a list of schemas, or a map of names to schemas.
_ONE = {
    "items",
    "additionalProperties",
    "not",
    "if",
    "then",
    "else",
    "contains",
    "propertyNames",
    "unevaluatedItems",
    "unevaluatedProperties",
    "contentSchema",
}
_LIST = {"allOf", "anyOf", "oneOf", "prefixItems"}
_MAP = {"properties", "patternProperties", "$defs", "definitions", "dependentSchemas"}
# Keywords that change what a schema accepts. A $ref with one of these as a sibling means
# something different in 3.0 (ignored) and 3.1 (applied).
CONSTRAINTS = {
    "type",
    "required",
    "properties",
    "items",
    "enum",
    "const",
    "nullable",
    "format",
    "pattern",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "additionalProperties",
    "allOf",
    "anyOf",
    "oneOf",
    "not",
}
MAX_EXAMPLES = 200


class _Loader(yaml.CSafeLoader):
    """YAML as JSON tools see it: timestamps stay strings."""


_Loader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.CSafeLoader.yaml_implicit_resolvers.items()
}


def load(path: str) -> Any:
    """The document as JSON would hold it: YAML keys such as 200 or yes become strings.

    PyYAML follows YAML 1.1 and rejects some files JavaScript tools read, such as a tab inside a
    block scalar; those are read again with ruamel.yaml (YAML 1.2).
    """
    with open(path, "rb") as handle:
        try:
            document = yaml.load(handle, Loader=_Loader)
        except yaml.YAMLError:
            from ruamel.yaml import YAML

            handle.seek(0)
            document = YAML(typ="safe", pure=True).load(handle)
    return json.loads(json.dumps(document, default=str))


def escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def schemas(document: Any) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every Schema Object reachable in place (not through $ref), with its JSON pointer."""
    stack: list[tuple[str, Any, bool]] = [("", document, False)]
    while stack:
        path, node, is_schema = stack.pop()
        if isinstance(node, list):
            stack.extend((f"{path}/{i}", item, False) for i, item in enumerate(node))
            continue
        if not isinstance(node, dict):
            continue
        if is_schema:
            yield path, node
            for key, value in node.items():
                child = f"{path}/{escape(key)}"
                if key in _ONE:
                    stack.append((child, value, True))
                elif key in _LIST and isinstance(value, list):
                    stack.extend((f"{child}/{i}", item, True) for i, item in enumerate(value))
                elif key in _MAP and isinstance(value, dict):
                    stack.extend((f"{child}/{escape(k)}", v, True) for k, v in value.items())
            continue
        for key, value in node.items():
            if key in ("example", "examples"):
                continue
            child = f"{path}/{escape(key)}"
            if key == "schema" or path == "/components/schemas":
                stack.append((child, value, True))
            else:
                stack.append((child, value, False))


def examples(document: Any) -> list[tuple[str, Any]]:
    """(schema pointer, instance) for each example attached to a schema, media type or parameter.

    At most MAX_EXAMPLES per document, in document order.
    """
    found: list[tuple[str, Any]] = []
    for path, schema in schemas(document):
        if "example" in schema:
            found.append((path, schema["example"]))
        if isinstance(schema.get("examples"), list):
            found.extend((path, item) for item in schema["examples"])
    stack: list[tuple[str, Any]] = [("", document)]
    while stack:
        path, node = stack.pop()
        if isinstance(node, list):
            stack.extend((f"{path}/{i}", item) for i, item in enumerate(node))
        elif isinstance(node, dict):
            if isinstance(node.get("schema"), dict):
                target = f"{path}/schema"
                if "example" in node:
                    found.append((target, node["example"]))
                named = node.get("examples")
                for example in named.values() if isinstance(named, dict) else ():
                    value = _example_value(document, example)
                    if value is not _MISSING:
                        found.append((target, value))
            stack.extend(
                (f"{path}/{escape(k)}", v)
                for k, v in node.items()
                if k not in ("schema", "example", "examples")
                and not (path == "/components" and k == "schemas")
            )
    return found[:MAX_EXAMPLES]


_MISSING = object()


def _example_value(document: Any, example: Any) -> Any:
    """The value of an Example Object, following an internal $ref."""
    if isinstance(example, dict) and isinstance(example.get("$ref"), str) and example["$ref"].startswith("#"):
        try:
            example = resolve_pointer(document, example["$ref"][1:])
        except LookupError:
            return _MISSING
    return example["value"] if isinstance(example, dict) and "value" in example else _MISSING


def constructs(document: Any) -> Counter[str]:
    """How many times each construct the cases test appears in the document."""
    counts: Counter[str] = Counter()
    graph: dict[str, set[str]] = {}
    all_schemas = list(schemas(document))
    for path, schema in all_schemas:
        ref = schema.get("$ref")
        if isinstance(ref, str):
            counts["ref"] += 1
            if not ref.startswith("#"):
                counts["external_ref"] += 1
            if CONSTRAINTS & set(schema):
                counts["ref_with_constraint_siblings"] += 1
        counts["id"] += "$id" in schema
        counts["const"] += "const" in schema
        counts["nullable"] += schema.get("nullable") is True
        counts["type_array"] += isinstance(schema.get("type"), list)
        counts["type_array_with_null"] += isinstance(schema.get("type"), list) and "null" in schema["type"]
        counts["prefix_items"] += "prefixItems" in schema
        counts["discriminator"] += "discriminator" in schema
        counts["oneof"] += isinstance(schema.get("oneOf"), list)
        counts["oneof_tagged_by_const"] += _tagged_by_const(document, schema.get("oneOf"))
        if path.startswith("/components/schemas/"):
            name = path.split("/")[3]
            graph.setdefault(name, set()).update(_refs_to_components(schema))
    counts["recursive_schema"] = sum(1 for name in graph if _reaches(graph, name, name))
    counts["schemas"] = len(all_schemas)
    return counts


def _tagged_by_const(document: Any, branches: Any) -> bool:
    """True if every oneOf branch has a property with a const value under the same name."""
    if not isinstance(branches, list) or len(branches) < 2:
        return False
    names: set[str] | None = None
    for branch in branches:
        if (
            isinstance(branch, dict)
            and isinstance(branch.get("$ref"), str)
            and branch["$ref"].startswith("#")
        ):
            try:
                branch = resolve_pointer(document, branch["$ref"][1:])
            except LookupError:
                return False
        properties = branch.get("properties") if isinstance(branch, dict) else None
        if not isinstance(properties, dict):
            return False
        tagged = {k for k, v in properties.items() if isinstance(v, dict) and "const" in v}
        names = tagged if names is None else names & tagged
        if not names:
            return False
    return True


def _refs_to_components(schema: dict[str, Any]) -> set[str]:
    prefix = "#/components/schemas/"
    refs, stack = set(), [schema]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith(prefix):
                refs.add(ref[len(prefix) :].split("/")[0])
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return refs


def _reaches(graph: dict[str, set[str]], start: str, goal: str) -> bool:
    seen, stack = set(), list(graph.get(start, ()))
    while stack:
        name = stack.pop()
        if name == goal:
            return True
        if name not in seen:
            seen.add(name)
            stack.extend(graph.get(name, ()))
    return False
