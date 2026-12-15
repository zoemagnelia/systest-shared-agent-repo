---
name: pdif-skill-project
description: "The PDIF-repo-management Claude skill built for the user, and key PDIF domain facts"
metadata: 
  node_type: memory
  type: project
  originSessionId: d7c0259e-02ad-4585-a822-7144974e0a87
  modified: 2026-09-09T05:42:03.379Z
---

On 2026-09-05 we built a personal Claude skill at `~/.claude/skills/pdif-repo-management/` on [[dev-box-systest-dev01]] (SKILL.md + MEMORY.md + references/{domain-model,recurring-tasks,tool-cheatsheet,auth-setup}.md). It was built agentically via [[agent-deck-usage]] with the user supervising. Purpose: help an ITL engineer reconcile the PDIF Repo after design changes — do-it-for-me or coach-me.

Key PDIF domain facts (verified against SVOps `pdif_tools` source):
- A **design PDIF** lives in the monorepo at `Joby/Tools/act/design_pdif/**` (git-governed). The **PDIF repo / ACT Central** holds live per-LRU instances by partition+tag+USID. ITL keeps **override/maintenance PDIFs** there.
- **v3 overrides are all-or-nothing per instance**: design-owned vars (e.g. `InputResolverFeedbackLowerLimit`) ride along inside ITL's override next to maintenance-owned vars (e.g. `OutputPositionSensorOffset` under type `VpCalibrationDataType`), so they go stale when design changes. v4 fixes granularity.
- The safe write command: `pdif_repo_client --pdif_change --merge_yaml <patch.yaml> --pdif_partition <p> --association_tag <tag> --target_lru <LRU>`. **Critical gotcha:** the patch YAML's top-level key IS the write-target tag; `--association_tag` only selects the GET/merge base. Merge = patch wins, repo fills the rest, then a diff PDF + type-`yes` confirm gate.
- Conventions: partition `flight-test`, tag `itl`, LRU `Category.Position` (e.g. `QuadInverter.1A`). Canonical example = PR git.na.joby.aero/Joby/Joby#63675 (S4TC-93820).
- Creds are now set up (portal → SCP'd `/home/shared/rashad.ajward.auth.py`). **Rashad's normal ACT token is READ-ONLY** — GET works, PUT returns 401. Writes need a separate **write-authorized ACT token**; `CredentialManager` ignores env/`--api_token` when the SCP file has a token, so the read-around is `~/pdif_dryrun/put_with_token.py <pos>` (shows diff, `yes` gate, PUTs). The write token is saved on the box at `~/.config/pdif/act_write.env` (chmod 600; `ACT_WRITE_TOKEN=...`) and auto-loaded by that script — no re-entry needed (env var overrides the file if set). First real reconcile done 2026-09-08/09: EVC config on ITL VSC1/2/3 (see the skill's on-box MEMORY.md log for the offset gotcha `-124815.19` and the `_SN08_` design entries). Repo write only — hardware needs `act load` to apply.

Shortcut: **`pdif_coach`** (script at `~/.local/bin/pdif_coach` on the box) drops into a plain `claude` session preloaded to use the skill, with `~/svops/bin` on PATH and the confirm-drift/diff-review/no-write-without-yes rules in the opening prompt. Optional arg = paste the request: `pdif_coach "Arpan: MDC scitl2 remote stale..."`. Plain claude (not agent-deck) because PDIF creds are interactive (user types SSO password + final 'yes'). Also **`pdif_coach_deck`** (same at `~/.local/bin/`) = the agent-deck variant: `agent-deck launch $HOME -c claude -g pdif -m <same prime>` → tracked/forkable session in group `pdif`; attach via `agent-deck`.

Human-readable guide: **`pdif_repo_guide.html`** (self-contained HTML with inline SVG diagrams) — big-picture 3-sources model, design-PDIF-vs-override explainer, glossary, reconcile flow, how to use the coach, tools, links, and the VP/MDC case studies. Local at `C:\Users\rashad.ajward\Claude\pdif_repo_guide.html`; on the box at `~/.claude/skills/pdif-repo-management/pdif_repo_guide.html`.

Next planned: use the agent-deck **conductor** for a real tri-agent (supervisor/implementor/tester) run, e.g. an implementor that uses this skill to do a reconcile and a tester that verifies.
