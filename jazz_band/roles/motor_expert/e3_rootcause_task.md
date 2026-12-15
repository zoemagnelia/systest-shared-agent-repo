# Task: e3 homing timing deep-dive + HOLISTIC root-cause summary (use ALL sources)

CONTEXT (from your prior Databricks analysis of hrr155a = ITL air blue net, 2026-11-24):
- Variable-pitch homing on all 12 inverters (e1-e6, lanes A/B), state seq 101->196->197->198->200, no faults.
- Set 1: 2026-11-24 22:22:16-22:26:05 UTC ("sst" current db). Set 2: 23:09:16-23:11:05 UTC ("old <= 2026-1125" db).
- Key finding: e3 homing took 2.5 s (Set 1) vs 3.9 s (Set 2); e3 196-phase dwell 1.1 s vs 2.4 s. Others within 0.2 s.
  Post-homing pitch commanded ~50 deg (Set 1) vs ~25->~5 deg (Set 2).
- Telemetry: Databricks main.hrr (workspace https://joby-aviation-main.cloud.databricks.com, PAT ~/.config/databricks/token.txt). READ ONLY.

PART 1 - Dig into the e3 timing difference (Databricks):
- Pull e3 (both lanes A/B) in detail for BOTH windows: 196/197/198 state durations, Iq current, encoder position/velocity, any health/status/latch bits, start position, and anything that differs during e3's 196 phase.
- Determine WHAT made e3's first homing phase ~1.3 s longer in Set 2 (e.g. slower approach, more travel to the hard stop, current limiting, a retry, different start position, thermal). Compare e3 against the other inverters to see if it is an e3-specific trait.

PART 2 - Cross-source context (use EVERY source you have, READ ONLY):
- Slack (connector): search #software-mbd-motor-control, #epu_root_cause_investigations, #itl_test_data_review, #itl_wp-a_lab_integration, #s4tc_v3 around 2026-11-24 for this test / hrr155a / EPU / inverter homing / e3.
- Confluence (wiki.na.joby.aero, ~/.config/confluence/pat.txt): find the variable-pitch / inverter HOMING procedure and the expected homing time / sequence / spec.
- SharePoint (Microsoft 365 connector): search motor-control / propulsion-effector / homing specs or test reports.
- Jira (jira.na.joby.aero, ~/.config/jira/pat.txt): any tickets referenced in those Slack threads or about inverter homing timing / e3.

PART 3 - Synthesize, answering exactly:
1. WHAT happened (grounded in telemetry).
2. WHY - the best root-cause explanation for the e3 timing difference, tying telemetry to any spec/discussion found.
3. Whether it is EXPECTED (per the homing spec/procedure + discussion) or anomalous and worth flagging.
Cite sources (catalog.schema.table, Slack msg + channel/date, Confluence/SharePoint page title, Jira key). If a source has nothing relevant, say so explicitly. Be concise but complete. READ ONLY -- never post to Slack or edit anything.
