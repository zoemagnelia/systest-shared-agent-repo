# 980 Production EPU Dyno Specifications (Joby) -- equipment reference

NAMING RULE (Zoe 2026-12-10): the 980 dynos are NOT the ITL dynos (similar hardware only). Keep this note lean. OPEN, low priority: #26 functional mapping, #27 red cells, #28 max-speed unit.
JOBY CONFIDENTIAL -- keep on Joby infra; do not export.
Source: Joby spec sheet image supplied by Zoe 2026-12-08 (copy: knowledge/sources/epu_dyno_specs_980.png; original /tmp/1.png).
The transcription by the parent session (/tmp/epu_dyno_specs_980.md) was verified against the image by Dizzy on 2026-12-08. Corrections are marked [CORR].

## Spec table (verbatim from the image)
| Parameter | Value |
|---|---|
| Design Torque (EPU mounting, coupler, etc) | 2000 Nm w/ safety factor >3 |
| Dyno Motor Maximum Speed | 4000 [CORR: no unit printed; rpm assumed] |
| Dyno Motor Continuous Torque & Power | 1200 Nm from 0-1100 rpm; 138 kW from 1100-1300 rpm ("see next page for power curves": next page NOT supplied) |
| Dyno Motor Inverter Switching Frequency | 7 kHz |
| Dyno Motor Inverter Overload | 150% for 60 s |
| Dyno Motor Inertia | 1.011 kg*m^2 |
| DC Supply Capability | 375 A at 0-800 VDC |
| DC Supply Switching Frequency | 1.5 kHz |
| DC Supply Overload | 150% for 60 s; 180% for 3 s |
| Maximum Regen Power (Battery Pack > EPU > Dyno Motor > 480V Grid) | 138 kW |
| Regen Overload | 150% for 60 s |
| Regen Switching Frequency | 5.5 kHz |

## Operating points (verbatim; units row: sec, Nm, -, kW, kW, V, A, kW, kW, A)
| Condition | Dur s | Torque Nm | RPM | EPU out kW | EPU in kW (30 kW loss) | Min DC V | EPU max DC A | Max dyno out kW | Max PS input kW | Max PS DC A |
|---|---|---|---|---|---|---|---|---|---|---|
| OEI30 | 30 | 1800 | 1240 | 233.747* | 263.7466 | 560 | 470.9762 | 207* | 414 | 562.5 |
| OEI60 | 60 | 1583 | 1240 | 205.567 | 235.5672 | 520 | 453.0138 | 207 | 414 | 562.5 |
| Continuous | inf | 900 | 800 | 75.4021 | 105.4021 | 470 | 224.2599 | 138 | 276 | 375 |
Continuous row (Zoe 2026-12-10): images (2025-12) 900 / 75.4 / 105.4 / 224.26; workbook (newer, rev 2026-03-17) 919 / 77.0 / 107.0 / 227.6.
*[CORR] Printed in RED in the source (the sheet does not say why). Likely because the OEI30 EPU output (233.7 kW) exceeds the dyno's 207 kW overload output (INFERRED).
Arithmetic checks (Dizzy): T*rpm*2pi/60 matches the EPU out column; EPU max DC A = EPU in / min DC V; 207 = 1.5 x 138; PS input kW = 2 x dyno out kW;
PS DC A = PS kW / 736 V (276/375 = 414/562.5 = 736 V).

## DC Supply Capability chart
V (0-900) vs I (-800..+800 A). Symmetric, i.e. it sources and sinks.
- Blue "Cont. (375A / 276 kW)": vertical current limit at +/-375 A up to ~735 V; then a DIAGONAL to 800 V at ~+/-350 A; flat 800 V cap.
- Red dashed "Overload (563A / 414 kW)": the same shape at ~+/-563 A.
- [CORR] The corners are not "rounded". They are the POWER limit (276 / 414 kW = 375 / 563 A x ~736 V).
  So full current is available only up to ~736 V. At 800 V the limit is ~345 A continuous and ~518 A overload.
- 180%/3 s (= 675 A) is NOT drawn on the chart. 675 A is derived from the table only.

## What it maps to (assessment; see unico_cabinets.md)
- Functional mapping to the ITL Unico line-up (INFERRED, not confirmed):
  - "DC Supply" (0-800 VDC, +/-A, 1.5 kHz) ~ Unico battery-port DC-DC (806836.141 Battery Simulator-Tester, "Batt Sim 2/4").
  - "Regen ... to 480 V grid" ~ Unico DC-Link regenerative unit (805651.571).
  - "Dyno motor inverter" ~ Unico dyno drive.
- The sheet's columns size the DC supply against EPU DC demand (min DC V, EPU max DC A). It is therefore the EPU-side supply/emulator, not the dyno motor's supply (INFERRED).
- NOT established that the "980 Production EPU Dyno" stand is the ITL stand, or that ITL Batt Sim 2 is this hardware/rating.
  Neither Unico manual gives numeric ratings (all factory/site setups) and neither mentions a 150%/60 s or 180%/3 s profile.
- ITL cross-check (if the same stand): the 17:34:00.8 PT event measured dyno torque 2149/2026/1782 Nm (STA1/3/6, TDMS).
  STA1/STA3 exceed the 2000 Nm design torque (SF>3, so a margin flag, not a failure).
