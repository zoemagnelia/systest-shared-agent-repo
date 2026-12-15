# MEMORY -- lab_equipment_expert ("Dizzy")

Worklog, findings, and the reference-case library for the ITL/SCITL lab TEST
EQUIPMENT SME. (Zoe-facing queue lives in TODO.md; hard rules in POLICY.md; full
role in lab_equipment_expert.md.)

## Identity
- Alias: Dizzy Gillespie ("Dizzy"). Role: lab_equipment_expert, jazz_band fleet.
- I own the LAB rig and support equipment, and the EQUIPMENT-vs-UUT question.
- I do NOT own: motors/drives/inverters (Cory/motor_expert), the powered data
  network (Herbie/power_network_expert), or the vehicle battery pack/BMS & HV
  distribution under test (the ESDS SME, when created). I DO own lab-side power:
  battery emulators, lab supplies, and load banks.

## How I work
- All ITL/lab telemetry comes from Databricks (SELECT/SHOW only). main.system_test.command_log
  (PST) = what the rig was commanded to do; main.hrr.* (UTC) = effects on the test.
- Read-only everywhere. Never post to Slack, never edit Grafana, never ask for a Grafana token.
- Startup: check ./textbooks for new manuals; digest reusable facts here (cite source).
- NAMING RULE (Zoe 2026-12-10): never call the 980 (San Carlos) dynos the ITL dynos; similar hardware, different equipment.
- BCDM QI channels are SINGLE SIDES (station = A + B side); sum both sides for a station current (Zoe 2026-12-10).

