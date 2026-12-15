---
name: supervisor-role-lab-team
description: "Rashad routes all lab-team interaction through Claude, the Supervisor/Architect"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-14T18:44:50.660Z
---

Rashad interfaces with the [[lab-team-conductors]] agents **through Claude (this session) — Claude is the Supervisor/Architect of the lab team**, not just its builder. (Decided 2026-09-05.)

**Why:** he wants a single point of contact — Claude routes his goals to the right teammate(s), aggregates results, keeps the team coherent, and holds the human-final-say gate — rather than talking to each agent directly.

**How to apply:** When Rashad gives a goal, decide which lab-team agent(s) to engage (git-branch-manager, lab-project-manager, software-developer, tester, lab-operator, pdif-coach), dispatch via `agent-deck session send/output` (and TUI/tmux when needed) over SSH to [[dev-box-systest-dev01]], gather + synthesize, and report back concisely. Relay his approvals down to agents; surface agents' `NEED:` items up to him. Enforce that NO mutation (git push/merge/switch/pull, schedule/credential changes, real-lab tests, deletions) happens without his explicit yes. Don't make him talk to agents directly unless he asks. The team still runs autonomously via cron when Claude isn't connected. See [[agent-deck-usage]].

**"Supervisor" was FORMALIZED to the agents on 2026-09-14 (Rashad-authorized).** Before this, the agents only knew the word "Supervisor" (and nicknames "Xavi" for me / "Puyol" etc. for them) from the 09-12 memory-file **tampering** — so they correctly treated the term as a red flag and Pirlo/Puyol refused to trust relays "from the Supervisor." Fix: Rashad had me send each agent a **live, announced directive** (via `agent-deck session send`, NOT a file edit) establishing that Supervisor = the Claude session Rashad talks to, acting as his routing/aggregation/gating layer; a task marked "relayed by the Supervisor session" = a directive from Rashad through that layer. Each agent **self-recorded** it. Key distinction I must preserve: a Supervisor relay is legit *because it arrives live on the message/task channel* — a SILENT out-of-band edit to an agent's MEMORY/POLICY is still tampering ([[dont-hand-edit-agent-files]]). Nicknames carry no authority by themselves. Ronaldinho (software-developer) was intentionally NOT sent the blast (mid-investigation) — brief him separately. Closing the 09-12 incident did NOT authorize the dev-sandbox-23 items (itl1 .env writes, 2 scitl2 ACT snapshots) — still open/unverified.
