#!/usr/bin/env python3
# Bake the transparent lifecycle categorization into adrian-report.json:
#  - tag every iteration cell with `category` (6 buckets, by meaning)
#  - recompute per-test verdict over cells where the verification actually ran
#  - add principled summary fields (verification-ran denominator + rates + buckets)
# Rules identical to categorize_cells.py. Nothing is tuned to Adrian's totals.
import json

SETUP = ["fault injection failed", "aren't triggering", "landing failed",
         "failure to transition to load mode", "set airspeed failed",
         "sim monitor fault", "timed out on baseline", "baseline validity"]
NOTES = ["set airspeed", "set airspeed, ism and time derivative step"]

def categorize(r):
    s = r.strip(); low = s.lower()
    if low.startswith("passes"):          return "pass"
    if "handling limit" in low:           return "handling"
    if any(k in low for k in SETUP):      return "setup_abort"
    if low in NOTES:                      return "note"
    if low.startswith("keyerror"):        return "review"
    return "real_fail"

RANK = {"real_fail": 0, "review": 1, "handling": 2, "pass": 3}  # worst-wins for verdict
a = json.load(open("adrian-report.json"))
B = {k: 0 for k in ("pass", "handling", "real_fail", "review", "setup_abort", "note")}
vd = {"pass": 0, "handling": 0, "fail": 0, "review": 0, "inconclusive": 0}

for sid, t in a["tests"].items():
    verdict_cells = []
    for it in t.get("iters", []):
        c = categorize(it["result"])
        it["category"] = c
        B[c] += 1
        if c in RANK:
            verdict_cells.append(c)
    if not verdict_cells:
        v = "inconclusive"
    else:
        worst = min(verdict_cells, key=lambda c: RANK[c])
        v = {"real_fail": "fail", "review": "review", "handling": "handling", "pass": "pass"}[worst]
    t["verdict"] = v
    vd[v] += 1

ran = B["pass"] + B["handling"] + B["real_fail"] + B["review"]
s = a["summary"]
s["verification_runs"] = ran
s["excluded_setup"] = B["setup_abort"]
s["excluded_note"] = B["note"]
s["bucket"] = B
s["raw_pass_pct"] = round(100 * B["pass"] / ran)
s["eff_pass_pct"] = round(100 * (B["pass"] + B["handling"]) / ran)
# per-test verdicts (for the funnel "passed critical scenarios" bar)
s["verdict_pass"] = vd["pass"]
s["verdict_handling"] = vd["handling"]
s["verdict_fail"] = vd["fail"]
s["verdict_review"] = vd["review"]

json.dump(a, open("adrian-report.json", "w"), indent=0)
print("buckets:", B)
print("verification_runs:", ran, "| raw:", s["raw_pass_pct"], "eff:", s["eff_pass_pct"])
print("test verdicts:", vd)
print("effective passed tests (pass+handling):", vd["pass"] + vd["handling"])
