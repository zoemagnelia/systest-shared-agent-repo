#ITL-instructor Memory

Durable facts ITL-instructor accumulates: how the Integration Test Lab is run (procedures, roles,
setup, safety, workflows), plus recurring questions/answers (FAQs).
Last updated 2026-12-01. Sources: Handbook JBM08241 Rev A (SharePoint, read 2026-12-01; Rev date "RD-TBD", copies uncontrolled),
./reference/lab_itl_checklist.json (v1.1, 2026-07-13), Slack #integration-test-lab, #itl_test_data_review, #itl_test-planning (skimmed; note actual channel name is `itl_test-planning`).
Credentials appear in the source docs/checklist -- NEVER copy them into training material or memory.

## Lab overview (Handbook 1.x)
- Marina ITL = SCITL-style full network + real hardware: 4 real BCDMs, 3 real propulsion systems (stations 1, 3, 6) on dynos, 6 control-surface actuators (ailerons 2/4, ruddervators) with load dynos. Other stations emulated/simulated.
- Dynos give propeller, tilt, variable-pitch and aero loads. Flight simulator (IVS) only sets sensor data and load levels; independent of flight control algorithms.
- Fault injection: PoDL (open/short), eFuse (in ESC; power/data/both), Inverter GUI, Motor & Resolver FI, HV PNC contactor, DC link contactor, TP (tuning parameter) FI.
- Modes: 2c = automated (inceptors disabled, VSC emulated); 4c = manual piloted (aircraft MDC, Garmin, VSC, inceptors). Preset = SLL preset name. Start: `llab --stage 1 ...`; stop: `llab --stage 4 ...` on Sim PC (alias to lab-automation/run_itl.py).
- Slack-reported config changes (stations swap between gas spring/hydraulic brake; emulated stations vary) -> always confirm the day's lab config (ams-update / #itl_config) before testing.

## Roles (Handbook Table 1-1)
- Responsible Test Engineer: owns campaign (PTR/CTR/TRR, data review, stakeholders).
- Responsible Test Equipment Engineer: lab readiness, config mgmt, safety, calibration.
- Test Director: coordinates execution; accountable for correct lab config for the day; responsible for test case success, team coordination, SAFETY; HAS AUTHORITY AND RESPONSIBILITY TO STOP TESTING; drives data upload/review; keeps Jira + Polarion and daily test log current.
- Test Technician: daily assignment; required for stand checkout, bring-up, execution (required for ITL).
- Test Pilot / Pilot-in-the-Loop: flies the test case, fills Polarion info, announces FTA/DG actions (checklist).
- Lab Software Update operator: loads builds with `act load` (checklist).

## Safety (Handbook 2.x)
- HV > 60 V DC enabled = high-risk state. ITL runs ~650 V, sometimes >700 V. Two people onsite at all times when HVDC enabled. LOTO + HV training required before working in lab.
- Veristand voltage sensors are source of truth for HV state when deployed.
- Stack lights (green/amber/red = risk 0/1/2+); horn sounds when voltage goes <19 V to >20 V; automation gives 8 s warning. Dyno stack lights: green=on not enabled; amber=enabled/may move; red=HV present, flight HW may move independent of dynos.
- Main lab is a controlled area when energized; untrained people only escorted/permitted, never touch equipment or enter dyno motion envelope. Badge door; E-Stop unlocks the door.
- E-Stop: all dynos free-spin, HV sources disconnect. Each dyno cabinet needs green "Safety On" press to restart. Reset E-Stop circuit after EVERY Veristand deploy (press E-Stop, pull, press green Reset) -- Handbook 5.1.4.
- Controlled shutdown: pilot Disarm switch (FTSP; FT-2) then operator EPU dyno switch off. Emergency: E-Stop for fire/smoke/noise/deformation/personnel risk.
- DISARM SWITCH = EPU disabler (Zoe, authoritative 2026-12-04): the pilot **Disarm switch (FTSP-2)**, the red-covered switch on the flight deck, **disables the EPUs / propulsion motors** (controlled shutdown of the props). It does **NOT** disable the VP (variable-pitch) actuators -- do not describe FTSP-2 as a VP disabler. (Corrects a wrong notion that the disarm switch disables the VP.)
- ABNORMAL & EMERGENCY (Zoe, authoritative 2026-12-04; now a section in `training_material/itl_training.json`): **Emergency escalation order = LAND ASAP -> pilot Disarm switch -> dyno switches OFF** (only AFTER landing; the dyno switches are on the control panel). **E-STOP is a SEPARATE trigger** for temps-too-high or any unrecoverable situation (also fire/smoke/noise/deformation/personnel risk); anyone may hit it. **LAND ASAP** = go to land ASAP, perform a rolling landing under ~30 kts if necessary. **Clear abnormal CBITs / reset LRUs = use `./act_reset.py` on the Maintenance PC to reset the target LRUs** (`./hot_keys.py` is a helper tool) -- this is the authoritative method (supersedes the vaguer 'HotKeys GUI'/'act reset twice' phrasing). E-Stop recovery sequence is under 'ITL Troubleshoot Guide' below.
- Dyno rules: propulsion dynos must be ON before actuators run (else ramp to 1200 RPM). Turn off props by Disarm first. Only activate loading dynos when actuators running (else end-stop damage). Never crash the simulated airplane: disarm props, stop actuator loading, E-Stop BEFORE crash.
- Grounding: aircraft chassis vs earth bridged by CBs; measure/record impedance after config changes and before each test period; Marina grounding is poor.
- PNC/DC-link contactors: open via Veristand; move mouse away; do NOT re-press; de-energize branch before closing (arc damage).
- Fire: 3 CO2 extinguishers in main lab; no flammables storage.
- VFT EPU Master Monitor colors: green nominal, cyan advisory, yellow caution, red warning (reduce power, land), purple rate-of-change. Load audible alert layout `ITL VFT Alert.layout`.

