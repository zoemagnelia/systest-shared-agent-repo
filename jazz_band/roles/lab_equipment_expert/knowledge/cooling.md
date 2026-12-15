# ITL Cooling: Facility Chiller, Lab A/C, Filters (first cut 2026-12-08, Dizzy; UNREVIEWED)

## Facility chiller [CF-444794639 ITL Facility Chiller, v7 2026-03-09]
- Purpose: liquid cooling for the VPA and tilt DYNO actuators on STA 1/3/6. Siemens tilt dyno motor stators are cooled directly.
- Outdoor side: control box, chiller, pump, tank, filter, flowmeter, P/T sensors. Indoor side: main in/out manifolds,
  per-dyno flow-control manifolds, DAQ.
- Control: Samsung control panel near the control-room-to-lab door. Turn on power, activate the safety relay, then ON/OFF and +/- setpoint.
- Interlocks that auto-shut the system down: low tank level, high pressure, high flow, condensation (preset values TBD).
- Coolant: Clariant Antifrogen N, 25% by volume in DISTILLED water (never tap). Tank 125 gal (~32 gal glycol / 93 gal water).
  Replace every 2-3 yr, or send a 250 mL sample to Clariant / R.W. Davis for inhibitor analysis.
- Maintenance: filter Harmsco HC/90-5 + gasket 550-E; pump motor grease Polyrex EM.
- Linked but not read yet: Chiller Service Manual, operating-instructions PDF, system and wiring diagrams, BOM.

## Operation in procedures [CF-576479484; CF-503415604]
- Power-on: "LAB POWER and CHILLER POWER ON"; start chiller (digital panel ON, verify outside pump running).
  Note on the procedure: the chiller is usually left powered now, so this step is often skipped.
- Shutdown: stop chiller (inside panel OFF); outside, wait 10 min for the pump to stop, push E-STOP, then PUMP/IO POWER 480 V OFF.
- Lab A/C: A/C controller system buttons ON, digital panel set to 70 F.

## Filters [CF-633135180 Filter Maintenance and Locations]
EPU dyno blower filter (back of each dyno motor) 6 mo; Unico cabinet door filters 6 mo; drive containment filters
(7 boxes x 2) 6 mo; BMB board-box filters 3 mo; chiller filter as needed (12-mo inspection).

## Telemetry
- No ITL chiller table found in Databricks. The hrr chiller tables (ebgsechiller*, egroundsupportequipmentthermalconditioning*)
  are BGSE/GSE equipment, not the ITL facility chiller. [main.information_schema.columns search 2026-12-08]
- The chiller DAQ exists on the indoor side, but where its data lands is TBD.

## TBD / needed
Chiller make/model/capacity, setpoint and interlock thresholds, flow/pressure nominals, and where its alarms/DAQ log.
Need: the Chiller Service Manual (CF-444794639 attachment) and the facilities POC. The chiller is not in AMS AIR-6678.
