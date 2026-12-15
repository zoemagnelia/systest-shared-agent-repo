---
name: s4sysv-dashboard-dm-shipped
description: S4SYSV dashboard redesign + run-level reconciling last_night counts + the Slack morning-DM automation; the distinct-vs-run-level counting split; Kata c8js for Maldini
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-21T16:10:38.767Z
---

Shipped 2026-10-20/21 on top of [[s4sysv-holistic-status]] / [[s4sysv-classification-readiness]]:

**Slack morning DM** (`~/lab-team/s4sysv-morning-dm.py` + `.sh` wrapper, cron `25 8 * * *`): reads `webroot/s4sysv-rollup.json` `last_night` and group-DMs a critical-scenarios-clean summary every morning at 8:25. Wrapper flocks on `/tmp/s4sysv-pipeline.lock` (waits for the 08:20 pipeline so it reads the post-batch re-ingest). Message = headline (`N verification runs · M critical-scenarios-clean (X%) · K TeamCity builds`) + first-ever-clean callout + a `Clean`/`Rate` subsystem×lab table under a bold caption + a `?only=` focused dashboard link. Slack app "System Test Lab Automation", bot `st_lab_automation`; sender label needs the `chat:write.customize` scope + `username` override. Config in `~/lab-team/secrets/extra-secrets.env` (0600, gitignored): `SLACK_BOT_TOKEN`, `SLACK_DM_USER_IDS` (2+ ids → group mpim via conversations.open), `SLACK_SENDER_NAME` (MUST be quoted — spaces break sourcing). Override `SLACK_DM_USER_IDS=...` inline for a one-off send to a different group without touching the cron's default group.

**Run-level reconciling counts** (pipeline `s4sysv-metrics.py`, `last_night` block ONLY — Ronaldinho built): `critical_runs` / `critical_clean_runs` / `test_clean_runs` at every grain (totals, by_subsystem, by_subsystem.by_lab, by_lab). A "run" = one test in one build, in exactly one lab, so **labs sum to subsystem sum to totals EXACTLY**. Everywhere ELSE (readiness, build-cards, coverage, by_release) stays **distinct-test** counted by design (a distinct test counts once per lab AND once at subsystem → those do NOT sum). The dashboard Daily-Runs block + the DM both use run-level; e.g. last night 47 verification runs / 21 crit-clean / 19 test-clean.

**Dashboard (`webroot/index.html`, :2900)**: Daily-Runs "last night" rebuilt as a 3-bar funnel + subsystem×lab table; per-software build cards now carry improvement/runs-by-lab/by-speed/per-build-trend; subsystem readiness dropdowns; color bands **red <50, amber 50–79.9, green ≥80**; Failure Modes tab rebuilt as a plain triage board; focused deep-links `?only=nightly/yesterdays_runs` and `?only=nightly/todays_runs` (hide sidebar/other tabs via `body.only`).

**OPEN — Kata c8js** (owner Maldini, child jqs1, related caf4): Maldini's ~09:00 nightly-report narrative still uses distinct-count prose (49/77) while the dashboard+DM use run-level (47/21) — two outward artifacts, two number systems ~35min apart. Action: reconcile (adopt run-level OR relabel distinct as a different lens). caf4 interaction: the 8:25 DM reads the same rollup post-08:20-ingest (fresh), so if caf4's 01:28 pre-batch ingest still feeds the report, DM and report disagree on the same night. See [[conductor-report-pipeline]], [[teamcity-automation-schedule]] for Maldini's cadence.
