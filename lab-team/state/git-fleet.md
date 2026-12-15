# git-fleet.md — updated 2026-12-14 ~08:00 PST by git-branch-manager (morning resume; prompt mislabeled 12-13 21:17 — superseded queued 20:47/21:17 slots) — **back to 9/9 reachable, all on `8e0d191` behind 0** (critl pair RETURNED — reservation ended; git still flat, git-quiet since #73 fanout 12-03); 3 dirty steady; scitl2 FREE → hot_keys AWAITING your go; mcl HOLD pending load intent

## Δ Since last audit (12-13 ~08:00 — ~24h gap)
- **✅🔌 critl pair (sim-critl + maint-critl) REACHABLE AGAIN → reachable back to 9/9.** Both on `main @ 8e0d191` behind 0, **clean** (dirty 0). The 2-cycle unreachability was the critl teamcity reservation (procs=12); it ended overnight and the pair returned exactly as the banked heuristic predicted (unreachable↔reserved). Note: the 12-13 21:45 gatherer still showed critl FAIL (reserved then), but the fresher 12-14 07:45 live-probe caught the return — **live-probe is the per-host source of truth, used here.** Nothing pending on critl; it was clean + current throughout.
- **⏱ Timestamp/session note.** Prompt labeled "12-13 21:17" (+ queued 20:47) but system clock + live probe say **2026-12-14 ~08:00**; latest gatherer **12-13 21:45**; peer blackboard still **12-09 21:30 (~4.5d behind clock)**. Evening 12-13 slots queued while dark → serviced once here (supersede). **Git stayed flat the whole gap.**
- **📸 config-snapshot ADVANCED → `aadfbc4` (12-12 04:41) — CORRECTS my 12-13 read (2nd day of this box-clone lag).** The 12-12 capture DID fire (at 04:41); at my 12-13 ~08:00 audit the box clone hadn't fetched it, so I again wrongly logged "no 12-12 commit." Now present. Diff-stat: **`scitl1 +21` + `scitl2 +98`** — scitl1 **oscillated −21(12-11)→+21(12-12)** and scitl2's ±98 is back. (Commit metadata "1 file" vs 2-file diff-stat — the persistent mismatch continues.) **No 12-13 04:30 commit** → 12-13 quiet or skipped. **Lesson banked: on morning resume the box-clone snapshot list lags the fleet by a cycle — don't assert a cron miss until a later gather confirms.**
- **✅ scitl2 remains FREE.** No new reservation read (blackboard unchanged at 12-09); last confirmed teamcity `failed`/OFF (3 reads). `hot_keys` gate clear; **still AWAITING your go/no-go** — mutation, no approval. Will re-confirm live right before any exec.
- **mcl HOLD stands** — tag `s4tc-v5-b083` (fresh hands-on load, no-redundancy PC); `load_software.py` still `d=1`. No pull/FF/reset until you confirm load intent + the edit is banked.
- **No git changes across the gap.** 9/9 on `main @ 8e0d191` behind 0 (live probe 12-14 07:45: `distinct=1`, `not_current=0`). Nothing to FF; executed nothing.
- **3 dirty hosts steady, counts unchanged** (maint-scitl2 `hot_keys_config.yaml` + sim-itl1 `run_itl.py` + mcl `load_software.py`, each `d=1`).
- (Non-git, lab-pm's lane: AMS Vault DIVERGED — scitl2+itl1 fresh 28d on different accessors, scitl1+critl EXPIRED → `refresh-ams-tokens.sh`; itl1 `.env` gaps. No git impact.)

## Fleet repo state
**9/9 reachable, 9/9 on `main @ 8e0d191` behind 0 — CONVERGED** (`distinct=1`, `not_current=0`; live probe 12-14 07:45). critl pair returned clean (reservation ended). origin/main = `8e0d191` (#72 + #73). **Three dirty hosts: maint-scitl2 `d=1` (`hot_keys_config.yaml` — scitl2 FREE, op awaiting your go), sim-itl1 `d=1` (`run_itl.py`), mcl `d=1` (`load_software.py` — tag `s4tc-v5-b083`).** 6 MDC hosts no-repo, excluded (lab-team#pzax). Nothing to FF.

## Feature / fix branches
| Branch | Head | Pushed | Merged | Age | Fate |
|---|---|---|---|---|---|
| feat/scheduler-create-flight-reload (#73) | 8e0d191 (squash, on main) | merged | **YES** | 11d | MERGED; src branch deleted on origin — delete any local |
| feature/itl-run-itl-upgrades | e8f7392 | yes | **YES (== main ancestor, #36)** | 12d | **RETIRE NOW** — unified with main (see NEED #0 before any itl1 op) |
| feat/podl-state-file-preserve (#70) | 13b9c01 (on main) | merged | YES | 12d | src branch gone on origin — delete any local |
| feat/scheduler-gui (#71) | 90cb799 (on main) | merged | YES | 12d | delete (local `pr71`/`feat/scheduler-gui`) |
| feat/psu-watchdog-preserve-podl (#69) | ca2fab9 | gone | YES | 17d | safe-delete |
| chore/pin-ams-delta-versions (#68) | 090a154 | gone | YES | 12d | safe-delete |
| feat/backdoor-gui-rebuild (#65) | b048389 | gone | YES-era | — | retire (worktree still checked out) |
| feature/act-retry-and-itl-act-update | 548f62f | yes | YES | 60d | safe-delete |
| feature/mode-auto-adapt | 1e6bb8c | yes | YES | 59d | safe-delete |
| feature/vft-report-check | 65c9429 | yes | YES | 60d | safe-delete |
| fix/cceh-hard-stop-build-container | ff72970 | yes | YES | 66d | safe-delete |
| fix/confirm-ctrlc-and-remote-gate | 22b4611 | yes | YES | 59d | safe-delete |
| fix/hqvm-nm-unmanage-air-vlans | 897469c | yes | YES | 59d | safe-delete |

7 remote branches merged into origin/main (audit §2) + the #68/#69/#70/#71 lineage = approval-ready prune (NEED #5). Local throwaways (`pr31`, `pr54-prep`, `pr69`, `pr70`, `pr71`, `_bc_test`) are local-only.

## Stale (>30d)
| Branch | Age | Disposition |
|---|---|---|
| origin/feature/S4TC-74588 (Laura) | ~16mo (2025-07-29) | owner-confirm then delete — far stalest; not merged |
| origin/fix/itl-air-hrr-air-mode-reachability (Zijun) | 91d (2026-09-14) | owner-confirm — itl1 air-mode reachability, not merged |
| origin/feature/llab-preset-dropdown-live (Rashad) | 69d (2026-10-06) | not merged — confirm still wanted or fold/delete |
| origin/feature/run-itl-tuning-params-pushed (noah) | 48d (2026-10-27) | WIP ("Mark WIP") — not merged, keep or owner-ping |
| origin/feature/S4TC-93923-* (Laura) ×2 | ~47d (2026-10-28) | stop-hardening pair — not merged, owner-confirm |
| origin/fix/sim-update-host-first, fix/sim-activate-host-launcher | 42–47d | not merged — confirm fate |

## Dirty-file triage
- **maint-scitl2 — `lab_configs/scitl2/hot_keys_config.yaml` (modified, tracked, `d=1`).** No overlap with the on-main delta — survived every FF. **✅ scitl2 reservation FREE (teamcity failed/OFF, last 3 reads) → commit-or-revert (NEED #2) UNBLOCKED, AWAITING your go.** On approval: re-confirm FREE (flapping/`failed` state) → identify intent → commit or revert via scoped worker → re-audit.
- **‼ sim-itl1 — `run_itl.py` (modified, tracked, `d=1`)** + untracked `run_itl_Rashad.py`. In-tree edit on the itl1 sim host; `_Rashad` copy suggests hands-on run_itl work. **Confirm intent → commit/stash; do NOT pull/FF over sim-itl1 while dirty.** Ties to NEED #0/#1.
- **‼‼ mcl — `MCL_TestConductor/ui/load_software.py` (modified, tracked, `d=1`).** Build tag rolled to **`s4tc-v5-b083`** — a fresh hands-on load on the no-redundancy PC. **git-ops hold stays** — do NOT pull/FF/reset until you confirm the load intent + the edit is banked. → NEED #3.
- **critl pair — now REACHABLE + CLEAN (dirty 0, on `8e0d191`); reservation ended. No action.**
- maint-itl1 — untracked `ramp_50v_test.py`, `ramp_550v_test.py`, `run_itl_Automated.py`, `sw_loading.py`: operator test scripts (not counted in `dirty`). NOT the staged Backdoor launcher blobs; launcher WIP still absent → NEED #0.
- sim-itl1 — untracked `run_itl_Automated*.py` / `run_itl_New.py` operator copies: pre-existing, benign; itl1 `.env` cleanup (fwtp).
- sim-scitl1 / sim-scitl2 — untracked `fix_power_supplies.py.pre-git-*` / `.bak.20261127`: explained (11-27 `fix_power_supplies.py → psu_watchdog.py` rename backups). No action.

## Config-snapshot drift
Latest snapshot **`aadfbc4` (2026-12-12 04:41)** — in origin (the 12-12 capture fired; my 12-13 read was pre-fetch, now corrected — same box-clone lag as the 12-11 correction). Diff-stat: **`scitl1/swnet01-scitl1.cfg +21` + `scitl2/swnet01-scitl2.cfg +98`** — scitl1 **oscillated −21→+21** (12-11→12-12), scitl2's **±98 is back**. The **commit file-count (1) vs diff-stat (2 files) still disagree**. **No 12-13 04:30 commit** (quiet or skipped). Running pattern: critl ±96, scitl2 ±98, scitl1 now ±21/±96 — multiple switches oscillating day-over-day at varying magnitudes. The recurrence + variable magnitudes + the file-count mismatch point to a tooling/redaction artifact mixed with real config flap — warrants a root-cause (not a git issue). Capture redacted + push-only (origin←box) → no host `SWITCH_PASS` re-leak. Auto-pull stays PAUSED (critl switch behind firewall at stale hosts.json IP). Flag continues to pzax (NEED #6).

## NEED
Ranked digest for Rashad (git-relevant). `NEED:` token present for the publish guard.

0. **‼‼ itl1 staged Backdoor launcher WIP still unconfirmed (carried, URGENT — before ANY itl1 git op).** Launcher blobs (`launcher_qt.py`, `launcher_core.py`, `README.md`, `config.yaml`, `assets/joby_hero.png`) remain absent from origin; a tree-mutating op cleared them. Read-only diagnostic BEFORE touching itl1: `git fsck --lost-found` + `git reflog` + `git stash list` on maint-itl1 (+ sim-itl1). I can run this read-only on your go. **Doubly relevant with the standing sim-itl1 `run_itl.py` edit (NEED #1) in the tree.**

1. **‼ sim-itl1 `run_itl.py` tracked-modified (`d=1`) + untracked `run_itl_Rashad.py` — confirm intent, bank it.** In-tree edit on the itl1 sim host (likely hands-on run_itl work). Do NOT pull/FF over it while dirty. If in-progress, commit/stash — same loss-risk class as the Backdoor WIP on this lab.

2. **⏳ scitl2 `hot_keys_config.yaml` (`d=1`) commit-or-revert — UNBLOCKED (reservation FREE, last 3 reads), AWAITING your go/no-go.** The one actionable fleet dirty (no on-main overlap, preserved through every FF). **It's a mutation — I need your explicit go.** On approval I'll: (1) re-confirm scitl2 still FREE (flapping/`failed` state), (2) determine the edit's intent, (3) commit or revert via a scoped worker, (4) re-audit.

3. **mcl — build tag rolled → `s4tc-v5-b083`; confirm the fresh load's intent + bank `load_software.py` (still `d=1`).** New hands-on load on the no-redundancy PC. **Hold on mcl stays while `load_software.py` is dirty** — do NOT pull/FF/reset until you confirm intent + the edit is banked. Standing mcl tooling-intact confirm still applies (mcl carries #36/#67/#69/#70/#71/#72/#73 from the fanout).

4. **‼ Retire `feature/itl-run-itl-upgrades` NOW — clean ancestor of main (merged-up via #36).** Approval-ready prune. Sequence after NEED #0/#1.

5. **Branch cleanup (approval-ready, your go).** Delete the 7 merged-into-main remotes (`itl-run-itl-upgrades`, `act-retry-and-itl-act-update`, `mode-auto-adapt`, `vft-report-check`, `cceh-hard-stop-build-container`, `confirm-ctrlc-and-remote-gate`, `hqvm-nm-unmanage-air-vlans`) + merged #68/#69/#70/#71 lineage, retire #65 `backdoor-gui-rebuild`; owner-confirm the stale non-merged set (S4TC-74588 ~16mo/Laura, itl-air-hrr 91d/Zijun, llab-preset-dropdown-live 69d/Rashad, run-itl-tuning-params WIP/noah, S4TC-93923 pair/Laura).

6. **⚠ config-snapshot while auto-pull PAUSED — multiple switches oscillating + a file-count discrepancy pointing to a tooling/redaction artifact.** Latest `aadfbc4` (12-12 04:41: scitl1 +21, scitl2 +98); no 12-13 commit. scitl1's ±21 swing + the commit-vs-diff-stat file-count mismatch suggest redaction/diff noise mixed into real drift — warrants a root-cause pass. Still outstanding: confirm no `SWITCH_PASS` re-leak path + fix critl switch IP so auto-pull can de-manualize + confirm the 04:30 cron actually fires on quiet days. → pzax.

7. **Post-merge field-confirms for #69/#70 (fleet-wide):** (#69) live `esc<n>_podl_fi_read` readback int/decimal-string-typed (64-bit words > float53 → float serialization silently no-ops preservation); (#70) `podl_state`/`psu_watchdog` both `expanduser('~/.../last_podl.json')` → works only if writer and watchdog run as the SAME user on the SAME host, else silently no-ops on scitl2.

(Context, not my ask: peer blackboard still 12-09 (~4.5d behind clock), no new reservation read — scitl2 last-known FREE, critl's reservation now ENDED (pair returned clean). AMS Vault DIVERGED/EXPIRED (non-git, `refresh-ams-tokens.sh`). Git independently confirmed flat 9/9 via the 12-14 07:45 live probe. Corrected this cycle (again): config-snapshot 12-12 capture `aadfbc4` DID fire — box-clone pre-fetch lag, 2nd day; lesson banked. Resolved earlier: scitl2 reservation hold ✅ cleared + re-confirmed ×3; critl reservation ✅ ended/returned clean; mcl VFT `:8080` recovery ✅; PR #73 merge + fanout ✅; sim-pair migration ✅.)
