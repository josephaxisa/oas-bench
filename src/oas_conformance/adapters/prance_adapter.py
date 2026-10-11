"""Resolve adapter for prance's ResolvingParser, as most prance users call it."""

from __future__ import annotations

from typing import Any

from prance import ResolvingParser

from oas_conformance.adapters import serve


def resolve(request: dict[str, Any]) -> dict[str, Any]:
    parser = ResolvingParser(request["entry"], backend="openapi-spec-validator", strict=False)
    return {"document": parser.specification}


if __name__ == "__main__":
    serve(resolve)
