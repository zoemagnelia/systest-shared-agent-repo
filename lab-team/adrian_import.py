#!/usr/bin/env python3
"""adrian_import.py - per-lab cut of Adrian's Feature-File-Testing sheets -> webroot/adrian-report.json `by_lab`.

Reads the FIRST tab (= that lab's latest build) of each canonical sheet in ~/lab-team/adrian-sheets/ (override with --src):
  CRITL Feature File Testing.xlsx   (first tab s4tc-v3-b289)
  SCITL2 Feature File Testing.xlsx  (first tab s4tc-v3.12_s4tc-v3-b285)
Columns are mapped by header NAME (ID, Title, Subsystem, Status, Low_speed, Mid_speed, High_speed; SCITL2 also has Toyota? / TC Link
before the speeds). Cell: "Passes*" -> pass; "N/A" -> n/a; blank -> not tested; other text -> a failure note, bucketed by `categorize`
(same rules as patch_categorize.py / categorize_cells.py: pass, handling, real_fail, review, setup_abort, note).

ADDITIVE: the existing report (CRITL b289 headline: summary.*, tests.*, incl. the Adrian-reconciled 93%) is read and written back
UNCHANGED; only the top-level `by_lab` key is (re)written. A cell tagged for the OTHER lab ("Passes (SCITL2)" inside the CRITL sheet) keeps
that lab on the existing tests[].iters; in `by_lab[L]` only cells of lab L from L's own sheet are counted, so labs never double count
(`cells_from_other_lab` says how many were left out).

  by_lab[L] = {sheet, build, tests, iterations, pass, handling, real_fail, review, setup_abort, note, verification_runs,
               raw_pass_pct, eff_pass_pct, cells_from_other_lab, matches_headline_cells (CRITL only),
               tests_detail: {id: {title, subsystem, status, verdict, iter: {pass, handling, fail}, iters: [{speed, result, category}]}}}
  verification_runs = pass+handling+real_fail+review; eff_pass_pct = (pass+handling)/verification_runs (same definition as the headline).
Output: s4sysv_terms.out_path('adrian-report.json') (S4SYSV_OUT_DIR redirects it); base report defaults to the live webroot copy.
"""
import argparse
import json
import os
import re
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4sysv_terms as TERMS

HOME = os.path.expanduser("~")
SRC = os.path.join(HOME, "lab-team", "adrian-sheets")
BASE = os.path.join(HOME, "lab-team", "webroot", "adrian-report.json")
SHEETS = (("CRITL", "CRITL Feature File Testing.xlsx"), ("SCITL2", "SCITL2 Feature File Testing.xlsx"))
SPEEDS = (("Low_speed", "low"), ("Mid_speed", "mid"), ("High_speed", "high"))

SETUP = ["fault injection failed", "aren't triggering", "landing failed", "failure to transition to load mode",
         "set airspeed failed", "sim monitor fault", "timed out on baseline", "baseline validity"]
NOTES = ["set airspeed", "set airspeed, ism and time derivative step"]
RANK = {"real_fail": 0, "review": 1, "handling": 2, "pass": 3}          # worst-wins for a test verdict
VERDICT = {"real_fail": "fail", "review": "review", "handling": "handling", "pass": "pass"}


def categorize(r):
    low = r.strip().lower()
    if low.startswith("passes"):
        return "pass"
    if "handling limit" in low:
        return "handling"
    if any(k in low for k in SETUP):
        return "setup_abort"
    if low in NOTES:
        return "note"
    if low.startswith("keyerror"):
        return "review"
    return "real_fail"


def cell_lab(text, sheet_lab):
    m = re.search(r"\((CRITL|SCITL[12])\)", text)
    return m.group(1) if m else sheet_lab


