---
name: teamcity-automation-schedule
description: "The 22:00-start/08:30-stop TeamCity automation window on lab sim PCs, Maldini's report cadence around it, and the \"morning failed-agent is EXPECTED not a crash\" gotcha"
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-12-03T02:57:06.469Z
---

**CURRENT STATE (2026-12-02):** scitl2 automation start MOVED from 22:00 → **00:00 (midnight)**, daily (Rashad). Root crontab line 26 is now `0 0 * * * …systemctl start teamcity-agent.service` (backup `/tmp/root-crontab.bak.*` on scitl2); the 08:30 Mon-Fri stop line (re-enabled earlier today) is unchanged. So scitl2's window is now **00:00→08:30**, not 22:00→08:30. (Also today: both scitl2 flight-config reload crons disabled — see [[scitl2-flight-config-reload-schedule]].)

**(historical 2026-10-20):** Rashad had me CANCEL tonight on scitl1+scitl2. **scitl1 was already fully OFF** (agent failed/disabled, both cron lines already commented). **scitl2: I commented its `0 22 * * *` start line** (root crontab, backup at scitl2:`/home/joby/root-crontab.bak.cancel-20261020`); it **STAYS OFF until Rashad says re-enable** (his call — "leave off, I'll say when"). So scitl1+scitl2 being down is EXPECTED/intended now — do NOT flag or "recover" either. To re-enable scitl2: uncomment that line in root's crontab. **HOW TO CANCEL A NIGHT (reusable):** on the sim PC, `sudo crontab -u root -l` → comment the `0 22 * * * …systemctl start teamcity-agent.service` line (passwordless sudo works as joby); verify with `scheduler/show_lab_schedule.sh` (shows `[disabled]`); the agent not running = nothing to kill, else `scheduler/stop_automation_build.sh`.

The overnight TeamCity automation window is driven by a **root crontab on each lab sim PC** (verified on scitl2 = joby@10.1.187.64, 2026-09-23):
- `0 22 * * *  systemctl start teamcity-agent.service` — **22:00 window OPENS** (agent starts, builds run overnight)
- `30 8 * * *  systemctl stop  teamcity-agent.service` — **08:30 window CLOSES** so Rashad can use the lab manually during the day

**Key gotcha:** a build agent found down / `failed` / `disabled` **between 08:30 and 22:00 is the EXPECTED scheduled window-close, NOT a crash — do NOT recover it** (recovering reopens automation during Rashad's manual-lab window). If the 08:30 stop lands mid-build, systemd's stop-timeout SIGKILLs it and leaves the unit `failed (Result: timeout)` — that exact "crash signature" in the morning is normal. Only an agent down **during** the 22:00→08:30 window is a real crash worth Maldini's recovery grant.

**Weekend toggle (2026-10-09):** `~/lab-team/weekend_automation.sh disable|restore|status` flips the 08:30 STOP line on scitl1+scitl2 sim PCs between daily (`30 8 * * *`, the DEFAULT) and weekday-only (`30 8 * * 1-5`, so the agent runs THROUGH Sat/Sun and queues complete). On-demand only, NOT wired to any cron — default is the daily stop so weekend 08:30 manual testing still works. Rashad: do NOT make weekend-skip the default; run `disable` for a specific weekend, `restore` after. Per-host root-cron edit with backup to `/tmp/rc.bak` + sanity check; needs passwordless sudo (works as joby on the sim PCs). The weekend of 2026-10-10/11 ran disabled (both labs `1-5`), auto-restored to `*` Mon 2026-10-12 07:30 via a one-off `at` job. critl runs its agent continuously (stop/start DISABLED); itl has no agent.

**cceh hard-stop LIVE (deployed 2026-10-12):** `scheduler/weekend_automation.sh` is now the CANONICAL (repo) version — hosts.json-driven, `--labs scitl1 scitl2` space-separated — superseding the old box copy `~/lab-team/weekend_automation.sh` (still works; the Monday `at`-restore called it). More important behavior change: the `teamcity-agent.service` systemd drop-in (`scheduler/systemd/teamcity-agent.service.d/lab-warning.conf`, installed by `scheduler/setup_lab_warning.sh`) now runs `scheduler/stop_automation_build.sh` on every agent stop. So the **08:30 stop (and the GUI "Disable Automation Agent") now actively KILLS the in-flight TeamCity build container** — a build cut off at 08:30 is INTENDED, not a crash to triage. Fixes kata cceh (the 2026-10-09 scitl2 overrun). Deployed to scitl1/scitl2/critl sim PCs; non-agent PCs don't need it.

**Maldini's (teamcity-monitor) report cadence** — two narrated dashboard artifacts/day, bracketing the window (box crontab, PT):
- **21:30** `run-nightly-plan.sh` → "Today's plan" (pre-window preview, queued builds + narrative)
- **02:00 & 06:00** `run-teamcity-cycle.sh` → overnight triage (classify failures, file Kata, write state/teamcity.md; no dashboard artifact)
- **:15 hourly** `refresh-plan.sh` → data-only plan JSON refresh (no agent narrative)
- **08:00** `clear-conductors.sh` → auto-clear (see fixes below)
- **09:00** `run-nightly-report.sh` → "Yesterday's runs" (post-window results + narrative). Runs AFTER the 08:30 stop, so the agent is expectedly down at report time.

**Fixes applied 2026-09-23 (this all came out of a "why did the report go stale after 9am" investigation):**
1. `refresh-plan.sh` cron moved `0 * * * *` → `15 * * * *`. At `0` it collided with the 09:00 report (and 02:00/06:00 triage) on the shared `/tmp/teamcity-monitor.lock` (`flock -n` = loser silently dropped) → the report got skipped and data froze. `:15` clears report(:00)/triage(:00)/plan(:30).
2. Added `~/lab-team/clear-conductors.sh` + cron `0 8 * * *` — idle-gated `/clear` of the scheduled conductors (teamcity-monitor, git-branch-manager, lab-project-manager). These sessions accumulate context unbounded (no auto-compaction management; Maldini hit ~846k tokens) until agent-deck's send layer times out ("turn identity not established"). Gates on `Status: waiting` + no "esc to interrupt"; `DRY_RUN=1` to test. On-demand agents (tester/software-developer) intentionally excluded — Supervisor clears those manually. Each conductor persists durable state to MEMORY/state/playbook/Kata every cycle, so the transcript is disposable. See [[dont-hand-edit-agent-files]] — announced the convention, had each agent self-record.
3. Allow-listed Maldini's read-only `Kata.Search` (was hanging his session on an auto-mode confirmation prompt).
4. Amended `~/.claude/settings.json` autoMode.allow rule[3] (TeamCity Build Agent Control) to permit **chained read-only** teamcity-agent diagnostics (`systemctl status/is-active/is-enabled/show` + `journalctl -u teamcity-agent.service`); state-CHANGING verbs still must be ONE command, no chaining. The real bug behind the send failures: Maldini's chained read-only diagnostics tripped the strict "no chaining" clause → Claude Code's "consecutive-blocks → confirm-everything" lockout → blocked even his valid `reset-failed` and Kata tools. See [[agent-lab-write-gate]].

Related: [[agent-lab-write-gate]], [[lab-team-conductors]], [[lab-automation-fleet]].
