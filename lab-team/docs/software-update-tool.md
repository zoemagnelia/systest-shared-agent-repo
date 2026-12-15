# software_update.py — the shared lab software-load engine

Loads lab software for a given build across the SC/CR ITLs and mcl. One engine, driven per lab by `LAB_NAME` + a split config file. The ITL runs it through the thin `itl_software_update.py` wrapper.

## Usage
```
LAB_NAME=scitl2 ./software_update.py -p inhabited -t s4tc-2-b389 -v vft-5.4
LAB_NAME=scitl2 ./software_update.py -p inhabited --load-by-build-name
LAB_NAME=scitl2 ./software_update.py -p remote   -t s4tc-2-b389 --yes --dry
```
- `-p inhabited|remote|mcl` — pilot config; reads `lab_configs/<LAB>/software_update_config_<pilot>.yaml`.
- `-t/--build-tag` — one whole-lab TeamCity tag, **or** `--load-by-build-name` to load by per-LRU build ID/tag.
- `-v/--vft-bridge-tag` — VFT bridge tag (auto-derived from the lab's VFT server if omitted).
- `--dry` — dry run (ping switches/HRRs, dry-load via act, skip sim checkout).
- `-s/--yes` — non-interactive: auto-yes every prompt (the daily scheduler).
- Output: a sectioned `.log` + `results_latest.json` (success, per-step status, failures, load-report URLs, timing).

## Mode auto-adapt
`detect_lab_mode()` reads the sim preset and classifies two axes:
- **power mode** — `4c` (real VSC-Airs + real MDCs) vs `2e` (emulated VSCs + simulated MDCs).
- **flight config** — `inhabited` vs `remote` (VSC Grounds + dual radios).

A `4c`-inhabited start is today's flow. Anything else auto-adapts: load what's native to the start state, **borrow** the other configs for the missing sets, then restore the start state. A 2e start borrows 4c to load the real hardware (stop conflicting sim apps → PoDL/PoE switch + 30 s settle + VSC ping-back → load → restore). Banner: *"Auto Adapt Software Loading ENABLED …"*.

## Remote borrow (scitl2 only)
Gated on `lab_has_remote_config()` — true iff the lab's remote yaml contains the real-VSCG group `vscg_lru_zynq` (scitl2 only). On any non-4c-remote start scitl2 borrows remote:
1. stop the sim dual radios
2. power the real VSCG (`192.168.144.132-134`) + dual radios (`192.168.144.16-19`) via the remote PoDL numbers + run_itl's `-fc remote` power-up (skip_resets)
3. **ping-gate up to 90 s** for the VSCG + radios to ping back *before* the load (warn-on-timeout)
4. load the remote-only groups (sourced from `software_update_config_remote.yaml`)
5. depower + restart the sim radios

The dual **radios** load in maintenance mode (`DualRadioGround` needs it); the **VSCG loads fine in air mode** (a maint flip was tried and reverted after a live scitl2 test).

## `-p remote` is gated
scitl1/critl cannot run full remote (no real VSCG). `-p remote` on them errors out before any action. scitl1's vestigial remote yaml was removed; critl keeps its (`fcc_remote_reload` reads it for the FCC env).

## PoDL safety (qs33)
`podl_launcher_client()` **echoes each pack's read-back voltage** on every push (`before == after`) instead of commanding one, so configuring PoDL routing can never silently energize the lab — the fix for the 2026-09-17 incident (old code hardcoded 665 V + closed the battery switch). Slow voltage droop across repeated runs is the **sim battery discharging under load**, not this push.

## Operator UX
Every major step (act update, each group load, PDIF snapshot, ams-update, …) is a y/n `confirm()` honoring `-s/--yes`. **Ctrl-C** cleanly aborts any prompt (exit 130) and still runs the borrow revert/restore if pressed mid-borrow.

## VSC two-set stale-load — the device-side changeover fix (PR #45, 3v8f)

The VSC boards host **two device sets that answer the same six IPs** (real VSC `144.71-73`, VSCe `200.71-73`, same `vsc_emulator_2p1.bin`, same category/position):

- **Set 1 `scitl_inhabited`** — groups `aircraft_lru_zynq` + `emulator_zynq`; app `VscEmulatorApplicationInceptorsAndAirData.pdif`; selected by the baseline / `jewell_data_real_vsc` PoDL routing.
- **Set 2 `hardware_emulation_inhabited`** — groups `vehicle_sensor_lru` + `vehicle_sensor_emu`; app `VscEmulatorApplicationNormal.pdif`; selected by `jewell_data_config_all_on`.

Because both answer the same IPs, the live set is chosen **only** by the PoDL-FI routing + which PoE group (`adm_boards`/ADME vs `vsc_boards`/VSCe) is powered. The old changeover used a fixed **30 s + one ping** on the shared IPs — but the *stale* boards still answer it, so it false-passed at 0 s. When the swap hadn't completed in 30 s, the next load steps reloaded the **same** boards → one set loaded twice, the other never → it stayed on its old build, and every load still reported success (**silent**; ~31 episodes across scitl1+scitl2 in 2026). The end-of-run USID check is structurally single-set — it only sees whichever set PoDL presents at check time.

**Fix (device-side, two parts):**
1. **`VscChangeoverWatch`** — streams `fping` across all 6 IPs; each IP must **DROP** (≥2 missed pings = old set de-energized) then **RETURN** (≥3 answers = new set booted). All 6 required or the run **aborts loudly**. The PoE/PoDL ordering is mirrored per direction: entering VSCe = `disable ADME → PoDL → enable VSCe`; restoring to ADME reroutes first (`PoDL → disable VSCe → enable ADME`). The borrow path (`set_lab_power_mode`) passes `podl_first=(mode=='4c')` so it mirrors whichever primitive matches its direction.
2. **Per-set USID check** — toggles PoDL to each set and runs a scoped `actDiscover --only-ips --expect-usid` on Set 1 and Set 2 independently, so a stale set **fails the run**.

Confirmed on a real scitl1 load 2026-11-03: all 6 IPs dropped+returned both ways, both sets matched expected USID `0f3d7b4eac457746`, exit 0. The PoDL changeover does produce a clean power **down→up** on the boards (not a gapless reroute), which is what the watch keys on.

## Where it lives
`lab-automation/software_update.py` (on `main`, fanned out to all 9 lab PCs). Kata: `avyx` (auto-adapt), `3xte` (UX + remote gate), `kqtm` (ITL onboarding), `qs33` (PoDL safety), `3v8f` (VSC two-set stale-load fix, PR #45).
