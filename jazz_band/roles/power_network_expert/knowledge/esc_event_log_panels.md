# ESC Event-Log / Error-Code panels (Grafana) -> Databricks equivalents

> Source: dashboard JSON pulled read-only 2026-12-04 via GET /api/dashboards/uid/<uid>
> (session cookie). Grafana = CONTEXT / panel definitions only. All DATA comes from
> Databricks `main.hrr` (see the queries below). Confidential -- Joby internal.

## Dashboards (owner Sean Harre)
| Dashboard | UID | Version seen | Last saved |
|---|---|---|---|
| FT-DI 2.1 ESC CMessage Overview (V3) -- use for V3.x SW (e.g. SCITL1 V3.13.01) | `d634c76f-84a7-40d4-801a-bd06446851cf` | v110 | 2026-11-10 by Sean Harre |
| FT-DI 2.1 ESC CMessage Overview (V1) (earlier name "-neptune") | `f6b60a25-6c65-4d9e-98b1-3a22ab1eb40c` | v98 | 2026-11-06 by J'Nai Lawrence |

URLs: https://grafana.ft.di.joby.aero/d/<uid>/ (same UIDs on jafana.di.joby.aero after the migration).

## Template variables (identical on V1 and V3)
- `db_catalog` (datasource, postgres) -> e.g. "FT-DI Data Catalog"; `prefix` = first word of it (FT-DI).
- `db` (datasource, influxdb) -> e.g. "FT-DI hrr JAS4-1 sst". **Every event/error panel queries `${db}`.**
- `blue_recorder` / `green_recorder` -> picked from postgres `hrl2_all.recorders` (status active), shown as "name | hrr_id | assignment | source".
- `blue_hrr_id` / `green_hrr_id` = split_part(recorder, ' | ', 2).
- `sessions` -> hrl2.sessions for the recorder.
- `filters` (adhoc on `${db}`) -> default `hrr_id =~ /${blue_hrr_id}|${green_hrr_id}/`. That is how the panels get limited to the two recorders.
- `BistId` -> SHOW TAG VALUES WITH KEY = "BistId" (BIST rows only).

## Event / error panels
All are InfluxDB (InfluxQL builder) panels with no value mappings, transformations or
description. They plot the **raw integer code** as a time series, one line per ESC (alias = position e1..e6).
Pattern used by every panel:
```
SELECT distinct("<FIELD>") FROM "<MEASUREMENT>"
WHERE ("_category_of_src_ip"::tag = 'ePodlSwitch') AND $timeFilter   [+ adhoc hrr_id filter]
GROUP BY time($__interval), "_position_of_src_ip"::tag fill(null)
ALIAS [[tag__position_of_src_ip]]
```

| Dash | Row | Panel (id) | Measurement | Field | Databricks table -> columns |
|---|---|---|---|---|---|
| V3 | CPU | **Event Logs** (539) | eEventLoggerMessage | EventCode | `main.hrr.eeventloggermessage` -> EventCode, **EventCodeString**, Int32Parameters, Float32Parameters, ESeverity, ReportingTaskName |
| V3, V1 | CPU | ESC EventSummaryMessage codes (514) | eEventSummaryMessage | EventCodes | `main.hrr.eeventsummarymessage` -> EventCodes, **EventCodesString** (array, 24 slots), EventRates, AdditionalEventsPresent |
| V3 | Failed Boot BIST 83 | ESC ErrorMessage codes (511) | eErrorMessage | ErrorCode | `main.hrr.eerrormessage` -> ErrorCode, ReportingObjectName, ReportingTenantName, TimeFromStartup (legacy error API) |
| V1 | CPU | ESC ErrorMessage codes (301); also 511 in BIST 83 row | eErrorMessage | ErrorCode | same as above |
| V1 | CPU | ESC ErrorSummaryMessage codes (515) | eErrorSummaryMessage | ErrorCodesRow0Column0 (only the first slot) | `main.hrr.eerrorsummarymessage` -> ErrorCodes, ErrorRates, AdditionalErrorsPresent |
| V3, V1 | SMC2 info | Errors are being reported (166) ("No data = good" on V3) | eProjectMonitorStateMessage, tags ActiveErrorCodeReported=True AND ECategory=ePodlSwitch | SynchronizedSystemTimeInMicroseconds | `main.hrr.eprojectmonitorstatemessage` -> ActiveErrorCodeReported, ECategory, ECBitStatus, BuiltInTestNominal, LruUptime |

Notes:
- V1 has **no** eEventLoggerMessage panel, only the summary. For V3 SW, use V3 panel 539.
- The Grafana tag is `_category_of_src_ip` / `_position_of_src_ip`. In Databricks both the
  `_src_ip` and the `_originator` columns exist. For ESC-originated messages they match.
