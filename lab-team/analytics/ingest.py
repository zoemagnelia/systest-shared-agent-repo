#!/usr/bin/env python3

"""ingest.py — multi-lab CI history ingestion (local sqlite, no Databricks).

Rewrite of ../reference/automation-analysis/analyze.py's classify/normalize_signature
/sync_failure_modes/junit-parsing logic, adapted to how scitl2 nightly builds actually
look today (confirmed against live TeamCity data, Phase 0 spike). Multi-lab (nx4t): one pass per lab that has a dedicated
sim agent (lab_attribution.AGENT_LAB: scitl2, scitl1, critl; itl1/mcl have none -> deferred), all into the same tables
with one shared FM-NNN catalogue; nightly_results.lab says which lab a row came from. Every row also gets an occurrence
class (classify_occurrences.py) at the end of the run.

  1. Artifact downloads 302-redirect to a presigned S3 URL. teamcity.py's get_bytes
     follows the redirect and drops the auth header on the S3 hop.
  2. itl_launcher/debug.log is the real (underscore) log; itl-launcher/ (dash) is an
     empty decoy directory. DEBUG_COMPONENTS below uses the underscore form.
  3. Each build now fans out into run_NNN/ subdirectories (own debug.log,
     failed_bits.json, flight_log.json, run_metadata.json) inside
     scripted_flight_logs/flight_script_debug.zip, and junit_results.zip has one
     <testsuite name="sim-automation.run_NNN"> per run -- so one TeamCity build
     yields MULTIPLE nightly_results rows (one per run), not one. failed_bits.json /
     flight_log.json are tens of MB each and, in every real failure observed so far,
     the JUnit testcase message already carries a clean, structured root cause,
     so they're only consulted as a last-resort fallback (never as the hot path).
  4. Builds that die before test execution (e.g. in lab_configuration) have NO
     junit_results artifact at all. That's treated as a whole-build "SETUP-ABORT"
     row instead of being ignored.

Since one nightly_results row is now a (build, run) pair instead of one row per
build, build_id (the sqlite PRIMARY KEY) is a synthetic key: real_build_id * 100 +
run_no (run_no 0 for the whole-build SETUP-ABORT case). build_url always points at
the real TeamCity build page, so grid cells still link correctly.

Usage:
    python ingest.py                      # since MIN_RUN_DATE, up to 500 builds
    python ingest.py --since 2026-09-20   # override the start date
    python ingest.py --limit 20           # cap builds pulled (fast smoke test)
"""
import argparse
import datetime
import json
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from teamcity import TeamCity  # noqa: E402
from lab_attribution import AGENT_LAB, lab_of  # noqa: E402

LAB_AGENT = {l: a for a, l in AGENT_LAB.items()}      # lab -> sim agent (scitl2: itl-sim03, scitl1: itl-sim05, critl: critl-sim01)
DEFAULT_LABS = ("scitl2", "scitl1", "critl")

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "results.db")

# First full day of the POC's chosen backfill window (~last 2 weeks of scitl2
# history as of 2026-09-22); never pull earlier than this even with --since.
MIN_RUN_DATE = "2026-09-08"

JUNIT_ARTIFACT = "junit_results/junit_results.zip"
DEBUG_ARTIFACT = "scripted_flight_logs/flight_script_debug.zip"

# flat debug.log component files, in priority order for root-cause extraction
# when a run has no per-run debug.log to fall back to (or for whole-build
# SETUP-ABORT rows, which have no run_NNN/ at all).
DEBUG_COMPONENTS = (
    "joby-maestro/debug.log",
    "itl_launcher/debug.log",              # underscore -- NOT itl-launcher/ (decoy)
    "itl-maintenance-host-client/debug.log",
)

BUILD_FIELDS = (
    "build(id,number,status,state,startDate,finishDate,webUrl,buildTypeId,"
    "statusText,buildType(name))"
)

