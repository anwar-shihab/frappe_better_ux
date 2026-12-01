#!/usr/bin/env bash
# Local smoke test against a real Frappe bench (not part of default CI).
# Needs: FBUX_BENCH (bench path), FBUX_SITE, FBUX_URL, optional FBUX_PASSWORD, FBUX_USER (bench OS user),
#        Playwright reachable through NODE_PATH. Optional: FBUX_NODE_DIR, FBUX_BENCH_BIN (folders put on PATH for bench and node),
#        FBUX_LANE (capture lane, default insight_workspaces), FBUX_APP (default frappe), FBUX_MODULES (default Desk), FBUX_KEEP=1 (keep the temp root and print it).
# Writes only to a temporary root. Prints one summary line. Exit 0 pass, 1 fail, 2 missing environment.
set -u
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then sed -n '2,8p' "$0"; exit 0; fi
for v in FBUX_BENCH FBUX_SITE FBUX_URL; do
  if [ -z "${!v:-}" ]; then echo "{\"tool\":\"smoke\",\"ok\":false,\"error\":\"$v is not set\"}"; exit 2; fi
done
HERE="$(cd "$(dirname "$0")/../.." && pwd)"
S="$HERE/skills/frappe-better-ux/scripts"
TMP="$(mktemp -d)"; if [ -z "${FBUX_KEEP:-}" ]; then trap 'rm -rf "$TMP"' EXIT; else echo "temp root: $TMP"; fi
CODE=0
cat > "$TMP/fbux.yaml" <<YAML
app: ${FBUX_APP:-frappe}
modules: [${FBUX_MODULES:-Desk}]
prefix: smoke
product: "Smoke test"
root: $TMP/work
benches:
  v16: {path: $FBUX_BENCH, site: $FBUX_SITE, url: "$FBUX_URL", user: ${FBUX_USER:-$(id -un)}}
login: {user: Administrator, password_env: FBUX_PASSWORD}
YAML
run() { echo "-- $*"; "$@" || { echo "FAILED: $*"; CODE=1; }; }
cd "$TMP" || exit 2
run python3 "$S/fbux_config.py" check --config fbux.yaml --write fbux.resolved.json
run python3 "$S/swarmkit.py" init --config fbux.yaml
run python3 "$S/discover.py" probe --resolved fbux.resolved.json
run python3 "$S/discover.py" live --resolved fbux.resolved.json --version v16 ${FBUX_NODE_DIR:+--node-dir "$FBUX_NODE_DIR"} ${FBUX_BENCH_BIN:+--bench-bin "$FBUX_BENCH_BIN"}
run python3 "$S/coverage.py" discover --resolved fbux.resolved.json
run python3 "$S/triage.py" --resolved fbux.resolved.json
run python3 "$S/render_map.py" --resolved fbux.resolved.json
run python3 "$S/coverage.py" map --resolved fbux.resolved.json
run python3 "$S/plan_states.py" --resolved fbux.resolved.json
run node "$S/capture.js" --resolved fbux.resolved.json --plan work/inventory/plan.json --version v16 --lane "${FBUX_LANE:-insight_workspaces}" --only 1,2,3
# verify_pages exits 1 when the TARGET app has page errors (stock reports with a mandatory filter do): report, do not fail the smoke
echo "-- verify_pages (informational)"; node "$S/verify_pages.js" --resolved fbux.resolved.json --plan work/inventory/plan.json || echo "note: verify_pages found problems in the target app"
N="$(find work -name '*.png' 2>/dev/null | wc -l)"
if [ "$N" -lt 3 ]; then echo "expected at least 3 PNGs, found $N"; CODE=1; fi
echo "{\"tool\":\"smoke\",\"ok\":$([ $CODE -eq 0 ] && echo true || echo false),\"png\":$N}"
exit $CODE
