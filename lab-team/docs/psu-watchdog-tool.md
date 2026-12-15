# psu_watchdog.py — autonomous PSU Modbus-port recovery watchdog

**One line:** runs on the sim PC and continuously watches the per-port **Modbus Rx rate** on the 4 power-supply switch ports; when a port's comms degrade it **bounces the switch port** and **re-drives the supply's voltage as an on-change frame**, restoring the link without a physical re-plug. The active counterpart to the read-only `psu-portwatch.py` monitor.

Lives at `~/Documents/lab-automation/psu_watchdog.py` — **deployed and armed on the scitl1 / scitl2 / critl sim PCs**. Renamed from `fix_power_supplies.py` (PR #56 rename, PR #57 content; the `fix_psu` log/state dir name was kept). Tracked in **Kata lab-team#b7yd**.

## Why it exists

b7yd: the PSU ports flap / degrade (100FDx on 10GBASE-T SmartRate, FCS errors, "no connection") and a physical re-plug clears it. `psu-portwatch.py` builds the durable *record* of flaps; this tool closes the loop by *recovering automatically*.

The catch that shapes the whole design: this VeriStand deployment only transmits SCPI setpoints **on change**. So bouncing the switch port restores the link, but the supply keeps its **stale** value until something commands a *different* one — which is why recovery isn't just a bounce, it's a bounce **plus a voltage nudge**.

## Where it runs

On the **sim PC** — the one host that can reach *both* the Aruba switch REST API (to bounce a port) and the VeriStand webservice (to re-command voltage). An **allowlist guard** in `main()` refuses to run on any lab not in the table below, so it can never mis-target: **scitl1 / scitl2 / critl only; itl and mcl are excluded by design.**

## What it does (per scan)

1. Read the per-port Modbus **Rx rate** on the 4 PSU switch ports (via switch REST).
2. Flag a port **degraded** when its rate is `≤ 14 pkts/s` **or** `< 60%` of the peer median (healthy ≈ 20), with the peer median `≥ 16` so it only judges when the lab is actually commanding — for **2 consecutive scans**.
3. If **≥ 1 healthy peer** remains (per-port regime):
   1. **Bounce** the port — REST `interface disable`, 5 s, `enable` — then wait **45 s** for link + Modbus to re-establish.
   2. **Re-command voltage as a CHANGE** — nudge ±1 V, wait 4 s, restore — forcing a fresh on-change SCPI frame so the recovered supply actually takes its setpoint.
   3. Re-scan and log `recovered` / `still-degraded`.
4. If **0 healthy peers** (all 4 down together) → **systemic** (a building power blip / lab power-cycle): log it and **do not act**.

## Safety

- **Dry-run by default.** Nothing is actuated unless `--arm` is passed (the production cron passes `--arm`); dry-run logs exactly what it *would* have done.
- **Systemic guard** (`MIN_HEALTHY_PEERS`): if most/all ports drop together it logs `systemic` and waits — it never bounce-storms a common-mode outage.
- **Voltage POST preserves `battery_switch` + `deploy`** (read-then-echo), so a recovery command can never open the contactor or collapse the rails mid-test.
- **Per-port cooldown** (15 min) + **max 3 attempts / rolling hour** → gives up and flags `needs-manual` rather than fighting a genuinely dead supply.

## Config (constants)

| | |
|---|---|
| `RATE_ABS_MAX` | 14 pkts/s — at/under = suspect (healthy ≈ 20) |
| `RATE_ACTIVE_FLOOR` | 16 — peer median must be ≥ this to judge |
| `RATE_FRAC` | 0.6 — flag if a port is < 60% of peer median |
| `PERSIST` | 2 — consecutive degraded scans before acting |
| `MIN_HEALTHY_PEERS` | 1 — ≥1 healthy = act; 0 = systemic, no act |
| `NUDGE_V` | 1.0 V — change used to force a fresh on-change frame |
| `SETTLE_BOUNCE_S` / `SETTLE_NUDGE_S` | 45 / 4 s |
| `COOLDOWN_S` / `MAX_ATTEMPTS_HR` | 900 s / 3 |

## Output (change-only, low volume)

All under `~/Documents/lab_config_reports/fix_psu/` (canonical reports dir — NOT inside the git repo, so it never clutters `git status` or collides with the fleet `--git-pull`):

- `events-YYYY-MM.ndjson` — change-only events (`degraded` / `systemic` / `bounce` / `nudge` / `recovered` / `still-degraded` / `gave-up`). Nothing is written on a quiet scan.
- `status.json` — overwritten every scan (current rates / links / cooldowns / armed state).
- `heartbeat.log` — one line per hour, so "alive" is distinguishable from "stuck".
- `actions/<ts>_<port>.log` — a full transcript, written **only** when a recovery actually runs (rare).
- `watch-state.json` — internal cooldown / attempt counters.
- `cron.log` — stdout/stderr from the scheduled runs.
- `--pending` — prints un-notified events and advances a cursor (for the box notifier / push feed).

## The map

PSUs are plain 100M NICs (OUI `8c:1f:64`) on untagged VLAN 186, driven via VeriStand/NI. Ports ascending = `PS1..PS4` = packs 1..4; IP→port is the same ascending `.128–.131` block in every lab.

| Lab | PSU ports | PSU IPs | VeriStand |
|---|---|---|---|
| scitl1 | 1/3, 1/4, 1/5, 1/6 | 10.1.186.128–131 | from lab `.env` |
| scitl2 | 1/5, 1/6, 1/7, 1/8 | 10.1.187.128–131 | from lab `.env` |
| critl | 1/5, 1/6, 1/7, 1/8 | 10.29.96.128–131 | from lab `.env` |

## Deployment

Cron on each sim PC (every minute, non-overlapping, time-boxed):

```
* * * * * /usr/bin/flock -n /tmp/psu_watchdog.lock /usr/bin/timeout 300 \
  /home/joby/venvs/itl_venv/bin/python3 \
  /home/joby/Documents/lab-automation/psu_watchdog.py --once --arm \
  >> /home/joby/Documents/lab_config_reports/fix_psu/cron.log 2>&1   # psu_watchdog b7yd watchdog
```

Read-only switch creds come from the lab's switch YAML via the repo `.env` (same as `poe_control.py`); passwords are never printed.

## Relationship to psu-portwatch.py

| | `psu-portwatch.py` | `psu_watchdog.py` |
|---|---|---|
| Runs on | the box | the sim PC |
| Reads | switch **link** up/down flaps | per-port **Modbus Rx rate** |
| Cadence | every 15 min | every minute |
| Acts? | **no** (read-only record) | **yes** (bounce + voltage nudge) |

Together they are the software safety net for b7yd — **record + recover**. The physical root-cause fixes (pin `speed-duplex 100-full` both ends, re-seat/replace the RJ45 cables, confirm the shared AC feed) remain **gated to the console** and are still open on b7yd.
