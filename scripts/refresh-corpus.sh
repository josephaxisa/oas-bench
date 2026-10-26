#!/usr/bin/env bash
# Pull a new APIs.guru snapshot into its own directory and run the provider study on it with the
# pinned tools. Run by hand (or quarterly), never from rescore.sh: tool changes and corpus changes
# stay separate. See docs/rescoring.md.
#
#   scripts/refresh-corpus.sh [--source URL-OR-PATH] [--released-only]
#
# Writes .tools/apis-guru-<date>-<commit>/ and study/data/providers-<date>-<commit>.jsonl, and
# appends the snapshot to study/data/corpus-snapshots.jsonl. Nothing earlier is overwritten.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export OAC_TOOLS="${OAC_TOOLS:-$ROOT/.tools}"
if [ -f "$OAC_TOOLS/env.sh" ]; then
  # shellcheck source=/dev/null
  source "$OAC_TOOLS/env.sh"
fi
PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"

SOURCE="https://github.com/APIs-guru/openapi-directory.git"
STUDY_OPTIONS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --source) SOURCE="$2"; shift 2 ;;
    --released-only) STUDY_OPTIONS+=(--released-only); shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

DATE="$(date +%F)"
INCOMING="$OAC_TOOLS/apis-guru-$DATE.incoming"
rm -rf "$INCOMING"
git clone --quiet --filter=blob:none --single-branch "$SOURCE" "$INCOMING"
COMMIT="$(git -C "$INCOMING" rev-parse HEAD)"
SHORT="${COMMIT:0:7}"
COMMITTED="$(git -C "$INCOMING" log -1 --format=%cI)"
SNAPSHOT="$OAC_TOOLS/apis-guru-$DATE-$SHORT"
OUTPUT="study/data/providers-$DATE-$SHORT.jsonl"
if [ -e "$OUTPUT" ]; then
  echo "$OUTPUT exists; not overwritten" >&2
  rm -rf "$INCOMING"
  exit 1
fi
if [ -e "$SNAPSHOT" ]; then
  rm -rf "$INCOMING"
else
  mv "$INCOMING" "$SNAPSHOT"
fi

"$PYTHON" - "$DATE" "$COMMIT" "$COMMITTED" "$SNAPSHOT" "$SOURCE" <<'EOF'
import json, sys
date, commit, committed, directory, source = sys.argv[1:]
with open("study/data/corpus-snapshots.jsonl", "a") as handle:
    handle.write(json.dumps({"date": date, "commit": commit, "committed": committed,
                             "directory": directory.split("/.tools/", 1)[-1], "source": source}) + "\n")
EOF

WORK="$OAC_TOOLS/study-runs/providers-$DATE-$SHORT"
"$PYTHON" -m study.providers run "$SNAPSHOT/APIs" "$WORK" ${STUDY_OPTIONS[@]+"${STUDY_OPTIONS[@]}"}
"$PYTHON" -m study.providers pairs "$SNAPSHOT/APIs" "$WORK" ${STUDY_OPTIONS[@]+"${STUDY_OPTIONS[@]}"}
"$PYTHON" -m study.providers export "$WORK" "$OUTPUT"
echo "snapshot $COMMIT ($COMMITTED): $OUTPUT"
