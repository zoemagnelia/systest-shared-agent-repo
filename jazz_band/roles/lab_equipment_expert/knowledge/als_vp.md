# ITL VP ALS (variable-pitch + rotating-frame dynos, STA 1/3/6) (2026-12-08, Dizzy; UNREVIEWED)
OPEN (Zoe 2026-12-10): OC-37 VP status/interlock bits are not logged; OC-35 units.
Data path and traps: als_common.md. Dashboard "ITL VP ALS" was not found in Databricks (TBD).

## What it does
A load loop on the VPA (pitch-plate load) run on the NI 9145 FPGA; VP position comes from the string pot (WDS-80) and the encoder.
The sim sends prop{n}_pitch_plate_load (main.tdms.ivs_rx). [CF-561793631; CF-554236633]

## Key signals (main.tdms.variable__pitch; GroupName 'Variable Pitch'). Suffix: none = slave 0, " 2" = slave 6, " 3" = slave 2 (System Path)
| Signal | Column(s) | Nominal TR19 hover |
|---|---|---|
| Load setpoint (to FPGA) | 1_Load_SetPoint | 0 |
| Load command (from FPGA) | 1_Load_Cmd(_2,_3) | 0 / 0 / 0 |
| Load feedback | 1_Load_Fdbk_A, _2, _3 | avg 2890 / -634 / -32659 (see the flag below) |
| Loop error / PID | 1_Error(_2,_3), 1_PID_Output(...) | 0 |
| Gains | 1_FF_gain (0.8), 1_I_gain (10), P=D=0 | |
| Analog angles | 6_AI0 (Degree), 6_AI0_2 (V), 6_AI0_3 (Deg) = string pots; 6_AI2 (Degrees) = STA1 RVIT (see the STA1 root-cause section) | ~5-7 |
| Positions | Variable_Pitch_Position_1/3/6 | ~0.09-0.12 (units TBD) |

## Normal vs fault indicators
- In the reference hover, VP loading was effectively OFF (Load_SetPoint/Load_Cmd = 0); only feedback was live.
- RESOLVED 2026-12-08 (Zoe): KNOWN-CONFIG ARTIFACT, NOT A FAULT. STA3 VP ALS is NOT enabled in the current 2.1B lab configuration,
  so its load feedback sits at the -32768 floor. Ignore this channel unless the config changes. (Original note kept below.)
- (was FLAG) 1_Load_Fdbk_A_3 (slave 2, INFERRED STA3 VP) sits at the int16 negative rail (-32768) for 39-100% of
  samples on every ITL day 2026-11-02..12-08 (0.95-0.99 most days). This could be a disconnected/absent load cell, a
  saturated input, or intentional (the CF cal list shows only a string pot for STA3 VP). Confirm before treating it as a fault.
  Query: SELECT date(Timestamp), avg(CASE WHEN Value::double<=-32760 THEN 1 ELSE 0 END) FROM main.tdms.all_groups WHERE
  GroupName='Variable Pitch' AND ChannelName='1_Load_Fdbk_A 3' AND (ITL datasets) GROUP BY 1.
- VP correct angle at startup ~66 deg; if off, use Encoder Reset (CF-576479484). VP limit switches are on DI4/DI6 (CF-404295790).
- No status/interlock bits are logged for VP (unlike tilt) -> TBD.

## TBD
Units; whether VP load is ever commanded in current test cases; the STA3 VP feedback rail; a dashboard id.

## Plotting string-pot (VP external position) data -- METHOD (2026-12-10)
Used for Zoe's 2026-12-09 16:44-16:50 PT plot (exports/vp_stringpot_1209_1644_1650.csv).

### What it is
- Each VP (STA1/STA3/STA6) has an external position sensor, the "string pot".
- "VP has no dyno" means no aerodynamic loading on the VP. The string pot is still present and live. Confirmed for 2.1B (Zoe 2026-12-10).

### Data source
Databricks main.tdms (VeriStand stand/DAQ data). NOT Grafana, and NOT the HRR aircraft-recorder tables.

### Channel map (main.tdms.all_groups, GroupName = 'Variable Pitch')
| ChannelName | Station |
|---|---|
| '6_AI0' | STA1 (9145 slave 0) |
| '6_AI0 2' | STA3 (slave 2) |
| '6_AI0 3' | STA6 (slave 6) |
- Units: degrees as logged; no scaling applied.
- SUFFIX TRAP: for 6_AI0 the suffix " 2" = slave 2 and " 3" = slave 6. This is the REVERSE of the 1_Load_* suffix order in the table above
  (" 2" = slave 6, " 3" = slave 2). Check properties_channel System Path if in doubt. The slave->station map is still OPEN (OC-33).
