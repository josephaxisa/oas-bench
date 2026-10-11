#!/usr/bin/env bash
# Run openapi-generator's OpenAPI document generator (-g openapi, through the suite's adapter) on
# each reproduction and write its components to output/. Run from the repository root with the
# suite's tools installed (scripts/setup-tools.sh) and OAC_TOOLS pointing at them.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
for entry in "$here"/r*.yaml "$here"/r*-files/openapi.yaml; do
  name="$(basename "$entry" .yaml)"
  [ "$name" = openapi ] && name="$(basename "$(dirname "$entry")")"
  printf '{"kind": "resolve", "entry": "%s"}\n' "$entry" \
    | python -m oasbench.adapters.openapi_generator 2>/dev/null | tail -1 \
    | python -c 'import json, sys; d = json.load(sys.stdin)["document"]; print(json.dumps({"openapi": d["openapi"], "components": d.get("components")}, indent=2, sort_keys=True))' \
    > "$here/output/$name.json"
  echo "$name"
done
