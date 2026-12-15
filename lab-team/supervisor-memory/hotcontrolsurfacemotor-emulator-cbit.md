---
name: hotcontrolsurfacemotor-emulator-cbit
description: "The #1 live automation \"failure\" (toolQualifiedConditionChecker / HotControlSurfaceMotor cBIT) is a known control-surface-EMULATOR bug S4TC-95271, concentrated in full_system_ci; + the dashboard suite_breakdown column"
metadata:
  node_type: memory
  type: project
  originSessionId: 91428b58-db42-452e-a2db-5769170795c4
  modified: 2026-11-12T21:10:25.658Z
---

**The top live automation failure mode is NOT a product fault — it's a control-surface-emulator defect.** `ToolQualifiedConditionCheckerVerificationFailed` → underlying `HotControlSurfaceMotorHighSeverityCheckNominal` (and MediumSeverity), `status = eTestReportingFailure`, `sender_node_id = Aileron.1-4 / Ruddervator.x`. It's a **reporting** failure across ALL emulated control surfaces at once, firing on the NOMINAL baseline — the signature of an emulator/instrumentation issue, not a real thermal fault.

**Ticket: [S4TC-95271](https://jira.na.joby.aero/browse/S4TC-95271)** "HE: Temperature cBITs of Ailerons and Ruddervators" — Bug, High, Unresolved, **Team=Hardware Emulation, reporter=Rashad (you), assignee=Enrique Alvarez**. Seen on ITL/SCITL1/SCITL2/CRITL, V3.12 + V4. So it's a known filed HE bug; treat these cBIT fails as expected emulator noise.

**Which tests actually fail it:** overwhelmingly the **`full_system_ci.no_reposition`** full-system CI baseline (it sweeps every control surface in one pass) — ~294 of 329 occ (critl 150/150, scitl2 139). The ~27 individual `s4sysv_*` scenario hits are each a one-off single occurrence, not systematic. So "all tests fail it" really = "the one full-system CI run that checks all surfaces."

**Dashboard suite_breakdown column (shipped 2026-11-12):** added a **Suite** column to the Failure Modes tab (:2900 → Test Automation → Failure Modes) separating each mode by scenario family: **s4sysv** (per-scenario safety tests), **fsci** (full_system_ci baseline), **saas**, **setup** (provision), **other**. Lets you see e.g. toolQualified = 57 S4SYSV · 301 FSCI at a glance (FSCI-heavy = emulator/CI noise; all-S4SYSV = real per-scenario break, like the CMessage family). Producer = `conductor/teamcity-monitor/export_failure_modes.py` (`_suite_of()` + `suite_breakdown`/`suite_totals` in failure-modes.json; conductor-synced, edit LIVE copy per [[conductor-sync-live-to-repo]]); renderer = `webroot/index.html` `fmSuiteMix()`. Column is non-sortable (value is a breakdown).

**STILL OPEN (offered, not done):** reclassify the HotControlSurfaceMotor family as known emulator noise linked to S4TC-95271 and pull it out of "Real breaks" (it currently counts as 27 real-break tests, inflating the headline). See [[sig11-cmessage-decoder-crash]] for the parallel TOOL_CRASH bucket pattern. Related: [[s4sysv-holistic-status]], [[s4sysv-classification-readiness]].
