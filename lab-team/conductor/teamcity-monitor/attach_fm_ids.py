#!/usr/bin/env python3
"""Attach fm_ids to build entries in a nightly-*.json file (Rashad, 2026-09-22;
generalized 2026-09-23 to also run against nightly-plan.json's "Today's runs").

Read-only against ~/lab-team/analytics/results.db, reads+writes only the
target JSON file passed on the command line (default: nightly-report.json)
-- no TeamCity calls, no DB writes.

Must run AFTER ingest.py refreshes results.db and AFTER the relevant gather
script writes its file (gather order is the caller's responsibility -- this
script only reads whatever's already on disk).

results.db stores nightly_results.build_id as a SYNTHETIC id
(real_build_id*100 + run_index) -- verified directly against the DB (not just
taken on Rashad's word): build 36733364 (the 18:26 FAILURE example) has
nightly_results row build_id=3673336401, fm_id=FM-026; 3673336401 // 100 ==
36733364. So the join to a report build is build_id // 100 == report build id.

Attaches, per build entry in the target file (both "nightly" and
"continuous" sections, all labs), a sorted list of distinct non-null fm_id
values for that build -- [] for builds with no matching results.db rows
(non-scitl2 labs, or a build results.db hasn't ingested) and for passing
builds with no failures. scitl2-only coverage today, same as the rest of the
FM catalogue work -- non-scitl2 rows simply get [] and that's correct, not a
bug.

Only tags entries that represent a FINISHED build -- an entry with no
"state" key (the report's shape, where every entry is implicitly finished)
or "state":"finished" (the plan's "Today's runs" shape, which also has
"running"/"queued" entries that haven't produced results yet and are left
untouched -- fm_ids doesn't apply to a build that hasn't finished).
"""
import json, os, sqlite3, sys

DB = os.path.expanduser("~/lab-team/analytics/results.db")
DEFAULT_TARGET = os.path.expanduser("~/lab-team/webroot/nightly-report.json")


def main():
    target = os.path.expanduser(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TARGET

    con = sqlite3.connect(DB)
    cur = con.cursor()
    rows = cur.execute("""
        SELECT build_id / 100 AS real_id, fm_id
        FROM nightly_results
        WHERE fm_id IS NOT NULL
    """).fetchall()
    con.close()

    fm_by_build = {}
    for real_id, fm_id in rows:
        fm_by_build.setdefault(real_id, set()).add(fm_id)

    d = json.load(open(target))
    tagged = 0
    for lab, sections in (d.get("labs") or {}).items():
        for section_name in ("nightly", "continuous"):
            section = sections.get(section_name)
            if not section:
                continue
            for b in section.get("builds", []):
                if b.get("state") not in (None, "finished"):
                    continue   # running/queued -- no results yet, nothing to tag
                fm_ids = sorted(fm_by_build.get(b.get("id"), set()))
                b["fm_ids"] = fm_ids
                if fm_ids:
                    tagged += 1

    json.dump(d, open(target, "w"), indent=2)
    print(f"attached fm_ids to {tagged} build(s) in {target}")


if __name__ == "__main__":
    main()
