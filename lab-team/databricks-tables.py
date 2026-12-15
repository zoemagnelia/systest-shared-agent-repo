#!/usr/bin/env python3
"""databricks-tables.py - emit webroot/databricks-tables.json: schema + descriptions of the
main.system_test Databricks tables (for the dashboard Databricks tab) plus LIVE row counts/freshness.
Descriptions live here; counts come from Databricks. Run from ~/lab-team. Env: DATABRICKS_* (from secrets/extra-secrets.env)."""
import json, os, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4sysv_databricks_sync as w

HOST = os.environ.get("DATABRICKS_HOST", "joby-aviation-main.cloud.databricks.com")
CAT, SCH = os.environ.get("DATABRICKS_CATALOG", "main"), os.environ.get("DATABRICKS_SCHEMA", "system_test")
OUT = os.path.join(os.path.expanduser("~"), "lab-team", "webroot", "databricks-tables.json")

TABLES = [
 {"group": "S4SYSV analytics (box-central, ~3x/day)", "name": "s4sysv_builds", "grain": "one row per TeamCity build",
  "load": "full reload", "ts_col": "ts",
  "desc": "Every nightly/SaaS build of an S4SYSV test on a lab. Carries the software identity (build_tag, usid, preset) the whole analytics layer keys off.",
  "cols": [("build_id", "BIGINT", "TeamCity build id - PK"), ("ts", "TIMESTAMP", "build start, UTC"), ("lab", "STRING", "CRITL / SCITL1 / SCITL2 / ITL1"), ("source", "STRING", "nightly | saas"), ("status", "STRING", "SUCCESS | FAILURE"), ("flight_script", "STRING", "the test (.feature) run"), ("ntests", "BIGINT", "scenario count the build reported"), ("build_tag", "STRING", "software version tag, e.g. s4tc-v3-b301"), ("usid", "STRING", "unique software id"), ("preset", "STRING", "lab mode preset"), ("maestro_tag", "STRING", "release tag"), ("mdc_tag", "STRING", "MDC image tag"), ("saas_client", "STRING", "SaaS client version"), ("config", "STRING", "TeamCity build-config id"), ("branch", "STRING", "VCS branch"), ("number", "STRING", "TeamCity build number"), ("vcs_number", "STRING", "git commit sha"), ("ingested_at", "TIMESTAMP", "first ingest time"), ("meta_at", "TIMESTAMP", "enrichment time")],
  "feeds": "Build Health, version dropdowns, scope bars, Test Runs by Lab"},
 {"group": "S4SYSV analytics (box-central, ~3x/day)", "name": "s4sysv_results", "grain": "one row per scenario-run (one Gherkin scenario in one build)",
  "load": "append (dedup per build)", "ts_col": "ts",
  "desc": "The grain everything rolls up from. Human-named: test_id = the Polarion .feature id (the test); scenario_name = the Gherkin scenario.",
  "cols": [("build_id", "BIGINT", "FK -> s4sysv_builds"), ("run_idx", "BIGINT", "run index within the build"), ("scenario_name", "STRING", "Gherkin scenario (pytest-bdd test)"), ("ts", "TIMESTAMP", "run time, UTC"), ("lab", "STRING", "lab"), ("source", "STRING", "nightly | saas"), ("branch", "STRING", "VCS branch"), ("test_id", "STRING", "Polarion S4SYSV .feature id - the test"), ("variant_key", "STRING", "lab + feature variant identity"), ("feature_basename", "STRING", "feature-file basename"), ("candidates", "STRING", "attribution candidates (diagnostic)"), ("multi", "BIGINT", "maps to multiple scenarios (0/1)"), ("subsystem", "STRING", "Flight Sensors / Pilot Inceptors / Powered Network / Claw"), ("facet", "STRING", "FMET | RBV"), ("speed", "BIGINT", "airspeed (kn)"), ("status", "STRING", "SUCCESS | FAILURE | IGNORED"), ("duration_ms", "BIGINT", "step duration (ms)"), ("attr_src", "STRING", "how scenario/subsystem was attributed")],
  "feeds": "Scenarios Breakdown, critical-scenarios-clean, by-speed, fail-rate"},
 {"group": "S4SYSV analytics (box-central, ~3x/day)", "name": "s4sysv_scenario_classes", "grain": "classification map: one row per (test, scenario)",
  "load": "full reload", "ts_col": None,
  "desc": "The class each scenario carries within its test - what makes a run critical-scenarios-clean vs just scaffolding noise.",
  "cols": [("test_id", "STRING", "FK -> s4sysv_results.test_id"), ("scenario_name", "STRING", "FK -> s4sysv_results.scenario_name"), ("scenario_class", "STRING", "critical | scaffolding | review | excluded | trigger")],
  "feeds": "the scenario_class gate behind critical-scenarios-clean + readiness"},
 {"group": "S4SYSV analytics (box-central, ~3x/day)", "name": "s4sysv_build_verdicts", "grain": "one row per build (build x test): the per-build verdict",
  "load": "full reload", "ts_col": "ts",
  "desc": "The per-build gradebook: each build judged in OUR glossary - did the fault verification run, and did it pass clean. Single source of truth with the box dashboard (same run_verdicts() logic). The HUM Automation page reads this.",
  "cols": [("build_id","BIGINT","TeamCity build id (FK -> s4sysv_builds)"), ("lab","STRING","CRITL / SCITL1 / SCITL2"), ("test_id","STRING","the .feature / Polarion id under test; NULL on a setup-abort with no rows"), ("ts","TIMESTAMP","build time, UTC"), ("source","STRING","nightly | saas"), ("build_tag","STRING","software version tag"), ("usid","STRING","unique software id"), ("preset","STRING","lab mode preset"), ("status","STRING","TeamCity build status"), ("feature","STRING","feature-file basename"), ("subsystem","STRING","Flight Sensors / Pilot Inceptors / Powered Network / CLAW"), ("facet","STRING","FMET | RBV"), ("speed","STRING","airspeed, e.g. 120kt"), ("scenario_runs","BIGINT","scenario-run attempts in the build"), ("scenarios","BIGINT","distinct scenarios"), ("crit_pass","BIGINT","critical/review scenarios passed"), ("crit_fail","BIGINT","critical/review scenarios failed"), ("scaffold_fail","BIGINT","scaffolding failures (discounted)"), ("excluded_fail","BIGINT","excluded failures (discounted)"), ("verification_run","BOOLEAN","reached a conclusive critical/review scenario"), ("crit_clean","BOOLEAN","no critical/review failure AND >=1 pass = critical-scenarios-clean"), ("test_clean","BOOLEAN","no failure of any class"), ("disposition","STRING","clean | failing | inconclusive_setup_abort | inconclusive_trigger_fail"), ("computed_at","TIMESTAMP","when the verdict was computed")],
  "feeds": "the HUM Automation page: KPIs, clean-rate by lab, readiness, trend"},
 {"group": "Lab power telemetry (per-lab, every 5 min)", "name": "lab_power_poll", "grain": "one row per lab per 5-min VeriStand poll",
  "load": "append", "ts_col": "poll_ts",
  "desc": "Live HV-power poll from each lab's sim PC - all 4 pack voltages. Watch deployed: when false, voltages/vs_ts are a stale last-known reading, not live.",
  "cols": [("poll_ts", "TIMESTAMP", "poll time, UTC (PK)"), ("lab", "STRING", "scitl1/scitl2/critl/itl1 (PK)"), ("state", "STRING", "on | off | unreachable | no-veristand | unknown"), ("powered", "BOOLEAN", "HV present (max_v > 25V)"), ("v1", "DOUBLE", "battery pack 1 voltage (V)"), ("v2", "DOUBLE", "battery pack 2 voltage (V)"), ("v3", "DOUBLE", "battery pack 3 voltage (V)"), ("v4", "DOUBLE", "battery pack 4 voltage (V)"), ("max_v", "DOUBLE", "max of the 4 packs"), ("switch", "BOOLEAN", "batterySwitch_state"), ("deployed", "BOOLEAN", "VeriStand model deployed? false => stale"), ("vs_ts", "TIMESTAMP", "VeriStand's own data timestamp"), ("error", "STRING", "null on success, else why")],
  "feeds": "new: HV-exposure history, per-lab powered-uptime"},
 {"group": "Battery verifications (pre-existing, per-lab daily sync)", "name": "power_supply_verifications", "grain": "one row per battery-voltage verification event",
  "load": "append (daily, dedup by Timestamp)", "ts_col": None,
  "desc": "Test-time battery-voltage verification events, logged by run_itl.py (manual) and itl_launcher (automated), synced daily from each SIM PC's verify_battery_voltages.csv. PRE-EXISTING (created May 2026).",
  "cols": [("Lab", "STRING", "lab tag (dedup key with Timestamp)"), ("Timestamp", "STRING", "when the verification was logged"), ("Summary", "STRING", "verification summary / outcome"), ("Source", "STRING", "Manual Testing | Automated Testing"), ("Battery1_CommandedVoltage", "STRING", "pack 1 commanded V"), ("Battery1_FeedbackVoltage", "STRING", "pack 1 feedback V"), ("Battery1_Responded", "STRING", "pack 1 responded?"), ("Battery2_CommandedVoltage", "STRING", "pack 2 commanded V"), ("Battery2_FeedbackVoltage", "STRING", "pack 2 feedback V"), ("Battery2_Responded", "STRING", "pack 2 responded?"), ("Battery3_CommandedVoltage", "STRING", "pack 3 commanded V"), ("Battery3_FeedbackVoltage", "STRING", "pack 3 feedback V"), ("Battery3_Responded", "STRING", "pack 3 responded?"), ("Battery4_CommandedVoltage", "STRING", "pack 4 commanded V"), ("Battery4_FeedbackVoltage", "STRING", "pack 4 feedback V"), ("Battery4_Responded", "STRING", "pack 4 responded?")],
  "feeds": "existing fleet battery-verification record"},
 {"group": "Battery verifications (pre-existing, per-lab daily sync)", "name": "power_supply_responses", "grain": "one row per battery command/response record",
  "load": "append (daily, dedup by Timestamp)", "ts_col": None,
  "desc": "Companion to power_supply_verifications - per-lab battery command/response records (same 4-pack shape, no Source column). PRE-EXISTING (created May 2026).",
  "cols": [("Lab", "STRING", "lab tag"), ("Timestamp", "STRING", "when logged"), ("Summary", "STRING", "summary / outcome"), ("Battery1_CommandedVoltage", "STRING", "pack 1 commanded V"), ("Battery1_FeedbackVoltage", "STRING", "pack 1 feedback V"), ("Battery1_Responded", "STRING", "pack 1 responded?"), ("Battery2_CommandedVoltage", "STRING", "pack 2 commanded V"), ("Battery2_FeedbackVoltage", "STRING", "pack 2 feedback V"), ("Battery2_Responded", "STRING", "pack 2 responded?"), ("Battery3_CommandedVoltage", "STRING", "pack 3 commanded V"), ("Battery3_FeedbackVoltage", "STRING", "pack 3 feedback V"), ("Battery3_Responded", "STRING", "pack 3 responded?"), ("Battery4_CommandedVoltage", "STRING", "pack 4 commanded V"), ("Battery4_FeedbackVoltage", "STRING", "pack 4 feedback V"), ("Battery4_Responded", "STRING", "pack 4 responded?")],
  "feeds": "existing fleet battery-response record"},
]


