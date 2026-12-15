# Ornithology / BirdWatch — orientation

**Repo:** `git.na.joby.aero/Joby/Ornithology`  ·  **App:** BirdWatch  ·  **Default branch:** Main (v1.3.0.0)
**On the box:** `~/repos/git.na.joby.aero/Joby/Ornithology`  ·  **Lang:** LabVIEW (431 VIs, 60 .lvlib, 80 .ctl)
**Explainer page:** https://claude.ai/artifact/BYzfsWLvV8MCcR56PKdTAE

## What it is
A LabVIEW application that runs a **propulsion dyno test stand**: spin a motor/rotor on a dynamometer,
measure electrical power and vibration, keep it inside safe limits, record everything to TDMS.
"Ornithology / BirdWatch" — the *bird* is the propulsion unit under test; BirdWatch is the panel that watches it.

Built as a **plugin framework**, not a monolith. Each layer ships a TEMPLATE you copy to extend; the
`Generic Control` controller finds plugins through a common method interface, so the core stays untouched.

## The nine layers (top-level .lvlib)
| Layer | Role | Notables |
|---|---|---|
| Drivers | one per hardware device | DCS800 (ABB DC drive / dyno, Modbus-TCP, 1100 RPM limit), HIOKI3390 (power analyzer), LORD (MicroStrain vib/IMU), NI Task (NI-DAQ), HRR, LANscope, Watchdog, JOBY Backdoor |
| Controllers | orchestration | `Generic Control`: Load Settings, Start/Stop Monitoring·Recording·Scripting, Update, Exit |
| Features | behavior on the live stream | PID, Balance, Stop Conditions (safety), Data Aggregator, Script |
| Calculations | signal processing | speed & **nX** from tachometer, PSD limits, Butterworth/IIR filters, Beta matrix, scaling |
| Recorders | persist | TDMS Recorder |
| Loggers | event trail | System Logger |
| Screens | operator UI | Trends, FFT, Waveform, Digital Display, EPU Station, E-Stop, Balance, PID |
| Windows | window/screen-list mgmt | hosts the screens |
| Launchers | app startup | wires VI refs, brings it up |

## Signal flow
Hardware → Drivers (Modbus/VISA/NI-DAQmx) → Generic Control → Features + Calculations → Screens (live) + TDMS/logs (disk).

## Hardware it drives
- **DCS800** — ABB DC drive running the dyno motor over Modbus/TCP; Python deps `Dependencies/DCS800.py` (+ `DCS_LabVIEW.py` wrapper). 1100 RPM software limit.
- **HIOKI 3390** — power analyzer (V/A/W), vendor LabVIEW driver bundled.
- **LORD** — MicroStrain vibration/inertial sensors.
- **NI Task** — NI-DAQ analog/tach/digital.

## Branches (as cloned 2026-11-12)
Main (v1.3.0.0) · Develop · feature-hardstops · feature-rigging · Quarry · Minor_Updates.
Recent Main work: PID Feature + PID Screen fleshed out.

## How to extend
Copy the layer's template — `Driver Template`, `_Feature TEMPLATE`, `Calculation TEMPLATE`, `Recorder TEMPLATE`, `Screen TEMPLATE` — rather than editing the framework.

*Orientation current as of 2026-11-12. This is a distinct test-rig app, separate from the lab-automation fleet / S4SYSV stack.*
