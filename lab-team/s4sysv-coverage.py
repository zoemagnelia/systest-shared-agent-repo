#!/usr/bin/env python3
"""s4sysv-coverage.py -- authored-vs-run coverage for the S4SYSV dashboard.

Authored universe = distinct S4SYSV Polarion ids in committed .feature files of the
test_automation repo (git ls-tree HEAD, excluding /templates/ sources; match
s4sysv_<id> anywhere in the basename). Run universe = distinct scenario_id in the
30-day occurrence store. Coverage = run / authored, split by authored subsystem dir
(bdd_scripted_flight is the lab+SaaS pipeline we ingest; bdd_hardware_emulation runs
in a SEPARATE HE pipeline we do not ingest -> reported separately, not a real gap).

READ-ONLY: git ls-tree + a SELECT on the store. Writes webroot/s4sysv-coverage.json.
"""
import os, re, sys, json, sqlite3, subprocess, datetime

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "repos/git.na.joby.aero/Joby/test_automation")
STORE = os.environ.get("S4SYSV_DB", os.path.join(HOME, "lab-team/s4sysv-store.db"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4sysv_terms as TERMS
import s4sysv_scope as SCOPE
OUT = TERMS.out_path("s4sysv-coverage.json")

SUBSYS_LABEL = {"bdd_scripted_flight": "Scripted flight",
                "bdd_hardware_emulation": "Hardware emulation",
                "bdd_mission_display": "Mission display"}
# which authored subsystem dirs are served by THIS run pipeline (nightly + SaaS lab)
IN_PIPELINE = {"bdd_scripted_flight"}


def authored():
    """id -> set(top-level bdd_* dir) from committed .feature basenames."""
    try:
        out = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD"],
                             cwd=REPO, capture_output=True, text=True, timeout=120).stdout
    except Exception as e:                                    # noqa: BLE001
        return {}, str(e)
    m = {}
    for p in out.splitlines():
        if not p.endswith(".feature") or "/templates/" in p:
            continue
        hit = re.search(r"s4sysv_(\d+)", p)
        if not hit:
            continue
        m.setdefault(hit.group(1), set()).add(p.split("/")[0])
    return m, None


def repo_head():
    try:
        h = subprocess.run(["git", "log", "-1", "--format=%h %ci"], cwd=REPO,
                           capture_output=True, text=True, timeout=30).stdout.strip()
        br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=REPO,
                           capture_output=True, text=True, timeout=30).stdout.strip()
        return {"branch": br, "head": h}
    except Exception:                                        # noqa: BLE001
        return {"branch": "?", "head": "?"}


def main():
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    auth, err = authored()
    doc = {"updated": ts, "repo": repo_head(), "store": os.path.basename(STORE)}
    if err or not auth:
        doc["status"] = "error: " + (err or "no authored .feature ids found (is test_automation cloned?)")
        json.dump(doc, open(OUT, "w"), indent=2)
        print(doc["status"]); return

    run = set(str(r[0]) for r in sqlite3.connect(STORE).execute(
        "SELECT DISTINCT scenario_id FROM results WHERE scenario_id IS NOT NULL AND " + SCOPE.keep_builds()))

    by_sub = {}
    for sub in sorted(set().union(*auth.values())):
        ids = {i for i, tops in auth.items() if sub in tops}
        covered = ids & run
        by_sub[sub] = {
            "label": SUBSYS_LABEL.get(sub, sub),
            "in_pipeline": sub in IN_PIPELINE,
            "authored": len(ids),
            "run": len(covered),
            "never_run": len(ids - covered),
            "coverage_pct": round(len(covered) / len(ids) * 100, 1) if ids else 0,
            "never_run_ids": sorted(ids - covered, key=lambda x: int(x)),
        }
    all_ids = set(auth)
    pipe_ids = {i for i, tops in auth.items() if tops & IN_PIPELINE}
    pipe_cov = pipe_ids & run
    doc.update({
        "status": "ok",
        "totals": {
            "authored_all": len(all_ids),
            "run_all": len(all_ids & run),
            "authored_in_pipeline": len(pipe_ids),
            "run_in_pipeline": len(pipe_cov),
            "never_run_in_pipeline": len(pipe_ids - pipe_cov),
            "coverage_in_pipeline_pct": round(len(pipe_cov) / len(pipe_ids) * 100, 1) if pipe_ids else 0,
            "run_not_authored": sorted(run - all_ids, key=lambda x: int(x)),
        },
        "by_subsystem": by_sub,
        "note": ("Coverage = tests (.feature files) with >=1 run in the store window / authored tests. "
                 "'Never run' = not in the window, not necessarily never-ever. Hardware-emulation "
                 "tests run in a separate HE pipeline not ingested here, so their low coverage "
                 "is a scope boundary, not a lab gap -- headline uses the in-pipeline (scripted-flight) number."),
    })
    json.dump(doc, open(OUT, "w"), indent=2)
    t = doc["totals"]
    print(f"authored_all={t['authored_all']} in_pipeline={t['authored_in_pipeline']} "
          f"run={t['run_in_pipeline']} coverage={t['coverage_in_pipeline_pct']}%")


main()
