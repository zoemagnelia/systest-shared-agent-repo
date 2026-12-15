---
name: conductor-shared-login-expiry
description: The lab-team conductors share ONE Claude login; when it expires all flip to error and agent-deck refuses auto-restart — only Rashad can /login
metadata:
  node_type: memory
  type: project
  originSessionId: b39b65d1-ee33-4a68-af7a-65e7cb171eff
  modified: 2026-11-27T22:34:03.723Z
---

The lab-team conductors (Puyol/git-branch-manager, Pirlo/lab-project-manager, teamcity-monitor) share ONE Claude Code login. When it hits **"Login reached its time limit · Please run /login"**, ALL of them flip to **error** ("every request fails authentication"), and `agent-deck session restart` REFUSES: *"the agent is up but cannot authenticate — automatic restarts are held because they cannot fix a credential and each one races the shared token. Run /login, then press R."*

The Supervisor CANNOT fix this — `/login` is a human action (Rashad re-authenticates, then the conductors restart / press R). Ronaldinho (software-developer) was on a separate login and stayed alive through it.

On 2026-11-27 they were dark ~1.5 days (git-fleet.md stale since 11-26 08:00, lab-activity since 11-25 12:30) with NO alert — the daily git-fleet audit, teamcity report and lab-activity all silently stalled. [[lab-inventory-anti-sprawl-registry]] now flags `conductor-error` + `stale-feed` to catch this.

**Why:** a silent multi-day conductor outage is invisible without a health check. **How to apply:** if conductor reports go stale, run `agent-deck list`; if error + "Login reached its time limit", ask Rashad to /login + restart — don't try to fix it yourself. [[auto-watch-lab-agents]]
