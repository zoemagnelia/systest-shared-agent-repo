# Lab Network Topologies — ITL & SCITL (physical bench wiring)

> Joby confidential (EAR ECCN 9E991 class). Keep on Joby infrastructure. Transcribed 2026-12-03 from
> the two authoritative Lucid diagrams Zoe exported to PDF:
> - "ITL Network System Diagram - Goal-4 SysArc" (Lucid 05713038-ec7e-46b2-bb0f-66b9f45959c9)
> - "SCITL Network System Diagram - SCITL Block Diagram" (Lucid 8bcb40af-3307-4e4f-9820-637022516e31)
> Companion to network_architecture.md (aircraft design), network_distribution.md (nets/uplinks),
> esc_power_distribution.md (ESC power/LRU map). This file = the LAB bench wiring Herbie's data comes from.

## Why Herbie needs this
The recorders (HRRs) and the blue/green ESC data live on these benches. Knowing which recorder is on
which net, what is REAL vs EMULATED, where fault injection happens, and how the lab differs from the
aircraft keeps Herbie from mis-reading a lab artifact as an aircraft defect.

---

# ITL (Integrated Test Lab) — "Goal-4 SysArc"

Three zones, left to right, split by the GCS/StarLink radio link:
**Ground Control (Control Room)  —[StarLink/radio]—  Main Lab (Aircraft)**, with the end-to-end intent:
"signal communication between aircraft LRUs (source of telemetry) and GCS via StarLink".

## Networks (ITL)
- **Blue** = netBlue/netA-air = `192.168.144.xx`; **Green** = netGreen/netB-air = `192.168.145.xx`.
- **Purple Network** = LTE/StarLink path + management (VLAN 2128).
- **Network "HE"** = Hardware-Emulation network, its own Aruba 2930 "Managed by HEF server".
- **netSim** = simulation network (VLAN 664).

## Switches / infra (ITL)
- **Lab core: Aruba Switch 2930 C6 PoE, `10.21.132.5`** (hostname `itlsim1-aruba`). Carries the blue/green
  ESC nets + HRRs in the Main Lab.
- Control-room **18U Startech rack:** IVS Display server, **Aruba Switch `10.21.132.7`**, HRR93 (Ground),
  VFT Bridge (Ground), FSDR (Ground).
- Control-room **42U APC rack:** **Aruba Switch stack `10.21.132.2`** (`itlsim1-aruba` stack), IVS Compute
  server, VFT server, Ground Eth Radios + Gnd Dual Radio 1/2 + Radio signal attenuator (the StarLink
  emulation), Technica 1000B media adapter.
- **Lab <-> control room link:** SM optical fiber for Blue net and Green net via **PoE-to-Optical-Fiber**
  media adapters; plus **Air Eth Radio <-> Gnd Eth Radio** over SMA coax through the attenuator = the
  radio/StarLink leg.

## HRRs (ITL) — matches the corrected map
- **HRR-155** = Blue net; **HRR-156** = Green net (via a Media Adapter); **HRR93** = Ground.
  (Also 1125e = simulation, 1125f = emulation per network_distribution.md.)

## Real vs emulated LRUs (ITL)
- **REAL hardware:** Quad Inverter A x3 + B x3 (EPU inverters **1,3,6** real downstream), Control Surface
  Inverters x6, **Flight Control Computer x3**, Battery Control & Distribution Mgmt, Environmental Control
  Computer, the Garmin crew station (displays/VSC/inceptors/ADMs/sensors).
- **EMULATED:** **EPU Inverters 2,4,5** (emulated), Emulated Control Surface Inverter x6, **Emulated Vehicle
  Navigation Computer x3**, **Hardware Emulated Air Data x3**. (VNC x3 is present but "Static Ground test ONLY".)
- Crew station (control room): Mission Display Computer x2, VSC 1/2/3, LH/RH Inceptors, Switch Panel, FT
  Switch Panel, ADM 1/2/3, WoW Resolvers 1-3, Outside Air Temp 1/2, Equipment Temp Sensors 1-4, Door Latch
  Sensors, Electronics Vent Control 1/2, GPS. Sensor links are ISO SPI / analog-discrete IO.

## Fault injection points (ITL)
- **Blue Net - PoDL Fault Injection** and **Green Net - PoDL Fault Injection** rows sit between the ESCs and
  the downstream LRUs (this is the Jewell PoDL fault-injection rig; power/data can be cut per e-fuse).