def read_sheet(path, sheet_lab):
    """-> (tab name, {test id: {title, subsystem, status, iters: [{speed, result, lab, category}]}}); tests with no result cell are skipped."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    tab = wb.sheetnames[0]
    rows = wb[tab].iter_rows(values_only=True)
    head = [str(h).strip() if h is not None else None for h in next(rows)]
    col = {h: i for i, h in enumerate(head) if h}
    for need in ("ID", "Title", "Subsystem", "Status") + tuple(c for c, _ in SPEEDS):
        if need not in col:
            raise SystemExit("%s: sheet %r has no %r column (found %s)" % (path, tab, need, [h for h in head if h]))
    tests = {}
    for r in rows:
        if not r or not r[col["ID"]]:
            continue
        sid = re.sub(r"\D", "", str(r[col["ID"]]).split("-")[-1])
        iters = []
        for c, sp in SPEEDS:
            v = r[col[c]]
            if v is None or not str(v).strip() or str(v).strip().upper() == "N/A":
                continue
            txt = str(v)
            iters.append({"speed": sp, "result": txt, "lab": cell_lab(txt, sheet_lab), "category": categorize(txt)})
        if iters:
            g = lambda k: (str(r[col[k]]) if r[col[k]] is not None else "")
            tests[sid] = {"title": g("Title"), "subsystem": g("Subsystem"), "status": g("Status"), "iters": iters}
    return tab, tests


def lab_block(lab, tab, tests):
    B = {k: 0 for k in ("pass", "handling", "real_fail", "review", "setup_abort", "note")}
    detail, other = {}, 0
    for sid, t in tests.items():
        own = [i for i in t["iters"] if i["lab"] == lab]
        other += len(t["iters"]) - len(own)
        if not own:
            continue
        vc = []
        for i in own:
            B[i["category"]] += 1
            if i["category"] in RANK:
                vc.append(i["category"])
        worst = min(vc, key=lambda c: RANK[c]) if vc else None
        detail[sid] = {"title": t["title"], "subsystem": t["subsystem"], "status": t["status"],
                       "verdict": VERDICT[worst] if worst else "inconclusive",
                       "iter": {"pass": sum(i["category"] == "pass" for i in own),
                                "handling": sum(i["category"] == "handling" for i in own),
                                "fail": sum(i["category"] in ("real_fail", "review", "setup_abort") for i in own)},
                       "iters": [{k: i[k] for k in ("speed", "result", "category")} for i in own]}
    ran = B["pass"] + B["handling"] + B["real_fail"] + B["review"]
    pct = lambda n: round(100.0 * n / ran) if ran else None
    return {"sheet": tab, "build": tab.replace("s4tc-", ""), "tests": len(detail), "iterations": sum(B.values()), **B,
            "verification_runs": ran, "raw_pass_pct": pct(B["pass"]), "eff_pass_pct": pct(B["pass"] + B["handling"]),
            "cells_from_other_lab": other, "tests_detail": detail}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--base", default=BASE, help="existing adrian-report.json to extend (default: the live webroot copy)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    with open(a.base) as f:
        rep = json.load(f)
    by = {}
    for lab, fn in SHEETS:
        tab, tests = read_sheet(os.path.join(a.src, fn), lab)
        by[lab] = lab_block(lab, tab, tests)
        if lab == "CRITL":      # guard: our parse of the CRITL sheet must reproduce the headline report's cells exactly
            mine = {sid: [(i["speed"], i["result"], i["lab"]) for i in t["iters"]] for sid, t in tests.items()}
            theirs = {sid: [(i["speed"], i["result"], i["lab"]) for i in t["iters"]] for sid, t in rep["tests"].items()}
            by[lab]["matches_headline_cells"] = mine == theirs
    rep["by_lab"] = by
    out = a.out or TERMS.out_path("adrian-report.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rep, f, indent=0)
    os.replace(tmp, out)
    for lab, b in by.items():
        print("%-7s %-26s tests=%d cells=%d runs=%d eff=%s%% other-lab-cells=%d" % (
            lab, b["sheet"], b["tests"], b["iterations"], b["verification_runs"], b["eff_pass_pct"], b["cells_from_other_lab"]))
    return rep


if __name__ == "__main__":
    main()
