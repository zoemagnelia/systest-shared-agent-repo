#!/usr/bin/env python3
"""Extract injection/execution time windows + channel tokens from Polarion test
STEP RESULT comments (via pylero). This is Duke's STANDARD method for execution
time -- the record-level `executed` timestamp is NOT the real execution/injection
time (seen 18-27h off) and must not be used for time. Auth from env
(POLARION_URL/REPO/PROJECT/TOKEN). Usage:
    extract_times.py "<Test Run Id>" PROJECT CASE1 CASE2 ...
If no cases are given, dumps all. Times are lab-local (PST); add 8h for UTC."""
import os, re, sys
from collections import defaultdict
from pylero.test_run import TestRun

run_id = sys.argv[1]
project = sys.argv[2]
targets = set(sys.argv[3:]) or None

TIME = re.compile(r'\b(\d{2}:\d{2}(?::\d{2})?)\b')
# Accept both MMDDYYYY and YYYYMMDD 8-digit runs, and dashed/slashed forms.
DATE8 = re.compile(r'\b(\d{8})\b')
DATE_SEP = re.compile(r'\b(\d{1,4})[-/](\d{1,2})[-/](\d{1,4})\b')
CHAN = re.compile(r'\b(e[1-6][ABab]|RV[1-6]|R[1-6]|A[1-4]|Tilt[1-6]|VP[1-6]|Vp[1-6])\b')


def clean(s):
    return re.sub(r'<[^>]+>', ' ', s or '')


def norm_date(text, fallback):
    """Return YYYY-MM-DD from the first plausible date token, trying both
    MMDDYYYY and YYYYMMDD orders; fall back to the record executed date."""
    m = DATE8.search(text)
    if m:
        d = m.group(1)
        a, b, c, y4a = d[:2], d[2:4], d[4:], d[:4]
        # YYYYMMDD if the first four look like a year
        if 2020 <= int(y4a) <= 2035:
            yyyy, mm, dd = d[:4], d[4:6], d[6:]
            if 1 <= int(mm) <= 12 and 1 <= int(dd) <= 31:
                return "%s-%s-%s" % (yyyy, mm, dd)
        # else MMDDYYYY
        mm, dd, yyyy = d[:2], d[2:4], d[4:]
        if 1 <= int(mm) <= 12 and 1 <= int(dd) <= 31 and 2020 <= int(yyyy) <= 2035:
            return "%s-%s-%s" % (yyyy, mm, dd)
    m = DATE_SEP.search(text)
    if m:
        g1, g2, g3 = m.group(1), m.group(2), m.group(3)
        if len(g1) == 4:  # YYYY-MM-DD
            return "%s-%02d-%02d" % (g1, int(g2), int(g3))
        if len(g3) == 4:  # MM-DD-YYYY
            return "%s-%02d-%02d" % (g3, int(g1), int(g2))
    return str(fallback or "")[:10]


tr = TestRun(run_id, project_id=project)
byc = defaultdict(list)
for rec in tr.records:
    tc = rec.test_case_id
    if not tc:
        continue
    if targets and tc not in targets:
        continue
    byc[tc].append(rec)

for tc in sorted(byc):
    for i, rec in enumerate(byc[tc]):
        steps = rec.test_step_results or []
        text = " ".join(clean(getattr(s, "comment", None)) for s in steps)
        times = TIME.findall(text)
        date = norm_date(text, getattr(rec, "executed", ""))
        chans = sorted(set(c.lower() for c in CHAN.findall(text)))
        start = times[0] if times else "-"
        end = times[-1] if times else "-"
        res = getattr(rec, "result", None) or "none"
        print("%s | iter %d | %s | date %s | %s -> %s | chans %s | steps=%d" % (
            tc, i, res, date, start, end, (",".join(chans) if chans else "-"), len(steps)))
