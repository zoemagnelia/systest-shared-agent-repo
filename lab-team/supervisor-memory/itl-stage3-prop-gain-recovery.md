---
name: itl-stage3-prop-gain-recovery
description: "PROJECT (2026-10-20): recovering the latest itl_prop_gain_half.py (ITL stage-3 inverter init) after the committed copy turned out old; VS Code local-history recovery technique"
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-20T23:38:33.455Z
---

**2026-10-20, urgent from zijun.cheng (Slack):** the stage-3 inverter-init script `itl_prop_gain_half.py` that Rashad committed into **lab-automation** (`lab_configs/itl1/inverter_init/`, commit `96b49ca` "ship the inverter-init scripts in the repo") was an **OLD version**. The latest (described by zijun: **half prop-gain params commented out; VP (port 45452) keeps only hard-stop `(363,517)` Gbx-max-angle + fault-clear `(3,1,True)`; wobble `cal_dict` tables commented as a placeholder**) was **never committed**.

**Root cause / layout:** `run_stage_3.py` (orchestrator, UNCHANGED — just calls `run_init_script("itl_prop_gain_half.py", station)`) runs the REPO copy of the init script (`INIT_SCRIPT_DIR=<repo>/lab_configs/itl1/inverter_init`, PYTHONPATH adds `~/InverterGUIs` for InverterTools). Before the commit, `itl_prop_gain_half.py` lived **untracked** in a DIFFERENT repo — **`~/InverterGUIs` on maint-itl1** (`git@git.na.joby.aero:martin-van-der-geest/InverterGUIs.git`), status `??` (never git-added) → so there is NO committed version anywhere to pull. The live `~/InverterGUIs/itl_prop_gain_half.py` + both repo checkouts were **clobbered with the old version on Oct 15** (a deploy/copy, not an edit).

**maint-itl1 = `itl.service@10.21.132.202`** is the ITL inverter-control PC (runs stage 3, holds `~/InverterGUIs`, reaches inverters on 192.168.144.x). sim-itl1 = `joby@10.21.132.64` only has the old committed checkout copy.

**RECOVERY TECHNIQUE (reusable):** uncommitted files are recoverable from **VS Code local history** on the lab PC: `~/.vscode-server/data/User/History/<hash>/` — each `entries.json` maps the hash dir → the file's `resource` URI + per-snapshot timestamps; the `*.py` files are the saved contents. For this file: dir `644d71c`, **50 snapshots Dec 2025 → Mar 1 2026**. All preserved on the box at **`~/lab-team/recovery/prop_gain_history/`**. Classifier found the operative change (prop-gain commented + VP hard-stop/fault-clear) is identical across the Feb-16→Mar-1 family; they differ only in active wobble `cal_dict` count (8 in the Feb stripped ones, 12 in Mar full-cal). **No snapshot has the wobble commented** — that exact final state died in the clobber (zijun to re-comment by hand).

**STATUS (2026-10-20, PR OPEN):** staged both candidates on maint-itl1 `.../inverter_init/` (`...RECOVERED_2026-02-16.py` stripped-8-wobble + `...RECOVERED_2026-03-01.py` full-cal-12-wobble). **zijun reviewed and said "03-01 looks right" (as-is — so the 12 active wobble/cal tables ARE wanted; my earlier "wobble should be commented" inference was wrong, superseded by his direct review).** Rashad: "use that one." Supervisor committed the 03-01 content over `lab_configs/itl1/inverter_init/itl_prop_gain_half.py` (commit `028089e`, +274/-11) on branch `fix/itl-stage3-prop-gain-recover` → **PR #23** https://git.na.joby.aero/Joby/lab-automation/pull/23 (gh needs `GH_HOST=git.na.joby.aero`). **DONE 2026-10-20: MERGED (squash `3330869`) + DEPLOYED** — ff-pulled on itl1 maint+sim (both HEAD 3330869, live init-script md5 `18f1be02`), staging `RECOVERED_*.py` files removed from maint, both checkouts clean. Legacy `~/InverterGUIs/itl_prop_gain_half.py` deliberately LEFT stale (Rashad: standalone path is dead, stage 3 resolves from lab-automation now). Did NOT run stage 3 / touch inverters (their call). **Recovery complete.**
