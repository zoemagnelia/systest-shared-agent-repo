#!/bin/bash
# One-shot guarded auto-deploy: pull run_itl on both ITL PCs the next time ITL reads 0V.
# READ-ONLY detection via lab-power.json; pull is fast-forward-only with no-stash guards.
# Disarms itself (sentinel) after a clean pull of BOTH PCs. Safe to run repeatedly from cron.
# Env: DRYRUN=1 -> report detection + ssh reachability only; never pull, never disarm.
set -u
HOME_DIR="${HOME}"
LT="$HOME_DIR/lab-team"
STATE="$LT/state"
LOG="$LT/itl-pull-on-0v.log"
DONE="$STATE/itl-pull-on-0v.done"
RESULT="$STATE/itl-pull-on-0v-result.txt"
JSON="$LT/webroot/lab-power.json"
STATUSJSON="$LT/webroot/itl-deploy-status.json"
SIM="joby@10.21.132.64"
MAINT="itl.service@10.21.132.202"
mkdir -p "$STATE"
ts() { date '+%Y-%m-%d %H:%M:%S'; }
log() { echo "$(ts) $*" >> "$LOG"; }

DRY="${DRYRUN:-0}"

# already done?
if [ "$DRY" != "1" ] && [ -f "$DONE" ]; then exit 0; fi

# ---- detection (read-only) ----
verdict_line=$(python3 - "$JSON" <<'PY'
import json,sys
try:
    d=json.load(open(sys.argv[1]))
    i=d["labs"]["itl1"]
    powered=i.get("powered"); mv=i.get("max_v"); st=i.get("state"); dep=i.get("deployed")
    try: mvf=float(mv)
    except Exception: mvf=None
    down = (dep is True and powered is False and st=="off" and mvf is not None and mvf < 5.0)
    print(("DOWN" if down else "UP"), "powered=%s max_v=%s state=%s deployed=%s"%(powered,mv,st,dep))
except Exception as e:
    print("ERR", str(e))
PY
)
verdict="${verdict_line%% *}"
detail="${verdict_line#* }"

# ---- per-PC guarded fast-forward pull ----
pull_pc() {
  local addr="$1"
  ssh -o ConnectTimeout=12 -o BatchMode=yes "$addr" 'bash -s' <<'REMOTE'
cd "$HOME/Documents/lab-automation" 2>/dev/null || { echo "RESULT=NODIR"; exit 0; }
git fetch origin >/dev/null 2>&1 || { echo "RESULT=FETCH_FAIL"; exit 0; }
dirty=$(git status --porcelain | grep -vE '^\?\?' || true)
if [ -n "$dirty" ]; then echo "RESULT=DIRTY_ABORT"; echo "$dirty" | head -8; exit 0; fi
before=$(git rev-parse --short HEAD)
up=$(git rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null)
if [ -z "$up" ]; then echo "RESULT=NO_UPSTREAM before=$before"; exit 0; fi
if ! git merge-base --is-ancestor HEAD "$up"; then echo "RESULT=NOT_FF_ABORT before=$before up=$up"; exit 0; fi
if git merge-base --is-ancestor "$up" HEAD; then echo "RESULT=OK before=$before after=$before note=already-current"; exit 0; fi
git pull --ff-only >/dev/null 2>&1
after=$(git rev-parse --short HEAD)
echo "RESULT=OK before=$before after=$after"
REMOTE
}

# ---- ssh reachability test (cron-like) ----
reach() { ssh -o ConnectTimeout=8 -o BatchMode=yes "$1" 'echo ok $(hostname)' 2>&1 | head -1; }

if [ "$DRY" = "1" ]; then
  echo "verdict: $verdict ($detail)"
  echo "sim ssh:   $(reach "$SIM")"
  echo "maint ssh: $(reach "$MAINT")"
  echo "sentinel:  $([ -f "$DONE" ] && echo PRESENT || echo absent)"
  exit 0
fi

if [ "$verdict" != "DOWN" ]; then
  log "skip: itl1 not down ($verdict $detail)"
  exit 0
fi

log "ITL 0V DETECTED ($detail) — starting guarded ff pull of both PCs"
sim_out=$(pull_pc "$SIM")
maint_out=$(pull_pc "$MAINT")
{
  echo "=== ITL 0V auto-deploy pull @ $(ts) ==="
  echo "trigger: $detail"
  echo "--- ITL-SIM ($SIM) ---"; echo "$sim_out"
  echo "--- ITL-MAINT ($MAINT) ---"; echo "$maint_out"
} > "$RESULT"
cat "$RESULT" >> "$LOG"

both_ok=0
if echo "$sim_out" | grep -q 'RESULT=OK' && echo "$maint_out" | grep -q 'RESULT=OK'; then both_ok=1; fi
if echo "$sim_out $maint_out" | grep -qE 'DIRTY_ABORT|NOT_FF_ABORT|FETCH_FAIL|NODIR|NO_UPSTREAM'; then both_ok=0; fi

if [ "$both_ok" = "1" ]; then
  touch "$DONE"
  status="success"
  log "DONE: both ITL PCs fast-forwarded; watcher DISARMED (sentinel written)"
else
  status="attention"
  log "ATTENTION: pull blocked/partial on at least one PC; watcher left ARMED (see $RESULT)"
fi

python3 - "$STATUSJSON" "$status" "$RESULT" <<'PY'
import json,sys,time
out,status,rf=sys.argv[1],sys.argv[2],sys.argv[3]
try: body=open(rf).read()
except Exception: body=""
json.dump({"ts":time.strftime("%Y-%m-%d %H:%M:%S"),"status":status,"detail":body}, open(out,"w"), indent=2)
PY
