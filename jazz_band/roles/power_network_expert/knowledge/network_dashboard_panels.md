# Powered Data Network — Dashboard Panels & Query Reference

> Extracted 2026-12-03 from the live dashboard JSON (UID aabf0657-89a2-48dd-968a-cb08a716985a,
> "Powered Network - IFPCS - (V3 Software) - FMET & RBV"). Joby internal only.
> **222 panels across ~35 rows.** This is the authoritative "what to review + how" map.

## IMPORTANT — two data stores (read this first)
- The **dashboard's live datasource is InfluxDB** (the Grafana `var-db` "LABS-DI hrr JAS4-1 sst ..."
  datasource). Queries are **InfluxQL**, not SQL: `SELECT mean("Field") FROM "default"."eMeasurement"
  WHERE (...tag filters...) AND $timeFilter GROUP BY time($__interval), "tag"::tag fill(null)`.
  Schema is literally `default`; **measurements are PascalCase cmessage names** (e.g.
  `eEscLruPortNetworkMacStatusMessage`).
- **Databricks `main.hrr` is the DURABLE MIRROR** of the same cmessages — **Herbie's query path**
  (host PAT + Statement Execution API). Tables are the **lowercase** form of the measurement
  (`eEscLruPortNetworkMacStatusMessage` -> `main.hrr.eesclruportnetworkmacstatusmessage`); field names
  match (e.g. `TransmitBytes`, `OutputVoltageRow0Column0`). **Tag-vs-column nuance:** InfluxDB tag
  `hrr_id` = Databricks column **`_hrr_id`**; InfluxDB `::tag`/`::field` suffixes are Influx-only
  (drop them in SQL). Prefer `main.hrr` for quantitative queries; use the dashboard for the visual review.

## Tag / filter vocabulary (same idea in both stores)
- `_category_of_src_ip` / `_category_of_originator` = the LRU TYPE. Seen values: `ePodlSwitch` (the ESC),
  `eFlightComputer` (FCC); also eQuadInverter, eControlSurfaceInverter, eVehicleNavComputer,
  eVehicleSensorComputer, eBatteryCellDataModule (BCDM), eMissionDisplayComputer (MDC), etc.
- `_position_of_src_ip` / `_position_of_originator` = station/lane (`e1`..`e6`, lane A/B). Localize here.
- `_ip_src` = a specific LRU's static IP (e.g. `192.168.144.50`). (Static IP/MAC per the arch doc.)
- `hrr_id` (Databricks `_hrr_id`) = the recorder; dashboard filters `=~ /^$blue_hrr_id$/` or green.
- `ENetworkPortNumber` / `EPort` = switch/equipment port. `EMacUnitEnum` (e.g. `eMacUnit0`) = NIC on a multi-port LRU.
- `IsValid` and per-field `...IsValidRow{N}Column{M}` validity gates — the dashboard filters on these; so should Herbie.
- Consolidated messages flatten per-port arrays as `FieldRow{N}Column0` (N = port index 0..19).

## Confirmed query templates (copy the pattern; translate to SQL for main.hrr)
- **MAC throughput per port (low-sampled)** — `eEscLruPortNetworkMacStatusMessage`:
  `SELECT (non_negative_difference(max("TransmitBytes"))*8)/(non_negative_difference(max("_pcap_timestamp"))/1000000)
   ... WHERE "IsValid"='True' AND "_ip_src"='192.168.144.50' AND "hrr_id" =~ /^$blue_hrr_id$/
   GROUP BY time, "ENetworkPortNumber", "_position_of_src_ip"` → bits/sec per port. (RX uses ReceiveBytes.)
- **MAC bytes per equipment port (consolidated, 20 ports)** — `eEscConsolidatedLruPortNetworkMacMessage`:
  `SELECT mean("ReceiveBytesRow{0..19}Column0") WHERE "_category_of_src_ip"='ePodlSwitch' AND "_position_of_src_ip"='e1'`.
- **60V eFuse output V/I per J-port** — `eEscConsolidatedEquipmentPortPowerMessage`:
  `SELECT distinct("OutputVoltageRow0Column0") WHERE "OutputVoltageIsValidRow0Column0"=True GROUP BY "_position_of_src_ip"`
  (J4.1..J8.4 map to Row/Column indices; current = OutputCurrentRow{N}Column{M}).
