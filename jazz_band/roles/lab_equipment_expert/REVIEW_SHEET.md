# Dizzy knowledge-base REVIEW SHEET (2026-12-09)
Items that need a human check. Reply with e.g. "1 ok, 2 wrong: ...".
Ordered highest-consequence first within each note. Notes are listed most-important first.
Basis key: inference | assumption | manual-gap | observed-but-unverified | unknown.

## Suspected corrections already known (I expect these to change)
- [ ] C1. 980 spec Continuous row: both images show 900 Nm / 75.4 kW / 105.4 kW / 224.26 A, but the workbook transcription says 919 / 77.0 / 107.0 / 227.6 on both sheets.
  - basis: observed-but-unverified
  - confirm by: opening Dyno Power Limits.xlsx (SharePoint PowertrainElectronicsTesting > Test Capability [San Carlos])
- [ ] C2. MEMORY "RATING RE-CHECK" line ("~560 A plateau = 150% of 375 A") is superseded by the CORRECTION line below it (the 980 ratings are not the ITL's).
  - basis: stale
  - confirm by: Zoe OK to delete or reword
- [ ] C3. Stale wording:
  - unico_cabinets.md says the Unico manuals are "not read yet" / "needed", and MEMORY says the Batt 2/4 limits are "TBD (Unico manual needed)".
  - The manuals ARE read. They contain no numeric ratings, so the remaining need is the setups archive and nameplates.
  - basis: stale
  - confirm by: Zoe OK to reword

## batt_sim2_trip_TR19.md (+ MEMORY RC-001)
1. [ ] BCDM2 branch channels and their station mapping.
   - Claim: AI80/81/82_BCDM2* are amps (the unit label says "V"). AI82 QI1A = STA1, AI81 QI3A = STA3, AI80 QI6B = STA6 (mapping read from the QI names).
   - basis: inference
   - confirm by: the VeriStand channel scaling + BCDM2 wiring/ICD
2. [ ] BCDM2 QI branch-current sum ~ Batt Sim 2 terminal current.
   - The sum excludes any other BCDM2 loads, and each sensor saturates at ~316 A, so the peaks are lower bounds.
   - basis: assumption
   - confirm by: the Unico terminal-current log, a BCDM2 load list, and the sensor range/datasheet
3. [ ] BatterySimulator2/4_CurrentSetpoint = 56000 means 560.00 A (the Unico user current limit, GP1182).
   - basis: inference
   - confirm by: the VeriStand channel scaling or the GP1182 value in the Unico setups archive (CF-440238832)
4. [ ] The ~560 A plateau at 17:34:00.9 PT is Batt Sim 2 riding its user current limit, hence the bus-2 sag.
   - basis: inference (depends on #2 and #3)
   - confirm by: the GP1182 value and the current-limiting mode (LIMITED/FOLDBACK)
5. [ ] The FAST OC threshold is above ~717 A (the :00.8 event reached that without tripping).
   - basis: inference from the BCDM sum
   - confirm by: the "maximum current" and FAST OC level in the Unico setups
6. [ ] The TR19 fault was FAST OVERCURRENT.
   - basis: observed-but-unverified (from Slack, not the Unico fault log)
   - confirm by: a photo or export of the Unico fault history
7. [ ] Trip time 17:34:18.116 PT, taken from the BCDM current collapse.
   - basis: observed-but-unverified (no Unico fault timestamp)
   - confirm by: the Unico fault-history time
8. [ ] Trigger = a ~190 ms IVS->VeriStand UDP stall, then a catch-up burst that steps the dyno speed setpoint. The alternative is that the sim genuinely commanded a fast decel.
   - basis: inference
   - confirm by: IVS / lab-SW logs; whether VeriStand holds last-good on a UDP gap
9. [ ] The TDMS "Speed Command" inport (dyno PID setpoint) is fed from IVS UDP.
   - basis: inference (from the System Path; the feed is not traced)
   - confirm by: the VeriStand system definition / lab SW owner
10. [ ] TDMS runs ~+100 ms (+/-10-30) later than the hrr recorders, because VeriStand is not time-synced ("Time reference present" ~0.05).
    - basis: offset observed-but-unverified; cause is inference
    - confirm by: lab SW (is PTP/GPS sync expected?)
11. [ ] hrr nodes 34/38/45 are on bus 2 and nodes 35/39/44 on bus 4.
    - basis: inference (from the voltage behavior)
    - confirm by: the ITL node -> BCDM/QI map
12. [ ] ~360 A for 2.5 min with no RMS fault means the load was inside Batt Sim 2's RMS rating.
    - basis: inference
    - confirm by: the contin rms trip setting
13. [ ] Verdict: the initiator is EQUIPMENT (the lab sim -> dyno loop), not the UUT.
    - basis: inference (rests on #8)
    - confirm by: Zoe/Cory sign-off after #8

## unico_cabinets.md
14. [ ] ITL Batt Sim 2/4 run the Unico E27 Battery Simulator-Tester app 806836.141 on S2000 hw. These manuals were supplied; that this exact app/revision is loaded is not shown.
    - basis: inference
    - confirm by: the Unico setups archive or the drive's program-number readout
15. [ ] Port = cabinet 0610 and Starboard = cabinet 1310.
    - basis: inference
    - confirm by: the cabinet labels / lab-ops
16. [ ] Modbus 5 "Dyno4 Starboard Cabinet" drives STA6. CF-437584570 says "EPU5".
    - basis: doc conflict
    - confirm by: lab-ops / the EtherCAT config
17. [ ] AMS 414997 (SN 778973) / 414999 (SN 778974) "Unico Regen Dyno and Battery Simulator" are the Batt Sim 2/4 ports.
    - AMS also labels a Delta SM1500 (INFRA-13239) as "BCDM2 Power Source".
    - basis: inference
    - confirm by: which source is actually wired to BCDM2/4
18. [ ] Batt Sim 2/4 and EPU-dyno-drive ratings: rated current (GP25), maximum current, user limit (GP1182), contin rms trip, kW, time limits.
    - basis: unknown / manual-gap
    - confirm by: the setups archive (CF-440238832) + nameplates

## dynos.md
19. [ ] The ITL STA 1/3/6 EPU dynos are NEITHER 980 dyno. Basis: separate TDMS locations ('980 Dyno' etc. vs 'ITL-Marina') and the "[San Carlos]" SharePoint folder.
    - basis: inference
    - confirm by: Zoe / lab-ops
20. [ ] Torque-margin flag: 2149 Nm (STA1) / 2124 Nm (STA3) at :00.8 exceeds a 2000 Nm design torque. The ITL coupler/mount design torque itself is not documented.
    - basis: unknown
    - confirm by: the ITL coupler/mount design spec (rigid coupler 554339)
21. [ ] Manner RF-2000 transducers are 2000 Nm range, so 2149 Nm is over-range.
    - basis: inference (from the model number)
    - confirm by: the transducer datasheet / cal cert
22. [ ] The dyno PID output clamp at -2000.0 Nm and the ~-1400 Nm torque-command clamp are intentional software limits.
    - basis: observed-but-unverified (session min values)
    - confirm by: the VeriStand model config
23. [ ] Unico "max speed 1400" is in rpm. Drive torque scalar ~24.08 counts/Nm (32767 ~ 1361 Nm); its meaning is unknown.
    - basis: assumption / unknown
    - confirm by: the Unico setups / VeriStand scaling
24. [ ] REC-1K SN 1156030A: AMS says STA6 tilt, CF-561793631 says STA1 (I follow AMS).
    - basis: doc conflict
    - confirm by: the physical label
25. [ ] STA1/STA6 EPU dyno assets, dyno motor/VFD makes and models, and the 6 dyno cabinet IDs.
    - basis: unknown
    - confirm by: nameplates / AMS update

## epu_dyno_spec_980.md + motor_dyno_spec_980_rnd.md (besides C1)
26. [ ] The 980 "DC Supply" is the EPU-side supply/emulator, not the dyno motor's supply. Functionally: DC supply ~ 806836 battery sim, regen ~ 805651 DC link.
    - basis: inference
    - confirm by: the 980 stand owner (Aamod Raje)
27. [ ] The red cells (OEI30 233.747 and 207) mean the EPU output exceeds the dyno's overload output.
    - basis: inference
    - confirm by: Aamod
28. [ ] Production "Max speed 4000" is in rpm (no unit printed).
    - basis: assumption
    - confirm by: Aamod / the next spec page

## lab_power.md
29. [ ] Delta ratings from model names: SM1500-CP-30 = 1500 V / 30 A; SM70-CP-450 = 70 V / 450 A. I have only SM15K manuals.
    - basis: manual-gap
    - confirm by: the Delta datasheets
30. [ ] Which SM1500s are live vs "Alternative BCDM1/4". The BCDM2 source double label is the same question as #17.
    - basis: unknown
    - confirm by: lab-ops
31. [ ] Bloomy 1200 SN set: AMS vs the CF cal page disagree.
    - basis: doc conflict
    - confirm by: the physical labels
32. [ ] Resistor Load Array 548030-001 x7 ratings and use.
    - basis: unknown
    - confirm by: the drawing / datasheet

## als_common / als_tilt / als_vp / als_csa / als_epu
33. [ ] NI-9145 slave -> station mapping (slave 0 = STA1, 2 = STA3, 6 = STA6; 1 = A2, 3 = A4, 4 = R1/R3, 5 = R4/R6). Every per-station ALS read depends on it.
    - basis: inference (via CF-561793631)
    - confirm by: the VeriStand system definition / lab-ops
34. [ ] CSA A2/R3/R6 ~55 deg in TR19 hover is the test condition (BCDM2-fed surfaces deflected), not an encoder offset.
    - basis: inference
    - confirm by: lab-ops
35. [ ] Tilt position units are radians (1.5 ~ 86 deg). Load-channel engineering units and sign conventions (tilt, VP, CSA, EPU "T") are TBD.
    - basis: inference / unknown
    - confirm by: the channel scaling in the system definition
36. [ ] FaultInjection relays: 1 = closed/normal.
    - basis: inference
    - confirm by: the FI box doc / lab SW
37. [ ] The tilt slave-2 loop sitting at Load_Cmd 0 (feedback +/-30) is intentionally unloaded. VP status/interlock bits are not logged.
    - basis: unknown
    - confirm by: lab-ops
38. [ ] main.tdms.unico__motor / unico__power__supply groups belong to the 980 dyno, not the ITL.
    - basis: inference (consistent with #19)
    - confirm by: the group's location tag

## daq_veristand.md
39. [ ] AMS "Not Calibrated, due 2023-10" on PXI INFRA-15150/52/56/57 is a stale record.
    - basis: assumption
    - confirm by: the AMS owner / cal lab
40. [ ] Where Unico fault codes / state and the Batt 2/4 terminal current are logged (not in TDMS, command_log or hrr).
    - basis: unknown
    - confirm by: the lab SW owner

## cooling.md
41. [ ] Chiller make, model and capacity; setpoint; interlock presets; flow/pressure nominals; where its DAQ lands. All unknown, low consequence for current diagnoses.
    - basis: unknown
    - confirm by: the Chiller Service Manual (CF-444794639) / facilities

## MEMORY.md
No inferences unique to MEMORY beyond C2/C3. Its digests mirror the items above (RC-001 = #1-13; inventory digest = #14-33).
STA3 VP -32768 is already Zoe-confirmed; not listed.
