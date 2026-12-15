# timesync_pulse50.js — LRU PPS time-sync jitter tool

**Owner:** Gattuso (lab-operator)  ·  **Ticket:** lab-team#0w8d  ·  **Version:** v0.7 (2026-10-07)
**Lives on:** maint-scitl1 `~/timesync/timesync_pulse50.js` · dev box `~/lab-team/timesync/`
**Companion:** `compare_runs.py` (N-run per-LRU diff, on the box)

## One line
A WaveForms "Script tab" program (JavaScript, Qt6) that runs inside WaveForms on the maint PC
driving the Digital Discovery. On every ~1 Hz PPS pulse it grabs a tiny high-resolution snapshot,
measures how far each LRU edge sits from the reference LRU edge, and writes one CSV row per pulse.
Press Run → collect ~500 pulses (~8 min) → Stop → per-LRU jitter/offset table.

## Why it exists
The old streaming capture topped out at 10 us/sample and dropped samples under load, so it could
measure average *offset* but not real *jitter*. This tool does **triggered single-shot** capture
instead — a 4 ms window at **50 MHz (20 ns/sample)** fired on the reference rising edge — so there
is no sample loss and the resolution is fine enough to see jitter. The measurement tool had to exist
before any "did the sync fix help?" question could be answered.

## Core idea
- Arm the logic analyzer to trigger on a RISING edge of the reference LRU (`REF = "BCDM1"`).
- On each pulse, capture a 4 ms / 50 MHz buffer with the reference edge near centre.
- Find every LRU rising edge in that buffer, record `LRU_edge - REF_edge` in ns
  (positive = that LRU fired later than the reference).
- Re-arm, wait for the next pulse.

## Pipeline
1. **Setup** (`setupInstrument`) — Repeated mode, 50 MHz, 4 ms of samples, position 0, Normal trigger.
   Stale-trigger fix: set EVERY named channel to "Ignore" first, then only REF to "Rise" (changing
   the reference used to leave the old reference armed).
2. **Channel discovery** (`discover`) — the LRU list is NOT hardcoded. Captures the first 3 pulses and
   keeps a channel only if it has exactly one rising edge in all 3. Flat lines, clocks/noise, and
   intermittent lines are auto-excluded. This is why it ports across labs/wiring without relabeling.
3. **Pin de-dup** (`dedupeByPin`) — WaveForms renames ADD the new label without removing the old, so one
   physical pin shows up under several names (ghosts). Reads each channel `.Pin` and keeps one name per
   pin (newest), dropping aliases and anything on the reference pin.
4. **Two measurement paths, cross-checked** — a slow obvious "samples" path (full 0/1 array → rising
   indices → time) and a fast "events" path (WaveForms edge-event list). First 3 pulses run BOTH and
   must agree within tolerance; only then is the fast path trusted for the rest of the run. Trust but verify.
5. **Decoupled capture** — on the fast path each pulse (a) reads the edge arrays, (d) RE-ARMS immediately,
   then (b) computes offsets and (c) buffers the row. Re-arming before the math lets the ~1 s idle between
   pulses absorb slow computation/GC, so a slow row never costs the next pulse. Phase timers a/b/c/d are tracked.
6. **Hardened CSV** — WaveForms `writeLine()` OVERWRITES the file and `appendLine()` can write then throw.
   So: never writeLine for data rows, append in batches of 10, and after a throw check `getSize()` — if the
   bytes landed, do NOT retry (avoids duplicate rows); if not, keep them for the next flush.
7. **Summary** — per-LRU table (n, mean_us, **std_us = jitter**, min, max, miss), per-pulse worst-case spread,
   genuinely-skipped-pulse count (vs "late pickups" where nothing was lost), and phase-timing diagnostics.

## Config knobs (top of file)
| var | meaning |
|-----|---------|
| `REF` | reference LRU — "BCDM1" (steadiest line; everything measured relative to it) |
| `LRUS` | leave `[]` — auto-discovered |
| `RATE_HZ` | 50e6 → 20 ns resolution |
| `WINDOW_MS` | 4 ms capture window (widen if you see MISS flags) |
| `PULSES` | 500 ≈ 8 min; use 10 for a quick check |
| `OUT_DIR` | `~/timesync/results/` on the maint PC (must already exist — the File API has no mkdir) |

## Prereqs / gotchas
- Real Digital Discovery enumerated (NOT Demo); the SCITL1_TimeSync workspace loaded (that is where the
  channel names live). The DD only enumerates reliably on the MAINT PC (sim-PC USB port is flaky).
- One-time per maint PC: `mkdir -p ~/timesync/results`.
- WaveForms launch needs `qt6-qpa-plugins` installed + `DISPLAY=:1`.
- WaveForms Record needs trigger=Auto, position=0 (Normal/pre-trigger stalls at "prefill").
- `Logic.Channels[i]` is EMPTY in this build — channels are named properties (`Logic.Channels.BCDM1`).

## What it delivered (2026-10-07)
Baseline on `s4tc-v4-b177`, then a telem keep-out A/B (fixA WITH / fixB WITHOUT). Both tightened the fleet
from ~17 us jitter / 29 us offset to ~2.7 / 1.8 us across 22-23 LRUs — a tie. Kyle Cordes signed off.
Tickets zxne / sgfe / 0w8d closed. See the Mission Log entry on the dashboard.