- Variable_Pitch_Position_1/3/6 also exist. They are station-named calculated channels in radians (1.257 = 72.0 deg).
- The -32768 floor on a STA3 channel (1_Load_Fdbk_A 3) is the VP LOAD feedback, not position. Do not plot it as position.

### ITL filter
Take the dataset_ids from main.tdms.properties_file where properties:location::string = 'ITL-Marina', then filter the data table with DatasetId IN (those ids).

### Timezone
- TDMS Timestamps are UTC. PST = UTC-8 in December, so a 16:44-16:50 PST window = 00:44-00:50 UTC on the following calendar day. (PDT = UTC-7 in summer.)
- Convert back to PT for display with from_utc_timestamp(..., 'America/Los_Angeles').

### Binned query template
Fill in <WINDOW_START_UTC>, <WINDOW_END_UTC> and <BIN_MS>. The example used 180 ms bins over 16:44:00-16:50:00 PST, which gives 2000 rows.
```sql
WITH itl AS (
  SELECT dataset_id FROM main.tdms.properties_file
  WHERE properties:location::string = 'ITL-Marina'
),
r AS (
  SELECT unix_millis(TIMESTAMP'<WINDOW_START_UTC>')
         + floor((unix_millis(Timestamp) - unix_millis(TIMESTAMP'<WINDOW_START_UTC>')) / <BIN_MS>) * <BIN_MS> AS bin_ms,
         ChannelName, Value::double AS v
  FROM main.tdms.all_groups
  WHERE GroupName = 'Variable Pitch'
    AND ChannelName IN ('6_AI0', '6_AI0 2', '6_AI0 3')
    AND Timestamp >= TIMESTAMP'<WINDOW_START_UTC>'
    AND Timestamp <  TIMESTAMP'<WINDOW_END_UTC>'
    AND DatasetId IN (SELECT dataset_id FROM itl)
)
SELECT date_format(from_utc_timestamp(timestamp_millis(cast(bin_ms AS bigint)), 'America/Los_Angeles'), 'HH:mm:ss.SSS') AS t_pt,
       round(avg(CASE WHEN ChannelName = '6_AI0'   THEN v END), 3) AS sta1_deg,
       round(avg(CASE WHEN ChannelName = '6_AI0 2' THEN v END), 3) AS sta3_deg,
       round(avg(CASE WHEN ChannelName = '6_AI0 3' THEN v END), 3) AS sta6_deg
FROM r GROUP BY bin_ms ORDER BY bin_ms
```
- Raw 1 kHz (no binning): drop the bin_ms expression and the GROUP BY, and SELECT Timestamp, ChannelName, Value over the same WHERE filter.
- Do not put a `--` comment on the same line as other SQL (it swallows the rest of that line).

### Interpretation caveats
- A value of exactly 72.000 deg with zero variation on all three channels is a software clamp / end-of-range, NOT real position. Mark it as clipped.
  Seen 2026-12-09 from 16:48:42 PT to the end of that window.
- In the 1 kHz log, STA1 updates about every 1 ms (~935 changes/s, roughly every sample; corrected 2026-12-10) and STA3/STA6 about every 6 ms (~156 changes/s, repeated values in between). This is a sample-and-hold, not a flatline.
- A window can span several TDMS files. The joins can overlap or gap by a few ms (e.g. a 3 ms overlap and a 5 ms gap on 12-09). Binning absorbs both.
- File properties may lack a config label (empty product_sw_release / test_software_version), so the data alone may not confirm which build (e.g. 2.1B) a run used.

## STA1 string-pot fluctuation 2026-12-09 -- CONVERGED ROOT CAUSE (closed 2026-12-10, Zoe-approved)
Joint with Cory (motor_expert). Window: 2026-12-09 16:48:31.1-40.5 PT, ITL-Marina. Raw data: exports/sta1_fluct_1648.csv.
- VERDICT: EQUIPMENT measurement fault, NOT actuator motion.
  - The VP actuator was healthy (Cory, main.hrr: drive state 200, no jam, VP current -1 to -1.4 A).
  - The real commanded VP motion was only ~+/-10 deg, ~3% of the string-pot excursion. The smooth component of 6_AI0 matches the encoder within ~1 deg.