def main():
    db = w.Databricks()
    out = {"host": HOST, "catalog": CAT, "schema": SCH,
           "generated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "tables": []}
    for t in TABLES:
        fq = "%s.%s.%s" % (CAT, SCH, t["name"])
        rows, latest = None, None
        try:
            rows = int(db.run("SELECT COUNT(*) FROM %s" % fq)[0][0])
            if t.get("ts_col"):
                r = db.run("SELECT MAX(%s) FROM %s" % (t["ts_col"], fq))
                latest = r[0][0] if r and r[0] else None
        except Exception as e:
            out.setdefault("errors", []).append("%s: %s" % (t["name"], str(e)[:120]))
        out["tables"].append({
            "name": t["name"], "group": t["group"], "grain": t["grain"], "load": t["load"],
            "desc": t["desc"], "feeds": t["feeds"], "rows": rows, "latest": latest,
            "explore": "https://%s/explore/data/%s/%s/%s" % (HOST, CAT, SCH, t["name"]),
            "cols": [{"name": c[0], "type": c[1], "desc": c[2]} for c in t["cols"]],
        })
    tmp = OUT + ".tmp"
    json.dump(out, open(tmp, "w"), indent=1)
    os.replace(tmp, OUT)
    print("wrote %s (%d tables)" % (OUT, len(out["tables"])))


if __name__ == "__main__":
    main()
