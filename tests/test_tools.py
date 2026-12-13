from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_kin_openapi_version_matches_the_adapter_module() -> None:
    tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))["tools"]
    listed = next(tool["version"] for tool in tools if tool["name"] == "kin-openapi")
    go_mod = (ROOT / "adapters" / "kin-openapi" / "go.mod").read_text(encoding="utf-8")

    pinned = re.search(r"github\.com/getkin/kin-openapi v(\S+)", go_mod)
    assert pinned is not None
    assert pinned[1] == listed
