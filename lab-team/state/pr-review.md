# pr-review.md — updated 2026-11-26 by git-branch-manager (first-pass reviewer)

First-pass review of the open lab-automation batch (read-only: `git merge-tree` + diff analysis against each PR's declared base; no worktree touched, no mutations). Mergeability is vs **current** base (origin/main `c5d559f`, or `origin/feature/itl-run-itl-upgrades e99837f` for #53). Supervisor verifies, runs `run_unit_tests.sh`, and merges only on Rashad's nod. Kata: `2g56` (related dedh/b7yd/qznm/xsw9).

> **UPDATE 2026-11-27 14:15 — batch MERGED.** Post-review, **#54, #48, #55, #52** merged to `origin/main` (`c5d559f`→`5d51cb2`); **#53** merged into `feature/itl-run-itl-upgrades` (`→07ba3a5`). #54 gained `test_fix_power_supplies.py` before merge (my test-gap flag addressed). **#52 merged with its systemd units** (hand-install, run-as-root) — flag for deliberate per-lab install, not a side effect of the fleet FF. **#36 remains HELD** (rebase onto new main `5d51cb2` + glibc recheck on itl1 + run the 5 tests). Fleet now behind 4 → see git-fleet.md NEED #1 (new fleet-wide FF).

## Verdict table
| PR | base | mergeable | convention | runtime-hazard | tests | verdict |
|---|---|---|---|---|---|---|
| **#54** feat/fix-power-supplies-multilab | main | ✅ clean (ahead 2) | ⚠ confirm scheduler wiring | ⚠ scope: SCITL2 vs "multilab" | ❌ none (619 LOC) | **APPROVE w/ caveats** |
| **#48** docs/vsc-podl-4c-2e-labels | main | ✅ clean, **behind 3 → rebase** | ✅ | — none | ✅ updates test | **APPROVE after rebase** |
| **#55** feat/software-update-banner | main | ✅ clean (ahead 1) | ✅ reuses lab_warning_local.sh | — fail-open by design | ✅ +2 test files | **APPROVE** |
| **#52** feat/lab-control-awareness | main | ✅ clean, behind 1 | ❌ **2 systemd units + runs as root** | ⚠ hardcoded path/user per-box | ✅ +2 test files (709 LOC) | **HOLD → Rashad call** |
| **#53** feature/gate1-capture-on-hrr | feature/itl-run-itl-upgrades | ✅ clean (ahead 2) | ✅ | — none | ✅ +1 test, updates gate1 | **APPROVE into base; order-gated on #36** |
| **#36** feature/itl-run-itl-upgrades | main | ✅ clean, **behind 7 → rebase** | ✅ slack_sdk in requirements.txt | ⚠ glibc checklist + slack_sdk venv-sync | ✅ +5 test files | **HELD (per Rashad); pre-merge steps** |

Legend: ✅ pass · ⚠ flag/confirm · ❌ fail/gap. All six merge **clean** by `git merge-tree` against their current base.

## Per-PR notes
- **#54** — New 619-line `fix_power_supplies.py` at repo root + `scheduler/fix-power-supplies.README.md`; uses the sim-PC venv (needs PyYAML+requests there). Two flags: (1) **zero unit_tests** for a sizable new tool; (2) docstring scopes it to **SCITL2** ("b7yd recovery watchdog for the SCITL2 power-supply ports") but the PR title says *multilab* — confirm intended scope. No runtime-constant hazard. Confirm it's wired as the standard cron+flock+`--once` (README is under scheduler/ but no cron/unit shipped in the diff).
- **#48** — Tight change to `software_update.py` (+ `test_vsc_two_set.py`). Merge-clean but **3 behind main** — rebase first. **Overlaps #55 on `software_update.py`** (see order note).
- **#55** — New `lab_update_banner.py` + edits to `software_load_gui.py`/`jtag_flash_script.py`/`software_update.py`; sim-PC-only, fail-open banner reusing `scheduler/lab_warning_local.sh` (convention-OK). Good test coverage. **Overlaps #48 on `software_update.py`** (non-conflicting hunks — see order note).
- **#52** — **Convention deviation (the flagged one):** ships two `scheduler/systemd/lab-control-watch-{sim,maint}.service` units, `Type=simple Restart=always` — a persistent daemon, not the cron+flock+`--once` standard, and **runs as root** (to read other users' `/proc/<pid>/environ` for SSH_CONNECTION/TEAMCITY_*). Design reason is legit (continuous /proc watcher can't be a periodic batch job), and the units are **hand-install, NOT repo-enabled**. Units **hardcode** `/home/joby/Documents/lab-automation`, user `joby`, and a log path — resolve per-box; README says edit per lab. Good tests. Verdict gates on Rashad's call re: persistent-systemd + root.
- **#53** — Edits `probe_bms_12v_status.py`/`run_itl.py` + tests; clean against its base `feature/itl-run-itl-upgrades`. Correctly **targets the itl-run branch, not main** (per Rashad). **Stacks on #36** (shares run_itl.py/probe_bms/test_run_itl_gate1) — must not retarget to main until #36 lands.
- **#36** (HELD) — 17 commits / 1804 ins / 11 files; **7 behind main → rebase onto `c5d559f`.** `requirements.txt` properly declares `slack_sdk==3.41.0` (fixes the silent drop on the itl_venv 3.10→3.11 rebuild) — good. **Runtime/deploy:** the known **glibc image-rename** hazard is on the #36 checklist — I found **no additional** image/container/tag/deploy-path constant in the diff. One deploy note: the new `slack_sdk` dep needs `pip install -r requirements.txt` in the **itl1 pair's** `itl_venv` (sim/maint-itl1, on `e99837f`) or Slack posting breaks — but #51's optional-import makes it **fail-soft**, so non-fatal. Run the 5 new unit_tests.

## Cross-PR overlap / merge order
1. **#48 ∩ #55 — both edit `software_update.py`.** Changed hunks do **not** overlap (#55: imports L46/L61 + L3243–3305 in `main()`; #48: L405 + L3449–3755 in `main()`). Both merge clean independently. **Merge either first, rebase the second onto it, re-run `software_update` unit tests.** Low risk — no textual conflict.
2. **#36 → then #53.** #53 is based on the itl-run branch and stacks on #36's run_itl changes. Land/rebase #36 first; #53 stays targeted at `feature/itl-run-itl-upgrades` (not main) until #36 merges.
3. **Rebase-before-merge:** #36 (−7), #48 (−3), #52 (−1) are behind main.
4. Independent / no overlap: #52 and #54 (all-new files).

## NEED
1. **#52 — systemd + root ruling (the one real convention gate).** Approve a persistent systemd daemon running **as root** (two hand-install `.service` units) for lab-control-awareness, or require refactor into the cron+flock+`--once` scheduler pattern? Design justification: continuous `/proc/<pid>/environ` watcher needing root; can't be periodic.
2. **#54 — scope + tests.** Is `fix_power_supplies.py` multilab (title) or **scitl2-only** (docstring, b7yd ports)? And OK to merge a 619-LOC tool with **no unit_tests**, or add tests first?
3. **#36 — pre-merge checklist (held).** Rebase onto `c5d559f`; **reconfirm the glibc image constant resolves on the itl1 pair** (sim/maint-itl1); run the 5 new unit_tests. No other runtime hazard found — OK to proceed on your nod.
4. **Merge order** — #48 & #55 both touch `software_update.py` (non-conflicting): merge either, rebase the second, re-run `software_update` tests. Keep #53 on `feature/itl-run-itl-upgrades` until #36 lands.
5. **No unit-test CI** (ticket `xsw9`) — only Cycode runs. Supervisor should run `run_unit_tests.sh` on #48/#52/#53/#55/#36 before merge.

NEED: items 1–3 above need Rashad's decision; 4–5 are process reminders for the Supervisor.
