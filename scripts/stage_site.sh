#!/usr/bin/env bash
# Build the pyragy wheel and stage it alongside the static showcase site.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

uv build --python 3.14 --wheel --out-dir site/dist --clear --no-create-gitignore

wheel="$(basename "$(find site/dist -maxdepth 1 -name '*.whl' -print -quit)")"
if [ -z "$wheel" ]; then
  echo "No wheel found in site/dist" >&2
  exit 1
fi

printf '{\n  "wheel": "dist/%s"\n}\n' "$wheel" > site/wheel.json
echo "Staged site/dist/$wheel"
