---
name: dashboard-lab-software-maestro
description: Schedules-tab per-lab SW tag/USID + per-lab maestro image; lab-software.py generator + cron
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-11-05T22:01:24.276Z
---

Added 2026-11-05 (Rashad). The lab-team dashboard **Schedules tab** shows, on each lab card, two short lines:
- **SW**: the build **tag** the lab last ran (e.g. `s4tc-v3.13`) — **tag only**.
- **Maestro**: the `joby-maestro` image **that lab actually pulled on its latest build** (tag + short digest; hover = full digest).

FEEDBACK: the SW line is **tag ONLY** — Rashad had me drop the USID + source/timestamp from the card ("the software tag is still needed just not the USID and whatever time stamp"). `lab-software.json` still carries usid/usid_short/source/ts, they're just not rendered.

**Generator:** `~/lab-team/lab-software.py` — reads `s4sysv-store.db` for per-lab tag/USID, and `teamcity.env` (TEAMCITY_URL/TOKEN) for the TeamCity API. For maestro it finds each automation lab's latest finished build by **agent** (scitl2=itl-sim03, critl=critl-sim01, scitl1=itl-sim05), then greps that build's log for `joby-maestro:<tag>@sha256:<digest>` (the `joby-maestro-launcher-update` docker pull, Step 2/5). Digests are **cached per build-id** in `~/lab-team/.lab-software-maestro-cache.json`, so logs are only re-fetched when a lab runs a new build (generator ~1s). Writes `webroot/lab-software.json`.

**Wiring:** cron `*/30 * * * *` (rashad.ajward crontab) runs the generator → `lab-software.json`; dashboard `loadSoftware()` fetches it every 5 min and `paintSched()` re-renders. Code is in `webroot/index.html` renderSchedule (globals `SOFTWARE_DATA`; per-lab lines injected after each card `<h3>`). Lab keys are lowercase to match renderSchedule's `L.name`.

**Why per-lab maestro (not a single fleet value):** each lab pulls `release-latest` fresh at build time, so labs can legitimately differ. Confirmed live 2026-11-05: scitl2 + critl on `release-latest` @703dcf4e, but **scitl1's last run (Oct 29) used a feature-branch maestro `feature_S4TC-93923-cancel-shutdown-lab-dev-4443` @94d3ffa4** — a divergence a fleet value would have hidden.

**FEEDBACK (do not reintroduce):** Rashad rejected color-coding the SW tag amber for "versioned (s4tc-v3.13) vs incremental (s4tc-v3-b301)" build tags — "pointless to keep track of it that way." SW tag renders plain. See [[scitl2-flight-config-reload-schedule]] (the FM-403 / s4tc-v3.13 FSDR schema-collision incident that prompted wanting tag+maestro visibility). Dashboard edits are pre-authorized [[dashboard-edits-preauthorized]]; verify via curl [[dashboard-check-with-curl]].