_NIGHTLY_DDL = """
    CREATE TABLE IF NOT EXISTS nightly_results (
        build_id          INTEGER PRIMARY KEY,
        run_date          TEXT,
        lab               TEXT,
        scenario          TEXT,
        test_id           TEXT,
        build_type_id     TEXT,
        build_number      TEXT,
        build_status      TEXT,
        build_state       TEXT,
        category          TEXT,
        root_cause        TEXT,
        root_cause_source TEXT,
        signature         TEXT,
        failing_tests     TEXT,
        tests_total       INTEGER,
        tests_failed      INTEGER,
        tests_skipped     INTEGER,
        build_url         TEXT,
        analyzed_at       TEXT,
        fm_id             TEXT,
        duration_sec      INTEGER,
        start_epoch       INTEGER,
        finish_epoch      INTEGER
    )
"""
_FAILURE_MODES_DDL = """
    CREATE TABLE IF NOT EXISTS failure_modes (
        fm_id        TEXT PRIMARY KEY,
        signature    TEXT UNIQUE,
        category     TEXT,
        label        TEXT,
        first_seen   TEXT,
        created_at   TEXT
    )
"""

_RUN_DIR_RE = re.compile(r"^run_(\d+)/")
_RUN_SUFFIX_RE = re.compile(r"run_(\d+)$")


# ---------- ported from analyze.py (unchanged logic) ----------

def _parse_tc_dt(s):
    try:
        return datetime.datetime.strptime(s, "%Y%m%dT%H%M%S%z")
    except (ValueError, TypeError):
        return None


def _epoch(s):
    dt = _parse_tc_dt(s)
    return int(dt.timestamp()) if dt else None


def duration_sec(build):
    start = _parse_tc_dt(build.get("startDate"))
    finish = _parse_tc_dt(build.get("finishDate"))
    if start and finish:
        return int((finish - start).total_seconds())
    return None


def _as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def normalize_signature(category, text):
    s = (text or "").strip().split("\n", 1)[0]
    s = re.sub(r"'[^']*'|\"[^\"]*\"", "''", s)
    s = re.sub(r"\[[^\]]*\]", "[]", s)
    s = re.sub(r"\{[^}]*\}", "{}", s)
    s = re.sub(r"\([^)]*\)", "()", s)
    s = re.sub(r"/\S+", "", s)
    # veth interface names, e.g. "v81a_net-srl0" / "ve9b_net-srl1" (unquoted,
    # unbracketed -- not caught by any rule above) -- confirmed varying across
    # occurrences of the same NetworkNodeCreationFailedException (lab-team#7tgf)
    s = re.sub(r"\b\w+_net-srl\d\b", "<veth>", s)
    s = re.sub(r"\b\d+(\.\d+)?\b", "#", s)
    s = re.sub(r"\s+", " ", s).strip().lower()[:160]
    return f"{category}:{s}"


def first_line(msg):
    return (msg or "").strip().split("\n", 1)[0]


def detect_nested_cause(failing):
    blob = "\n".join(f"{f.get('message','')}\n{f.get('trace','')}" for f in failing)
    if "FileNotFoundError" in blob and ".avro" in blob:
        m = re.search(r"([\w.\-]+\.avro)", blob)
        fname = m.group(1) if m else "?"
        return f"FileNotFoundError: missing data_collection avro recording ({fname})"
    return None


def short_label(signature):
    msg = signature.split(":", 1)[1].strip() if ":" in signature else signature
    m = re.match(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)\s*:", msg)
    if m:
        return m.group(1).split(".")[-1]
    return msg[:60].strip()


# ---------- adapted for the run_NNN structure ----------

def parse_junit_suites(zf):
    """One entry per <testsuite> (== one run_NNN), each with its own counts +
    failing testcases -- adapted from analyze.py's parse_junit, which assumed
    a single suite per build."""
    name = next((n for n in zf.namelist() if n.endswith("aggregate.json")), None)
    if not name:
        return []
    data = json.loads(zf.read(name).decode(errors="replace"))
    suites = _as_list(data.get("testsuites", {}).get("testsuite"))
    out = []
    for suite in suites:
        counts = {"tests": 0, "failures": 0, "skipped": 0, "errors": 0}
        for k in counts:
            counts[k] += int(suite.get(k, 0) or 0)
        failing = []
        for tc in _as_list(suite.get("testcase")):
            fail = tc.get("failure") or tc.get("error")
            if fail:
                if isinstance(fail, dict):
                    msg = fail.get("message") or ""
                    trace = fail.get("#text") or ""
                else:
                    msg, trace = str(fail), str(fail)
                failing.append({"name": tc.get("name", "?"), "message": msg, "trace": trace})
        out.append({"name": suite.get("name", ""), "counts": counts, "failing": failing})
    return out


