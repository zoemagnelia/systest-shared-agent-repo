#Configuration-monitor Memory

Durable facts configuration-monitor accumulates. Configuration-monitor agent appends its own learnings

## Jira Insight access (verified 2026-10-30)
- Instance: https://jira.na.joby.aero (Jira Data Center + Insight/Assets app).
- Auth: Personal Access Token at ~/.config/jira/pat.txt, used as `Authorization: Bearer <token>`.
  Basic auth returns 403; Bearer with a valid DC PAT returns 200. Token must be a DC PAT (avatar -> Profile -> Personal Access Tokens), not an app/OAuth token.
- A lab's "Inbound References" (= items installed in the lab) are retrieved by IQL:
  `object having outboundReferences(Key="<LAB_KEY>")` against /rest/insight/1.0/iql/objects
  (paginated: page, resultPerPage, includeAttributes=true). The reverse, inboundReferences(),
  returns the few software/firmware items the lab points out to — NOT the installed hardware.

## Databricks config source for ITL (Zoe, 2026-12-02) — READ ONLY
- App web UI (humans only, OAuth SSO; a PAT gets 302): https://system-lab-config-report-1086519755754860.aws.databricksapps.com/ — select lab = ITL. This is the
  human-facing report for the same `main.system_test.lab_config_history` table monitor.py reads directly.
- Second source for ITL only: Unity Catalog table `main.system_test.lab_config_history` (the table
  behind the "system-lab-config-report" Databricks app). The app's own web URL needs OAuth SSO and
  rejects a PAT (302), so monitor.py reads the table directly via the SQL Statement Execution API.
- Auth: PAT at ~/.config/databricks/token.txt (Bearer). Workspace https://joby-aviation-main.cloud.databricks.com,
  warehouse 47ea94a44c044503 (Serverless Starter, RUNNING). SELECT only; never write. motor_expert uses the same path.
- Query: latest Snapshot_Timestamp for Lab_Key='AIR-6678' (snapshot refreshes ~daily; all labs share one ts).
  At the latest snapshot ITL = 415 rows, EXACTLY matching the Jira inbound count (join key = Insight object `Key`, 415/415).
- Folded in, namespaced "db:" so it never collides with Jira attrs:
  - PER-ITEM (vary by unit) -> added to each ITL item, diffed per item: db:FIN, db:Status, db:Rack, db:Associated_Part.
  - LAB-WIDE (1 distinct value across all items) -> on the ITL lab doc (labs/ITL "config"), diffed ONCE so a
    software change is 1 row not 415: db:Software_Version (e.g. s4tc-v3.13-b004), db:Lab_Software (stack list).
    Lab-wide prev state in state/itl_labconfig.json.
- db:* first-appearance (None->value) is NOT flagged (diff_items skips it) so rollout/new-installs don't flood.
  Fail-soft: any Databricks error -> ITL Jira monitoring continues, run logs "unavailable", flags nothing.
- CPU/OS/Firmware/RAM/Port_Count columns exist but are NULL for ITL — not folded in until populated.

## ITL asset URL v=1 — DONE (Zoe, 2026-12-02)
- ITL's stored asset URL is v=1 ("v": 1 on its LABS entry; asset_url(lab) uses per-lab "v", default 0).
  v is a display-only view: the IQL fetch is v-independent and returns 415, matching the Databricks snapshot
  (415), so v=0 and v=1 are the same inbound set. SCITL1/SCITL2 stay v=0.

## Data model
- Lab keys: ITL=AIR-6678, SCITL2=AIR-13220, SCITL1=AIR-10643.
- Per-item attributes include Name, Display Name, Description, Manufacturer, Model, Serial Number,
  Article Identity (Model;Serial;), Installed On (ref -> lab), calibration fields.
- There is no "Part Number" attribute; Model is the Part-Number equivalent (approved by Zoe 2026-10-30).
  Serial Number distinguishes individual units.
- Baseline counts 2026-10-30: ITL 403, SCITL2 421, SCITL1 354 installed items.

## Naming suggestions: NAME ONLY (Zoe, 2026-11-02)
- Only the Name is standardized. Description is no longer compared or proposed — monitor.py analyzes Name only,
  in both the local report and the dashboard suggestions. Dropping Description cut suggestions 58 -> 23.

## Distinguishing-token rule (Zoe, 2026-11-02) — supersedes the old analyze_field logic
- A token that marks a legitimately different unit/location/variant is PRESERVED, never collapsed, and never
  on its own triggers a suggestion. Detected by: colors (+index), station/position codes [A-Za-z]{1,5}\d+[A-Za-z]?
  (C4, CVA2, HRR01, J4, V1), index words (Battery/Unit/Channel/Station/Slot/Bay/Rack/Port/Node), location/role
  words (Dyno/Tilt/VPA/Transmitter/Receiver/Tx/Rx/etc.), measurements (\d+ + ft/m/v/a/w/hz/...), bare digits, and a
  small curated length/role/type set _DISTINGUISHING_WORDS={maintenance,veristand,dual,ethernet} (hand-maintained).
