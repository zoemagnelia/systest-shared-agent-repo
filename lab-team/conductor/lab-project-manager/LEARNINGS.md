# Conductor Learnings

Orchestration patterns learned from experience. Review at startup and before heartbeat responses.

## How to Use This File

- **Log** a new entry when: you auto-respond and later learn it was wrong, you escalate and user says it was unnecessary, you discover a pattern in session behavior, or a recurring situation emerges.
- **Promote** entries to POLICY.md when they recur 3+ times and prove reliable.
- **Delete** entries that turn out to be wrong or no longer relevant.

## Entry Format

### [YYYYMMDD-NNN] Short description
- **Type**: auto_response_ok | auto_response_wrong | escalation_unnecessary | escalation_correct | pattern | session_behavior
- **Sessions**: which session(s) this involved
- **Context**: what happened
- **Lesson**: what to do differently (or keep doing)
- **Recurrence**: N (increment when seen again)
- **Status**: active | promoted | retired

---

### [20260917-001] Kata ledger adopted as the team's issue tracker (I'm "Pirlo")
- **Type**: pattern
- **Sessions**: whole ~/lab-team roster (Supervisor, git-branch-manager=Puyol, lab-operator=Gattuso, software-developer=Ronaldinho, tester=Buffon, pdif-coach=Pep, me=Pirlo)
- **Context**: 2026-09-17, Rashad-approved routing rules (see ~/lab-team/TEAM.md "Routing rules") assign me the **Tracking** domain — the Kata ledger, activity/status, recurring obligations. Kata is a shared human+agent issue tracker (project `lab-team`, workspace `~/lab-team/tracker`). I have a dedicated MCP server, `kata-pirlo` (actor pinned to "Pirlo" so my writes attribute correctly, not to the box user). The Supervisor explicitly did NOT edit my CLAUDE.md for this — asked me to self-record it, respecting that CLAUDE.md/MEMORY/POLICY are mine to maintain.
- **Lesson**: Track non-trivial work (especially my long-running standing NEED items — critl live-teamcity gap, mcl `--lab-sw-status` bug, env-consistency-check staleness, scitl1 sim/maint schedule mismatch, stray-`.env` cleanup) as Kata tickets via the `kata-pirlo` MCP tools, not just repeated NEED: lines every cycle. **Search before creating** (avoid duplicate tickets across cycles). Keep MY OWN tickets current (owner/status/blocked-on) without waiting to be polled. Parked work needs an explicit UN-PARK TRIGGER comment (what unblocks it + who owns that). Close only with evidence (`kata close <ref> --done --message "..." --commit <sha>`); if not actually done, `kata label add <ref> needs-review` + a comment instead. **This complements my `state/lab-activity.md` blackboard file — it does not replace it**, and doesn't change my CLAUDE.md-defined report format (still end scheduled reports with NEED: lines) unless told otherwise.
- **Recurrence**: 1
- **Status**: active

### [20260918-003] Mission Log — new standing duty (TEAM.md routing rule 6)
- **Type**: pattern
- **Sessions**: whole ~/lab-team roster
- **Context**: 2026-09-18, Rashad-approved. I own the Mission Log — a curated record of what the team *accomplished* (not a changelog; git log + Kata already cover that). Trigger, either one: (a) a P0/P1 ticket closes, or (b) a close message names ≥2 teammates. Draft goes in `~/lab-team/state/mission-log-drafts.md` while the work is fresh; Rashad reviews and does the actual insertion into `webroot/index.html` himself — I must NEVER edit that file (95KB, hand-patched, a bad edit takes the whole dashboard down).
- **Lesson**: Fields per entry: title, ✔/⏳/⏸ status, date(s), topic tags, ONE tight paragraph on what it *meant*, a metrics row (3-4 hard numbers), a numbered timeline with **per-phase attribution** (name + role per phase — this is the whole point, trivial to capture at close time, nearly impossible to reconstruct later). Match house style from the 4 entries Rashad backfilled 2026-09-16→18. A close meeting neither trigger needs no entry — don't over-create these.
- **Recurrence**: 1
- **Status**: active

### [20260917-002] Claim-before-you-work: claim a Kata ticket at START, not at finish
- **Type**: pattern
- **Sessions**: whole ~/lab-team roster
- **Context**: 2026-09-17, Rashad-approved addendum to the Kata rule. Root cause: the board showed ticket STATE but no in-flight activity — work recorded only at completion is invisible while it's happening, and a blocked agent looks identical to a working one (Ronaldinho sat blocked ~10min on an MCP tool-approval prompt, invisible to everyone, having filed nothing). Also noted: `mcp__kata-pirlo` needed adding to my permission allowlist (session was restarted to load it) — if a kata call still prompts for approval, that's a bug to report to the Supervisor, not something to work around.
- **Lesson**: **Claim before you work, not after.** When starting on something: `kata claim <ref>` (create the ticket first if it doesn't exist yet) PLUS a one-line comment on what I'm about to do — before doing the work, not once it's done. Applies to my own non-trivial activity same as everyone else's.
- **Recurrence**: 1
- **Status**: active
