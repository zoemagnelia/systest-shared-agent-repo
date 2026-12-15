---
name: busy-idle-retired
description: "The BUSY/IDLE lab-status concept was retired team-wide (2026-10-01) — coordinate via live automation-agent state + explicit reservations"
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-01T17:52:29.250Z
---

On 2026-10-01 Rashad **retired the BUSY/IDLE lab-status concept entirely** — it conflated two unrelated things ("inside a scheduled TeamCity reservation window" vs "a live lab process is running") and clashed confusingly with the separate **Automation Agent OFF/ARMED/RUNNING** badge (a lab could show BUSY + Agent OFF, which reads as a contradiction).

**What changed:**
- **Dashboard** (`~/lab-team/webroot/index.html`): removed the per-card `● BUSY / ● idle` badge (the `act` var + `st-busy`/`st-idle`), removed the `🔴 … treat as BUSY` TeamCity reservation banner (`tcw`/`tcwin`), and reworded Team Rules cards 3 ("Cross-domain guard") & 4 (was "teamcity = automation = BUSY" → "teamcity agent = automation in progress") + the lab-pm role doc. Published by scp to webroot, verified via `curl localhost:2900` (dashboard-check-with-curl).
- **`~/lab-team/TEAM.md`** line ~42 (real-lab testing rule): "lab-pm marks the lab BUSY … clears BUSY" → "lab-pm **reserves** the lab … **releases** it".
- **Announced** to Pirlo (lab-project-manager — computed BUSY/IDLE) and Puyol (git-branch-manager — the cross-guard user) to self-record; did NOT hand-edit their memory ([[dont-hand-edit-agent-files]]).

**New coordination basis (don't reintroduce BUSY/IDLE):** the live **automation-agent state** (TeamCity agent OFF/ARMED/RUNNING, from `automation_state.py` → `webroot/automation-state.json`) + **explicit reservations** (e.g. Kata). The cross-guard "don't stomp a lab in use" still holds — just keyed off agent-state + reservations, not a computed BUSY/IDLE verdict. Links: [[lab-team-conductors]], [[dashboard-edits-preauthorized]], [[kata-issue-tracker]].