def run_no_of_suite(suite_name):
    m = _RUN_SUFFIX_RE.search(suite_name or "")
    return int(m.group(1)) if m else None


def run_dirs_in_zip(zf):
    """Run numbers that actually have a run_NNN/ directory in the debug zip."""
    return sorted({int(m.group(1)) for n in zf.namelist() for m in [_RUN_DIR_RE.match(n)]
                   if m})


def extract_error_from_text(txt):
    for line in txt.splitlines():
        if line.startswith("ERROR") or "Unhandled exception" in line:
            m = re.search(r"Unhandled exception:\s*(.*)", line)
            if m:
                return m.group(1).strip()
            return re.sub(r"^ERROR\s+\S+\s+\S+:\d+\s+", "", line).strip()
    return None


def extract_debug_error(zf, components):
    """First ERROR / unhandled-exception line found across *components*, in
    order. *components* is either the 3 flat top-level logs or a single
    run_NNN/debug.log path -- same helper, different candidate list."""
    for comp in components:
        try:
            txt = zf.read(comp).decode(errors="replace")
        except KeyError:
            continue
        err = extract_error_from_text(txt)
        if err:
            return comp, err
    return None, None


def scenario_of_run(zf_debug, run_no, fallback_name):
    if zf_debug is not None:
        try:
            meta = json.loads(zf_debug.read(f"run_{run_no:03d}/run_metadata.json")
                               .decode(errors="replace"))
            base = (meta.get("feature_file") or "").rsplit("/", 1)[-1]
            if base.endswith(".feature"):
                base = base[:-len(".feature")]
            if base:
                return base
        except (KeyError, json.JSONDecodeError):
            pass
    return fallback_name


def bit_failure_fallback(zf_debug, run_no):
    """Last-resort root cause when a run has no JUnit failure AND no debug-log
    ERROR line: skim failed_bits.json's small 'summary' block only (the file
    itself is tens of MB; never load 'failed_cbits' for this)."""
    if zf_debug is None:
        return None
    try:
        raw = zf_debug.read(f"run_{run_no:03d}/failed_bits.json").decode(errors="replace")
    except KeyError:
        return None
    m = re.search(r'"failed_cbits"\s*:\s*\[\s*\{', raw)
    if not m:
        return None
    m2 = re.search(r'"test_name"\s*:\s*"([^"]+)"', raw[m.start():m.start() + 2000])
    return f"BIT nominal-check failure: {m2.group(1)}" if m2 else "BIT nominal-check failure"


def classify_run(run_no, suite, zf_debug):
    res = {"category": "UNKNOWN", "root_cause": "", "root_cause_source": "",
           "tests_total": None, "tests_failed": None, "tests_skipped": None,
           "failing_tests": ""}

    if suite is not None:
        counts, failing = suite["counts"], suite["failing"]
        res.update(tests_total=counts["tests"],
                    tests_failed=counts["failures"] + counts["errors"],
                    tests_skipped=counts["skipped"])
        if failing:
            res["category"] = "TEST_FAILURE"
            res["failing_tests"] = ", ".join(f["name"] for f in failing)
            nested = detect_nested_cause(failing)
            res["root_cause"] = nested or first_line(failing[0]["message"])
            res["root_cause_source"] = "junit"
        else:
            res["category"] = "PASS"
        return res

    # run_NNN/ exists in the debug zip but JUnit recorded no matching testsuite.
    comp, err = None, None
    if zf_debug is not None:
        comp, err = extract_debug_error(zf_debug, [f"run_{run_no:03d}/debug.log"])
        if not err:
            comp, err = extract_debug_error(zf_debug, DEBUG_COMPONENTS)
        if not err:
            bit_err = bit_failure_fallback(zf_debug, run_no)
            if bit_err:
                comp, err = f"run_{run_no:03d}/failed_bits.json", bit_err
    if err:
        res["category"] = "INFRA_SETUP"
        res["root_cause"] = first_line(err)
        res["root_cause_source"] = comp
    else:
        res["category"] = "ERROR"
        res["root_cause"] = (f"RUN-INCOMPLETE: run_{run_no:03d} produced no JUnit "
                              f"testsuite and no error found in its debug logs")
    return res


