#!/usr/bin/env bash
# Score newly released tool versions next to the pinned ones. See docs/rescoring.md.
# Arguments are passed to scripts/rescore.py (--check-only, --skip-study, --tool NAME).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export OAC_TOOLS="${OAC_TOOLS:-$ROOT/.tools}"
# Node, Java and Go installed under .tools, when they are not on the PATH (launchd starts with a
# minimal PATH).
if [ -f "$OAC_TOOLS/env.sh" ]; then
  # shellcheck source=/dev/null
  source "$OAC_TOOLS/env.sh"
fi
PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
exec "$PYTHON" scripts/rescore.py "$@"
