# ITL Lab-side Power: Facility, 24 V, Lab Supplies, Emulators, Load Banks (first cut 2026-12-08, Dizzy; UNREVIEWED)

Boundary: I own the LAB supplies/emulators. The vehicle BCDM/BMB/BMS under test belong to the ESDS SME.

## Facility / 24 V
- Power-on chain: lab power + generator -> E-Stop Cabinet 0859 MAIN-SWITCH ON. This enables 24 VDC for DAQ and PoDL;
  all 4 hanging lab voltage safety lights should be GREEN. Then "DAQ+" switch and "PODL" breaker-board switch ON. [CF-576479484; CF-503415604]
- Ground check: open the 3 ground CBs (Far LW, Fuselage, Tail) and measure 80-120 kOhm across the open CB, then close all AC/lab ground-bridge CBs. [CF-576479484]
- Generator is shared with FT. LOTO since 2026-02-13 (ITL red lock, FT orange; the locks are keyed alike). Root cause: ITL power was cut mid-test on 2026-02-12. [SL #itl_wp-j_facilities]
- 24 V supplies [AMS]: Meanwell RCP-1UI "DAQ24V" (INFRA-13242, DAQ power), Meanwell RCP-1UI "PODL24V" (INFRA-13243, PoDL breaker box),
  Siemens SITOP PSU200M 6EP1334-3BA10 (INFRA-85045, STA6 24 V).
- Safety light controller: ControlByWeb X-412-I (INFRA-86287). [AMS]

## HVDC battery sources (feed BCDM 1-4)
- Battery 2 and Battery 4 are Unico battery-simulator ports, not real packs (see unico_cabinets.md). [CF-437584570; CF-576479484]
- BCDM1/BCDM3 sources ("HVDC Batt 1/3"), from AMS [all Delta Elektronika]:
  - SM1500-CP-30: BCDM3 Power Source (INFRA-13240), "Alternative BCDM1" (INFRA-13233), BCDM2 (INFRA-13239), "Alternative BCDM4" (INFRA-13237).
  - SM70-CP-450 x~11: per-branch CC/CV supplies for BCDM1 and BCDM3 (e.g. INFRA-13230 "BCDM1 CC on branch A", INFRA-13229 "BCDM1 CV on positive").
  - CONFIRMED (Zoe 2026-12-10): BCDM2/4 are normally fed by the Unico Batt Sims; a Delta SM1500 occasionally substitutes (hence the AMS "BCDM2 Power Source" Delta label).
    OPEN (OC-30, Zoe to close): which SM1500s are live vs the "Alternative BCDM1/4" units.
- Ratings: SM1500-CP-30 = 0-1500 V / +/-30 A; SM70-CP-450 = 0-70 V / +/-450 A; 15 kW, bidirectional.
  These are SM15K-series models, so the SM15K product manuals in ./textbooks cover them. The per-model ratings are in the separate SM15K DATA SHEET
  (public copy found 2026-12-10, e.g. DATA-SHEET_SM15K_V201908). OPEN (OC-29): add the official current-revision data sheet to ./textbooks.
- VeriStand controls DE (Delta) and EA power supplies over SCPI/TCP (Instrument Addon). [CF-525078770; CF-404295790]
- Battery voltage sensing before the BCDM: Verivolt ISOBLOCK V-1C 1000 V:10 V (e.g. INFRA-29816 "Battery 3 voltage (before BCDM)"). [AMS; CF-561793631]

## BMB (battery module board) supplies
- Delta SM400-AR-4, one per battery: BMB1 INFRA-13231, BMB2 INFRA-13225, BMB3 INFRA-13227, BMB4 INFRA-13226. [AMS]
  BMB1+2 sit at DC Rack #1 and BMB3+4 at DC Rack #2; turn them on and check that the OUTPUT ON light is lit. [CF-503415604; CF-576479484]
- 28x real Battery Module Boards (PN 201704-012) are AMS Parts; they are UUT, not mine. [AMS]

## Cell emulators (Bloomy)
- Bloomy Battery Simulator 1200 (cell voltage/temperature emulator): INFRA-14245 SN 09CT2122-0621 ("Emulator 2"),
  INFRA-92883 model 1200-00006 SN 07CT1321-0543 ("Bloomy 1200 - 1"). CF-561793631 "ITL Lab Equipment Calibration" (TES, v59 2026-05-20, out of date) lists SNs 09CT2122-0621 and 09CT2122-0616 at C7-0731.
  OPEN (OC-31): the SN set conflict. [AMS; CF-561793631]
- Bloomy 1 is at 10.21.140.115 (TCP 12345 / UDP 54321); Bloomy 2 at 10.21.140.215 (TCP 12346 / UDP 54322).
  Nominal setup: all cells 3.9 V and 120 mA source, all cells enabled BEFORE lab on; monitor in VFT BMS > Detailed Pack View. [CF-537027933 Bloomy Cell Fault Injection]

## Load banks
- Resistor Load Array PN 548030-001 x7 (C1-C7): INFRA-94738 through INFRA-94750, SN 019-025. FUNCTION (CONFIRMED (Zoe 2026-12-10)): the load arrays make the ESC ports to the emulated parts draw current. Ratings TBD. [AMS; Zoe]
- "Add control to enable resistor load bank" appears in VeriStand 00.01.00, in the mini-ITL (SCITL) section.
  The same release sets the EA PS limits: current max 4, power max 2500. These are SCITL values, not ITL. [CF-404295790]

- Delta SM15K manuals now in ./textbooks: 15 kW/unit, regulating CC/CV/CP limits (no trip), OL 102.5% / PROT 105% voltage. [SM15K_prod_manual sec 8.3]
- Batt 2/4 Unico simulator: see batt_sim2_trip_TR19.md.

## TBD / needed
- Battery 2/4 Unico port current/power/time limits and trip thresholds (TR19), plus which SM1500s are live vs "alternative".
- Delta and Bloomy datasheets; load-array rating. Need: the WP F attachments (CF-279447644 "Delta Elektronika PS Manuals",
  "Unico Power Supply Manual") and the ESDS test plan JED00244.