def classify_setup_abort(build, zf_debug):
    """Whole-build row for a build with no junit_results artifact at all."""
    comp, err = (None, None)
    if zf_debug is not None:
        comp, err = extract_debug_error(zf_debug, DEBUG_COMPONENTS)
    if err:
        return {"category": "INFRA_SETUP", "root_cause": first_line(err),
                "root_cause_source": comp, "tests_total": None, "tests_failed": None,
                "tests_skipped": None, "failing_tests": ""}
    status_text = (build.get("statusText") or "").strip()
    cause = "SETUP-ABORT: no junit_results artifact (build aborted before test execution)"
    if status_text:
        cause += f" -- {status_text}"
    return {"category": "INFRA_SETUP", "root_cause": cause, "root_cause_source": "",
            "tests_total": None, "tests_failed": None, "tests_skipped": None,
            "failing_tests": ""}


# ---------- build-log tool-crash detection (libcmessage_decoder SIGSEGV) ----------

TOOL_CRASH_CAUSE = "cmessage-decoder SIGSEGV (uiSerialize*MessageToStruct)"
_RUN_PREFIX_RE = re.compile(r"\[run_(\d+)\s*-\s*(s4sysv_\d+[a-z0-9_]*)")
_DECODER_FRAME_RE = re.compile(r"libcmessage_decoder[^(]*\(([^)+]*uiSerialize\w*MessageToStruct\w*)")
_FRAME_LOOKAHEAD = 80


def detect_decoder_crashes(log_text):
    """{run_no: {"scenario", "function"}} for each run whose log has 'Caught signal 11' + a decoder uiSerialize*MessageToStruct frame."""
    lines = (log_text or "").splitlines()
    out, current = {}, (None, None)
    for i, line in enumerate(lines):
        m = _RUN_PREFIX_RE.search(line)
        if m:
            current = (int(m.group(1)), m.group(2))
        if "Caught signal 11" not in line or current[0] is None:
            continue
        for tail in lines[i:i + _FRAME_LOOKAHEAD]:
            f = _DECODER_FRAME_RE.search(tail)
            if f:
                out.setdefault(current[0], {"scenario": current[1], "function": f.group(1)})
                break
    return out


def decoder_crashes_for_build(tc, conn, build):
    """Cached per build_id; only FAILURE builds download the log. Never raises (the ingest must not die on a log fetch)."""
    if build.get("status") != "FAILURE":
        return {}
    bid = build["id"]
    if conn is not None:
        row = conn.execute("SELECT crashes FROM build_log_scan WHERE build_id = ?", (bid,)).fetchone()
        if row:
            return {int(k): v for k, v in json.loads(row[0]).items()}
    try:
        text = tc.get_bytes(f"/downloadBuildLog.html?buildId={bid}").decode("utf-8", "replace")
    except Exception as e:
        print(f"  WARN build {bid}: build log fetch failed ({type(e).__name__}); not cached, will retry")
        return {}
    crashes = detect_decoder_crashes(text)
    if conn is not None:
        conn.execute("INSERT OR REPLACE INTO build_log_scan (build_id, scanned_at, crashes) VALUES (?, ?, ?)",
                     (bid, datetime.datetime.now().isoformat(timespec="seconds"), json.dumps(crashes)))
    return crashes


def apply_tool_crash(result, crash):
    """A decoder SIGSEGV aborts the run: re-class a failing run as TOOL_CRASH (a PASS is left alone)."""
    if not crash or result["category"] == "PASS":
        return result
    return dict(result, category="TOOL_CRASH", root_cause=TOOL_CRASH_CAUSE,
                root_cause_source=f"buildlog:{crash['function']}")


def build_row(build, run_no, scenario, result, analyzed_at, lab):
    ymd = (build.get("startDate") or "")[:8]
    run_date = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}" if len(ymd) == 8 else ""
    test_id = "build" if run_no == 0 else f"run_{run_no:03d}"
    number = build.get("number") or ""
    return {
        "build_id": build["id"] * 100 + run_no,
        "run_date": run_date,
        "lab": lab,
        "scenario": scenario,
        "test_id": test_id,
        "build_type_id": build.get("buildTypeId"),
        "build_number": f"{number}.{test_id}" if run_no else number,
        "build_status": build.get("status"),
        "build_state": build.get("state"),
        "category": result["category"],
        "root_cause": result["root_cause"],
        "root_cause_source": result["root_cause_source"],
        "signature": normalize_signature(result["category"], result["root_cause"]),
        "failing_tests": result["failing_tests"],
        "tests_total": result["tests_total"],
        "tests_failed": result["tests_failed"],
        "tests_skipped": result["tests_skipped"],
        "build_url": build.get("webUrl", ""),
        "analyzed_at": analyzed_at,
        "duration_sec": duration_sec(build),
        "start_epoch": _epoch(build.get("startDate")),
        "finish_epoch": _epoch(build.get("finishDate")),
    }


