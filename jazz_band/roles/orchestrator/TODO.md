# Quincy Jones (orchestrator) -- TODO (Zoe queue)

Open items Zoe is tracking for this agent: tasks Zoe has queued for it, and anything that needs
Zoe's attention (a decision, confirmation, access, input, or approval). Worklog, findings and
references stay in MEMORY.md -- this file is just the queue Zoe reviews.

Format -- one item per line, newest first:
- [ ] (YYYY-MM-DD / by <who>) <the task or the ask> -- <why / context / where detail lives>

When done, check the box [x] and keep the line for history.

## Open
- [x] (2026-12-14 / by Zoe) [ENABLED 2026-12-14] cron tick live: `*/15 * * * * quincy_tick.sh` (run --live). First tick cold-started clean -- watermark set to now, no backfill. To disable: `crontab -e` and remove the quincy_tick line (backup at tools/quincy/crontab.before-quincy.bak).
- [x] (2026-12-14 / by Quincy) [done 2026-12-14] Fill `ROLE_TO_DECK` for Herbie (power_network_expert b86ce058-1796331085) and Stan (configuration-monitor 00a845a0-1793313964) -- added + dry-run verified; all 5 SME roles now dispatchable.
- [x] (2026-12-14 / by Zoe) [ON-DEMAND, live] Jira wired to on-prem (jira.na.joby.aero) via PAT; scoped to epics CST-16275 (ITL events) + CST-24224 (config tracking) + IFPCS-1784 (IFPCS SoF), ALL child types. Cron NEVER auto-opens Jira cases (JIRA_AUTOINGEST=False, Zoe's rule). Use `jira-scan` to browse, `jira-open <KEY>` to open an investigation when Zoe asks. Reads as zoe.magnelia (read-only). ITL asset AIR-6678 = Stan's domain, reference only.
