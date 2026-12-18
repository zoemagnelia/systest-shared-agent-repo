# Correspondent Routing Notes (learned)

How I choose which **foreign** team/agent to consult. Seeded from the hub `routing-map.json` and
from the mirror's layout; **refined from real consults**. Suitability is EARNED — I update this after
each consult. I never store foreign answer bodies here — only who-to-ask-for-what.

Legend — confidence: `high` (consulted, good fit) · `med` (plausible, light evidence) ·
`cand` (candidate from the mirror, not yet consulted).

---

## lab-team   (no published routing section yet — reach with `--to-team lab-team --agent <agent>`)

| topic / task | best agent | confidence | last seen | note |
|---|---|---|---|---|
| real-lab test process; validation gating; who approves a lab test | `lab-team/tester` | high | 2026-12-16 | clear: user approves + lab-project-manager coordinates (BUSY flag); cites role + memory; won't act live |
| lab scheduling / reserving a lab / BUSY-flag ownership | `lab-team/lab-project-manager` | high | 2026-12-16 | right agent: owns BUSY/IDLE bookkeeping + handoff to git-branch-manager; but bundle is memory-only (no role/policy), so it answers from dated practice and defers release authority to a human (Rashad) — say so when relaying |
| live current BUSY/IDLE state of a lab | (none — snapshot can't) | — | 2026-12-16 | any Understudy lacks live state; needs the real lab-project-manager / Rashad via Zoe |
| teamcity automation reservation windows | `lab-team/lab-project-manager` (also `lab-team/teamcity-monitor`) | med | 2026-12-16 | lab-project-manager memory covers the windows; teamcity-monitor not yet asked about windows specifically |
| writing/fixing the code under test | `lab-team/software-developer` (a.k.a. developer) | cand | — | tester reports results to developer; never edits the fix itself |
| branch/worktree state of a lab; git hygiene | `lab-team/git-branch-manager` | cand | — | owns branch management; labs can sit on unexpected branches |
| CI / TeamCity build + test status; triaging failed builds by type | `lab-team/teamcity-monitor` | high | 2026-12-17 | right agent: cites its role file + memory with examples; classify/recommend only; memory is ~438KB and it reads it by search, so newer details may be missed |
| fixing the physical lab when a build aborts during setup | `lab-team/lab-operator` (Gattuso) | med | 2026-12-17 | teamcity-monitor redirects lab remediation here; not yet consulted directly |
| running the lab rig / operating equipment | `lab-team/lab-operator` | cand | — | from mirror roles/ |
| PDIF process coaching | `lab-team/pdif-coach` | cand | — | from mirror roles/ |

**lab-team agents seen in the mirror** (bundle locations for `--agent`):
- `roles/<name>.md`: developer, lab-operator, pdif-coach, teamcity-monitor, tester
- `memory/<name>.md`: git-branch-manager, lab-operator, lab-project-manager, pdif-coach,
  software-developer, teamcity-monitor, tester
- `lab-team/lab-project-manager` has **memory only** (no `roles/` file) — answers are practice-from-memory, flagged stale-prone.
- A good bundle is usually `lab-team/roles/<agent>.md,lab-team/memory/<agent>.md` (the CLI discovers
  these automatically when you pass `--agent`).

---

## How to use this file
- **Before routing:** read the table for the topic; a learned `high`/`med` mapping beats a keyword guess.
- **After a consult:** add or update the row — right agent? redirected? out of scope? — bump
  confidence, set the date. Keep it to routing meta-knowledge; never paste the answer.
- **New team onboards:** add a `## <team>` section; once they publish a routing section in the hub,
  `route` will match it automatically and these notes just refine it.
