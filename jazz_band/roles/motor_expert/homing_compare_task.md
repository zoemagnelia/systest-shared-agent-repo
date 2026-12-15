# Task: compare two homing data sets (ITL blue hrr155a) VIA DATABRICKS

Use DATABRICKS, NOT Grafana. The Grafana LABS-DI data lives in the Databricks Unity Catalog.

Auth / endpoint:
- Workspace: https://joby-aviation-main.cloud.databricks.com
- PAT: ~/.config/databricks/token.txt (Bearer). READ ONLY.
- Warehouses RUNNING: Serverless Starter = 47ea94a44c044503 ; Starter = 811615f4088e6efe (use one).
- Run SQL: POST /api/2.0/sql/statements  JSON {"warehouse_id":"...","statement":"...","wait_timeout":"30s"}.
  List warehouses: GET /api/2.0/sql/warehouses. Find the catalog with SHOW CATALOGS.

Two data sets (SAME recorder hrr155a = ITL air blue net, hrr-0000155a):
- Set 1: time window 1795558936041 .. 1795559165339 (ms epoch); Grafana var-db "LABS-DI hrr JAS4-1 sst" (CURRENT).
- Set 2: time window 1795561756000 .. 1795561865000 (ms epoch); Grafana var-db "LABS-DI hrr JAS4-1 sst (old <= 2026-1125)" (ARCHIVED/old).
These two var-db values map to two different Databricks schemas/tables under the LABS-DI catalog. Find both.

DO (READ ONLY -- SELECT/SHOW only, never INSERT/UPDATE/DROP):
1. SHOW CATALOGS; find the LABS-DI catalog (exact name). SHOW SCHEMAS to find the current "sst" and the "old <= 2026-1125" hrr/JAS4-1 schemas, and the table(s) with homing data for hrr-0000155a.
2. Identify the HOMING signals/columns (homing position, offset, direction, state/success/fault, effector/axis id, timestamp). Figure out the time column format vs the ms-epoch windows above.
3. Pull homing data for Set 1 (current schema, Set 1 window) and Set 2 (old schema, Set 2 window), filtered to hrr-0000155a.
4. Compare and report SUBSTANTIVE differences: which effectors/axes homed, positions/offsets, direction, timing/sequence, success vs fault, value differences; note if one schema has data the other lacks.
5. Be concise; cite catalog.schema.table + columns used. If you cannot find homing tables, report what schemas/tables you DID find so Zoe can point you.
