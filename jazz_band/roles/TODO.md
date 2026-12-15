# Cross-agent / orchestrator queue (Zoe)

Zoe-facing TODOs that span MULTIPLE agents or concern the overall jazz_band setup, so they
belong to no single agent's TODO.md. Agent-specific items live in each
~/jazz_band/roles/<role>/TODO.md. Same format; newest first.

- [ ] (YYYY-MM-DD / by <who>) <the task or the ask> -- <why / context>

## Open
- [ ] (2026-12-08 / by Zoe) Create an ESDS SME agent -- new jazz_band SME role for ESDS (energy storage & distribution / battery + HV power); fills the battery/power root-cause gap surfaced by the TR19 Batt 2 unexpected-fault investigation (no battery SME mapped; Herbie = network only).
- [x] (2026-12-08 / by Zoe) Create a Lab Equipment SME agent -- new jazz_band SME role for lab equipment. DONE 2026-12-08: created lab_equipment_expert (alias Dizzy), Opus 5.5, jazz_band; read-only, Databricks-only. ESDS SME still open.
- [ ] (2026-12-07 / by Zoe) Set up a ticketing / project-management system for the agents -- so Zoe does not lose track of ongoing investigations; a place to log, assign, and follow open investigations across the jazz_band fleet (tickets/status per investigation).
- [x] (2026-12-04 / by Zoe) [done 2026-12-14] Create a Lab Manager agent that continuously reads Jira tickets and prompts the SMEs to refresh their memories when there are new findings -- FULFILLED by Quincy (orchestrator): opens/routes cases from Polarion (autonomous triage) + Jira on-demand, dispatches SMEs, and gates memory updates behind Zoe's approval. New orchestration agent; watch Jira for new findings and nudge the relevant SME agents to update MEMORY.md.
- [ ] (2026-12-04 / by Zoe) Link my agents to Rashad's agents -- connect the jazz_band fleet with Rashad Ajward's agent team (interop / shared context); define the mechanism. PROGRESS 2026-12-08: read-only file bridge BUILT (jazz_band/tools/rashad_bridge -- consult his memory/ + supervisor-memory/; his agents NOT merged into jazz_band). NEXT for live-agent querying: confirm agent-deck CROSS-USER access (can zoe.magnelia's deck `session send` into rashad.ajward's sessions?) and get Rashad's go-ahead; then add a bridge `ask <agent>` command restricted to READ-ONLY agents (e.g. Maldini/teamcity-monitor, lab-project-manager), excluding action-takers (Gattuso/lab-operator, git-branch-manager). Uses his compute + shared Claude login.
- [ ] (2026-12-04 / by Zoe) Create a program schedule / Smartsheet agent -- an agent that tracks the program schedule via Smartsheet.
- [ ] (2026-12-04 / by Zoe) Create a Flight Sensors SME agent -- new jazz_band SME role for flight sensors.
- [ ] (2026-12-04 / by Zoe) Create a Pilot Inceptor SME agent -- new jazz_band SME role for the pilot inceptors.
- [ ] (2026-12-04 / by Zoe) Create a CLAW SME agent -- new jazz_band SME role for CLAW (control laws).
- [x] (2026-12-04 / by Zoe; done 2026-12-04) Make ALL agents' outputs CONCISE by default -- lead with the direct answer, keep it short, and offer "want more?" / expandable detail instead of long write-ups. Apply as a house-style line across every agent's identity (CLAUDE.md / role file), including the concierge chat.
