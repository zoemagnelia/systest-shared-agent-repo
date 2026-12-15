#!/usr/bin/env python3
"""s4sysv_build_verdicts.py - materialise the dashboard's per-run verdicts into Databricks main.system_test.s4sysv_build_verdicts.

One row per (build_id, test_id): a RUN = one test (.feature / Polarion id) in one build, the same unit as the dashboard's
critical_runs / critical_clean_runs / test_clean_runs. The verdict rule is NOT re-implemented: it comes from
s4sysv-metrics.run_verdicts() (shared with last_night) + s4sysv_classify.build_clean / is_trigger / is_critical_test.
A build with no attempted result rows (setup abort) gets one row with test_id NULL. v5 is excluded via s4sysv_scope.

  ./s4sysv_build_verdicts.py                # DRY RUN (default): DDL + counts + sample + reconciliation, ZERO network calls
  ./s4sysv_build_verdicts.py --execute      # CREATE TABLE IF NOT EXISTS, then full reload via staging + INSERT OVERWRITE
  options: --days N (default 30, 0 = whole store)  --store PATH  --sample N  --show-batches
Env (execute only): DATABRICKS_HOST / DATABRICKS_TOKEN / DATABRICKS_WAREHOUSE_ID / DATABRICKS_CATALOG / DATABRICKS_SCHEMA.
Schedule hook (NOT enabled): after the databricks sync line in s4sysv-pipeline.sh:  /usr/bin/python3 s4sysv_build_verdicts.py --execute >> "$L" 2>&1
"""
import argparse
import datetime
import importlib.util
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import s4sysv_classify as CLS  # noqa: E402
import s4sysv_databricks_sync as DS  # noqa: E402  (literal escaping, Databricks client, staging-reload pattern)

TABLE = "s4sysv_build_verdicts"
COLS = [
    ("build_id", "BIGINT"), ("lab", "STRING"), ("test_id", "STRING"), ("ts", "TIMESTAMP"), ("source", "STRING"),
    ("build_tag", "STRING"), ("usid", "STRING"), ("preset", "STRING"), ("status", "STRING"), ("feature", "STRING"),
    ("subsystem", "STRING"), ("facet", "STRING"), ("speed", "STRING"),
    ("scenario_runs", "BIGINT"), ("scenarios", "BIGINT"), ("crit_pass", "BIGINT"), ("crit_fail", "BIGINT"),
    ("scaffold_fail", "BIGINT"), ("excluded_fail", "BIGINT"),
    ("verification_run", "BOOLEAN"), ("crit_clean", "BOOLEAN"), ("test_clean", "BOOLEAN"), ("disposition", "STRING"),
    ("computed_at", "TIMESTAMP"),
]
NAMES = [c for c, _ in COLS]
DISPOSITIONS = ("clean", "failing", "inconclusive_setup_abort", "inconclusive_trigger_fail")


def load_metrics():
    sp = importlib.util.spec_from_file_location("s4sysv_metrics", os.path.join(HERE, "s4sysv-metrics.py"))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def disposition(trig, verification_run, crit_clean):
    if trig:
        return "inconclusive_trigger_fail"
    if not verification_run:
        return "inconclusive_setup_abort"
    return "clean" if crit_clean else "failing"


