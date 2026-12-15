# ITL Dynos & Dyno Cabinets (first cut 2026-12-08, Dizzy; UNREVIEWED)

OPEN (Zoe 2026-12-10) (TODO.md Open confirmations): OC-21 RF-2000 range; OC-22 the torque-command / PID minima are intentional?; OC-23 torque scalar meaning; OC-25 STA1/6 assets, motor/VFD make, cabinet IDs.

Source keys: [AMS]=AIR-6678 inbound refs (Jira Insight, pulled 2026-12-08; snapshot
knowledge/itl_inventory_AIR-6678.csv). [CF-xxx]=Confluence page id on wiki.na.joby.aero.
[SL]=Slack. Raw source text is in the cited page; nothing here is inferred unless marked INFERRED.

## What the ITL has
- Active loading on 3 thrust stations (STA 1, 3, 6) + 6 control surfaces. [CF-554236633 Integrated Test Venue Overview]
  - EPU dyno x3, tilt dyno x3, CS dyno x6 (A2, A4, R1, R3, R4, R6), VP + rotating-frame dyno x3.
  - Physical UUT on STA 1/3/6: EPU, tilt actuators + linkage, VPA. Motors/actuators on BCDM 1 & 3 are emulated/sim only.
- EPU dynos are Unico-driven (see unico_cabinets.md). Only ONE Unico Dyno is an AMS asset:
  INFRA-14536 "Unico Dyno", model 942154, SN 66212820080, "STA3 ITL Dyno". [AMS] -> STA1/STA6 EPU dyno assets TBD.
- Tilt dyno motors are Siemens, stator cooled directly by the facility chiller; 3x, ">$100k/ea, long lead". [CF-444794639 ITL Facility Chiller]
- Mechanical (all [AMS]):
  - Rigid coupler PN 554339-001: INFRA-94424 (STA1), INFRA-94426 (STA6), INFRA-94428 (STA3; "retorqued, loctited, new nord locks").
  - Inertial disk PN 533149-001: INFRA-94430 (STA1), -94432 (STA3), -94434 (STA6).
  - ZeroMax-to-wine-glass coupler 554338-001, INFRA-85817 (STA6).
- Dyno instrumentation [AMS]: EPU torque transducers Manner RF-2000-164 (STA1 INFRA-84432 SN126044;
  STA3 INFRA-15165 SN103820; STA6 INFRA-15164 SN125869). Tilt load cells Interface REC-1K (INFRA-15161/15162),
  STA3 tilt torque WMC-10K-1395 (INFRA-84463). Dyno position encoders Renishaw MB049DCC19BDNT00 (STA1 INFRA-15127, STA3 INFRA-15126).
  CSA dynos: Futek LCB200 shear-force + Renishaw MC115 encoders. Read via NI 9145 EtherCAT chassis (daq_veristand.md).

## Dyno cabinets (6 per role description)
Power-ON order [CF-576479484 2.3.1 ITL Power ON procedure; CF-503415604 ITL Startup Checklist]:
- Propulsion "Combo" dyno cabinets STA 1, 3, 6: 480VAC switch ON -> E-stop pull out -> Tilt Safety ON -> VPA Safety ON.
- CSA/CSI dyno cabinets A2, A4, Ruddervator (R1-R6): 480VAC ON -> E-stop pull -> CSA Safety ON.
- Control-room switch panel: VFD 1 / VFD 3 / VFD 6 FAULT RESET, then later VFD 1/3/6 MOTOR ON (as required).
- Shutdown: each cabinet E-stop PUSH -> 480VAC OFF (after dyno panel switches OFF, chiller OFF). [CF-576479484]
- Cabinet IDs for the 6 dyno cabinets: TBD (only E-stop cabinet 0859 and Unico 0610/1310 have IDs in the procedure).

## Known nominal values
- VP encoder correct angle ~66 deg; tilt ~90 deg; if off, dyno_pid window > actuator tab > toggle Encoder Reset 0->1->0. [CF-576479484]
- Unico max speed set to 1400 RPM: the dyno has a 1400 RPM limit (CONFIRMED (Zoe 2026-12-10)). [CF-404295790 ITL control software release]
- Torque checks: inertial disk to Al coupler 30 Nm (daily); EPU-to-crown 12 Nm, crown-to-adapter 5-10 Nm, Al coupler 36 Nm (bi-weekly);
  large AC motors 60 g Mobil Polyrex EM grease semi-annually. [CF-576479484]
