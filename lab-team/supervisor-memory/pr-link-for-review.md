---
name: pr-link-for-review
description: "FEEDBACK — when doing branches/PRs, open a real PR and give Rashad the link to scan before merging"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-23T23:02:32.984Z
---

When work goes through a branch, open a **pull request** and give Rashad the PR link so he can scan the diff — don't merge straight to `main` silently.

**SCOPE (Rashad confirmed 2026-10-20):** this applies to **lab-automation / operational fleet code** (real-world consequences). It does NOT apply to the **lab-team backup repo** (`rashad-joby/lab-team`) — that's internal dashboard + analytics tooling, committed/auto-synced to `master` daily, dashboard edits pre-authorized ([[dashboard-edits-preauthorized]]); no PR gate there, don't pester him with PRs for it ([[lab-team-backup-repo]]).

**Why:** On 2026-10-16 both the mode-auto-adapt and hqvm branches were merged direct to `main` (dev→push→fanout, no PR). Rashad asked, right after, for the PR link next time so he can review before it lands. He wants a review window on the actual diff, not just a summary.

**DON'T over-apply this — calibrate against [[match-tooling-to-task-size]] (2026-10-23 feedback):** "open a PR before merge" is NOT "a separate PR per tiny change." Rashad pushed back after I made 5 PRs in one session (#26–#30), several tiny: #27 (13-line suppress), #29 (a file move), #30 (13-line reporting fix) each got full branch→PR→merge ceremony — "was that effort worth it?" No. The review gate exists for **substantive/multi-file, risky, or someone-else's work** (#26 sim_update fix and #28 banking Mark's actDiscover earned it). For a small, obvious, well-understood fix (especially one diagnosed WITH him) on this effectively-solo repo: **direct-commit to main, or BATCH several small fixes into one PR** — don't spin up a branch+PR per 13-line change. Still no silent surprise merges of substantive stuff; this is about not drowning trivial fixes in process.

**How to apply:** branch → push → `gh pr create` (gh is authed for git.na.joby.aero, remote `git@git.na.joby.aero:Joby/lab-automation.git`, and github.com) → send Rashad the PR URL → let him scan → merge + fan out after. Route the PR open/merge through Puyol ([[route-git-ops-to-puyol]]) but always relay the link back to Rashad. If something was already merged without a PR, give him the `/compare/<base>...<head>` link instead so he can still scan it. Pair with [[lab-team-agents-cannot-push]] (Supervisor pushes) and [[lab-automation-fleet]] (fanout).
