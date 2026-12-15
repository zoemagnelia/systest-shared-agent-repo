#!/usr/bin/env python3
# Transparent, auditable categorization of every b289 result cell BY MEANING.
# Rules are defined from what the text means, NOT to hit any target count.
import json
from collections import Counter, defaultdict

a = json.load(open("adrian-report.json"))
cells = []
for sid, t in a["tests"].items():
    for it in t.get("iters", []):
        cells.append(it["result"])

# A test only yields a feature verdict if it REACHED the fault-response verification.
# These markers mean the run aborted BEFORE that point (rig/sim/flight-phase failure):
SETUP = [
    "fault injection failed",   # the inject (trigger) step never fired
    "aren't triggering",        # CBITs/CAS/ISM never triggered -> inject failed
    "landing failed",           # flight-phase maneuver didn't complete
    "failure to transition to load mode",  # post-landing mode transition (teardown)
    "set airspeed failed",      # couldn't reach the test airspeed (get-to-condition)
    "sim monitor fault",        # sim infrastructure fault
    "timed out on baseline",    # baseline validity check timed out (pre-inject)
    "baseline validity",
]
# Cells that are a STEP NAME, not an outcome at all:
NOTES = ["set airspeed", "set airspeed, ism and time derivative step"]

def categorize(r):
    s = r.strip(); low = s.lower()
    if low.startswith("passes"):          return "PASS"
    if "handling limit" in low:           return "HANDLING"
    if any(k in low for k in SETUP):      return "SETUP_ABORT"
    if low in NOTES:                      return "NOTE"
    if low.startswith("keyerror"):        return "REVIEW"   # tooling error - genuinely ambiguous
    return "REAL_FAIL"

by = defaultdict(Counter)
for c in cells:
    by[categorize(c)][c] += 1

LABEL = {
    "PASS": "PASS  (verification ran & passed)",
    "HANDLING": "HANDLING-LIMIT  (P4 handling qualities; known sim/physical false-negative)",
    "REAL_FAIL": "REAL-FAIL  (verification ran & the feature failed)",
    "REVIEW": "REVIEW  (tooling/KeyError - ambiguous, needs a human)",
    "SETUP_ABORT": "SETUP-ABORT  (run never reached the verification - rig/sim/flight-phase)",
    "NOTE": "NOTE  (cell is a step description, not a result)",
}
order = ["PASS", "HANDLING", "REAL_FAIL", "REVIEW", "SETUP_ABORT", "NOTE"]
tot = {k: sum(by[k].values()) for k in order}

for k in order:
    print("\n### %s  = %d" % (LABEL[k], tot[k]))
    if k in ("REAL_FAIL", "REVIEW", "SETUP_ABORT", "NOTE"):
        for txt, n in by[k].most_common():
            print("   x%d  %s" % (n, txt[:80]))

ran = tot["PASS"] + tot["HANDLING"] + tot["REAL_FAIL"] + tot["REVIEW"]
excl = tot["SETUP_ABORT"] + tot["NOTE"]
print("\n==== SUMMARY ====")
print("all result cells in sheet         = %d" % len(cells))
print("  excluded (setup-abort + note)   = %d  -> not a feature verdict" % excl)
print("  verification-RAN denominator    = %d  (pass+handling+real-fail+review)" % ran)
print("raw pass       = %d/%d = %d%%" % (tot["PASS"], ran, round(100*tot["PASS"]/ran)))
print("effective pass = %d/%d = %d%%  (pass+handling)" % (tot["PASS"]+tot["HANDLING"], ran, round(100*(tot["PASS"]+tot["HANDLING"])/ran)))
print("\nreal-fails: %d confident + %d review(KeyError) = %d-%d" % (tot["REAL_FAIL"], tot["REVIEW"], tot["REAL_FAIL"], tot["REAL_FAIL"]+tot["REVIEW"]))
print("Adrian (independent manual): 186 iters, 151 pass / 22 handling / 13 fail, 93%% effective")
