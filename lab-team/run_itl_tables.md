# `run_itl.py` — ITL (itl1) vs SCITL2

## Executive summary

- `run_itl.py` is the IVS bring-up/shutdown launcher: `--stage 4` = controlled shutdown (HVDC off, PoE off, sim stopped/cleaned); `--stage 1` = that **same Stage 4 shutdown first** (unless `-ss`), then a full ramp-up (VeriStand deploy → staged HVDC power-up with voltage verification → sim start → LRU/hardware-emulator power-up → housekeeping).
- Behavior is **entirely config-driven**, not CLI-branched: a per-lab `.env` (`LAB_NAME`, `BCDM_TYPE`) plus `lab_configs/<LAB_NAME>/*` files decide almost everything that differs between labs.
- **`BCDM_TYPE` (`REAL` on itl1 vs `EMULATED` on scitl2) is the single biggest driver of the split**: it gates the pre-flight Always-On-12V disable prompt, two operator hand-confirmations (manual battery step-down/step-up), an early VeriStand-commanded 650V BCDM bootstrap (itl1) vs. a later plain-PoE BCDM-emulator power-up (scitl2), and a post-bootstrap 30s stabilize sleep (itl1 only).
- **Reset-set difference**: `is_scitl_critl_and_piloted` (`LAB_NAME` in `scitl1/scitl2/critl` + mode `4c`) gates a whole `act_reset.py adme→vsc→qi→fcc` sequence that runs on scitl2 but is **entirely absent on itl1** — itl1 has no equivalent LRU-reset step in this script.
- Secondary, lab-specific knobs: itl1's higher pre-shutdown hold voltage (525V vs 520V), itl1-only `dual-radio` PoE group, itl1's fixed per-ESC-bank PoDL-FI values vs scitl2's mode/flight-config-dependent values, and the PSU command-loss dwell-workaround (`POWER_SUPPLY_FIX_ENABLED`) which is **off on itl1, on on scitl2** (`DWELL_TIME=15`).
- Net effect on wall-clock time: scitl2's Stage-1 nominal fixed-wait time is noticeably longer than itl1's, almost entirely due to the PSU dwell-workaround waits and the extra scitl-only `act_reset` gaps (see the cumulative timelines below).

`run_itl.py` (1737 lines) is the IVS bring-up/shutdown launcher run from the sim PC. `--stage 4`
performs a controlled shutdown (HVDC battery switch off, ramp DC voltage down, power off PoE
groups, stop/clean the sim). `--stage 1` runs the **same Stage 4 shutdown first** (unless
`-ss/--skip-shutdown`), then the full bring-up: deploy/verify VeriStand, ramp HVDC power in
stages with voltage verification, configure and start the simulation, power up LRUs/hardware
emulators in a specific order (with lab-specific reset steps), then a tail of housekeeping
(ESC/BCDM CBIT resets, ARP table refresh, optional HRR reboot, USID lookup).

Almost none of this branches on a CLI flag for lab identity — it's **entirely config-driven**:
`run_itl.py` reads `LAB_NAME` and `BCDM_TYPE` (`REAL`|`EMULATED`) from a per-lab `.env`
(`load_dotenv()`, `run_itl.py:960`) sitting next to the script on each sim PC, and loads
`lab_configs/<LAB_NAME>/*` (podl_fi_config.yaml, attach_net.sh, setupSimWindows.sh,
ethers_sim_pc) for the lab-specific pieces. The CLI flags (`-m/--mode`, `-fc/--flight-config`,
`-hs/--host-sim`, `--hrr-reboot`, etc.) are the same across labs; it's the `.env` + these flags
together that produce the actual behavior difference between ITL and SCITL2.

**Values below are LIVE**, read from each sim PC's actual `.env` on 2026-09-10 (itl1's sim PC,
though generator-powered, was reachable — no inference needed):

