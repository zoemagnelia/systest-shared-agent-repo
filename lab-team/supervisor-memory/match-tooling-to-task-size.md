---
name: match-tooling-to-task-size
description: "Don't route small/well-understood/critical-path changes through the multi-agent pipeline — edit + push directly"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-30T20:41:18.706Z
---

On 2026-09-30, a handful of tiny itl1 changes (battery range 24-27→22-29V, `ethers` `.203` comment-outs, the poe_control switch-name fix, small itl1 config capture — literally a few lines each) turned into an afternoon-long ordeal because I routed it all through the full lab-team multi-agent pipeline: Ronaldinho commits → Puyol pushes → watchers → clearance messages → re-checks. The code was trivial; **all** the pain was agent-layer overhead — 4 agents' logins expired (needed human `/login` each), the hard `git push` gate ([[lab-team-agents-cannot-push]]), composer jams, Puyol drifting into report cycles, plus my own watcher/poller/clearance churn. Rashad, rightly frustrated: "this is such a useless exercise for 2 lines of code changing" / "how do I know this won't happen again."

**Why:** multi-agent orchestration carries large fixed overhead (per-session auth, permission gates, message delivery, progress monitoring, hand-offs) that dwarfs a small change. Spinning it up for trivial work is pure friction and makes the agents a fragile dependency for something I could do in two minutes.

**How to apply:** match the tool to the size of the job. For **small, well-understood, or critical-path** changes, just make the edit and push it directly myself (Supervisor pushes over SSH from the box) — no agents, no watchers, no clearances. Reserve the lab-team agent pipeline for genuinely **large or parallelizable** work where fan-out earns its overhead. This **refines [[use-dev-tester-for-build-work]]** (route *substantial* build work to the software-developer + tester) — it does NOT mean route *everything* through them; a 2-line fix goes direct. When unsure, do it directly and fast, then tell Rashad. Links: [[lab-team-agents-cannot-push]], [[supervisor-role-lab-team]], [[use-dev-tester-for-build-work]].
