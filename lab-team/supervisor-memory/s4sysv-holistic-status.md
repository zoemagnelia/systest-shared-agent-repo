---
name: s4sysv-holistic-status
description: "S4SYSV automation holistic-status pipeline — store, dashboard tab, coverage denominator, USID enrichment, and the Datasette explorer"
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-19T21:15:31.429Z
---

**What:** a holistic view of S4SYSV-level test automation (nightly + Avionyx SaaS, BOTH in the same TeamCity), built 2026-10-19 under Kata `jqs1`. Answers: every S4SYSV test ever run, grouped by subsystem × RBV/FMET, with ever-passed + pass-likelihood + by-speed + by-software(USID) + coverage-vs-authored. Owner Rashad; built by Supervisor + [[lab-team-conductors]] Ronaldinho (dev).

**Pieces (all on [[dev-box-systest-dev01]]):**
- **Store:** `~/lab-team/s4sysv-store.db` (SQLite, ~175k rows, 30-day window). Tables `builds` + `results`; VIEW `v_results` joins them so every test row carries usid/build_tag/preset/vcs_number. Built by `~/lab-team/s4sysv-metrics.py` (READ-ONLY TeamCity REST, token from `~/lab-team/teamcity.env`).
- **Rollup:** `~/lab-team/webroot/s4sysv-rollup.json` — scenario_level (totals, by_subsystem, by_subsystem_facet, by_source = both/nightly_only/saas_only) + variant_level (by_speed) + by_software (per-USID: tags[], full usid, breakdown[] = subsystem×facet). Union key = (scenario_id, test_name); variant key = (lab, feature-basename, test_name). Nightly+SaaS basenames differ (nightly bakes speed, SaaS uses _iteration_) so union on scenario_id NOT basename.
- **Coverage:** `~/lab-team/s4sysv-coverage.py` → `webroot/s4sysv-coverage.json`. Authored denominator self-built = distinct `s4sysv_<id>` from committed .feature in `~/repos/git.na.joby.aero/Joby/test_automation` (cloned 2026-10-19, shallow develop). ~69% scripted-flight scenarios run in 30d; hardware_emulation (99 ids, separate HE pipeline we don't ingest) excluded from the headline.
- **Dashboard:** "S4SYSV Status" = a SUBTAB under Test Automation on the :2900 dashboard (`loadS4sysv()` in index.html). KPIs, authored→run→passing funnel, by-subsystem ever-passed meters, pass-likelihood-by-speed bars, nightly/SaaS 3-way split, by-software (click a build → subsystem×RBV/FMET drill-down + Datasette deep-link), coverage gap. Edits are [[dashboard-edits-preauthorized]]; verify via curl not the in-app browser ([[dashboard-check-with-curl]]).
- **Datasette explorer (the interactive query layer):** `http://10.1.141.147:2901` ("S4SYSV Test Explorer"). venv `~/lab-team/datasette-venv` (system pip is PEP-668 blocked → venv), metadata `~/lab-team/datasette-metadata.json`, launch `~/lab-team/datasette-launch.sh` (idempotent), cron `@reboot` + `*/15` keep-alive. Facet `v_results` by usid/build_tag/subsystem/facet/speed/source/lab/status; canned queries by_usid_subsystem_facet / one_usid_breakdown(:usid) / never_passed_tests.

**KEY FACTS:** USID = resolved from the sim launcher log ("Discovered simulation USID"), 97% of builds carry one, 11 distinct in-window. USID→tag is MULTI (one usid can map to several s4tc tags — fine, same bucket, per Rashad). `build_tag` (s4tc-vN-bNNN) is in the store; `docs.az.joby.aero/releases/<tag>/index.html` publishes `USID:` authoritatively (confirmed s4tc-v5-b027→e0fb84fb6cdd1061). Pipeline is NOT yet scheduled — ingest/store/rollup/coverage run on-demand (Ronaldinho); OPEN follow-ups: schedule it on cron (+ restart datasette after a store rebuild so it re-reads the schema), Buffon validation pass, and the Puyol fetch-cron (`bqpz`) to keep test_automation fresh.
