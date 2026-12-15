#!/usr/bin/env python3
"""classify_occurrences.py -- stamp every nightly_results row with its class (nx4t, occurrence-level).

A failure mode (signature) is NOT 1:1 with a class: the class belongs to the TEST that threw it. So each occurrence
(a (build, run) row) is classified on its own by mapping (scenario id, failing test names) through the same classifier
the S4SYSV rollup uses (s4sysv_classify.py + s4sysv-test-classes.json, positions learned from ~/lab-team/s4sysv-store.db).
Result goes in nightly_results.occ_class (critical | review | scaffolding | excluded | unclassified; NULL for PASS rows).

The map moves whenever the classifier config or the S4SYSV store changes, so this re-stamps ALL rows each run (cheap).
Called at the end of ingest.py; also runnable alone:   python3 analytics/classify_occurrences.py
Never touches TeamCity; the S4SYSV store is opened read-only.
"""
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import s4sysv_classify as CLS  # noqa: E402

DB_PATH = os.path.join(HERE, "results.db")
STORE_PATH = os.path.join(ROOT, "s4sysv-store.db")


def ensure_column(conn):
    cols = {r[1] for r in conn.execute("PRAGMA table_info(nightly_results)")}
    if "occ_class" not in cols:
        conn.execute("ALTER TABLE nightly_results ADD COLUMN occ_class TEXT")


def class_map(store_path=STORE_PATH):
    store = sqlite3.connect("file:%s?mode=ro" % store_path, uri=True)
    try:
        return CLS.compute_classes(store, CLS.load_config())["map"]
    finally:
        store.close()


def classify_all(conn, cmap):
    """Re-stamp occ_class on every row; returns {class: count} (PASS rows counted under None -> 'pass')."""
    ensure_column(conn)
    counts = {}
    rows = conn.execute("SELECT build_id, category, scenario, failing_tests FROM nightly_results").fetchall()
    conn.executemany("UPDATE nightly_results SET occ_class = ? WHERE build_id = ?",
                     [(CLS.occurrence_class(c, sc, ft, cmap), bid) for bid, c, sc, ft in rows])
    for (k, n) in conn.execute("SELECT COALESCE(occ_class, 'pass'), COUNT(*) FROM nightly_results GROUP BY 1"):
        counts[k] = n
    return counts


def main(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    counts = classify_all(conn, class_map())
    conn.commit()
    conn.close()
    print("occurrence classes:", ", ".join("%s=%d" % kv for kv in sorted(counts.items())))
    return counts


if __name__ == "__main__":
    main()
