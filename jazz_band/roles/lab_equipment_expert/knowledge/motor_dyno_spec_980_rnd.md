# 980 Motor Dyno ("R&D" dyno) Specifications (Joby) -- equipment reference; sibling of epu_dyno_spec_980.md

NAMING RULE (Zoe 2026-12-10): the 980 dynos are NOT the ITL dynos (similar hardware only). Keep this note lean.
JOBY CONFIDENTIAL -- keep on Joby infra; do not export.
Sources:
- Spec image supplied by Zoe 2026-12-08 (copy: knowledge/sources/motor_dyno_980_rnd.png).
- Aamod Raje Slack thread "Dyno Power + Current Maximums" (2025-12-11) and workbook "Dyno Power Limits.xlsx" (SharePoint PowertrainElectronicsTesting > Shared Documents > Test Capability [San Carlos]).
  Both were transcribed by the parent session (copy: knowledge/sources/dyno_power_limits_transcription.md). Dizzy did NOT open the workbook itself.
Verified against the image by Dizzy 2026-12-08. [CORR] marks differences.

## Spec table (verbatim)
| Parameter | R&D "980 Motor Dyno" | Production "980 EPU Dyno" (for contrast) |
|---|---|---|
| Design torque (EPU mounting, coupler) | 2000 Nm, SF>3 | 2000 Nm, SF>3 (SAME) |
| Max speed | 2700 rpm | 4000 |
| Min speed (inverter specs valid above) | 98 rpm | n/a |
| Continuous torque & power | 3581 Nm 98-700 rpm; 263 kW 700-2000 rpm | 1200 Nm 0-1100; 138 kW 1100-1300 |
| Inverter switching / overload | 3.8 kHz / 175% for 20 s | 7 kHz / 150% for 60 s |
| Inertia | 7.964 kg*m^2 | 1.011 |
| DC supply | 375 A @ 0-800 VDC, 1.5 kHz, overload 175% for 20 s (656.25 A) | 375 A @ 0-800 VDC, 1.5 kHz, 150%/60 s + 180%/3 s |
| Regen | 237 kW to 480 V grid, 150%/60 s, 4 kHz | 138 kW, 150%/60 s, 5.5 kHz |

Chart: Cont "375A / -262 to +263 kW"; Overload "656A / -459 to +459 kW".
- [CORR/added] The power-limit corner is at ~700 V (263 kW / 375 A), versus ~736 V on production.
- At 800 V the limit is ~329 A continuous and ~574 A overload.

## Operating points (image)
| Condition | Dur s | Nm | rpm | EPU out kW | EPU in kW | Min DC V | EPU max DC A | Max dyno out kW | Max PS in kW | Max PS DC A |
|---|---|---|---|---|---|---|---|---|---|---|
| OEI30 | 20 | 1800 | 1240 | 233.747 | 263.7466 | 560 | 470.9762 | 460.25 | 460.25 | 656.25 |
| OEI30 | 30 | 1800 | 1240 | 233.747 | 263.7466 | 560 | 470.9762 | Unknown | Unknown | Unknown |
| OEI60 | 60 | 1583 | 1240 | 205.567 | 235.5672 | 520 | 453.0138 | Unknown | Unknown | Unknown |
| Continuous | inf | 900 | 800 | 75.4021 | 105.4021 | 470 | 224.2599 | 263 | 263 | 375 |

Continuous row (Zoe 2026-12-10): images (2025-12) 900 / 75.4 / 105.4 / 224.26; workbook (newer, rev 2026-03-17) 919 / 77.0 / 107.0 / 227.6 (both sheets).

## Workbook notes (transcribed; not independently verified)
- Formulas: kW = T*rpm/9.5488/1000; EPU in = out + 30 kW; EPU DC A = in/MinV; supply A = 375 x overload factor (1.5 production, 1.75 R&D).
- Production sheet sweeps OEI30 Min DC V 680->510: EPU DC current 471 A @560 V -> 517 A @510 V, all within 562.5 A.
- Aamod: within limits for all tests except OEI30 on the PRODUCTION dyno, which is a dyno-MOTOR limit (the 30 s rating is unknown; assumed equal to the 60 s rating).
  The R&D dyno publishes only a 20 s rating (1.4x the 30 s need).

## Where these dynos are (Dizzy, 2026-12-08)
- Both are "980" San Carlos test-capability dynos. main.tdms.properties_file has separate locations:
  '980', '980 Dyno', '980 Cell Lab', '980 OTS3', '980 SiC Test Stand', '980 bearing test lab'. These are distinct from 'ITL-Marina'.
- The 980-style unico__motor / unico__power__supply TDMS groups are absent from ITL files (als_common.md).
- => NEITHER sheet is established as the ITL (Marina) STA 1/3/6 EPU dyno spec. See dynos.md "ITL rating evidence".
