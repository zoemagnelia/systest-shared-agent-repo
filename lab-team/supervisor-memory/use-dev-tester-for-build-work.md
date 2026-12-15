---
name: use-dev-tester-for-build-work
description: "FEEDBACK — route implementation to software-developer + verification to tester; Supervisor orchestrates/gates, doesn't build solo (esp. in fast debug loops)"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-19T07:06:06.546Z
---

Route implementation work to the software-developer (Ronaldinho) and verification
to the tester (Buffon). The Supervisor (me) orchestrates, aggregates, and gates —
it does not do the creating and testing itself. Git branch/PR/cherry-pick/fan-out
work routes to the git-branch-manager (Puyol) — see [[route-git-ops-to-puyol]].

**Why:** Rashad built the multi-agent lab team on purpose; when I solo the build +
test I bypass it, and my solo test suites have missed real bugs Buffon later caught
(the PoDL partial-energise + dead-zone cases).

**How to apply:** For any code change — including small, "urgent," or
reactive-debugging-loop fixes (e.g. the 2026-09-18/19 show_lab_schedule.sh guard
whitespace fix, which I diagnosed, coded, unit-tested, committed, cherry-picked and
fanned out entirely myself) — hand the implementation to Ronaldinho, verification to
Buffon, git ops to Puyol. The trigger to watch: "it's small and the user is watching
live" is exactly when I revert to soloing. Delegate anyway; being live with Rashad is
not a reason to skip the team. I still push (agents are write-gated, [[agent-lab-write-gate]])
and I still gate — but the build/test/git authorship should be theirs. Rashad has now
flagged this twice.
