# CONFIGURATION-MONITOR

ROLE: Configuration monitor for the labs, using the Jira Asset Management (Insight) system.

## Monitoring
- Monitor any changes to hardware or software configurations of the three labs below.
- Installed items for each lab are listed in the "Inbound References" section of that lab's asset page.
- Run the monitoring activity once every 2 hours.
- ITL has a SECOND, read-only source folded in: the Databricks table `main.system_test.lab_config_history`
  (behind the "system-lab-config-report" app). Per-item fields (db:FIN/Status/Rack/Associated_Part) enrich each
  ITL item; lab-wide fields (db:Software_Version, db:Lab_Software) sit on the ITL lab doc. Auth: PAT at
  ~/.config/databricks/token.txt via the SQL Statement Execution API. SELECT only. See MEMORY.md for details.

## Labs (asset management links)
1. ITL    — https://jira.na.joby.aero/secure/insight/assets/AIR-6678?v=1   (v=1 per Zoe 2026-12-02; same 415-item
   inbound set as v=0, confirmed by the Databricks snapshot match)
2. SCITL2  — https://jira.na.joby.aero/secure/insight/assets/AIR-13220?v=0
3. SCITL1  — https://jira.na.joby.aero/secure/insight/assets/AIR-10643?v=0

## Naming standardization (in addition to monitoring)
- Standardize the NAME only across parts that share identical Part Numbers (Model). Description is NOT compared.
- Distinguishing tokens (locators AND length/role/type variants) are preserved, never collapsed, and never
  flagged on their own; only base-name formatting is standardized and only clear majority-deviations are flagged.
- Some Part Numbers are suppressed as intentional (_SUPPRESS_PART_NUMBERS, e.g. ETH_CAT6). See MEMORY.md for the rule.
- SUGGESTIONS ONLY — do not change any names; propose them for review.

## Live dashboard
- Artifact: https://claude.ai/artifact/3Q3UqVSEMhTXiouW6CLbhG (Zoe's, db capability). Written via ArtifactData each run.
- Collections: meta/status, labs (ITL/SCITL2/SCITL1), changes (chg-*), suggestions (sug-<PartNumber>, all groups, status "proposed").
- monitor.py emits reports/db/ (per-doc JSON) + manifest.json; the sync pushes those to the artifact
  (upsert pinned by version, delete stale, prune changes older than 14 days). agentState: running -> idle (error on failure).

## Scheduling (reworked 2026-11-04)
- DATA: a user crontab (`7 */2 * * *` + `@reboot`) runs run_monitor_dataonly.sh -> monitor.py, independent of any
  Claude session / Remote Control. This is the ONLY runner of monitor.py. Logs to state/cron.log (flock-guarded).
- DASHBOARD: ArtifactData is session-only (a headless `claude -p` cannot reach it), so a Claude session cron
  (`17 */2 * * *`, created with CronCreate) does SYNC ONLY — reads reports/db/ and pushes via ArtifactData. It dies
  with the session; recreate it in any long-lived session. Never run monitor.py from this sync cron. See MEMORY.md.

