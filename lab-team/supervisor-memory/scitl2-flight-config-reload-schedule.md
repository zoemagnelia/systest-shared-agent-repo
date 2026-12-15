---
name: scitl2-flight-config-reload-schedule
description: "SCITL2 twice-daily flight-config reload (21:00 inhabited / 08:40 remote, Mon-Fri, ESC+FCC+MDC, power-cycle) via maint crontab; cron not systemd"
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-12-03T02:56:03.901Z
---

**STATUS: BOTH SCHEDULES DISABLED 2026-12-02 (Rashad).** Both crontab lines on maint-scitl2 are now commented out (`#`-prefixed; backup `/tmp/crontab.bak.*`). Reason: the **08:40 remote reload failed rc=1 and its wrapper powered the lab OFF (run_itl.py --stage 4) at 09:49:06**, colliding with Rashad's manual flight-config run — that's the "lab turned itself off" incident. Rashad disabled both the remote (08:40) AND inhabited (21:00) loaders. The failure cleanup (power-OFF-on-fail) is the real hazard; re-enable only after that behavior is understood/fixed. To re-enable: uncomment lines 30-31 in the maint-scitl2 crontab.

Set up 2026-11-04 (Rashad). SCITL2 re-flashed its LRUs into a flight config **twice a weekday** (now disabled), replacing the old disabled `08:40 remote fcc-only --power-cycle` cron line.

**Two lines in the `itl.service@10.1.187.202` (maint PC) user crontab:**
- `0 21 * * 1-5` → `scheduler/flight_config_loader.sh inhabited all --power-cycle`
- `40 8 * * 1-5` → `scheduler/flight_config_loader.sh remote all --power-cycle`
- each wrapped in `flock -n` (per-task lock) + `timeout 7200` + `>> ~/Documents/lab_config_reports/software_update/cron.log 2>&1`.

**Intent:** inhabited overnight (brackets the 22:00→08:30 TeamCity window — see [[teamcity-automation-schedule]]), remote for the weekday. **Mon-Fri (`dow=1-5`)** on purpose so the weekend 24/7 automation run (Fri 22:00→Mon 08:30) is NOT power-cycle-interrupted. Rashad confirmed the flashed **mode persists in LRU firmware across the power cycle**, so the 22:00 automation comes up already in the flashed mode even though the 21:00 job powers the lab off at the end.

**What the wrapper does** (`flight_config_loader.sh <inhabited|remote> [all|fcc-only] [--power-cycle]`): with `--power-cycle` it powers the lab ON via `run_itl.py` stage 1 on the SIM PC (turn-on args `RELOAD_TURNON_ARGS_INHABITED` / `_REMOTE` in `.env`), reloads the LRUs on the maint PC via `flight_config_loader.py` (`all` = **ESC + FCC + MDC**, the default; `fcc-only` = FCC only), then ALWAYS powers OFF (stage 4). Configs: `lab_configs/scitl2/software_update_config_{inhabited,remote}.yaml`. See [[run-itl-script]], [[mode-auto-adapt-feature]].

**Why cron, not the repo's `apply_schedule.sh` systemd user-timers:** `itl.service` has `Linger=no` and no passwordless sudo on the maint PC, so `systemctl --user` timers won't fire for the non-interactive service account. Cron runs regardless of login. The repo's intended mechanism (`FLIGHT_CONFIG_{REMOTE,INHABITED}_{TIME,ENABLED}` in `.env` + `apply_schedule.sh` + `flight-config-{remote,inhabited}.service`) is unusable there unless someone runs `sudo loginctl enable-linger itl.service`.

**Dashboard:** the schedule card is generated from the live crontabs — `scheduler/show_lab_schedule.sh` → `latest-activity.txt` → `run-activity-cycle.sh` writes `~/lab-team/webroot/schedules.txt` (lab-pm cron every 30 min 09:00-21:30); `renderSchedule` + `friendlyCmd` in `index.html` apply labels. Updated `friendlyCmd` 2026-11-04 to lead the label with **Inhabited/Remote** and show the **ESC+FCC+MDC** scope. To force a refresh without waiting for the cron: `activity.sh </dev/null >/dev/null` then re-run the schedules.txt publish line (see [[ssh-remote-command-quoting]] for the `</dev/null` reason). [[dashboard-check-with-curl]].

**First inhabited firing is the genuinely new path** (never exercised on this rig before); log at `~/Documents/lab_config_reports/software_update/flight_config_inhabited_all_*.log` + `cron.log`.

**To change:** edit the two crontab lines on maint-scitl2 (times, `1-5`↔`*` for days, `all`↔`fcc-only` for scope); dashboard card auto-updates within 30 min.

**Night-1 (2026-11-04→05): flash CLEARED, do not re-blame it.** The 21:00 inhabited flash ran clean (rc=0, ESC/FCC/MDC all → USID 61d1c05a880b3438, s4tc-v3.13, powered off ~21:25). scitl2's overnight automation then failed ALL ~10 builds with **FM-403** (new that night, scitl2-only, INFRA_SETUP/excluded, 0 passes) — which also made it vanish from the s4sysv Slack morning-DM (that DM only lists labs with `critical_runs>0`). Root cause was NOT the flash: it was a **schema-server build-tag→USID collision**. Release build `s4tc-v3-b303` (`release/s4tc-v3`, git 4d94e056, built ~2026-11-04 19:03–19:45 PST) promoted the versioned tag `s4tc-v3.13` onto TWO schema USIDs — 8 configs → `61d1c05a880b3438`, but config **`free_standing_data_relay`** → `76e653bebbf2a52c`. `itl_launcher.core.schema_usid._from_system_metadata` queries `schema.az.joby.aero`, gets two USIDs for `s4tc-v3.13`, raises `SchemaUsidResolutionError` and aborts `lab_configuration` before any LRU. NOT an LRU disagreement; collision predates the 21:00 flash. Owner = the `release/s4tc-v3` build/tagging pipeline (tag must map to one USID). **Diagnostic path (reusable):** on a lab sim PC, `source ~/venvs/itl_venv/bin/activate` then `from joby_schema_rest_api.system_metadata import SystemMetadata; SystemMetadata().get_system_metadata_by_usid(<usid>)` — returns build_tag_versioned/_incremental, git_hash/branch, build_time_utc (UTC!), build_configuration per USID. TeamCity per-test setup tracebacks via `~/lab-team/teamcity.env` (TEAMCITY_URL/TOKEN) → `app/rest/testOccurrences?locator=build:(id:<bid>)&fields=testOccurrence(name,status,details)`.