- Rigid coupler: 24x M10 @ 48 ft-lb, adapter M18 @ 325 ft-lb, star pattern; laser-align (TKSA 41) after install and again
  after a few hours. Hardware has a history of backing out. [CF-658637514 Rigid Coupler Notes; Jira CST-30825]

## Known failure modes (equipment)
- STA1 RVIT (instrumented-blade pitch sensor, TDMS 6_AI2, STA1 only, since 2026-09-28): its harness was found BROKEN (Zoe inspection 2026-12-10).
  It was the single prime cause of the 2026-12-09 STA1 event (dyno torque surge + string-pot fault, unified 2026-12-10). See knowledge/als_vp.md "STA1 string-pot fluctuation 2026-12-09".
- Dyno stays disabled (yellow) after switch on -> switch off, press the fault-reset breaker button on top of the switch, switch on. [CF-561795221 ITL Troubleshoot Guide]
- Turning the lab off with DC contactors closed (650 V on LRUs in READY) -> tilt state 227 and rapid tilt temperature rise. [CF-561795221]
- STA6 dyno "LOAD MARK" fault = encoder failure; speed reads 0, triggered even by hand rotation (2026-07-02). [SL #integration-test-lab EOD 7/2/26]
- STA3 EPU dyno overspeed event: RCCA under CST-25977 (deck on SharePoint 006 RCCA). [SL #itl_wp-a_lab-integration 2026-10-06]
- Dyno speed mode goes unstable with the inertia-disk assembly; larger torque oscillations at takeoff (2026-10-20). [SL #itl_wp-a_lab-integration]
- STA1 and STA6 got the "100% inertial disk + new stiff coupler" around 2026-10-26. [SL #integration-test-lab weekly plan 10/26]

## Rating reference (2026-12-08)
- Joby "980 Production EPU Dyno" spec: 1200 Nm 0-1100 rpm / 138 kW 1100-1300 rpm continuous, 4000 max speed;
  inverter 150%/60 s; inertia 1.011 kg*m^2; design torque 2000 Nm (SF>3).
- Joby "980 Motor Dyno" (R&D) spec: 3581 Nm / 263 kW, 2700 rpm, 175%/20 s, 7.964 kg*m^2. See knowledge/motor_dyno_spec_980_rnd.md.
- CONFIRMED (Zoe 2026-12-10): the ITL STA1/3/6 dynos are NOT the 980 dynos, but they use SIMILAR hardware. NAMING RULE: never call the 980 dynos the ITL dynos.
- ITL rating evidence (TDMS, TR19 session 2026-12-07; all are ITL SOFTWARE limits, not nameplate ratings):
  - OPEN/UNKNOWN (OC-22; Zoe unsure): 'Torque Out 2' reached exactly -2000.0 Nm and EPU1/EPU3_Dyno_OutPut Torque bottomed at ~-1398/-1399 Nm in the session.
    These are observed minima. Whether they are intentional clamps is NOT established.
  - OPEN (OC-23): the drive torque scalar is ~24.08 counts/Nm (32767 counts ~ 1361 Nm); its meaning is unknown.
  - Unico max speed setting is 1400 [CF-404295790].
  - OPEN (OC-21): Torque transducers Manner RF-2000. The 2000 Nm range is inferred from the model number; no datasheet found online 2026-12-10.
  - CONFIRMED (Zoe 2026-12-10): the ITL torque margin / design torque is 2000 Nm. FLAG STANDS: the measured 2149/2124 Nm (STA1/STA3, :00.8 event) exceeded the 2000 Nm margin.
  - Nameplate ratings for the ITL dyno motors / Unico 942154 drives: STILL UNKNOWN.

## TBD / needed
- Dyno motor ratings (torque/speed/power), VFD make and model, cabinet IDs and AMS keys for STA1/STA6 EPU dynos and the tilt/VP/CSA dynos. Need: dyno and VFD manuals, cabinet nameplates.
- RESOLVED (Zoe 2026-12-10): REC-1K SN 1156030A = STA6 tilt per AMS (INFRA-15161); AMS is authoritative. The conflicting source is CF-561793631 "ITL Lab Equipment Calibration" (TES space, v59, 2026-05-20, marked out of date), which says STA1.
- Calibrations past due per AMS: INFRA-84463 STA3 tilt torque (due 2026-10-02), INFRA-15161/15162 REC-1K (10-13 / 10-16).
  Due soon: INFRA-84444/5/6 Futek LCB200 (2026-12-10), INFRA-15164 STA6 torque (2026-12-18).
