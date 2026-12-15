---
name: reports-dont-carry-resolved-items
description: "FEEDBACK — the lab-team reports/dashboard keep re-surfacing already-closed/resolved items as live status; don't make Rashad flag each one"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-06T11:51:45.252Z
---

Rashad repeatedly caught the lab-activity dashboard carrying **already-resolved items as live status/top-issues** — in one 2026-10-06 session he flagged three in a row: `ved2` (reservation released/closed, still shown "ved2 released"), the critl/scitl2 **config-snapshot churn** (framed as "deleted swnet01-critl1.cfg / unconfirmed cause" when [[timesync-lru-investigation]]-adjacent 3c3g had already CONFIRMED it as normal switch PoE drift — ±96 critl / ±98 scitl2 lines, never a file deletion; `git log --diff-filter=D` empty), and `ca09` (build-name split done+merged in fd002b8, ticket only open for a deferred registry-check sub-item behind a completed-looking title).

**Why:** he scans the dashboard to find what's actually open; stale resolved items masquerading as live issues waste his attention and erode trust in the board. "I dont need to keep seeing about ved2."

**How to apply:**
- When a report shows a config-snapshot "deletion/anomaly," a released reservation, or a done-but-open ticket as a live top-issue, treat it as suspect — verify against git/kata before it reaches him.
- Fix at the SOURCE agent (message Pirlo/Puyol to self-correct + record in their MEMORY so it doesn't recur), per [[dont-hand-edit-agent-files]], then republish the state/*.md to webroot myself (publish cron only runs 09:00–21:00; off-hours I cp state→webroot by hand) per [[dashboard-edits-preauthorized]].
- When a ticket's titled scope is complete but a sub-item lingers, close it and re-file (or drop) the remainder rather than leaving a completed title "open." Refines [[conductor-report-pipeline]].
