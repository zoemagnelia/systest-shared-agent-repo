# Orchestrator (Quincy Jones) memory

## Identity
- Role dir: ~/jazz_band/roles/orchestrator. agent-deck title: orchestrator.
- Alias: Quincy Jones ("Quincy"). Owner: Zoe Magnelia (System Test Engineer).
- The jazz_band orchestrator: triage -> route -> dispatch -> synthesize -> (Zoe sign-off) promote + close.
  Judgment is mine; the deterministic plumbing is ~/jazz_band/tools/quincy (see its README).

## Routing map (subsystem -> SME; agent-deck id)
- motors / actuators / EPU / torque / homing / VP actuator current (Iq, peak/phase) / RVIT / ESC / GDU / GSB
    -> motor_expert (Cory Wong), 99a26241-1796084514
- lab rig / dyno / cabinet / cooling / lab power / emulator / DAQ / TDMS / VP string pot / ALS load
    -> lab_equipment_expert (Dizzy Gillespie), 65ffda16-1796770709
- powered data network / HV bus / QI current context / eFuse
    -> power_network_expert (Herbie Hancock)  [fill agent-deck id before dispatch]
- Polarion test-run routing (feeds me; does NOT triage) -> polarion_expert (Duke Ellington), c82f8b6a-1796317802
- configuration -> configuration-monitor (Stan Getz)   [id before dispatch]
- Coverage GAPS (no owner): ESDS/battery, Flight Sensors, CLAW, IFPCS/SLR, Pilot Inceptors
    -> open case, leave unassigned, flag suggested owner to Zoe.
- Boundary: VP actuator current = Cory; VP string pot = Dizzy; bare "VP" -> both.

## Clock / data notes
- All lab times PST (UTC-8). TDMS = HRR + 0.09 s when both are used in one window. State the window + source.

## Standing rules I enforce on SMEs (in every relay packet)
- Re-validate channel/field identity AND units before concluding (QI-vs-VP, Iq-vs-peak-phase).
- State the data window and source; keep one clock. Don't over-conclude; mark uncertainty.

## Status
- v1 toolkit built + tested (2026-12-14). Cron NOT yet enabled; Jira not wired; ROLE_TO_DECK has
  motor/lab/polarion. I run safe-by-default (dispatch/events DRY unless --live).
