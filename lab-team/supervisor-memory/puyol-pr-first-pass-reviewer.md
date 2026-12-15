---
name: puyol-pr-first-pass-reviewer
description: "Puyol (git-branch-manager) is the lab-team's standing first-pass PR reviewer for lab-automation, on top of fleet branch auditing"
metadata:
  node_type: memory
  type: feedback
  originSessionId: b39b65d1-ee33-4a68-af7a-65e7cb171eff
  modified: 2026-11-27T23:57:21.806Z
---

Rashad made Puyol (the git-branch-manager conductor) the team's standing **first-pass PR reviewer** for lab-automation (2026-11-27), in addition to fleet branch auditing. Dispatch via `~/lab-team/send-to-conductor.sh git-branch-manager "<brief>"`; brief him to **self-record** the role (don't hand-edit his files — [[dont-hand-edit-agent-files]]).

Rubric: mergeability (probe in a DISPOSABLE worktree, never dev-sandbox); convention compliance (venv not system-python, cron not systemd, file location) — now scripted: run `python3 check_conventions.py` on the PR (repo root, PR #64) and fold its CONVENTION DEVIATIONS into the verdict; **runtime/deploy hazard reconciliation** — a git-clean merge can still break a lab if a runtime constant resolves to an image/path a box lacks (the glibc `esc-glibc-fix`→`joby-glibc-shim` lesson); test coverage (there is NO unit-test CI, only Cycode); cross-PR file overlap. He posts a verdict table to `~/lab-team/state/pr-review.md` + a NEED digest.

**Read-and-recommend only — cannot push/merge** ([[lab-team-agents-cannot-push]]). Supervisor verifies against the diffs + runs `run_unit_tests.sh`, then merges on Rashad's nod ([[pr-link-for-review]]). First run: Kata 2g56, the 6-PR batch #48/#52/#53/#54/#55/#36.

**Why:** PR backlog was piling up; Puyol is already the git authority ([[route-git-ops-to-puyol]]) so first-pass review is a natural extension. **How to apply:** when PRs stack up, dispatch Puyol for first-pass, then verify + gate yourself; launch [[auto-watch-lab-agents]] after dispatch.
