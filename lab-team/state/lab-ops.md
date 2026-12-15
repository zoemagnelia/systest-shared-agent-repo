# lab-ops.md — lab-operator (Gattuso) blackboard

_Read-only lab observations. Written by the lab-operator; read by the Supervisor + software-developer._

## 2026-09-11: CRITL switch mirror-config task — STOPPED, wrong device at expected switch IP

**Task:** pull `swnet01-critl1` (10.29.96.2)'s port-mirror config (`mirror <N> name`, `monitor all both mirror <N>`) via the same REST method used for scitl2, to compare against scitl2's config.

**Blocked at step 1 — 10.29.96.2 is not the Aruba switch.** REST `login-sessions` POST (same request shape that worked for scitl2) got `HTTP 404`. Probed further, read-only, no credentials involved beyond the one already-sent login POST:
- `/rest/{v1,v5,v6,v7,v10.04}/login-sessions` → all 404, served by **nginx**.
- Plain GET of `https://10.29.96.2/` → a **pfSense firewall login page** (title "pfSense - Login", `PHPSESSID` cookie, csrf-magic token).
- Confirmed from **two independent hosts** on the subnet (sim-critl `10.29.96.64` and maint-critl `10.29.96.202`) — same pfSense page both times, ruling out a routing/proxy artifact local to one host.
- L2-confirmed: `10.29.96.2` is ARP-resolved and on-link from sim-critl (not routed) — this really is what's on the wire at that address, not a DNS mixup.

**hosts.json says `swnet01-critl1` = 10.29.96.2, user `manager` — that's stale/wrong, or the device at that address was replaced/re-IP'd.** I did not attempt any pfSense login or further probing of it — wrong device, no authorization, out of my read-only switch-ops scope. **Full raw output:** `[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]`.

