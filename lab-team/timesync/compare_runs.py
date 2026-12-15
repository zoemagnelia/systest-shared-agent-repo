#!/usr/bin/env python3
# Lab-agnostic streaming comparison of N timesync_pulse50.js runs (baseline + fixA + fixB ...).
# Pure stdlib, one streaming pass per file (Welford running mean/variance; no row storage except the per-pulse spread
# needs only the current row) -> safe on any size and on boxes without pandas. Mirrors timesync_offsets.py: offsets in
# microseconds, population std (pstdev), lab-agnostic, plain-text tables.
#
# Input: per-pulse CSVs written by timesync_pulse50.js:  wall_utc,epoch_ms,<LRU>_ns,<LRU>_ns,...,flags
#        (<LRU>_ns = that LRU's rising edge minus the REFERENCE channel's rising edge, ns; the reference itself has no column)
#
# Usage:
#   compare_runs.py baseline=results/base.csv fixA=results/a.csv fixB=results/b.csv
#   compare_runs.py base.csv a.csv b.csv                      # unlabelled -> labels from the file names; FIRST file = baseline
#   compare_runs.py ... --baseline fixA                       # pick another baseline label
#   compare_runs.py ... --min-n 50 --skip-flagged --csv out.csv
#
# Reading the numbers: mean_us = per-LRU offset vs the reference (|mean| closer to 0 = better aligned); std_us = jitter
# (smaller = better). A delta is negative when the first-named build has the smaller value. '*' marks a change bigger than
# 2 standard errors, where the SE comes from --block (default 50) pulse blocks so slow wander is included; with < 4 blocks it
# falls back to the naive (optimistic) SE. Even so, run the baseline TWICE and compare the two: that is the real noise floor.
# All runs MUST use the same reference channel and the same lab/rig.
import sys, math, argparse, os

ap = argparse.ArgumentParser(description="Compare N timesync_pulse50 CSV runs (baseline + fixes), per LRU.")
ap.add_argument("runs", nargs="+", help="label=FILE.csv (or just FILE.csv; label = file name). First run = baseline unless --baseline.")
ap.add_argument("--baseline", default=None, help="label of the baseline run (default: first on the command line)")
ap.add_argument("--min-n", type=int, default=20, help="an LRU needs >= this many valid pulses in EVERY run to enter the verdict (default 20)")
ap.add_argument("--skip-flagged", action="store_true", help="ignore rows that carry flags other than 'disc' (MISS:*, samples-fallback, refN=*)")
ap.add_argument("--block", type=int, default=50, help="pulses per block for the wander-aware standard errors (default 50 -> 10 blocks per 500-pulse run)")
ap.add_argument("--csv", default=None, help="also write the per-LRU comparison to this CSV file")
args = ap.parse_args()


class Acc(object):
    """running mean/std (Welford) + per-block means/stds so the standard errors include slow wander (successive pulses are NOT independent)"""
    __slots__ = ("n", "mean", "m2", "lo", "hi", "bn", "bmean", "bm2", "bmeans", "bstds")

    def __init__(self):
        self.n = 0; self.mean = 0.0; self.m2 = 0.0; self.lo = None; self.hi = None
        self.bn = 0; self.bmean = 0.0; self.bm2 = 0.0; self.bmeans = []; self.bstds = []

    def add(self, x):
        self.n += 1
        d = x - self.mean
        self.mean += d / self.n
        self.m2 += d * (x - self.mean)
        self.lo = x if self.lo is None or x < self.lo else self.lo
        self.hi = x if self.hi is None or x > self.hi else self.hi
        self.bn += 1
        d = x - self.bmean
        self.bmean += d / self.bn
        self.bm2 += d * (x - self.bmean)
        if self.bn >= args.block:
            self.bmeans.append(self.bmean); self.bstds.append(math.sqrt(self.bm2 / self.bn))
            self.bn = 0; self.bmean = 0.0; self.bm2 = 0.0

    def std(self):
        return math.sqrt(self.m2 / self.n) if self.n > 1 else 0.0       # population std, like timesync_offsets.py

    @staticmethod
    def _se(vals):                      # standard error of the mean of block values (sample std / sqrt(blocks))
        k = len(vals); m = sum(vals) / k
        return math.sqrt(sum((v - m) ** 2 for v in vals) / (k - 1)) / math.sqrt(k)

    def se_mean(self):
        if len(self.bmeans) >= 4:
            return self._se(self.bmeans)
        return self.std() / math.sqrt(self.n) if self.n > 1 else float("inf")     # too few blocks: naive (optimistic)

    def se_std(self):
        if len(self.bstds) >= 4:
            return self._se(self.bstds)
        return self.std() / math.sqrt(2.0 * (self.n - 1)) if self.n > 1 else float("inf")


