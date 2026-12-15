---
name: auto-watch-lab-agents
description: "FEEDBACK — after dispatching Ronaldinho/Buffon, auto-launch a background watcher so the harness notifies me when they finish; don't make Rashad ask to check"
metadata:
  node_type: memory
  type: feedback
  originSessionId: d94a06fb-a9a3-4b49-884f-2483984857c2
  modified: 2026-10-27T17:19:13.741Z
---

When I dispatch work to **Ronaldinho (software-developer)** or **Buffon (tester)** via `agent-deck session send`, I must NOT leave it to Rashad to ask me to check on them. Immediately launch a **harness-tracked background watcher** so I get auto-notified the moment the agent finishes (or blocks on a prompt), then report to Rashad **unprompted**.

**Why:** agent-deck sessions are external tmux processes reached over SSH — NOT harness-tracked, so nothing auto-notifies me when they end a turn. I only learn an agent is done by running a command that checks its state, and between turns I run nothing — so Rashad kept having to prompt me ("check on ronaldinho"). He asked (2026-10-27) to make auto-watch the **default** for these two.

**How to apply:** right after the dispatch, run `~/lab-team/agent-watch.sh <agent-title>` via Bash with `run_in_background: true`. It polls BOTH `agent-deck session show` status AND the tmux pane, and exits when the agent FINISHES or BLOCKS on a human prompt (flags `--interval N` default 30s, `--max N` default 40 ≈ 20 min; it resolves title→tmux target itself). When the backgrounded command exits, the harness hands me a `<task-notification>` → I read the agent's report (tmux pane tail and/or its blackboard `~/lab-team/state/dev-status.md` / `state/test-status.md`), then tell Rashad the outcome. If it exited because the agent **BLOCKED** (MCP/permission prompt) rather than finished, surface that — I can't answer another agent's permission prompt via keystroke (harness blocks it). Chain it across the dev→verify handoff: watch Ronaldinho; when he hands to Buffon, start a watcher on Buffon too. Do NOT also sit polling manually while the watcher runs. See [[agent-deck-usage]] (agent-watch.sh origin + the BLOCKED_RE signatures), [[lab-team-conductors]], [[use-dev-tester-for-build-work]].
