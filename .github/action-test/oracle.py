"""Diff adapter that answers every case with the case's own expectation, to test the action.

    python oracle.py [--contrary]

The case directory is the parent of the request's ``old`` directory. With ``--contrary`` the
verdict is inverted and no change is named, so every case fails.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from oasbench.adapters import serve

CONTRARY = sys.argv[1:] == ["--contrary"]


def answer(request: dict[str, Any]) -> dict[str, Any]:
    case = json.loads((Path(request["old"]).parent.parent / "case.json").read_text(encoding="utf-8"))
    expect = case["expect"]
    if CONTRARY:
        return {"breaking": not expect["breaking"], "changes": []}
    response: dict[str, Any] = {"breaking": expect["breaking"]}
    if request.get("changes"):
        response["changes"] = [change["id"] for change in expect.get("changes", []) if "id" in change]
    return response


serve(answer)
