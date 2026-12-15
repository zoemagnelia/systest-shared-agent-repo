---
name: ams-update-reports-local-vft
description: "REFERENCE — why ams-update's \"VFT Software\" can read an older version than the remote VFT server (it reports the LOCAL bridge, not the lab server)"
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-16T01:49:56.151Z
---

ams-update's "VFT Software" field reports the version of the **locally-running VFT bridge on the sim PC**, NOT the remote lab VFT server and NOT lab-automation's `hosts.json`.

Code: `jira_ams_config/test_management/vft_version.py` → `VftVersionResolver` (in `~/venvs/itl_venv/lib/python3.11/site-packages/`). Resolution order:
1. `vft config active` → active config name
2. **query LOCAL bridge first:** `http://localhost:20002/api/Admin/application/version` (HTTP/1.1)
3. only if local fails, fall back to the served host in `~/vft/<active-config>/vft_config.env` (`SERVER_HOST` for v6+ → default port; legacy `VFT_BRIDGE_SERVER_REST_FULL_URL` → :8080 for v5).

**CRITICAL version-dependent twist (verified 2026-10-15):** VFT **5.x** serves the Admin API on **:20002** → step-2 LOCAL probe SUCCEEDS → ams reports the **local** bridge version. VFT **6.x** moved the API to **:20001 (HTTP/2 only)** and does NOT serve :20002 → step-2 ALWAYS FAILS → ams falls through to step-3 and reports the **remote SERVER_HOST** version. So:
- **5.x lab:** ams reports whatever the local bridge runs (shadows the server; e.g. critl 5.4.6). SERVER_HOST only consulted if the local stack is down.
- **6.x lab:** ams reports the live remote server (read each run via fallback) — AUTO-SYNCS with the server as long as SERVER_HOST = the lab's own box. Local bridge version is irrelevant to reporting. The fallback works even with the local bridge DOWN.

Chaitanya (jira_ams_config author): "ams-update doesn't go by vft-cli version, it takes API version" — true; on 6.x that API is the remote server.

**The 2026-10-15 ITL case:** ams post read `VFT-5.4.3` while `itl-vft01.lab01.joby.aero` (10.21.128.24:80) served `6.1.3`. Cause: the ITL sim PC (sim-itl1, 10.21.132.64) has configs `default`/`indus`/`vft-5-4` but **NO `vft-6-1` config** — active is `vft-5-4`, so the local served stack was 5.4 → `localhost:20002` answered 5.4.3 at run time. Remote server was already 6.1.3. NOT a lab-automation bug, NOT a port/hosts.json issue (my `:8080` hypothesis was wrong — itl1 API is on :80 and correct). lab-automation's own `resolve_vft_tag` queries the remote server and correctly gets 6.1.3.

**Fix = move the sim PC to a 6.x config + correct SERVER_HOST** (`vft config releases -i vft-6-1`; freshly-installed configs ship SERVER_HOST pointing at a WRONG lab e.g. `vft-6-1-scz.lab02` — must edit `~/vft/vft-6-1/vft_config.env` to the lab's own box). Correct per-lab SERVER_HOST (v6, `http://`, no port/slash): scitl1 `http://vft-scitl1.joby.aero`, scitl2 `http://vft-scitl2.joby.aero`, critl `http://vft-critl1.joby.aero` (note the `1`; `vft-critl` has no DNS), itl1 `http://itl-vft01.lab01.joby.aero` (FQDN, no short name). All lab VFT boxes = `.27` on the lab subnet (vft-scitl1 10.1.186.27, vft-scitl2 10.1.187.27, vft-critl1 10.29.96.27) except itl1 = 10.21.128.24.

`vft served start` takes `-c <config>` (defaults to literal `default`, NOT the active!) and `-sim` (needs sim docker networks up). For a bridge-only version check with sim down use `-e 127.0.0.1:14001` to avoid the sim-address bind error; clear stale old containers first (`docker rm -f vft_bridge dozzle-log-viewer`). Verify with the resolver directly: `python3 -c "from jira_ams_config.test_management.vft_version import VftVersionResolver; print(VftVersionResolver().resolve())"`.

**VFT run modes (key):** `vft local` = a COMPLETE self-contained VFT instance on the sim PC (server+client+db+kafka+schema+bridge; its web client serves :20002). `vft served` = just a lightweight bridge to a REMOTE dedicated VFT server (SERVER_HOST). scitl1/scitl2 run ONLY served (no local stack; :20002 down; report the dedicated vft-scitlN box via fallback). critl ran a full `vft local` instance (the 8-week stack). `vft local`/`vft served` both take `-c <config>` (default literal 'default', NOT active) + `-sim`. `vft local stop` stops the full local stack; `vft served stop` only the bridge. **6.x consolidated the architecture**: `vft local start -c vft-6-1` brings up only ~4 containers (vft_server, schema_unified, vft_bridge, dozzle) vs 5.4's ~13 (schema_unified replaces the 4 schemarest_*; vft_server bundles client/kafka/etc.) — fewer containers is expected, not missing pieces.

**Status 2026-10-15:** ITL fixed+verified (active vft-6-1, SERVER_HOST=itl-vft01, NO local stack → resolver returns `vft-6.1.3` via server fallback even bridge-down). critl cut over Option A (KEEP its local stack, upgraded): vft local stop → install vft-6-1 (SERVER_HOST=vft-critl1) → vft local start -c vft-6-1 → healthy 4-container 6.1 stack, :20002 serves **6.1.4** → ams reports `vft-6.1.4`. NOTE the patch skew: `vft-6-1` config tracks LATEST 6.1.x (6.1.4), so critl local = 6.1.4 while its server box vft-critl1 = 6.1.3 and the ITL reports 6.1.3. Can't patch-pin via config tags (only major-minor). scitl1 (vft-6-0) + scitl2 (vft-6-1) already correct. AUTO-MODE WRITE-GATE note: some state-changing vft lab commands over SSH get soft-denied ("Modify Shared Resources") inconsistently — one `vft served start` was blocked mid-session; may need a Bash permission rule or user to run. **To keep ams in sync fleet-wide: put every lab on a 6.x config with correct SERVER_HOST — then ams reads the live remote server each run, no local-update cron needed.** Related: [[run-itl-script]], [[itl-software-update-project]].
