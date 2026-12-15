---
name: conductor-sync-live-to-repo
description: REFERENCE — sync-conductor-to-repo.sh mirrors LIVE conductor dir -> repo (not the other way); a repo-only edit to a conductor script gets reverted at next hourly sync. Fix the LIVE copy.
metadata:
  node_type: memory
  type: reference
  originSessionId: d5587bca-bf3d-4646-8bb9-aebd3e85d7ac
  modified: 2026-10-21T15:07:40.174Z
---

`~/lab-team/sync-conductor-to-repo.sh` (cron `17 * * * *`, hourly) is a one-way backup: `rsync -a --delete` from the LIVE conductor dir `~/.local/share/agent-deck/conductor/` INTO `~/lab-team/conductor/` (+ Maldini's reports into `reports/teamcity/`). It whitelists code/config (`*.sh *.py .mcp.json CLAUDE.md POLICY.md LEARNINGS.md`), **commits only on content change, never pushes, and applies NO transform**. Supervisor pushes.

**The trap:** LIVE is authoritative. Editing a conductor script in the REPO alone (or recovering it via git) is **silently reverted at the next sync** if the live copy is stale — rsync copies live over your repo fix and the cron commits the regression. git tracks content not mtime, so a pure-mtime rsync delta (`>f..t......`) is a no-op (no commit); only a content delta re-commits.

**Correct fix for any conductor script:** install the good version into the **LIVE** dir (matching the repo), so live==repo and the next sync is a no-op. Then restore/commit the repo copy. Confirm live==repo content with `diff <(git show HEAD:conductor/.../file) <live-path>`.

**2026-10-21 incident:** auto-sync `de9d42c` copied the stale live `conductor/teamcity-monitor/export_failure_modes.py` onto master, dropping the v5 s4sysv_scope hook (added in 7e123ca) → broke `state/nx4t_occurrence_tests.py::test_export_honours_software_scope` (exp 3 got 5). Recovered from `de9d42c^`, reinstalled into live (import `s4sysv_scope`/`s4sysv_terms` resolves from `~/lab-team` via the script's own `sys.path` prepend), restored+pushed master (337ee1a), 7/7 tests green, announced to Maldini ([[dont-hand-edit-agent-files]] — a tool-script install is fine, MEMORY/CLAUDE/POLICY is not). Related: [[conductor-report-pipeline]], [[s4sysv-classification-readiness]].