## VLAN map (ITL) — authoritative
| VLAN | Use |
|---|---|
| 631 | ports 31-32 — netBlue — FMT/Maintenance |
| 632 | ports 33-34 — netGreen — FMT/Maintenance |
| 651 | netA-ground |
| 652 | netB-ground |
| 661 | ports 9-18 — netBlue-air (**Blue**) |
| 662 | ports 19-24 — netGreen-air (**Green**) |
| 664 | netSim |
| 2128 | ports 25-29 — Purple Network |
| 2130 | Video and Camera |
| 2132 | Joby LAN |
| 2136 | port 40 — Hardware Emulation (HE net) |
| 2140 | ports 2-8, 35-39 — Delta Power Supplies |
| 2143 | Motor Drives (Kollmorgen) |
- Untagged: 1/19 & 1/A2 -> VLAN 651 (netA-ground); 1/31 & 2/A2 -> VLAN 652 (netB-ground); 2/48 -> VLAN 2128 (purple).
- The diagram embeds an `itlsim1-aruba# show lldp info remote-device` table mapping switch LocalPort ->
  ChassisId/host (vsil-coresw, itlsim1-compute nic-blue/nic-green/nic-purple, NI-PXIe-8881, Aruba-2930M,
  tdl-b194656). Pull it from the source PDF if a specific port's host is ever needed.

---

# SCITL (SCITL1 & SCITL2) — "SCITL Block Diagram"

> **SCITL1 and SCITL2 share this SAME network diagram / topology** (per Zoe). The wiring, nets, ESCs,
> fault-injection and Garmin suite below apply to both benches. What differs between them is the physical
> **recorder (HRR) IDs** — see the HRRs note below.

Same left/right split (Crew station & Avionics + control room vs Main Lab Aircraft), **HV Power Supplies
(BCDM PNC Surrogate)** feed HV DC, and it carries the **full Garmin avionics suite** in detail.

## Networks (SCITL)
- netA-air/ground = **blue**; netB-air/ground = **green**; **net-sim**; **net-he**; **Purple Network**
  (LTE/StarLink). Joby LAN static + DHCP. 100Base-T1 / 60V PoDL on the LRU drops; PoDL Gigabit + 100Base-Tx
  Ethernet on the backbone.

## Switches / infra (SCITL)
- **CRITL Aruba switch stack, IP `10.59.188.2` (DHCP server)**; CRITL hosts `avsil-coreswX`, `avsil-fw2/fw3`;
  routing for the `10.59.188.0` subnet to Joby LAN / Joby USA / AWS / Jira / Grafana.
- **FMT Maintenance PC (Ubuntu) `10.1.186.202`** (Joby LAN).
- Test Operator Station: "Veristand + ITL Launch + Jewell PoDL UI" (Windows Desktop).
- Gigabit quad adapters; Technica adapters (1000Base-T1 <-> Tx); Garmin Tools Server; IVS Display server;
  VFT server + VFT Bridge; FSDR Blue / FSDR Green.
- **SWITCH PORT ASSIGNMENTS** are maintained in a Google Sheet:
  https://docs.google.com/spreadsheets/d/1V4B5S30m5i7DUytI_OckypC5hV0PKYf8YRKoE-0A7Qw/edit?gid=1621609645
  (named ports seen: 2/4, 2/7, 2/8, 2/12, 2/21, 2/23, 2/24, 2/32-2/36, 2/43, 2/46; J1-J4 Joby LAN; ESC
  1-4 ENet + 1-4 PoDL; Blue mirror / Green mirror for capture).

## HRRs (SCITL) — topology shared, recorder IDs differ per bench
- The diagram labels **HRR-267 = Ground; HRR-268 = Blue net (FSDR Blue); HRR-269 = Green net (FSDR Green)** —
  these are one specific bench's recorders (the diagram's drawn instance).
