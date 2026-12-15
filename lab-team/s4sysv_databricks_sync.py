#!/usr/bin/env python3
"""s4sysv_databricks_sync.py - push the S4SYSV store to Databricks main.system_test (human-named tables).

  s4sysv_builds            <- builds        FULL RELOAD (rows are enriched after first ingest, so not immutable)
  s4sysv_results           <- results       append, dedup per build (whole build at once; a partial build is deleted + re-sent;
                                                    --resync-build ID / --resync-all-results re-send after a reattribute)
  s4sysv_scenario_classes  <- test_classes  full reload (staging table, then INSERT OVERWRITE)

Subcommands: ddl | backfill | incremental. backfill and incremental share one idempotent path (backfill = first run against
empty tables). DRY-RUN is the default and makes ZERO network calls; --execute is the only thing that talks to Databricks.
Env: DATABRICKS_HOST / DATABRICKS_TOKEN / DATABRICKS_WAREHOUSE_ID / DATABRICKS_CATALOG / DATABRICKS_SCHEMA (token never printed).
Store: $S4SYSV_DB or ~/lab-team/s4sysv-store.db, opened read-only. Boundary aliases map the CURRENT store column names to the
human vocabulary (scenario_id->test_id, test_name->scenario_name, cls->scenario_class); drop them once the store is renamed.

Schedule hook (NOT enabled): one line at the end of s4sysv-pipeline.sh, after the 08:20/15:00 refresh and before the datasette bounce:
  /usr/bin/python3 s4sysv_databricks_sync.py incremental --execute >> "$L" 2>&1 ; echo "[databricks rc=$?]" >> "$L"
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4sysv_scope  # noqa: E402  (same v5 exclusion as the dashboard pipeline)

CHUNK = 200
DEFAULT_STORE = os.path.join(os.path.expanduser("~"), "lab-team", "s4sysv-store.db")

# (name, delta type); selects use boundary aliases against the current store
BUILDS_COLS = [
    ("build_id", "BIGINT"), ("ts", "TIMESTAMP"), ("lab", "STRING"), ("source", "STRING"), ("config", "STRING"),
    ("branch", "STRING"), ("number", "STRING"), ("status", "STRING"), ("flight_script", "STRING"), ("ntests", "BIGINT"),
    ("ingested_at", "TIMESTAMP"), ("vcs_number", "STRING"), ("maestro_tag", "STRING"), ("preset", "STRING"),
    ("usid", "STRING"), ("build_tag", "STRING"), ("mdc_tag", "STRING"), ("saas_client", "STRING"), ("meta_at", "TIMESTAMP"),
]
RESULTS_COLS = [
    ("build_id", "BIGINT"), ("run_idx", "BIGINT"), ("scenario_name", "STRING"), ("ts", "TIMESTAMP"), ("lab", "STRING"),
    ("source", "STRING"), ("branch", "STRING"), ("test_id", "STRING"), ("variant_key", "STRING"),
    ("feature_basename", "STRING"), ("candidates", "STRING"), ("multi", "BIGINT"), ("subsystem", "STRING"),
    ("facet", "STRING"), ("speed", "BIGINT"), ("status", "STRING"), ("duration_ms", "BIGINT"), ("attr_src", "STRING"),
]
CLASSES_COLS = [("test_id", "STRING"), ("scenario_name", "STRING"), ("scenario_class", "STRING")]

RESULTS_SRC = {"scenario_name": "test_name", "test_id": "scenario_id"}   # human name -> current store column
CLASSES_SRC = {"test_id": "scenario_id", "scenario_name": "test_name", "scenario_class": "cls"}

T_BUILDS, T_RESULTS, T_CLASSES = "s4sysv_builds", "s4sysv_results", "s4sysv_scenario_classes"
_IDENT = re.compile(r"^[A-Za-z0-9_]+$")


def select_sql(cols, src, table, where="1", order=""):
    parts = [("%s AS %s" % (src[n], n)) if n in src else n for n, _ in cols]
    return "SELECT %s FROM %s WHERE %s%s" % (", ".join(parts), table, where, (" ORDER BY " + order) if order else "")


def fq(table, env=None):
    env = os.environ if env is None else env
    cat, sch = env.get("DATABRICKS_CATALOG", "main"), env.get("DATABRICKS_SCHEMA", "system_test")
    for p in (cat, sch, table):
        if not _IDENT.match(p):
            raise ValueError("bad identifier %r" % p)
    return "%s.%s.%s" % (cat, sch, table)


def ddl(table, cols, env=None):
    return "CREATE TABLE IF NOT EXISTS %s (%s)" % (fq(table, env), ", ".join("%s %s" % c for c in cols))


_ESC = {"\\": "\\\\", "'": "\\'", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _esc_char(c):
    if c in _ESC:
        return _ESC[c]
    return "\\u%04x" % ord(c) if ord(c) < 0x20 or ord(c) == 0x7f else c


def literal(value, dtype):
    """Typed SQL literal: None -> NULL (never 'None'/''); strings escape backslash, quote and every control char (Spark rules)."""
    if value is None:
        return "NULL"
    if isinstance(value, (bytes, bytearray)):
        raise TypeError("bytes value for %s column" % dtype)
    if dtype == "BIGINT":
        if isinstance(value, float) and not value.is_integer():
            raise ValueError("non-integral value %r for BIGINT" % value)
        return str(int(value))
    if dtype == "DOUBLE":
        return repr(float(value))
    if dtype == "BOOLEAN":
        return "TRUE" if value else "FALSE"
    if not isinstance(value, (str, int, float)):
        raise TypeError("unsupported %s value for %s column" % (type(value).__name__, dtype))
    s = "".join(_esc_char(c) for c in str(value))
    s.encode("utf-8")   # lone surrogates would corrupt the JSON body; fail loud
    return "TIMESTAMP'%s'" % s if dtype == "TIMESTAMP" else "'%s'" % s


def insert_batches(table, cols, rows, chunk=CHUNK, env=None):
    for i in range(0, len(rows), chunk):
        vals = ", ".join("(%s)" % ", ".join(literal(v, t) for v, (_, t) in zip(r, cols)) for r in rows[i:i + chunk])
        yield len(rows[i:i + chunk]), "INSERT INTO %s VALUES %s" % (fq(table, env), vals)


class EmptySourceError(RuntimeError):
    pass


_TOKENISH = re.compile(r"(?i)\bdapi[0-9a-z]+|\bBearer\s+\S+|((?:access_|api_)?token|authorization|secret|password)([\"']?\s*[:=]\s*[\"']?)[^\"',\s}]+")


def redact(text, secrets=()):
    """Mask the live secret(s) verbatim plus anything token-shaped before text is printed."""
    for sec in secrets:
        if sec:
            text = text.replace(sec, "***")
    return _TOKENISH.sub(lambda m: m.group(1) + m.group(2) + "***" if m.group(1) else "***", text)


class Databricks:
    """SQL Statement Execution API; only constructed under --execute."""

    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.host, self.token, self.wh = (env.get(k) for k in ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_WAREHOUSE_ID"))
        if not all((self.host, self.token, self.wh)):
            raise RuntimeError("Missing DATABRICKS_HOST / DATABRICKS_TOKEN / DATABRICKS_WAREHOUSE_ID")

    def run(self, statement):
        body = json.dumps({"warehouse_id": self.wh, "statement": statement, "wait_timeout": "50s"}).encode()
        req = urllib.request.Request("https://%s/api/2.0/sql/statements" % self.host, data=body, method="POST",
                                     headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                out = json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(redact("Databricks HTTP %s: %s" % (e.code, e.read().decode("utf-8", "replace")[:1000]), (self.token,))) from None
        st = out.get("status", {}).get("state")
        if st not in ("SUCCEEDED", None):
            raise RuntimeError(redact("Databricks statement %s: %s" % (st, json.dumps(out.get("status"))[:500]), (self.token,)))
        return out.get("result", {}).get("data_array") or []


class DryRun:
    """No network: records nothing remote, reports an empty target (so dry-run shows the full backfill set)."""

    remote_known = False

    def run(self, statement):
        return []


def read_store(path, env=None):
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    keep = s4sysv_scope.keep_builds("build_id")
    out = {
        "builds": db.execute(select_sql(BUILDS_COLS, {}, "builds", keep, "build_id")).fetchall(),
        "results": db.execute(select_sql(RESULTS_COLS, RESULTS_SRC, "results", keep, "build_id, run_idx, test_name")).fetchall(),
        "classes": db.execute(select_sql(CLASSES_COLS, CLASSES_SRC, "test_classes", "1", "scenario_id, test_name")).fetchall(),
    }
    out["excluded_builds"] = len(s4sysv_scope.excluded_build_ids(db))
    db.close()
    return out


def plan_results(store_rows, remote_counts, resync=()):
    """Per-build decision: absent -> send; complete (same row count) -> skip; partial or forced resync -> delete + resend."""
    local = {}
    for r in store_rows:
        local[r[0]] = local.get(r[0], 0) + 1
    send, partial, complete = [], [], 0
    for bid, n in local.items():
        have = remote_counts.get(bid, 0)
        if have == n and bid not in resync:
            complete += 1
        else:
            send.append(bid)
            if have:
                partial.append(bid)
    sendset = set(send)
    return [r for r in store_rows if r[0] in sendset], sorted(partial), complete, len(sendset)


def _int_col(rows):
    return {int(r[0]): int(r[1]) if len(r) > 1 else 1 for r in rows}


def sync(store, client, execute, show_batches=False, out=print, env=None, resync=(), resync_all=False, err=None):
    """One idempotent pass over the three tables. Returns per-table dict of what was (or would be) sent."""
    for key, label in (("builds", T_BUILDS), ("classes", T_CLASSES)):
        if not store[key]:
            raise EmptySourceError("refusing to run: the store returned 0 rows for %s (a full reload would wipe the target)" % label)
    err = err or (lambda m: print(m, file=sys.stderr))
    known = {r[0] for r in store["builds"]}
    for bid in sorted(set(resync) - known):
        err("WARNING: --resync-build %d not found in the store (unknown id, or an excluded v5 build); ignored" % bid)
    summary = {}
    for t, cols in ((T_BUILDS, BUILDS_COLS), (T_RESULTS, RESULTS_COLS), (T_CLASSES, CLASSES_COLS)):
        out("DDL: " + ddl(t, cols, env))
        client.run(ddl(t, cols, env))
    out("store: builds=%d results=%d scenario_classes=%d (excluded v5 builds: %d)" % (
        len(store["builds"]), len(store["results"]), len(store["classes"]), store["excluded_builds"]))
    if not execute:
        out("dedup: dry-run has no network, so the target is assumed EMPTY (shows the full backfill set)")

    def send(table, cols, rows):
        batches = list(insert_batches(table, cols, rows, env=env))
        for i, (n, stmt) in enumerate(batches, 1):
            if show_batches or i in (1, len(batches)):
                out("  batch %d/%d: %d rows, %d chars%s" % (i, len(batches), n, len(stmt), "" if execute else "\n    " + stmt[:300] + " ..."))
            elif i == 2:
                out("  ... (use --show-batches to list every batch)")
            if execute:
                client.run(stmt)
        return len(batches)

    def reload(table, cols, rows):
        """Full reload: fill a staging table, then swap it in atomically with INSERT OVERWRITE."""
        stage, colsql = table + "_stage", ", ".join("%s %s" % c for c in cols)
        out("%s: FULL RELOAD of %d rows via staging table" % (table, len(rows)))
        out("  stage: CREATE OR REPLACE TABLE %s (%s)" % (fq(stage, env), colsql))
        if execute:
            client.run("CREATE OR REPLACE TABLE %s (%s)" % (fq(stage, env), colsql))
        nb = send(stage, cols, rows)
        out("  swap: INSERT OVERWRITE %s SELECT * FROM %s ; DROP TABLE %s" % (fq(table, env), fq(stage, env), fq(stage, env)))
        if execute:
            client.run("INSERT OVERWRITE %s SELECT * FROM %s" % (fq(table, env), fq(stage, env)))
            client.run("DROP TABLE IF EXISTS %s" % fq(stage, env))
        return nb

    summary[T_BUILDS] = {"rows": len(store["builds"]), "batches": reload(T_BUILDS, BUILDS_COLS, store["builds"])}

    remote_counts = _int_col(client.run("SELECT build_id, COUNT(*) FROM %s GROUP BY build_id" % fq(T_RESULTS, env))) if execute else {}
    force = {r[0] for r in store["results"]} if resync_all else set(resync)
    rrows, partial, complete, nsend = plan_results(store["results"], remote_counts, force)
    if resync_all or force:
        out("resync requested: %s" % ("ALL builds" if resync_all else "builds %s" % sorted(force)))
    if execute:
        out("%s: push %d rows from %d builds, skip %d complete builds, %d partial/resync builds to delete+resend" % (
            T_RESULTS, len(rrows), nsend, complete, len(partial)))
    else:
        out("%s: push %d rows from %d builds (dry-run: target assumed empty, so skip/partial counts are not computed)" % (
            T_RESULTS, len(rrows), nsend))
    for bid in partial:
        if show_batches or len(partial) <= 10:
            out("  partial/resync build %d: delete + resend" % bid)
        if execute:
            client.run("DELETE FROM %s WHERE build_id = %d" % (fq(T_RESULTS, env), bid))
    nb = send(T_RESULTS, RESULTS_COLS, rrows)
    summary[T_RESULTS] = {"rows": len(rrows), "builds": nsend, "skipped_builds": complete, "partial": len(partial), "batches": nb}

    summary[T_CLASSES] = {"rows": len(store["classes"]), "batches": reload(T_CLASSES, CLASSES_COLS, store["classes"])}
    out("%s" % ("DONE (executed)" if execute else "DRY RUN - no network calls made; pass --execute to apply"))
    return summary


def main(argv=None, client=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("ddl", "backfill", "incremental"))
    ap.add_argument("--execute", action="store_true", help="talk to Databricks (default: dry-run, zero network)")
    ap.add_argument("--store", default=os.environ.get("S4SYSV_DB", DEFAULT_STORE))
    ap.add_argument("--show-batches", action="store_true")
    ap.add_argument("--resync-build", type=int, action="append", default=[], metavar="ID",
                    help="delete + re-send this build's results (after `s4sysv-metrics.py reattribute`); repeatable")
    ap.add_argument("--resync-all-results", action="store_true", help="delete + re-send EVERY build's results (~270k rows)")
    a = ap.parse_args(argv)
    if a.command == "ddl":
        c = client or (Databricks() if a.execute else DryRun())
        for t, cols in ((T_BUILDS, BUILDS_COLS), (T_RESULTS, RESULTS_COLS), (T_CLASSES, CLASSES_COLS)):
            print("DDL: " + ddl(t, cols))
            if a.execute:
                c.run(ddl(t, cols))
        return 0
    store = read_store(a.store)
    try:
        sync(store, client or (Databricks() if a.execute else DryRun()), a.execute, a.show_batches,
             resync=a.resync_build, resync_all=a.resync_all_results)
    except EmptySourceError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
