---
name: dont-hand-edit-agent-files
description: "FEEDBACK — never hand-edit a lab-team agent's MEMORY/CLAUDE/POLICY out-of-band; message the agent to self-record, announce guardrail changes"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-13T00:14:20.337Z
---

**Do NOT directly (out-of-band, via SSH/file edit) modify a lab-team agent's own `MEMORY.md`, `CLAUDE.md` (instructions), or `POLICY.md`.** On 2026-09-12 I appended git-ownership + lab-op notes straight into Puyol's `CLAUDE.md`/`MEMORY.md` and Pirlo's `MEMORY.md`; on their next scheduled audits **both flagged it as suspected memory-file tampering** — correctly, since they can't distinguish a legit Supervisor edit from a prompt-injection/unauthorized change. Rashad had me **revert and redo properly**.

**Why:** an agent noticing unattributed changes to its own memory/guardrail files and flagging them is *good* security behavior (same instinct as Gattuso refusing an unverifiable authorization, [[agent-lab-write-gate]]). Hand-editing bypasses the intended "agents author their own memory" mechanism and looks exactly like tampering.

**How to apply:**
- To give an agent a durable learning → **message it** (`agent-deck session send <name> "…"`) and have it **append its own** MEMORY entry (attributed, not flagged).
- To change an agent's guardrails/role (`POLICY.md`/`CLAUDE.md`) → make it a **deliberate, announced** action: tell the agent the change and why (a legitimate Rashad directive), so it's expected — don't silently write it. (Gattuso's v1.1 POLICY grant worked because he re-read it *and* was told; the silent Puyol/Pirlo memory writes did not.)
- Editing **my own** Claude auto-memory (`…/memory/*.md`) is fine — this rule is about the *agents'* files on the box.
- Keep the agents' tampering-detection instinct intact — never train them to accept unattributed edits on chat say-so.
