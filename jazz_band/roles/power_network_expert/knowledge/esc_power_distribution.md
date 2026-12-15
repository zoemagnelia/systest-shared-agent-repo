# ESC Power Distribution & Avionics LRU Loading (Garmin suite)

> Joby confidential — contains JAS4-1 design data (EAR ECCN 9E991 class). Keep on Joby
> infrastructure. Source: ESC power-distribution / LRU-loading diagram provided by Zoe 2026-12-03
> (the "Garmin information" diagram). Companion to network_architecture.md and network_distribution.md.

## What this is
The **power** map of the 6 ESCs: which **battery** feeds each ESC, and which **avionics LRU
(Garmin G3000-class suite + lights + radios)** hangs off each ESC's equipment ports. This is the
concrete equipment behind the abstract "16 JPoDL ports per ESC" in network_architecture.md. Use it
to turn a case like "FCC/GIA lost power" or "a display dropped" into the exact ESC + battery + pair.

## Battery -> ESC (same for ITL lab and aircraft)
| Battery | Feeds ESC(s) |
|---|---|
| Battery 1 | ESC **Blue 1** |
| Battery 2 | ESC **Blue 2** + ESC **Blue 3** |
| Battery 3 | ESC **Green 1** |
| Battery 4 | ESC **Green 2** + ESC **Green 3** |

- Blue = port side (192.168.144.xx network); Green = starboard (192.168.145.xx). See network_distribution.md.
- Critical pairs are **Blue1+Green1, Blue2+Green2, Blue3+Green3** (network_architecture.md). Note the
  dual-fed LRUs below are deliberately split across the two halves of a pair for redundancy.
- **LAB = AIRCRAFT (confirmed by Zoe, 2026-12-03):** the ITL lab battery->ESC map is IDENTICAL to the
  aircraft: battery1->Blue1, battery2->Blue2+Blue3, battery3->Green1, battery4->Green2+Green3.
  Do NOT treat the ITL battery map as different from the aircraft (an earlier draft copied a deck
  note implying otherwise; it is incorrect).

## ESC -> LRU port assignments (from the diagram)
**ESC Blue 1:** Spare · GIA 64W 2 · Baggage Light · Cabin Flood Lights · GCU 275 · GTC
**ESC Green 1:** GDU 1250W 2 · GIA 64W 2 · RW Nav Light · RW Strobe · GMA 36B · GCU 275
**ESC Blue 2:** GDU 1250W 1 · GIA 64W 1 · Downward Landing & Taxi Light · Aircraft Beacon Light · GTC 575 · Pilot Task Light
**ESC Green 2:** GDU 1250W 1 · GIA 64W 1 · LW Nav Light · LW Strobe Light · Radar Altimeter · Smoke Detector
**ESC Blue 3:** GDU 1250W 2 · Garmin Transponder · Spare · Spare · GMA 36B · Ethernet Radio 1
**ESC Green 3:** Garmin USB Charger · Garmin Transponder · Cabin Light · Forward Landing Light · Starlink · Ethernet Radio 2

## Dual-fed (redundant) LRUs — split across a Blue and a Green ESC
These appear on two ESCs so loss of one ESC/battery does not take them out:
- **GIA 64W 2** -> Blue 1 + Green 1 (same pair)
- **GCU 275** -> Blue 1 + Green 1 (same pair)
- **GDU 1250W 1** -> Blue 2 + Green 2 (same pair)
- **GIA 64W 1** -> Blue 2 + Green 2 (same pair)
- **GDU 1250W 2** -> Green 1 + Blue 3 (cross-pair)
- **GMA 36B** -> Green 1 + Blue 3 (cross-pair)
- **Garmin Transponder** -> Blue 3 + Green 3

> Diagnostic use: if a dual-fed LRU (e.g. a GDU display or a GIA) stays alive through a single-ESC or
> single-battery loss, that is EXPECTED (its other feed carries it). A dual-fed LRU dropping on a
> single loss is a finding. A single-fed LRU (e.g. Radar Altimeter on Green 2 only, Starlink on
> Green 3 only) is expected to drop with its one ESC.

## Garmin abbreviations (G3000/G5000 class)
- **GDU** = Garmin Display Unit (1250W = the large touchscreen displays; "1"/"2" = unit number).
- **GIA 64W** = Garmin Integrated Avionics unit (the main com/nav/GPS + I/O LRU).
- **GMA 36B** = Garmin audio panel / marker beacon.
- **GCU 275** = Garmin standby / control unit.
- **GTC / GTC 575** = Garmin Touchscreen Controller.
- Ethernet Radio 1/2, Starlink, Garmin USB Charger, lights (Nav/Strobe/Beacon/Taxi/Landing/Flood/Task/Cabin/Baggage),
  Radar Altimeter, Smoke Detector = the remaining loads.

## How Herbie uses it
1. A case names an LRU or symptom (e.g. "GIA 64W 1 reboot", "left displays blank", "transponder loss").
2. Look it up here -> which ESC(s) + which battery + which network (blue 144 / green 145) + whether dual-fed.
3. Decide what SHOULD survive: dual-fed LRUs ride a single loss; single-fed drop with their ESC.
4. Query main.hrr for that ESC's power (eFuse V/I per J-port) and that LRU's PHY/MAC/uptime; compare blue vs green.