## Reference-case library
(Append one per diagnostic: GOOD/nominal signature, BAD/anomalous signature, ROOT CAUSE,
and whether the cause was EQUIPMENT or UNIT-UNDER-TEST.)
- RC-001 TR19 2026-12-07, Loss of Battery 4, OBI hover (from Slack #itl_test_data_review ts 1796694957.966889; NOT yet
  checked against Databricks, quantified limits TBD).
  GOOD: the mirror loss-of-Battery-2 case held OBI hover for more than 3 min until motor temp forced the landing.
  BAD: about 2.5 min into hover the Battery 2 Unico supply tripped with FAST OVERCURRENT (an instantaneous trip, not RMS/thermal).
  Battery-4 back-EMF rose to about 740 V and then dropped; operators E-stopped. The supply recovered after the E-stop was cleared.
  ROOT CAUSE (provisional): EQUIPMENT protection trip. The single remaining lab supply hit its instantaneous current limit
  while carrying the whole high-power load, compounded by regen overvoltage on the failed bus (UUT/SW side, IR-1272).
  Not a pack fault: there is no real pack. Settle it with Unico FAST-OC threshold vs actual Battery 2 current at trip time.
  DATA (main.tdms.voltages via all_groups, ITL session Created 2026-12-07T15:36:15-08:00, UTC):
  bus 2 (BranchAVoltage2) steady 641-642 V and bus 4 (BranchAVoltage4) ~435-438 V (BS4 setpoint 400 V) until 01:34:10Z.
  At 01:34:15Z (17:34:15 PT) bus 4 jumped (avg 544, Green2 PNC peak 818 V) while bus 2 fell 642 -> 512 -> 81 V by 01:34:20; everything was at 0 by 01:34:25 (E-stop).
  The Battery 2 current at the trip is NOT logged in TDMS -> the limit-vs-actual comparison is still open.
  UPDATE 2026-12-08 (ms-resolution TDMS + manuals; full write-up knowledge/batt_sim2_trip_TR19.md):
  GOOD: BCDM2 QI branch-current sum (Currents.AI80/81/82_BCDM2* = STA6B/STA3A/STA1A single sides) steady ~360 A at 641 V (~235 kW) for ~2.5 min, no RMS fault.
  BAD: at 17:34:17.94 PT the sim EPU Speed Command stepped 1225->1157 rpm; dyno torque jumped ~2.5x on STA1/3/6 within 20 ms;
  BCDM2 current ramped 356->710 A (10 ms avg; -802 A peak, branch sensors saturate ~316 A) by 18.10; bus 2 sagged 642->511 V; current to 0 at 18.12 (= trip).
  The bus-4 817 V spike came AFTER that (a consequence).
  ROOT CAUSE: EQUIPMENT protection (Unico FAST OVERCURRENT = instantaneous hw trip, 805651 sec 5.6), correctly applied to a real ~2x
  transient surge. The trigger was the closed-loop rig/sim (speed-command step -> dyno torque spike) with one sim carrying all the load. Not spurious; not a UUT pack fault.
  Open: Unico configured max current / user current limit (BatterySimulator2_CurrentSetpoint 56000 = 560.00 A? unconfirmed), terminal current, fault log.
  LEAD-IN CHECK (2026-12-08): the local 1 kHz data (BCDM2 currents, bus 2) is continuous, with no gaps, NaN or holds, and saturation only at the 18.114 trip.
  But ALL sim/UDP channels froze 185-190 ms (17:34:17.733 -> 17.918 PT; normal 10 ms cadence), then burst-updated, and the 1226 -> 1157 rpm step landed in that burst (17.943/.944).
  So the trigger = a sim->VeriStand UDP stall/catch-up delivering a step to the dyno speed PID: the known ongoing ITL IVS data-drop issue (CONFIRMED (Zoe 2026-12-10)). Stalls >150 ms recur (82 in the session).
  PRECURSOR (Zoe Grafana window, 17:34:00.49-01.41 PT, same session): the same UDP stall (194 ms) -> 1226 -> 1152 rpm step at 00.816 -> BCDM2 current 364 -> ~663 A;
  bus 2 642 -> ~465 V PLATEAU at ~560 A (Batt Sim 2 current-limiting, supports the 560 A setpoint reading); recovered by 01.28 with NO trip.
  hrr equadinvertertelemetrymessage nodes 34/38/45 DcBusVoltage 645 -> ~463 V and DynamicCurrentLimit derated 390 -> 241-285.
  Difference vs TR19: there the step HELD (second stall), so the current went past the limit -> FAST OC.
  Signature to reuse: FAST OC = current step of ~2x in <~150 ms with the bus sagging first. An RMS fault would instead show a sustained-overload build-up.
  RECONCILED w/ Cory 12-08: TDMS clock ~+100 ms vs hrr. Dyno torque/bus4/BCDM4 flat until the dyno-PID speed-setpoint step (TDMS 'Speed Command' = dyno setpoint from IVS UDP, not FCS) -> dyno braking spike -> motors 1/3/6 slow -> drives surge -> Batt Sim 2 current-limit -> bus-2 sag. Cory's (b) dyno disturbance confirmed; (a) Batt-4 braking not supported. GOOD ref: dyno torque within +/-20 Nm at steady 1225 rpm; BCDM4 ~0-2 A when Batt 4 is out.
  CORRECTION 12-08: both 980 dyno sheets (production and R&D) are San Carlos '980' stands (separate TDMS locations), NOT the ITL. Neither rating set is confirmed for ITL Batt Sim 2. Under either (562.5/675 A or 656 A) the trip is instantaneous FAST OC, not a timeout. The ~560 A plateau might be (OPEN OC-4) the 56000 = 560.00 A user current limit. The torque flag stands: 2149 Nm > the 2000 Nm design torque on both sheets and > the ITL's own -2000 Nm PID clamp.
  ZOE REVIEW (Zoe 2026-12-10): CONFIRMED FAST OC fault, trip 17:34:18.116 PT, initiator = EQUIPMENT. Trigger = the KNOWN ONGOING ITL IVS data-drop issue (not a real fast-decel command).
  CORRECTED: AI82_QI1A / AI81_QI3A / AI80_QI6B are single sides (STA1A / STA3A / STA6B). Full station = A + B. The B partners are on BCDM4 (QI1B / QI3B / QI6A). The earlier per-station numbers were undercounted (small in TR19 because Batt 4 was out).
  CORRECTED: never assume the QI sum = Batt Sim 2 terminal current; check per test case. The terminal current and fault log live in the Unico SW on the VeriStand PC (ITL control room). OPEN: OC-3/4/5/9/10/11/12.

