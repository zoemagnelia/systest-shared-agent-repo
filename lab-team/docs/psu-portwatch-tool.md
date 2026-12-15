# psu-portwatch.py — power-supply switch-port flap monitor

**One line:** watches the Aruba switch ports feeding the 4 power supplies in each of scitl1 / scitl2 / critl and records every link up/down flap with its exact switch-log timestamp — because the supplies intermittently drop ("no connection", cleared by re-plugging the cable) and the switch itself keeps no usable history.

Lives at `~/lab-team/psu-portwatch.py` on the box. Read-only. Tracked in **Kata lab-team#b7yd**.

## Why it exists

The PSU ports flap: they link at **100FDx on 10GBASE-T SmartRate ports**, show FCS/CRC errors, and sometimes all drop at the same instant (a power/common-mode event). A physical re-plug forces a clean re-negotiation and restores the link — the classic NBASE-T-autoneg / marginal-connector signature.

The switch can't tell us the history: **no remote syslog is configured**, and its RAM event log only holds ~5 hours before rotating, because the FI-box PoE ports (2/13–2/18) emit a constant `PD Detected/Removed` stream that floods the log. So a weekend's worth of flaps was simply being lost. This tool builds the durable record.

## What it does

Every 15 min (cron, `flock`-guarded) it goes **box → jump host → switch** (read-only) for each lab and runs `show interfaces brief`, `show arp`, `show mac-address`, `show logging -r`. Then:

- **Discovers the PSU ports by MAC**, not by port number: any *access* port (≤4 MACs, so trunks are skipped) carrying a NIC with OUI `8c:1f:64`. This makes it immune to the per-lab port differences and to re-cabling.
- **Records flaps change-only**: a healthy port writes nothing; each link up/down writes one row with the exact switch-log timestamp. Plus one daily heartbeat so "quiet" is distinguishable from "monitor was dead".
- **Resolves each PSU's IP** from the switch `show arp` table (falls back to the jump host's ARP cache).

### Output

- `~/lab-team/state/psu-portwatch-YYYY-MM.ndjson` — monthly, append-only, one JSON row per event (a few MB/year).
- `~/lab-team/state/psu-portwatch-status.json` — live snapshot: per lab, each PSU port's status / speed / IP / MAC.
- `~/lab-team/state/psu-portwatch-state.json` — internal (last-seen log timestamp, last heartbeat, last-notified cursor).

## The map (verified 2026-11-23)

PSUs are plain 100M NICs (OUI `8c:1f:64`) on **untagged VLAN 186**, driven via VeriStand/NI. IP→port is the **same ascending `.128–.131` block in every lab**:

| Lab | Switch (user `manager`) | Jump host | PSU ports | PSU IPs |
|---|---|---|---|---|
| scitl1 | 10.1.186.2 | joby@10.1.186.64 | 1/3, 1/4, 1/5, 1/6 | 10.1.186.128–131 |
| scitl2 | 10.1.187.2 | joby@10.1.187.64 | 1/5, 1/6, 1/7, 1/8 | 10.1.187.128–131 |
| critl | 10.29.96.3 (`swnet01-critl1`) | joby@10.29.96.64 | 1/5, 1/6, 1/7, 1/8 | 10.29.96.128–131 |

`.128 → lowest port … .131 → highest` in all three. scitl1 + scitl2 **share the VLAN 186 L2 domain**, so each switch learns the other's PSU MACs on its uplink/trunk port (e.g. scitl1 1/2 = 20 MACs) — that's why discovery filters to access ports. critl is on the `10.29.96.x` scheme behind the pfSense (host inventory: `lab-automation/hosts.json`).

## Notifications

`python3 ~/lab-team/psu-portwatch.py --pending` prints a one-line, de-duped summary of flaps not yet reported (and marks them reported). An **app scheduled task** (`psu-port-flap-notify`, every 15 min) runs that and sends a **push notification** on any event.

- **Capture is 24/7** on the box cron (independent of the app).
- **The push** arrives when the Claude app is open; if it was closed, the next-launch run catches up over a 6-hour window.
- No Slack / external service — the notification comes straight from Claude.

## Switch access gotchas (ProCurve ArubaOS-Switch, KB.16.11, JL076A 3810M)

- Needs `ssh -tt` **plus paced** `printf 'cmd\r'` input with sleeps — a no-PTY session, or input sent too fast after the login banner, makes the switch drop the connection.
- Needs legacy SSH algorithms: `+diffie-hellman-group14-sha1 +ssh-rsa +aes128-cbc +hmac-sha1`.
- Password via `sshpass -e` / `SSHPASS`, sourced from the jump host's `~/Documents/lab-automation/.env` (`SWITCH_PASS_SWNET01` / `SWITCH_PASS`) — **never printed or stored**.
- Run the big `show mac-address` / `show logging` **last** so they don't clobber `show interfaces brief` in the same session.
- Everything is `show`-only. Switch *writes* (the actual fix — `speed-duplex 100-full`, cabling, shared-AC check) are gated to Rashad at the console.
