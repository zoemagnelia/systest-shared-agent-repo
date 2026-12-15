---
name: lab-inventory-anti-sprawl-registry
description: "lab-inventory.py — anti-sprawl deployment registry sweeping fleet crons/systemd/docker/venv + conductor health, flags convention deviations; v1 in progress"
metadata:
  node_type: memory
  type: project
  originSessionId: b39b65d1-ee33-4a68-af7a-65e7cb171eff
  modified: 2026-11-27T23:57:11.042Z
---

`~/lab-team/lab-inventory.py` (started 2026-11-27; Rashad-chosen anti-sprawl mechanism — "when we keep building things like this it's going to add up"). Sweeps the deploy PCs (reads `hosts.json`, same host-loop as `git-fleet-live.py`; secret-safe remote collect like `env-consistency-check.sh`) + the box for: crontab lines (+ interpreter venv-vs-system-python), systemd units, docker image tags, venv presence; plus conductor health (`agent-deck list`) + blackboard feed staleness.

Flags convention deviations: `system-python` (not `~/venvs/itl_venv`), `systemd-legacy` (where cron+flock+`--once` is standard), `image-missing` (a runtime constant → a tag a box lacks — the glibc class), `conductor-error`, `stale-feed`. Goal: one `webroot/inventory.json` + a dashboard tab; self-updating so sprawl can't rot. It AGGREGATES existing feeds — does NOT duplicate git-fleet-live / env-consistency / psu-*watch.

**STATUS 2026-11-27 — SHIPPED.** Tightened (scoped systemd/docker + known-good allowlist so it's ~15KB not 394KB; LIVE-feed whitelist for stale-feed), **hourly box cron** (`25 * * * *`, flock), and a **dashboard tab** ("Inventory" under Git Structure on :2900, reads webroot/inventory.json). **Drift detection added:** `--seed` snapshots current state to `~/lab-team/inventory_expected.json` (the approved baseline); normal runs flag `new-cron`/`missing-cron`/`new-unit`/`missing-unit`/`new-host`/`expected-host-missing` vs it — so new/orphaned deploys surface and it can't silently rot. Re-run `--seed` to re-approve after a legit change. Current real flags: 4 `image-missing` (glibc advisories) + occasional `stale-feed`. **PR-review integration DONE (PR #64):** `check_conventions.py` at the repo root is the static pre-merge linter — same rules (cron-not-systemd w/ lab-control-watch exception, venv-not-system-python), run on a PR's changed files (`python3 check_conventions.py`, base origin/main), exit 1 on a deviation. Puyol runs it in first-pass; Supervisor runs it pre-merge — [[puyol-pr-first-pass-reviewer]].

**Why:** every new lab tool adds operational surface; nothing tracked "what's deployed where + does it deviate." **How to apply:** finish the tightening + cron + dashboard tab; wire the deviation check into PR review.