- The panels show integers only. Databricks already has the decoded strings (`EventCodeString`,
  `EventCodesString`), so you don't need a master_event_list.yaml lookup there.
- Individual eEventLoggerMessage can be rate-limited/throttled. eEventSummaryMessage holds the
  recent-code set plus EventRates and is not LRU rate-limited (Sean Harre, #grafana).

## Databricks queries (the DATA path)
Event logs per ESC, with readable names and parameters:
```sql
SELECT _hrr_id, _position_of_originator pos, EventCode, EventCodeString, Int32Parameters,
       count(*) n, min(_pcap_timestamp) first, max(_pcap_timestamp) last
FROM main.hrr.eeventloggermessage
WHERE _date = '<YYYY-MM-DD>' AND _hrr_id IN ('<blue_hrr>','<green_hrr>')
  AND _category_of_originator = 'ePodlSwitch'
  -- AND EventCodeString NOT IN ('DataCommunicationFailure','PortReceiveErrorCountAboveThreshold')  -- drop comms noise
GROUP BY ALL ORDER BY pos, first;
```
Summary (backup when individual events are throttled):
```sql
SELECT _position_of_originator pos, EventCodesString, EventRates, count(*) n
FROM main.hrr.eeventsummarymessage
WHERE _date = '<YYYY-MM-DD>' AND _hrr_id = '<hrr>' AND _category_of_src_ip = 'ePodlSwitch'
GROUP BY ALL ORDER BY n DESC;
```

## Event codes seen on ESCs (reference, SCITL1 268a/269a 2026-12-03, V3.13.01)
1350 LowVoltageUplinkSupplyVoltageSampleInvalid; 1358 HighVoltageSupplyFaultOutOfRange;
1365 BitLatchesClearedByReadmittanceReset; 1374 SetEfuseStateFailed;
1403 LowVoltagePowerSupplyEquipmentFailure; **1404 LowVoltagePowerSupplyAvionicsFailure**;
1405 LowVoltagePowerSupplyDcDcFailure; 1406 DataCommunicationFailure;
1407 PortReceiveErrorCountAboveThreshold.
In RC-7, 1404 with Int32Parameters ["2","11","3"] on e4 + e6 = connector J2, pair 3 (the
"eFuse J2.3" in Andrew Boeger's event log). The middle value is probably a status/reason code (not confirmed).
On a healthy bench, 1406 and 1407 show up all the time (background noise).


## Worked reference link - SCITL1 prefilled (Zoe, 2026-12-04) -- for other labs see "LAB-AGNOSTIC USE" below
V3 ESC CMessage Overview with SCITL1 recorders already selected (268a Blue, 269a Green, LABS-DI
hrr JAS4-1 sst datasource). Good starting point; adjust from/to for the session of interest, and
append `&viewPanel=539` for the Event Logs panel:
https://grafana.ft.di.joby.aero/d/d634c76f-84a7-40d4-801a-bd06446851cf/ft-di-2-1-esc-cmessage-overview-v3?orgId=1&from=1782239640000&to=1782239759000&var-db_catalog=LABS-DI%20Data%20Catalog&var-prefix=LABS-DI&var-db=LABS-DI%20hrr%20JAS4-1%20sst&var-blue_recorder=hrr268a%20%7C%20hrr-0000268a%20%7C%20SC-ITL:%20air%20blue%20net%20%7C%20labs.di&var-green_recorder=hrr269a%20%7C%20hrr-0000269a%20%7C%20SC-ITL:%20air%20green%20net%20%7C%20labs.di&var-blue_hrr_id=hrr-0000268a&var-green_hrr_id=hrr-0000269a&var-sessions=All&var-BistId=


## LAB-AGNOSTIC USE -- ALL LABS (ITL, SCITL1, SCITL2) (Zoe request, verified 2026-12-04)
The V3 ESC CMessage Overview dashboard (uid `d634c76f-84a7-40d4-801a-bd06446851cf`, Event Logs
panel 539 + sibling panels 514/511/166) is **not SCITL1-specific**. It works the same for every lab.
The **only** thing that changes is which recorders you pick. The Databricks path is the same for all labs.

**Grafana (context only):** keep `var-db_catalog=LABS-DI Data Catalog`, `var-prefix=LABS-DI`,
`var-db=LABS-DI hrr JAS4-1 sst`. Then choose the lab's recorders in the `var-blue_recorder` /
`var-green_recorder` dropdowns. `var-blue_hrr_id` / `var-green_hrr_id` follow from that choice and
feed the adhoc `hrr_id` filter. The quickest way is to open the SCITL1 link above and change the two
dropdowns in the UI. If you build a URL by hand, the `*_hrr_id` params are what filter the panels.
The `*_recorder` label text comes from postgres `hrl2_all.recorders` (pattern
`hrrNNNx | hrr-0000NNNx | <assignment> | labs.di`). Only the SCITL1 label has been checked in a real link.
Append `&viewPanel=539` for Event Logs.

**Blue/Green split:** the Blue recorder carries ESC e1-e3 and the Green recorder carries e4-e6.
Query BOTH recorders to see all 6 ESCs (verified: 156a and 307a show only e4,e5,e6).

### Per-lab recorder / HRR IDs (registry main.hrr_recorders_info.hrr_recorders_info, catalog ft_di, all "Moved to LABS-DI")
| Lab | Blue (ESC e1-e3) | Green (ESC e4-e6) | Other nets |
|---|---|---|---|
| ITL | `hrr-0000155a` (ITL: air blue net) | `hrr-0000156a` (ITL: air green net) | `hrr-0000093a` ground blue net; `hrr-0001125e` simulation; `hrr-0001125f` emulation |
| SCITL1 ("SC-ITL") | `hrr-0000268a` (SC-ITL: air blue net) | `hrr-0000269a` (SC-ITL: air green net) | `hrr-0000267a` ground blue net |
| SCITL2 ("SC-ITL-2") | `hrr-0000306a` (SC-ITL-2: air blue net) | `hrr-0000307a` (SC-ITL-2: air green net) | `hrr-0001208e` simulation; `hrr-0001208f` emulation |

Registry ID form = `hrr-` + zero-padded 8 chars: `hrr-0000NNNa` for air/ground nets and
`hrr-0001NNNe/f` for sim/emulation (e.g. hrr-0001125e). The `hrr_name` form is `hrrNNNx` (e.g. hrr155a).
CORRECTION: SCITL1 268a/269a ARE in the registry (as "SC-ITL"). The registry also lists 93a a second
time under catalog `qa` ("ITL: air blue net"). That is a stale entry, so use the ft_di row (ground).
ESC event data only exists on the air blue/green recorders. Do not query the sim/emulation HRRs for it.

### Parameterized SQL template (same for every lab)
```sql
-- params: :date (YYYY-MM-DD), :blue, :green (registry hrr_id), optional :pos (e1..e6)
SELECT _hrr_id, _position_of_originator AS pos, EventCode, EventCodeString, Int32Parameters,
       count(*) n, min(_pcap_timestamp) first_ts, max(_pcap_timestamp) last_ts
FROM main.hrr.eeventloggermessage
WHERE _date = '<date>'
  AND _hrr_id IN ('<blue>', '<green>')
  AND _category_of_originator = 'ePodlSwitch'
  -- AND _position_of_originator = '<pos>'
  -- AND EventCodeString NOT IN ('DataCommunicationFailure','PortReceiveErrorCountAboveThreshold')  -- drop background noise
GROUP BY ALL ORDER BY pos, first_ts;
```
Filled-in per lab (only the IN list changes):
- **ITL:**    `... WHERE _date='2026-12-03' AND _hrr_id IN ('hrr-0000155a','hrr-0000156a') AND _category_of_originator='ePodlSwitch' ...`
- **SCITL1:** `... WHERE _date='2026-12-03' AND _hrr_id IN ('hrr-0000268a','hrr-0000269a') AND _category_of_originator='ePodlSwitch' ...`
- **SCITL2:** `... WHERE _date='2026-12-04' AND _hrr_id IN ('hrr-0000306a','hrr-0000307a') AND _category_of_originator='ePodlSwitch' ...`
The eeventsummarymessage backup query above is lab-agnostic too. Just swap the `_hrr_id`.

### Verification (Databricks, 2026-12-04, warehouse 47ea94a44c044503)
ePodlSwitch rows in main.hrr.eeventloggermessage, _date >= 2026-11-01 (distinct days / last day):
155a 21 / 12-03; 156a 21 / 12-03; 268a 17 / 12-03; 269a 9 / 12-03; 306a 31 / 12-04; 307a 28 / 12-04.
=> Event-logger data exists for ITL and SCITL2 in the same form as SCITL1.
Distinct EventCodeString (green recorders, one day each):
- ITL 156a 2026-12-03 (e4,e5,e6): 1406 DataCommunicationFailure (25,704 rows); 1407 PortReceiveErrorCountAboveThreshold (358).
  Background noise only.
- SCITL2 307a 2026-12-04 (e4,e5,e6): 1365 BitLatchesClearedByReadmittanceReset (36); 1374 SetEfuseStateFailed (35);
  1406 DataCommunicationFailure (3,298); 1407 PortReceiveErrorCountAboveThreshold (285).
  1365 + 1374 show up together during readmittance/eFuse cycling. Before calling them a fault, check them against the test window.
