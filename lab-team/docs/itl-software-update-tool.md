# itl_software_update.py — thin ITL orchestrator on the shared engine

Brings **itl1** onto the same software-load engine as the SCITLs without forking it. A thin ITL-specific orchestrator that reuses `software_update.py`'s shared load / report / confirm machinery; the ITL's own power bring-up stays in `run_itl.py`.

## Why a separate file
The ITL differs from the SCITLs in bring-up: BCDM type, ADMe→VSC reset order, PSU dwell. Rather than branch `software_update.py` with ITL special-cases, itl1 gets a thin wrapper. Agreed design: **thin ITL orchestrator + one shared engine**.

## What it does
- Reads the same split config (`lab_configs/itl1/software_update_config_<pilot>.yaml`).
- Runs the shared `act_update` step (maint PC + sim PC over SSH) after the run header and before any load, behind its own y/n confirm (honors `-s`).
- Loads each hardware group through the shared engine's `act` loader with the same per-step y/n prompts and the same results JSON.

## What it does NOT do
Power on/off, PoDL phases, and the ADMe→VSC reset ordering live in `run_itl.py` (including `-fc remote`, which also powers edrg/vscg). `itl_software_update.py` only orchestrates the *software load* on top of an already-powered lab.

## Where it lives
`lab-automation/itl_software_update.py` (on `main`). Kata: `kqtm` / `qsr3` (ITL onboarding, closed). Loads by build tag or `--load-by-build-name` like the SCITLs.