def load(path):
    """one streaming pass -> dict(lrus, acc{lru:Acc}, rows, used, flagged, skipped_flag, t0, t1)"""
    f = open(path, "r", buffering=1 << 20)
    header = None
    for line in f:
        s = line.strip()
        if s and not s.startswith("#"):
            header = [h.strip() for h in s.split(",")]
            break
    if not header or header[:2] != ["wall_utc", "epoch_ms"] or header[-1] != "flags":
        sys.exit("ERROR: %s: not a timesync_pulse50.js CSV (header must be wall_utc,epoch_ms,<LRU>_ns...,flags; got: %s)" %
                 (path, ",".join(header or [])[:120]))
    cols = []
    for i in range(2, len(header) - 1):
        h = header[i]
        if not h.endswith("_ns"):
            sys.exit("ERROR: %s: unexpected column '%s' (expected <LRU>_ns)" % (path, h))
        cols.append((h[:-3], i))
    acc = dict((n, Acc()) for n, _ in cols)
    rows = used = flagged = skipped = 0
    t0 = t1 = None
    for line in f:
        line = line.rstrip("\n")
        if not line or line[0] == "#":
            continue
        p = line.split(",")
        if len(p) != len(header):
            continue                                   # truncated last line (e.g. killed run) -> ignore
        rows += 1
        fl = p[-1].strip()
        real = [t for t in fl.split() if t != "disc"]
        if real:
            flagged += 1
            if args.skip_flagged:
                skipped += 1
                continue
        try:
            ts = int(p[1])
        except ValueError:
            ts = None
        if ts is not None:
            t0 = ts if t0 is None else min(t0, ts)
            t1 = ts if t1 is None else max(t1, ts)
        used += 1
        for n, i in cols:
            c = p[i]
            if c != "":
                try:
                    acc[n].add(float(c) / 1000.0)      # ns -> us
                except ValueError:
                    pass
    f.close()
    return {"lrus": [n for n, _ in cols], "acc": acc, "rows": rows, "used": used, "flagged": flagged, "skipped": skipped, "t0": t0, "t1": t1}


# ---- parse the run list ----
runs = []
for spec in args.runs:
    if "=" in spec and not os.path.exists(spec):
        lab, path = spec.split("=", 1)
    else:
        lab, path = os.path.basename(spec), spec
    if not os.path.isfile(path):
        sys.exit("ERROR: file not found: %s" % path)
    if lab in [r[0] for r in runs]:
        sys.exit("ERROR: duplicate label '%s'" % lab)
    runs.append((lab, path))
if len(runs) < 2:
    sys.exit("ERROR: give at least 2 runs (baseline + one more)")
labels = [r[0] for r in runs]
base = args.baseline if args.baseline else labels[0]
if base not in labels:
    sys.exit("ERROR: --baseline '%s' is not one of %s" % (base, ", ".join(labels)))
labels.remove(base)
labels.insert(0, base)                                  # baseline first
paths = dict(runs)
data = dict((lab, load(paths[lab])) for lab in labels)
others = labels[1:]

# ---- run overview ----
print("RUNS (baseline = %s)" % base)
print("%-14s %7s %7s %5s %8s %8s  %s" % ("label", "rows", "used", "LRUs", "flagged", "span_s", "file"))
for lab in labels:
    d = data[lab]
    span = ("%.0f" % ((d["t1"] - d["t0"]) / 1000.0)) if d["t0"] is not None else "?"
    print("%-14s %7d %7d %5d %8d %8s  %s" % (lab, d["rows"], d["used"], len(d["lrus"]), d["flagged"], span, paths[lab]))
