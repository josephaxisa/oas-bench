#!/usr/bin/env bash
# Install the tool versions pinned in tools.json.
# Python tools go into the current Python environment; Node packages and binaries into $OAC_TOOLS.
set -euo pipefail

TOOLS="${OAC_TOOLS:-.tools}"
PYTHON="${PYTHON:-python3}"
OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
ARCH="$(uname -m)"; case "$ARCH" in x86_64) ARCH=amd64 ;; aarch64) ARCH=arm64 ;; esac

mkdir -p "$TOOLS/bin" "$TOOLS/node"

"$PYTHON" -m pip install --quiet \
  "prance==26.7.19.0" "openapi-spec-validator==0.9.0" "openapi-generator-cli==7.26.0" \
  "pydantic==2.14.0" "python-dateutil==2.9.0.post0" "urllib3==2.8.0" "typing-extensions==4.16.0"

npm install --silent --no-audit --no-fund --no-save --prefix "$TOOLS/node" \
  "@apidevtools/swagger-parser@13.1.0" "@readme/openapi-parser@9.1.0" "@redocly/openapi-core@2.62.1"

fetch() {  # repository, version, archive name, binary
  curl -fsSL "https://github.com/$1/releases/download/v$2/$3" | tar -xz -C "$TOOLS/bin" "$4"
}
fetch oasdiff/oasdiff 1.33.0 "oasdiff_1.33.0_${OS}_${ARCH}.tar.gz" oasdiff
fetch pb33f/openapi-changes 0.2.12 "openapi-changes_0.2.12_${OS}_${ARCH}.tar.gz" openapi-changes

echo "Tools installed in $TOOLS. Java 11 or later is needed for openapi-generator."