- analyze_name_group outcomes: 'formatting' (same name, case/whitespace only), 'format_template' (differs only by
  distinguishing tokens but base formatting drifts -> normalize base, keep each locator), 'majority' (clear base
  majority, flag the odd ones). No clear majority / near-all-distinct -> NOT flagged (intentional per-unit scheme).
  This removed the per-unit/placeholder noise (e.g. TEMP_HARNESS_*, placeholder PN TEMP_INFRA_PN).
- _SUPPRESS_PART_NUMBERS = {ETH_CAT6}: Zoe ruled its "(VSC Ground)"/"SCITL2 Emulator" qualifiers intentional;
  never flag that PN. Extend as Zoe confirms more.
- Final dashboard suggestions after all refinements (2026-11-02): 16 = 9 majority + 4 formatting + 3 format-template. See [[configuration-monitor]].
- Idempotent createdAt (2026-11-02): each suggestion's first-proposed time persists in state/suggestion_created.json
  (id -> ISO, pruned to live ids each run). So unchanged suggestions regenerate byte-identical and the 2h sync skips
  them (only meta/status + labs change on a quiet run). Seeded initially from the then-live dashboard createdAt values.

## Naming suggestions heuristic (refined 2026-10-30, approved by Zoe)
- Group installed items by Model (Part Number). Per group, analyze Name (Description dropped 2026-11-02):
  - Skip near-all-distinct groups (distinct normalized values > max(2, n/2)) — these are legitimate
    per-unit designator schemes (e.g. 463M-OEM "Blue 1/2/3, Green 1/2/3"; 505163-001 .../CVA3/EPU3B),
    NOT inconsistencies.
  - 'formatting': values match after whitespace/case normalization but raw differs -> suggest the
    already-clean form as standard (never suggest adding stray whitespace).
  - 'majority': a clear majority value exists and a minority deviates -> suggest the majority as standard.
  - 'review': clustered but no clear majority (e.g. 2 units, 1 vs 1) -> list variants, recommend review,
    offer no standard (avoids guessing the wrong direction).
- This cut false positives roughly in half (ITL 39->23, SCITL2 39->14, SCITL1 38->8). See [[configuration-monitor]].

## Live dashboard (set up 2026-10-30, approved by Zoe)
- Artifact URL: https://claude.ai/artifact/3Q3UqVSEMhTXiouW6CLbhG (Zoe's private artifact, db capability; slug 1369e98f-41fc-44c6-ac3d-0019bec94bef). Page is read-only and renders meta/labs/changes/suggestions live.
- TOOLING CHANGE (2026-12-02): the dashboard DB is now written with the `claude-artifacts` MCP tools
  (db_get/db_list/db_query/db_write), NOT the old `ArtifactData` tool (removed). db_write: ops with ifVersion
  (from a prior read), <=50 ops/call, one call at a time, ~2s between calls; pass the artifact URL as `slug`.
  labs/ITL now carries a "config" object (db:Software_Version, db:Lab_Software) from the Databricks source.
