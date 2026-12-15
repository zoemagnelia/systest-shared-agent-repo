# S4 ESC Ethernet Switch Port Map — 6-switch POR (2.1B)

<!-- JOBY CONFIDENTIAL — EAR ECCN 9E991. Keep on Joby infrastructure; do not send to external services. -->

Source: `Ethernet Switch 2.1.xlsx`, tab **6-switch POR (2.1B)** (imported 2026-12-03).
Authoritative LRU<->port/connector/pair map for each of the 6 Ethernet Switch Computers (ESCs).
Applies to the **aircraft**, and to **SCITL / SCITL2**, which mirror the aircraft topology.
(The ITL bench has a different, reduced layout — NOT covered here; see the ITL tab if needed.)

## ESC naming
- **Blue network:** Blue 1 = e1, Blue 2 = e2, Blue 3 = e3
- **Green network:** Green 1 = e4, Green 2 = e5, Green 3 = e6
- **Purple network:** Switch Purple 1 (20383-009 ESC, different connector key) — all data ports Spare; carries VNSC/HRR per analysis column. Not detailed here.
- `_position_of_originator` in HRR telemetry = e1..e6. Port columns below: **TTTech port**, **100M (user-app) port**, **60V port number as reported in CMessage** (the one that shows up in `eesclruportnetworkphystatusmessage` / port-stat queries).

## Uplink / interconnect ring (CRITICAL)
Each ESC joins its network ring through two 1Gbps interconnect ports. These carry the data uplink between ESCs; HV loss on an upstream ESC can still cut a downstream ESC's data path.

| ESC | J6 pair 1 (TTTech 5, 100M 3) | J8 pair 3 (TTTech 2, 100M 2, 60V 18) |
|---|---|---|
| Blue 1 (e1) | Uplink: Blue 2 to Blue 1 | Blue 3 Uplink |
| Blue 2 (e2) | Uplink: Blue 3 to Blue 2 | Blue 1 Uplink |
| Blue 3 (e3) | Uplink: Blue 1 to Blue 3 | Blue 2 Uplink |
| Green 1 (e4) | Uplink: Green 2 to Green 1 | Green 3 Uplink |
| Green 2 (e5) | Uplink: Green 3 to Green 2 | Green 1 Uplink |
| Green 3 (e6) | Uplink: Green 1 to Green 3 | Green 2 Uplink |

Resulting ESC<->ESC links (verified against telemetry, Herbie RC-2):
- Blue ring: **e1 J6p1 <-> e2 J8p3** (B1<->B2), **e2 J6p1 <-> e3 J8p3** (B2<->B3), **e3 J6p1 <-> e1 J8p3** (B3<->B1)
- Green ring: **e4 J6p1 <-> e5 J8p3** (G1<->G2), **e5 J6p1 <-> e6 J8p3** (G2<->G3), **e6 J6p1 <-> e4 J8p3** (G3<->G1)
- Uplinks are the gig ports (SQI 7 when up, 0 when down).

## Master port map (all connectors/pairs x 6 ESCs)
Each ESC cell is `FIN — LRU (max power)`.

