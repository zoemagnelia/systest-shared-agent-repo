# Investigation: Batt Sim 2 FAST OVERCURRENT trip, TR19 2026-12-07 (Dizzy, 2026-12-08; for Zoe's review)

## ZOE REVIEW 2026-12-10 (REVIEW_SHEET.md; supersedes conflicting text below)
- CONFIRMED: the fault was FAST OVERCURRENT (#6); the trip time was 17:34:18.116 PT (#7); the initiator is EQUIPMENT (#13).
- CONFIRMED (#8): there is a KNOWN, ONGOING ITL issue where IVS data drops. The TR19 trigger, and the :00.8 precursor, are consistent with that
  known IVS-drop issue (the UDP stall, then the catch-up step to the dyno speed setpoint). It was NOT a genuine fast-decel command.
- CORRECTED (#1): every station has an A side and a B side.
  - AI82_QI1A = STA1A, AI81_QI3A = STA3A and AI80_QI6B = STA6B are SINGLE SIDES, not full-station currents.
  - Full station = A + B. By name, the B-side partners are on BCDM4: AI84_BCDM4J2_QI1B (STA1B), AI85_BCDM4J1_QI3B (STA3B), AI83_BCDM4J3_QI6A (STA6A).
  - The earlier plots, sums and exports/tr19_bcdm2_5ms.csv (columns i_sta1/3/6) used single sides, so the per-station totals were UNDERCOUNTED.
    Those columns are the STA1A / STA3A / STA6B sides only.
  - In TR19 specifically, the BCDM4 partners read ~1-2 A average (peaks <=25 A) because Battery 4 was out, so the error is small there. It matters in any two-battery case.
  - The BCDM2 total (the load on Batt Sim 2) is unaffected.
- CORRECTED (#2): the QI branch sum is NOT assumed to equal the Batt Sim 2 terminal current. Check it per test case.
- DATA PATH (#40): the Unico fault codes/state and the Batt 2/4 terminal current are in the Unico software on the VeriStand PC (ITL control room).
- OPEN (see TODO.md "Open confirmations"): OC-3 the 56000 -> 560.00 A scaling; OC-4 the ~560 A plateau = user current limit; OC-5 the FAST OC threshold > ~717 A;
  OC-9 Speed Command fed from IVS UDP; OC-10 the TDMS ~+100 ms offset; OC-11 the hrr node -> bus map; OC-12 the RMS headroom.
  Every statement of these below is UNCONFIRMED.

## Which unit is Batt Sim 2
- It is the **Unico Battery Simulator-Tester on S2000 drive hardware**: the "Battery2 Port Cabinet", Unico EtherCAT Modbus 2, feeding BCDM2. [CF-437584570]
  - Application SW: Uedit E27 Series 2400 Battery Simulator-Tester, program 806836.141. [textbooks/806836_141.pdf, title page]
  - Base drive / fault definitions: S2000 DSP Regenerative Charging Unit SW 805-651.571. This is the DC-Link cabinet SW and uses the same S2000 fault words. [textbooks/805651_571.pdf]
  - "FAST OVERCURRENT" is Unico fault terminology (Slack, TR19 thread) and does not exist on the Delta SM15K.
- **The Delta SM15K is NOT Batt Sim 2.** The SM15K series is 15 kW per unit, e.g. SM1500-CP-30 = 1500 V class, 30 A by model naming.
  [SM15K_prod_manual_V202606-7 / SM15K_P0210 sec "power can be set between 15 kW and almost zero"]
  Its V/I/P limits are regulating limits: "They do not trip, so no resetting is needed" [SM15K_prod_manual sec 8.3.2].
  Thermal protection is in sec 8.3.4, and the only tripping protection is voltage overload: OL at 102.5%, PROT at 105% [sec 8.3.1].
  15 kW is about 23 A at 642 V, far below the TR19 load. AMS lists SM1500-CP-30s as "BCDM 1/3 (alt 2/4) power source",
  so they are the low-power or alternative supplies.

## Spec (from manuals): no numeric threshold is published
- FAST OVERCURRENT = S2000 Hardware Fault word 0, bit 5. "The instantaneous current of the inverter has exceeded the maximum
  allowable limit." It is a hardware fault and fatal: the drive shuts off immediately, and the fault clears on fault reset. [805651_571 sec 5 "Faults", sec 5.6 Hardware Faults (Word 0)]
- It is distinct from the time-based faults:
  - **user RMS limit** (Software word 1, bit 4): RMS current above "cont rms trip" or the factory continuous limit.
  - **Inv thermal warning** (bit 18).
  - **rms current error** (hw bit 15).
  [805651_571 sec 5.6, 5.7]
  So the instantaneous trip has no inverse-time curve in the manual; inverse-time / continuous behaviour is the RMS fault.
- Current limits:
  - **maximum current:** "peak rms output of the inverter ... factory set", set automatically from the inverter code.
  - **current limiting:** DISABLED, LIMITED (pos/neg current limit) or FOLDBACK (limits current to avoid an RMS fault).
  [805651_571 Setup items 20-24]
  - **E27 user current limit** (GP 1182): total current, "Units: 0.00 A rms". Rated voltage/current are "the values quoted for the drive". [806836_141 sec 2.2.19, 3.4]
- **So the manuals give the trip MECHANISM but not the unit's amps/kW.** Those are factory or site setups (blank "Actual: ____").
  The numbers must come from the drive keypad / Uedit setup archive (Unico settings archive captured 6/29-7/1/2026, CF 440238832).

## The event, measured (Databricks main.tdms.all_groups; ITL session properties_file Created 2026-12-07T15:36:15-08:00; times PT)
- Pre-trip OBI hover, for at least 2 min: bus 2 (Voltages.BranchAVoltage2) 641-642 V. The BCDM2 QI branch currents
  (Currents.AI80_BCDM2J3_QI6B + AI81_BCDM2J2_QI3A + AI82_BCDM2J2_QI1A = the STA6B / STA3A / STA1A sides; read in A despite the "V" unit label) sum to **~356-368 A, i.e. ~235 kW**.
  This is consistent with Cory's ~212 kW / ~350 A estimate. Bus 4 ~435 V (BatterySimulator4_VoltageSetpoint 400; Battery 4 "out").
- 17:34:17.94: **sim EPU speed command steps 1225 -> 1157 rpm** (EPUs."Speed Command"). Within 20 ms the measured dyno torque on all three
  stations jumps about 2.5x (Dyno1/3/6_Torque_XCDR_Measured_Nm 600/660/430 -> 1529/1675/1217 Nm).
- 17:34:17.98-18.10: **BCDM2 load current ramps 356 -> 710 A** (10 ms averages; single-sample peak -802 A, and at least one branch sensor
  hit its ~316 A ceiling, so the true peak is >= that). Bus 2 holds until about 600 A, then sags 642 -> 511 V.
- 17:34:18.11-18.12: **BCDM2 current goes to 0. This is the trip.** Bus 2 decays (440 -> 81 V by about 18:20, and 0 by 18:25 after the E-stop).
- 17:34:18.2+: bus 4 jumps to 817 V peak and holds ~746 V. This is AFTER the current interruption, so it is a consequence (regen / back-EMF on the
  unsourced bus, the IR-1272 class), not the cause.

## Spec vs event
- OPEN (OC-12): Steady ~360 A / ~235 kW for about 2.5 min with no RMS-type fault suggests the continuous load was inside the unit's RMS capability (unconfirmed: the RMS
  fault would have fired first otherwise). The mirror Battery-2-out case also held for more than 3 min.
- The trip coincided with a ~2x instantaneous surge (>= 710-800 A), which matches the FAST OC definition (instantaneous > max allowable).
- POSSIBLE configured limit: Voltages.BatterySimulator2_CurrentSetpoint = 56000 (also BS4). If that is the E27 user current limit in the
  manual's 0.00 A format, it is **560.00 A**. Bus 2 started to sag right as the current passed about 560-600 A, which fits a supply reaching its current limit,
  the voltage folding, the constant-power EPU load then pulling more current, and finally the instantaneous FAST OC. UNCONFIRMED scaling.
- CAVEAT: the Unico Batt 2 TERMINAL current is NOT in TDMS. It is logged in the Unico software on the VeriStand PC in the ITL control room (Zoe 2026-12-10). The figures above are BCDM2 downstream QI branch currents.
  Do NOT assume the QI branch sum equals the Batt Sim 2 terminal current; check that per test case against the Unico log (Zoe 2026-12-10). The branch sensors saturate at ~316 A. Cory's 350 A is a motor-side estimate. So spec-vs-actual is
  measured-proxy vs an unpublished threshold, not a direct terminal-current comparison.

## Verdict: EQUIPMENT protection, correctly applied (not spurious). Trigger = lab load-loop transient, aggravated by the test setup.
- The trip was a correct instantaneous-overcurrent response. Batt Sim 2 did what FAST OC is for when the current
  roughly doubled in about 100 ms. Nothing indicates a spurious or mis-set trip: the current genuinely surged, the bus sagged first, and the unit recovered after reset.
- The over-drive came from the closed-loop rig, not a UUT failure. The IVS/sim speed-command step caused the EPU dyno speed loop to apply ~2.5x torque on all 3 EPUs at once,
  while one simulator was carrying all the high-power load (Battery 4 out). The test setup pushed Batt Sim 2 past its instantaneous limit with a load transient,
  not with sustained power.
- UUT / motor-side questions to hand off: why the sim speed command stepped about 68 rpm in one sample, and how the EPU/QI current response is shaped. -> Cory (motor_expert) / IVS owners.
  Battery-out overvoltage after the trip: IR-1272 (SW).

## Still needed to be certain
1. The Batt Sim 2 configured setups: maximum current (factory), current limiting mode, user current limit (GP 1182), cont rms trip,
   rated current/power. Source: the Unico settings archive (6/29-7/1 visit) or a keypad readout.
2. The Unico terminal current and fault-log timestamp for the trip. Not in TDMS; DATA PATH = the Unico software on the VeriStand PC, ITL control room (Zoe 2026-12-10).
3. Confirmation of the scaling of BatterySimulator2_CurrentSetpoint (56000 -> 560.00 A?).
4. Whether the EPU speed command has a rate limit in VeriStand (none seen; Tilt/VP have ramp-rate functions per CF-404295790).

## Data-continuity check of the lead-in, 17:34:17.0-17:34:17.94 PT (Zoe Q, 2026-12-08)
Checked in main.tdms.all_groups for the ITL session Created 2026-12-07T15:36:15-08:00 (single file for the whole window).
- Local 1 kHz channels (Currents.AI80/81/82_BCDM2*, Voltages.BranchAVoltage2, EPUs.EPU3_Dyno_OutPut_Velocity): CONTINUOUS.
  1300/1300 samples in 16.9-18.2 s with dt exactly 1.000 ms, no NaN/null, and no held stretches (only isolated single repeats: AI82 17:34:17.345, AI81 17.470).
  The first branch saturation (316.45 A) is AI82 at 17:34:18.114, i.e. AFTER the ramp, at the trip, not before.
  Caveat: TDMS timestamps are waveform-reconstructed (wf_start_time + n x 1 ms), so they can't reveal DAQ-level drops by themselves.
  The VeriStand "HP Count" (Primary Control Loop late count) did not increment in the window (2 increments in 8 s before it), so the PCL ran on time.
- SIM/UDP-fed channels (all UDP Rx from the IVS: EPUs.Speed Command 1/2/3, EPU1 UDP velocity to RPM, IVS_rx.prop*_torque_load,
  Tilt.prop3_aero_thrust/prop3_tilt_torque_load, CSA.A2_moment_sim_cmd): DISCONTINUOUS.
  Normal update ~10 ms (100 Hz). ALL froze together from 17:34:17.733 to 17:34:17.917-.919 PT = a 185-190 ms hold (the longest in the
  preceding 8 s; the previous max was 130-140 ms). Updates then resumed as a burst at 1-7 ms spacing (17.918, .922, .929, .940, .941, .942, .943, .944),
  and the speed command jumped 1226.0 -> 1195.6 -> 1157.1 rpm in the last 2 samples (17:34:17.943/.944). It held again until 18.059 (115 ms), then another burst.
  This pattern (stall then catch-up burst) is a stalled/bunched sim->VeriStand UDP stream, so the "step" the dyno PID saw is plausibly the
  sim's trajectory arriving all at once. INFERRED: not proven whether the sim computed a genuine fast decel or the transport delayed it.
- Context: across the session (Speed Command 2) there were 82 holds >150 ms and 25 >180 ms, so stalls recur. The largest single jump was 78.9 rpm at 16:43:09.461 PT
  (no trip, load context not checked). Some samples in this channel carry epoch-0 (1970) timestamps, a separate ingest data-quality artifact outside this window.
- Implication for the verdict: the protection trip is still correct; the TRIGGER now points to a sim-stream (IVS/UDP) discontinuity feeding a step into the dyno
  speed loop. Next owners: IVS / lab-SW (UDP timing) and whether VeriStand should rate-limit or hold-last-good on late packets.

## PRECURSOR event, 17:34:00.494-01.414 PT, 2026-12-07 (Zoe's Grafana window 1796693640494-1796693641414 ms; same session, ~17 s before the trip)
Same mechanism as TR19, smaller, and NO trip. Sources: main.tdms.all_groups (ITL session 15:36:15) and main.hrr.equadinvertertelemetrymessage
(hrr-0000155a and hrr-0000156a, _date 2026-12-08, _pcap_timestamp UTC).
- 17:34:00.600 -> .794: sim/UDP stall of 194 ms (EPUs."Speed Command"; normal 10 ms), then a burst at 1-6 ms spacing; the step 1225.8 -> 1152.0 rpm lands at 17:34:00.816.
  Here the command RECOVERED fast (1171 at .860, 1211 at .900). In TR19 it HELD at 1157 for 115 ms (a second stall).
- 00.82-00.86: dyno torque spike (Dyno3 650 -> 1500 Nm, Dyno1 600 -> 1443 Nm).
- 00.86-00.96: BCDM2 QI current sum 364 -> 663 A (20 ms avg; 1 saturated sample at 00.98). Bus 2 (BranchAVoltage2) 642 -> ~465 V (min 442 V at ~00.98).
- 00.98-01.20: PLATEAU, bus 2 ~465-480 V while the current is pinned at 549-566 A. This is the signature of Batt Sim 2 in current limiting at ~560 A,
  which supports BatterySimulator2_CurrentSetpoint 56000 = 560.00 A (still INFERRED).
- 01.22-01.28: recovers to 645 V; current back to ~360 A. No trip, no E-stop.
- hrr inverter telemetry (DcBusVoltage, ~14 Hz per node, identical on both air recorders): nodes 34, 38, 45 fall 645 -> 464/462/463 V
  (min at 17:34:00.88-.95); DynamicCurrentLimit on those nodes derates 390 -> 285/241/256 (the UUT inverters responding to low DC).
  Nodes 35, 39, 44 sit at ~420-435 V with 0 phase current (the battery-4-out bus); the others stay at 645-655 V. Node->QI mapping TBD.
- Reading: the 00.8 s event pushed Batt Sim 2 into current limit, and the voltage sagged but recovered. In TR19 the step held longer, the current kept climbing (>=710-800 A)
  past the instantaneous limit, and FAST OC tripped. A RELATED precursor (same mechanism, same session), not the same event.

## RECONCILIATION with Cory (motor_expert), precursor 17:34:00.5-01.4 PT  (2026-12-08)
- CLOCK: TDMS (VeriStand) reads ~+100 ms LATER than hrr-0000155a _pcap_timestamp (+/-10-30 ms; hrr ~10-14 Hz/node).
  Evidence: sag min hrr 464 V @.881 vs TDMS 469 @.980; recovery 645 V hrr @01.181 vs TDMS @01.280; speed min hrr ~.755-.781 vs TDMS ~.880.
  Dyno_Settings "Time reference present" averages ~0.05, so the VeriStand clock is likely not sync-disciplined (INFERRED).
- At 17:34:00.70-.75 PT on the TDMS clock (and also .75-.80) everything is FLAT. Avg (min-max):
  - Dyno1 602 (590-619) Nm; Dyno3 656 (637-674) Nm; Dyno6 424 (414-436) Nm.
  - Bus 4 (BranchAVoltage4) 435 V; BS4 setpoints constant (400 V / 56000).
  - BCDM4 QI6A/QI1B/QI3B 0.9/1.3/1.8 A avg (peaks <=25 A); R1/R4/A4 0.0 A.
- In TDMS .80-.85 (= hrr .70-.75): dyno torque 583->2149 / 643->2026 / 409->1782 Nm (STA1/3/6). Bus 4 dips only to 426 V; BCDM4 still ~0-2 A.
- "Speed Command" = Simulation Models/Models/Home_Built_PID_lead_64_EPU{1,3,6}/Inports/Speed Command, fed by IVS UDP.
  It is the DYNO PID speed SETPOINT, not the FCS command.
  Its step (1226->1196 @.810, 1153 @.820 TDMS) drives the PID output:
  - Torque Out -612 -> -957 -> -1786.
  - Torque cmd EPU3 -436 -> -1287 @.830.
  - Measured torque spikes at .830; dyno velocity falls to ~1180 by .870-.880.
- UNIFIED CHAIN (hrr clock):
  1. UDP stall ~.50-.69.
  2. Dyno setpoint step ~.71.
  3. Dyno braking torque ~.72-.73.
  4. Motors 1/3/6 slow .741-.781 (only the stations with dynos; 2/4/5 flat).
  5. UUT drives surge to hold the FCS 1225 rpm.
  6. BCDM2 current rises; Batt Sim 2 current-limits at ~560 A.
  7. Bus 2 sags to ~465 V (.84-.88).
  8. Recovery ~1.18-1.25.
- Cory's (b), a dyno torque disturbance, is SUPPORTED. Cory's (a), Batt-4-bus current braking the windings, is NOT supported: bus 4 flat, BCDM4 ~0 A.
  Caveat: the Unico Batt 4 terminal current is not logged.
  The bus sag is an EFFECT. The initiator is the lab sim->dyno loop (EQUIPMENT).

## Re-check vs the Joby "980 Production EPU Dyno" DC-supply rating (2026-12-08; knowledge/epu_dyno_spec_980.md)
Hypothesis: IF Batt Sim 2 = 375 A continuous, with 150%/60 s = 562.5 A and 180%/3 s = 675 A. NOT confirmed. Neither Unico manual gives ratings or overload times.

BCDM2 QI branch-sum currents (5 ms means from exports/tr19_bcdm2_5ms.csv; these are LOWER bounds because branches saturate at ~316 A):

| Event | Time >562.5 A | Time >675 A | Peak | Outcome |
|---|---|---|---|---|
| 00.8 sag | ~160 ms, 00.910-01.185 | ~10 ms (00.970-.980) | 685 A (5 ms), 717 A (1 ms); then a plateau at ~540-570 A | NO trip |
| TR19 | ~75 ms, 18.040-18.110 | ~15 ms (18.100-.110) | 732 A (5 ms), 802 A (1 ms) | trip at 18.116 |

- OVERLOAD-TIMEOUT reading: NOT supported.
  - Each event spent <0.2 s above 150% and <20 ms above 180%. That is orders of magnitude short of the 60 s / 3 s timers.
  - The logged fault is FAST OVERCURRENT. That is the instantaneous hardware trip (805651 sec 5.6), not the user/inverter RMS (time-based) faults.
- What the ratings WOULD explain (if shared):
  - The ~560 A plateau sits at the 150% level (562.5 A). It looks like the supply riding its overload current limit, hence the voltage sag.
  - The TR19 peak (>=732-802 A) is above the 180% level, which is consistent with an instantaneous overcurrent trip.
  - The 00.8 event's brief ~685-717 A excursion did not trip. If the BCDM sum tracks the terminal current, the FAST OC threshold lies above ~717 A (and at or below the unmeasured true TR19 peak). That is above 180% = 675 A.
- Alternative for the plateau: BatterySimulator2_CurrentSetpoint = 56000, possibly 560.00 A (user current limit GP1182). 560 vs 562.5 A cannot be told apart with this data.
- Still needed: the Batt Sim 2 nameplate / "rated current" (GP25), "maximum current", the GP1182 user current limit and the FAST OC threshold from the Unico setups archive (CF-440238832); the Unico fault-log timestamp; and the terminal current.

## Which dyno rating applies? (2026-12-08, after the 980 R&D spec + Aamod's Dyno Power Limits.xlsx)
- Neither 980 sheet applies directly. The 980 dynos are San Carlos stands with their own TDMS locations ('980 Dyno' etc.); the ITL is 'ITL-Marina'.
  AMS records the ITL battery ports as "Unico Regen Dyno and Battery Simulator" 414997 / 414999, with no ratings.
- Torque flag: it STANDS regardless of which stand it is.
  - Design torque is 2000 Nm on BOTH 980 sheets. It is an EPU-mounting/coupler limit, not the dyno-motor rating.
  - The ITL's own software clamps the dyno PID at -2000.0 Nm and the commands at ~1400 Nm.
  - Measured 2149 Nm (STA1) / 2124 Nm (STA3, session max) exceeds those limits.
- Batt Sim 2 current, the same verdict under either rating set:

  | Rating set | Ref level | :00.8 event | TR19 |
  |---|---|---|---|
  | Production | 562.5 A (150%) | ~160 ms above | ~75 ms above |
  | Production | 675 A (180%) | ~10 ms above | ~15 ms above |
  | R&D | 656.25 A (175%) | ~15 ms above (00.970-.980) | ~20 ms above (18.095-.110) |

  - All of these are far below the 3 s / 20 s / 60 s timers, so this is NOT an overload timeout.
  - The fault is FAST OC (instantaneous). Its empirical threshold is above ~717 A (the :00.8 event did not trip) and at or below the true TR19 peak (>=802 A, sensor-limited).
- ~560 A plateau: the 562.5 A production-overload match is coincidental-looking.
  - The more direct ITL explanation is the Batt Sim 2 user current limit: CurrentSetpoint 56000, likely 560.00 A (INFERRED scaling).
  - The R&D 656 A level cannot explain the plateau.
- To confirm: the ITL Unico setups archive (CF-440238832: GP25 rated current, maximum current, GP1182 user current limit) and the nameplates of the 414997 supply and the 942154 dyno drive.
