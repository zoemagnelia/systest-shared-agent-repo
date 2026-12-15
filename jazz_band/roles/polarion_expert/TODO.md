# Duke Ellington (polarion_expert) -- TODO (Zoe queue)

Open items Zoe is tracking for this agent: tasks Zoe has queued for it, and anything that
needs Zoe's attention (a decision, confirmation, access, input, or approval). Worklog,
findings and references stay in MEMORY.md -- this file is just the queue Zoe reviews.

Format -- one item per line, newest first:
- [ ] (YYYY-MM-DD / by <who>) <the task or the ask> -- <why / context / where detail lives>

When done, check the box [x] and keep the line for history. For a diagnostic finding, also
add a reference case to MEMORY.md.

## Open
- [x] (2026-12-14 / by Zoe) [done 2026-12-14] Investigation triage RE-ASSIGNED from me to Quincy (orchestrator). I'm now Polarion routing + dispatch only; triage/latest.json = routing table, not the investigation board. See Scope boundary in polarion_expert.md.
- [ ] (2026-12-08 / by Duke) [blocked] TR19 still open: (a) S4SYSV-3103 uncommanded HV collapse at 16:43:08 PT on 12-07 (11/12 QIs 1003, Batt1Fail, dark to ~16:50; teardown cmd not until 16:48:21) -- cause unknown, was it also an E-stop?; (b) a MAC-state source (FCC MotorCondition1-6 NULL all session) for 3103/4005.
- [x] (2026-12-08 / by Duke) Decide whether to open a separate item for the UNEXPECTED Battery 2 fault at ~17:34:18 PT during TR19 S4SYSV-4005 (Batt 4 test) -- possible fault-isolation anomaly; no SME mapped for battery/ESDS. Duke recommends yes (Polarion is read-only for Duke, so Zoe or the test team would open it). CLOSED 2026-12-09 by Zoe: the Battery 2 fault was root-caused and closed as CORRECT equipment protection (Batt Sim 2 / Unico instantaneous FAST OC; bus sag an effect of a sim/dyno-driven drive surge), investigated by Dizzy (lab_equipment_expert) with Cory. No separate Polarion anomaly item needed; residual Unico nameplate/setups confirmation tracked under Dizzy's [blocked] item.
- [x] (2026-12-08 / by Cory via Duke; RESOLVED 2026-12-08 by Zoe) TR19 S4SYSV-4005: what happened at 17:34:18-24 PT on 12-07 -- Battery 2 faulted unexpectedly, operators E-stopped the lab, recording stopped 17:34:24.7 PT, tail never recorded. (3103 HV collapse + MAC-source sub-questions moved to their own item.)
- [ ] (2026-12-08 / by Zoe) [active] TR19 (S4SYSV, ITL): pre-verdict review -- Zoe approved 2026-12-08; S4SYSV-3103 + S4SYSV-4005 dispatched to Cory (early look, no Polarion result yet); Cory reported 2026-12-08: 3103 consistent (MAC unconfirmed; 00:43 UTC HV collapse unexplained); 4005 partly consistent (1004 deviation, cruise <5 min, peer-side 1003 at 01:34:18 unexplained) -- final 4005 read blocked on Grafana access. S4SYSV-6931 (IFPCS SLR) left UNASSIGNED. Dashboard: triage/latest.json.
- [ ] (2026-12-04 / by Zoe) Have the SME agents consider each test case's VERIFICATION CRITERIA during data review -- pull the case's verification criteria from Polarion and include/point to them in the dispatch, so Cory/Herbie check the data against the pass criteria, not just pass/fail consistency.
- [x] CLOSED 2026-12-10 (closed by Zoe): (2026-12-04 / by Duke) Assign review owners for the UNASSIGNED subsystems in the latest triage -- no agent is mapped for Flight Sensors (nav/air-data), Control Law/CLAW, IFPCS SLR, or Pilot Inceptors; ~20 cases are unrouted pending owners. (live list: triage/latest.json "unassigned") -- RESOLUTION: deferred -- these subsystems will be assigned review owners as Zoe adds the corresponding SME agents (Flight Sensors, CLAW, IFPCS, Pilot Inceptors are all planned new roles). Not a gap to chase; it resolves as the fleet grows.
- [x] (2026-12-04 / by Duke; CANCELLED 2026-12-04 by Zoe) S4SYSV-4176 Propulsion Motor Phase Open -- no data will ever be produced for this case; do NOT track or dispatch. (was HELD not-run)