| Connector | Pair | TTTech | 100M | 60V(CMsg) | Rail | Blue 1 (e1) | Blue 2 (e2) | Blue 3 (e3) | Green 1 (e4) | Green 2 (e5) | Green 3 (e6) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| J4 | 1.0 | 20.0 | 16.0 | 16.0 | 60V | BCD02 — Battery Control and Distribution Module 2 (40.0W) | BCD03 — Battery Control and Distribution Module 3 (40.0W) | BCD04 — Battery Control and Distribution Module 4 (40.0W) | BCD02 — Battery Control and Distribution Module 2 (40.0W) | BCD03 — Battery Control and Distribution Module 3 (40.0W) | BCD04 — Battery Control and Distribution Module 4 (40.0W) |
| J4 | 2.0 | 19.0 | 15.0 | 15.0 | 60V | CVA01 — Aileron 1, Inverter (12.0W) | CVA04 — Aileron 4, Inverter (12.0W) | CVA03 — Aileron 3, Inverter (12.0W) | CVA01 — Aileron 1, Inverter (12.0W) | CVA04 — Aileron 4, Inverter (12.0W) | CVA03 — Aileron 3, Inverter (12.0W) |
| J4 (Wing) | 3.0 | 18.0 | 14.0 | 14.0 | 60V | EPU10 — Electric Propulsion Unit 1, Side 1 (Side A) (36.0W) | EPU40 — Electric Propulsion Unit 4, Side 2 (Side B) (36.0W) | EPU30 — Electric Propulsion Unit 3, Side 1 (Side A) (36.0W) | EPU10 — Electric Propulsion Unit 1, Side 1 (Side A) (36.0W) | EPU40 — Electric Propulsion Unit 4, Side 2 (Side B) (36.0W) | EPU30 — Electric Propulsion Unit 3, Side 1 (Side A) (36.0W) |
| J4 (HEP.2M.514.XLNP) | 4.0 | 17.0 | 13.0 | 13.0 | 60V | EPU20 — Electric Propulsion Unit 2, Side 1 (Side A) (36.0W) | EPU30 — Electric Propulsion Unit 3, Side 2(Side B) (36.0W) | Spare Port | EPU20 — Electric Propulsion Unit 2, Side 1 (Side A) (36.0W) | EPU30 — Electric Propulsion Unit 3, Side 2 (Side B) (36.0W) | Spare Port |
| J5 | 1.0 | 16.0 | 12.0 | 12.0 | 60V | CVR02 — Ruddervator 2, Inverter (12.0W) | CVR01 — Ruddervator 1, Inverter (12.0W) | CVR03 — Ruddervator 3, Inverter (12.0W) | CVR02 — Ruddervator 2, Inverter (12.0W) | CVR01 — Ruddervator 1, Inverter (12.0W) | CVR03 — Ruddervator 3, Inverter (12.0W) |
| J5 | 2.0 | 15.0 | 11.0 | 11.0 | 60V | CVR05 — Ruddervator 5, Inverter (12.0W) | CVR04 — Ruddervator 4, Inverter (12.0W) | CVR06 — Ruddervator 6, Inverter (12.0W) | CVR05 — Ruddervator 5, Inverter (12.0W) | CVR04 — Ruddervator 4, Inverter (12.0W) | CVR06 — Ruddervator 6, Inverter (12.0W) |
| J5 (Tail) | 3.0 | 14.0 | 10.0 | 10.0 | 60V | EPU60 — Electric Propulsion Unit 6, Side 1 (Side A) (36.0W) | EPU50 — Electric Propulsion Unit 5, Side 2 (Side B) (36.0W) | EPU50 — Electric Propulsion Unit 5, Side 1 (Side A) (36.0W) | EPU60 — Electric Propulsion Unit 6, Side 1 (Side A) (36.0W) | EPU50 — Electric Propulsion Unit 5, Side 2 (Side B) (36.0W) | EPU50 — Electric Propulsion Unit 5, Side 1 (Side A) (36.0W) |
| J5 (HEN.2M.514.XLNP) | 4.0 | 13.0 | 9.0 | 9.0 | 60V | Dual Radio 1 (15.0W) | Dual Radio 2 (15.0W) | EPU60 — Electric Propulsion Unit 6, Side 2 (Side B) (36.0W) | Dual Radio 1 (15.0W) | Dual Radio 2 (15.0W) | EPU60 — Electric Propulsion Unit 6, Side 2 (Side B) (36.0W) |
| J6 | 1.0 | 5 (resp) | 3.0 | n/a | 60V Input | Uplink: Blue 2 to Blue 1 | Uplink: Blue 3 to Blue 2 | Uplink: Blue 1 to Blue 3 | Uplink: Green 2 to Green 1 | Uplink: Green 3 to Green 2 | Uplink: Green 1 to Green 3 |
| J6 | 2.0 | 11.0 | 7.0 | 7.0 | 60V | VSC01 — Vehicle Sensor Computer 1 (13.0W) | VSC02 — Vehicle Sensor Computer 2 (13.0W) | VSC03 — Vehicle Sensor Computer 3 (13.0W) | VSC01 — Vehicle Sensor Computer 1 (13.0W) | VSC02 — Vehicle Sensor Computer 2 (13.0W) | VSC03 — Vehicle Sensor Computer 3 (13.0W) |
| J6 (Front and Mid Fuselage) | 3.0 | 10.0 | 6.0 | 6.0 | 60V | VNC01 — Vehicle Navigation Computer 1 (10.0W) | VNC02 — Vehicle Navigation Computer 2 (10.0W) | VNC03 — Vehicle Navigation Computer 3 (10.0W) | VNC01 — Vehicle Navigation Computer 1 (10.0W) | VNC02 — Vehicle Navigation Computer 2 (10.0W) | VNC03 — Vehicle Navigation Computer 3 (10.0W) |
| J6 (HEU.2M.514.XLNP) | 4.0 | 9.0 | 5.0 | 5.0 | 60V | FCC01 — Flight Control Computer 1 (6.0W) | FCC02 — Flight Control Computer 2 (6.0W) | FCC03 — Flight Control Computer 3 (6.0W) | FCC03 — Flight Control Computer 3 (6.0W) | FCC01 — Flight Control Computer 1 (6.0W) | FCC02 — Flight Control Computer 2 (6.0W) |
| J7 | 1.0 | 8.0 | 4.0 | 4.0 | 60V | EPU40 — Electric Propulsion Unit 4, Side 1 (Side A) (36.0W) | EPU10 — Electric Propulsion Unit 1, Side 2 (Side B) (36.0W) | EPU20 — Electric Propulsion Unit 2, Side 2 (Side B) (36.0W) | EPU40 — Electric Propulsion Unit 4, Side 1 (Side A) (36.0W) | EPU10 — Electric Propulsion Unit 1, Side 2 (Side B) (36.0W) | EPU20 — Electric Propulsion Unit 2, Side 2 (Side B) (36.0W) |
| J7 (Wing and Uplink) | 2.0 | 7.0 | 3.0 | 3.0 | 60V | Spare Port | BCD01 — Battery Control and Distribution Module 1 (40.0W) | CVA02 — Aileron 2, Inverter (12.0W) | Spare Port | BCD01 — Battery Control and Distribution Module 1 (40.0W) | CVA02 — Aileron 2, Inverter (12.0W) |
| J7 | 3.0 | 6 (cont) | 4.0 | n/a | none | (reserved non-wired maintenance MAC) | (reserved non-wired maintenance MAC) | Maintenance Port | (reserved non-wired maintenance MAC) | (reserved non-wired maintenance MAC) | Maintenance Port |
| J7 (HEP.2M.514.XLNP) | 4.0 | 12.0 | 8.0 | 8.0 | 60V | Spare Port | Spare Port | Ethernet Radio 1 | Spare Port | Spare Port | Ethernet Radio 2 |
| J8 | 1.0 | 4.0 | 2.0 | 2.0 | 60V | Spare Port | Spare Port | Spare Port | Spare Port | Spare Port | Spare Port |
| J8 (Fuselage, Uplink, and Flight Test) | 2.0 | 3.0 | 1.0 | 1.0 | 60V | MDC02 — Mission Display Computer 2 (30.0W) | MDC01 — Mission Display Computer 1 (30.0W) | CMP01 — Integrated Compressor Unit (25.0W) | MDC02 — Mission Display Computer 2 (30.0W) | MDC01 — Mission Display Computer 1 (30.0W) | CMP01 — Integrated Compressor Unit (25.0W) |
| J8 (1Gbps and maintenance port) | 3.0 | 2 (cont) | 2.0 | 18.0 | 60V output | Blue 3 Uplink (45.0W) | Blue 1 Uplink (45.0W) | Blue 2 Uplink (45.0W) | Green 3 Uplink (45.0W) | Green 1 Uplink (45.0W) | Green 2 Uplink (45.0W) |
| J8 (HEN.2M.514.XLNP) | 4.0 | 1 (cont) | 1.0 | 17.0 | 60V | HRR01 — High Resolution Recorder 1 (30.0W) | HRR01 — High Resolution Recorder 1 (30.0W) | HRR01 — High Resolution Recorder 1 | HRR02 — High Resolution Recorder 2 (30.0W) | HRR02 — High Resolution Recorder 2 (30.0W) | HRR02 — High Resolution Recorder 2 |
| J2 | pair 1: eFuse1 / Pin 7 positive / Pin 8 return |  |  |  | 60V (TC Starts Disabled) | IDP01 — Integrated Air Data Probe 1 (250.0W) | IDP02 — Integrated Air Data Probe 2 (250.0W) | IDP03 — Integrated Air Data Probe 3 (250.0W) | IDP01 — Integrated Air Data Probe 1 (250.0W) | IDP02 — Integrated Air Data Probe 2 (250.0W) | IDP03 — Integrated Air Data Probe 3 (250.0W) |
| J2 (60V and 28V High Power) | pair 2: eFuse2 / Pin 5 positive / Pin 6 return |  |  |  | 60V | EVC01 — Electronics Ventilation Controller 1 (275.0W) | — | EVC02 — Electronics Ventilation Controller 2 (275.0W) | — | — | EVC03 — Electronics Ventilation Controller 3 (275.0W) |
| J2 | pair 3: eFuse3 / Pin 4 positive / Pin 3 return |  |  |  | 28V | — | GDU01 — Garmin Display Unit 1 (RHS) (61.6W) | GDU02 — Garmin Display Unit 2 (LHS) (61.6W) | GDU02 — Garmin Display Unit 2 (LHS) (61.6W) | GDU01 — Garmin Display Unit 1 (RHS) (61.6W) | GSB01 — Garmin USB Charger (60.0W) |
| J2 (HEN.2M.310.XLNP) | pair 4: eFuse4 / Pin 2 positive / Pin 1 return |  |  |  | 28V | GIA02 — Garmin Integrated Avionics Unit 2 (LHS) (142.8W) | GIA01 — Garmin Integrated Avionics Unit 1 (RHS) (142.8W) | GTX01 — Garmin ADS-B Transponder (20.0W) | GIA02 — Garmin Integrated Avionics Unit 2 (LHS) (142.8W) | GIA01 — Garmin Integrated Avionics Unit 1 (RHS) (142.8W) | GTX01 — Garmin ADS-B Transponder (20.0W) |
| J1 | pair 1: eFuse8 / Pin 3 positive / Pin 4 return |  |  |  | 28V Starts Disabled | LBG01 — Baggage Bay light (5.0W) | LVL01 / LVL02 — Downward Landing and Taxi Light 1 / Downward Landing and Taxi Light 2 (50.0W) | — | LNS02 — Right Wing Nav Light (12.0W) | LNS01 — Left Wing Nav Light (12.0W) | LCA01 / LCA02 — Cabin Ambient Lights (1.0W) |
| J1 | pair 2: eFuse7 / Pin 5 positive / Pin 6 return |  |  |  | 28V Starts Disabled | LCF01 / LCF02 / LCF03 / LCF04 — Cabin Flood Lights (5.0W) | LBC01 — Aircraft Beacon Light (65.0W) | — | LNS02 — Right Wing Strobe Light (86.0W) | LNS01 — Left Wing Strobe Light (86.0W) | LSL01 — Forward Landing Light (40.0W) |
| J1 (28V Low Power Ports) | pair 3: eFuse6 / Pin 8 positive / Pin 7 return |  |  |  | 28V | GCU01 — Garmin Control Unit, PFD Controller (2.38W) | GTC01 — Garmin Touch Controller (28.0W) | GMA01 — Garmin Audio Processor (28.0W) | GMA01 — Garmin Audio Processor (28.0W) | GHA01 — Radar Altimeter (14.0W) | Starlink (40.0W) |
| J1 | pair 4: eFuse5 / Pin 10 positive / Pin 9 return |  |  |  | 28V | GTC01 — Garmin Touch Controller (28.0W) | LPL01 / LPS01 — Pilot Task Light / Pilot Task Light Switch (1.0W) | Ethernet Radio 1 (Power) (40.0W) | GCU01 — Garmin Control Unit, PFD Controller (2.38W) | Smoke Detector (1.0W) | Ethernet Radio 2 (Won't be active with Starlink) (40.0W) |
| J1 (HEU.2M.319.XLNP) | Sync1 (pins 1/2/14/15) / Sync2 (pins 11/12/17/18) |  |  |  | Lighting Sync 1 | — | — | — | Lighting Sync with Green 2 | Lighting Sync with Green 1 | — |
| J3 | 1.0 |  |  |  | 720V | BCD01 — Battery 1 | BCD02 — Battery 2 | BCD02 — Battery 2 | BCD03 — Battery 3 | BCD04 — Battery 4 | BCD04 — Battery 4 |
| J3 (High Voltage DC + Interlock) | 2.0 |  |  |  |  | 1.0 | 2.0 | 2.0 | 3.0 | 4.0 | 4.0 |
| J9 | 1.0 |  |  |  | 12V | Local Fan | Local Fan | Local Fan | Local Fan | Local Fan | Local Fan |

Notes:
- 60V/100Mbps rows (J4–J8 pairs) are the data-network ports that carry telemetry.
- J2/J1/J3/J9 and the eFuse-pin rows are **power-only** (28V/60V/720V): Garmin suite (GDU/GIA/GTX/GCU/GTC/GMA/GHA), IDP air-data probes, EVC ventilation, lights, batteries, fans. No data link.
- J3 is 720V HV + interlock: BCD01=Battery1, BCD02=Battery2, BCD03=Battery3, BCD04=Battery4 (consistent with the battery->ESC map).
- HRR recorders: aircraft J8 pair4 = HRR01 (Blue e1/e2/e3) / HRR02 (Green e4/e5/e6). On SCITL2 the recorders are 306a (Blue) / 307a (Green) / 1208e,1208f (sim).
