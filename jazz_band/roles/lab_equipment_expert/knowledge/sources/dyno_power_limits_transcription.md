# Dyno Power + Current Maximums (Aamod Raje thread) + Dyno Power Limits.xlsx

Source: Joby Slack thread by Aamod Raje (aamod.raje@joby.aero), 2025-12-11, "Dyno Power + Current Maximums." References SharePoint `Dyno Power Limits.xlsx` (site PowertrainElectronicsTesting → Shared Documents/Test Capability [San Carlos]) and two spec images. Supplied by Zoe 2026-12-08. JOBY CONFIDENTIAL — keep on Joby infra / host only; do not export.

## Thread takeaways (Aamod)
- He built the sheet to settle confusion on max dyno capability, overlaying current EPU ratings test points on the dyno limits.
- "We are probably within the power limits for all but 1 test."
  - The 1 exception: **OEI30 on the production dyno — a DYNO MOTOR SIDE limitation, not the power supply.** The production dyno's 30 s rating is unknown; he assumed it equals the 60 s rating (arguable).
  - "Probably" because the R&D dyno only publishes a 20 s rating (not 30 s/60 s). That 20 s rating is 1.4× the 30 s requirement.

## There are TWO different dynos — do not conflate them

### A) 980 Production EPU Dyno  (image 1; already filed as epu_dyno_spec_980.md)
- Dyno motor: 1200 Nm 0–1100 rpm, 138 kW 1100–1300 rpm; max 4000 rpm; inertia 1.011 kg·m²; inverter 7 kHz.
- Inverter overload: 150% for 60 s.
- DC supply: 375 A @ 0–800 VDC; switching 1.5 kHz; overload 150% for 60 s AND 180% for 3 s.
- Regen: 138 kW to 480 V grid; overload 150%/60 s; switching 5.5 kHz.
- DC supply chart: Cont 375 A / 276 kW; Overload 563 A / 414 kW (= 1.5×375 = 562.5 A). Corner is a power limit (276/414 kW ≈ 736 V), so full current only to ~736 V.
- Design torque 2000 Nm, SF >3.

### B) 980 Motor Dyno — the "R&D" dyno  (image 2; NEW — image saved alongside this file)
- Dyno motor: 3581 Nm 98–700 rpm, 263 kW 700–2000 rpm; max 2700 rpm; MIN speed 98 rpm (inverter specs valid above this); inertia 7.964 kg·m²; inverter 3.8 kHz.
- Inverter overload: 175% for 20 s.
- DC supply: 375 A @ 0–800 VDC; switching 1.5 kHz; overload 175% for 20 s.
- Regen: 237 kW to 480 V grid; overload 150%/60 s; switching 4 kHz.
- DC supply chart: Cont 375 A / −262 to +263 kW; Overload 656 A / −459 to +459 kW (= 1.75×375 = 656.25 A).
- Design torque 2000 Nm, SF >3.

Big differences: R&D dyno is a much larger-torque, higher-inertia machine (3581 Nm cont vs 1200), lower max speed (2700 vs 4000), and a different overload profile (175%/20 s vs 150%/60 s + 180%/3 s; supply overload 656 A vs 563 A).

## Dyno Power Limits.xlsx — contents
Two sheets. Formulas: EPU output kW = Torque·RPM/9.5488/1000; EPU input = output + 30 kW loss; EPU Max DC Current = EPU input·1000 / Min DC Voltage; Max supply DC current = base × overload factor.

### Sheet "Production Dyno" (base rows)
| Condition | Dur (s) | Torque Nm | RPM | EPU out kW | EPU in kW | Min DC V | EPU Max DC A | Max Dyno Out kW | Max PS In kW | Max PS DC A |
|---|---|---|---|---|---|---|---|---|---|---|
| OEI30 | 30 | 1800 | 1240 | 233.7 | 263.7 | 560 | 471.0 | 207 | 414 | 562.5 |
| OEI60 | 60 | 1583 | 1240 | 205.6 | 235.6 | 520 | 453.0 | 207 | 414 | 562.5 |
| Continuous | inf | 919 | 800 | 77.0 | 107.0 | 470 | 227.6 | 138 | 276 | 375 |

Plus OEI30/OII30 voltage sweeps (Min DC V 680→510): EPU Max DC Current rises as voltage drops — 471 A @560 V up to 517 A @510 V (OEI30, 1240 rpm). Max supply DC current is constant 562.5 A (= 1.5×375) across all OEI rows. So the 562.5 A overload supply covers the OEI30 EPU current demand down to ~510 V.

### Sheet "R&D Dyno"
| Condition | Dur (s) | Torque Nm | RPM | EPU out kW | EPU in kW | Min DC V | EPU Max DC A | Max Dyno Out kW | Max PS In kW | Max PS DC A |
|---|---|---|---|---|---|---|---|---|---|---|
| OEI30 | 20 | 1800 | 1240 | 233.7 | 263.7 | 560 | 471.0 | 460.25 | 460.25 | 656.25 |
| OEI30 | 30 | 1800 | 1240 | 233.7 | 263.7 | 560 | 471.0 | Unknown | Unknown | Unknown |
| OEI60 | 60 | 1583 | 1240 | 205.6 | 235.6 | 520 | 453.0 | Unknown | Unknown | Unknown |
| Continuous | inf | 919 | 800 | 77.0 | 107.0 | 470 | 227.6 | 263 | 263 | 375 |

R&D overload factor 1.75× (vs production 1.5×); 30 s/60 s ratings are genuinely "Unknown" on the R&D dyno.