- **28V avionics V/I** — `eEscConsolidatedAvionicsPortPowerMessage` (J1.1..J2.4).
- **LRU reboot / uptime** — `eProjectMonitorInformationMessage`, field `ProcessorUptime`
  (`difference(last("ProcessorUptime"))` flags a reboot), GROUP BY `_category_of_originator`,`_position_of_originator`.
- **PHY link quality** — `eEthernetHardwareStatusMessage`, field `LinkQualityValue`,
  WHERE `EMacUnitEnum='eMacUnit0'` AND `_category_of_originator='eFlightComputer'` (per LRU type), GROUP BY `_position_of_originator`.
- (Split-brain torque uses `eQuadInverterUpdateCommandMessage` / `eSelectedQuadInverterActuatorStateMessage` /
  `eQuadInverterActuatorStateMessage`; position track uses `eNexNavMiniDataMessage`.)
> Note: the dashboard's PHY/SQI panels use `eEthernetHardwareStatusMessage` / per-LRU converter rails, which is a
> slightly different (older/parallel) set than `eesclruportnetworkphystatusmessage` in network_telemetry_schema.md.
> Both exist in main.hrr; prefer whichever the specific case's data populates. Confirm exact lowercase table names
> + whether a measurement is present in main.hrr before querying (casing differs; some may be Influx-only).

## The review checklist (dashboard rows, in order) — what Herbie should cover
1. **Split Brain (Motor Torque)** — FCC torque commands vs selected command per $actuator (cross-check with Cory).
2. **LRU Reboot by CPU Stats** — reboot visualizer + ESC/LRU uptime (ProcessorUptime); catches resets.
3. **Data Review Verdict** — text summary panel.
4. **ESC CBITs Status** — Blue/Green 1/2/3 continuous-BIT state timelines.
5. **CAS Alerts** — Active Crew Alerts MDC1/MDC2, ESC SW versions, position track.
6. **Aircraft Mode Status** — current mode, inceptor inputs recognized by CLAWs, TRC mode.
7. **PNC Channel Voltages** — Powered Network Channel voltage.
8. **Situational Awareness** — EPU RPM, airspeed, altitude.
9. **Transients** — stick, attitude, rate, height rate, longitudinal/lateral body accel, load factor
   (the magnitude/dynamics view — analyze transients, not just discrete events).
10. **ESC/PNC Power** — Blue/Green BCM input & output voltage and current.
11. **ESC Uplinks SQI** — Blue/Green 1/2/3 uplink Signal Quality Indicator.
12. **ESC Power Sources (PNC/Uplinks)** — per-ESC power.
13. **LRU SQI** — Blue/Green 1/2/3 LRU Signal Quality Indicator.
14. **ESC Voltage rails** — 12V/5V/3.3V/1.0V rail voltage & current (Blue/Green).
15. **60V eFuse Output Voltage** (consolidated J4–J8 per pair, and per-ESC) and **60V eFuse Output Current**.
16. **28V Avionics eFuse** output voltage & current (J1–J2, consolidated + per-ESC).
17. **MAC Networking Stats** — consolidated Rx/Tx bytes per equipment port (20 indices) + low-sampled Tx/Rx MB/s.
18. **Per-LRU Networking Stats** — FCC, QI, CSI (ailerons/ruddervators), VNC, VSC(air), BCDM, MDC:
    each has **PHY Link**, Transmit/Receive Kb/s, converter voltages (12V/3.3V/1.8V), and (QI) reset counter.
19. **60V eFuse Input Voltage**, **28V Avionics Input Voltage**, "Is eFuse disabled?" state timeline.

## How Herbie uses it per case
1. From Duke: lab, HRRs (blue/green), pylero UTC window.
2. Pick the data: query **main.hrr.<lowercased measurement>** filtered by `_hrr_id` (recorder), `_position_of_src_ip`/`_position_of_originator` (station), and the window; gate on `IsValid`.
3. Walk the checklist above for the subsystem in question; compare Blue vs Green.
4. Open the Grafana dashboard at the same window/recorders/actuator for the visual confirmation.
> Reference/baseline signatures must come from PASSED cases, never failed ones.
