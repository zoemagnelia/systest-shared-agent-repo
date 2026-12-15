#!/usr/bin/env python3
"""Export the failure-mode catalogue to webroot/failure-modes.json.

Read-only against Ronaldinho's ~/lab-team/analytics/results.db (nx4t Phase 1
POC) -- no writes to the DB, no TeamCity calls. scitl2-only, because that's
all the DB currently has (ingest.py hardcodes LAB="scitl2"); the "lab" field
below exists so a future multi-lab DB doesn't silently mislabel this.

Joins failure_modes (the catalogue: fm_id/label/category/signature) to an
occurrence count from nightly_results (LEFT JOIN so a catalogue entry with
zero occurrences in the current DB still appears with occurrences=0, rather
than disappearing), sorted by occurrence count descending. Also emits a
per-category rollup (both a count of distinct failure modes and a summed
occurrence count per category, since those tell different stories -- a
category can have few modes that each fire constantly, or many modes that
each fire rarely).

first_seen (Rashad, 2026-09-22): failure_modes.first_seen is NOT trustworthy --
it reflects the date a signature was first ENCOUNTERED during ingest (which
runs newest-first), not the chronologically earliest occurrence. Computed
here instead as MIN(run_date) over that fm's actual nightly_results rows.
(Same bug exists at the source in ingest.py's sync_failure_modes -- flagged
to Ronaldinho on lab-team#w5p7; this exporter-side fix corrects the display
now regardless of whether/when that gets fixed upstream.) last_seen is the
same idea, MAX(run_date), so a still-active failure mode is distinguishable
from one that's gone quiet.

Also adds, per FM, enough context to jump to a real example (Rashad's ask):
the full normalized signature, a truncated root_cause sample, and a
first_example (earliest occurrence by start_epoch, falling back to run_date
when start_epoch is missing) with a TeamCity build_url to link out to.

Groundwork for nx4t Phase 2 (Rashad, 2026-09-22): per-FM "labs" (sorted
distinct labs it's occurred in) and a top-level "catalogue_labs" (sorted
distinct labs across the whole DB). Both are always ["scitl2"] today since
that's all the DB has -- self-activates once ingest.py generalizes to
multi-lab and results.db actually contains more than one lab's rows; no
render should show anything lab-related until catalogue_labs has >1 entry
(that's the render proposal's job, not this script's).

Occurrence-level class (nx4t, Rashad 2026-10-20 -- SUPERSEDES a single class per FM): a signature spans many tests/scenarios
of different classes, so the class lives on each nightly_results row (occ_class, stamped by analytics/classify_occurrences.py
from the S4SYSV classifier). Per FM this adds:
  class_breakdown  {critical, review, scaffolding, excluded, unclassified}  occurrence counts (always all five keys;
                   unclassified = occurrences in scenarios outside the S4SYSV classifier, e.g. full_system_ci / SaaS BDD)
  feature_fails    critical + review occurrences (the headline)
  feature_scenarios distinct TESTS (feature files; published as feature_tests) where the FM hit a critical/review scenario
Also top-level class_totals and total_feature_fails. If the DB has no occ_class column yet these fields are omitted.
"""
import json, os, sqlite3, sys, datetime
from zoneinfo import ZoneInfo

# s4sysv_terms lives at the repo root (3 dirs up from conductor/teamcity-monitor/), or ~/lab-team when run from the live conductor dir
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."), os.path.expanduser("~/lab-team")]
import s4sysv_terms as TERMS
import s4sysv_scope as SCOPE

DB = os.path.expanduser("~/lab-team/analytics/results.db")
OUT = TERMS.out_path("failure-modes.json")
LAB = "scitl2"   # legacy single-lab field kept for the dashboard; per-FM `labs` + `catalogue_labs` carry the multi-lab truth
_PT = ZoneInfo("America/Los_Angeles")
ROOT_CAUSE_SAMPLE_LEN = 300


STORE = os.path.expanduser("~/lab-team/s4sysv-store.db")


def scope_nightly_results(con):
    """Software scope (s4sysv_scope): hide occurrences of builds in an excluded software version. nightly_results has no
    software tag of its own, so the excluded set comes from the S4SYSV store's builds (matched on build_id); shadowing the
    table with a TEMP view keeps every query below unchanged. No store / nothing excluded -> no-op."""
    if not os.path.exists(STORE):
        return
    s = sqlite3.connect("file:%s?mode=ro" % STORE, uri=True)
    try:
        ids = sorted(SCOPE.excluded_build_ids(s))
    except sqlite3.Error:
        return
    finally:
        s.close()
    if ids:
        con.execute("CREATE TEMP VIEW nightly_results AS SELECT * FROM main.nightly_results WHERE build_id NOT IN (%s)"
                    % ",".join(str(int(i)) for i in ids))


