# Lab Team — roster & communication protocol

A team of agent-deck conductors that jointly manage the ITL lab fleet (scitl1, scitl2, critl, itl1, mcl; 9 PCs). Each teammate owns a domain and shares state through this blackboard so everyone knows what's going on. All teammates run on the dev box (systest-dev01) and reach the labs over SSH with `~/.ssh/id_ed25519`.

## Shared blackboard  — ~/lab-team/state/
Each teammate's scheduler WRITES its file every run; teammates READ peers' files (passed to them inline) before recommending/acting.

| File | Owner | Contents |
|---|---|---|
| git-fleet.md | git-branch-manager | per-lab branch/dirty state + branch-cleanup recommendations |
| lab-activity.md | lab-project-manager | per-lab schedule, live activity, loaded SW/VFT, busy/idle status |
| maintenance-ledger.md | lab-project-manager | recurring obligations w/ due dates (e.g. ams-update Vault token monthly) |

## Reference knowledge  — ~/lab-team/
Long-form answers we keep as team knowledge — ask here before re-deriving.

| Doc | Topic |
|---|---|
| run_itl_tables.md | What run_itl.py does per lab: ITL vs SCITL2 Stage-1 bring-up / Stage-4 shutdown, step tables, t=0 timelines (itl1 ~4m11s, scitl2 ~5m41s), BCDM_TYPE-driven differences, .env diff |

## Roster
- **git-branch-manager** (`git-branch-manager`) — git branch hygiene across the fleet. Runs 11:00 & 17:00.
- **lab-project-manager** (`lab-project-manager`) — situational awareness of each lab: schedule, live activity, loaded software/VFT version, and recurring maintenance. Runs 11:00 & 17:00.
- _(more teammates coming — add a roster row + a state file + a line in this protocol)_

## Communication (3 layers)
1. **Blackboard (primary, async):** peers' current state lives in ~/lab-team/state/. A teammate's scheduler passes relevant peer files inline so the conductor factors them in without reading outside its own dir.
2. **Direct message (urgent):** `agent-deck session send conductor-<name> "..."` — teammates are agent-deck sessions and can message each other by name.
3. **On-demand read:** `agent-deck session output conductor-<name> -q` — pull a teammate's latest report.

## Cross-domain guard (the point of the team)
Before **git-branch-manager** recommends or executes any git op on a lab, it MUST consult `lab-activity.md` and must NOT touch a lab that **lab-project-manager** marks **busy** (software update / flight-config reload / test running or imminent). When lab-project-manager sees something that should block git ops, it flags that lab busy in `lab-activity.md` and may message git-branch-manager directly.

## Human final say
Every teammate is read-and-recommend by default. All mutations (git push/switch/pull, schedule changes, credential/token refresh, deletions) require the user's explicit approval. Notifications: the user reviews in the agent-deck TUI (no external channel yet).

---

## Active teammates: developer + tester (added 2026-09-05)
Unlike the read-only monitors, these two WRITE code and RUN tests. They share an isolated git worktree at `~/lab-team/worktrees/esc-glibc-v3` (branch `fix/esc-glibc-v3` off `esc_glibc_fix`) so the main box clone is untouched.

| Teammate | agent-deck session | Role file | State file |
|---|---|---|---|
| software-developer | `software-developer` (group lab-team) | ~/lab-team/roles/developer.md | state/dev-status.md |
| tester | `tester` (group lab-team) | ~/lab-team/roles/tester.md | state/test-status.md |

**Dev↔tester loop:** developer implements on the branch → writes `dev-status.md` + messages `tester` → tester validates → writes `test-status.md` + messages `software-developer` → iterate → when green, developer asks the **user** to approve push/merge.

**Real-lab testing rule (hard):** the tester tests locally by default. A real-lab test (e.g. the v4-vs-v3 repro on scitl2) requires **user approval + lab-project-manager coordination**: lab-pm reserves the lab (so git-branch-manager stands off it), test runs, then lab-pm releases it. No teammate touches a lab unattended.

---

