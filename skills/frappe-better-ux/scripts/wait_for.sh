#!/usr/bin/env bash
# wait_for.sh - poll for marker files, in calls short enough for a tool timeout.
#
# Usage: wait_for.sh [options] FILE...
#   --interval S     seconds between checks (default 20)
#   --chunk-min N    leave after N minutes so one tool call stays under 10 min (default 9)
#   --total-min N    give up after N minutes in total, across calls (default 150)
#   --chunk-sec N    like --chunk-min, in seconds (tests)
#   --total-sec N    like --total-min, in seconds (tests)
#   --state FILE     where the first-call time is kept (default: /tmp/fbux-wait-<hash of FILE list>.start)
#   -h, --help       this text
#
# Exit codes: 0 all files exist | 10 still missing, call again | 1 total cap reached, continue with
# what exists and say so | 2 usage error. The last stdout line is ALL_PRESENT, WAITING:<files> or TIMEOUT:<files>.
set -u
interval=20; chunk=540; total=9000; state=""
usage() { sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; }
files=()
while [ $# -gt 0 ]; do
  case "$1" in
    --interval) interval="${2:?}"; shift 2 ;;
    --chunk-min) chunk=$(( ${2:?} * 60 )); shift 2 ;;
    --total-min) total=$(( ${2:?} * 60 )); shift 2 ;;
    --chunk-sec) chunk="${2:?}"; shift 2 ;;
    --total-sec) total="${2:?}"; shift 2 ;;
    --state) state="${2:?}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    --) shift; files+=("$@"); break ;;
    -*) echo "wait_for.sh: unknown option $1" >&2; exit 2 ;;
    *) files+=("$1"); shift ;;
  esac
done
[ ${#files[@]} -gt 0 ] || { echo "wait_for.sh: give at least one file" >&2; usage >&2; exit 2; }
if [ -z "$state" ]; then
  h=$(printf '%s\n' "${files[@]}" | cksum | cut -d' ' -f1)
  state="${TMPDIR:-/tmp}/fbux-wait-$h.start"
fi
missing() { local m=""; for f in "${files[@]}"; do [ -f "$f" ] || m="$m $f"; done; printf '%s' "$m"; }
now=$(date +%s)
[ -f "$state" ] || echo "$now" > "$state"
start=$(cat "$state" 2>/dev/null || echo "$now")
end_chunk=$(( now + chunk ))
while :; do
  m=$(missing)
  if [ -z "$m" ]; then rm -f "$state"; echo ALL_PRESENT; exit 0; fi
  t=$(date +%s)
  if [ $(( t - start )) -ge "$total" ]; then rm -f "$state"; echo "TIMEOUT:$m"; exit 1; fi
  if [ "$t" -ge "$end_chunk" ]; then echo "WAITING:$m"; exit 10; fi
  sleep "$interval"
done
