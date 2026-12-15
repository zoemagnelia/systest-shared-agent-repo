---
name: joby-paths-resolver
description: "REFERENCE — joby_paths.py canonical Joby-monorepo path resolver (shipped PR #33); the two-layout ~/Joby vs ~/Joby/Joby problem it solves, where ACT/scripts live per PC, and the stray-empty-dir itl1 bug"
metadata:
  node_type: memory
  type: reference
  originSessionId: d94a06fb-a9a3-4b49-884f-2483984857c2
  modified: 2026-10-27T20:32:01.107Z
---

**The two-layout problem:** the Joby monorepo is checked out at INCONSISTENT locations across lab PCs — some at `~/Joby` (single), some at `~/Joby/Joby` (double). itl1 is MIXED: **maint-itl1 = single (`~/Joby`), sim-itl1 = double (`~/Joby/Joby`)**; scitl1/scitl2/critl maint+sim = double; mcl = single. So the monorepo root must be resolved **per-PC and per-target**, not assumed.

**The bug it fixed (PR #33, squash fb08e68, 2026-10-27):** several places resolved paths with an inlined, copy-pasted shell heuristic `JOBY_DIR=$([ -d ~/Joby/Joby ] && echo ~/Joby/Joby || echo ~/Joby) && cd $JOBY_DIR/<subpath>`. It tested whether the PARENT `~/Joby/Joby` merely EXISTS, not whether the target subpath is there. On **maint-itl1 a STRAY EMPTY `~/Joby/Joby`** existed → heuristic picked it → `cd ~/Joby/Joby/Tools/act` FAILED → `itl_software_update` ACT-Update step `[FAIL]` (`cd: /home/itl.service/Joby/Joby/Tools/act/: No such file or directory`). The bug lived in every copy (3 shell heuristics + eFuseGUI candidate lists + a launcher_qt hardcode). Rashad reported it 2026-10-26. **Immediate unblock:** deleted the stray empty `~/Joby/Joby` on maint-itl1 (it was the ONLY PC fleet-wide with it) — the ITL works today regardless. **OPEN follow-up (infra archaeology):** what CREATED that empty dir (dated Apr 14) so it doesn't recur.

**`joby_paths.py` (new, STDLIB-ONLY so GUIs can import it):** one canonical resolver. (1) Honors `$JOBY_DIR` override first — **must be an ABSOLUTE path** (the shell surface does not expand `~`; Python does). (2) Else detects the root by testing which candidate base (`~/Joby/Joby` then `~/Joby`) actually CONTAINS the requested subpath — the TARGET, never the bare parent. (3) FAILS LOUD naming the subpath + bases tried + the fix, never a raw `cd`/`No such file`. Two surfaces, one logic: **Python** `joby_path(subpath)` / `first_joby_path([subpaths])` (raise `JobyPathError`); **shell** `joby_cd(subpath)` / `joby_dir_prefix(subpath)` (emit a snippet); plus `resolve_report()`. Subpath validated by `_SUBPATH_RE.fullmatch`.

**All ad-hoc sites replaced:** `software_update.py` `act_update` (`Tools/act`) + `turn_low_esc_fans` (ESC fan subpath), `all_labs_functions.py` `CMD_ACT_UPGRADE`, `eFuseGUI_28V/60V.py` (also DROPPED the hardcoded `/home/itl.service` → now the running user's `~`; eFuse runs as itl.service on maint so `~`=/home/itl.service), `launcher_qt.py` (DROPPED the `~/Joby/Joby/InverterGUIs` hardcode — which was wrong on scitl2 where InverterGUIs is at `~/Joby/InverterGUIs`; kept its `~/Documents`/`~/InverterGUIs` fallbacks). **SVOps** (`SVOPS_REPO_CANDIDATES` ~/SVOps, ~/Joby/SVOps) deliberately NOT folded — different repo.

**Live-verified facts (2026-10-27):** ACT tools — maint-itl1 `~/Joby/Tools/act`; maint-scitl2/critl + sim-itl1 `~/Joby/Joby/Tools/act`; mcl `~/Joby/Tools/act`. **eFuse jnvt scripts (`sv/jnvt/scripts`) are ABSENT on these PCs** → eFuse falls through to the `blue_sky/.../cmessage_asyncio_scripts` copy. That's NOT a bug: jnvt was the v2-and-earlier location, blue_sky the v3 location; supporting both candidates is intentional SW-version compat (Rashad confirmed).

**Also in PR #33:** `software_load_gui.py` now **imports without tkinter** (guarded `import tkinter` like the existing `act_sdk` degradation; `Notice`/`EngLoadApp` tk-subclasses behind `if _HAVE_TK`; GUI launch still exits with the tkinter hint via `_bootstrap`). Killed the perpetual "known tkinter error" — unit suite now **143 run, 0 errors/failures/skips** (the 6 `test_software_load_gui_esc` logic tests now actually execute). Part of [[itl-software-update-project]]; fleet mechanics [[lab-automation-fleet]]. Built by Ronaldinho, verified by Buffon, I pushed/PR'd/merged/fanned (7/9; scitl1 both on the agent-stop-grace branch, skipped).