def main():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    scope_nightly_results(con)

    rows = cur.execute("""
        SELECT f.fm_id, f.label, f.category, f.signature,
               COUNT(n.build_id) AS occurrences
        FROM failure_modes f
        LEFT JOIN nightly_results n ON n.fm_id = f.fm_id
        GROUP BY f.fm_id
        ORDER BY occurrences DESC, f.fm_id ASC
    """).fetchall()
    failure_modes = [dict(r) for r in rows]

    # first_seen/last_seen: MIN/MAX(run_date) over each fm's actual
    # occurrences, not the catalogue's own (ingest-order-biased) first_seen
    # column. last_seen mirrors the same fix so "still active vs gone quiet"
    # is visible at a glance.
    seen_rows = cur.execute("""
        SELECT fm_id, MIN(run_date) AS first_seen, MAX(run_date) AS last_seen
        FROM nightly_results WHERE fm_id IS NOT NULL GROUP BY fm_id
    """).fetchall()
    first_seen_by_fm = {r["fm_id"]: r["first_seen"] for r in seen_rows}
    last_seen_by_fm = {r["fm_id"]: r["last_seen"] for r in seen_rows}

    # first_example: the single earliest occurrence per fm (start_epoch asc,
    # falling back to run_date when start_epoch is null) -- picked in Python
    # by taking the first row per fm_id from a pre-ordered fetch, rather than
    # a per-fm correlated subquery, for clarity.
    occ_rows = cur.execute("""
        SELECT fm_id, run_date, build_number, test_id, scenario, build_url,
               root_cause, start_epoch
        FROM nightly_results
        WHERE fm_id IS NOT NULL
        ORDER BY fm_id, (start_epoch IS NULL) ASC, start_epoch ASC, run_date ASC
    """).fetchall()
    earliest_by_fm = {}
    for r in occ_rows:
        fm = r["fm_id"]
        if fm not in earliest_by_fm:
            earliest_by_fm[fm] = r

    for fm in failure_modes:
        fm_id = fm["fm_id"]
        fm["first_seen"] = first_seen_by_fm.get(fm_id)
        fm["last_seen"] = last_seen_by_fm.get(fm_id)
        earliest = earliest_by_fm.get(fm_id)
        if earliest is not None:
            rc = earliest["root_cause"] or ""
            fm["root_cause_sample"] = rc[:ROOT_CAUSE_SAMPLE_LEN] + ("..." if len(rc) > ROOT_CAUSE_SAMPLE_LEN else "")
            fm["first_example"] = {
                "run_date": earliest["run_date"],
                "build_number": earliest["build_number"],
                "run_id": earliest["test_id"],     # a run slot (run_001), NOT a Gherkin scenario: published as run_id (3cvw)
                "scenario": earliest["scenario"],
                "build_url": earliest["build_url"],
            }
        else:
            # Zero-occurrence catalogue entry (none currently exist, but the
            # LEFT JOIN above means it's possible) -- no example to show.
            fm["root_cause_sample"] = None
            fm["first_example"] = None

    # labs per fm (Phase 2 groundwork): sorted distinct labs from
    # nightly_results for that fm_id. Always ["scitl2"] today.
    lab_rows = cur.execute("""
        SELECT DISTINCT fm_id, lab FROM nightly_results
        WHERE fm_id IS NOT NULL AND lab IS NOT NULL
    """).fetchall()
    labs_by_fm = {}
    for r in lab_rows:
        labs_by_fm.setdefault(r["fm_id"], set()).add(r["lab"])
    for fm in failure_modes:
        fm["labs"] = sorted(labs_by_fm.get(fm["fm_id"], set()))

    # occurrence-level class rollup (needs nightly_results.occ_class from classify_occurrences.py)
    class_totals = None
    if "occ_class" in {r["name"] for r in cur.execute("PRAGMA table_info(nightly_results)")}:
        keys = ("critical", "review", "scaffolding", "excluded", "unclassified")
        bd = {}
        for r in cur.execute("""SELECT fm_id, occ_class, COUNT(*) AS n FROM nightly_results
                                WHERE fm_id IS NOT NULL AND occ_class IS NOT NULL GROUP BY fm_id, occ_class"""):
            bd.setdefault(r["fm_id"], {})[r["occ_class"]] = r["n"]
        fs = {r["fm_id"]: r["n"] for r in cur.execute("""SELECT fm_id, COUNT(DISTINCT scenario) AS n FROM nightly_results
                WHERE fm_id IS NOT NULL AND occ_class IN ('critical','review') GROUP BY fm_id""")}
        class_totals = dict.fromkeys(keys, 0)
        for fm in failure_modes:
            b = {k: bd.get(fm["fm_id"], {}).get(k, 0) for k in keys}
            fm["class_breakdown"] = b
            fm["feature_fails"] = b["critical"] + b["review"]
            fm["feature_scenarios"] = fs.get(fm["fm_id"], 0)
            for k in keys:
                class_totals[k] += b[k]

    catalogue_labs = sorted({lab for labs in labs_by_fm.values() for lab in labs})

    cat_rows = cur.execute("""
        SELECT f.category AS category,
               COUNT(DISTINCT f.fm_id) AS fm_count,
               COUNT(n.build_id) AS occurrences
        FROM failure_modes f
        LEFT JOIN nightly_results n ON n.fm_id = f.fm_id
        GROUP BY f.category
        ORDER BY occurrences DESC
    """).fetchall()
    categories = [dict(r) for r in cat_rows]

    con.close()

    out = {
        "generated": datetime.datetime.now(_PT).strftime("%Y-%m-%d %H:%M %Z"),
        "lab": LAB,
        "source": DB,
        "total_failure_modes": len(failure_modes),
        "total_occurrences": sum(fm["occurrences"] for fm in failure_modes),
        "catalogue_labs": catalogue_labs,
        "categories": categories,
        **({"class_totals": class_totals,
            "total_feature_fails": class_totals["critical"] + class_totals["review"]} if class_totals else {}),
        "failure_modes": failure_modes,
    }
    # published in the org vocabulary (lab-team#3cvw): feature_scenarios->feature_tests, first_example.scenario->test;
    # first_example's run slot (DB column test_id = run_001) is published as run_id, not flipped. DB columns keep their names until the store migration
    json.dump(TERMS.flip(out), open(OUT, "w"), indent=2)
    print("wrote", OUT)
    print(f"  {len(failure_modes)} failure modes · {out['total_occurrences']} total occurrences · {len(categories)} categories · catalogue_labs={catalogue_labs}")
    for c in categories:
        print(f"    {c['category']:14} {c['fm_count']:3} modes · {c['occurrences']:4} occurrences")


if __name__ == "__main__":
    main()