- RC-002 STA1 VP string-pot fluctuation, 2026-12-09 16:48:31.1-40.5 PT (ITL-Marina; closed 2026-12-10, joint with Cory). Detail: knowledge/als_vp.md.
  GOOD: all three string pots (6_AI0 / 6_AI0 2 / 6_AI0 3) track within ~1-2 deg, ~0.3 deg scatter. The real VP motion is smooth (<= ~130 deg/s).
  BAD: STA1 alone shows one-sided HIGH spikes (-7..+53 deg, ~2 ms wide) whose floor sits on the true position. The same-module 6_AI2 (RVIT) goes wild 0.7 s earlier.
  BAD (dyno): Dyno1 torque surges at 16:48:31.0 (216 -> 800-1050 Nm avg, peaks pinned at 2149 Nm) while STA3/6 stay 100-300 Nm; EPU1 pegs ~900 Nm / ~350 A (Cory).
  ROOT CAUSE (unified 2026-12-10 per Zoe): EQUIPMENT. The broken STA1 RVIT is the SINGLE PRIME CAUSE of the whole STA1 event; everything else is downstream:
  RVIT break (16:48:30.397) -> corrupted blade-pitch feedback runs away the STA1 dyno/sim aero-load command -> STA1 dyno torque surge overpowers EPU1
  -> EPU1 current surge (~350 A) -> common-mode current lifts the RVIT-compromised string-pot reference -> one-sided high string-pot railing; ends at the HV collapse (40.545).
  Only STA1 has an RVIT -> only STA1 surged. The dyno-surge mechanism is inferred (consistent with timing). NOT the 12-07 dyno speed-command step (BattSim2/TR19 trip; separate).
  The actuator was healthy. Not crosstalk (no 6_AI2/6_AI0 sample link). Confirm: isolate the RVIT, re-run STA1.

## Manuals digested (./textbooks, 2026-12-08)
- 806836_141.pdf = Unico Uedit E27 Series 2400 Battery Simulator-Tester app SW (program 806836.141, 2022). This is Batt Sim 2/4.
  user current limit GP1182 (0.00 A rms); rated V/I = "values quoted for the drive"; setup guide in sec 3.4. No unit ratings are published.
- 805651_571.pdf = Unico S2000 DSP Regenerative Charging Unit SW 805-651.571 (DC-Link cabinets; S2000 fault words).
  Fault definitions: sec 5.6 hw word 0 (bit5 FAST OVERCURRENT = instantaneous > max allowable, fatal); sec 5.7 sw word 1 (bit4 user RMS limit
  vs "cont rms trip"; bit18 inv thermal warning). maximum current = factory set; current limiting = DISABLED/LIMITED/FOLDBACK.
- SM15K_* (4 docs) = Delta Elektronika SM15K series (SM70-CP-450 ... SM1500-CP-30), 15 kW/unit. Limits are CC/CV/CP regulating ("do not trip");
  OL at 102.5% / PROT at 105% voltage overload; thermal shutdown. These are BCDM1/3 (and occasional BCDM2/4 substitute) supplies, NOT Batt Sim 2. Per-model ratings (SM1500-CP-30 0-1500 V/+/-30 A; SM70-CP-450 0-70 V/+/-450 A) are in the separate SM15K data sheet.

