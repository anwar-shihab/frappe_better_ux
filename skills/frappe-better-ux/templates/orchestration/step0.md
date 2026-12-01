STEP 0 - WAIT FOR DEPENDENCIES. Before doing anything else, wait until ALL of these files exist: {{files}} . Poll with Bash calls that each run an until-loop (check every 20 s, at most 9 minutes per call), repeat the call until the files exist, for up to {{wait_cap_min}} minutes in total. If still missing after that, continue with whatever exists and say so in your note. Waiting is cheap: do nothing else and spend no tokens while you wait.

One polling call (ends after at most 9 minutes; run it again while it prints MISSING):

```bash
for i in $(seq 1 27); do m=""; for f in {{files}}; do [ -f "$f" ] || m="$m $f"; done; [ -z "$m" ] && echo ALL_PRESENT && break; sleep 20; done; [ -n "$m" ] && echo "MISSING:$m"
```