- **SCITL2 (Duke's TR16 routing) uses `306a` (Blue) / `307a` (Green) / `1208e`/`1208f` (sim).** Since SCITL1 and
  SCITL2 share this topology, the **structure is identical** but the **recorder numbers are per-bench**.
- **RULE:** take the actual HRR IDs from **Duke's dispatch** for the specific case/bench; do NOT assume the
  diagram's 267/268/269 are the recorders for a given run. Blue=first/FSDR-Blue, Green=second/FSDR-Green,
  Ground=third regardless of the numbers.

## ESCs & ports (SCITL)
- Six ESCs: **Blue1, Blue2, Blue3, Green1, Green2, Green3** (Green shown as "Green 3 ESCs" grouping).
- Per-ESC connections labeled `1 ENet..4 ENet` + `1 PoDL..4 PoDL`, `J1..J4` (Joby LAN), `J7-3`, Maintenance.
- Blue/Green **mirror** ports feed the capture/HRRs.

## Real vs emulated (SCITL)
- **REAL:** Quad Inverter A x3 + B x3, Flight Control Computer x3, VSC 1/2/3, the Garmin avionics stack.
- **EMULATED:** EPU Inverters 1,3,6 AND 2,4,5 (both emulated here), Emulated Control Surface Inverter
  **x4 Aileron + x6 Ruddervator**, Emulated VNC x3, **Emulated BCDM x2** (two of them), Hardware Emulated
  Air Data x3, Emulated WoW Resolvers 1-3. HV is supplied by **HV Power Supplies (BCDM PNC Surrogate)**.
- Remote/Piloted config: inceptors + switch panels have "Remote/Piloted Config Switch x3" and "Mirror x3";
  **dashed lines = remote-piloted connections**.

## Garmin avionics suite (SCITL — the detailed LRU + interface map)
| LRU | Role | Key interfaces (from diagram) |
|---|---|---|
| GDU 1250W #1 / #2 | 12" Displays (PFD/MFD) | HSDB, HD SDI, Display Reversion, RS-232 |
| GIA 64H #1 / #2 | Integrated Avionics (GPS, COM) | HSDB, ARINC 429, RS-232, GPS, COM & NAV AUDIO |
| GCU 275 | PFD Controller | HSDB |
| GTC 575 | Touchscreen Controller | HSDB, ARINC 429 |
| GMA 36BH | Audio Processor | COM & NAV AUDIO, Pilot Headset/Mic/PTT, 4x Pax Mic In / 4x Pax Audio Out |
| GTX 345R | Transponder | 1090 MHz / UAT, ARINC 429 |
| FS 510 | (Flight Stream / Connext) | HSDB over RS-232 |
| GSB 15 | USB port | USB |
| GHA 15 | Radio Altimeter | TX/RX, RS-422, ARINC 429 |
| ELT 345 (ACR) | Emergency Locator Transmitter | 121.5 MHz & 406 MHz |
| MDC #1 / #2 | Mission Display Computer | RDC, Ethernet |
- Note on part numbers: the power diagram (esc_power_distribution.md) shows "GIA **64W**"; this avionics
  diagram shows "GIA **64H**". Treat as the same GIA family unless a case hinges on the exact variant.
- Interfaces glossary: **HSDB** = High-Speed Data Bus (Garmin inter-LRU); **RDC** = Remote Data
  Concentrator; **ARINC 429** = avionics serial bus; the Ethernet/PoDL drops are **100Base-T1 / 60V PoDL**.

## Fault injection points (SCITL)
- **Blue Net / Green Net - PoDL Fault Injection** (Jewell PoDL rig, as in ITL).
- **ARINC Fault Injection** with **Vector ARINC capture** (on the ARINC 429 lines).
- **RDC Ethernet Fault Injection** (on the RDC/MDC Ethernet).

---

# ITL vs SCITL — quick diffs that matter for analysis
- **Recorders:** ITL = 155(blue)/156(green)/93(gnd). SCITL diagram = 268(blue)/269(green)/267(gnd), but
  **SCITL1 & SCITL2 share this same topology** and each bench has its own recorder IDs — SCITL2 = 306a/307a/1208e/1208f.
  Always take the actual HRRs from Duke's dispatch per case.
- **Core switch subnet:** ITL `10.21.132.x` (Aruba 2930). SCITL/CRITL `10.59.188.x` (Aruba stack, DHCP).
- **What's emulated:** ITL emulates EPU inverters 2,4,5 (1,3,6 real); SCITL emulates ALL EPU inverters and
  BCDM (x2) and adds the full Garmin avionics as the real equipment under test.
- **Avionics detail:** the SCITL diagram is the authority for the Garmin suite + its HSDB/ARINC/RDC
  interfaces; the ITL diagram is the authority for the blue/green ESC nets, VLANs, and the GCS/StarLink leg.
- **Fault injection:** both have Blue/Green PoDL fault injection; SCITL adds ARINC + RDC-Ethernet injection.

## Source files (not transcribed verbatim — pull if a port/host detail is needed)
- PDFs in Zoe's Downloads: "ITL Network System Diagram - Goal-4 SysArc.pdf",
  "SCITL Network System Diagram - SCITL Block Diagram.pdf".
- Live Lucid (Joby SSO): ITL 05713038-ec7e-46b2-bb0f-66b9f45959c9 ; SCITL 8bcb40af-3307-4e4f-9820-637022516e31.
- SCITL switch-port assignments: Google Sheet 1V4B5S30m5i7DUytI_OckypC5hV0PKYf8YRKoE-0A7Qw.
