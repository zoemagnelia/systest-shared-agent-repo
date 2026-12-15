# ITL DAQ / VeriStand / Fault-Injection Hardware (first cut 2026-12-08, Dizzy; UNREVIEWED)

## Control architecture [CF-404295790 ITL control software release; CF-525078770 Lab Control SW Veristand]
- VeriStand on a real-time NI PXI chassis is the main HIL. A control-room Windows PC runs the UI (ITL Launch, LabVIEW).
  The web server allows HTTP POST/GET scripted control.
- PXI hardware [AMS]: PXIe-8881 controller (INFRA-47260), PXIe-1095 chassis "Chassis 8" (INFRA-15155), PXIe-6509 DIO x2,
  PXIe-6365 MIO x2, PXI-4353 temperature, PXI-2520 80-ch relay, PXI-6683H GPS/IRIG-B/1588 sync, PXIe-8425 and PXIe-8238 Ethernet.
- EtherCAT: Port 0 = Unico network; Port 1 = NI 9145 chassis. The aileron, CSA, pitch and tilt dynos run one shared FPGA bitfile on the 9145s. [CF-437584570; CF-404295790]
- NI 9145 chassis (one per dyno cabinet; cabinet IDs C5-0551, C5-0552, E10-1050, C11-1154, B8-0858, B9-0954, B9-0953). Typical slots:
  NI-9237 for load cells, SEA-9521 for encoders, NI-9205 for torque transducer and VP string pot. [CF-561793631 ITL Lab Equipment Calibration; page says OUT OF DATE, use AMS]
- Also NI 9269 AO, 9375 DIO, 9482 relay and 9219 AI modules. [AMS]
- KEB high-power fault-injection contactor cabinets: Left (BCDM 1 & 2) and Right (BCDM 3 & 4), with a relay map per HV+/HV-/HVIL/DC-link. [CF-437584570]
- Installed lab SW: VeriStand ITL 00.00.10, ITL Launch.exe 01.02.09, Launch Web Server 1.0.0.16, Jewel PoDL III 02.00.04,
  Motor & Resolver FI 00.02.03, Aruba KB.16.11.0027. [AMS AIR-6678 attributes, updated 2026-12-07]

## Fault-injection STE [all AMS]
Motor-phase FI STE 518873-001 (STA1/3/6), small motor phase STE 519036-00x, resolver STE 519388-00x, Acromag FI control boxes
524200-003 x6, EPU FI interface 549184-001 (6; -03 and -04 OUT OF SERVICE), VP FI interface 549183-001 (6; -03 and -04 OUT OF SERVICE),
HVDC FI STE 547480-001/-002 (L/R), PoDL breaker/FI boxes 528984-002, SeaLevel 463M-OEM boards x6, ESC suppression boards 551855-001 x6.
(PoDL network behaviour -> Herbie; motor/resolver behaviour -> Cory.)

## Sensors [AMS]
Verivolt ISOBLOCK current (I-ZF 300 A:10 V, 20 A:10 V) and voltage (V-1C 1000 V:10 V) sensors on QI/BCDM/contactor-cabinet circuits.
See dynos.md for the dyno transducers.
- AMS shows 4 PXI modules (INFRA-15150/15152/15156/15157) "Not Calibrated", due 2023-10. CONFIRMED stale record (Zoe 2026-12-10).

## Command log: main.system_test.command_log (SELECT only, 2026-12-08)
- Columns: Timestamp (string, local PT), Lab, Script, Args, Success.
- Rows: itl1 8,886 (2026-03-13 to 2026-12-07); scitl1 12,394; scitl2 32,241; critl 5,883.
- ONLY two scripts exist in every lab: `poe_control` (PoDL power groups: enable/disable_group adm_boards, edrg, vscg,
  all_lru_boards, inv_boards, bcdm_boards, vnc_boards, erg, dual-radio...; flags -b/-s/-p/-P/-R/-B psu) and
  `act_reset` (LRU resets: BatteryManagementSystem, QuadInverter, ControlSurfaceInverter, FlightComputer, VehicleNavigationComputer).
- Success = 'True' on 100% of rows in every lab, so it is not a usable pass/fail signal.
- IMPLICATION: dyno, Unico, chiller, HVDC-supply and E-stop actions are NOT recorded in command_log. They are operator actions
  in VeriStand / the switch panel. Equipment state has to come from elsewhere (TBD).
- hrr emulator tables exist (e.g. main.hrr.ebatterymanagementsystememulatorpackandchassisvoltagecontrolmessage), but that table had
  no rows from the 5 ITL recorders since 2026-11-01. No dyno/Unico/Bloomy/Delta/chiller table was found in main.hrr.

## STA1 RVIT (cross-ref)
- STA1 RVIT (instrumented-blade pitch sensor, TDMS 6_AI2, STA1 only, since 2026-09-28): its harness was found BROKEN (Zoe inspection 2026-12-10).
  It was the single prime cause of the 2026-12-09 STA1 event (dyno torque surge + string-pot fault, unified 2026-12-10). See knowledge/als_vp.md "STA1 string-pot fluctuation 2026-12-09".

## TBD / needed
- UPDATE 2026-12-08: VeriStand TDMS IS in Databricks (main.tdms.all_groups + properties_file, location 'ITL-Marina'); see als_common.md.
  RESOLVED (Zoe 2026-12-10): Unico fault codes/state and the Batt 2/4 terminal current are logged in the Unico software on the VeriStand PC
  in the ITL control room (not in TDMS). This is the data path for the TR19 fault-log / terminal-current residuals.
- (superseded) Where VeriStand channel data (Embedded Data Logger to TDMS; "ITL Launcher Data Log ON") lands, and whether it is in Databricks.
  That is the likely home for dyno, Unico and supply telemetry. Ask: lab SW owner (Otto Dalmady / zijun.cheng per Slack).
