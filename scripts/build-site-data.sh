#!/bin/sh
# Copies the latest results into docs/data so the GitHub Pages site shows them.
# Run by hand after scripts/rescore.sh. docs/data/upstream.json is
# edited by hand: add an entry when a fix is filed, and update its status when it lands.
set -eu
cd "$(dirname "$0")/.."
mkdir -p docs/data
latest=$(ls results/20[0-9][0-9]-[0-9][0-9]-[0-9][0-9].json | sort | tail -n 1)
cp "$latest" docs/data/scorecard.json
cp results/history.jsonl docs/data/history.jsonl
echo "docs/data/scorecard.json <- $latest"
echo "docs/data/history.jsonl <- results/history.jsonl ($(wc -l < results/history.jsonl | tr -d ' ') releases)"
