# Dizzy Gillespie (lab_equipment_expert) -- TODO (Zoe queue)

Open items Zoe is tracking for this agent: tasks Zoe has queued for it, and anything that
needs Zoe's attention (a decision, confirmation, access, input, or approval). Worklog,
findings and references stay in MEMORY.md -- this file is just the queue Zoe reviews.

Format -- one item per line, newest first:
- [ ] (YYYY-MM-DD / by <who>) [tag] <the task or the ask> -- <why / context / where detail lives>
(Put any [active]/[awaiting closure]/[blocked] tag AFTER the date paren.)

When done, check the box [x] and keep the line for history. For a diagnostic finding, also
add a reference case to MEMORY.md.

## Open
- [x] (2026-12-10 / by Dizzy) CLOSED 2026-12-10: STA1 string-pot fluctuation 2026-12-09 16:48:31-40.5 PT -- equipment fault: broken STA1 RVIT = single prime cause (dyno surge + EPU1 current transient downstream, unified 2026-12-10 per Zoe); confirming test = isolate RVIT and re-run STA1 (detail: knowledge/als_vp.md, MEMORY RC-002).
- [x] (2026-12-10 / by Dizzy) CLOSED 2026-12-10 (closed by Zoe): Why STA1 alone saw the min-pitch dyno torque surge 2026-12-09 16:48:31-40 -- the STA1 RVIT break (16:48:30.397) corrupted blade-pitch feedback, running away the STA1 dyno/sim aero-load command (only STA1 has an RVIT); not the 12-07 speed-command step (see MEMORY RC-002).
- [ ] (2026-12-10 / by Dizzy) TR19 dyno torque figures are saturated -- Dyno1/3/6 peg at ~2149/2144/2150 Nm (transducer ceiling), so the TR19 2149/2124 Nm 'exceeded 2000 Nm' values are lower bounds and the true peak is unknown; correct dynos.md / RC-001 wording and confirm the Manner RF-2000 range (OC-21).
- [ ] (2026-12-08 / by Dizzy) [blocked] (context only, low priority) ALS dashboard URLs -- the 4 ITL ALS dashboards are Grafana (out of my data scope, per Zoe 12-08), so I work from main.tdms.* instead. A URL list would only help me match channel names to what operators look at.
- [x] (2026-12-08 / by Zoe) TR19 Battery 2 unexpected fault -- VERDICT: EQUIPMENT protection, correctly applied (not spurious). Batt Sim 2 = Unico E27 battery simulator (S2000 hw). FAST OC = instantaneous hw trip (805651 sec 5.6). The trigger was a ~100 ms BCDM2 current surge 356->710+ A (~235 kW steady before it), driven by a sim speed-command step (1225->1157 rpm) that spiked dyno torque ~2.5x on all 3 EPUs while one sim carried all high-power load. Open: configured Unico setups (max current, user current limit GP1182, cont rms trip -- the manuals give no numbers), Unico terminal current + fault log (not in TDMS), scaling of BatterySimulator2_CurrentSetpoint=56000 (560 A?). UPDATE 12-08: the lead-in shows a 185-190 ms sim/UDP stall (17:34:17.733-.918 PT) then a catch-up burst carrying the step; the local DAQ is continuous. Trigger likely an IVS/UDP stream discontinuity (ask IVS / lab-SW). Precursor found 17:34:00.8 PT (same mechanism; current-limited at ~560 A, bus 2 sagged to ~465 V, recovered, no trip). Reconciled w/ Cory 12-08: one chain, dyno-setpoint step -> dyno braking -> drive surge -> Batt 2 limit/sag (Cory's (b)); TDMS clock ~+100 ms vs hrr. 12-08 rating re-check vs the Joby 980 dyno spec (applies only IF shared, unconfirmed): the ~560 A plateau = 150%; the trip = instantaneous FAST OC above 180% (675 A); NOT an overload timeout (<0.2 s >150%). Need the Batt Sim 2 rated / max current + GP1182 from the Unico setups archive to confirm. 12-08 UPDATE: both 980 sheets (production + R&D) are San Carlos stands, not the ITL. Under either rating the trip is an instantaneous FAST OC above ~717 A; the plateau is likely the 560 A user limit. Detail: knowledge/batt_sim2_trip_TR19.md; MEMORY RC-001. CLOSED 2026-12-09 by Zoe: root-caused as correct equipment protection -- Batt Sim 2 (Unico E27) tripped on an instantaneous FAST OC; the bus-2 sag was an EFFECT of a sim/dyno-driven drive surge, not a Batt Sim 2 fault. Confirmed jointly by Cory (motor) + Dizzy (equipment). Residual nameplate/setups confirmations tracked under the separate [blocked] item.
- [x] (2026-12-08 / by Dizzy) Locate the ITL equipment-state data path -- CLOSED 2026-12-08 per Zoe: the path is main.tdms (VeriStand TDMS: all_groups + properties_file, filtered properties:location='ITL-Marina'); see knowledge/als_common.md. The ALS dashboards are Grafana (out of scope). Residual gaps (Unico fault log / terminal current, chiller data) are tracked under the TR19 item and cooling.md.
- [x] (2026-12-08 / by Dizzy) Unico manuals -- CLOSED 2026-12-08: Zoe supplied 806836_141 (Unico E27 Battery Simulator-Tester) + 805651_571 (Unico S2000 Regenerative Charging Unit) + 4 Delta SM15K docs in ./textbooks; digested in MEMORY.
- [ ] (2026-12-10 / by Zoe) [blocked] Open confirmations (KB review 2026-12-10) -- remaining unconfirmed items from REVIEW_SHEET.md, consolidated in the "Open confirmations" list below; awaiting Zoe / lab-ops answers. Nameplate ratings (OC-18) stay in their own [blocked] item.
- [x] (2026-12-08 / by Dizzy) CLOSED 2026-12-10: reviewed by Zoe 2026-12-10, corrections applied (REVIEW_SHEET.md). Build the equipment knowledge base -- read the ITL asset inventory (AIR-6678 inbound refs), relevant Confluence lab handbooks, and the lab command-log structure; write per-subsystem notes in ./knowledge (dynos, Unico/Dyno cabinets, cooling, lab power & emulators, DAQ/VeriStand) and digest key facts into MEMORY.md. First cut done 2026-12-08 (5 notes + AMS CSV + MEMORY digest + RC-001), awaiting Zoe review/corrections.
- [x] (2026-12-08 / by Zoe) Supply equipment manuals/datasheets for ./textbooks -- CLOSED 2026-12-08: 6 PDFs supplied (Unico battery sim + DC-link, Delta SM15K x4). Still missing (nice-to-have): chiller service manual, dyno/VFD manuals, Bloomy BS1200, load-array datasheet.
- [ ] (2026-12-08 / by Dizzy) [blocked] ITL EPU dyno + Batt Sim nameplate ratings -- both Joby 980 dyno spec sheets are San Carlos stands, not the ITL. Need the Unico setups archive (CF-440238832: GP25, max current, GP1182) and the nameplates of the 942154 dyno drive and the 414997/414999 supplies, to confirm the ITL torque envelope and the Batt Sim 2 current limits. Ask Zoe / lab-ops for access or photos. Flag: :00.8 dyno torque 2149 Nm exceeds the 2000 Nm design torque and the ITL -2000 Nm PID clamp.

## Open confirmations (from the KB review, Zoe 2026-12-10; numbers = REVIEW_SHEET.md items; not checkbox items)
TR19 / batt_sim2_trip_TR19.md:
- OC-3  BatterySimulator2/4_CurrentSetpoint 56000 = 560.00 A (Unico GP1182 user current limit). Confirm by: VeriStand scaling / Unico setups.
- OC-4  The ~560 A plateau at 17:34:00.9 PT = Batt Sim 2 at its user current limit. Confirm by: GP1182 + current-limiting mode.
- OC-5  FAST OC threshold > ~717 A. Confirm by: Unico "maximum current" / FAST OC level.
- OC-9  TDMS dyno "Speed Command" inport is fed from IVS UDP. Confirm by: VeriStand system definition.
- OC-10 TDMS ~+100 ms (+/-10-30) later than hrr; VeriStand not time-synced? Confirm by: lab SW.
- OC-11 hrr nodes 34/38/45 = bus 2, 35/39/44 = bus 4. Confirm by: ITL node -> BCDM map.
- OC-12 Batt Sim 2 RMS headroom (~360 A for 2.5 min without an RMS fault). Confirm by: contin rms trip setting.
Unico / unico_cabinets.md:
- OC-14 Batt Sim 2/4 run the E27 app 806836.141. Confirm by: setups archive / drive program number.
- OC-15 Port = cabinet 0610, Starboard = cabinet 1310. Confirm by: cabinet labels.
- OC-16 Modbus 5 "Dyno4 Starboard" drives STA6 (CF-437584570 says "EPU5"). Confirm by: EtherCAT config / lab-ops.
- OC-18 Batt Sim / dyno-drive ratings -> tracked in the [blocked] nameplate item.
Dynos / dynos.md:
- OC-21 Manner RF-2000 range (2000 Nm inferred; no datasheet found online 2026-12-10). Confirm by: datasheet / cal cert.
- OC-22 Dyno PID -2000 Nm and ~-1400 Nm torque-command minima: intentional clamps? (Zoe unsure.) Confirm by: VeriStand model config.
- OC-23 Drive torque scalar ~24.08 counts/Nm: meaning unknown.
- OC-25 STA1/STA6 EPU dyno assets, dyno motor/VFD make/model, 6 dyno cabinet IDs.
980 specs (low priority, keep lean):
- OC-26 980 DC supply = EPU-side supply; OC-27 red cells meaning; OC-28 max-speed unit.
Lab power / lab_power.md:
- OC-29 (Dizzy action) Add the official SM15K DATA SHEET (current rev) to ./textbooks. Ratings already found in a public copy: SM1500-CP-30 0-1500 V/+/-30 A, SM70-CP-450 0-70 V/+/-450 A.
- OC-30 (Zoe to close) Which SM1500s are live vs "Alternative BCDM1/4".
- OC-31 Bloomy 1200 SN conflict: AMS vs CF-561793631 "ITL Lab Equipment Calibration" (09CT2122-0621/-0616 at C7-0731).
ALS notes:
- OC-33 NI-9145 slave -> station map.
- OC-34 CSA A2/R3/R6 ~55 deg in TR19 hover: unexplained.
- OC-35 Tilt position in radians; load-channel units/signs.
- OC-37 Tilt slave-2 loop at Load_Cmd 0 (intentional?); VP status/interlock bits not logged.
