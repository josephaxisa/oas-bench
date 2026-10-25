"""Adapters that run one tool on one request. See ``oasbench.runner`` for the protocol."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from typing import Any

Handler = Callable[[dict[str, Any]], dict[str, Any]]

_CASE_PATH_RE = re.compile(r"(?:file://)?/[^\s'\"]*?/(cases/(?:resolve|codegen|diff)/)")


def serve(handler: Handler) -> None:
    """Read the request from stdin, run ``handler`` and print its result as one JSON line.

    Any exception becomes ``{"error": ...}``: a tool that fails on a case is a finding, not a crash.
    """
    try:
        output = handler(json.load(sys.stdin))
    except Exception as exc:  # reported as the tool's error on this case
        first_line = _CASE_PATH_RE.sub(r"\1", (str(exc).strip().splitlines() or [""])[0])
        output = {"error": f"{type(exc).__name__}: {first_line}"[:300]}
    sys.stdout.write(json.dumps(output, default=str) + "\n")