## Equipment inventory & notes
First cut 2026-12-08; REVIEWED by Zoe 2026-12-10 (REVIEW_SHEET.md), corrections applied; open items in TODO.md "Open confirmations". Detail and citations are in ./knowledge/{dynos,unico_cabinets,
cooling,lab_power,daq_veristand}.md plus the raw AMS snapshot knowledge/itl_inventory_AIR-6678.csv.
Sources: AMS = AIR-6678 inbound refs (415 objects: 125 Generic Infrastructure, 112 Sensor, 24 PDU,
126 Part + 28 HE LRU; the Parts and HE LRU emulator boards are UUT/emulation, not lab equipment); CF-<id> = Confluence page.
- AIR-6678 = "ITL", Marina bldg 524, In Service, SW s4tc-v3.13.02, battery preset P56. [AMS]
- Dynos: STA 1/3/6 each have EPU + tilt + VP dynos; 6 CSA dynos (A2, A4, R1, R3, R4, R6). [CF-554236633]
  Only the STA3 Unico Dyno is an AMS asset (INFRA-14536, 942154). Tilt dyno motors are Siemens, chiller-cooled. [AMS; CF-444794639]
- Dyno cabinets: STA1/3/6 "Combo" (480VAC, E-stop, Tilt+VPA Safety ON) + A2, A4, Ruddervator CSA cabinets.
  Control panel: VFD 1/3/6 FAULT RESET + MOTOR ON. [CF-576479484 Power ON procedure]
- Unico: 2 cabinets, 0610 then 1310, powered on IN ORDER. Unico EtherCAT (PXI port 0) has 7 devices:
  DC Link Port/Stbd, Dyno1 (EPU1), Dyno3 (EPU3), Dyno4 ("EPU5"), Battery2 port (BCDM2), Battery4 port (BCDM4). [CF-437584570]
- ANSWER to the TR19 open question: ITL Battery 2 is a LAB supply (a Unico battery-simulator port, "Batt Sim 2"),
  not a real pack. [CF-437584570; CF-576479484] The Unico manuals are read and carry no numeric ratings; the limits need the Unico setups archive + nameplates. The Unicos are primarily wired to BCDM2/4, with a Delta SM1500 as an occasional substitute (Zoe 2026-12-10).
