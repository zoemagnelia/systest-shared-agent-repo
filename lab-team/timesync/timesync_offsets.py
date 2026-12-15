#!/usr/bin/env python3
# Lab-agnostic streaming LRU PPS sync-offset analyzer for WaveForms Logic CSV exports.
# Pure stdlib, one streaming pass, minimal RAM (stores only rising-edge timestamps) -> safe on multi-GB files.
#
# Usage:
#   timesync_offsets.py CAPTURE.csv                         # auto-discover every pulsing channel
#   timesync_offsets.py CAPTURE.csv --ref VNC1              # pin the reference channel
#   timesync_offsets.py CAPTURE.csv --channels VNC1,BCDM3   # only these (faster on huge files)
#   timesync_offsets.py CAPTURE.csv --min-edges 20 --window 0.1
#
# Offsets are reported in microseconds, per LRU, relative to the reference channel's pulse.
import sys, statistics, argparse

ap = argparse.ArgumentParser(description="LRU PPS sync-offset analyzer (WaveForms Logic CSV).")
ap.add_argument("csv")
ap.add_argument("--ref", default=None,
                help="reference channel name; default = the pulsing channel with the most edges")
ap.add_argument("--channels", default=None,
                help="comma-separated channel names to track (skip auto-discovery; faster on multi-GB files)")
ap.add_argument("--min-edges", type=int, default=10,
                help="a channel needs >= this many rising edges to count as 'pulsing' (default 10)")
ap.add_argument("--window", type=float, default=0.1,
                help="match window in seconds: associate a channel edge with a ref edge if within this (default 0.1)")
args = ap.parse_args()

f = open(args.csv, "r", buffering=1 << 20)

# ---- find the header (skip '#' comment lines and the blank line WaveForms puts before it) ----
header = None
for line in f:
    if line.startswith("#"):
        continue
    s = line.strip()
    if not s:
        continue
    header = [h.strip() for h in s.split(",")]
    break
if not header:
    sys.exit("No header row found — is this a WaveForms Logic CSV export?")
print("Header columns:", header)

# column 0 is Time; every other column is a digital channel
all_chans = [(header[i], i) for i in range(1, len(header))]

if args.channels:
    wanted = [c.strip() for c in args.channels.split(",") if c.strip()]
    track = [(n, i) for n, i in all_chans if n in wanted]
    missing = [w for w in wanted if w not in [n for n, _ in track]]
    if missing:
        print("WARN: requested channels not in header:", ", ".join(missing))
else:
    track = all_chans  # auto-discover: watch them all

prev = {n: "0" for n, _ in track}
edges = {n: [] for n, _ in track}

nrows = 0
for line in f:
    if not line or line[0] == "#":
        continue
    parts = line.split(",")
    try:
        t = float(parts[0])
    except (ValueError, IndexError):
        continue
    for name, idx in track:
        if idx < len(parts):
            cur = parts[idx].strip()
            if prev[name] == "0" and cur == "1":   # rising edge
                edges[name].append(t)
            prev[name] = cur
    nrows += 1
f.close()

# ---- keep only channels that actually pulse ----
active = [(n, len(edges[n])) for n, _ in track if len(edges[n]) >= args.min_edges]
active.sort(key=lambda x: -x[1])
print("\ndata rows:", nrows)
print("Pulsing channels (>= {} rising edges):".format(args.min_edges))
for n, c in active:
    print("  {:10s} {} pulses".format(n, c))
flat = [n for n, _ in track if len(edges[n]) < args.min_edges]
if flat:
    print("Flat / ignored:", ", ".join(flat))
if not active:
    sys.exit("\nNo pulsing channels found — check DD wiring, channel labels, and that a capture actually ran.")

names = [n for n, _ in active]
ref = args.ref if args.ref else names[0]
if ref not in names:
    sys.exit("\nReference channel '{}' isn't pulsing. Pulsing channels: {}".format(ref, ", ".join(names)))
print("\nReference channel:", ref)

# ---- for each reference pulse, find each channel's nearest edge within the window ----
per = {n: [] for n in names}
spreads = []
for te in edges[ref]:
    row = {}
    for n in names:
        best, bd = None, args.window
        for x in edges[n]:
            d = x - te if x >= te else te - x
            if d < bd:
                bd, best = d, x
        if best is not None:
            off = (best - te) * 1e6  # microseconds
            row[n] = off
            per[n].append(off)
    if len(row) == len(names):
        vals = list(row.values())
        spreads.append(max(vals) - min(vals))

print("\n{:10s}{:>5}{:>11}{:>10}{:>10}{:>10}".format("LRU", "n", "mean_us", "std_us", "min_us", "max_us"))
for n in names:
    v = per[n]
    if v:
        m = statistics.mean(v)
        sd = statistics.pstdev(v) if len(v) > 1 else 0.0
        print("{:10s}{:5d}{:11.3f}{:10.3f}{:10.3f}{:10.3f}".format(n, len(v), m, sd, min(v), max(v)))

if spreads:
    print("\nPer-pulse worst-case spread (us): mean={:.2f}  min={:.2f}  max={:.2f}  over {} pulses".format(
        statistics.mean(spreads), min(spreads), max(spreads), len(spreads)))
