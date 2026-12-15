# Powered Data Network — PRIMARY Grafana Dashboard

> **This is Herbie's main Grafana dashboard** (confirmed by Zoe, 2026-12-03). Joby internal only.
> Grafana is cookie-only on the host and currently expiring fast, so prefer **Databricks `main.hrr.*`**
> for programmatic queries (see network_telemetry_schema.md) and use this dashboard as the standing
> visual view. Panel-level query detail can be captured later when a fresh Grafana token/cookie is
> available (my session's Grafana connectors return 401; the host cookie was also expired at build time).

## Dashboard
- **Title:** `Powered Network - IFPCS - (V3 Software) - FMET & RBV`
  (FMET = Failure Mode Effects Testing; RBV = Requirements-Based Verification; IFPCS = Integrated
  Flight Propulsion & Control System, which the Powered Network is part of.)
- **Host:** `grafana.ft.di.joby.aero`
- **UID:** `aabf0657-89a2-48dd-968a-cb08a716985a`
- **Slug/path:** `/d/aabf0657-89a2-48dd-968a-cb08a716985a/powered-network-ifpcs-v3-software-fmet-and-rbv`
- **Full URL (template):**
  `https://grafana.ft.di.joby.aero/d/aabf0657-89a2-48dd-968a-cb08a716985a/powered-network-ifpcs-v3-software-fmet-and-rbv?orgId=1&from=<startMs>&to=<endMs>&var-db_catalog=LABS-DI%20Data%20Catalog&var-prefix=LABS-DI&var-db=<datasource>&var-blue_recorder=<blue>&var-blue_hrr_id=<blueId>&var-green_recorder=<green>&var-green_hrr_id=<greenId>&var-sessions=All&var-filters=hrr_id%7C%3D~%7C%2F$%7Bblue_hrr_id%7D__gfp__$%7Bgreen_hrr_id%7D%2F&var-actuator=e1A...e6B`

## Template variables (what to set per investigation)
| Variable | Meaning | Value seen / how to set |
|---|---|---|
| `db_catalog` | data catalog | `LABS-DI Data Catalog` (fixed) |
| `prefix` | catalog prefix | `LABS-DI` (fixed) |
| `db` | **the datasource/database — MIND THE ROLLOVER** | e.g. `LABS-DI hrr JAS4-1 sst (old <= 2026-1125)`. There is an OLD datasource for data **on/before 2026-11-25** and a NEWER one after. Pick the one matching the test date. (This is the same LABS-DI datasource rollover investigated during the ITL recorder-gap question.) |
| `blue_recorder` / `blue_hrr_id` | Blue-net recorder | ITL: `hrr155a \| hrr-0000155a \| ITL: air blue net` / `hrr-0000155a`. SCITL2 Blue = 306a. |
| `green_recorder` / `green_hrr_id` | Green-net recorder | ITL: `hrr156a \| hrr-0000156a \| ITL: air green net` / `hrr-0000156a`. SCITL2 Green = 307a. |
| `sessions` | session filter | `All` (default) |
| `filters` | row filter | `hrr_id =~ /${blue_hrr_id}__gfp__${green_hrr_id}/` — matches rows from **either** the Blue or Green hrr_id (so the dashboard shows both networks together). `__gfp__` is the Grafana multi-value join between the two IDs. |
| `actuator` | which actuator lanes | multi-select `e1A,e1B,e2A,e2B,e3A,e3B,e4A,e4B,e5A,e5B,e6A,e6B` (all 12 lanes; narrow to the station of interest). |
| `from` / `to` | time window (epoch **ms**) | set to the **pylero injection window** Duke supplies (UTC). Example window in the shared link: `1795629583000`–`1795630048000`. |

## How Herbie uses it
1. From Duke's dispatch, take the **lab**, its **HRRs**, and the **pylero UTC window**.
2. Set `db` to the datasource matching the test **date** (old `<= 2026-11-25` vs newer).
3. Set `blue/green_recorder` + `_hrr_id` to the lab's Blue/Green recorders (ITL 155a/156a; SCITL2 306a/307a). The `filters` var then scopes to both.
4. Set `actuator` to the station(s) in question; set `from`/`to` to the injection window.
5. Read the FMET/RBV panels for Blue-vs-Green network health; corroborate quantitatively in Databricks `main.hrr.*` (PHY link/SQI, MAC drops, transport loss%, PoE, powered-network channel, node health).
- HRR map reminder: ITL = 155a (blue) / 156a (green) / 93a (ground) / 1125e (simulation) / 1125f (emulation); SCITL2 = 306a / 307a / 1208e/1208f. (157/158 are NOT ITL.)

## TODO (enrich when Grafana auth is available)
- Pull panel list + per-panel queries (`get_dashboard_summary` / `get_dashboard_panel_queries` on UID
  `aabf0657-89a2-48dd-968a-cb08a716985a`, or host `GET /api/dashboards/uid/<uid>` with a fresh cookie)
  and record which panels map to which telemetry (link status, CRC, packet loss, chip resets, e-fuse,
  switch health) so Herbie can cite panels directly.

## Databricks mapping (confirmed 2026-12-03)
The Grafana "LABS-DI" names are datasource LABELS, not Databricks catalog names (there is NO
`LABS-DI` catalog). Confirmed by querying Databricks directly:
- **Powered-network telemetry -> `main.hrr.*`** (catalog `main`, schema `hrr`). The Grafana datasource
  `LABS-DI hrr JAS4-1 sst` resolves to this schema. All cmessage tables in network_telemetry_schema.md
  (PHY/link, MAC drops, PoE, transport stats, powered-network channel, node health, ISM, PBIT) live here.
- **Recorder registry -> `main.hrr_recorders_info.hrr_recorders_info`** backs the dashboard blue/green
  recorder dropdowns. Columns: `hrr_id, hrr_name, assignment, properties, catalog, insert_at, update_at`.
  `assignment` = human label (e.g. "ITL: air blue net"); `catalog` = which data catalog that recorder
  sits in -- **this is what drives the `var-db` old (<=2026-11-25) vs newer rollover**. Read this table
  to map a recorder/lab to its data location instead of hard-coding.
- Monthly cmessage partitions exist (e.g. `main.hrr.all_cmessages_2026_10`) alongside `all_cmessages`.
- **Bottom line for Herbie:** query `main.hrr.<e*message>` filtered by `_hrr_name`/`_hrr_id` (from the
  recorder registry for the lab), `EAirframePosition`/`ENetworkPortNumber`/`EPort`, and the pylero UTC
  window. Use the dashboard for the visual Blue-vs-Green view; use `main.hrr` for the numbers.

## Panel queries — DONE (2026-12-03)
Pulled the full dashboard JSON (222 panels, ~35 rows) with a fresh Grafana cookie. The panels query
**InfluxDB** (the LABS-DI datasource) in **InfluxQL**, measurements = PascalCase cmessage names in schema
`default`. **Databricks `main.hrr` is the durable mirror** Herbie queries (lowercase tables, same fields;
InfluxDB tag `hrr_id` = Databricks column `_hrr_id`). Full panel list, field/tag conventions, and copy-able
query templates are in **knowledge/network_dashboard_panels.md**.