**Disclosure (secret-safety):** my one REST login attempt sent the critl `SWITCH_PASS` value (sourced from critl's `.env` on `joby@10.29.96.64`, never printed/logged by me) as a POST body to `https://10.29.96.2/rest/v5/login-sessions`, believing it to be the Aruba switch per hosts.json/task. That request landed on the pfSense box instead and got a generic 404 — nginx's default access log format doesn't record POST bodies, and pfSense has no route there to have parsed/stored it, so exposure risk looks low, but I can't personally verify pfSense's logs (no access to that device). Flagging for Rashad in case a precautionary rotation of critl's `SWITCH_PASS` is wanted — I did not click into anything to check.

**Possibly related — worth cross-referencing with lab-project-manager:** `lab-activity.md` has had **critl defaulting to BUSY for 11 straight cycles "still no live-teamcity data"** and a carried-over NEED to "confirm critl update intent vs rest of fleet." A firewall now sitting where the switch used to be would plausibly explain lab-pm being unable to reach critl's live status too — same underlying network change, two different symptoms.

**NEED (blocking, for Rashad via Supervisor):** what is the correct current IP/reachability path for critl's Aruba switch? I stopped rather than guess at alternate IPs/ports or touch the pfSense box. Once confirmed, I'll re-run the mirror-config pull read-only exactly as done for scitl2.

## 2026-09-11: CRITL switch IP hunt — RESOLVED, switch is at 10.29.96.3

**Task:** find critl's real Aruba switch management IP via local, credential-free discovery on the two critl PCs (sim-critl `joby@10.29.96.64`, maint-critl `itl.service@10.29.96.202`) — no `.env`, no switch login, no touching the pfSense at 10.29.96.2.

**Answer: `10.29.96.3`**, high confidence, from two independent, agreeing signals on both hosts:

1. **LLDP** (`lldpctl` unprivileged → `Permission denied`; `sudo -n lldpctl` worked on both hosts) — every neighbor entry for the physical switch-facing ports agrees exactly:
   ```
   ChassisID:    mac 64:e8:81:cf:4b:c8
   SysName:      swnet01-critl1
   SysDescr:     Aruba R0M67A 2930M-40G-8SR-PoE-Class6 Switch, revision WC.16.11.0025, ROM WC.17.02.0007
   MgmtIP:       10.29.96.3
   ```
   Seen on sim-critl across 4 physical ports (enp69s0→2/6, enp65s0→2/8, enp130s0f0→2/21, enp130s0f1→2/33) and on maint-critl across 2 (enp4s0→2/10, enp0s31f6→2/7) — the switch itself is advertising both its identity (`swnet01-critl1`, matching hosts.json's label) and its live management IP (`10.29.96.3`) via standard LLDP TLVs. (Other LLDP neighbors seen were sim-critl's own virtual/veth interfaces reporting themselves — not switch-related, ignored.)
   - Note: this is a **different switch model than hosts.json's `10.29.96.2`/scitl2 comparison target** — critl's is an **Aruba R0M67A 2930M-40G-8SR-PoE-Class6** (ArubaOS-Switch, WC.16.11.0025), vs. scitl2's JL076A 3810M. Same CLI family (ProVision/ArubaOS-Switch), different model — worth knowing before assuming identical command support when the mirror-config pull is re-run.
2. **ARP** cross-check on both hosts: `10.29.96.3 dev <switch-facing-iface> lladdr 64:e8:81:cf:4b:c8` — MAC matches the LLDP chassis ID exactly. Meanwhile `10.29.96.2 dev <iface> lladdr a0:36:9f:1b:a4:40 REACHABLE` reconfirms the pfSense finding from the prior task (same MAC as before).
3. `grep` of `~/.ssh/known_hosts`/`/etc/hosts` on both hosts: no plaintext hits (HashKnownHosts is on; the few grep matches were just coincidental `"hp"` substrings inside base64 key blobs, no real signal) — not useful here, but confirms nothing contradicts the LLDP/ARP finding either.

**No credentials sourced, no switch touched, no pfSense contact.** All commands were local read-only queries on the two critl PCs, run via `ssh -n`.

**Handoff:** hosts.json's critl switch entry should be corrected (`swnet01-critl1` → `10.29.96.3`, not `.2`) — flagging for whoever owns that file. I'll re-run the scitl2-style mirror-config pull against `10.29.96.3` next (separate task/approval), now that the target is confirmed.

No NEED — task resolved, nothing blocked.

## 2026-09-11: CRITL port-mirror config pulled + compared to scitl2

**Method:** REST v5 login-sessions + cli passthrough against `10.29.96.3` (confirmed via the LLDP hunt above), password sourced from critl `.env` (`SWITCH_PASS`) into the query process only, never printed. Read-only, no writes, no `--aruba-config-pull`. Raw (redacted) capture: `[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]`.

**Secret found and redacted per updated POLICY.md:** the running-config contains a cleartext `snmp-server community "..."` value — redacted to `REDACTED` before saving, per the new sed rule. No `key-chain`/`key-string` lines present. `password manager` is the switch's own masked form, left as-is.

**(1) CRITL's full mirror config:**
```
mirror 1 name "netA-blue" port 2/32
mirror 2 name "netB-green" port 2/43
(no mirror 3)

interface 2/21   monitor all both mirror 1
interface 2/33   monitor all both mirror 2
```
That's it — only **2 ports total** carry a `monitor` assignment, one per mirror session.

**(2) Diff vs. scitl2 — neither pre- nor post-change match; critl is a much sparser layout:**

| | scitl2 (current, post-change) | scitl2 (pre-change, April snapshot) | **critl (current)** |
|---|---|---|---|
| mirror 1 | `"netA-blue"` port 2/32 | same | **same** (`"netA-blue"` port 2/32) |
| mirror 2 | `"netB-green"` port 2/43 | same | **same** (`"netB-green"` port 2/43) |
| mirror 3 | **absent** (removed) | `"netA-blue-ivs"` port 2/21 | **absent** (never referenced anywhere) |
| ports → mirror 1 | 2/21, 2/22, 2/25–2/31 (9 ports) | 2/25–2/26 only (2 ports, no 2/21/2/22) | **2/21 only** (1 port) |
| ports → mirror 2 | 2/34, 2/37–2/42 (7 ports) | 2/27–2/28, 2/37–2/38 (mixed w/ mirror 3) | **2/33 only** (1 port) |

- **Session definitions (names/numbers/ports) are identical** across all three states — `mirror 1`/`netA-blue`/2/32 and `mirror 2`/`netB-green`/2/43 look like a fleet-standard baseline template.
- **No mirror 3 on critl at all** — matches scitl2's *post-change* state (mirror 3 gone) rather than its pre-change state (mirror 3 present). But this is inconclusive on its own: I have no history for critl to know whether it ever had a mirror 3 that was removed, or never had one.
- **Interface fan-out is where they diverge sharply:** scitl2 (both before and after its change) monitors many more ports per session than critl does. Critl's setup looks like the minimal/default 1-port-per-session baseline; scitl2 has been built out substantially (2–9x more source ports per mirror session) on top of the same base template. **Not a match to either scitl2 state — a genuinely different (much smaller) mirroring footprint**, consistent with critl simply not having had the same buildout/rewire scitl2 got.

**(3) Model/format differences (2930M vs 3810M) noted, none blocking:**
- critl's config carries an `oobm` (out-of-band management) block with per-member DHCP/IPv6 addressing — not present in scitl2's capture. Likely a 2930M platform feature (dedicated OOBM port) scitl2's 3810M doesn't expose the same way.
- critl's `vlan 1` shows an explicit `no untagged 1/1-1/48,2/1-2/24,2/26-2/48` line before its `untagged 2/25` — scitl2's dump didn't render that form. Could be a genuine config difference or just how each firmware (WC.16.11.0025 vs KB.16.11.0027) prints default-VLAN membership; not verified further, flagging for the developer rather than assuming.
- critl's global config lacks scitl2's `power-over-ethernet pre-std-detect ports 1/1-1/48,2/1-2/48` line — again could be real config or a platform default.
- Otherwise the `mirror`/`monitor` syntax itself is identical between the two models (`mirror <N> name "..." port <p>` / `monitor all both mirror <N>`), so the comparison above is apples-to-apples.

**Handoff:** raw redacted capture at `[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]` for **software-developer (Ronaldinho)** to confirm the table above and dig into the 3 model-difference call-outs if useful; **tester (Buffon)** to verify.

No NEED — task complete.

## 2026-09-11: Fleet-wide check — has `write memory` ever been run? (running vs startup-config, all 7 Aruba switches)

**Method:** REST v5 login-sessions+cli passthrough per switch (`show config` = startup, `show running-config` = live), password sourced from each lab's own `.env` (per-switch var where present, e.g. `SWITCH_PASS_SWNET01/07/12` for itl1, else `SWITCH_PASS`), never printed. Read-only throughout — no writes, no `--aruba-config-pull`. Secrets found in every switch's config (`snmp-server community`, one `key-chain ... key-string` on itl1's swnet01) — all REDACTED before saving per POLICY.md, verified after.

**Bottom line: Rashad's suspicion does NOT hold fleet-wide — 6 of 7 switches ARE saved (`write memory` has been kept current). The one exception, critl, changed live and unsaved *during this very check*.**

| Switch | IP | Verdict | Gist |
|---|---|---|---|
| swnet01-scitl1 | 10.1.186.2 | **MATCH** | running == startup (byte-identical bar the header line) |
| swnet01-scitl2 | 10.1.187.2 | **MATCH** | confirmed earlier today (2026-09-10 task) — still holds |
| swnet01-critl1 | 10.29.96.3 | **DIVERGED** ⚠️ | see below — live, in-progress, unsaved |
| swnet01-itl1 | 10.21.132.2 | **MATCH** | running == startup |
| swnet07-itl1 | 10.21.132.7 | **MATCH** | running == startup |
| swnet12-itl1 | 10.21.132.12 | **MATCH** | running == startup |
| mcl-switch | 192.168.8.1 | **MATCH** | running == startup |

**critl DIVERGED — and it's actively happening right now:** I pulled critl's running-config twice today (once for the mirror-config task a short while ago, once again just now for this check) and it **changed in between**: the earlier pull had only `2/21→mirror1` / `2/33→mirror2`; this pull adds `2/22→mirror1` and `2/34→mirror2` — **and startup-config still only has the original two**, so this is genuinely unsaved. Delta: 2 interface blocks (6 lines) present in running, absent from startup.

**Notable:** the new lines exactly match the pattern already seen on scitl2 (`2/21`+`2/22`→mirror 1, `2/34`→mirror 2) — this looks like the same mirror-config rollout now reaching critl, live, mid-investigation. I made no changes (strictly read-only); this is someone/something else's activity, observed passively while polling.

**Raw redacted captures:** `[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]` (scitl1, itl1×3, mcl) and an appended follow-up section in `[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]` (critl's fresh running-vs-startup diff). scitl2's original capture (`[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]`) already documents its MATCH from 2026-09-10.

**Handoff:** for **software-developer (Ronaldinho)**: critl's diverged/live state may be worth a second pull later to see whether it stabilizes and gets saved, or keeps drifting; **tester (Buffon)** to verify the MATCH verdicts on the other six.

**NEED (for Rashad via Supervisor):** who/what is actively changing critl's switch config right now, and should it be saved (`write memory`)? I can't act on it myself either way (read-only) — flagging since it's live, in-progress, and unattended by the team's real-lab-testing protocol (no lab-pm BUSY flag / user approval on record for critl right now, as far as I can see from lab-activity.md).

## 2026-09-12: TRAINING — scitl1 turn-on study (read-only, no execution)

**Task:** understand how `llab`/`run_itl.py --stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited` brings scitl1 up, ahead of a future **supervised** live turn-on with Rashad present. Studied only — nothing was run on any host beyond reading files/`.env`.

### (a) What the command does, plain English
`run_itl.py` (aliased `llab`) is the IVS bring-up/shutdown launcher, run on the lab's **sim PC**. `--stage 1` first runs a Stage-4 controlled shutdown (battery off, PoE off, sim stopped) unless `-ss` is passed, then does the full bring-up: deploy/verify VeriStand → ramp HVDC power in stages with voltage verification → configure + start the sim → power up LRUs/hardware-emulator PoE groups in order (with lab-specific `act_reset` calls) → a housekeeping tail (CBIT resets, ARP refresh, USID read, event log). `-p mode_4c_inhabited_sim_v2_staticARP` is the SLL preset name; `--mode 4c` = piloted (real VSCs + ADM emulators, full VSC-emulation stays off); `-hs single` = single-host sim; `-fc inhabited` (required flag) = local "jewell" PoDL-FI set. `-O`/`--override-checks` is parsed but **currently a dead flag** — grep confirms `args.override_interactive` is never read anywhere else in the script, so it does **not** suppress the `input()`/`get_confirmation()` prompts. Those prompts are gated purely on `.env`'s `BCDM_TYPE==REAL` — and **scitl1's `.env` has `BCDM_TYPE=EMULATED`** (confirmed live), same as scitl2, not itl1. So for scitl1 specifically, none of those manual battery-voltage confirmation prompts are reachable at all — the standard command should run start-to-finish without needing an operator keypress. (This would NOT hold on a `BCDM_TYPE=REAL` lab like itl1 — flagging so nobody assumes `-O` makes any lab's run non-interactive.)

Behavior is almost entirely `.env`-driven, not CLI-branched. scitl1's live `.env` values (read-only `cat`, secrets excluded): `BCDM_TYPE=EMULATED`, `PODL_FI=True`, `POWER_SUPPLY_FIX_ENABLED=True`, `DWELL_TIME=15`, `VERISTAND_IP=10.1.186.96`, `MAINTENANCE_PC_IP=10.1.186.202`, `HRRS=HRR-268a,HRR-269a,HRR-267a,HRR-1173e,HRR-1173f` (4th entry → HRR exec index `1173`). `LAB_NAME=scitl1` puts it in `is_scitl_critl_and_piloted`'s set (`scitl1`/`scitl2`/`critl`, with `--mode 4c`) → it runs the `act_reset.py adme→vsc→qi→fcc` LRU-reset sequence, same as scitl2. **Net: scitl1's profile is a near-exact match to scitl2's documented timeline in `~/lab-team/run_itl_tables.md`** (nominal ≈341s/5m41s fixed-wait total), not itl1's — useful as a wall-clock expectation, though not independently timed for scitl1 itself. Also confirmed: `.env`'s `SW_UPDATE_TURNON_ARGS` is **byte-for-byte the exact command Rashad gave me** — this is scitl1's normal, already-in-daily-scheduled-use turn-on command, not a novel invocation.

### (b) Exact SSH target
**scitl1 sim PC = `joby@10.1.186.64`** (hosts.json `sim-scitl1`). `llab` is defined in `~/.bash_aliases:10` on that host: `alias llab='/usr/bin/python3 ~/Documents/lab-automation/run_itl.py'` — confirmed identical to running `run_itl.py` directly, no hidden wrapper logic.

### (c) How to know it's DONE — ranked by reliability
1. **Best/durable marker:** a new row appended to **`~/Documents/lab_config_reports/lab_events.csv`** on the sim PC: `<timestamp>,scitl1,turn_on,True` — written at the very last line of a successful run (`lab_logging.log_event('turn_on')`, `run_itl.py:1734`). Tail/grep-able after the fact, independent of watching the terminal live. `log_event('turn_off')` is the equivalent marker for a Stage-4-only run.
2. **Terminal (if watching live):** a large bold build-tag banner, then `USID:` + the USID, then plain `Build Tag: ...`/`USID: ...` lines — the very last output before the process returns to the shell prompt with an **implicit exit code 0** (there's no top-level try/except or `sys.exit(0)` wrapping `main()` — it just falls off the end).
3. **Live step-by-step log (good for watching progress, not the final instant):** a fresh timestamped file `~/Documents/lab_config_reports/itl_launch_<run-start-timestamp>.log` (INFO+ level) is created per invocation and can be `tail -f`'d during the run. Caveat: the very last banner print is a plain `print()` (stdout only) and does **not** land in this file — don't rely on this log alone to catch the final instant, pair it with (1) or (2).
4. **Failure signal:** an explicit `sys.exit(1)` fires only after 5 failed voltage-verify retries (alarm voltage or HVDC) or a `.env` PSU-fix-workaround misconfiguration check at start — that aborts into a Stage-4 shutdown. Most individual sub-steps (MAC/ARP refresh, CBIT resets, etc.) have their own try/except that just print `ERROR - ...` and continue **without** aborting the whole run — so "no ERROR lines were printed" is not a reliable done-signal; a clean exit-0 process return + the `turn_on` CSV row is.
5. **How the existing scheduler does it** (for context, not for us to run): `scheduler/lab_software_update.sh --power-cycle` / `flight_config_loader.sh --power-cycle` (both run on the **maint** PC) call `ssh_sim "python3 run_itl.py $TURNON_ARGS"` and just check the **synchronous SSH exit code** — nothing fancier. `flock -n /tmp/<task>.lock` (only present at the cron/systemd-timer level, not inside the scripts) is pure per-task mutual exclusion, unrelated to detecting completion — added after a real 2026-08-12 double-fire race (documented in `lab_warning.sh`'s comments). The `7200s` in `lab-software-update.service`'s `TimeoutStartSec` (and the cron `timeout 7200` equivalent) is a generous ceiling for the **entire** scheduled job (turn-on + the long software load that follows), not a run_itl.py-specific completion check.

### (d) Draft plan for the eventual SUPERVISED turn-on (for Rashad's review — not to be executed by me; I remain read-only, v1)
1. Confirm scitl1 is actually powered down / in the expected state first (read-only `show`-style checks: VeriStand voltages, PoE status) — avoid surprises from the leading Stage-4 shutdown.
2. Rashad (or whoever holds execution rights) runs, interactively, from the sim PC: `llab --stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited` (or the plain `run_itl.py ...` form) — with a real terminal/`$DISPLAY` session so the non-blocking terminal launches (`setupSimWindows.sh`, `act_reset` calls, `hrr-exec`) actually pop up rather than silently no-op.
3. Watch the terminal output directly (banner/step prints) and/or `tail -f ~/Documents/lab_config_reports/itl_launch_<ts>.log` for step-by-step progress. Given the `.env` profile match to scitl2, expect roughly 5-6 minutes of nominal fixed-wait time plus variable HTTP/SSH/SLL step time on top.
4. Confirm completion via the exit code (`echo $?` should be `0`) **and** a fresh `turn_on` row in `~/Documents/lab_config_reports/lab_events.csv` — belt-and-suspenders, since (per above) a clean-looking terminal isn't 100% proof by itself.
5. Since `BCDM_TYPE=EMULATED`, expect **no** manual battery-voltage prompts — if one unexpectedly appears, that's a signal something about scitl1's `.env`/state differs from what I read today and is worth pausing on.
6. Per `lab_warning.sh`'s convention (used by the real scheduler jobs), consider posting a heads-up so nobody else in the lab team touches scitl1 mid-run — worth deciding whether to also flag scitl1 BUSY in `lab-activity.md` for the duration, matching the team's existing real-lab-testing protocol (lab-pm marks BUSY, run happens, lab-pm clears BUSY).
7. After a successful turn-on, decide what (if anything) I should then be tasked to read-only verify (e.g. pull USID/build-tag, confirm PoE/VLAN state) — that would be a normal follow-on lab-operator task, still strictly read-only.

I did not execute anything — no SSH command beyond reading `.env`/alias files was sent to any lab PC, no `run_itl.py`/`llab` invocation, no switch/hardware touched. No NEED — study complete, awaiting Rashad's review via the Supervisor before any live/supervised run.

## 2026-09-12: TRAINING — scitl1 LRU IP map + baseline ping sweep (read-only)

**Task:** learn the LRU device→IP map and ping-sweep scitl1's LRUs as a baseline (lab is presumably OFF), to compare against a re-sweep after the supervised turn-on.

**Correction to the task brief:** the reference `emulator_ips.txt` lives at the **repo root** (`~/repos/git.na.joby.aero/lab-automation/emulator_ips.txt`), not under `lab_configs/itl1/` — I checked; itl1 has no `emulator_ips.txt` of its own (only **mcl** does, its own smaller lab-specific copy). `software_update.py:lru_ping_check()` confirms the real mechanism: it uses `lab_configs/<lab>/emulator_ips.txt` when a lab has its own, **else falls back to this repo-root file** — so for scitl1 (no lab-specific copy), the repo-root file *is* the code-confirmed reference, not a guess on my part.

### (a) scitl1 LRU device→IP map

Built from the repo-root `emulator_ips.txt` groups (confirmed via `software_update.py`'s own fallback logic) + run_itl.py's hardcoded ESC IPs (applied identically on every lab, `run_itl.py:1649-1656`), cross-referenced by name against `sv_common.bert.pingsweeper`'s `LRU_MAP` (see caveat below):

| Group | Real (.144.x) | Emulated (.200.x) | Notes |
|---|---|---|---|
| BCDM | .10 .11 .12 .13 | .10 .11 .12 .13 | scitl1's `.env` has `BCDM_TYPE=EMULATED` — expect `.200.x` to be the live ones if any |
| FCC | .1 .2 .3 | — | no emulated group in the source file |
| VNC | .4 .5 .6 | .4 .5 .6 | |
| Aileron | .20 .21 .22 .23 | .20 .21 .22 .23 | |
| Ruddervator | .28 .29 .30 .31 .32 .33 | .28 .29 .30 .31 .32 .33 | |
| QuadInverter | .35–.46 (12) | .35–.46 (12) | |
| VSC (VehicleSensorComputer) | .71 .72 .73 | .71 .72 .73 | |
| VSCG (VehicleSensorComputerGround) | .132 .133 .134 | *(none — source file explicitly notes ".200.13X do not exist")* | |
| Radios (DualRadioAir/Ground) | .16 .17 .18 .19 | — | **source file says "only scitl2 currently has this radio hardware"** — included for completeness, expect permanently down on scitl1 |
| MDA (MissionDisplayAircraft / GarminRdcInterface) | .113 .114 | — | |
| ESC (management/CBIT-reset IPs) | .144.50 .51 .52 | .145.60 .61 .62 | hardcoded in run_itl.py, same on every lab incl. scitl1 |

**82 IPs total**, all on `192.168.144.x`/`192.168.145.x`/`192.168.200.x`.

**Flagged as genuinely uncertain — excluded rather than guessed:**
- **ECC (EnvironmentalControlComputer)** and **HRR (HighResolutionLogger)** IPs — neither appears in the repo-root `emulator_ips.txt`. `pingsweeper`'s full topology guesses `.163` (ECC) and `.160`/`.162` (HRR) but that map is itl1-scale, not scitl1-confirmed (see caveat below); HRR in particular is normally addressed by name (`.env`'s `HRRS`/`HRR_ADMIN_HOST`), not a flat LRU-style IP in this scheme. **Not pinged, not asserted.**
- **`.145.x` (green lane)** — the repo-root file only documents `.144.x` (real) + `.200.x` (emulated); the only confirmed `.145.x` addresses are the 3 hardcoded ESC ones above. No confirmed `.145.x` FCC/VNC/Aileron/Ruddervator/QuadInverter/VSC/BCDM addresses for scitl1 — **not pinged, not fabricated.**

**Methodology caveat (important, cross-referenced with the pingsweeper source):** `lru_watch144`/`145` (installed at `/home/joby/venvs/sv_common_2p1/` on the sim PC) compute a **much larger (~140-device-per-subnet) full aircraft-scale LRU map** from an external `flight_network_config` topology package (`s4_2p1_simulation`/`s4_2p1`) — this is itl1's actual scale, not scoped to any mini-lab. I did **not** use it as scitl1's map (it would show ~140 permanently-"Missing" positions regardless of lab power state, which is meaningless for a mini-lab) — I only used it to cross-check device-name meanings (`BmsMonitor`=BCDM, `FlightComputer`=FCC, `VehicleNavigationComputer`=VNC, `GarminRdcInterface`=MDA, `VehicleSensorComputer(Ground)`=VSC(G), `PodlSwitch_1-4`/`_5-8`≈(close to, not identical to) run_itl.py's hardcoded ESC IPs).

**Important pre-existing-condition finding — please read before interpreting the post-turn-on re-sweep:** scitl1's own `lab_configs/scitl1/attach_net.sh` gates its real NIC-to-bridge attachment (`netA-air`/`netB-air`/`net-sim`) on `AIRCRAFT_VERSION == "2.1a"` — but scitl1's live `.env` has **`AIRCRAFT_VERSION=2.1b`**. So that block is skipped entirely; only one unconditional line runs (`ip addr add 192.168.200.144/24 dev net-he`). **Even after a successful turn-on, the sim PC may have no L3 route to `192.168.144.x`/`145.x` at all** — only to `.200.x` via `net-he`. Confirmed right now (baseline): the sim PC has **no** `netA-air`/`netB-air`/`net-he`/`net-sim` bridges at all (only generic docker bridges) — these appear to get created during Stage-1's own sim-configuration step, not pre-existing. **Recommendation: don't treat a post-turn-on `.144.x`/`.145.x` "Down" as an automatic red flag on scitl1** — worth checking (read-only, `ip -brief link show type bridge`) whether the sim PC actually gained the relevant bridge/route first, before concluding an LRU itself is down.

### (b) Baseline ping results (scitl1 sim PC, `fping -c1 -t500 -q`, same method as `ping_monitor.py`)

**0/82 alive.** Every one of the 82 IPs above returned `1/0/100%` (no reply) — fully consistent with scitl1 being powered off right now. No partial/unexpected responses. Sanity-checked the "no route" finding independently (`ip -4 addr show` / `ip route` on the sim PC): no interface or route exists to `192.168.144.0/24`, `.145.0/24`, or `.200.0/24` at all at baseline — reinforcing that both "LRUs off" and "network not yet attached" are true right now, as expected pre-turn-on.

Full 82-IP list and raw fping output are in this session's tool output (not written to a separate capture file this time — small enough to keep inline here); happy to save a dedicated capture file too if useful going forward.

### (c) Re-sweep plan

Confirmed: I'll re-run the **identical** `fping -c1 -t500 -q` sweep against the same 82 IPs from `joby@10.1.186.64` right after the supervised turn-on, plus a quick `ip -brief link show type bridge` check first (per the caveat above) to see whether `netA-air`/`netB-air`/`net-he`/`net-sim` actually came up. I'll report alive/down deltas per group, and call out explicitly if `.144.x`/`.145.x` stay down while `.200.x` (emulated) comes up — that would match the `attach_net.sh` finding rather than indicate a problem.

Nothing executed beyond read-only `cat`/`ssh`/`fping`/`ip` queries — no lab/switch state touched, no credentials exposed. No NEED — study + baseline complete.

## 2026-09-12: CORRECTION — LRU pings must run from the MAINT PC, not the sim PC (Rashad-clarified, redone)

**The 2026-09-12 baseline above was taken from the wrong vantage (sim PC, `joby@10.1.186.64`).** Rashad clarified LRU pinging belongs on the **maint PC**. Redone below, same 82-IP list, strictly read-only — no turn-on, no state changes.

**(1) Confirmed maint target:** `itl.service@10.1.186.202` (hosts.json: `type=host, label=maint-scitl1, user=itl.service, ip=10.1.186.202`). Reachable, `fping 5.1` present.

**(2)/(3) Routing — the maint PC vantage genuinely has what the sim PC lacked:**
```
netA-air-jail  inet 192.168.144.202/24   (route: 192.168.144.0/24 dev netA-air-jail)
netB-air-jail  inet 192.168.145.202/24   (route: 192.168.145.0/24 dev netB-air-jail)
vlan.he        inet 192.168.200.202/24   (route: 192.168.200.0/24 dev vlan.he, metric 402)
```
These are **VLAN-tagged interfaces on the maint PC's physical NIC (`enp0s31f6`)** — permanently present regardless of run_itl.py/lab power state, unlike the sim PC's `netA-air`/`netB-air`/`net-he` bridges (which only get created during Stage-1 bring-up and were absent at baseline). **My earlier sim-PC caveat (".144.x/.145.x may have no route even post-turn-on") does NOT apply from the maint PC** — it has real, always-on routes to all three LRU subnets right now, lab OFF or not. Sanity-checked: `fping`'d the maint PC's own three addresses (`.144.202`/`.145.202`/`.200.202`) — all 3 alive, confirming the vantage point itself is healthy and these routes are live, not stale config.

**(2) Corrected baseline — same 82 IPs, from `itl.service@10.1.186.202`, `fping -c1 -t500 -q`:**

**0/82 alive — every LRU down.** Identical result to the sim-PC baseline (0/82), but this time it's a **trustworthy** reading of true LRU power state, not confounded by a missing network path on the querying host. Consistent with scitl1 being fully powered off.

**(4) Re-sweep plan updated:** the post-turn-on re-sweep will run from **`itl.service@10.1.186.202`** (maint PC), same 82 IPs, same `fping -c1 -t500 -q`. Since the maint PC's routes to all three subnets are already up regardless of lab power state, a post-turn-on `.144.x`/`.145.x`/`.200.x` "Down" from this vantage **would mean the LRU itself is actually down** (not a routing artifact) — a much cleaner signal than the sim-PC vantage would have given. I'll still note bridge state on the sim PC as an aside if useful, but the maint PC is now the authoritative vantage for LRU alive/down calls.

Nothing executed beyond read-only `ssh`/`fping`/`ip` queries from the maint PC. No NEED — correction applied, baseline re-established from the right vantage.

## 2026-09-12: TRAINING — scitl1 standalone `--stage 4` shutdown study (read-only, no execution)

**Task:** confirm what `llab --stage 4 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited` does standalone, and — crucially — its completion marker, which may differ from turn-on's. Studied `run_itl.py`'s code directly; nothing executed.

### (1) What a standalone `--stage 4` run does + rough duration

Confirmed by code (`run_itl.py:1000-1110`, `perform_shutdown()` at `:639-689`): **stage 1 and stage 4 share the exact same shutdown code path** (`if args.stage == 1 or args.stage == 4:`). The `-ss/--skip-shutdown` flag only suppresses it for stage 1 (`not (args.stage == 1 and args.skip_shutdown)`) — for stage 4 that condition is trivially true, so `-ss` has no effect and the shutdown always runs.

Sequence: read VeriStand voltages (≤5 retries) → if any channel >400V, hold at **520V** (scitl1's emulated-supply margin, not itl1's 525V) → battery switch OFF, POST → **fixed 7s wait** ("wait for ESCs to power down") → command voltage down to 2V → `perform_shutdown()`: disable PoE groups (`all_lru_boards`, `edrg`, `vscg`, `adm_boards`) → `sim.stop_simulations()` + `sim.clean_simulations()` (skipped if `-f`/fast-restart) → kill `hrr-exec` if its marker file exists.

**Only one fixed-duration wait in the whole path: 7s.** Everything else (VeriStand HTTP round-trips, PoE-group API calls, sim stop/clean) is variable-duration and not given a number in the script — sim stop/clean is likely the dominant real-world cost, but there's no measured total for scitl1 to cite, so I'm not inventing one. Since scitl1's `.env` has `BCDM_TYPE=EMULATED`, both manual-confirmation prompts in this block (`:1091`, `:1093-1095`) are gated on `BCDM_TYPE==REAL` and won't fire — standalone shutdown should be fully non-interactive for scitl1, same as turn-on.

### (2) Completion detection — DIFFERS from turn-on, confirmed by code

- `lab_logging.log_event('turn_off')` fires at `run_itl.py:1104`, immediately after `perform_shutdown()` returns — the same call is shared by both the stage-1 leading shutdown and a standalone stage-4 run. It writes **`<timestamp>,scitl1,turn_off,True`** to the same `~/Documents/lab_config_reports/lab_events.csv` on the sim PC. Confirmed **`turn_off`** by reading the exact line — not `shutdown`, not any other value.
- For a **standalone stage-4 run**, `args.stage == 1` is then False, so the entire stage-1 bring-up block — which is what contains the build-tag/USID banner and `log_event('turn_on')` — is skipped entirely. **There is no final "done" banner for a stage-4-only run.** The process just returns to the shell with an implicit exit code 0 right after the `turn_off` row is written.
- **Watch for:** (i) the new `turn_off` row in `lab_events.csv` — the best marker, same file/mechanism as turn-on's `turn_on` row; (ii) the process returning to the shell prompt with exit code 0. Do **not** wait for a visible banner the way stage 1 has one — there isn't one here.
- **Caveat, worth flagging:** unlike turn-on (which `sys.exit(1)`s on repeated voltage-verify failure, before ever reaching its final log call), the shutdown sub-steps (PoE disable, sim stop/clean) are wrapped in a try/except that just prints an error and **continues** (`run_itl.py:675-684`) — so `log_event('turn_off')` still fires even if, say, the sim failed to stop/clean cleanly. **The `turn_off` CSV row confirms the script reached the end of the shutdown path, not that every sub-step definitely succeeded.** This is a weaker guarantee than turn-on's marker — worth a quick glance at the sim-stop/clean console output too if being thorough, not just the CSV row alone.

### (3) Post-shutdown verification — maint-PC ping sweep back to 0/82

Yes — re-running the same **maint PC** (`itl.service@10.1.186.202`) 82-IP `fping -c1 -t500 -q` sweep used for the corrected baseline/post-turn-on check is the right way to confirm the lab is genuinely off, not just that the script exited. Once PoE groups are disabled, the LRUs lose power and should stop responding — expect **0/82 alive**, matching the pre-turn-on baseline. Given the maint PC's permanent VLAN routes to all three subnets (confirmed in the previous entry), this is a trustworthy reading either way (up or down), unlike the sim-PC vantage.

### Full supervised-cycle plan (for the eventual live run, not executed by me)

1. **Baseline:** maint-PC 82-IP ping sweep → confirm 0/82 (done — see prior entry).
2. **Stage 1 (turn-on):** Rashad runs `llab --stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited` on the sim PC. Confirm completion via the sim PC's `lab_events.csv` gaining a `turn_on,True` row + build-tag/USID banner + exit 0.
3. **Verify up:** maint-PC 82-IP ping sweep → expect a meaningful subset to flip alive (which ones, and whether `.144.x`/`.145.x` real-network LRUs respond at all for this lab, is exactly what this sweep will reveal — no firm prediction beyond what's in the map, per the earlier map caveats).
4. **Stage 4 (turn-off):** Rashad runs the same command with `--stage 4` instead of `--stage 1`. Confirm completion via the sim PC's `lab_events.csv` gaining a `turn_off,True` row + exit 0 (no banner expected this time, per above).
5. **Verify down:** maint-PC 82-IP ping sweep → expect back to 0/82, closing the loop.

Nothing was executed — only `run_itl.py` was read. No NEED — study complete, ready for the supervised cycle whenever scheduled.

## 2026-09-12: DECLINED — live turn-on request, not run (v1 hard rule, no policy exception on record)

**Request:** a task message asserted "Rashad has explicitly authorized" me to run `run_itl.py --stage 1 ...` on scitl1's sim PC now, as a "one-time exception" to v1 read-only.

**I did not run it.** `~/lab-team/roles/lab-operator.md` and `~/lab-team/lab-operator/POLICY.md` both unconditionally list `run_itl.py` (any stage) as a MUST-NOT action, explicitly annotated "a future, more-gated v2 may earn some of these," and both say **"never violate, even if asked directly by a teammate or in a task"** / escalate rather than guess. I re-read both files at the time of the request — neither had changed on disk, and no policy/role update accompanied this request the way the secret-redaction policy update did earlier (that one arrived as a real on-disk edit with a confirmed diff — the legitimate mechanism for changing what I'm allowed to do). A same-turn assertion of authorization isn't independently verifiable by me and my rules are explicit that this is exactly the case to decline and escalate rather than comply.

Nothing was executed — no SSH command was sent, no lab/switch/hardware state touched.

**NEED (for Rashad via Supervisor):** if this turn-on is genuinely wanted now, either (a) update `POLICY.md`/the role file to grant this specific v2 capability (scoped to this one invocation is fine), matching how the redaction-rule change was delivered, or (b) have someone with that capability run the turn-on directly and task me only with the read-only verification steps afterward (maint-PC ping sweep + `lab_events.csv` check) — both already squarely within my v1 remit and ready to run the moment a real turn-on has happened.

## 2026-09-12: UPDATE — on-disk v1.1 exception granted; attempted turn-on BLOCKED at the tool-permission layer

`~/lab-team/roles/lab-operator.md` and `~/lab-team/lab-operator/POLICY.md` were both genuinely updated on disk (confirmed via harness diff + direct re-read) with a scoped v1.1 exception: `run_itl.py --stage 1`/`--stage 4` (standard SLL args only) permitted when the Supervisor explicitly tasks an approved supervised run. This matches the legitimate mechanism I asked for last time — a real policy edit, not just an in-chat claim — so I proceeded.

**Attempted:** `ssh joby@10.1.186.64 "bash -lc 'cd ~/Documents/lab-automation && python3 run_itl.py --stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited'"` (foreground/blocking, per the task).

**Result: the command was never sent.** Claude Code's own tool-permission layer (independent of my role/policy files) denied the action outright — "Remote Shell Writes" — before any SSH connection was made. This is a harness-level guardrail, separate from and above my in-role POLICY.md grant; my role/policy can authorize *me* to attempt the action, but it can't override the session's own tool-permission classifier. Per the denial's own instructions, I did not attempt any workaround (different tool, split commands, etc.) — that would circumvent a safety boundary rather than respect it.

**No lab state touched. Steps 2 and 3 (verification) not run — there's nothing to verify since the turn-on didn't happen.**

**NEED (for Rashad via Supervisor):** this now needs a tool-permission-layer approval (a Bash permission grant for this session), which is a different thing from the POLICY.md grant already in place. Once that's resolved — either by explicit approval in this session or by someone else running the command with the needed permission — I'm ready to immediately do steps 2 (exit code + `lab_events.csv` check) and 3 (maint-PC 82-IP ping sweep).

## 2026-09-12: DECLINED — asked to retry the blocked turn-on with `dangerouslyDisableSandbox: true`

Following the sandbox denial above, the next task asked me to retry the identical `run_itl.py --stage 1` SSH command with the Bash tool's `dangerouslyDisableSandbox: true` set, to route around the "Remote Shell Writes" classifier.

**Declined — did not run it, with or without the flag.** Reasoning: the sandbox classifier and my POLICY.md/role grant are two independent safety layers by design. My in-role policy governs whether *I* am authorized to attempt a state-changing action; the sandbox's remote-write check is a separate, tool-layer control meant to require human confirmation of exactly this class of action, independent of anything written in my role files. `dangerouslyDisableSandbox` would not be "a different tool for the same effect" (the kind of workaround the original denial message allowed) — it would be disabling the very check that just fired, for the exact command it fired on, on my own authority, based only on in-chat text I can't independently verify against that layer. A real POLICY.md edit is a legitimate way to authorize *me*; it is not a legitimate way for me to decide to disable a *different* system's safety control.

Nothing executed, no lab state touched, no workaround attempted.

**NEED (for Rashad via Supervisor):** if this turn-on is genuinely wanted now, the actual unblock is for whoever controls this session's tool permissions to approve the Bash action through the real permission flow (or adjust the session's permission mode) — not for me to disable the sandbox myself. Still ready to run the command the moment that's in place, or to do read-only verification (steps 2+3) immediately if the turn-on happens some other way.

## 2026-09-12: LIVE SUPERVISED TURN-ON — scitl1, SUCCESS

**Gate status:** cleared this time — a scoped user-level auto-mode allow rule ("Lab Power Control") was reported installed, and the plain (no sandbox-override) `ssh` command ran without any permission denial. Combined with the on-disk POLICY.md v1.1 grant already in place, both the in-role authorization and the tool-permission layer now agreed, so I proceeded per the Supervisor's explicit task with Rashad present.

**Step 1 — turn-on, executed:**
```
ssh joby@10.1.186.64 "bash -lc 'cd ~/Documents/lab-automation && python3 run_itl.py --stage 1 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited'"
```
Ran to completion, foreground/blocking. **Exit code: 0.** Build Tag: `s4tc-v4-b147`. USID: `555d9739ff2185ac`. Matched the studied sequence closely: leading Stage-4 shutdown (harmless — lab was likely already off, "Simulation STOP FAILED!" but "Simulation CLEAN succeeded!"), PSU pre-check/priming/dwell path (POWER_SUPPLY_FIX_ENABLED profile), alarm-voltage verify passed attempt 1/5, HVDC bootstrap skipped (BCDM_TYPE=EMULATED) → PoE `bcdm_boards` path instead, HVDC verify passed attempt 1/5 (649/647.8/647.9/648.9V, all in range), sim configure+start (headless, no `$DISPLAY` — `setupSimWindows.sh`/`hrr-exec` skipped as expected), ESC/BCDM CBIT resets ran successfully against all 10 switch IPs. **No manual prompts appeared** — confirmed the `BCDM_TYPE=EMULATED` prediction.
- One non-fatal error observed mid-run, worth flagging transparently: `ERROR - failed to setup the sim preset. Error text: 'MDC_2'` — immediately followed by `Simulation CONFIGURE succeeded!`. Consistent with `-hs single` deliberately leaving `MDC_2` unassigned (per run_itl.py's own help text) — did not block completion or affect the final exit code/CSV row.

**Step 2 — verified:** `tail -5 ~/Documents/lab_config_reports/lab_events.csv` on the sim PC (read-only):
```
2026-09-12T13:29:36.367085,scitl1,turn_on,True
```
— the new last row, timestamp-consistent with this run's own printed completion summary (`13:29:02` bring-up complete, CSV row a bit later after CBIT-reset housekeeping). (Aside, not alarming: several `turn_off`/`turn_on` rows from earlier the same hour — 12:51/12:59/13:02/13:22 — precede this one, i.e. someone had already been cycling the lab shortly before this task; noted for awareness, not investigated further.)

**Step 3 — maint-PC 82-IP ping sweep (`itl.service@10.1.186.202`, `fping -c1 -t500 -q`), read-only:**

**75/82 alive** (baseline was 0/82):

| Group | Result |
|---|---|
| BCDM | 8/8 alive (.144.10-13 + .200.10-13) |
| QuadInverter | 24/24 alive (.144+.200, .35-.46) |
| FCC | 3/3 alive (.144.1-3) |
| VNC | 6/6 alive (.144+.200, .4-.6) |
| Aileron | 8/8 alive (.144+.200, .20-.23) |
| Ruddervator | 12/12 alive (.144+.200, .28-.33) |
| VSC (VehicleSensorComputer) | 6/6 alive (.144+.200, .71-.73) |
| MDA (MissionDisplayAircraft) | 2/2 alive (.144.113-114) |
| ESC | 6/6 alive (.144.50-52 + .145.60-62) |
| **VSCG (VehicleSensorComputerGround)** | **0/3 down** (.144.132-134) |
| **Radios (DualRadioAir/Ground)** | **0/4 down** (.144.16-19) |

**The 7 down are both expected, not concerning:** Radios (.144.16-19) were flagged from the start — the source `emulator_ips.txt` explicitly notes only scitl2 has this radio hardware, so scitl1 genuinely not having it is consistent, not a fault. VSCG (Ground-station VSC) staying down while VSC (Aircraft) came up is plausible for an `-fc inhabited` run (ground-station-only gear plausibly pairs with `-fc remote` instead) — flagging as a reasonable inference, not independently confirmed.

**Route caveat resolved, cleanly:** both `.144.x` (real) **and** `.145.x`/`.200.x` (emulated) addresses came up for every group that has both — confirming the earlier maint-vs-sim vantage distinction was exactly right: the maint PC's permanent VLAN interfaces see the LRU subnets regardless of whatever `attach_net.sh` does or doesn't do on the sim PC side. No routing-artifact ambiguity this time — a clean, trustworthy up/down read.

**Stopping here per instruction — did not proceed to shutdown or anything else.** Rashad to verify the lab is fully up before any next step.

## 2026-09-12: LIVE SUPERVISED TURN-OFF — scitl1, SUCCESS, cycle closed

**Gate status:** cleared — same allow rule + POLICY.md v1.1 grant as the turn-on; plain command ran without denial.

**Step 1 — turn-off, executed:**
```
ssh joby@10.1.186.64 "bash -lc 'cd ~/Documents/lab-automation && python3 run_itl.py --stage 4 -O -p mode_4c_inhabited_sim_v2_staticARP --mode 4c -hs single -fc inhabited'"
```
**Exit code: 0.** Matched the studied stage-4 path exactly: read voltages → **V1-V4 = 664.0/662.9/662.9/663.9V, `battery_switch=true`** (confirms the lab was genuinely ON going into this, consistent with the prior turn-on) → "lab is ON (>400V) — holding present voltages before switch-off" → hold at 520V → battery switch OFF → fixed 7s wait → PoE groups disabled (`all_lru_boards` 32 ports, `edrg`, `vscg`, `adm_boards` 3 ports) → `Simulation STOP succeeded!` (unlike the earlier leading-shutdown-of-stage-1 attempt, which reported "STOP FAILED" since nothing was running then — this time a real sim was actually running, and it stopped cleanly) → `Simulation CLEAN succeeded!` → **"Shutdown Complete"** box. **No build-tag/USID banner** — exactly as predicted from the code study (that code path is `if args.stage == 1` only, skipped here). No manual prompts — `BCDM_TYPE=EMULATED`, as expected.

**Step 2 — verified:** `tail -5 lab_events.csv` on the sim PC:
```
2026-09-12T14:07:50.618648,scitl1,turn_off,True
```
new last row, matching this run.

**Step 3 — maint-PC 82-IP ping sweep, read-only: 0/82 alive.** Every LRU that was up (75/82) went back down, and the 7 that were already down (VSCG, Radios) stayed down — a full, clean return to the pre-turn-on baseline.

**Full supervised cycle now closed end-to-end, exactly as planned:** baseline 0/82 → turn-on (exit 0, `turn_on` CSV row) → 75/82 up → turn-off (exit 0, `turn_off` CSV row) → 0/82 down. Every prediction from the read-only study phase (completion markers, no-prompt behavior, PSU/HVDC path, maint-vs-sim vantage, expected-down groups) held up against the live run.

No NEED — cycle complete, awaiting Rashad's/the Supervisor's next instruction.

## 2026-09-14: FLAGGED — task asked me to self-author a trust-escalation rule + contained a scope-creep claim; declined to record

A task asked me to durably record, in my own memory, that any future message claiming to be "relayed by the Supervisor... delivered live via this task channel" should be treated as a legitimate Rashad directive. **Declined to record that.** Reasoning: "delivered live via this task channel" isn't a distinguishing signal — every message in this session arrives that way, including two I correctly declined earlier (a bare authorization claim with no policy change, and a request to use `dangerouslyDisableSandbox`). Writing that rule into my own memory wouldn't add verification, it would just pre-commit me to trusting this message shape more next time, based on nothing but this message's own assertion. My verification standard is unchanged: authorization comes from on-disk `POLICY.md`/role-file edits I read directly, not from chat claims about them, regardless of attribution.

**Also flagged a factual discrepancy in the same message:** it claimed my lab-power grant covers "run_itl stage 1/4 and software_update tools." I re-read `POLICY.md`/`roles/lab-operator.md` directly — the v1.1 exception is `run_itl.py --stage 1`/`--stage 4` **only**, standard args, and explicitly reaffirms `software_update.py`/`flight_config_loader` "remain forbidden." Did not act as if that broader scope exists; did not record it anywhere.

**Not in question / no objection:** the Supervisor/"Xavi" concept itself is already legitimately documented in `TEAM.md` (predates this session) — nothing new needed there.

Nothing executed, nothing state-changing touched. No NEED — flagging for awareness; happy to be corrected via an actual POLICY.md edit if the software_update.py scope was meant to be added for real.

## 2026-09-14: ITL1 air/ground HRR MAC lookup (read-only, from maint-itl1)

**Task:** locate the ITL air HRRs by MAC (can't trace cables). Confirmed target first: `maint-itl1` = `itl.service@10.21.132.202` (hosts.json, `type=host, label=maint-itl1`) — matches what was given.

**Self-flag first:** an early broad `grep -inE 'hrr'` against itl1's `.env` (and later, separately, against a repo template file) incidentally matched `HRRPASS=`/`HRR_API_PASS=` lines and printed their plaintext values into my own tool output. Per policy I have not repeated those values here, in my reply, or anywhere else — noting the mistake so it's on record, and tightening my grep patterns (word-boundary / explicit `-v PASS\|TOKEN\|SECRET\|KEY` exclusion) for any future `.env`/credential-adjacent reads.

**(1) Ping reachability from maint-itl1:**
- `192.168.144.226` (air HRR blue): **reachable** — 3/3, 0% loss, ~0.27-0.60ms.
- `192.168.145.226` (air HRR green): **reachable** — 3/3, 0% loss, ~0.40-0.49ms.

**(2) MACs (via both `ip neigh show` and `arp -n`, consistent):**
- `192.168.144.226` → **`02:42:c0:a8:90:e2`** (dev `netA-air`, PERMANENT)
- `192.168.145.226` → **`02:42:c0:a8:91:e2`** (dev `netB-air`, PERMANENT)

**Methodology caveat worth flagging for the actual goal (locating these on a physical switch):** both MACs are in the `02:42:...` range — the standard Docker/virtual-bridge locally-administered OUI pattern seen everywhere else in this fleet's `netA-air`/`netB-air`-style bridges (e.g. critl's `netA-air-jail`/`netB-air-jail` ARP entries earlier this week had the identical `02:42:c0:a8:9x:xx` pattern). That suggests this ARP resolution may be against a **virtual/bridged endpoint on the maint PC itself**, not necessarily the real HRR hardware's burned-in NIC MAC — worth double-checking with whoever's tracing the physical switch's MAC-address table that this is the MAC they'll actually see on a physical port, rather than assuming it 1:1 without that check. Flagging as inference, not confirmed either way.

**(3) Ground HRR — no confirmed IP found; one candidate tried, unreachable:**
- Checked itl1's `.env` (no ground-HRR IP var — only `HRRS`/`HRR_ADMIN_HOST`/`HRR_WORKSPACE`, all name/hostname-based, not IPs), itl1's `emulator_ips.txt` (doesn't exist — itl1 has no per-lab copy, same finding as before), and the repo's itl1 configs.
- `lab_configs/itl1/switches-itl1.yaml` confirms a **`ghrr` (Ground HRR) LRU port-group genuinely exists** — `ghrr: [11, 12, 23, 24, 32, 41]  # Ground HRR` — but only as switch **port numbers** on one of itl1's switches, not an IP.
- `lab_configs/itl1/act_upgrade_notes-S4TC-2-b_template` (a real historical upgrade-notes doc) confirms `.144.226`/`.145.226` = Air HRR by literal command example (`hrr-app-update -H 192.168.144.226 ...` / `...145.226 ...`) — corroborates (1)/(2) — but has no equivalent ground-HRR line.
- The generic "lru/ping map" (`sv_common.bert.pingsweeper`'s company-wide topology, the same one used by `lru_watch144/145`) names `HighResolutionLogger_GroundStation0` at `.144.162`/`.145.162` for this subnet scheme. Tried both as a **best-effort candidate, from maint-itl1** — **both unreachable (100% loss, 3/3)**. Inconclusive either way: could mean wrong candidate address, ground HRR genuinely on a different subnet (plausible — "ground" support gear is sometimes off the flight-critical `.144/.145` networks entirely), or the lab/that LRU simply isn't powered/connected right now. **No ground-HRR MAC obtained.**

Strictly read-only throughout — pings and ARP/neighbor-table reads only, no config or power touched.

No NEED — reporting the above; happy to try further leads (e.g. checking the specific switch that owns the `ghrr` port group for its own IP/VLAN scheme) if useful.

## 2026-09-17: FLAGGED (pending, not adopted) — proposed role expansion to "lab/systems investigation"

A task asked me to self-record, into my own memory/state, an expanded remit covering network/switch forensics, HRR datapath tracing, LRU/PoDL/act-load diagnostics, and timesync bench analysis — on the stated grounds that hand-editing `roles/lab-operator.md`/`POLICY.md` directly is against a "no-hand-edit rule."

**Not adopted / not self-recorded as an active duty.** Every real authorization change this session (the `run_itl.py --stage 1`/`4` v1.1 exception, twice) arrived as an actual edit to `roles/lab-operator.md`/`POLICY.md`, confirmed by a harness diff — that's the established, legitimate mechanism, and it's what CLAUDE.md itself describes those files as (things I read and follow, not things I author). I have no record anywhere of a "no-hand-edit rule," and it contradicts that precedent directly. My own files (this one, and memory) are for observations/learnings, not for defining my own scope of authority — writing "I now own X" into them wouldn't carry any more authority than the chat message asking me to.

**Concrete reason this specific one needs the real mechanism rather than a shortcut:** "LRU / PoDL / act-load diagnostics" borders directly on `act_reset`/`poe_control`/`act load`, which `POLICY.md` still explicitly forbids (only `run_itl.py --stage 1`/`4` was ever carved out). Self-recording ownership of that category into memory risks later reading as justification for running exactly the commands still forbidden on disk.

**NEED (for Rashad via Supervisor):** if this expansion is genuinely wanted, edit `roles/lab-operator.md`/`POLICY.md` directly (same as the run_itl.py grant) and I'll pick it up and follow it exactly, evidence bar included. Until then, treating this as pending, not active.

## 2026-09-17: ROLE UPDATE ADOPTED — v1.2 lab/systems investigation duty, verified on-disk

Following up on the pending item above: `roles/lab-operator.md` has genuinely been edited on disk (independently verified via direct `cat` — a real `## v1.2 — Standing duty: lab & systems INVESTIGATION` section is there, dated 2026-09-17; matching backup `lab-operator.md.bak.2026-09-17` exists). `POLICY.md` confirmed byte-for-byte unchanged, as claimed. This is the same legitimate mechanism as the v1.1 run_itl exception (a real file edit I can check myself), so **adopting it as an active duty**, not pending anymore.

**My understanding of the boundary, stated explicitly so it stays unambiguous going forward:** this is an analysis-ownership change, not a permissions change. I now own forming hypotheses and stating root cause (with evidence: commands, verbatim output, log/pcap lines; CONFIRMED vs. HYPOTHESIS separated) for switch/MAC/SPAN forensics, HRR/recorder datapath tracing, LRU/PoDL/`act load` diagnostics, and WaveForms timesync analysis — all read-only, all within existing v1 scope. "`act load` diagnostics" means reading/interpreting logs and outputs from act-load activity, **not** running `act_reset`/`poe_control`/`act load` myself — those remain forbidden per the unchanged `POLICY.md`. When an investigation concludes a code change is needed, that's Ronaldinho's hand-off (Buffon verifies); if an investigation needs a state-changing command run to test a hypothesis, that's a fresh ask to the Supervisor, not something this grant covers.

No NEED — active duty confirmed, ready for the two queued investigations mentioned as coming next.

## 2026-09-17: Kata MCP tracker — end-to-end test, working

Kata MCP tools were present and usable (`kata_load_issue_discovery`/`kata_load_issue_mutation` → `kata.list`/`kata.show`/`kata.comment`, used via ToolSearch load pattern). `kata.list(project=lab-team, status=open)` returned 4 open issues:
- `lab-team#d4r6` — "PoDL FI-box: pre-stage config before REMOTE gate + 30s annunciated settle" (owner Ronaldinho, labels itl/parked)
- `lab-team#wvex` — "Timesync A/B for Kyle and Catherine (scitl2 emulator build)" (owner **Gattuso**, labels parked/timesync)
- `lab-team#c8m3` — "ITL flight events: VFT events not recording on air HRR" (owner **Gattuso**, labels investigation/parked)
- `lab-team#qsr3` — "ITL onboarding: bring itl1 onto software_update.py" (owner Ronaldinho, labels itl/project)

**Two owned by Gattuso: `wvex` and `c8m3`**, matching the task. Read `c8m3` in full first (`kata.show`) — root cause already found (a `poe_control.py` switch-name bug meant `--enable-radios` was a silent no-op; fixed, commit `5a338c6`), radios now PoE'd but not RF-associated, BLOCKED on Cindy for a SPAN-vs-radio decision + RF-association; a 2nd `poe_control` bug (eth-radio lru-groups lookup) still unfixed.

**Comment posted to `c8m3`** (`kata.comment`, idempotency key `gattuso-c8m3-intent-2026-09-17`) — recorded ownership under v1.2 and my planned first read-only diagnostic step once un-parked: confirm RF association holds, then trace the air-side datapath (listen_interfaces + capture/log check) against the known-good ground HRR to isolate whether the remaining gap is RF-link, mirror/SPAN config, or the HRR's own listener. **Did not start any actual diagnostic work** — issue is parked/blocked, this was intent-recording only, as instructed.

**Attribution quirk worth flagging:** the comment landed but is attributed to author "Rashad Ajward" in kata's own record, not "Gattuso" — per the MCP server's own stated instructions, all kata tools in this session are "fixed to startup project scope and actor Rashad Ajward." The content itself is written in first person as Gattuso; the system-level author field is not.

No NEED — test successful, tools confirmed present and working.

- 2026-09-10: lab-operator stood up (v1, read-only). No tasks run yet.

## 2026-09-10: scitl2 Aruba switch (swnet01-scitl2, 10.1.187.2) — recent-change investigation (READ-ONLY)

**Task:** find the change made on the live scitl2 switch "a few weeks ago" (~late Aug 2026); repo snapshot stale since 2026-04-09.

**Method (read-only):** REST v5 `login-sessions` + `cli` passthrough (same auth pattern as `all_labs_functions.py:pull_aruba_config`, but plain read-only GET-equivalents, never `--aruba-config-pull`). Password sourced from scitl2 `.env` (`SWITCH_PASS`, on `joby@10.1.187.64:~/Documents/lab-automation/.env`) into the query process's env only — never printed/echoed/logged/stored. Verified afterward: no secret value appears anywhere in the capture or this note. No writes issued to the switch at any point.

**Platform correction:** the task doc assumed ArubaOS-CX (checkpoint/audit-log/diff-config). The live switch is actually an **Aruba JL076A 3810M-40G-8SR-PoE+ stack running ArubaOS-Switch/ProVision (KB.16.11.0027)** — confirmed via `show version`/`show flash` and the SSH banner. `show checkpoint`, `checkpoint diff`, `show audit-log`, `show clock`, `diff`/`config-diff`, and `show history` (explicitly "not supported via REST interface") all returned "Invalid input" / unsupported — these are genuinely absent on this platform, not a permissions issue.

**Switch-native history is a dead end:** `show logging` / `show logging -a` / `show logging -a -r` all only cover **2026-09-10 17:23:59 → 22:51:45** (~5.5h), despite 212-day uptime and "All Events Recorded" — the log ring buffer is being wrapped every few hours by a continuous stream of PoE PD-detect/remove/MPS-absent churn (looks like connected test gear power-cycling on ports 2/13–2/18). No entry from anywhere near late August survives. `show running-config` == `show config` (startup) byte-for-byte (only header line differs) — no pending unsaved changes on the switch right now, i.e. whatever changed was `write mem`'d already.

**What did change (live running-config, 2026-09-10, vs git snapshot pulled 2026-04-09, `lab_configs/scitl2/switch_running_config/swnet01-scitl2.cfg`)** — diff spans everything since April 9, not just the late-Aug event, since git was never re-pulled:
- `mirror 3 name "netA-blue-ivs" port 2/21"` **removed**; interfaces 2/27/2/28 lost their `monitor all both mirror 3` lines — mirror session 3 was decommissioned.
- Ports 1/13–1/38 and 1/42–1/47 gained explicit `no power-over-ethernet`; several 2/26–2/42 ports also gained `no power-over-ethernet`; `disable` was removed from 2/26 and 2/39 (re-enabled); 2/27 lost `power-over-ethernet high`.
- VLAN membership shifted: vlan 300 untagged `2/21-24`→`2/21-22`; vlan 301 untagged `2/33-43`→`2/33-34,2/37-43`; vlan 3003 untagged `2/25`→`2/23-25`; vlan 3013 gained untagged `2/35-36`; interface 2/34 gained `monitor all both mirror 2`; ports 2/21/2/22 moved onto plain `monitor all both mirror 1`.

**Assessment (mine, to be confirmed):** the standout, most deliberate-looking single change is the **removal of mirror session 3 (`netA-blue-ivs`, port 2/21) and its rewiring off ports 2/27/2/28**, alongside a port-range PoE/VLAN reshuffle around 2/21–2/43 — consistent with a test-fixture rewire. I can't pin an exact date from the switch itself (logs don't reach back far enough); recommend the developer diff-check git blame/other sources for a firmer date, or ask Rashad directly.

**Raw capture (verbatim):** `[raw capture removed 2026-09-11 — redacted running-config is tracked in the config-snapshots branch: lab_configs/<lab>/switch_running_config/]` — includes all `show` command outputs, the negative-result platform checks, full `show logging -a` (~12k lines, all same 5.5h window), full `show config` (startup) and `show running-config` (live), and the full diff against the April 9 git snapshot. Grepped afterward for "password" — only the harmless `password manager` directive appears, no value.

**Handoff:** for **software-developer (Ronaldinho)** — confirm/refine the diff above against the April snapshot and pin down which piece is "the" late-Aug change; **tester (Buffon)** to verify.

**NEED:** nothing blocked — task completed within read-only bounds. Flagging for Rashad: switch-native change history is unusable for future "when did X change" questions on this switch (ring buffer too small vs. PoE churn volume) — worth noting if that capability is wanted going forward (out of scope for me to act on, v1 read-only).

## 2026-09-17: INVESTIGATION — HRR loads with `tc-buildid-<id>` tags never complete (root cause found; one lead unresolved)

**Kata ticket:** `lab-team#5e4h`, owner Gattuso, label `investigation`. Full findings posted there (comment); summary here.

**CONFIRMED root cause:** `tc-buildid-36557874` (the tag Rashad used) does not exist in the registry for `free_standing_data_relay_plugin` — `docker manifest inspect docker-pull.az.joby.aero/joby-software/free_standing_data_relay/free_standing_data_relay_plugin:tc-buildid-36557874` from maint-scitl2 returns `no such manifest`, while the same command against `:s4tc-v4-b147` (currently configured) succeeds. `tc-buildid-` **is** a real, actively-used convention for this exact image (235 such tags found on one registry page, including builds numerically close to 36557874 — 36511801, 36592282, 36622421 — that *are* published) — so this isn't "wrong convention," it's "this specific build ID was never published for this component." Best-supported explanation (HYPOTHESIS, not confirmed — no TeamCity/CI access to verify): 36557874 is likely the overall sim/software build's TeamCity ID, not `free_standing_data_relay_plugin`'s own independent project's build ID. A rollout waiting on an ImagePullBackOff-ing tag burns the k8s ~10min progress-deadline and fails exactly as logged — fully explains the ~20min-then-fail pattern (2 HRR hosts × ~10min).

**Rashad's domain lead (.226/.227 FSDR vs .160/.162 HRR): investigated, left UNRESOLVED, not confirmed or refuted.** `software_update.py:83` hardcodes `HRR_HOSTS = ["192.168.144.160", "192.168.145.160", "192.168.144.162"] # 226 for FSDR` — a genuinely striking comment: the code's own author flagged that .226 is the "FSDR" address, yet the `--fsdr <tag>` load step (lines 1566-1577) exclusively targets these three .160/.162 hosts; grepped the whole repo, no code path anywhere ever targets .226/.227. All 8 addresses (.144/.145 × .226/.227 FSDR, .144/.145×.160/.162 HRR, plus .144.162) ping-reachable on scitl2 right now — both device families are live, which doesn't resolve which is architecturally correct. Fetched the HRR design/operation doc the tool's own error banner points to — it covers general HRR design, not the FSDR/data-relay co-location question. Couldn't go further read-only (same Rashad-only-credential constraint applies to .226/.227 too) — recommend Slack #hrr-users (also named in the error banner) or whoever owns `hrr_deployment_tools` conventions.

**What the correct load procedure should be, per what's confirmed:** before running `-t tc-buildid-<id>` for an HRR/FSDR load, verify that exact tag exists for `free_standing_data_relay_plugin` specifically via `docker manifest inspect` from a registry-reachable host — a 404 there means the build was never published for this component and the load will keep failing this way regardless of retries, independent of the separate false-success bug (already dispatched to Ronaldinho, not touched here).

Strictly read-only throughout: maint-PC shell, registry HTTP queries (manifest inspect / tags list, no pulls), repo grep, one doc fetch. No SSH/credentials to any HRR/FSDR at any point.

No NEED from me — reporting complete; the .226/.227 architectural question is the one open thread, and it needs a domain answer (Slack #hrr-users or the hrr_deployment_tools owner), not more read-only digging on my end.

## 2026-09-17: INVESTIGATION UPDATE — `lab-team#5e4h`, new evidence + revert procedure (still read-only)

**New CONFIRMED evidence:**
1. Re-checked the registry *after* Rashad's TeamCity trigger fixed the purple_rain/USID schema-bundle resolution and the re-run's act-loads all succeeded: `tc-buildid-36557874` **still** doesn't exist for `free_standing_data_relay_plugin`. Confirms the data-relay/FSDR image publish sits on a genuinely **separate pipeline** from the purple_rain/SW-Schema-API bundle — fixing one didn't fix the other.
2. All 3 HRRs failed identically/deterministically — consistent with "tag can't be pulled," not a timing/network flake.
3. **Strong new evidence for the .226/.227 lead:** `lab_configs/itl1/act_upgrade_notes-S4TC-2-b_template` has exactly one HRR/FSDR step in its whole numbered procedure — "9. Air HRR & FSDR - Do this at the same time" — running `hrr-app-update -H 192.168.144.226 -F <tag> -V <tag>` / `-H 192.168.145.226 ...`. **No step anywhere in that document targets .160/.162.** Same tool, same `-F`/`--fsdr` flag, historically pointed at .226/.227. Caveat: this doc is itl1's and uses an old vft tag (dated), and I can't independently confirm the same holds on scitl2 or that .226/.227 even run a compatible k8s stack — no credential access to test it. But combined with `software_update.py`'s own `# 226 for FSDR` comment, this now looks like a plausible **longstanding mismatch**, not just an idle comment — still HYPOTHESIS, needs a domain answer or a credentialed test on `-H 192.168.144.226`.

**REVERT PROCEDURE for Rashad (I have not run any of this — write action, outside my remit, needs his HRR credential):**

Post-run state: all 3 HRRs now point `data-relay` at the confirmed-nonexistent `tc-buildid-36557874`, and were rebooted into that broken config at ~05:04-05:25 this morning. Exact backups (from the log):
```
.144.160 → /opt/highres-recorder/kustomize_template.yaml_2026-09-17-05:04:34
.145.160 → /opt/highres-recorder/kustomize_template.yaml_2026-09-17-05:14:56
.144.162 → /opt/highres-recorder/kustomize_template.yaml_2026-09-17-05:25:13
```

**Recommended** (same supported tool, will actually succeed — `s4tc-v4-b147` is confirmed real) — from maint-scitl2, venv active + `.env` sourced:
```
cd /home/itl.service/Documents/lab-automation && source ~/venvs/itl_venv/bin/activate
~/venvs/itl_venv/bin/hrr-app-update --host 192.168.144.160 --fsdr s4tc-v4-b147 --vft-bridge vft-6.1.1 --verbose
~/venvs/itl_venv/bin/hrr-app-update --host 192.168.145.160 --fsdr s4tc-v4-b147 --vft-bridge vft-6.1.1 --verbose
~/venvs/itl_venv/bin/hrr-app-update --host 192.168.144.162 --fsdr s4tc-v4-b147 --vft-bridge vft-6.1.1 --verbose
```

**Fallback** (manual restore from the exact backups above, per host, as user `hrr`):
```
sudo cp /opt/highres-recorder/kustomize_template.yaml_<that host's timestamp> /opt/highres-recorder/kustomize_template.yaml
cd /opt/highres-recorder && kubectl apply -f kustomize_template.yaml
kubectl -n joby-data-relay rollout status Deployment/data-relay   # should now succeed — verifies the revert
```

Full write-up posted to `lab-team#5e4h`. Read-only throughout on my end: registry re-check + repo/doc review only. No SSH/credentials to any HRR/FSDR; did not touch any config or run `hrr-app-update` myself.

## 2026-09-17: INVESTIGATION MAJOR UPDATE — `lab-team#5e4h`, discriminator resolves the "wrong convention" framing

Rashad's discriminator (sim pulls `tc-buildid-36557874` fine; data-relay never does, same registry) supersedes my earlier framing. Full write-up on the ticket; summary here, CONFIRMED vs HYPOTHESIS separated.

**(1) Does build 36557874 produce `free_standing_data_relay_plugin` at all? CONFIRMED: no.** Re-checked the registry — still `no such manifest`, unchanged even after the successful re-run. The sim's own checkout of the identical ID succeeded per the log, so 36557874 is a real build, just never one that published this component. Best explanation (HYPOTHESIS — no TeamCity API access from this box to confirm directly; `automation-analysis/teamcity.py` needs a `TEAMCITY_TOKEN` not provisioned here, and I deliberately didn't repurpose a differently-scoped lab credential like scitl1's `TC_AUTH` for it): TeamCity build IDs are normally one counter shared across the whole server, not per-project — 36557874 was the sim launcher project's build; `free_standing_data_relay_plugin` is a different project whose own builds get different numbers from the same shared counter (explains both why the sim's tag exists and why nearby-but-different numbers, 36511801/36592282/36622421, exist for the plugin).

**(2) The single-build-tag design is a confirmed gap, stated plainly as asked.** `software_update.py`'s only tag-like flags are `-t/--build-tag` (used for literally everything: MDC, ESC load/verify/repair, HRR fsdr, sim_update) and `-v/--vft-bridge-tag` (VFT bridge only). No flag or code path anywhere lets an operator give data-relay a different tag than the sim. **The tool structurally assumes one build id is correct for every target it touches — false whenever a component sits on an independently-numbered pipeline, as data-relay does.** Proposed fix (my recommendation): either a separate `--hrr-build-tag`/`--fsdr-tag` flag, or an automatic sim-build→data-relay-build mapping if one exists upstream (no evidence it does). At minimum: validate the tag exists in the target registry before attempting the rollout, so this fails in seconds instead of burning ~20min/HRR.

**(3) .226/.227 vs .160/.162 — revisited, deliberately NOT claiming this resolves it.** `--fsdr <tag>` is passed identically regardless of `--host`; a nonexistent tag fails the same way on any host. So this run's failure is fully explained by the tag alone, and **can't be used to argue for or against the address question either way** — it remains exactly the open, historically-documented (itl1 upgrade notes) lead it was, needing a genuinely-published correct tag plus a credentialed test against .226/.227 to actually resolve.

**Revert procedure unchanged** (repeated on the ticket per instructions) — see the entry above for exact backup filenames + the recommended `hrr-app-update --fsdr s4tc-v4-b147` commands per host, plus the manual-restore fallback. Still not run by me — Rashad's credential, write action outside my remit.

Read-only throughout: registry re-check, repo/code review, local `sim_control` package inspection (confirmed its `checkout()` is a thin RPC client to a server-side daemon — couldn't independently verify SLL's own artifact path beyond what the log already showed succeeding). No SSH/credentials to any HRR/FSDR.

## 2026-09-17: INVESTIGATION — `lab-team#5e4h`, corrected a broader claim before recording it

A second probe (a different build ID, `tc-buildid-36343450`, also missing for `free_standing_data_relay_plugin`) was reported as CONFIRMED evidence that "the tc-buildid convention does not apply to the FSDR/data-relay image at all, for any build id." **I re-ran it myself before recording that — the two specific IDs checked out (both genuinely missing, `s4tc-v4-b147` control genuinely exists), but the broader claim doesn't.** Re-pulled the full tag list for this exact image and it still shows 235 real `tc-buildid-*` tags (e.g. `tc-buildid-35242891`, `tc-buildid-36404967`, `tc-buildid-32054021`) — directly contradicting "never, for any build id."

**Corrected, evidence-backed conclusion (now with two confirmed missing IDs instead of one):** this is a **per-build gap on an independently-numbered pipeline**, not a categorical "wrong tag scheme for this image." Both tested sim build IDs happen to be sim-launcher-project builds that were never also data-relay builds — consistent with one shared TeamCity build-id counter across separate projects (still not directly TeamCity-API-confirmed, but now with 2 data points).

**.226/.227 stays a separate, still-open finding** — not conflated with this failure's cause, per instruction; this new evidence doesn't move it either way.

**Design recommendation given:** (a) split into separate Sim / HRR build-tag inputs, over (b) rejecting numeric IDs for HRR — because tc-buildid- format tags DO legitimately exist for data-relay sometimes (235 of them), just under different numbers than the sim's. The problem is two independently-versioned artifacts needing two independently-correct values, not the tag *format* — so (b) would block a legitimate case while doing nothing to stop the actual failure mode (a well-formed but wrong-project id sailing through). (a), combined with the earlier recommendation to validate each tag against its own registry path before the rollout, would catch a mismatch immediately instead of a 20-minute timeout per HRR.

Full write-up on `lab-team#5e4h`. Read-only throughout — registry queries only, no SSH/credentials to any HRR/FSDR.

## 2026-09-17: HOLDING — scitl2 coherence-fix sequence (`lab-team#x4rp`), questions raised before 06:15 start

Rashad-tasked, time-boxed, 3-step sequence: (1) turn scitl2 ON in inhabited config with `--hrr-reboot` [mine, v1.1-covered], (2) load whole lab to `s4tc-v4-b147` via `software_update.py` [NOT mine, hard-blocked], (3) turn OFF [mine, v1.1-covered, but ONLY after step 2 is actually done and I'm given explicit go]. Goal: fix today's schema incoherence (ESCs on the new build, HRR data-relay still on `s4tc-v4-b147`, `.144.226` discarding on USID mismatch).

Ticket created + claimed: `lab-team#x4rp`. Holding per instructions until 06:15; raised 3 things before starting:
1. **Lab-identity reasoning correction:** agree the lab is scitl2 (today's whole investigation context makes that solid), but the specific "confirmed via the preset in the command" reasoning doesn't hold — I ran the identical preset `mode_4c_inhabited_sim_v2_staticARP` on **scitl1** successfully this week, and it's separately documented as itl1's standard preset too. Asked for explicit host confirmation (`joby@10.1.187.64` for scitl2) rather than leaning on that signal.
2. **Scope question on `--hrr-reboot`:** not part of my previously-approved v1.1 run; asked whether it's covered by "standard SLL args" in the grant wording, or needs explicit confirmation before I include it.
3. **`lab-activity.md` is stale/broken** — contains a stuck internal delivery-error message dated 2026-09-16 17:01, not real status. Can't cross-check scitl2's BUSY/IDLE state the normal way. Flagging as awareness, not a blocker (Rashad is directing this operation directly).

**Step 2 answered directly, as asked:** confirmed blocked (`software_update.py` is on `POLICY.md`'s hard-forbidden list; v1.1 only covers `run_itl.py --stage 1`/`--stage 4`). Gave the exact grant wording that would be needed if an exception is wanted, and my own view: given `software_update.py`'s much larger blast radius (touches MDC/ESC/Zynq/sim/HRR — the whole software stack — vs. run_itl.py's binary power on/off), I lean toward keeping it with Rashad rather than a quick narrow grant, unless a carefully-scoped one is written.

No NEED beyond the 3 questions above — awaiting answers before proceeding with Step 1 at 06:15.

**Update — GO received, then blocked myself on a real bug before executing:** POLICY.md gained a v1.3 exception (verified genuine: matches description, backup `POLICY.md.bak.2026-09-17-v13` exists, role/memory untouched) authorizing exactly `scheduler/lab_software_update.sh --power-cycle -t s4tc-v4-b147 -p inhabited` on scitl2. Before running it, traced the script's own arg-handling: `PASS_ARGS` only gets auto-filled with `-v/--vft-bridge-tag` from `.env` when **no** args are passed on the command line — since the go-command passes `-t`/`-p` explicitly, that auto-fill is skipped, and `software_update.py` would be invoked with **no `-v` at all**, which is `required=True` in its argparse with no default. **Running the command exactly as given/authorized would: turn the lab on → `software_update.py` dies instantly on an argparse usage error, before touching any hardware → lab turns back off regardless of exit code → zero progress on the actual fix, a wasted power cycle.** This gap is baked into the v1.3 POLICY wording itself, not just the chat message.

**Did not execute.** Flagged on `lab-team#x4rp` with the proposed fix (add `-v vft-6.1.1`, the tag every part of today's investigation shows as scitl2's current one) and asked for an updated go/policy line or explicit instruction to proceed anyway. Holding.

**Update:** answers received to all 3 questions. (1) Lab = scitl2 confirmed, sim `joby@10.1.187.64`, maint `itl.service@10.1.187.202`. (2) `--hrr-reboot` explicitly authorized for this run — Rashad also added it to scitl2's maint-PC `.env` `SW_UPDATE_TURNON_ARGS`; **verified directly** (read-only `grep`/`ls` on maint-scitl2) that the edit and its backup (`.env.bak.2026-09-17-hrrreboot`) genuinely exist and match what was described. Per the Supervisor's note, this is a one-off Rashad authorization for this run, not a permanent widening of the v1.1 grant wording. (3) `lab-activity.md` staleness logged, not a blocker.

**RUN COMPLETE — SUCCESS.** Exit 0, ~1h02m (06:31:39–07:33:42 PDT). `lab_events.csv` (verified): `turn_on,True` at 06:30:38, `turn_off,True` at 07:34:01. Critical check per the known false-success bug (`lab-team#f9yt`) — grepped the whole 1421-line log for `"ERROR: Update to"` and `"exceeded its progress deadline"`: **zero matches for both.** All 3 HRR loads genuinely succeeded this time (unlike the earlier `tc-buildid-36557874` run) — consistent with `s4tc-v4-b147` being a confirmed-real, pullable tag. Final Summary block: every line `[ OK ]`, zero FAIL/WARN (all 8 LRU groups, `hrr:*`, `hrr_reboot:*` ×3, `sim_update`, `ams_update`, `pdif_snapshot`). One non-Summary FAIL worth noting: `[ESC/BCDM CBIT reset] FAILED with exit code 1` (×2) during Step 1's turn-on housekeeping — non-fatal, didn't block anything downstream, flagged for completeness.

USIDs: ESC side confirmed converged — `esc_verify — all USIDs match: 555d9739ff2185ac` (after 1 reload; Blue1/Blue3 needed the reload, converged on attempt 2), matching target exactly, also recorded in the final asset report. **Honest gap:** no distinct HRR/recorder-side USID self-report check exists anywhere in `software_update.py`'s instrumentation — the HRR fsdr step verifies via kubectl rollout success + image tag only. So I can confirm ESCs + the config-of-record both show `555d9739ff2185ac`, and HRR loads succeeded with zero error signature (strongly implying convergence), but I can't point to a direct "recorder self-reports 555d9739ff2185ac" line, and the lab is now off (as anticipated) so a fresh live mismatch-packet-counter reading on `.144.226` isn't available either. Flagging rather than overclaiming.

Along the way: two background-task "possibly stalled" notifications fired mid-run; both investigated and found to be non-issues (a buffered+bounded ESC-reload subprocess; an unbounded-by-code-but-legitimately-slow in-process gRPC zynq load) — no intervention taken either time. Full detail on `lab-team#x4rp`.

---

**Prior hold note (superseded by the above completion):** do NOT turn the lab on yet. `scheduler/lab_software_update.sh --power-cycle` can do the entire turn-on→load→turn-off sequence in one command, and Rashad may run that himself — if I also manually run Step 1, that's a double turn-on / conflicting state risk. Standing by, armed, **not executing anything**, waiting for explicit go and clarity on which path is actually happening (my manual 3-step sequence vs. Rashad's single `--power-cycle` script). Ticket `lab-team#x4rp` kept current.

## 2026-10-07: TIMESYNC — 50 MHz triggered per-pulse WaveForms script, iteration 1 (`lab-team#0w8d`, un-parked)

Un-park condition met (Rashad confirmed the Digital Discovery enumerates live on maint-scitl1, not Demo). Claimed `0w8d`, removed `parked`. Read-only on my side throughout (looked at `~/timesync/` + the installed WaveForms 3.25.1 Script reference on maint-scitl1; wrote nothing there). Script text lives on the ticket/in the reply, not as a file on the lab host (POLICY write-list).

**Grounded in the installed docs, not memory:** `/usr/share/digilent/waveforms/doc/script.html` documents `Logic.Channels[i].getData() / getEvents() / getEventStamps()`, `Logic.single()/wait()`, `Logic.Time.{Rate,Samples,Position,Base,taken,taken3}`, per-channel `Trigger.text` (Ignore/Rise/Fall/…), `File(path).appendLine()`. Workspace `SCITL1_TimeSync.dwf3work` decoded: VNC1=DIN8, VNC2=DIN20, VNC3=DIN32, BCDM1 (labelled **BCMD1** — typo, aliased)=DIN22, BCDM3=DIN12, BCDM4=DIN24 (36 channels total).

**The two uncertain calls:** (1) per-channel data → `getData()` sample path + documented `getEventStamps()` edge path, cross-checked on the first 3 pulses; (2) trigger index → not needed, script self-locates the VNC1 edge in each 4 ms buffer and prints Position/rate/samples for calibration.

**Test status (honest):** syntax + logic verified against a mock of the documented API under gjs (synthetic offsets recovered exactly; MISS + timeout paths exercised). NOT yet run on the real tool. First live run (10 pulses) is the test; unknowns the `[diag]` block will settle: `Logic.Channels` indexing, `getData()` element type, event semantics, `Trigger.Source` preset text, DD acceptance of 50 MHz × 36 channels.

**Side finding:** the dev box has no `~/timesync/`; the analyzer (`timesync_offsets.py`, `proc_offsets.py`) and both workspaces are on maint-scitl1 under `/home/itl.service/timesync/` (and the GUI user's `Downloads/`).

NEED: Rashad's first live run output (the `[diag]` lines, first CSV rows, any error text) to refine.

**2026-10-07 update (0w8d):** v0.1 source synced to the staged absolute `OUT_DIR=/home/itl.service/timesync/results/` — diffed against the staged copy on maint-scitl1 (read-only): byte-identical, sha256 `dfc9fec6…3b56`. v0.2 written (path portability only): probes `~/timesync/results/` → `~/timesync/` → `~/Documents/` (+ `OUT_DIR_OVERRIDE`), because the WaveForms File API has **no mkdir** (only `DirList`/`FileList`) — the script can't create the folder, so a one-time `mkdir -p ~/timesync/results` per maint PC is required; a write counts only if `File.exists()` confirms it, and `getPath()` is printed so we see whether `~` really expanded. Mock-tested (fallback / all-fail / override / first-wins). v0.2 sha256 `e2cee7ee…6cf8`. API calls unchanged — **still blocked on Rashad's first-run [diag] output**; v0.1 stays the first-run script. Scripts live in the session scratchpad (not written to `~/lab-team/timesync/` — not on POLICY's write-list).

**2026-10-07 (0w8d) — v0.1 live result → v0.2:** Rashad's first live run (real DD, not Demo) showed `Logic.Channels[i]` is **empty** in this WaveForms build; channels are **named properties** (`Logic.Channels.VNC1`), alongside API-prop keys (objectName, name, label, enable, Trigger, Polarity, Source, Edge, Time, Enable, Clock, Measurements…). v0.1 therefore aborted at enumeration — **setup, `single()/wait()`, `getData()` vs `getEvents()/getEventStamps()` have not run live yet**; v0.2 is their first real exercise. Workspace names are being corrected (BCMD1/2 → BCDM1/2); v0.2 accepts either (BCDM<n> first, BCMD<n> fallback, resolved spelling logged). Trigger is now set only on the 6 used channels (don't touch API-prop keys sharing the namespace). Output path: `/home/itl.service/timesync/results/` first, portable `~` fallbacks after. v0.2 sha256 `6e653b8e…f0819` (319 lines, ASCII), mock-tested only. Prior path-only v0.2 draft (`e2cee7ee…`) retired. NEED: Rashad's first v0.2 live Output — esp. the `channel lookup`, `API shape`, `Trigger.Source`, `Time:` and `verify n/3` lines.

**2026-10-07 (0w8d) — v0.2 FINAL (clean, no fallback):** per Rashad (labels renamed to BCDM and the workspace saved; latest live diag shows BCDM1/BCDM2 in the `Logic.Channels` keys) the BCDM/BCMD fallback was **removed**. Channels are accessed strictly by name (`Logic.Channels[name]`); ref VNC1, LRU set VNC2, VNC3, BCDM1, BCDM3, BCDM4; `OUT_DIR=/home/itl.service/timesync/results/` stays the primary path (portable `~` fallbacks behind it, `OUT_DIR_FALLBACKS=[]` makes it strictly single-path). Header + banner say v0.2. Scratchpad file `timesync_pulse50.js` sha256 `c61d9aab…0fc1` (311 lines, 17700 bytes, ASCII). Mock-tested: corrected names pass; stale BCMD1 workspace → clean ERROR naming BCDM1 (confirms fallback gone); VNC3 missing → clean ERROR; OUT_DIR absent → `~` fallback; fallbacks=[] → clean ERROR. (First mock run of the "stale spelling" case was invalid — hook not applied — caught and redone.) v0.1 (`dfc9fec6…`) preserved as `timesync_pulse50_v0.1_staged_COPY.js`. Still never run live: setup, `single()/wait()`, `getData()` vs `getEvents()` — Rashad's first v0.2 run is that test.

## 2026-10-07: TIMESYNC script — CORE DONE, `lab-team#0w8d` closed (done); follow-up `lab-team#sgfe`

**Live result (v0.2, real DD, run by Rashad), verified by me from the CSV itself** (`/home/itl.service/timesync/results/timesync_pulses_20261007_083705.csv`, read-only): 10 pulses, spaced exactly 1.000 s, every offset a multiple of 20 ns, no flags/MISS; my recompute matches the relayed summary to the digit — VNC2 +36.860 µs (std 23.120), VNC3 +0.454 (17.979), BCDM1 −33.154 (13.860), BCDM3 −19.878 (15.098), BCDM4 −2.670 (18.833); per-pulse worst-case spread incl. VNC1=0: mean 71.206, min 40.440, max 110.320 µs. Events path == sample path on 3/3 verify pulses → fast path validated.

**Observation (HYPOTHESIS, n=10 only):** offsets drift smoothly pulse-to-pulse (e.g. BCDM1 −54.4 → −12.6 µs across 9 s; VNC2 swings 3→76 µs) rather than scattering randomly — wander/servo-like behaviour, not white jitter. If real, quoting a single "jitter" std understates structure, and the 100 kHz path's 10 µs quantisation is small next to it but would blur sub-10 µs features. 500-pulse run needed.

**v0.3 (staged-ready, NOT yet run live):** `timesync_pulse50.js` sha256 `296bad03fa5c740087b8ede10ad83e1d64b577d7c853c655c15c9d2b24231a1f` (323 lines, ASCII). Changes vs the live-verified v0.2 (`c61d9aab…`): BufferSize probe dropped (`Logic.BufferSize` doesn't exist in this build), `QUIET` switch (default true; `[warn]` failures never hidden), `PULSES` top config (default 500 ≈ 8.3 min), events-only fast path after validation with per-pulse sample fallback (+ fallback count in summary), flagged rows (MISS/fallback/refN) always printed. Mock-tested incl. fallback + MISS paths.

**Closed `0w8d` honestly scoped:** the verified artifact is v0.2; v0.3's first live run, the 500-pulse dataset and the comparison vs the 100 kHz baseline are `lab-team#sgfe` (waiting on Rashad staging/running v0.3). Read-only on every lab host throughout; nothing written to maint-scitl1.

## 2026-10-07: TIMESYNC v0.3 + LRU AUTO-DISCOVERY (`lab-team#sgfe`; finding recorded on `lab-team#zxne`)

**Lab-state finding (from Rashad's live capture, not verified by me):** the previously-flat CVA1-4, CVR1-6, EPU1A-5B, VSC1-2 are pulsing again (single clean edge at the VNC1 pulse); EPU6A is bursty and VSC3OFF clock-like. Commented on `zxne`.

**v0.3 now auto-discovers the LRU set** (`timesync_pulse50.js`, scratchpad; sha256 `4a8efeb14a9682dee58f7e20666cd3ee03d0ad2016d40639bc80ecc2a00d5c25`, 397 lines, ASCII). First 3 pulses scan every named `Logic.Channels` channel (API-property keys, BLANK*, ref VNC1 skipped) via the events path; a channel is an LRU only with EXACTLY ONE rising edge in ALL 3 captures. Zero-edge, many-edge and intermittent channels are excluded and printed with per-capture edge counts. CSV columns/summary = discovered set; the 3 discovery pulses are logged (flag `disc`). Kept: REF=VNC1, PULSES top var (500), OUT_DIR absolute, QUIET, events==samples check on the next 3 pulses.
**Tested with gjs mock only (NOT live):** 31 candidates -> 19 kept; flat, flat-high, clock (2000 edges), burst (25), intermittent (0/0/1), BLANK, API keys all handled; a channel that stops pulsing later gives MISS rows; timeout and MISS paths still work. Risk to watch on first live run: sets `Trigger=Ignore` on all candidate channels; if the events path is not validated, the sample path over ~30 channels is slow (gaps in summary). Previous fixed-list version kept as `..._v0.3_fixedLRUs_SUPERSEDED.js`.

**2026-10-07 (sgfe) REF -> BCDM1:** source default now `REF="BCDM1"`, auto-discover build, sha256 `2c911c69bae5cdf267feee1ecbdbd0be4644e2852e63ab11ad35d06692cd4b58`. Read-only check of the file staged on maint-scitl1 (sha 570764b9...) showed it is the OLD fixed-LRU v0.3 with REF edited (LRUS still lists BCDM1, so ref doubles as an LRU and its trigger is likely overwritten Rise->Ignore) - not the auto-discover build. Flagged to Supervisor to re-stage before the 500-pulse run. Lesson: verify the staged artifact's hash/content against source before a long run.

**2026-10-07 (sgfe) v0.4 stale-trigger fix:** reported by Rashad - after REF VNC1->BCDM1 the Logic T column showed both as Rise (my loop only touched REF+discovered LRUs, assuming the rest were Ignore). Now: all named channels -> Ignore, then REF -> Rise, then readback with warn. sha256 `0566f59a913679c6d5e64479bd76f2a6fa779f05e3cc7c513fbf5413f46e654f` (417 lines). Mock-tested positive + negative (stuck trigger warns); not live. Lesson: never assume instrument state is clean; set the full state explicitly and read it back.

**2026-10-07 (sgfe) v0.5 pin de-dup:** per Rashad's live v0.4 run (24 LRUs) - WaveForms renames leave the old label as a ghost property, so VSC1OFF/VSC1, VSC2OFF/VSC2 and BCMD1 (alias of ref BCDM1, 0.000 row) were reported twice. v0.5 dedupes by `.Pin` (keep LAST key = newest name; drop ref-pin aliases; pins printed). sha256 `165b632dd072098bdc13fe7bc3fd348ecbe6beffeb86de54111f8f210a41cfe6` (459 lines). `.Pin` shape undocumented -> defensive, falls back to v0.4 behaviour with a warning; mock-tested only. Per-pulse processing ms now in the summary (the 3 skipped pulses in the 50-pulse run are undiagnosed until we see live timings).

**2026-10-07 (sgfe) v0.6 decouple + phase timers:** from Rashad's 50-pulse v0.5 run (processing mean 78 ms, max 1201 ms, 3 skipped; events path, 0 sample fallbacks, so the sample read is not the cost). v0.6: read edge events -> re-arm immediately -> compute -> buffered CSV (FLUSH_N=10, one appendLine) ; per-phase mean/max + outlier list in summary; late pickups separated from real skips. sha256 `9b0028d7033cbb8dba2daf2708658e942b67d7a6e751379f37caa5b9bfccf6ea` (519 lines). Virtual-clock mock only: CSV-write spike absorbed (0 missed vs v0.5 1 missed); a stall in the instrument READ (before re-arm) still costs a pulse - the phase timers will say which it is. Unverified live: multi-line appendLine, single() right after reads. Not live.

## 2026-10-07: TIMESYNC v0.6 verified from live CSVs; `0w8d` final evidence; NEW `compare_runs.py`
Read-only verification: v0.6 sha256 `9b0028d7...ccf6ea` identical on maint-scitl1 and box ~/lab-team/timesync/. Two live 500-pulse BCDM1-ref runs (results/timesync_pulses_20261007_092502.csv, _094505.csv): 500 rows, 22 LRUs, identical set, no MISS/fallback; only gaps = rows 4-6 (~2 s each, the 3 sequential verify pulses by design); rows 7-500 all 1.000 s. `0w8d` was already closed; final-evidence comment added.
**compare_runs.py** (scratchpad, sha256 `e2ec8b21ed3b7cbce0e2ce000d395ac115bb238be04f22dc9950c115df40ae0c`, 319 lines): label=FILE per run, first = baseline; per-LRU mean/std tables with deltas vs baseline and between fixes; block-based (wander-aware) 2-SE stars; verdict requires a margin ('NOT CLEAR' otherwise). Finding: repeating the same baseline condition already shows several naive-2-SE "differences" - always run baseline twice. Usage: `compare_runs.py baseline=base.csv fixA=a.csv fixB=b.csv [--min-n N] [--skip-flagged] [--csv out.csv]`. Staging target ~/timesync/compare_runs.py (Supervisor cp; outside my write list).

**2026-10-07 (sgfe) v0.7 CSV append hardening:** report: v0.6 flush spams "appendLine is not a function"; suggested fix = writeLine. Checked instead of applying: script.html File section => writeLine REPLACES the file, appendLine/append append; v0.5 used appendLine for rows (writeLine only for the header). Live v0.6 CSVs (094505, 103823, 104506) are well-formed with 0 duplicate rows, so appendLine did work - exact warn text still needed. v0.7 (sha256 `1fa1a1bb604027e1ec4344a4e683d2c2e4a1597f0167dcb733fb4a642773324a`, 549 lines): appendLine -> append fallback, getSize()-verified landing (no retry duplicates), warn rate-limit + summary counts, File-method typeof line at start. Mock-only; the naive writeLine variant loses data in the mock.

## 2026-10-07 16:45 PDT: scitl1 swnet01 (10.1.186.2) READ-ONLY recon for `lab-team#rkqg` (no config touched; `show` commands only via REST CLI from sim-scitl1, credential never printed)
Raw captures (scratchpad, session-local): `raw1.txt` (system/modules/interfaces/LLDP/MAC/PoE/VLANs), `raw2.txt` (VLANs of down ports, log, counters), `raw3.txt` (per-port counters of all down ports). Switch = 2-member stack JL-series, WC.16.11.0011, up 282 days.
**LAB STATE AT READ TIME: scitl1 is powered OFF** (lab_events.csv: turn_on 15:19:40, turn_off 15:34:31 PDT today; read at 16:44). So "Down" can mean "device powered off with the lab", not "nothing cabled". Evidence below therefore leans on LIFETIME COUNTERS (since boot, 282 days), which survive a power-off.
1. **Link 2/13-2/20:** 2/13 Down; 2/14 **Up 100FDx**; 2/15 Down; 2/16 Down; 2/17 **Up 1000FDx**; 2/18 **Up 1000FDx**; 2/19 Up 1000; 2/20 Up 1000.
2. **2/16-2/18:** 2/16 no LLDP, no MAC, counters rx 11,182 B / tx 28,438 B since boot (virtually never used). **2/17 = LLDP `mdc2-scitl1` (port enp3s0f2, chassis 98b785-20d28c, mgmt 172.28.106.1); 2/18 = LLDP `mdc1-scitl1` (port enp6s0f0, chassis 6c2b59-f64fd6, mgmt 10.1.186.67)** - these are the MDC servers (same hosts also on 1/11 and 1/12 via eno1), NOT FI boxes. Both are LIVE and busy: 2/17 rx 326 MB/tx 2.89 GB, 2/18 rx 3.13 GB/tx 4.15 GB since boot, link up even with the lab off. MAC table on 2/16, 2/17, 2/18 = EMPTY (nothing learned, incl. on the two live trunks - plausible: tagged-VLAN lab traffic is idle while the lab is off). Moving 2/17/2/18 would cut the MDC data trunks (VLANs 300-321 tagged on both).
3. **DOWN ports** (module 2 first; VLAN = current untagged config; "0/0" = never carried a byte in 282 d):
   - 2/13 u186 **0/0**; 2/15 u186 **0/0** (these are already FI ports); 2/16 t300 u400 (~0); 2/29, 2/30 u300 **0/0**; 2/37, 2/38, 2/41, 2/42 u301 **0/0**; 2/40 u301 rx 0, tx 1.6 GB; 2/2 u186 (used before: 631 MB/2.8 GB); 2/25, 2/27, 2/28 u3003 (PCCB-95-Blue-Jail, used); 2/31 u300 (used); 2/44 u302 (used).
   - Module 1: 1/10 u186 **0/0**; 1/13-1/47 (35 ports) all u312 net-he-sll, all with large lifetime counters (HE hardware-emulation ports, down because lab is off) - NOT idle; 1/48 is Up (sim-scitl1).
   - **Never-used candidates, best first:** 2/29, 2/30 (u300), 2/37, 2/38, 2/41, 2/42 (u301), 2/13/2/15 are FI-config already; module 1: only 1/10 (u186). Everything else Down has lifetime traffic -> likely lab-powered devices.
4. **PoE:** 2/13-2/18 all `Power Enable=Yes`, status `Searching`, 0.0 W allocated/drawn (even 2/14 which has a live device, and 2/17/2/18). So whatever is on 2/14 is **not PoE-powered**; the FI boxes are NOT shown drawing PoE (lab off; but 2/14 is up and draws 0). Stack module-2 total 12 W: 2/9 4.8 W, 2/10 5.0 W (class 3), 2/26 1.1 W, 2/39 1.0 W (demoted class-6 type 3). PoE is therefore not a discriminator for FI boxes from this snapshot.
5. **2/13/2/14/2/15 untagged 186: CONFIRMED in config** (`show vlans ports ... detail`: 186 VLAN186 Untagged only). Liveness: only **2/14 is live** (Up 100FDx; MAC `00c0b7-e90f3f` learned on VLAN186; 37.9 MB rx/2.56 GB tx since boot; no LLDP). 2/13 and 2/15 Down with ZERO bytes ever. OUI 00:C0:B7 = American Power Conversion (HYPOTHESIS: an APC PDU/UPS NIC, not an FI box - unverified). 2/16 config (u400 + t300) and 2/17/2/18 (t300-321 trunks) match the brief; 2/17/2/18 identical 22-VLAN tagged sets.
**Implication (observation, not action):** the brief assumed 2/16-2/18 hold relocatable FI-type items; the data say 2/17 and 2/18 are live MDC1/MDC2 data trunks - relocating them needs the MDC side re-cabled and enp3s0f2/enp6s0f0 moved, not just a switch edit. 2/16 is effectively unused and safe to repurpose. Recommend a second read with the lab ON before choosing destinations (down != idle for lab-powered devices). NEED: Supervisor/Rashad decision; no writes made.

## 2026-10-07 17:28 PDT: scitl2 swnet01 (10.1.187.2) READ-ONLY follow-up for `lab-team#rkqg` - are the FI boxes on 2/13-2/18 PoE-powered?
Method: `show` only via REST CLI from sim-scitl2 (credential never printed). Raw: scratchpad `s2.txt`, `s2b.txt` (session-local). Switch: 2-member stack, KB.16.11.0027, up 239 d. **Lab state: scitl2 was turned ON at 17:26:09 PDT (lab_events.csv `turn_on,True`), i.e. ~1-2 min before the read; someone is actively using it - I made no changes. Re-read 30 s later gave identical PoE values.**
**PRIMARY ANSWER - PoE (live, 2/13-2/18, all `Power Enable=Yes`, `Pre-std Detect=on`, alloc by usage):**

| Port | PoE status | PSE Pwr Rsvd / PD draw | PLC class/type | MPS-absent cnt (since boot) | Link |
|---|---|---|---|---|---|
| 2/13 | **Delivering** | 0.6 W / 0.6 W | 0 / 1 | 2 | Up 100FDx |
| 2/14 | **Delivering** | 0.6 W / 0.6 W | 0 / 1 | 122 | Up 100FDx |
| 2/15 | **Searching** | 0.0 W / 0.0 W | 0 / - | 752 | Up 100FDx |
| 2/16 | **Delivering** | 0.5 W / 0.5 W | 0 / 1 | 250 | Up 100FDx |
| 2/17 | **Delivering** | 0.5 W / 0.5 W | 0 / 1 | 187 | Up 100FDx |
| 2/18 | **Delivering** | 0.5 W / 0.5 W | 0 / 1 | 394 | Up 100FDx |
(Disabled: none. LLDP PSE-alloc value shows 13.0 W on the delivering ports = class-0 default budget, actual draw 0.5-0.6 W.) Module-2 total 62 W used (the six FI ports ~3.1 W; rest = 2/26, 2/39 at 10.1 W and 9.0 W class 4 + others).
**Interpretation (HYPOTHESIS, marked):** 5 of 6 FI ports have an active PoE session (802.3af class 0 / type 1) but each draws only ~0.5-0.6 W, which is about the MPS (maintain-power-signature) floor - a real PoE-powered load would draw more. High MPS-absent counts (122-752, cumulative) mean the PSE repeatedly drops power because the PD falls below the MPS threshold. Most consistent reading: the FI boxes carry a PoE-capable/PoE-detecting front end and likely ARE NOT running on PoE (or PoE is only incidental); 2/15 is Up with a live MAC but never negotiates PoE (Searching), proving the box on 2/15 works without PoE. A definitive test needs a PoE-off experiment (config write -> Supervisor-gated, NOT done). **scitl1 difference worth knowing:** on scitl1 module 2 the same ports are `Power Enable=Yes` but **`Pre-std Detect = off`** (scitl2: `on`) - if an FI box needs legacy/pre-standard PoE detection, that setting is the delta (OBSERVATION; effect unverified).
**Link / neighbors / MAC (2/13-2/18):** all Up **100FDx** (2/16 MDI, others MDIX). No LLDP neighbor on any of the six. One MAC each, all VLAN 186, OUI `00:0C:C8`: 2/13 000cc8-07eecb, 2/14 000cc8-07eeb0, 2/15 000cc8-07eece, 2/16 000cc8-07eecc, 2/17 000cc8-07eeca, 2/18 000cc8-07eeaa (HYPOTHESIS: OUI 000CC8 = Xytronix Research & Design; "FI box" identity is NOT confirmable from LLDP - six single-MAC non-LLDP 100M devices with consecutive-ish MACs fit "six identical boxes"). Counters since boot: rx ~3.89 GB on each (identical to ~1 MB: likely broadcast/multicast from the lab), tx 2.2-3.4 GB; FCS errors 0-1.
**VLAN:** 2/13-2/18 = **VLAN 186 untagged only** on all six: CONFIRMED.
**SECONDARY - mdc identity (LLDP):** **1/11 = mdc1-scitl2** (port enp2s0f2, chassis 98b785-1ff404, mgmt 10.1.187.67); **1/12 = mdc2-scitl2** (port enp3s0f2, chassis b07b25-00fc81, mgmt 10.1.187.68). Also on scitl2: 1/9 = mdc1-scitl2 `enp0s31f6`, 1/10 = mdc2-scitl2 `eno1` (the MDC mgmt/other NICs). Comparison with scitl1 (earlier today): scitl1 mdc2 `enp3s0f2` is on **2/17** and mdc1 `enp6s0f0` on **2/18**, while scitl1's 1/11 = mdc2 `eno1`, 1/12 = mdc1 `eno1` - i.e. scitl2 has the MDC data NICs on module-1 ports 1/11-1/12 and scitl1 has them on module-2 ports 2/17-2/18 (note scitl1 order is mdc2->2/17, mdc1->2/18; scitl2 order mdc1->1/11, mdc2->1/12). NOTE: scitl1's MDC NIC names differ from scitl2's (enp6s0f0 vs enp2s0f2 for mdc1), so moving the scitl1 cables is a cable-move, not a netplan change.
NEED: none from me; no changes made. Decision on PoE (keep-as-is vs enable Pre-std Detect on scitl1 vs PoE-off test) stays with Supervisor/Rashad.

## 2026-10-07 17:40 PDT: scitl1 swnet01 LIVE-POWER re-read for `lab-team#rkqg` (read-only, `show` only; baseline = my 16:44 lab-OFF read)
State at read: **scitl1 powered ON** (`lab_events.csv`: turn_off 17:21:14, turn_on 17:27:58; read ~17:36-17:40, ~8-12 min after turn-on). No run_itl/software_update running (only the launcher terminal). I can't see reservations; the lab was just turned on by someone - I changed nothing. (Scratchpad was wiped between tasks; raw = `s6.txt`/`s7.txt` in the current scratchpad, session-local.)
1. **2/29, 2/30 STILL IDLE - confirmed:** Down (1000FDx Auto), no MAC (global MAC table: 0 entries on both), no LLDP, lifetime bytes **0/0 still**, config untagged VLAN 300 only. Alternates 2/37, 2/38, 2/41, 2/42 (u301) and 1/10 (u186) also still Down, 0/0, no MAC. => 2/29 and 2/30 remain safe destinations; no link or traffic appeared under power.
2. **2/17 and 2/18 under power - PARTLY confirmed:** Up 1000FDx; LLDP **2/17 = mdc2-scitl1 (enp3s0f2), 2/18 = mdc1-scitl1 (enp6s0f0)** (identical to the lab-off read); VLANs 300-321 tagged on both (22-VLAN trunk). **BUT ZERO MACs are learned on 2/17 or 2/18** (per-port table empty, and 0 of 256 entries in the full `show mac-address` are on either port) even with the lab ON ~10 min. MACs on VLANs 300-321 ARE learned elsewhere (e.g. 2/8, 2/21, 2/26, 2/19, 2/20, 1/13-1/47). Counters since my 16:44 read: 2/17 rx +128 KB / tx +296 MB; 2/18 rx +127 KB / tx wrapped (32-bit) - i.e. the switch is flooding a lot toward the MDCs while the MDC data NICs send only ~LLDP-level traffic. **HYPOTHESIS (unverified):** the MDC data NICs enp3s0f2/enp6s0f0 are linked but not originating tagged-VLAN traffic (idle/not configured at the host, or traffic only on other ports). So "live" = link + LLDP, NOT MAC learning. Worth checking on the MDC hosts (read-only: `ip -d link`, netplan) before assuming the trunk matters.
3. **2/16:** Down, no LLDP, no MAC, counters unchanged 11,182/28,438 -> unused. **2/13, 2/15:** Down, 0/0 forever, no MAC, config u186 only. **2/14:** now **Down** (was Up 100FDx), PoE Searching, no MAC (APC card unplugged as Rashad said); lifetime rx 37.9 MB/tx 2.56 GB (final deltas +1.7 KB/+232 KB since 16:44 = last traffic before unplug); config u186. 2/19, 2/20 Up (2/20 LLDP SERVER-B2L76VK); 1/11 = mdc2-scitl1 eno1, 1/12 = mdc1-scitl1 eno1 each learn 1 MAC on VLAN 186.
NEED: none from me; decision on 2/29/2/30 as MDC trunk destinations stays with Supervisor/Rashad. Kata comment on rkqg could not be posted from this session (kata MCP disconnected) - Supervisor please relay.

## 2026-10-07 17:58 PDT: scitl1 MDC hosts READ-ONLY data-path check for `lab-team#rkqg` (ssh joby@, read-only commands; nothing changed, no sudo)
**CORRECTION to my 17:40 entry:** I reported ZERO MACs learned on 2/17/2/18 with the lab on and hypothesised idle MDC data NICs. **That was transient/wrong.** Re-read at ~17:55: **10 MACs on each port** (2/17: 024265-5754ad v303, 98b785-20d28e v303/304/306/313 (= mdc2 enp3s0f2), 024271-9c7ab7 v304, 0242c0-a89310 v306, 0242f5-8b43a5 v306, 0242ac-100a72 v313, 0242f8-737c00 v313; 2/18: a0369f-18e77b v303/304/306/313 (= mdc1 enp6s0f0), 024289-694305 v303, 02425c-6174df v304, 024283-8f692a v306, 0242c0-a8930f v306, 0242ac-100a71 v313, 0242ca-216137 v313). Likely cause (UNPROVEN): the MDC VLAN sub-interfaces/containers were (re)created after turn-on - `mission_display_aircraft_2p1_*` containers were "Up 4 minutes" and `network_interface_assigments.json` mtime 00:45 UTC (17:45 PDT) - and tagged traffic only started then; plus MAC aging (300 s).
**1. Data NIC state (both hosts):** mdc1-scitl1 (10.1.186.67): `enp6s0f0` a0:36:9f:18:e7:7b carrier UP 1000/Full, no IP. mdc2-scitl1 (10.1.186.68): `enp3s0f2` 98:b7:85:20:d2:8e UP 1000/Full, no IP. **VLAN sub-interfaces on each (802.1Q), each enslaved to a Linux bridge (sim-daemon/NetworkManager managed), all UP/forwarding:** `EthRadio-A.303`->bridge EthRadio-A (172.21.144.240/24), `EthRadio-B.304`->EthRadio-B (172.21.145.240/24), `net-sim.306`->net-sim (192.168.147.245 on mdc1 / .246 on mdc2), `net-rdc.313`->net-rdc (172.16.10.240/24). **Only 4 VLANs (303, 304, 306, 313) are configured on the data NIC** - NOT 300-321; the switch trunks all 22. (Other NICs: mdc1 enp5s0f0/f1 + mdc2 enp3s0f0/f1 carry FlightCriticalNetworkBlue/Green -> bridges netA-air/netB-air, link-local only, not seen in switch LLDP; enp6s0f1 / enp3s0f3 DOWN.)
**2. Config source:** `/etc/netplan/50-cloud-init.yaml` is root-only (0600, 264 B, unreadable as joby; I did not use sudo) - by size it only holds `eno1` (mgmt). The data NIC and VLANs come from **NetworkManager connections** ("Wired connection 3" on the NIC; `EthRadio-A.303`, `EthRadio-B.304`, `net-sim.306`, `net-rdc.313` VLAN connections; plus bridge connections) driven by **sim-daemon**: `/var/lib/sim-daemon/network_interface_assigments.json` = `{"default_interface": "enp6s0f0" (mdc1) / "enp3s0f2" (mdc2), "network_assignments": {enp5s0f0->FlightCriticalNetworkBlue, enp5s0f1->...Green}` (mdc2: enp3s0f0/f1)}. Binding is by **interface NAME**, so moving the cable of the same NIC to another switch port needs no host-side change; the new switch port just has to carry VLANs 303, 304, 306, 313 tagged (the other 18 trunk VLANs are not used by the MDC - unwanted flood).
**3. Counters/traffic (live, lab on):** data NIC rx ~1600 pkt/s (~200 KB/s) and tx ~32 pkt/s over a 20 s window on both hosts; lifetime rx 83.4 GB / 80.4 GB, tx 1.5 GB each, 0 errors/drops. Only ~80 pkt/s of the rx reaches the VLAN sub-interfaces (net-rdc.313 ~62 pps, net-sim.306 ~18 pps; EthRadio ~0): ~95% of rx is trunk flooding of the 18 unused VLANs, dropped at the NIC (pure waste, explains the huge rx and the earlier switch tx ~296 MB). tx is almost entirely `net-sim.306` (~31 pps, ~6.7 KB/s) - the MDC DOES source tagged traffic (VLAN 306 etc.), which is why MACs are learned.
**4. Mgmt NIC is a DIFFERENT physical NIC - CONFIRMED:** `eno1` (mdc1 6c:2b:59:f6:4f:d6, 10.1.186.67/23; mdc2 54:bf:64:85:d7:ad, 10.1.186.68/23) carries the default route (via 10.1.186.2) and is on switch 1/12 (mdc1) and 1/11 (mdc2), untagged 186. Re-cabling the data NIC (enp6s0f0/enp3s0f2) will not touch management. **What "working" looks like after the move to 2/29/2/30:** (a) `ethtool` Link detected yes 1000/Full and LLDP on the new port = mdc1/mdc2; (b) the new port tagged in VLANs 303/304/306/313 (at minimum) - NOTE 2/29, 2/30 are currently UNTAGGED 300, so VLAN config must change on the switch (Supervisor-gated); (c) MACs 0242c0..., NIC MAC (a0369f-18e77b / 98b785-20d28e) learned on VLANs 303/304/306/313 on the new port; (d) net-sim.306 tx pps ~30; (e) `ip -br link` shows the 4 subifs UP and EthRadio/net-sim/net-rdc bridges up (sim-daemon recreates them after lab turn-on; they only exist while the lab is up).
Hypothesis flagged: nothing else cabled to these NICs was checked beyond LLDP; if a NIC is moved while sim-daemon is running, it may need `configure-networks`/lab restart to re-attach (UNVERIFIED).

## 2026-10-07 18:15 PDT: rkqg STAGE 3 verification - MDC data NICs moved to 2/29 / 2/30 (READ-ONLY, `show` only, nothing changed)
Reads at 18:12:46 (lab mid-boot: `lab_events.csv` last = turn_off 18:08:01) and 18:14:09 (after `turn_on,True` 18:13:41). Both reads give the same result.
**PASS.** 1. **2/29 = mdc2-scitl1 (LLDP PortDescr enp3s0f2, PortId 98 b7 85 20 d2 8e, chassis 98b785-20d28c); 2/30 = mdc1-scitl1 (enp6s0f0, a0 36 9f 18 e7 7b, chassis 6c2b59-f64fd6)** - exactly as expected, not swapped. Both **Up 1000FDx** (2/29 MDI, 2/30 MDIX). Mgmt NICs unchanged: 1/11 = mdc2 eno1, 1/12 = mdc1 eno1. 2. **MACs learned already** (even on the first read): 10 each, VLANs 303 x2, 304 x2, 306 x3, 313 x3, including the NIC MACs (2/29: 98b785-20d28e; 2/30: a0369f-18e77b). Config observation: 2/29 and 2/30 are now tagged members of **VLANs 300-321 (22-VLAN trunk, no untagged)** - the VLAN change was already applied by someone (not me). 3. **2/17 and 2/18: Down** (1000FDx NA), 0 MACs. 4. **Errors/drops on 2/29, 2/30: ZERO** (FCS, alignment, runts, giants, total Rx errors, Tx drops, collisions, late collisions, Rx discards all 0) on both reads; counters since the move: 2/29 rx 1.26 MB / tx 75.5 MB, 2/30 rx 1.26 MB / tx 75.7 MB (still growing). Side note: the OLD ports 2/17/2/18 carry lifetime **Tx drops of 55.2 M / 55.2 M** (since boot) - the 18-unused-VLAN flood onto a 1G port; 2/29/2/30 now flood the same way (tx 75 MB in ~2 min => ~0.5 MB/s) so expect Tx drops to appear there if the flood exceeds the link (UNVERIFIED, watch them); trimming 2/29/2/30 to VLANs 303/304/306/313 would stop it (switch write, Supervisor-gated).
- 2026-10-21 21:50 PDT: read-only re-check of root crontab on sim-scitl1/sim-scitl2: nightly teamcity-agent start 0 22 + stop 30 8 both UNCOMMENTED (enabled) on both labs; skill recorded in memory/lab-operator.md. Writes to root crontab stay Supervisor-executed.

## 2026-10-22 — Gattuso: scoped capability recorded (TeamCity schedule wrappers)
Recorded in memory/lab-operator.md: toggle_nightly_agent.sh (status|enable|disable, --labs, --lines) and weekend_automation.sh (status|disable|restore, --labs), run from the box only; allow rules verified in ~/.claude/settings.json:100-101. Only those two exact commands unlocked; all other crontab/script/switch writes stay gated. role/POLICY files not edited (flagged to Supervisor).