- SINGLE PRIME CAUSE: a broken STA1 RVIT (unified 2026-12-10 per Zoe; supersedes the earlier "vulnerability + independent trigger" framing).
  - The RVIT (6_AI2, STA1 only) failed first at 16:48:30.397 TDMS, before any VP motion or torque change.
  - It matches the documented RVIT harness-break-while-spinning failure mode (CF-649510238 "Hydraulic Brake Calibration Learnings").
  - One cause, two effects (dyno surge + string-pot railing). Causal chain:
    RVIT break -> corrupted blade-pitch feedback drives the STA1 dyno/sim aero-load command to run away -> STA1 dyno torque surge
    -> EPU1 current surge -> common-mode current lifts the RVIT-compromised string-pot reference -> string-pot one-sided high railing.
- DOWNSTREAM 1, dyno torque surge (16:48:31.0-40.5; resolved/closed by Zoe 2026-12-10):
  - Dyno1 216 -> 800-1050 Nm avg, peaks pinned at the 2149 Nm transducer ceiling; the dyno overpowered EPU1 (Cory: ~350 A / ~900 Nm trying to hold speed).
  - Only STA1 has an RVIT -> only STA1 surged (STA3/6 stayed 100-300 Nm).
  - The feedback-runaway mechanism is inferred (consistent with the timing), not shown in the sim logs.
  - NOT related to the 12-07 dyno speed-command step behind the Batt Sim 2 / TR19 trip (an earlier speculative link, dropped for this event).
- DOWNSTREAM 2, string-pot railing (16:48:31.121-40.545):
  - The RVIT break damaged STA1's sensor ground/reference path; the EPU1 current surge's common-mode current lifted it, giving one-sided HIGH errors: 4975 samples >5 deg high vs 65 low-clamp hits.
  - The fault stopped the instant the HV bus collapsed (6_AI0 clean from 16:48:40.545; bus 1/3 649 -> 395 V at 40.4-40.5), even though the RVIT was still broken and the dyno still turning.
  - STA3/STA6 had the same HV but light torque (100-300 Nm) and no RVIT, and their string pots were clean (~0.2-0.3 deg scatter vs 4.9 deg on STA1).
- NOT direct crosstalk:
  - There is no sample-level link between 6_AI2 and 6_AI0 (r ~ -0.03; P(error) 49-60% regardless of the 6_AI2 level).
  - They decouple after 40.545: 6_AI2 stays wild until it locks at 133.4 at 41.14 (prop nearly stopped), while 6_AI0 is clean.
  - The RVIT damaged a shared reference/ground path; it did not bleed its signal into 6_AI0.
- The 72.000 deg clamp afterwards is SEPARATE.
  - All three VPs ramp together from ~41.2 at ~100 deg/s to past the top of the string-pot scale (72.000 = VeriStand scale clamp; likely the move to park).
- Channel IDs:
  - String pot = 6_AI0 (WDS-80-MT33-P, all stations; CF-561793631 lists it on the STA1 NI-9205 1CEAB2B).
  - RVIT = 6_AI2. It is on STA1 only (no 6_AI2 on slaves 2/6), first seen in ITL TDMS 2026-09-28. CF-633120796 "ITL 2.1B Propulsion Assembly Version Control" lists the 532308-003/-004 configs with "RVIT instrumented blade".
  - The 6_AI2 = RVIT identity is strongly supported but not named in any doc. Not in the AMS.
- CONFIRMING TEST (not yet run):
  - First, a continuity/isolation check of the STA1 string-pot return and shield through any connector shared with the RVIT harness.
  - Then isolate/disconnect the broken RVIT and its harness, re-run STA1 powered at similar EPU torque, and log 6_AI0.
  - Clean = the RVIT path is confirmed. Still noisy = a separate STA1 string-pot shield/ground fault.
- OPEN, separate (TODO.md):
  - (1) CLOSED 2026-12-10 by Zoe: the STA1 min-pitch torque surge was caused by the RVIT break (see SINGLE PRIME CAUSE above); not the 12-07 speed-command step.
  - (2) The TR19 torque figures were saturated at the 2149 Nm transducer ceiling, so the true peak is unknown.
- REFERENCE SIGNATURES:
  - GOOD: string pots on all stations track each other within ~1-2 deg, with ~0.3 deg scatter.
  - BAD: one station with one-sided high spikes of tens of deg, ~2 ms wide, whose floor sits on the true position = a lifted sensor reference, not motion.