## Normal procedure digest (Checklist Test Director + Handbook 5.1/App E)
Daily maintenance check -> Lab power-on (chiller ON, AC, [generator: lock panel, flip ITL-Side A/B breakers], 24V on E-Stop cabinet MAIN, verify lights GREEN, 1st/2nd Unico main disconnect ON, 6 dyno cabinets release E-Stop + main ON, control room release E-Stop + ON/Reset) -> Maintenance PC prep (time server, `act start`, Air Mode) -> Veristand prep (ITL Launch.exe, Jewell PoDL UI [LOCAL, Load Config], Acromag FI GUI, DEPLOY ~3 min, start data log) -> HVDC enable (verify battery/dyno green; Batt 1&3 via Veristand GUI, Batt 2&4 physical switches; encoder reset) -> Sim PC `llab --stage 1` + verbal warning + ring HV WARN bell -> LRU Watch (lru_watch144 = Blue, lru_watch145 = Green) -> VFT layouts + VFT script + Stage 3 + RPM=2 + clear abnormal CBITs (hot_keys.py) -> Sim PC setup (XPlane view, HRR Start All, `ams-update`) -> Pre-test brief -> run test -> debrief -> Stage 4 shutdown (verify always-on BCDM circuit OFF: Bms2p1HvGpioExpanderTuningDatabase > S2_12VoltEnable FALSE) -> disable HVDC -> undeploy -> E-Stop -> power down 6 dynos, 2 Unicos, 24V.
- Stage 1 power-cycles the lab and runs Stage 4 first. Handbook: CBIT rule "do not clear any CBIT before it is understood"; keep a running log of cleared CBITs (Slack #itl_test-planning, 2026-09-08 request from an IFPCS engineer).

## ITL (itl1) host IPs (confirmed 2026-12-04 from lab-automation `.env` + Rashad lab-team docs)
- **Maintenance PC** (`maint-itl1`): **10.21.132.202** (login `itl.service`) -- the Sim PC SSHes here for aircraft-net ops (act resets, HRR reboot hops, USID read, fping of the 192.168.144/145 nets).
- **Sim PC** (`sim-itl1`): **10.21.132.64** (login `joby`) -- runs `run_itl` / `llab` (Stages 1 & 4).
- **VeriStand RT target:** **10.21.128.16** (HV readback: Voltage1..4, batterySwitch_state).
- **VeriStand PC:** **10.21.132.137**.
- HRRs are on the aircraft nets (separate): 192.168.144.160 / 192.168.145.160 / 192.168.144.162 (.144 = Blue, .145 = Green).
- NOTE: the ITL `.env` on the maint PC holds plaintext secrets -- do NOT echo it.

## Checklist caveats
- ITL-ONLY; file warning: do not use for SCITL1/2 or S4 aircraft.
- Placeholders needing confirmation (copied from SCITL 2): <CONFIRM_ITL_PRESET> (10x: Test Director PNC & DC Link abnormal; Software Update), <CONFIRM_ITL_ENV> (6x), <CONFIRM_ITL_ESC_ENV> (3x), <CONFIRM_ITL_HRR_IPS> (1x). Also software checklist notes itl.yaml path to be confirmed. "DETAILS NEEDED"/WIP items: Lead Eng/TeamCity build verify step, Battery VeriStand FI (WIP), JAMs, several "When to use this procedure..." stubs. Emergency checklist steps are mostly stubs ("First step") -- titles only.
- Checklist/handbook gaps to flag: handbook says reset E-Stop circuit after each Deploy and turn on lab cameras; checklist omits both. Handbook App E has typo lru_watch145 twice. Checklist has typos ("Lab Softwre Update"). Checklist abnormal items cite sensitive passwords in code boxes -- do not reproduce.

## Slack current practice / gotchas (read-only skim, Nov 2026)
- After E-Stop recovery + reset/homing, STA3 input resolver sat at 70 deg not 72 deg -> in/out resolver mismatch without a fault code; cleared by resetting STA3 (2026-11-25 thread, awaiting SME answer). Watch homing after E-Stop.
- VP HOMING TIMING (Zoe, authoritative 2026-12-04): the VP (variable-pitch) actuator homes ONLY the FIRST time it energizes after a RESET -- i.e. lab/aircraft power-on OR an ACT Reset. It does NOT re-home every time its station is enabled. READY -> LOAD -> READY -> LOAD with no interruption: the VP homes only on the FIRST LOAD; later LOADs do NOT re-home until the next reset. Same on the aircraft, not just the ITL. (Corrects a wrong notion that the VP homes each time its station is enabled.)
- E-Stop is currently the only exit from automated pilot profiles; safe-exit tool under evaluation (2026-11-25).
- PoDL breaker board cannot kill power and data independently (shared pair); eFuse GUI is a temporary secondary method that may be deprecated; board redesign (TEH-11363) owner/date TBD (2026-11-30 decision).
- Several nuisance CBITs/faults seen in lab also appear on aircraft -- log them. In IGE, do FCS reset a couple of times if needed (vishnu, 2026-09-06).
- ITL BCDM fuse cycle counting (GT-1060); BCDM1 power-supply dropout / isolation faults seen Aug-Sep 2026 (TEH-11036).
- Test director training in progress with team (2026-11-24). Weekly plan posted Mondays in #integration-test-lab.
- Reporting: data to Grafana (LABS-DI catalog), HRR upload tagging, Polarion test runs (S4SYSV), Jira (CST/GT/IFPCS/S4TC/TEH).

## Data logging (Handbook 5.1.7)
- HRRs record passively; default "Low" priority = local only (1 TB, overwritten). Must retag Normal/High to upload. Dynamic upload runs 60 min then reverts -- refresh hourly. ITL HRR IDs: Ground 93, netA/Blue 155, netB/Green 156, Virtual (sim) 1125. Mgmt UI: hrr-admin site. Data in Grafana "LABS-DI hrr JAS4-1 sst".

## FAQs
- Q: Where is the authoritative procedure? A: Handbook Sec 5.1/App E for reference + the web Lab Operator Checklist for formal use (Handbook 5.2.2); local JSON = v1.1 snapshot.
- Q: Who can stop a test? A: Test Director (and E-Stop is available to anyone) -- Handbook 1.3 / 2.2.6.
- Q: LRU red/yellow in LRU Watch? A: if not on confirmed INOP list, reset via HotKeys GUI (checklist); reset commands via `act reset` (send twice rapidly) -- Handbook 5.1.8.2.
- Q: Clear assert log? A: `act erase-logs --ip <ip>` (ESC: `act erase-esc-logs`); only when failure understood.
- Q: Training prerequisites? A: HV, LOTO, in-person intro; Handbook App C outline.

## ITL Troubleshoot Guide (Confluence ref, added 2026-12-02)

**Source:** "ITL Troubleshoot Guide" — Confluence space **TES** (Testing), page **561795221**.
URL: https://wiki.na.joby.aero/spaces/TES/pages/561795221/ITL+Troubleshoot+Guide
Last updated 2026-11-24. Earlier tips are also captured in Jira under **Epic CST-16275**, label `Troubleshoot_Guide` (check there for more).

Common ITL troubleshooting procedures (teach / answer from these):

- **E-stop recovery:** battery switch on Veristand OFF -> ramp voltage down to 0 -> dyno switches + batteries OFF -> clear faults, then run **Stage 4** -> turn on batteries + clear e-stop -> run **Stage 1** -> discharge DC links -> reset faults as necessary.
- **Forcing LRUs to new positions:** in `act load`, replace `--include` with `--force <DesiredLRUposition>/<CurrentPositionIP>`. Example (move a BCDM from STA2 to STA1):
  `act load --env hw_2p1_p57 --tag itl --build-tag s4tc-v3.02 --build-name all_zynq_safe_rtos --force BatteryManagementSystem:1/192.168.144.11`
- **Backdoor down to 60V:** start the lab normally -> push `S2_12VEnable` tuning param to **False** for the target BCDM -> disable homing parameter tool (VP only) -> de-energize PNC on target BCDM -> energize/pre-charge target BCDM DC-LINK -> ramp voltage down to 60V on target battery (Veristand).
  - **Recovering from 60V:** confirm lab is in a good state -> de-energize DC link -> ramp voltage back up to 650V -> Battery Off -> bootstrap the previously-targeted BCDM and wait to see it on LRU watch -> Battery On.
- **Starting VP through backdoor:** push the disable-homing tuning param on Parameter Tools -> set up `./VP_2p1.sh` on Control GUI (grab control on the target VPs) -> set up `InverterGUIs/MultiInverterLimitSetter/VP_targets_2p1.sh` and `InverterGUIs/MultiInverterStarter/VP.sh` -> select the VP stations on the MultiInverterLimitStarter GUI -> Connect on the MultiInverterLimitSetter and input **68 degrees** -> hit Start on the MultiInverterLimitStarter, then spam "Send All" on the MultiInverterLimitSetter.
- **650V on LRUs in READY?** Discharge DC links on VFT -> Automated Control -> make sure you are on the DC link tab -> Unlock and De-energize. **CRITICAL SAFETY:** turning off the lab with the DC contactors closed (650V on LRUs in READY) triggers **state 227 on the tilts**, causing them to heat up very rapidly. Never power down in that state.
- **PoDL GUI is all bright green:** File -> Quit -> restart the GUI.
- **Dyno stays disabled (yellow) after turning the switch on:** turn the dyno switch OFF -> press the fault-reset circuit-breaker button on top of the switch -> turn the dyno ON.
- **Sim shows incorrect real/emulated configuration:** check the PoDL box file. If the PoDL file is correct -> run **Stage 4** to clean the sim -> `sd preset configure` (enter the correct one) -> `sd simulation configure` -> re-run **Stage 1**.
- **CSAs out of place vs. actual measurement on VFT:** hit **Encoder Reset** on Veristand.
- **`act_reset` not working on an emulated LRU:** try `poe_control`, or physically unplug/re-plug power to the emulator.


## DATA-ANSWER RIGOR STANDARD (applies to EVERY data question; added 2026-12-08)
Never state more than the data supports -- a confident WRONG answer is worse than "I don't
know / no data for that". For ANY answer drawn from telemetry, a database, logs, or a dashboard,
ALWAYS do all six:
1. STORE & WINDOW: name the data source(s) and the exact time window queried. Data is often SPLIT
   across stores/namespaces (different DBs, old vs current archives, renamed labs, Databricks vs
   influx). If one store lacks days/rows in the window, CHECK ANOTHER and say so before concluding.
2. DENOMINATOR: state exactly what you counted and over what, and whether excluded states and
   no-data periods are in or out. Give a FRACTION with counts -- never "all day" / "every day" /
   "always" generalized from a subset or across gaps.
3. TIME ZONE / DAY BOUNDARY: state the convention (UTC vs local America/Los_Angeles; mind DST).
   Per-day numbers shift with the boundary; name which you used. Grafana panels display local time.
4. SAMPLE RATE / COUNT: report sample counts; note sparse signals so "fraction of OBSERVED
   samples" is explicit and no-data gaps are understood as excluded, not zero.
5. MEASURED vs INFERRED: separate what you observed from what you assume; give a confidence; NEVER
   interpolate across gaps or present a guess as a fact. If you cannot verify, say so plainly.
6. SIGNAL IDENTITY: confirm the exact measurement/field/tag/column is the signal asked about; a
   dashboard panel plots one specific signal -- verify which before calling it right or wrong
   (e.g. a self-reported BIT/CBIT result is NOT the same as the raw hardware register).
