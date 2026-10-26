#!/usr/bin/env bash
# Run each resolver on the reproductions here through the suite's adapters; write output/.
set -euo pipefail
cd "$(dirname "$0")/../../.."
for tool in prance swagger-parser readme-openapi-parser redocly; do
  printf '{"kind": "resolve", "entry": "%s"}' "$PWD/study/evidence/providers/p1-ref-property-30.yaml" |
    python -c "
import json, sys
from pathlib import Path
from oasbench.runner import invoke, load_tools
[tool] = [t for t in load_tools(Path('tools.json'), Path('.tools')) if t.name == sys.argv[1]]
print(json.dumps(invoke(tool, json.load(sys.stdin)), indent=1, sort_keys=True))
" "$tool" > "study/evidence/providers/output/p1-$tool.json"
done
