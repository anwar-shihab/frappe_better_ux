#!/usr/bin/env bash
# Regenerate skills/frappe-better-ux/examples/acme-rent/ from the fictional fixture app, offline (no bench).
# Every file there is made by the skill's own scripts, except contracts/*.json, which are the
# schema examples copied as a stand-in for what a category lead writes.
# Usage: bash tests/make_example.sh [OUT_DIR]   (default: the examples folder). Exit 0 ok.
set -eu
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then sed -n '2,6p' "$0"; exit 0; fi
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SK="$HERE/skills/frappe-better-ux"
S="$SK/scripts"
OUT="${1:-$SK/examples/acme-rent}"
rm -rf "$OUT"; mkdir -p "$OUT"
cp "$HERE/tests/fixtures/fbux_acme.yaml" "$OUT/fbux.yaml"
cp "$HERE/tests/fixtures/acme_example_README.md" "$OUT/README.md"
cd "$OUT"
python3 "$S/fbux_config.py" check --config fbux.yaml --cpus 4 --ram-gb 16 --write fbux.resolved.json >/dev/null
# root is made absolute from this folder; keep the example relocatable by rewriting it to a relative form
python3 "$S/swarmkit.py" init --config fbux.yaml --cpus 4 --ram-gb 16 >/dev/null
python3 "$S/discover.py" offline --repo "$HERE/tests/fixtures/discover/acme_rent" --app acme_rent --out fbux-work/discovery/discovery.v16.json >/dev/null
python3 "$S/triage.py" --resolved fbux.resolved.json >/dev/null
python3 "$S/render_map.py" --resolved fbux.resolved.json >/dev/null
python3 "$S/swarmkit.py" plan --config fbux.yaml --cpus 4 --ram-gb 16 >/dev/null
mkdir -p fbux-work/contracts
cp "$SK/templates/contracts/examples/foundation.example.json" fbux-work/contracts/foundation.json
cp "$SK/templates/contracts/examples/category.example.json" fbux-work/contracts/day_to_day.json
python3 "$S/swarmkit.py" waves --config fbux.yaml --cpus 4 --ram-gb 16 >/dev/null
# make paths relocatable
python3 - <<'PY'
import json, pathlib, re
root = pathlib.Path(".").resolve()
for p in list(root.rglob("*.json")) + list(root.rglob("*.md")) + list(root.rglob("*.yaml")) + list(root.rglob("*.csv")):
    t = p.read_text(encoding="utf-8")
    n = t.replace(str(root), "<example>")
    if n != t:
        p.write_text(n, encoding="utf-8")
PY
rm -f fbux-work/status/launched.json
