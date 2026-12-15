---
name: route-git-ops-to-puyol
description: "FEEDBACK — route all git branch/PR/merge-strategy work to Puyol (git-branch-manager), not do it as Supervisor"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-12T10:09:12.563Z
---

**Route anything git-related — creating branches, opening/updating PRs, and the merge strategy — to Puyol (the git-branch-manager agent), not to the Supervisor directly.** Rashad said this after I (Supervisor) personally did the rebase-onto-main + branch push + draft PR #6 for the [[itl-software-update-project]] on 2026-09-12. Going forward that git work is Puyol's job.

**Why:** it's Puyol's domain (branch hygiene + fleet rollout is literally his role), keeps the Supervisor to orchestration/gating, and builds Puyol's context/memory over time — consistent with [[use-dev-tester-for-build-work]] (route implementation to the specialist, Supervisor orchestrates/gates).

**How to apply:** when a task needs a branch created, a PR opened/updated, a rebase, or a merge-to-main + fan-out plan, dispatch **Puyol** (agent-deck `session send git-branch-manager …` / conductor at `~/.local/share/agent-deck/conductor/git-branch-manager/`). Still gate the actual `git push`/merge on Rashad's approval ([[lab-team-conductors]]). The Supervisor aggregates and relays `NEED:` items, but Puyol does the git thinking + execution.
