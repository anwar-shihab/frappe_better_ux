#!/usr/bin/env bash
# Run every offline check. Skips tools that are not installed and says so.
# Usage: bash tests/run_all.sh [--fast]    (--fast skips executing scripts for --help)
# Exit: 0 all ran checks passed, 1 something failed.
set -u
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  sed -n '2,5p' "$0"; exit 0
fi
cd "$(dirname "$0")/.." || exit 2
FAIL=0
step() { printf '\n== %s\n' "$1"; }
fail() { FAIL=1; printf 'FAILED: %s\n' "$1"; }

step "ruff"
if command -v ruff >/dev/null 2>&1; then ruff check . || fail ruff; else echo "skipped: ruff not installed"; fi

step "json and yaml parse"
python3 - <<'PY' || fail parse
import json, sys, pathlib
bad = 0
skip = {".git", "node_modules", "fbux-work"}
for p in sorted(pathlib.Path(".").rglob("*")):
    if not p.is_file() or any(s in p.parts for s in skip):
        continue
    if "templates" in p.parts and "frappe" in p.parts:
        continue  # templates hold placeholders; tests fill them first
    try:
        if p.suffix == ".json":
            json.loads(p.read_text())
        elif p.suffix in (".yaml", ".yml"):
            try:
                import yaml
            except ImportError:
                continue
            yaml.safe_load(p.read_text())
    except Exception as e:
        bad += 1
        print(f"{p}: {e}")
sys.exit(1 if bad else 0)
PY

step "node --check"
if command -v node >/dev/null 2>&1; then
  while IFS= read -r f; do node --check "$f" || fail "$f"; done < <(find skills tests -name '*.js' -not -path '*/node_modules/*' | sort)
else echo "skipped: node not installed"; fi

step "shellcheck"
if command -v shellcheck >/dev/null 2>&1; then
  find . -name '*.sh' -not -path './.git/*' -not -path '*/node_modules/*' | sort | xargs -r shellcheck || fail shellcheck
else echo "skipped: shellcheck not installed"; fi

step "python tests"
python3 -m unittest discover -s tests/py -t tests/py -v 2>&1 | tail -n 25
[ "${PIPESTATUS[0]}" -eq 0 ] || fail unittest

step "node tests"
if command -v node >/dev/null 2>&1; then node --test tests/js/*.test.js || fail node-test; else echo "skipped: node not installed"; fi

step "self check"
if [ "${1:-}" = "--fast" ]; then python3 scripts/self_check.py --no-run --deep || fail self_check
else python3 scripts/self_check.py --deep || fail self_check; fi

step "markdown links (offline)"
python3 tests/check_links.py || fail links

step "privacy scan"
python3 tests/pii_scan.py || fail pii

echo
if [ "$FAIL" -eq 0 ]; then echo "ALL CHECKS PASSED"; else echo "SOME CHECKS FAILED"; fi
exit "$FAIL"