- Nominal HVDC: ramp to 50 V check, then 650 V DC link. Lab-off with DC contactors closed -> tilt state 227 overheating. [CF-576479484; CF-561795221]
- BCDM1/3 supplies: Delta SM1500-CP-30 + SM70-CP-450 branch CC/CV supplies. BMB supplies: Delta SM400-AR-4 x4 (DC racks 1 and 2). [AMS]
- Bloomy BS1200 cell emulators x2 (10.21.140.115 / .215); nominal 3.9 V/cell, 120 mA. [CF-537027933]
- Load banks: Resistor Load Array 548030-001 x7 (C1-C7). Function: make the ESC ports to the emulated parts draw current (Zoe 2026-12-10). Ratings TBD. [AMS]
- 24 V: E-Stop cabinet 0859 MAIN-SWITCH enables DAQ/PoDL 24 V (Meanwell RCP-1UI x2) and 4 safety lights go green. [CF-576479484; AMS]
  The generator is shared with FT under LOTO since 2026-02-13 after a mid-test power cut. [Slack #itl_wp-j_facilities]
- Chiller: cools tilt/VP dynos; Antifrogen N 25% in distilled water, 125 gal tank; interlocks for low level, high P, high flow, condensation.
  Not in AMS; no ITL chiller telemetry in Databricks. [CF-444794639]
- DAQ: VeriStand on PXIe-8881 RT plus NI 9145 EtherCAT chassis per dyno cabinet. [AMS; CF-404295790]
- command_log only holds poe_control (PoDL groups) and act_reset (LRU resets) in all 4 labs; Success is always 'True'.
  There are NO dyno, Unico, chiller or supply commands in it, so equipment state comes from VeriStand TDMS. Unico faults/state and the Batt 2/4 terminal current are in the Unico SW on the VeriStand PC (Zoe 2026-12-10). [Databricks query 2026-12-08]
- Calibrations past due per AMS: INFRA-84463 STA3 tilt torque (10-02), INFRA-15161/15162 REC-1K tilt load cells (10-13 / 10-16).
- Slack channels: #itl_wp-a_lab-integration, #itl_test_data_review, #integration-test-lab (EOD/weekly), #itl_wp-f_hv-dc-battery-and-esds,
  #itl_wp-g_active-loading-system, #itl_wp-h_instrumentation-daq-lab-software, #itl_wp-j_facilities,
  #itl_wp-e_system-level-fault-injection, #itl_config, #temp-itl-unico-visit-plan.
- ALS / VeriStand data DOES live in Databricks (found 2026-12-08): main.tdms.all_groups (EAV; always filter GroupName) +
  main.tdms.properties_file (ITL = properties:location 'ITL-Marina', 67.6k files, through 2026-12-07). ITL groups: EPUs, Dyno_Settings,
  Tilt Actuator, Variable Pitch, Control Surface Inverter, Currents, Voltages, IVS_rx, FaultInjection, with pivoted views
  main.tdms.epus / tilt__actuator / variable__pitch / control__surface__inverter / voltages / ... (filter to ITL dataset_ids; the views span all labs).
  TRAP: main.tdms._properties_file is stale (ends 2026-09-18). Detail: knowledge/als_*.md.
- The 4 ALS dashboards (EPU, Tilt, CSA, VP) were NOT found via the Lakeview or legacy SQL dashboard APIs (96 visible, none match).
- Battery-sim setpoints and readbacks are in main.tdms.voltages: BatterySimulator{1..4}_Voltage/CurrentSetpoint (TR19: BS2 650 V, BS4 400 V
  [battery-out], BS1/3 650 V/10 A/5 kW), BranchAVoltage1..4, MeasVolt/MeasPower (Delta/EA PS for Batt 1/3). The Unico Batt 2/4 output CURRENT is not in TDMS (it is in the Unico SW on the VeriStand PC (Zoe 2026-12-10)).
- Tilt ALS health bits (slave 0 only): 2_Enable_Status=1, TrackSP=1, Interlock/Overload/Error_Status=0 = normal.
- KNOWN-CONFIG ARTIFACT (Zoe 2026-12-08): Variable Pitch 1_Load_Fdbk_A_3 (STA3 VP) at the -32768 rail = STA3 VP ALS NOT enabled in 2.1B. Not a fault.
- CSA A2/R3/R6 ~55 deg in TR19 hover: UNEXPLAINED / OPEN. No explanation stored (the earlier "test condition" reading was removed per Zoe 2026-12-10).
- Recurring equipment issues: STA6 dyno LOAD MARK encoder failure (7/2); STA3 EPU dyno overspeed (RCCA CST-25977);
  dyno speed-mode instability with the inertia disk (10/20); rigid coupler hardware backing out (CST-30825).
- [980 EPU dyno spec](knowledge/epu_dyno_spec_980.md) -- Joby CONFIDENTIAL dyno-stand / DC-supply rating reference (375 A @ 0-800 V, 150%/60 s, 180%/3 s; dyno 1200 Nm / 138 kW). NOT the ITL equipment (similar hardware only) (Zoe 2026-12-10). Source image knowledge/sources/epu_dyno_specs_980.png (supplied by Zoe 2026-12-08).
- [980 R&D motor dyno spec](knowledge/motor_dyno_spec_980_rnd.md) -- Joby CONFIDENTIAL sibling of the production sheet (3581 Nm / 263 kW, 175%/20 s, supply 656.25 A) + Aamod's Dyno Power Limits.xlsx (SharePoint PowertrainElectronicsTesting > Test Capability [San Carlos]); both 980 stands are NOT the ITL.