def rows_for_build(tc, build, lab, conn=None):
    bid = build["id"]
    children = {f.get("name") for f in tc.artifact_children(bid)}
    fallback_name = (build.get("buildType") or {}).get("name") or build.get("buildTypeId", "")
    analyzed_at = datetime.datetime.now().isoformat(timespec="seconds")

    def try_zip(path):
        try:
            return tc.artifact_zip(bid, path)
        except Exception:
            return None

    if "junit_results" not in children:
        zf_debug = try_zip(DEBUG_ARTIFACT)
        result = classify_setup_abort(build, zf_debug)
        return [build_row(build, 0, fallback_name, result, analyzed_at, lab)]

    zf_junit = try_zip(JUNIT_ARTIFACT)
    zf_debug = try_zip(DEBUG_ARTIFACT)
    suites = parse_junit_suites(zf_junit) if zf_junit else []
    suite_by_run = {run_no_of_suite(s["name"]): s for s in suites if run_no_of_suite(s["name"])}

    run_nos = set(suite_by_run)
    if zf_debug is not None:
        run_nos |= set(run_dirs_in_zip(zf_debug))
    if not run_nos:
        run_nos = {1}  # junit present but unparseable/empty -- still record one row

    crashes = decoder_crashes_for_build(tc, conn, build)
    rows = []
    for run_no in sorted(run_nos):
        suite = suite_by_run.get(run_no)
        result = apply_tool_crash(classify_run(run_no, suite, zf_debug), crashes.get(run_no))
        scenario = scenario_of_run(zf_debug, run_no, fallback_name)
        rows.append(build_row(build, run_no, scenario, result, analyzed_at, lab))
    return rows


# ---------- sqlite ----------

def init_db(conn):
    conn.execute(_NIGHTLY_DDL)
    conn.execute(_FAILURE_MODES_DDL)
    conn.execute("CREATE TABLE IF NOT EXISTS build_log_scan (build_id INTEGER PRIMARY KEY, scanned_at TEXT, crashes TEXT)")
    if "occ_class" not in {r[1] for r in conn.execute("PRAGMA table_info(nightly_results)")}:
        conn.execute("ALTER TABLE nightly_results ADD COLUMN occ_class TEXT")     # see classify_occurrences.py


def upsert_row(conn, row):
    cols = list(row.keys())
    placeholders = ", ".join("?" * len(cols))
    conn.execute(
        f"INSERT OR REPLACE INTO nightly_results ({', '.join(cols)}) VALUES ({placeholders})",
        [row[c] for c in cols],
    )


def sync_failure_modes(conn, rows, analyzed_at):
    """sqlite port of analyze.py's sync_failure_modes: assign FM-NNN to any new
    signature in *rows*, stamp fm_id, never touch existing ids."""
    failing_rows = [r for r in rows if r["category"] != "PASS"]
    if not failing_rows:
        return 0, {}

    existing = conn.execute("SELECT fm_id, signature, label FROM failure_modes").fetchall()
    fm_by_signature = {sig: fm for fm, sig, _label in existing}
    label_by_fm = {fm: label for fm, _sig, label in existing}
    next_n = 1 + max([int(fm.split("-")[1]) for fm, _, _ in existing], default=0)

    first_row_of = {}
    for r in failing_rows:
        sig = r["signature"]
        if sig not in fm_by_signature and sig not in first_row_of:
            first_row_of[sig] = r

    new_count = 0
    for sig, r in sorted(first_row_of.items(), key=lambda kv: (kv[1]["run_date"], kv[0])):
        fm_id = f"FM-{next_n:03d}"
        next_n += 1
        label = short_label(sig)
        conn.execute(
            "INSERT INTO failure_modes (fm_id, signature, category, label, first_seen, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (fm_id, sig, r["category"], label, r["run_date"], analyzed_at),
        )
        fm_by_signature[sig] = fm_id
        label_by_fm[fm_id] = label
        new_count += 1

    for r in failing_rows:
        fm_id = fm_by_signature[r["signature"]]
        r["fm_id"] = fm_id
        conn.execute("UPDATE nightly_results SET fm_id = ? WHERE build_id = ?",
                     (fm_id, r["build_id"]))

    return new_count, label_by_fm