| Var | itl1 | scitl2 |
|---|---|---|
| `LAB_NAME` | `itl1` | `scitl2` |
| `BCDM_TYPE` | `REAL` | `EMULATED` |
| `PODL_FI` | `True` | `True` |
| `POWER_SUPPLY_FIX_ENABLED` | `False` | `True` |
| `DWELL_TIME` | `0` | `15` |
| `HRRS` (4th entry → `--hrr-reboot`'s exec index / `hrr-exec` index) | `HRR-155a,HRR-156a,HRR-93a,HRR-1125e,HRR-1125f` → index `1125` | `HRR-306a,HRR-307a,HRR-298a,HRR-1208e,HRR-1208f` → index `1208` |
| `HRR_WORKSPACE` | `labs-di` | `labs-di` |
| `VERISTAND_IP` | `10.21.128.16` | `10.1.187.96:8080` |
| `MAINTENANCE_PC_IP` | `10.21.132.202` | `10.1.187.202` |

(Aside: itl1's `.env` also sets `HRR_EXEC_ID=1125`, but `run_itl.py` never reads that var —
it derives the same exec index itself from `HRRS`'s 4th comma-separated entry, `run_itl.py:1619-1624`.
Also: the `HRR_WORKSPACE` code comment at `run_itl.py:1626-1629` says "only scitl1 has migrated to
labs-di so far", but both itl1's and scitl2's live `.env` already set `HRR_WORKSPACE=labs-di` —
noted as-observed, not resolved further here.)

---

## Cumulative timeline (t=0 at script start)

Nominal happy-path run: `--stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited`,
leading Stage 4 shutdown included (no `-ss`), **lab was ON** before the shutdown, both voltage
verifies (alarm + HVDC) pass on the **first** attempt, operator responds to every prompt
**instantly**, **no `--hrr-reboot`**. Assumes an interactive run with `$DISPLAY` set (the
doc's own "standard run" example implies this — it's what gates `setupSimWindows.sh`/`hrr-exec`
launch, and it also means every `launch_shell(...)` call, `wait=True` or not, just opens a
gnome-terminal and returns immediately rather than blocking — `run_itl.py:918-945` — so none of
the `act_reset.py`/`turn_low_esc_fans.py`/CBIT-reset launches add fixed-clock time either way).

`t=+Ns` marks when a step **starts**. Only `time.sleep()` / `elapsed_sleep_progress()` /
`countdown()` / `psu_wait()` calls that actually fire are counted on the clock. Every step also
does variable-duration work (an HTTP GET/POST to VeriStand, a switch PoE API call, an SSH hop,
an SLL call) — marked **~variable** and excluded from the clock, per the instructions, but
called out so the "nominal" total isn't mistaken for a real-world guarantee. Operator prompts
are marked ⏳ **variable** (0s contribution here only because the scenario stipulates an instant
response).

`psu_wait(label)` (`run_itl.py:382-398`) is a no-op when `POWER_SUPPLY_FIX_ENABLED=False`
(itl1) — always **0s**. When enabled (scitl2, `DWELL_TIME=15`), it waits only the *remaining*
time since the last `mark_psu_op()` call, so consecutive `psu_wait()`s can be 15s, less, or 0s
("already settled") depending on how much fixed-wait time has elapsed since the last PSU command
— each occurrence below is computed against that rule, not assumed to always cost the full 15s.

### ITL timeline

| t (start) | Step | run_itl.py | Fixed wait |
|---|---|---|---|
| +0s | Pre-flight: disable Always-On-12V (`BCDM_TYPE==REAL`), then **⏳ "Press Enter to continue with Stage 4 shutdown..."** | :1000-1002 | ⏳ variable (0s, instant per scenario) |
| +0s | Stage 4: read voltages (~variable GET), hold at **525V** (itl1's real-supply margin) | :1043-1068 | ~variable |
| +0s | Battery switch OFF, POST | :1086-1087 | ~variable |
| +0s | **"Wait for ESCs to power down"** | :1088 | **7s** → +7s |
| +7s | ⏳ "Are ESCs now off?" / ⏳ "Step all battery down" (itl1-only 2nd prompt) | :1092, :1095 | ⏳ variable (0s) |
| +7s | Command 2V; `perform_shutdown()`: disable PoE ×4, stop+clean sim | :1101-1103, :639-684 | ~variable |
| +7s | Stage 1 begins: `start_sim_lab_launcher()` | :1114 | ~variable |
| +7s | VeriStand deploy-wait loop (already deployed → breaks immediately) | :1121-1155 | ~variable (0s if already deployed) |
| +7s | PSU pre-check/priming block | :1162-1204 | **skipped** (`POWER_SUPPLY_FIX_ENABLED=False`) |
| +7s | `psu_wait` "commanding alarm voltage (25V)" — no-op | :1210 | 0s |
| +7s | Command 25V (no `battery_switch`, REAL) | :1211-1214 | ~variable |
| +7s | Priming block skipped → **"Wait for audible alarm"** | :1245 | **7s** → +14s |
| +14s | Verify alarm 24–27V: `psu_wait` no-op, GET, pass on attempt 1/5 | :724-768 | 0s |
| +14s | Enable `adm_boards` PoE | :1257 | ~variable |
| +14s | HVDC bootstrap (`BCDM_TYPE==REAL`): ⏳ "Hit ENTER after manual step up all battery to 650V", command 650V+bootstrap | :1266-1281 | ⏳ variable (0s) + ~variable |
| +14s | **"Waiting for BCDMs to bootstrap"** | :1284 | **43s** → +57s |
| +57s | PoDL-FI config (itl1 per-ESC-bank values), POST, `time.sleep(5)` | :1289-1365 | **5s** → +62s |
| +62s | `psu_wait` "commanding HVDC (650V)" — no-op | :1376 | 0s |
| +62s | Command 650V, POST | :1377-1379 | ~variable |
| +62s | **"Waiting for V3 Battery Summation"** | :1381 | **2s** → +64s |
| +64s | `battery_switch=True`, POST | :1382-1383 | ~variable |
| +64s | **"Waiting for power supply output to stabilize"** | :1384 | **5s** → +69s |
| +69s | **"Waiting for ESCs to boot and provide PoDL output"** | :1390 | **20s** → +89s |
| +89s | (`--hrr-reboot` not used — skipped) | :1401-1403 | — |
| +89s | Verify HVDC 640–660V: `psu_wait` no-op, GET, pass on attempt 1/5 | :724-768 | 0s |
| +89s | Disable bootstrap flag, POST; **`BCDM_TYPE==REAL`: extra stabilize sleep** | :1416-1422 | **30s** → +119s |
| +119s | Configure SIM: `set_preset`, `configure_simulations()`, `attach_net.sh` | :1435-1457 | ~variable |
| +119s | `start_simulations()`; `$DISPLAY` set → **sleep before X-Plane windows** | :1467-1476 | **5s** → +124s |
| +124s | (launch `setupSimWindows.sh`, non-blocking) | :1477 | ~variable |
| +124s | Emulated-BCDM power-up block | :1487-1490 | **skipped** (`BCDM_TYPE==REAL`) |
| +124s | `enable_group('erg')`; mode `4c` → `disable_group('vsc_boards')` | :1496-1506 | ~variable |
| +124s | **"Waiting"** (pre-flight-config) | :1509 | **30s** → +154s |
| +154s | `-fc inhabited`: `enable_group('inv_boards')` | :1528-1529 | ~variable |
| +154s | **inv_boards wait** | :1530 | **45s** → +199s |
| +199s | itl1-only: `enable_group('dual-radio')` | :1531-1532 | ~variable |
| +199s | `is_scitl_critl_and_piloted` = **False for itl1** → adme/vsc/qi reset block skipped entirely | :1553-1562 | — |
| +199s | `enable_group('vnc_boards')` (no `fcc` reset — itl1 not in the SCITL/CRITL set) | :1564-1567 | ~variable |
| +199s | **Final wait** | :1579 | **42s** → +241s |
| +241s | `actDiscover.py` + USID read (maint PC, SSH); HRR data-pipeline launch (non-blocking) | :1585-1646 | ~variable |
| +241s | ESC fan control: `LAB_NAME==itl1` + `BCDM_TYPE==REAL` → `act_reset.py bcdm` (non-blocking terminal) | :1672-1676 | ~variable |
| +241s | Set sim-PC `netA-air`/`netB-air` MAC | :1682-1683 | ~variable |
| +241s | **MAC/ARP sleep** | :1684 | **5s** → +246s |
| +246s | `arp -f ethers_sim_pc` | :1685-1686 | ~variable |
| +246s | Latched CBIT reset (ESC+BCDM), non-blocking terminal | :1693-1704 | ~variable |
| +246s | **CBIT reset gap** | :1708 | **5s** → +251s |
| +251s | Repeat BCDM CBIT reset (non-blocking); (`--hrr-reboot` verify skipped); print summary, log `turn_on` | :1709-1734 | ~variable |

**ITL nominal total fixed-wait time: 251s (≈ 4m 11s).**

### SCITL2 timeline

| t (start) | Step | run_itl.py | Fixed wait |
|---|---|---|---|
| +0s | Pre-flight Always-On-12V step **skipped** (`BCDM_TYPE=EMULATED`) | :1000 | — |
| +0s | Stage 4: read voltages (~variable GET), hold at **520V** | :1043-1068 | ~variable |
| +0s | Battery switch OFF, POST | :1086-1087 | ~variable |
| +0s | **"Wait for ESCs to power down"** | :1088 | **7s** → +7s |
| +7s | Confirmation prompts skipped (`BCDM_TYPE!=REAL`) | :1091 | — |
| +7s | Command 2V; `perform_shutdown()`: disable PoE ×4, stop+clean sim | :1101-1103, :639-684 | ~variable |
| +7s | Stage 1 begins: `start_sim_lab_launcher()`; VeriStand deploy-wait (already deployed) | :1114-1155 | ~variable |
| +7s | PSU pre-check: `psu_wait` "pre-check read" — no prior mark, no-op | :1166 | 0s |
| +7s | GET pre-check voltages; `mark_psu_op()` | :1168-1169 | ~variable |
| +7s | `psu_wait` **"clearing command"** — fresh mark → full dwell | :1179 | **15s** → +22s |
| +22s | Command 1.97V, `mark_psu_op()` | :1180-1181 | ~variable |
| +22s | `psu_wait` **"confirming 2V settled"** — fresh mark → full dwell | :1182 | **15s** → +37s |
| +37s | GET settle read (no new mark) | :1184-1195 | ~variable |
| +37s | `psu_wait` "stepping to 10V" — dwell already consumed by the previous wait → **already settled** | :1202 | 0s |
| +37s | Command 10V, `mark_psu_op()` | :1203-1204 | ~variable |
| +37s | `psu_wait` **"commanding alarm voltage (25V)"** — fresh mark → full dwell | :1210 | **15s** → +52s |
| +52s | Command 25V + `battery_switch=True` (EMULATED), `mark_psu_op()` | :1211-1215 | ~variable |
| +52s | Priming: **"prime read" countdown** | :1222 | **5s** → +57s |
| +57s | GET prime read (expected low), `mark_psu_op()`; command 2V, `mark_psu_op()` | :1224-1236 | ~variable |
| +57s | `psu_wait` **"prime 2V reset"** — fresh mark → full dwell | :1237 | **15s** → +72s |
| +72s | Command 25V + switch=True, `mark_psu_op()` | :1238-1242 | ~variable |
| +72s | Verify alarm 24–27V, attempt 1/5: `psu_wait` **"settling before read"** — fresh mark → full dwell | :724 | **15s** → +87s |
| +87s | GET, pass on attempt 1/5, `mark_psu_op()` | :726-768 | ~variable |
| +87s | Enable `adm_boards` PoE | :1257 | ~variable |
| +87s | HVDC bootstrap block **skipped** (`BCDM_TYPE!=REAL`) | :1266 | — |
| +87s | PoDL-FI config (scitl2 mode/flight-config values), POST, `time.sleep(5)` | :1289-1365 | **5s** → +92s |
| +92s | `psu_wait` **"commanding HVDC (650V)"** — 5s already elapsed since last mark → partial dwell | :1376 | **10s** → +102s |
| +102s | Command 650V, POST, `mark_psu_op()` | :1377-1379 | ~variable |
| +102s | **"Waiting for V3 Battery Summation"** | :1381 | **2s** → +104s |
| +104s | `battery_switch=True`, POST | :1382-1383 | ~variable |
| +104s | **"Waiting for power supply output to stabilize"** | :1384 | **5s** → +109s |
| +109s | **"Waiting for ESCs to boot and provide PoDL output"** | :1390 | **20s** → +129s |
| +129s | (`--hrr-reboot` not used — skipped) | :1401-1403 | — |
| +129s | Verify HVDC 640–660V, attempt 1/5: `psu_wait` — 27s already elapsed since last mark (≥15s dwell) → **already settled** | :724 | 0s |
| +129s | GET, pass on attempt 1/5 | :726-768 | ~variable |
| +129s | Disable bootstrap flag, POST — **no extra stabilize sleep** (`BCDM_TYPE!=REAL`) | :1416-1420 | — |
| +129s | Configure SIM: `set_preset`, `configure_simulations()`, `attach_net.sh` (mostly commented out on scitl2) | :1435-1457 | ~variable |
| +129s | `start_simulations()`; `$DISPLAY` set → **sleep before X-Plane windows** | :1467-1476 | **5s** → +134s |
| +134s | (launch `setupSimWindows.sh`, non-blocking) | :1477 | ~variable |
| +134s | Emulated-BCDM power-up: `enable_group('bcdm_boards')` | :1487-1489 | ~variable |
| +134s | **"Waiting for BCDM emulators to boot"** | :1490 | **15s** → +149s |
| +149s | `enable_group('erg')`; mode `4c` → `disable_group('vsc_boards')` | :1496-1506 | ~variable |
| +149s | **"Waiting"** (pre-flight-config) | :1509 | **30s** → +179s |
| +179s | `-fc inhabited`: `enable_group('inv_boards')` (no `dual-radio` — itl1-only) | :1528-1529 | ~variable |
| +179s | **inv_boards wait** | :1530 | **45s** → +224s |
| +224s | `is_scitl_critl_and_piloted` = **True** → `launch_act_reset('adme')` (non-blocking terminal) | :1553-1556 | ~variable |
| +224s | **adme reset gap** | :1557 | **10s** → +234s |
| +234s | `launch_act_reset('vsc')` (non-blocking) | :1559 | ~variable |
| +234s | **vsc reset gap** | :1560 | **20s** → +254s |
| +254s | `launch_act_reset('qi')` (non-blocking) | :1561 | ~variable |
| +254s | **qi reset gap** | :1562 | **35s** → +289s |
| +289s | `enable_group('vnc_boards')`; `launch_act_reset('fcc')` (non-blocking) | :1564-1567 | ~variable |
| +289s | **Final wait** | :1579 | **42s** → +331s |
| +331s | `actDiscover.py` + USID read (maint PC, SSH); HRR data-pipeline launch (non-blocking) | :1585-1646 | ~variable |
| +331s | ESC fan control: `LAB_NAME!=itl1` → `turn_low_esc_fans.py` (non-blocking terminal — `wait=True` only blocks headless) | :1662-1670 | ~variable |
| +331s | Set sim-PC `netA-air`/`netB-air` MAC | :1682-1683 | ~variable |
| +331s | **MAC/ARP sleep** | :1684 | **5s** → +336s |
| +336s | `arp -f ethers_sim_pc` | :1685-1686 | ~variable |
| +336s | Latched CBIT reset (ESC+BCDM), non-blocking terminal | :1693-1704 | ~variable |
| +336s | **CBIT reset gap** | :1708 | **5s** → +341s |
| +341s | Repeat BCDM CBIT reset (non-blocking); (`--hrr-reboot` verify skipped); print summary, log `turn_on` | :1709-1734 | ~variable |

**SCITL2 nominal total fixed-wait time: 341s (≈ 5m 41s).**

The 90s gap between the two totals (341 − 251) is exactly: **scitl2-only waits total 170s** — the PSU pre-check block (30s: 15+15, "stepping to 10V" settles to 0), the "commanding alarm voltage" dwell (15s), the priming block (20s: 5+15), the alarm-verify settling dwell (15s), the "commanding HVDC" dwell (10s, partially pre-settled), the BCDM-emulator boot wait (15s), and the scitl-only `act_reset` gaps (adme 10s + vsc 20s + qi 35s = 65s) — **minus itl1-only waits totaling 80s** — the fixed 7s "audible alarm" wait itl1 takes instead of priming, the 43s BCDM bootstrap wait, and the 30s post-bootstrap stabilize sleep. `170 − 80 = 90`.

---

## Table 1 — ITL (itl1), standard Stage 1 run

`run_itl.py --stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited`
(the documented "standard run" example, `run_itl.py:409-410`). itl1 only runs mode `4c`
(piloted) with real hardware — mode `2e`/automation and `-fc remote` are SCITL/CRITL-oriented
paths in this script (see differences list).

| Step | What happens on ITL |
|---|---|
| Pre-flight (`BCDM_TYPE==REAL` only) | `disable_always_on_12v()` sets `S2_12VoltEnable=False` via `push_tuning_param.py` on the maint PC, then **prompts "Press Enter to continue with Stage 4 shutdown..."** (`run_itl.py:1000-1002`) |
| Leading Stage 4 shutdown (skipped with `-ss`) | Read VeriStand voltages; if any channel >400V, **hold at 525V** (itl1's real supplies get a higher margin than emulated labs' 520V, `run_itl.py:1067`) before switch-off; else already off |
| | Battery switch → OFF, POST, wait 7s |
| | If lab was ON (`BCDM_TYPE==REAL`): confirm "Are ESCs now off?", **then itl1-only: confirm "Step all battery down"** (manual operator step, `run_itl.py:1093-1095`) |
| | Command 2V; `perform_shutdown()`: disable PoE (`all_lru_boards`, `edrg`, `vscg`, `adm_boards`); stop+clean sim (unless `-f`/fast-restart); kill `hrr-exec` if the marker file exists |
| Stage 1 bring-up begins | `start_sim_lab_launcher()` — start/confirm SLL running, capture build tag |
| | Wait ≤120s for VeriStand `Deployed=true` |
| PSU pre-check/priming | **Skipped** — `POWER_SUPPLY_FIX_ENABLED=False` on itl1 |
| Alarm voltage | Command 25V. **`battery_switch` NOT set here** (only set for `EMULATED`, `run_itl.py:1211-1214`) |
| | Fixed 7s wait (no priming, fix disabled) |
| Verify alarm voltage (24–27V) | 5 retries; fixed escalating waits (5/10/15/20s) — no dwell-throttling (fix disabled). Abort → Stage 4 shutdown on failure |
| Enable ADM emulator boards | PoE `enable_group('adm_boards')` |
| HVDC bootstrap (`BCDM_TYPE==REAL` block) | **Runs on itl1.** Operator confirms **"Hit ENTER after manual step up all battery to 650V"** (real supplies are manually stepped, `run_itl.py:1271-1275`), then command 650V + `bootstrap=True, logging=True`; wait 43s for BCDMs to bootstrap over PoDL |
| PoDL-FI config (`PODL_FI==True`) | Loads `lab_configs/itl1/podl_fi_config.yaml`. **itl1-only per-ESC-bank values** (b1/b2/b3 = blue banks, g1/g2/g3 = green banks) — same 6 values regardless of `--mode`/`-fc` (`run_itl.py:1296-1304`) |
| HVDC power-up | Command 650V; wait 2s; `battery_switch=True`; wait 5s |
| Wait for ESC boot | Fixed 20s |
| `--hrr-reboot` (optional flag, same on both labs) | Wait ≤90s per HRR for network reachability via maint PC, then `sudo reboot` each (Blue/Green); boot_id recorded for later verification |
| Verify HVDC (640–660V) | 5 retries; abort → Stage 4 shutdown on failure |
| Disable bootstrap flag | POST `bootstrap=False`. **`BCDM_TYPE==REAL`: extra 30s "stabilize" sleep** (`run_itl.py:1420-1422`) |
| Configure SIM | `sim.set_preset(...)`, `sim.configure_simulations()`, then run `lab_configs/itl1/attach_net.sh` — **attaches real physical NICs** (`enp65s0f0/f1`, `enp66s0f0/f1`) to the `netA-air`/`netB-air`/`net-he`/`net-sim` bridges |
| Start SIM | `sim.start_simulations()`; if `$DISPLAY` set, run `lab_configs/itl1/setupSimWindows.sh` |
| Emulated BCDM power-up | **Skipped** — this block only runs for `BCDM_TYPE==EMULATED` (itl1's BCDMs were already bootstrapped for real above) |
| Ground HW / LRU PoE + resets | `enable_group('erg')`. Mode `4c` (piloted) → `disable_group('vsc_boards')`. `-fc inhabited` → `enable_group('inv_boards')`, wait 45s, **then itl1-only: `enable_group('dual-radio')`** (`run_itl.py:1531-1532`) |
| | `is_scitl_critl_and_piloted` is **False for itl1** (`LAB_NAME` not in `scitl1/scitl2/critl`) → **all the `act_reset.py adme/vsc/qi/fcc` calls in this block are skipped entirely** on itl1 |
| | `enable_group('vnc_boards')` (unconditional) |
| Wait | Fixed 42s |
| Discover / USID | `actDiscover.py -e --csv` run on maint PC; read `usid_log.yaml` from maint PC for the current USID |
| HRR data-pipeline launch | If `HRRS`'s 4th entry parses to an int (itl1: `1125`) **and** `$DISPLAY` set → launch `hrr-exec ... --workspace labs-di ... up` in a terminal |
| ESC fan control | **`LAB_NAME==itl1` branch: skips `turn_low_esc_fans.py` entirely.** Since `BCDM_TYPE==REAL`, instead runs **`act_reset.py bcdm`** on the maint PC (`run_itl.py:1672-1676`) |
| Sim PC MAC/ARP refresh | Set `netA-air`/`netB-air` MAC to `02:42:C0:A8:90:F0`/`91:F0`; `arp -f lab_configs/itl1/ethers_sim_pc` |
| Latched CBIT reset | `act reset-bit-latches` for the 6 ESC switch IPs + 4 BCDM switch IPs on maint PC; repeat BCDM-only reset after 5s |
| `--hrr-reboot` verify | Poll each HRR (≤90s) for a changed boot_id; report reboot confirmed/unconfirmed |
| Done | Print build tag + USID; log `turn_on` event |

## Table 2 — SCITL2, standard Stage 1 run

Same command form, `-fc inhabited --mode 4c` (SCITL2 also supports `2e`/automation and
`-fc remote`, which change several of the branches below — see differences list).

| Step | What happens on SCITL2 |
|---|---|
| Pre-flight (`BCDM_TYPE==REAL` only) | **Skipped entirely** — `BCDM_TYPE=EMULATED` on scitl2, so `run_itl.py:1000`'s condition is false: no `disable_always_on_12v()` call, no "Press Enter" prompt |
| Leading Stage 4 shutdown (skipped with `-ss`) | Read VeriStand voltages; if any channel >400V, hold at **520V** (not itl1's 525V) before switch-off |
| | Battery switch → OFF, POST, wait 7s |
| | Confirmation prompts ("Are ESCs off?" / "step battery down") are gated on `BCDM_TYPE==REAL` — **skipped on scitl2** |
| | Command 2V; `perform_shutdown()`: same PoE-disable / sim stop+clean / `hrr-exec` kill as itl1 |
| Stage 1 bring-up begins | Same: `start_sim_lab_launcher()`, wait ≤120s for `Deployed=true` |
| PSU pre-check/priming | **Runs** — `POWER_SUPPLY_FIX_ENABLED=True`, `DWELL_TIME=15`. Reads current voltages, clears to 1.97V (forces a fresh on-change SCPI frame), confirms settle, then steps to 10V before the 25V command (`run_itl.py:1162-1204`) — works around a VeriStand bug where a lost TCP frame permanently drops a setpoint |
| Alarm voltage | Command 25V **with `battery_switch=True`** (set here because `BCDM_TYPE==EMULATED`, `run_itl.py:1211-1212`) |
| | Priming cycle runs (fix enabled): quick read, reset to 2V, dwell-wait, re-command 25V — before the real verify loop starts |
| Verify alarm voltage (24–27V) | 5 retries; **dwell-throttled**: every retry resets to 2V then re-commands, paced by `psu_wait()`/`DWELL_TIME=15` rather than fixed sleeps. Abort → Stage 4 shutdown on failure |
| Enable ADM emulator boards | Same `enable_group('adm_boards')` |
| HVDC bootstrap (`BCDM_TYPE==REAL` block) | **Entirely skipped** on scitl2 (`os.getenv('BCDM_TYPE') == 'REAL'` is false) — no manual-step confirmation, no 650V bootstrap command, no 43s wait here |
| PoDL-FI config (`PODL_FI==True`) | Loads `lab_configs/scitl2/podl_fi_config.yaml` (different key set: `..._all_off/_all_on/_real_vsc_real_mdc/_real_vsc/_ethrad_off/...`). For mode `4c` + `-fc inhabited`: uses `jewell_data_real_vsc_real_mdc` (most channels) / `jewell_data_real_vsc_real_ethrad` (esc3/esc6) — mode/flight_config-dependent, unlike itl1's fixed set (`run_itl.py:1315-1337`) |
| HVDC power-up | Same: 650V, wait 2s, `battery_switch=True`, wait 5s |
| Wait for ESC boot | Same fixed 20s |
| `--hrr-reboot` (optional, same mechanism) | Identical to itl1 |
| Verify HVDC (640–660V) | Same 5-retry verify, but dwell-throttled retries per `POWER_SUPPLY_FIX_ENABLED` rather than fixed waits |
| Disable bootstrap flag | POST `bootstrap=False`. **No extra 30s sleep** — that's gated on `BCDM_TYPE==REAL` |
| Configure SIM | Same `set_preset`/`configure_simulations()`, then `lab_configs/scitl2/attach_net.sh` — **on scitl2 this is almost entirely commented out** (legacy NIC-attach lines disabled); the one live line adds `192.168.200.144/24` to `net-he` |
| Start SIM | Same; if `$DISPLAY`, runs `lab_configs/scitl2/setupSimWindows.sh` (its own, shorter script) |
| Emulated BCDM power-up | **Runs on scitl2** (`BCDM_TYPE==EMULATED`): `enable_group('bcdm_boards')`, wait 15s — this is scitl2's equivalent of itl1's earlier real-BCDM bootstrap step, but happens later in the sequence and via PoE instead of a VeriStand bootstrap command |
| Ground HW / LRU PoE + resets | `enable_group('erg')`; mode `4c` → `disable_group('vsc_boards')`. `-fc inhabited` → `enable_group('inv_boards')`, wait 45s. **No `dual-radio` group enable** (that's itl1-only) |
| | `is_scitl_critl_and_piloted` is **True** (`LAB_NAME='scitl2'` and `mode=='4c'`) → **runs the SCITL/CRITL reset order**: `act_reset.py adme`, wait 10s; `act_reset.py vsc`, wait 20s; `act_reset.py qi`, wait 35s (all via SSH to maint PC, non-blocking `launch_shell`) |
| | `enable_group('vnc_boards')` (unconditional) |
| | **After** vnc_boards: `act_reset.py fcc` (only for `is_scitl_critl_and_piloted`) |
| Wait | Same fixed 42s |
| Discover / USID | Identical mechanism (maint PC SSH) |
| HRR data-pipeline launch | Same gating; scitl2's `HRRS` 4th entry → exec index `1208` |
| ESC fan control | **`LAB_NAME != 'itl1'` branch**: runs `turn_low_esc_fans.py --build-tag ... --usid ...` on the maint PC (waits for completion) — the `act_reset.py bcdm` alternative path is itl1-only |
| Sim PC MAC/ARP refresh | Same mechanism, `lab_configs/scitl2/ethers_sim_pc` |
| Latched CBIT reset | Identical mechanism/IP list, both labs |
| `--hrr-reboot` verify | Identical |
| Done | Print build tag + USID; log `turn_on` event |

---

## Key differences: ITL vs SCITL2

- **Real vs emulated BCDM hardware (`BCDM_TYPE`) drives most of the divergence**: itl1 (`REAL`) bootstraps its BCDMs via a VeriStand-commanded 650V step *early*, with two manual operator confirmations (step-down before shutdown, step-up to 650V before bootstrap) and an extra 30s post-bootstrap stabilize wait; scitl2 (`EMULATED`) skips all of that and instead powers its BCDM *emulator* boards via a plain PoE `enable_group('bcdm_boards')` call later in the sequence (`run_itl.py:1266-1284` vs `:1487-1490`).
- **Reset-set order**: `is_scitl_critl_and_piloted` (`run_itl.py:1524`) gates a whole block of `act_reset.py` calls (`adme` → `vsc` → `qi`, then `fcc` after VNC power-up) that runs for scitl1/scitl2/critl but is **completely skipped for itl1** regardless of mode or flight-config — itl1 has no equivalent LRU-reset step in this script.
- **PSU command-loss workaround** (`POWER_SUPPLY_FIX_ENABLED`/`DWELL_TIME`, only relevant with `BCDM_TYPE`-independent VeriStand-deployment quirk): **on** for scitl2 (dwell-throttled retries, pre-check/priming steps before the 25V command), **off** for itl1 (fixed-delay retries, no priming) — per the `.env` comment, itl1 isn't on the affected VeriStand deployment.
- **HRR reboot** (`--hrr-reboot` CLI flag): identical mechanism on both labs; only the target boot_id/exec index differs (from each lab's `HRRS`/.env).
- **LAB_NAME-gated steps**: itl1-only — the pre-flight Always-On-12V disable + confirm prompt (`BCDM_TYPE==REAL` gated, itl1's actual state), itl1's higher 525V pre-shutdown hold voltage, the manual battery step-down/step-up confirmations, per-ESC-bank PoDL-FI values (vs scitl2's mode/flight-config-based values), the extra `dual-radio` PoE group enable, and routing ESC-fan-control to `act_reset.py bcdm` instead of `turn_low_esc_fans.py`.
- **Sim/attach_net.sh differences**: itl1's `attach_net.sh` actively attaches real physical NICs (`enp65s0f0/f1`, `enp66s0f0/f1`) to the flight-network bridges; scitl2's is almost entirely commented out (mostly legacy/manual notes), with one live line adding an IP to `net-he` — reflecting itl1's dedicated hardware sim-PC uplink vs scitl2's more virtualized setup.
- **VeriStand/SLL**: `start_sim_lab_launcher()`/`SimController` (`sim_control.controller`) usage is identical code on both labs — the only difference is each lab's own `VERISTAND_IP` endpoint and (per the `.env`) itl1 additionally defines a separate `VERISTAND_PC_IP`/`VERISTAND_PC_USER` (a distinct VeriStand host), which scitl2's `.env` does not set — though `run_itl.py` itself only ever reads `VERISTAND_IP` for its HTTP calls, not those PC-identity vars.
- **Mode 2e / `-fc remote`** (not exercised in the "standard" table above, but present in the script): only reachable in practice on scitl1/scitl2/critl-style labs — the `-fc remote` branch's `is_scitl_critl_and_piloted` pre-VSC `adme` reset (`run_itl.py:1540-1544`) and the mode-`2e` `vsc_boards`/`adm_boards` swap apply the same way regardless of `LAB_NAME`, but itl1's fixed PoDL-FI values (keyed only off `LAB_NAME==itl1`, not mode/flight-config) mean itl1's PoDL-FI behavior doesn't change between inhabited/remote/automation the way scitl2's does.

All `.env`-derived facts above were read live from both sim PCs on 2026-09-10 — no inference was needed (itl1's sim PC, though generator-powered and possibly off, was reachable at the time of this analysis).
