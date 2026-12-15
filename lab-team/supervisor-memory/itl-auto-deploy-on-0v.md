---
name: itl-auto-deploy-on-0v
description: "One-shot box cron that fast-forwards run_itl on both ITL PCs the next time ITL reads 0V; self-disarms after"
metadata:
  node_type: memory
  type: project
  originSessionId: 0a636f71-7207-4ea6-a33d-efdef7608a0f
  modified: 2026-11-19T23:48:59.695Z
---

**PROJECT (2026-11-09):** Rashad wanted the ITL PCs fast-forwarded to the `feature/itl-run-itl-upgrades` tip (missing commits `3129dd6` gate-2 log instrumentation + `38dbc1c` decode script) but ONLY while the ITL is powered down — "next time ITL is down (0V) I want you to pull then." See [[itl-run-itl-gates-project]].

**Mechanism:** box cron on systest-dev01, every 10 min:
`*/10 * * * * ~/lab-team/itl-pull-on-0v.sh` (crontab line tagged "One-shot ... next time ITL reads 0V").
- **Detection (read-only):** reads `~/lab-team/webroot/lab-power.json` (the existing 5-min `lab-power.py` poller). Fires only when `itl1` = `powered:false` AND `state:"off"` AND `max_v<5` AND **`deployed:true`** (the deployed flag guards against a STALE VeriStand reading — see [[lab-power-veristand-flag]]). An off lab normally still shows `deployed:true` (scitl1 does). RISK NOTED: if ITL shutdown ALSO undeploys VeriStand → `deployed:false` → watcher won't fire; would need a different signal.
- **Pull is guarded:** per-PC `git fetch` + `git pull --ff-only`; aborts (no stash, no clobber — [[no-blind-stash-on-lab-pcs]]) if tracked files are dirty (only untracked `??` allowed, e.g. maint's `ramp_50v_test.py`/`ramp_550v_test.py`), if not a fast-forward, or on fetch/ssh fail. Both PCs: sim `joby@10.21.132.64`, maint `itl.service@10.21.132.202`, deploy dir `~/Documents/lab-automation`.
- **One-shot:** writes sentinel `~/lab-team/state/itl-pull-on-0v.done` only after BOTH PCs fast-forward cleanly, then never fires again. On partial/blocked, stays armed + logs ATTENTION.
- **Outputs:** log `~/lab-team/itl-pull-on-0v.log`; result `~/lab-team/state/itl-pull-on-0v-result.txt`; status `~/lab-team/webroot/itl-deploy-status.json`. DRYRUN=1 reports detection + ssh reachability without pulling.
- Validated 2026-11-09 dry-run: detection read UP (itl1 652V) correctly; cron-env ssh to both PCs OK; sentinel absent (armed).

**History:** fired once Nov-10 07:00 (both PCs `36486ed`→`38dbc1c`). **2026-11-19:** re-armed for `14cd072` (gate-2 ESC-import exc logging — see [[itl-run-itl-gates-project]]), but Rashad said "fast forward now, it is safe" (ITL was UP at 651.9V), so I did a **manual guarded ff-pull of both PCs now** instead of waiting for 0V — same guards as the watcher (ff-only, no stash, abort on any *tracked* dirty; dirty here was `??`-untracked only). Both `38dbc1c`→`14cd072` clean. Sentinel re-written → watcher disarmed. TAKEAWAY: the watcher is the *unattended* path; when Rashad OKs a pull while ITL is up, a manual ff with the tracked-dirty guard is fine and faster.

**SIBLING HOOK — `itl-esc-check-on-0v.sh` (added 2026-11-19, box cron line 44, one-shot, ARMED):** repurposes the exact same 0V detection (`lab-power.json` `labs.itl1` DOWN) as a "check the ESC gate" trigger instead of a pull. On next 0V (= a Stage-4 shutdown just completed = gate-2 already ran) it ssh's sim-itl1, finds the newest `itl_launch_*.log`, and extracts the `GATE2-ESC` block **+ the `ESC_SWITCH_IPS import FAILED` traceback** (awk: all GATE2-ESC lines + the non-timestamped traceback window after the import-FAILED line). Writes `state/itl-esc-check-result.txt` + `webroot/itl-esc-check.json` (`status`, `traceback_present`, `detail`), then writes sentinel `state/itl-esc-check-on-0v.done` to disarm — but only if the newest log actually had GATE2-ESC lines (else stays armed, logs ATTENTION = non-run_itl shutdown). DRYRUN=1 previews detection + current-newest-log capture. This is the durable, session-independent capture of the gate-2 import root cause (see [[itl-run-itl-gates-project]]); a cron can't push into a Claude session, so the result file + webroot json are the signal — surface on dashboard or Rashad pings me when it fires.

**To check if it fired:** `cat ~/lab-team/state/itl-pull-on-0v-result.txt` or look for the sentinel. **To cancel/re-arm:** remove the crontab line to cancel; `rm` the sentinel to re-arm after an intentional disarm. Box pushes/PRs still Supervisor's job ([[lab-team-agents-cannot-push]]); this cron only PULLS on the PCs.