def compute_rows(db, M, now, days=30, cmap=None):
    """Verdict rows (dicts keyed by NAMES) for every kept build in the window. M = the loaded s4sysv-metrics module."""
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    if now.tzinfo is not None:
        now = now.astimezone(datetime.timezone.utc)  # label the window in true UTC regardless of caller tz
    u0 = None if not days else (now - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    runs, tfb = M.run_verdicts(db, cmap, u0, None)
    binfo = {r[0]: r[1:] for r in db.execute(
        "SELECT build_id, ts, lab, source, build_tag, usid, preset, status FROM builds WHERE " + M.KEEP)}
    computed = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, seen = [], set()
    for (sid, bid), r in sorted(runs.items(), key=lambda kv: (kv[1]["ts"], kv[0][1], kv[0][0])):
        b = binfo.get(bid, (None,) * 7)
        seen.add(bid)
        trig = bid in tfb
        vrun = (not trig) and r["f"] + r["ok"] > 0     # critical/review scenario ran in a conclusive build
        clean = bool(vrun and CLS.build_clean(r["f"], r["ok"]))
        rows.append(dict(build_id=bid, lab=r["lab"], test_id=sid, ts=r["ts"], source=b[2], build_tag=b[3], usid=b[4], preset=b[5],
                         status=b[6], feature=r["feature"], subsystem=r["cell"], facet=r["facet"], speed=r["speed"],
                         scenario_runs=r["rows"], scenarios=len(r["names"]), crit_pass=r["ok"], crit_fail=r["f"],
                         scaffold_fail=r["scaf_f"], excluded_fail=r["excl_f"], verification_run=vrun, crit_clean=clean,
                         test_clean=bool(vrun and not r["runfail"]), disposition=disposition(trig, vrun, clean), computed_at=computed))
    for bid, (ts, lab, source, tag, usid, preset, status) in sorted(binfo.items(), key=lambda kv: (kv[1][0] or "", kv[0])):
        if bid in seen or (u0 and (ts or "") < u0):
            continue      # setup abort: kept build with no attempted result rows
        rows.append(dict(build_id=bid, lab=lab, test_id=None, ts=ts, source=source, build_tag=tag, usid=usid, preset=preset,
                         status=status, feature=None, subsystem=None, facet=None, speed=None, scenario_runs=0, scenarios=0,
                         crit_pass=0, crit_fail=0, scaffold_fail=0, excluded_fail=0, verification_run=False, crit_clean=False,
                         test_clean=False, disposition="inconclusive_setup_abort", computed_at=computed))
    return rows


def build_level(rows):
    """{build_id: (ts, critical_clean)} by the build_health rule: clean = not trigger-failed and build_clean(sum fail, sum ok)."""
    agg = {}
    for r in rows:
        if r["test_id"] is None:
            continue
        a = agg.setdefault(r["build_id"], [r["ts"], 0, 0, r["disposition"] == "inconclusive_trigger_fail"])
        a[1] += r["crit_fail"]
        a[2] += r["crit_pass"]
    return {b: (a[0], (not a[3]) and CLS.build_clean(a[1], a[2])) for b, a in agg.items()}


def reconcile(rows, db, M, now, cmap=None):
    """Writer aggregates vs the dashboard's OWN functions (last_night, build_health) recomputed from the same store.
    Returns (lines, ok). Exact equality is required; any difference is drift."""
    cmap = cmap if cmap is not None else CLS.compute_classes(db, CLS.load_config())["map"]
    ln = M.last_night(db, now=now, cmap=cmap)
    u0, u1 = ln["window"]["start_utc"], ln["window"]["end_utc"]
    win = [r for r in rows if r["ts"] and u0 <= r["ts"] < u1]
    vr, cc, tc = (sum(1 for r in win if r[k]) for k in ("verification_run", "crit_clean", "test_clean"))
    t = ln["totals"]
    ok = (vr, cc, tc) == (t["critical_runs"], t["critical_clean_runs"], t["test_clean_runs"])
    lines = ["last_night window %s .. %s" % (u0, u1),
             "  writer    verification_run=%d crit_clean=%d test_clean=%d  clean-rate=%s" % (vr, cc, tc, _pct(cc, vr)),
             "  dashboard critical_runs=%d critical_clean_runs=%d test_clean_runs=%d  clean-rate=%s  %s" % (
                 t["critical_runs"], t["critical_clean_runs"], t["test_clean_runs"], _pct(t["critical_clean_runs"], t["critical_runs"]),
                 "MATCH" if ok else "DRIFT")]
    bh = M.build_health(db, now=now, cmap=cmap)
    bl = build_level(rows)
    iso = lambda d: d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pt_now = now.astimezone(M.PT)
    for name in ("this_week", "last_week"):
        i = 0 if name == "this_week" else 1
        lo, hi = iso(pt_now - datetime.timedelta(days=7 * (i + 1))), iso(pt_now - datetime.timedelta(days=7 * i))
        sel = [c for ts, c in bl.values() if lo <= ts < hi]
        w = bh[name]
        same = (len(sel), _pct(sum(sel), len(sel))) == (w["builds"], _pct_f(w["critical_clean_rate_pct"]))
        ok = ok and same
        lines.append("build_health %s: writer builds=%d critical_clean=%d rate=%s | dashboard builds=%d rate=%s%%  %s" % (
            name, len(sel), sum(sel), _pct(sum(sel), len(sel)), w["builds"], w["critical_clean_rate_pct"], "MATCH" if same else "DRIFT"))
    return lines, ok


def _pct(a, n):
    return "%.1f%%" % (100.0 * a / n) if n else "n/a"


def _pct_f(v):
    return "n/a" if v is None else "%.1f%%" % v


def to_tuples(rows):
    return [tuple(r[c] for c in NAMES) for r in rows]


def reload_sql(rows, env=None):
    """Statements for a full reload: staging table, chunked inserts, INSERT OVERWRITE swap. (sql, nrows) pairs; DDL first."""
    stage, colsql = TABLE + "_stage", ", ".join("%s %s" % c for c in COLS)
    stmts = [("CREATE TABLE IF NOT EXISTS %s (%s)" % (DS.fq(TABLE, env), colsql), 0),
             ("CREATE OR REPLACE TABLE %s (%s)" % (DS.fq(stage, env), colsql), 0)]
    stmts += [(s, n) for n, s in DS.insert_batches(stage, COLS, to_tuples(rows), env=env)]
    stmts += [("INSERT OVERWRITE %s SELECT * FROM %s" % (DS.fq(TABLE, env), DS.fq(stage, env)), 0),
              ("DROP TABLE IF EXISTS %s" % DS.fq(stage, env), 0)]
    return stmts


def main(argv=None, client=None, now=None, out=print):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--execute", action="store_true", help="write to Databricks (default: dry run, zero network)")
    ap.add_argument("--store", default=os.environ.get("S4SYSV_DB", DS.DEFAULT_STORE))
    ap.add_argument("--days", type=int, default=30, help="window of builds to publish (0 = whole store)")
    ap.add_argument("--sample", type=int, default=5)
    ap.add_argument("--show-batches", action="store_true")
    a = ap.parse_args(argv)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    M = load_metrics()
    db = sqlite3.connect("file:%s?mode=ro" % a.store, uri=True)
    cmap = CLS.compute_classes(db, CLS.load_config())["map"]
    rows = compute_rows(db, M, now, a.days, cmap)
    out("DDL: CREATE TABLE IF NOT EXISTS %s (%s)" % (DS.fq(TABLE), ", ".join("%s %s" % c for c in COLS)))
    if not rows:
        print("ERROR: no verdict rows computed (a full reload would wipe the target); refusing", file=sys.stderr)
        return 2
    by = {d: sum(1 for r in rows if r["disposition"] == d) for d in DISPOSITIONS}
    out("rows=%d builds=%d window=%s  %s" % (len(rows), len({r["build_id"] for r in rows}), "%dd" % a.days if a.days else "all",
                                              "  ".join("%s=%d" % kv for kv in by.items())))
    for r in (rows[-a.sample:] if a.sample else []):
        out("  sample: " + ", ".join("%s=%s" % (c, r[c]) for c in NAMES if c not in ("computed_at",)))
    lines, ok = reconcile(rows, db, M, now, cmap)
    for ln_ in lines:
        out(ln_)
    out("reconciliation: %s" % ("OK (no drift)" if ok else "DRIFT - do not publish"))
    stmts = reload_sql(rows)
    out("full reload: %d statements (%d insert batches of <=%d rows)" % (len(stmts), len(stmts) - 4, DS.CHUNK))
    if not a.execute:
        out("DRY RUN - no network calls made; pass --execute to apply")
        return 0 if ok else 1
    if not ok:
        print("ERROR: reconciliation drift; refusing to write", file=sys.stderr)
        return 1
    c = client or DS.Databricks()
    for i, (sql, n) in enumerate(stmts):
        if a.show_batches and n:
            out("  batch: %d rows" % n)
        c.run(sql)
    out("DONE (executed): %d rows" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