# ---------- main ----------

def ingest_lab(tc, conn, lab, since, limit, analyzed_at):
    agent = LAB_AGENT[lab]
    data = tc.get_json(
        f"/app/rest/builds?locator=agent:(name:{agent}),state:finished,"
        f"sinceDate:{since.replace('-', '') + 'T000000%2B0000'},count:{limit}&fields={BUILD_FIELDS}"
    )
    builds = data.get("build", [])
    print(f"{lab}: {len(builds)} finished builds since {since} (agent {agent})")
    rows_all, mismatch = [], 0
    for i, build in enumerate(builds, 1):
        if lab_of(build.get("buildTypeId")) not in (None, lab):
            mismatch += 1       # agent says one lab, buildTypeId token says another: keep the agent's, but say so
        rows = rows_for_build(tc, build, lab, conn)
        for row in rows:
            upsert_row(conn, row)
        rows_all.extend(rows)
        cats = ", ".join(f"{r['test_id']}={r['category']}" for r in rows)
        print(f"  [{lab} {i}/{len(builds)}] build {build['id']} ({build.get('status')}): {cats}")
    conn.commit()
    if mismatch:
        print(f"  NOTE {lab}: {mismatch} build(s) whose buildTypeId names a different lab than agent {agent}")
    return rows_all


def main():
    parser = argparse.ArgumentParser(description="Ingest nightly builds (all labs with a sim agent) into results.db.")
    parser.add_argument("--since", metavar="YYYY-MM-DD", default=MIN_RUN_DATE,
                         help=f"pull builds finished on/after this date (default {MIN_RUN_DATE})")
    parser.add_argument("--limit", type=int, default=500,
                         help="max finished builds to pull PER LAB (default 500)")
    parser.add_argument("--labs", default=",".join(DEFAULT_LABS),
                         help="comma-separated labs to ingest (default %s)" % ",".join(DEFAULT_LABS))
    args = parser.parse_args()
    labs = [l.strip() for l in args.labs.split(",") if l.strip()]
    bad = [l for l in labs if l not in LAB_AGENT]
    if bad:
        parser.error(f"no sim agent for lab(s) {bad}; known: {sorted(LAB_AGENT)}")

    since = args.since if args.since >= MIN_RUN_DATE else MIN_RUN_DATE
    analyzed_at = datetime.datetime.now().isoformat(timespec="seconds")

    tc = TeamCity()
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    all_rows, n_builds = [], 0
    for lab in labs:
        rows = ingest_lab(tc, conn, lab, since, args.limit, analyzed_at)
        n_builds += len({r["build_id"] // 100 for r in rows})
        all_rows.extend(rows)

    new_fms, fm_labels = sync_failure_modes(conn, all_rows, analyzed_at)
    conn.commit()
    try:
        import classify_occurrences
        classify_occurrences.classify_all(conn, classify_occurrences.class_map())
        conn.commit()
    except Exception as e:      # the store/classifier being unavailable must never lose the ingest
        print(f"WARN: occurrence classification skipped: {e}")
    conn.close()

    print("\n" + "=" * 70)
    print(f"Ingested {len(all_rows)} rows from {n_builds} builds ({', '.join(labs)}) into {DB_PATH}")
    by_cat = {}
    for r in all_rows:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
    print("By outcome:", ", ".join(f"{k}={v}" for k, v in sorted(by_cat.items())))
    if new_fms:
        print(f"Assigned {new_fms} new failure-mode id(s).")
    by_fm = {}
    for r in all_rows:
        if r["category"] == "PASS" or not r.get("fm_id"):
            continue
        entry = by_fm.setdefault(r["fm_id"], {"n": 0, "runs": []})
        entry["n"] += 1
        entry["runs"].append(f"{r['run_date']} {r['test_id']}")
    for fm_id, entry in sorted(by_fm.items(), key=lambda kv: -kv[1]["n"]):
        print(f"  {fm_id}  ({entry['n']}x)  {fm_labels.get(fm_id, '?')}")


if __name__ == "__main__":
    main()
