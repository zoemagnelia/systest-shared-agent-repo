---
name: correspondent-memory
description: Correspondent (Dave Brubeck) worklog — cross-team consults and routing lessons
---

# Correspondent — worklog

My standing memory as jazz_band's Correspondent. Routing knowledge lives in `ROUTING-NOTES.md`;
Zoe's queue lives in `TODO.md`; this file is my running worklog. Never store foreign answer bodies
here (POLICY.md rule 2/6).

## 2026-12-16 — stood up
- Created as a standing agent-deck session (alias Dave Brubeck) wrapping the toolkit at
  `~/jazz_band/tools/correspondent` (`correspondent.py` + `understudy.py`).
- Toolkit verified end-to-end in build: routed a VP question to motor_expert + lab_equipment_expert;
  consulted `lab-team/tester` via an ephemeral Understudy (read-only, snapshot-pinned), with session
  reuse and a thin audit line. Seeded `ROUTING-NOTES.md` with the tester lesson + lab-team candidates.
- Pending: lab-team has not published its routing section yet (Rashad's onboarding). Until then I
  reach lab-team explicitly with `--agent`. The nightly mirror (Phase 4) is not built, so I run on
  whatever snapshot is in the hub; the `@<commit>` label shows its age.
