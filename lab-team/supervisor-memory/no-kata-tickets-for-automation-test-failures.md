---
name: no-kata-tickets-for-automation-test-failures
description: FEEDBACK — the lab-team does NOT manage automation results; Maldini must stop auto-filing BOTH REAL-TEST-FAILURE (→Ronaldinho) and SETUP-ABORT (→Gattuso) Kata tickets (tracked by failure mode)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-12T21:57:31.110Z
---

The nightly TeamCity automation's failures were being auto-classified by Maldini (teamcity-monitor) and **filed as Kata tickets** — REAL-TEST-FAILUREs routed to Ronaldinho (~19 of his 23 open tickets) and SETUP-ABORTs routed to Gattuso — as of 2026-10-12. Rashad: **stop doing that for BOTH.** Triaging the automation's per-failure results is **NOT the lab-team's job** — the lab-team owns lab infra/ops, not the flight-software test/build results. Those failures are already tracked where they belong, **by failure mode** (the FM-xxx system / `failure-playbook.md` / databricks `ingest.py` `sync_failure_modes`), so a Kata ticket on top is redundant noise.

**The change:** Maldini keeps its read-only classification + **failure-mode tracking**, but **stops creating Kata tickets for the automation's per-failure RESULTS — BOTH REAL-TEST-FAILURE (→Ronaldinho) AND SETUP-ABORT (→Gattuso).** Keep filing only genuine lab-team **infrastructure** work: **CI-CONFIG** (teamcity-agent / cron / schedule health — e.g. an agent that won't restart, a stranded nightly) and real **safety/tooling** bugs (e.g. qs33 the 665V P0, psg7, d4r6, w5p7). If a failure MODE reveals a real recurring lab-infra problem, raise it deliberately as one lab-team ticket — never one-per-build auto-filed.

"It's fine for now" to leave the EXISTING REAL-TEST-FAILURE and SETUP-ABORT tickets as-is (they're tracked by failure mode) — no mass-close needed; the fix is to stop generating NEW ones.

**Why:** the lab-team's remit is lab infrastructure and operations, not owning the backlog of flight-software test/setup failures the automation surfaces. **How to apply:** message Maldini to self-record this rule (do NOT hand-edit its files — [[dont-hand-edit-agent-files]]); refines Maldini's routing in [[teamcity-automation-schedule]] — only **CI-CONFIG→own-lane** (and deliberate safety/tooling) stays; the **REAL-TEST-FAILURE→Ronaldinho** and **SETUP-ABORT→Gattuso** auto-Kata routes are dropped. Related: [[use-dev-tester-for-build-work]], [[cindy-scope-is-flight-events]].
