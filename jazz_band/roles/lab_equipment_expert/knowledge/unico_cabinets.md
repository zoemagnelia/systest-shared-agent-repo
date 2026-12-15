# ITL Unico Cabinets / HVDC Battery Simulation (first cut 2026-12-08, Dizzy; UNREVIEWED)

OPEN (Zoe 2026-12-10) (TODO.md Open confirmations): OC-14 the E27 806836.141 app loaded on Batt Sim 2/4; OC-15 Port=0610 / Starboard=1310; OC-16 Modbus 5 "Dyno4" = STA6?; OC-18 ratings (= the [blocked] nameplate item).

Source keys as in dynos.md.

## Architecture
- Two physical Unico cabinets: 1st = 0610, 2nd = 1310. They MUST be powered on in order (0610 then 1310),
  MAIN DISCONNECT ON. Shutdown: 0610 then 1310 OFF. [CF-576479484; CF-503415604]
- On the Unico EtherCAT network (PXI EtherCAT Port 0) there are 7 Unico devices. [CF-437584570 EtherCAT Wiring and Configuration]
  | Modbus | Unico device | EtherCAT slave | LRU | Dyno # |
  |---|---|---|---|---|
  | 0 | DC Link Port Cabinet | - | - | - |
  | 1 | Dyno1 Port Cabinet | 0 | EPU1 | 1 |
  | 2 | Battery2 Port Cabinet | 1 | BCDM2 | - |
  | 3 | DC Link Starboard Cabinet | - | - | - |
  | 4 | Dyno3 Starboard Cabinet | 2 | EPU3 | 2 |
  | 5 | Dyno4 Starboard Cabinet | 3 | EPU5 (as written; STA6? TBD) | 3 |
  | 6 | Battery4 Starboard Cabinet | 4 | BCDM4 | - |
  INFERRED (unconfirmed): Port = cabinet 0610 and Starboard = cabinet 1310.
- The two Unico "Battery" ports are the HVDC battery SIMULATORS feeding the high-power BCDMs 2 & 4.
  The operator calls them "Batt Sim 2/4" (control-panel HVDC Enable switches and FAULT RESET buttons).
  BCDMs 1 & 3 are fed by "HVDC Batt 1/3" (DynoControl GUI). [CF-576479484]
- The startup sequence has the PXI "Enable HVDC Unico" and wait for an HVDC threshold. [CF-372114615 ITL Startup Sequence]
- Unico manuals READ (806836.141 battery simulator, 805651.571 DC-link; ./textbooks). They carry NO numeric ratings. The remaining need is the
  Unico setups archive + nameplates (Zoe 2026-12-10). (Confluence attachments on CF-279447644 WP F.) Unico register settings and a comparison tool are on CF page 440238832. [SL #itl_wp-g_active-loading-system 2026-10-20]
- AMS: BCDM2 Power Source = part 414997 SN 778973 (INFRA-13246); BCDM4 Power Source = part 414999 SN 778974 (INFRA-13244).
  CONFIRMED (Zoe 2026-12-10): the Unicos are PRIMARILY wired to BCDM2/4 (414997/414999 = the Batt Sim 2/4 ports); occasionally they are replaced by
  Delta Elektronika supplies. That is why AMS also labels a Delta SM1500 (INFRA-13239) "BCDM2 Power Source". [AMS; Zoe]

## Bring-up nominal (HVDC)
VeriStand DynoControl tab CONNECTED -> BCDM1-4 media-adapter bootstrap checked, BCDMs green in LRU Watch ->
HVDC Batt 1/3 ON + Batt Sim 2/4 switches ON -> enable HVDC output -> Dyno1, Dyno3, Battery2, Battery4 green in
System Health -> set 50 VDC (blue BCDMs read 50 V) -> 650 V -> Battery Switch ON -> uncheck bootstrap. [CF-576479484]
- Nominal lab DC link = 650 V. Alarm log is written when powering up past 50 V (SCITL mini-ITL). [CF-576479484; CF-525078770]
- 60 V backdoor and recovery procedure (ramp back to 650 V): [CF-561795221 ITL Troubleshoot Guide]

## Protection / failure modes
- E-stop recovery order: battery switch OFF in VeriStand > ramp voltage to 0 > dyno switches and batteries OFF > clear faults, stage 4 >
  batteries ON and clear E-stop > stage 1 > discharge DC links > reset faults. [CF-561795221]
- Contactor protection (2026-07-09): DC contactors are blocked from closing with upstream pack voltage >60 V. [SL #itl_wp-a_lab-integration]
- Unico tuning was updated by a Unico tech on-site 6/29-7/1/2026; settings archive baseline captured. [SL #integration-test-lab EOD 6/29, 6/30]
- Commanding the supply below the EPU back-EMF makes the EPU and the supply fight ("one of them will break"). [SL #itl_wp-f 2026-10-26]
- Battery-out (OBI) cases: the failed bus can regenerate into overvoltage. A software fix is tracked as IR-1272. [SL #itl_test_data_review 12-07 thread]
- REFERENCE EVENT TR19 2026-12-07 (Loss of Battery 4, hover): the Battery 2 Unico supply tripped with FAST OVERCURRENT
  (an instantaneous high-current trip, not RMS/thermal). It happened about 2.5 min into an OBI hover, with battery-4 back-EMF
  rising to about 740 V, then dropping. The supply recovered after the E-stop was cleared. The other Unico battery port was already off.
  In the mirror case (loss of Battery 2) the lab held hover for more than 3 min. [SL #itl_test_data_review ts 1796694957.966889]

- TR19 data (main.tdms.voltages / all_groups GroupName 'Voltages', ITL session 2026-12-07 15:36 PT): BatterySimulator2_VoltageSetpoint 650,
  BatterySimulator4_VoltageSetpoint 400, Current setpoints 56000 (units TBD). Bus 2 collapsed 642 -> 81 V between 01:34:15 and 01:34:20 UTC.
  See MEMORY RC-001.

- TR19 trip analysed (ms resolution + manuals): knowledge/batt_sim2_trip_TR19.md. Batt Sim 2/4 = Unico E27 Battery Simulator-Tester (806836.141)
  on S2000 hardware; fault words per 805651.571 sec 5.6/5.7.

## Rating reference (2026-12-08)
- Joby "980 Production EPU Dyno" spec: DC supply 375 A @ 0-800 VDC (276 kW; overload 150%/60 s = 562.5 A, 180%/3 s = 675 A);
  power-limited above ~736 V. See knowledge/epu_dyno_spec_980.md.
- The 980 equipment is similar but is NOT the ITL equipment (Zoe 2026-12-10). Its ratings are not the ITL Batt Sim 2/4 ratings.
- Manuals check:
  - 806836.141: rated current GP25, user current limit GP1182 (A rms), max power GP54 are all site setups.
  - 805651.571: maximum current is factory set; contin rms trip (user RMS fault), inverter rms (thermal), fast overcurrent (instantaneous > max allowable).
  - No overload percentages or times appear in either manual.

## TBD / needed
- Unico battery-port and dyno-drive ratings: rated and FAST/RMS overcurrent thresholds (A), kW, voltage range and time limits.
  These are needed to quantify TR19 (actual vs limit). Need: the register/setups archive on CF-440238832 + nameplates (the manuals are read and give no numbers).
- RESOLVED (Zoe 2026-12-10): Unico fault codes/state and the Batt 2/4 terminal current are logged in the Unico software on the VeriStand PC in the ITL control room
  (not in command_log, main.hrr or TDMS).
- Unico part numbers and serials for the cabinets (only the STA3 dyno 942154 and the 414997/414999 supplies are in AMS).