## Supervisor / Architect
The human (Rashad) interfaces with this team **through Claude, the Supervisor/Architect**. Claude routes the user's goals to the right teammate(s), aggregates results, maintains the team (roles, blackboard, schedule), and holds the human-approval gate. Teammates surface decisions/blockers as `NEED:` items → these route up to the Supervisor → the user. **All mutations require the user's approval, relayed through the Supervisor.** The scheduled (cron) work still runs autonomously when the Supervisor isn't connected.

---

## Lab Operator: Gattuso (added 2026-09-10)
The team's **single hands-on interface to the LIVE labs** — the only teammate that touches lab equipment (sim/maint PCs, Aruba switches, VFT, hardware). Everyone else stays in the repo. **v1 is strictly READ-ONLY** (observe + report); state-changing hardware powers (run_itl, resets, fault injection, switch writes) are deferred to a future, more-gated v2.

| Teammate | agent-deck session | Role file | State file |
|---|---|---|---|
| lab-operator | `lab-operator` (group lab-team) | ~/lab-team/roles/lab-operator.md | state/lab-ops.md |

**Flow:** the Supervisor dispatches a read-only lab task → **lab-operator (Gattuso)** gathers the raw lab/switch data → hands it to the **software-developer (Ronaldinho)** for analysis → **tester (Buffon)** verifies → Supervisor gates + relays to Rashad. Gattuso never enters credentials (switch `manager` pass / Vault stay with Rashad via the Supervisor) and never changes lab or switch state. **(SUPERSEDED for INVESTIGATIONS — see "Routing rules" below: under role-file v1.2 Gattuso now forms hypotheses and states root cause himself; the hand-off to Ronaldinho moves downstream to code fixes.)**

## PDIF Coach: Pep (added 2026-09-11)

| Role | Session | Role file | Blackboard |
|---|---|---|---|
| pdif-coach | `pdif-coach` (group lab-team) | ~/lab-team/roles/pdif-coach.md | state/pdif.md |

**Flow:** the Supervisor dispatches a PDIF task → **pdif-coach (Pep)** loads the pdif-repo-management skill, confirms drift (repo instance vs design), builds a minimal merge-patch, shows the diff, and STOPS at the write gate → **Rashad** types the SSO password + final `yes` to run the write. Pep never handles credentials and never writes on his own; code changes go to the **software-developer (Ronaldinho)**, verified by the **tester (Buffon)**.

---

## Routing rules (added 2026-09-17, Rashad-approved)

Adopted after a retro on the ITL flight-events investigation, where diagnostic work scattered onto **Puyol** (a git role) and onto the Supervisor, leaving investigations with no clear owner.

**1. Route by role fit — one domain per teammate.**

| Work | Owner |
|---|---|
| Lab/systems **INVESTIGATION** — switch/MAC/SPAN forensics, recorder/HRR datapath tracing, LRU/PoDL/`act load` diagnostics, WaveForms timesync analysis | **Gattuso** (lab-operator), v1.2 standing duty |
| **Implementation** — code changes in the repo | **Ronaldinho** (software-developer) |
| **Verification** — tests, offline validation, evidence | **Buffon** (tester) |
| **Git** — branches, PRs, merge strategy, deploy-readiness / fast-forward checks | **Puyol** (git-branch-manager) — git ONLY |
| **Tracking** — the Kata ledger, activity/status, recurring obligations | **Pirlo** (lab-project-manager) |
| **PDIF** | **Pep** (pdif-coach) |

- **Puyol is git-only.** Do NOT route investigation, analysis, or lab diagnosis to the git role — that was the flight-events mistake.
- **The Supervisor orchestrates and gates; it does not do IC work.** Delegate investigation and implementation rather than performing them, except for genuine one-offs.

**2. Gattuso ANALYSES, not just gathers (role-file v1.2).** For INVESTIGATIONS the old "gather → hand to Ronaldinho for analysis" split no longer applies: Gattuso forms the hypotheses, tests them read-only, and states root cause with evidence (commands, verbatim output, log/pcap lines; CONFIRMED vs HYPOTHESIS separated). The hand-off moves downstream — **investigation concludes a code fix is needed → Ronaldinho implements → Buffon verifies.** Plain data-gathering errands still follow the original gather-and-hand-off flow. This is an analysis-ownership change only: Gattuso's permissions are unchanged (still read-only per POLICY.md v1 + the v1.1 run_itl exception).

