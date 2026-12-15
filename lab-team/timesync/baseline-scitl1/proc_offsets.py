#!/usr/bin/env python3
# Streaming LRU sync-offset analyzer for WaveForms Logic CSV exports.
# Pure stdlib, one pass, minimal RAM -> safe on multi-GB files.
import sys, statistics

path = sys.argv[1] if len(sys.argv) > 1 else "/home/itl.service/Downloads/timesync_1MHz_test.csv"
ref = "VNC1"
targets = ["VNC1", "BCDM3", "VNC2", "BCMD1", "BCDM4", "VNC3"]
MATCH_WINDOW_S = 0.1  # associate a channel edge with a ref edge if within 100 ms

def resolve(name, header):
    if name in header:
        return name
    alt = {"BCMD1": "BCDM1", "BCDM1": "BCMD1"}
    if name in alt and alt[name] in header:
        return alt[name]
    return None

f = open(path, "r", buffering=1 << 20)

header = None
for line in f:
    if line.startswith("#"):
        continue
    stripped = line.strip()
    if not stripped:            # skip the blank line between comments and header
        continue
    header = [h.strip() for h in stripped.split(",")]
    break

print("Header columns:", header)
cols = []            # (label, column_index)
for name in targets:
    real = resolve(name, header)
    if real is None:
        print("WARN: column not found for", name)
    else:
        cols.append((name, header.index(real)))
print("Using columns:", cols)

if ref not in [c[0] for c in cols]:
    print("ERROR: reference channel", ref, "not found. Aborting.")
    sys.exit(1)

prev = {name: "0" for name, _ in cols}
edges = {name: [] for name, _ in cols}

nrows = 0
for line in f:
    if not line or line[0] == "#":
        continue
    parts = line.split(",")
    try:
        t = float(parts[0])
    except (ValueError, IndexError):
        continue
    for name, idx in cols:
        if idx < len(parts):
            cur = parts[idx].strip()
            if prev[name] == "0" and cur == "1":
                edges[name].append(t)
            prev[name] = cur
    nrows += 1

f.close()
print("\ndata rows:", nrows)
for name, _ in cols:
    print("  {:8s} {} rising edges".format(name, len(edges[name])))

# For every reference pulse, find each channel's nearest edge within the window.
per_lru = {name: [] for name, _ in cols}
spreads = []
for te in edges[ref]:
    row = {}
    for name, _ in cols:
        best = None
        bd = MATCH_WINDOW_S
        for x in edges[name]:
            d = x - te if x >= te else te - x
            if d < bd:
                bd = d
                best = x
        if best is not None:
            off = (best - te) * 1e6  # microseconds
            row[name] = off
            per_lru[name].append(off)
    if len(row) == len(cols):
        vals = list(row.values())
        spreads.append(max(vals) - min(vals))

print("\n{:8s}{:>5}{:>11}{:>10}{:>10}{:>10}".format("LRU", "n", "mean_us", "std_us", "min_us", "max_us"))
for name, _ in cols:
    v = per_lru[name]
    if v:
        m = statistics.mean(v)
        s = statistics.pstdev(v) if len(v) > 1 else 0.0
        print("{:8s}{:5d}{:11.3f}{:10.3f}{:10.3f}{:10.3f}".format(name, len(v), m, s, min(v), max(v)))

if spreads:
    print("\nPer-pulse worst-case spread (us): mean={:.2f}  min={:.2f}  max={:.2f}  over {} pulses".format(
        statistics.mean(spreads), min(spreads), max(spreads), len(spreads)))