if args.skip_flagged:
    print("(--skip-flagged: flagged rows excluded from the statistics)")

# ---- align LRU columns ----
allset = []
for lab in labels:
    for n in data[lab]["lrus"]:
        if n not in allset:
            allset.append(n)
common = [n for n in allset if all(n in data[lab]["acc"] for lab in labels)]
partial = [n for n in allset if n not in common]
print("\nLRU columns: %d in every run, %d in only some runs" % (len(common), len(partial)))
if partial:
    for n in partial:
        have = [lab for lab in labels if n in data[lab]["acc"]]
        miss = [lab for lab in labels if n not in data[lab]["acc"]]
        print("  %-10s present in: %-30s MISSING in: %s" % (n, ",".join(have), ",".join(miss)))
    missing_sets = [frozenset(n for n in allset if n not in data[lab]["acc"]) for lab in labels]
    if len(set(s for s in missing_sets if s)) > 1:
        print("  WARNING: different runs lack DIFFERENT LRUs - they may have used different REFERENCE channels (the reference has no column). "
              "Offsets are only comparable if every run used the same reference.")
    print("  (partial LRUs are shown below where they exist but are excluded from the verdict)")

valid = [n for n in common if all(data[lab]["acc"][n].n >= args.min_n for lab in labels)]
thin = [n for n in common if n not in valid]
if thin:
    print("  excluded from verdict (n < %d in some run): %s" % (args.min_n, ", ".join(thin)))


def A(lab, n):
    return data[lab]["acc"].get(n)


def sig(a, b, kind):
    """is a - b bigger than 2 combined standard errors?"""
    if a is None or b is None or a.n < 2 or b.n < 2:
        return False
    if kind == "mean":
        se = math.sqrt(a.se_mean() ** 2 + b.se_mean() ** 2); d = a.mean - b.mean
    else:
        se = math.sqrt(a.se_std() ** 2 + b.se_std() ** 2); d = a.std() - b.std()
    return abs(d) > 2.0 * se


pairs = [(o, base) for o in others]                                       # fix - baseline
for i in range(len(others)):
    for j in range(i + 1, len(others)):
        pairs.append((others[i], others[j]))                              # fixA - fixB


def table(kind):
    ttl = "MEAN OFFSET vs reference (us)  [|mean| nearer 0 = better aligned]" if kind == "mean" else "JITTER = std (us)  [smaller = better]"
    print("\n" + "=" * 100)
    print(ttl)
    print("=" * 100)
    hdr = "%-10s" % "LRU"
    for lab in labels:
        hdr += "%11s" % lab[:10]
    for a, b in pairs:
        hdr += "%16s" % (("%s-%s" % (a, b))[:15])
    print(hdr)
    out = []
    for n in allset:
        line = "%-10s" % n
        cells = [n]
        for lab in labels:
            x = A(lab, n)
            v = (x.mean if kind == "mean" else x.std()) if x is not None and x.n else None
            line += "%11s" % ("%.3f" % v if v is not None else "-")
            cells.append("" if v is None else "%.3f" % v)
        for a, b in pairs:
            x, y = A(a, n), A(b, n)
            if x is None or y is None or not x.n or not y.n:
                line += "%16s" % "-"; cells.append(""); continue
            d = (x.mean - y.mean) if kind == "mean" else (x.std() - y.std())
            line += "%15.3f%s" % (d, "*" if sig(x, y, kind) else " ")
            cells.append("%.3f" % d)
        print(line + ("   (partial)" if n in partial else ""))
        out.append(cells)
    return out


t_mean = table("mean")
t_std = table("std")
print(("\n('*' = difference larger than 2 standard errors (SE from %d-pulse blocks, wander-aware; < 4 blocks -> naive SE). A delta A-B is NEGATIVE when A has the smaller value. "
       "For the mean table a negative delta only means 'more negative offset', so also read |mean| in the verdict below.)") % args.block)