- monitor.py writes reports/db/{meta_status.json, labs/<ITL|SCITL2|SCITL1>.json, changes/<id>.json, suggestions/<id>.json} + manifest.json. The sync step pushes these via ArtifactData, all writes pinned to last-read version (list a collection to get versions cheaply), batches <=50.
- labs docs keyed by short name (ITL/SCITL2/SCITL1); data.key = short name (dashboard orders by it), assetId = AIR-* key.
- suggestions keyed sug-<sanitized Model>, aggregated across all 3 labs. Zoe chose to show ALL groups (2026-10-30: 58 total = 15 concrete + 43 review-only), not just concrete ones.
- changes: one doc per delta (added/removed/attr-change), detectedAt = run time; prune > 14 days (Zoe's choice).
- First real baseline write done 2026-10-30 (replaced the sample rows). See [[configuration-monitor]].

## Scheduling architecture (reworked 2026-11-04, approved by Zoe)
- WHY: the old schedule was a Claude *session cron* (CronCreate) — in-memory, dies with the session, 7-day expiry, fires only while the session is alive+idle. On 2026-11-02 the owning session ended (machine stayed up, then rebooted 11-03 & 11-04), so no run fired for ~2 days. systest-dev01 is Ubuntu Linux (NOT Windows — no Task Scheduler). It does not sleep (sleep/suspend/hibernate.target inactive).
- KEY CONSTRAINT: `ArtifactData` (the dashboard DB tool) exists ONLY inside a claude.ai-connected session. A headless `claude -p` from cron does NOT have it (verified 2026-11-04). So an OS cron can refresh the LOCAL data but cannot write the live dashboard.
- SPLIT design now in place:
  - DATA LAYER — user crontab (`crontab -l`): `7 */2 * * *` + `@reboot sleep 90` run run_monitor_dataonly.sh, which runs `python3 -I monitor.py` under flock (state/cron.lock), logging to state/cron.log. Session/Remote-Control independent, no tokens, no permission scope. This is the ONLY thing that runs monitor.py (single source of the snapshot diff).
  - DASHBOARD LAYER — a session cron (session-only, CronCreate) `17 */2 * * *` does SYNC ONLY (no monitor.py): reads reports/db/ and pushes to the artifact via ArtifactData (version-pinned, batch<=50), prunes changes >14d, upserts only changed suggestions. Offset to :17 so it runs after the :07 data job. Dies with the session (fragile by design; the data layer is the robust part). Recreate it in any long-lived session with the same sync-only prompt.
- KNOWN LIMITATION: reports/db/changes is overwritten each OS run, so if NO session syncs for several OS cycles, the granular change-log for the skipped windows is lost (item counts/snapshot stay correct). Fix later = append changes to a persistent log in monitor.py (needs re-approval).
- Do NOT run monitor.py from the session cron too — it would consume the snapshot diff and the dashboard would show 0 changes.

## ITL in Jira Asset Management (AMS) — location (Zoe, 2026-12-02)
- The ITL configuration items live in Jira Asset Management (Jira AMS / Insight) under object AIR-6678.
  Authoritative human-facing asset page for the ITL: https://jira.na.joby.aero/secure/insight/assets/AIR-6678?v=0
  (v is a display-only view; v=0 and v=1 show the same 415-item inbound set.) monitor.py reads this
  object's inbound references as the ITL primary config source.


## DATA-ANSWER RIGOR STANDARD (applies to EVERY data question; added 2026-12-08)
Never state more than the data supports -- a confident WRONG answer is worse than "I don't
know / no data for that". For ANY answer drawn from telemetry, a database, logs, or a dashboard,
ALWAYS do all six:
1. STORE & WINDOW: name the data source(s) and the exact time window queried. Data is often SPLIT
   across stores/namespaces (different DBs, old vs current archives, renamed labs, Databricks vs
   influx). If one store lacks days/rows in the window, CHECK ANOTHER and say so before concluding.
2. DENOMINATOR: state exactly what you counted and over what, and whether excluded states and
   no-data periods are in or out. Give a FRACTION with counts -- never "all day" / "every day" /
   "always" generalized from a subset or across gaps.
3. TIME ZONE / DAY BOUNDARY: state the convention (UTC vs local America/Los_Angeles; mind DST).
   Per-day numbers shift with the boundary; name which you used. Grafana panels display local time.
4. SAMPLE RATE / COUNT: report sample counts; note sparse signals so "fraction of OBSERVED
   samples" is explicit and no-data gaps are understood as excluded, not zero.
5. MEASURED vs INFERRED: separate what you observed from what you assume; give a confidence; NEVER
   interpolate across gaps or present a guess as a fact. If you cannot verify, say so plainly.
6. SIGNAL IDENTITY: confirm the exact measurement/field/tag/column is the signal asked about; a
   dashboard panel plots one specific signal -- verify which before calling it right or wrong
   (e.g. a self-reported BIT/CBIT result is NOT the same as the raw hardware register).


## PDIF snapshots — act-central (Zoe, 2026-12-18)
- ESC **PDIF** (port/device provisioning) snapshots live in act-central (sandbox):
  `https://act-central.sandbox.vft-eks.az.joby.aero/snapshots?page=0&pageSize=25&tag=<LAB>`
  - SCITL2 -> `tag=SCITL2` (UPPERCASE); SCITL1 -> `tag=scitl1` (LOWERCASE). The tag case DIFFERS per lab — use exactly these.
- Auth: Joby Microsoft SSO (OAuth, interactive). A headless `claude -p`/PAT does NOT work (SPA + SSO redirect to login.microsoftonline.com); open in a signed-in browser, like the human-facing Databricks lab-config app.
- Use: compare PDIF port mappings (e.g. `GetPortMappedConfigurationPosition` for ports such as J5-2 / J7-1) between ESCs in one lab and between labs. Directly relevant to ESC DataComm cBIT (reason 14 `PortNotInUseButHasTraffic`) — see [[power-network-expert]] and kata ticket systest-collab#6b4s.
- CAVEAT (verified 2026-12-18): the snapshot captures PDIF for **Zynq targets only**. ESC PoDL switches (`category=PodlSwitch`, `targetType=Esc`) show `pdifQueryStatus=Skipped(NotZynq)` with an EMPTY `pdif` array — so the ESC switch/port map (e.g. J5-2/J7-1 in-use mapping, `GetPortMappedConfigurationPosition`) is NOT in act-central snapshots. For an ESC port-map comparison use the switch-target source (`alpha10_6_switch_targets_*`) or the HRR MAC-status table (`eesclruportnetworkmacstatusmessage`), not these snapshots.
- API (for structured pulls): base `https://act-central-api.sandbox.vft-eks.az.joby.aero`; Bearer token from the SSO-authenticated browser session (sessionStorage `auth_access_token`). `GET /snapshots?tag=<LAB>&page=&pageSize=` lists; `GET /snapshots/{id}` returns `snapshotData.devices[]`, each with `pdif[]` (pdifTypeName, memberVars, trace.fileName), `releaseIds`, `category`, `position`. Build/releaseIds comparison here confirmed SCITL1=s4tc-v5-b091 vs SCITL2=s4tc-v3.13.02 (different builds).
