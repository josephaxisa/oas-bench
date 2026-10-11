"""A description spread over files: its references, closure and the examples reachable from its root.

Files are named by their path inside the repository. A reference is followed only to a file of
the closure, so nothing outside the pinned repository is read.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote

from oasbench import pointer
from study.document import _LIST, _MAP, _ONE, escape

MAX_EXAMPLES = 200
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def references(document: Any) -> Iterator[str]:
    """Every ``$ref`` string, except inside ``example`` values, schema ``examples`` arrays and ``x-`` keys."""
    stack = [document]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            if isinstance(node.get("$ref"), str):
                yield node["$ref"]
            for key, value in node.items():
                if (
                    key == "example"
                    or key.startswith("x-")
                    or (key == "examples" and isinstance(value, list))
                ):
                    continue
                stack.append(value)


def is_remote(ref: str) -> bool:
    """A reference with a URI scheme (``https:``, ``urn:``...), which leaves the repository."""
    return bool(_SCHEME.match(ref)) and not re.match(r"^[A-Za-z]:[\\/]", ref)


def target_file(referrer: str, ref: str) -> str | None:
    """The repository path ``ref`` names from the file ``referrer``; None if it leaves the repository.

    A reference with an empty file part names ``referrer`` itself.
    """
    part = ref.split("#", 1)[0]
    if not part:
        return referrer
    if is_remote(part):
        return None
    part = unquote(part)
    if part.startswith("/"):
        return None
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(referrer), part))
    return None if joined == ".." or joined.startswith("../") else joined


def external(referrer: str, document: Any) -> tuple[set[str], set[str]]:
    """(files referenced from ``document``, remote references in it); files exclude ``referrer``."""
    files, remote = set(), set()
    for ref in references(document):
        part = ref.split("#", 1)[0]
        if not part:
            continue
        if is_remote(part):
            remote.add(ref)
            continue
        named = target_file(referrer, ref)
        if named is None:
            remote.add(ref)  # an absolute path or one outside the repository
        elif named != referrer:
            files.add(named)
    return files, remote


def closure(root: str, load: Callable[[list[str]], dict[str, Any]]) -> tuple[dict[str, Any], set[str]]:
    """Every file reachable from ``root`` by reference, loaded, and the remote references met.

    ``load`` loads a batch of files (one batch per level of references) and raises for a file that
    is missing or does not parse; the caller decides what that means.
    """
    files: dict[str, Any] = {}
    remote: set[str] = set()
    level = [root]
    while level:
        files.update(load(level))
        found: set[str] = set()
        for path in level:
            named, outside = external(path, files[path])
            found |= named
            remote |= outside
        level = sorted(found - files.keys())
    return files, remote


@dataclass(frozen=True)
class Example:
    logical: str  # the pointer from the root as if every reference were replaced by its target
    file: str  # where the schema the example belongs to is
    at: str  # the schema's pointer in that file
    instance: Any


@dataclass
class Walk:
    examples: list[Example] = field(default_factory=list)
    schemas: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)  # (file, pointer, schema)
    unresolved: int = 0  # references the walk could not follow


class Description:
    """The root file and its closure, as parsed documents keyed by repository path."""

    def __init__(self, root: str, files: dict[str, Any], oas: str) -> None:
        self.root, self.files, self.oas = root, files, oas

    def follow(self, file: str, ref: str) -> tuple[str, str] | None:
        named = target_file(file, ref)
        fragment = ref.split("#", 1)[1] if "#" in ref else ""
        if named is None or named not in self.files or (fragment and not fragment.startswith("/")):
            return None
        fragment = unquote(fragment)
        try:
            pointer.resolve(self.files[named], fragment)
        except (LookupError, ValueError, TypeError):
            return None
        return named, fragment

    def node(self, file: str, at: str) -> Any:
        return pointer.resolve(self.files[file], at)

    def resolve(self, logical: str) -> Any:
        """The value at a logical pointer from the root, following references on the way and at the end."""
        file, node = self.root, self.files[self.root]
        tokens = pointer.parse(logical)
        for index in range(len(tokens) + 1):
            hops = 0
            while isinstance(node, dict) and isinstance(node.get("$ref"), str):
                followed = self.follow(file, node["$ref"])
                if followed is None or hops > 64:
                    raise LookupError(f"cannot follow {node['$ref']!r}")
                file, node = followed[0], self.node(*followed)
                hops += 1
            if index == len(tokens):
                return node
            token = tokens[index]
            if isinstance(node, dict) and token in node:
                node = node[token]
            elif isinstance(node, list) and token.isdigit() and int(token) < len(node):
                node = node[int(token)]
            else:
                raise LookupError(f"no {token!r} at {logical!r}")
        raise AssertionError("unreachable")

    def walk(self) -> Walk:
        """Examples and Schema Objects reachable from the root, each object entered once.

        ``components`` is walked before ``paths``, so a shared object is named by its component
        pointer, as in the single-file study. An object reached again, through another reference or
        a cycle, is not walked again, so each example is counted once.
        """
        result = Walk()
        entered: set[tuple[str, str]] = set()
        root = self.files[self.root]
        keys = sorted(root, key=lambda key: key != "components") if isinstance(root, dict) else []
        # (logical pointer, file, pointer in that file, node, whether the node is a Schema Object)
        stack: list[tuple[str, str, str, Any, bool]] = [
            (f"/{escape(key)}", self.root, f"/{escape(key)}", root[key], False) for key in reversed(keys)
        ]
        while stack:
            logical, file, at, node, is_schema = stack.pop()
            node, file, at = self._through_references(node, file, at, is_schema, result)
            if isinstance(node, list):
                stack.extend(
                    (f"{logical}/{i}", file, f"{at}/{i}", item, is_schema)
                    for i, item in reversed(list(enumerate(node)))
                )
                continue
            if not isinstance(node, dict) or (file, at) in entered:
                continue
            entered.add((file, at))
            children: list[tuple[str, str, str, Any, bool]] = []
            if is_schema:
                result.schemas.append((file, at, node))
                if "example" in node:
                    result.examples.append(Example(logical, file, at, node["example"]))
                if isinstance(node.get("examples"), list):
                    result.examples.extend(Example(logical, file, at, item) for item in node["examples"])
                for key, value in node.items():
                    child, child_at = f"{logical}/{escape(key)}", f"{at}/{escape(key)}"
                    if key in _ONE:
                        children.append((child, file, child_at, value, True))
                    elif key in _LIST and isinstance(value, list):
                        children.extend(
                            (f"{child}/{i}", file, f"{child_at}/{i}", item, True)
                            for i, item in enumerate(value)
                        )
                    elif key in _MAP and isinstance(value, dict):
                        children.extend(
                            (f"{child}/{escape(k)}", file, f"{child_at}/{escape(k)}", v, True)
                            for k, v in value.items()
                        )
            else:
                if isinstance(node.get("schema"), dict):
                    target = self._schema_location(file, at, node["schema"])
                    if target is not None:
                        if "example" in node:
                            result.examples.append(Example(f"{logical}/schema", *target, node["example"]))
                        named = node.get("examples")
                        for example in named.values() if isinstance(named, dict) else ():
                            value = self._example_value(file, example)
                            if value is not _MISSING:
                                result.examples.append(Example(f"{logical}/schema", *target, value))
                for key, value in node.items():
                    if key in ("example", "examples") or key.startswith("x-"):
                        continue
                    is_child_schema = key == "schema" or logical == "/components/schemas"
                    children.append(
                        (f"{logical}/{escape(key)}", file, f"{at}/{escape(key)}", value, is_child_schema)
                    )
            stack.extend(reversed(children))
        result.examples = result.examples[:MAX_EXAMPLES]
        return result

    def _through_references(
        self, node: Any, file: str, at: str, is_schema: bool, result: Walk
    ) -> tuple[Any, str, str]:
        """Follow ``$ref`` until a node without one; in 3.1 a Schema Object keeps sibling keywords.

        A 3.1 schema with ``$ref`` and other keywords is taken as it is (its own examples are
        collected; the referenced schema is reached through its own pointer).
        """
        hops = 0
        while isinstance(node, dict) and isinstance(node.get("$ref"), str):
            if is_schema and self.oas.startswith("3.1") and len(node) > 1:
                return node, file, at
            followed = self.follow(file, node["$ref"])
            if followed is None or hops > 64:
                result.unresolved += 1
                return None, file, at
            file, at = followed
            node = self.node(file, at)
            hops += 1
        return node, file, at

    def _schema_location(self, file: str, at: str, schema: Any) -> tuple[str, str] | None:
        """Where the Schema Object under ``schema`` is once references are followed."""
        location = (file, f"{at}/schema")
        hops = 0
        while isinstance(schema, dict) and isinstance(schema.get("$ref"), str):
            if self.oas.startswith("3.1") and len(schema) > 1:
                break
            followed = self.follow(location[0], schema["$ref"])
            if followed is None or hops > 64:
                return None
            location = followed
            schema = self.node(*location)
            hops += 1
        return location if isinstance(schema, dict) else None

    def _example_value(self, file: str, example: Any) -> Any:
        hops = 0
        while isinstance(example, dict) and isinstance(example.get("$ref"), str) and hops <= 64:
            followed = self.follow(file, example["$ref"])
            if followed is None:
                return _MISSING
            file, at = followed
            example = self.node(file, at)
            hops += 1
        return example["value"] if isinstance(example, dict) and "value" in example else _MISSING


_MISSING = object()
