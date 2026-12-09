"""Resolve adapter for FastMCP's OpenAPI-to-MCP translation (``FastMCP.from_openapi``).

    <python with fastmcp installed> -I resolve.py

Reads {"kind": "resolve", "entry": <path>} on stdin and prints {"document": ...} or {"error": ...}.

FastMCP does not return a resolved OpenAPI document: it turns each operation into an MCP tool whose
``inputSchema`` holds the request body and whose ``outputSchema`` holds the success response. The
adapter maps those schemas back to where they came from, so the judge validates what an MCP client
is given:

- a request body schema is placed at ``/paths/<path>/<method>/requestBody/content/<type>/schema``;
- a response schema at ``/paths/<path>/<method>/responses/<code>/content/<type>/schema``;
- each schema in ``components/schemas`` is exposed through one added operation whose JSON request
  body is a ``$ref`` to it, and its tool schema is placed at ``/components/schemas/<name>``.

Nothing else from the source document is copied, so a schema the tool did not emit is missing from
the output and its probe fails. ``$defs`` of every tool schema are gathered at the document root,
where the tool's ``#/$defs/...`` references resolve. The tool schemas are the ones a client lists,
after FastMCP's default processing (including dereferencing).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import httpx2
import yaml
from fastmcp import FastMCP
from fastmcp.server.providers.openapi.components import _prepare_parameter_map

PROBE_PREFIX = "/__oasbench_probe__/"


def _set(document: dict[str, Any], tokens: list[str], value: Any) -> None:
    node = document
    for token in tokens[:-1]:
        node = node.setdefault(token, {})
    node[tokens[-1]] = value


def _without_defs(schema: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
    defs.update(schema.get("$defs") or {})
    return {k: v for k, v in schema.items() if k != "$defs"}


def _body_schema(tool: Any, route: Any) -> dict[str, Any] | None:
    """The part of the tool's input schema that carries the request body."""
    _, parameter_map = _prepare_parameter_map(route)
    body_args = [name for name, info in parameter_map.items() if info.get("location") == "body"]
    properties = tool.parameters.get("properties") or {}
    required = tool.parameters.get("required") or []
    source = route.request_body.content_schema if route.request_body else {}
    source = next(iter(source.values()), {}) if source else {}
    if len(body_args) == 1 and body_args[0] not in (source.get("properties") or {}):
        return properties.get(body_args[0])  # the whole body is one argument
    flattened: dict[str, Any] = {
        "type": "object",
        "properties": {name: properties[name] for name in body_args if name in properties},
    }
    body_required = [name for name in required if name in body_args]
    if body_required:
        flattened["required"] = body_required
    return flattened


def _output_schema(tool: Any) -> dict[str, Any] | None:
    schema = tool.output_schema
    if not isinstance(schema, dict):
        return None
    if schema.get("x-fastmcp-wrap-result"):
        return (schema.get("properties") or {}).get("result")
    return schema


async def _resolve(entry: Path) -> dict[str, Any]:
    source = yaml.safe_load(entry.read_text(encoding="utf-8"))
    spec = json.loads(json.dumps(source))  # the copy given to FastMCP
    paths = spec.setdefault("paths", {}) or {}
    spec["paths"] = paths
    for name in (spec.get("components") or {}).get("schemas") or {}:
        paths[PROBE_PREFIX + name] = {
            "post": {
                "operationId": f"oasbench_probe_{len(paths)}",
                "requestBody": {
                    "required": True,
                    "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{name}"}}},
                },
                "responses": {"204": {"description": "No content"}},
            }
        }

    async with httpx2.AsyncClient(base_url="http://oasbench.invalid") as client:
        server = FastMCP.from_openapi(openapi_spec=spec, client=client)
        tools = await server.list_tools()

    document: dict[str, Any] = {"openapi": source.get("openapi"), "info": source.get("info"), "paths": {}}
    defs: dict[str, Any] = {}
    for tool in tools:
        route = getattr(tool, "_route", None)
        if route is None:
            continue
        defs.update(tool.parameters.get("$defs") or {})
        if isinstance(tool.output_schema, dict):
            defs.update(tool.output_schema.get("$defs") or {})
        body = _body_schema(tool, route)
        if route.path.startswith(PROBE_PREFIX):
            if body is not None:
                name = route.path[len(PROBE_PREFIX) :]
                _set(document, ["components", "schemas", name], _without_defs(body, defs))
            continue
        base = ["paths", route.path, route.method.lower()]
        if body is not None and route.request_body:
            for media_type in route.request_body.content_schema:
                _set(
                    document,
                    [*base, "requestBody", "content", media_type, "schema"],
                    _without_defs(body, defs),
                )
        output = _output_schema(tool)
        if output is not None:
            for code, response in (route.responses or {}).items():
                if str(code).startswith("2") and response.content_schema:
                    for media_type in response.content_schema:
                        _set(
                            document,
                            [*base, "responses", str(code), "content", media_type, "schema"],
                            _without_defs(output, defs),
                        )
    if defs:
        document["$defs"] = defs
    return document


def main() -> None:
    try:
        request = json.load(sys.stdin)
        output: dict[str, Any] = {"document": asyncio.run(_resolve(Path(request["entry"])))}
    except Exception as exc:  # a tool that fails on a case is a finding, not a crash
        first = (str(exc).strip().splitlines() or [""])[0]
        output = {"error": f"{type(exc).__name__}: {first}"[:300]}
    sys.stdout.write(json.dumps(output, default=str) + "\n")


if __name__ == "__main__":
    main()