# ---- verdict ----
print("\n" + "=" * 100)
print("VERDICT (over the %d LRUs present in every run with n >= %d)" % (len(valid), args.min_n))
print("=" * 100)
if not valid:
    print("No LRU is common to all runs with enough pulses - nothing to compare.")
else:
    def avg(lab, f):
        return sum(f(A(lab, n)) for n in valid) / float(len(valid))
    print("%-14s %14s %16s %14s %14s" % ("build", "avg_jitter_us", "avg_|offset|_us", "jitter_wins", "offset_wins"))
    jw = dict((lab, 0) for lab in labels); ow = dict((lab, 0) for lab in labels)
    per_lru = []
    for n in valid:
        bj = min(labels, key=lambda l: A(l, n).std())
        bo = min(labels, key=lambda l: abs(A(l, n).mean))
        jw[bj] += 1; ow[bo] += 1
        per_lru.append((n, bj, bo))
    for lab in labels:
        print("%-14s %14.3f %16.3f %14d %14d%s" % (lab, avg(lab, lambda a: a.std()), avg(lab, lambda a: abs(a.mean)), jw[lab], ow[lab],
                                                  "   <- baseline" if lab == base else ""))
    bj_lab = min(labels, key=lambda l: avg(l, lambda a: a.std()))
    bo_lab = min(labels, key=lambda l: avg(l, lambda a: abs(a.mean)))

    def vs_base(lab, kind):
        better = worse = 0
        for n in valid:
            x, y = A(lab, n), A(base, n)
            if not sig(x, y, "std" if kind == "j" else "mean"):
                continue
            if kind == "j":
                bt = x.std() < y.std()
            else:
                bt = abs(x.mean) < abs(y.mean)
            if bt: better += 1
            else: worse += 1
        return better, worse

    print("")
    for lab in others:
        jb, jwr = vs_base(lab, "j"); ob, owr = vs_base(lab, "o")
        print("%-14s vs %s: jitter significantly better on %d LRUs, worse on %d | |offset| significantly better on %d, worse on %d (of %d)" %
              (lab, base, jb, jwr, ob, owr, len(valid)))
    print("")

    def verdict(what, lab, f, kind):
        b = avg(base, f); v = avg(lab, f)
        if lab == base:
            print("%s: NO build beats the baseline overall (baseline avg %.3f us)." % (what, b))
        else:
            pct = (100.0 * (v - b) / b) if b else 0.0
            better, worse = vs_base(lab, kind)
            need = max(3, int(math.ceil(0.25 * len(valid))))
            tag = "CLEAR" if (better - worse) >= need else "NOT CLEAR - only %d LRUs significantly better vs %d worse (need a margin of >= %d): treat as noise" % (better, worse, need)
            print("%s: %s is best overall - avg %.3f us vs baseline %.3f us (%+.1f%%)  [%s]" % (what, lab, v, b, pct, tag))
    verdict("LOWEST JITTER ", bj_lab, lambda a: a.std(), "j")
    verdict("SMALLEST OFFSET", bo_lab, lambda a: abs(a.mean), "o")
    print("\nPer LRU (best build; '=' = tie within 0.001 us):")
    print("%-10s %-14s %-14s" % ("LRU", "lowest_jitter", "smallest_|offset|"))
    for n, bj, bo in per_lru:
        tj = [l for l in labels if abs(A(l, n).std() - A(bj, n).std()) < 0.001]
        to = [l for l in labels if abs(abs(A(l, n).mean) - abs(A(bo, n).mean)) < 0.001]
        print("%-10s %-14s %-14s" % (n, bj if len(tj) == 1 else "=", bo if len(to) == 1 else "="))
    print("\nCaveat: if the verdict margin is small versus the baseline-to-baseline repeat, it is noise. Run the baseline twice and compare them with this tool first.")

if args.csv:
    with open(args.csv, "w") as o:
        for ttl, tab in (("mean_us", t_mean), ("std_us", t_std)):
            o.write("# %s\n" % ttl)
            o.write("LRU," + ",".join(labels) + "," + ",".join("%s-%s" % p for p in pairs) + "\n")
            for r in tab:
                o.write(",".join(r) + "\n")
    print("\nwrote %s" % args.csv)