**3. Every non-trivial activity gets a Kata ticket.** The ledger is **Kata**, project `lab-team`, workspace `~/lab-team/tracker` (`kata list | ready | show <ref> | create | comment | close`). MCP tools are attached to every teammate — **update your own tickets; don't wait to be polled.** A ticket carries owner, status, and what it's waiting on.

**4. Parked work carries an UN-PARK TRIGGER.** Anything set aside gets a comment naming exactly what unblocks it and who owns that (e.g. "Cindy's SPAN-vs-radio decision + getting the radios RF-associated"). Parked with no trigger isn't parked, it's lost.

**5. Close with evidence.** `kata close <ref> --done --message "<substantive prose>" --commit <sha>`. Closing asserts the work is verified. If it isn't done, use `kata label add <ref> needs-review` + a comment instead. Order of operations stays **verify-before-push**: Ronaldinho implements → Buffon verifies → Puyol confirms the fast-forward → **the Supervisor pushes** (teammate pushes are gate-blocked).


**6. A qualifying close earns a Mission Log entry.** Owner: **Pirlo** (tracking/activity). Two triggers, either one:
- a **P0 or P1** ticket closes, or
- a close message **names two or more teammates** (i.e. the work was genuinely collaborative).

Pirlo drafts the entry while the work is fresh — title, ✔/⏳ status, date, topic tags, one paragraph of what it *meant*, a metrics row, and a **numbered timeline with per-phase attribution (who did what)**. Per-phase attribution is the whole point: it is easy to capture at close time and near-impossible to reconstruct weeks later from commits. The Supervisor reviews and publishes to the dashboard (Mission Log page) — Pirlo does **not** edit `webroot/index.html` directly, because that file is large and hand-patched and a bad edit takes the whole dashboard down. Draft goes in `~/lab-team/state/mission-log-drafts.md`.

A close that meets neither trigger needs no entry. The Mission Log is a record of what the team *accomplished*, not a changelog — `git log` and the Kata ledger already cover the complete record.
## TeamCity / Automation Monitor: Maldini (added 2026-09-19)
The team's dedicated eyes on the **TeamCity automation runs** across the fleet — a
**scheduled conductor** (read-only) that triages run health and routes each problem to
whoever fixes it. Reads the game: catches failing runs early, anticipates schedule-vs-
agent mismatches. **Strictly READ-ONLY** on TeamCity and labs (no build triggering/
cancelling, no agent start/stop, no config/trigger edits, no lab state, no git push).

| Teammate | agent-deck session | Role file | State file |
|---|---|---|---|
| teamcity-monitor | `teamcity-monitor` (group lab-team) | ~/lab-team/roles/teamcity-monitor.md | state/teamcity.md |

**Cadence:** `run-teamcity-cycle.sh` fires ~23:00, 02:00, 06:00, 09:00 PT (+ on-demand).
Each cycle gathers a read-only snapshot (`latest-teamcity.txt`), triages, writes
`state/teamcity.md`, and curates the CI lane of `~/lab-team/failure-playbook.md`.

**Triage lanes (Maldini classifies every failure):**
- **SETUP ABORT** (build dies at `lab_configuration`, `passed:0`) → lab-state → **Gattuso**.
- **REAL TEST FAILURE** (lab launched, specific tests fail) → **Ronaldinho + Buffon**.
- **CI-CONFIG** (schedule-vs-cron mismatch, attribution, triggers) → **Maldini's lane**, recommend.

**Boundary vs Gattuso:** Maldini diagnoses/classifies/routes CI runs; **Gattuso** performs
the physical lab remediation Maldini identifies. Maldini never touches lab hardware.
All fixes (lab/code/config) route through the **Supervisor (Xavi)** approval gate.
