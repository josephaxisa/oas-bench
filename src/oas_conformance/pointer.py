"""JSON pointers (RFC 6901) into OpenAPI documents."""

from __future__ import annotations

from typing import Any


def parse(pointer: str) -> list[str]:
    if not pointer:
        return []
    if not pointer.startswith("/"):
        raise ValueError(f"not a JSON pointer: {pointer!r}")
    return [token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/")]


def resolve(document: Any, pointer: str) -> Any:
    """The value at ``pointer``, following internal ``$ref``s met on the way.

    A bundled document may keep, say, a Request Body Object as ``{"$ref": "#/components/..."}``;
    a pointer that walks through it continues at the referenced value.
    """
    return _walk(document, pointer)[0]


def locate(document: Any, pointer: str) -> str:
    """Where ``pointer`` lands once internal ``$ref``s on the way are followed."""
    return _walk(document, pointer)[1]


def _walk(document: Any, pointer: str) -> tuple[Any, str]:
    node, path, hops = document, "", 0
    for token in parse(pointer):
        while isinstance(node, dict) and token not in node and isinstance(node.get("$ref"), str):
            ref = node["$ref"]
            if not ref.startswith("#") or hops > 64:
                raise LookupError(f"cannot follow {ref!r}")
            node, path = _walk(document, ref[1:])
            hops += 1
        if isinstance(node, dict) and token in node:
            node = node[token]
        elif isinstance(node, list) and token.isdigit() and int(token) < len(node):
            node = node[int(token)]
        else:
            raise LookupError(f"no {token!r} in the document")
        path += "/" + token.replace("~", "~0").replace("/", "~1")
    return node, path
