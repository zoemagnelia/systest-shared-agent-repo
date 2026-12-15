# ITL Actuator Load Stands (ALS): common data path (2026-12-08, Dizzy; UNREVIEWED)

## Dashboards: NOT found in Databricks
- GET /api/2.0/lakeview/dashboards (all pages, this PAT): 96 dashboards; none matches ITL / ALS / load stand / dyno.
- GET /api/2.0/preview/sql/dashboards?q=ALS and ?q=ITL: 0 results.
- The only "ITL EPU ALS integration" reference I've seen is a link in Slack #itl_test_data_review (2026-12-07 thread)
  to a non-Databricks dashboard (uid c34294f3-...). I did NOT open it (POLICY). Its query variables name the
  "LABS-DI hrr JAS4-1 sst" and "LABS-DI TDMS_1" datasources, which match the Databricks tables below.
  So no dashboard id can be cited. Every fact below cites table, column and query instead.

## Backing data (Databricks, SELECT only)
- Raw (tall/EAV): main.tdms.all_groups (DatasetId, GroupName, ChannelName, Timestamp [UTC], Value VARIANT).
  The view comment says ALWAYS filter by GroupName. Source: ingest_raw.tdms4.bronze_all_groups7 (+_zb). [SHOW CREATE TABLE]
- File metadata: main.tdms.properties_file (dataset_id, s3_url, properties VARIANT).
  ITL files have properties:location = 'ITL-Marina'; specimen_id is 'ITL' / 'ITL-debug' / 'Mini-ITL-debug';
  PXI IP 10.21.132.32; files sit in s3://ft-di-telem-daq/tdms/. Count: 67,596 ITL files, latest 2026-12-07 15:36 PT.
  - TRAP: main.tdms._properties_file (underscore) is a STALE snapshot ending 2026-09-18. Use main.tdms.properties_file.
- Channel metadata: main.tdms.properties_channel (properties:`System Path`, :Unit). The System Path ties each channel to
  its VeriStand source (an NI 9145 slave on EtherCAT Master2, a calculated channel, or a UDP Rx packet from the sim).
- ITL TDMS groups (each present in every ITL file): EPUs, Dyno_Settings, Tilt Actuator, Variable Pitch,
  Control Surface Inverter, Currents, Voltages, IVS_rx, FaultInjection (subset of files).
- Pre-pivoted views: main.tdms.epus, .dyno_settings, .tilt__actuator, .variable__pitch, .control__surface__inverter,
  .currents, .voltages, .ivs_rx, .faultinjection. TRAP: these views pivot by GroupName across ALL labs.
  Filter dataset_id IN (properties_file WHERE location='ITL-Marina').
  main.tdms.unico__motor / unico__power__supply are NOT ITL groups. They belong to the 980 dyno (CONFIRMED (Zoe 2026-12-10)); the 980 equipment is similar but is NOT the ITL dyno.
- Sim side: main.tdms.ivs_rx (prop1..6_torque_load / _tilt_torque_load / _pitch_plate_load, from the IVS) and
  main.hrr.* on recorder hrr-0001125e (simulation net).

## 9145 slave -> station mapping (OPEN OC-33: INFERRED, confirm later)
From System Path vs the Confluence cal page CF-561793631 chassis list (slave n = chassis n+1):
slave 0 = STA1 tilt/VP, slave 2 = STA3 tilt/VP, slave 6 = STA6 tilt/VP; slave 1 = A2, slave 3 = A4, slave 4 = R1/R3, slave 5 = R4/R6.
TDMS channel suffixes: none = first slave listed, " 2", " 3", " 4" = the next ones (per-channel System Path in properties_channel is authoritative).

## How the stands are commanded
- NOT via command_log. main.system_test.command_log only holds poe_control/act_reset (checked again 2026-12-08).
- Loads are closed-loop in VeriStand. The IVS sim sends UDP "TorqueLoadCommand" packets (e.g. prop3_tilt_torque_load,
  aileron2_hinge_moment). VeriStand sends Load_SetPoint/gains "To FPGA" on the 9145s; the FPGA returns
  Load_Cmd / Load_Fdbk_A / Error / PID_Output / status. EPU dynos use VeriStand PID models Home_Built_PID_lead_64_EPU{1,3,6}
  that drive the Unico. [main.tdms.properties_channel, dataset 00d0d415-4ba7-49ea-ac9e-4d9ed6e4339d]
- The operator enables stands on the control panel (VFD MOTOR ON, Tilt/VPA/CSA Safety ON). See dynos.md.

## Reference session used for nominal values
ITL file set Created 2026-12-07T15:36:15-08:00 (53 files, e.g. 00d0d415-...), TR19.
"Nominal" = 2026-12-08 01:32:00-01:34:10 UTC (OBI hover, before the 17:34:15 PT trip).
These are ONE session's values, not limits.
