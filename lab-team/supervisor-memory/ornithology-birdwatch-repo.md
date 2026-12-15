---
name: ornithology-birdwatch-repo
description: Ornithology/BirdWatch LabVIEW propulsion-dyno test-stand app cloned to the box; orientation doc + explainer
metadata:
  node_type: memory
  type: project
  originSessionId: 0fb767e4-d5e8-423b-9495-cf33ddbb7c20
  modified: 2026-11-13T23:16:55.961Z
---

**Repo:** `git.na.joby.aero/Joby/Ornithology` · **App:** BirdWatch · Main = v1.3.0.0. Cloned to the box ([[dev-box-systest-dev01]]) at `~/repos/git.na.joby.aero/Joby/Ornithology` on 2026-11-12 (gh credential helper: `gh auth setup-git --hostname git.na.joby.aero`, then HTTPS clone).

**What it is:** a LabVIEW app (431 VIs, 60 .lvlib) running a **propulsion/rotor dyno test stand** — spin a motor on a dynamometer, measure power + vibration, enforce stop conditions, record TDMS. Plugin-framework architecture, nine top-level libraries each with a copy-to-extend TEMPLATE: Drivers (DCS800 ABB drive/dyno Modbus-TCP 1100rpm, HIOKI3390 power analyzer, LORD MicroStrain vib, NI Task DAQ, Watchdog, JOBY Backdoor), Controllers (`Generic Control`), Features (PID, Balance, Stop Conditions, Data Aggregator, Script), Calculations (nX/tach speed, PSD limits, Butterworth/IIR filters, Beta matrix), Recorders (TDMS), Loggers, Screens (Trends/FFT/EPU Station/E-Stop), Windows, Launchers. DCS800 has Python deps under `Dependencies/`.

**Deliverables:** team orientation note at `~/lab-team/docs/ornithology-overview.md` (shared docs home, [[dashboard-tooling-docs]]); explainer artifact https://claude.ai/artifact/BYzfsWLvV8MCcR56PKdTAE; detailed reference artifact https://claude.ai/artifact/GQe1wJPzahZ6LWP9g3dKcP. Distinct test-rig app, separate from the lab-automation fleet / S4SYSV stack. Builds to `BirdWatch.exe` (+ installer) under LabVIEW RTE; sole author Tim Shields, last commit 2026-04-20 (v1.3.0.0).

**ITL deployment check (2026-11-12/13):** BirdWatch is NOT on the 3 ITL1 PCs — Sim (`joby@10.21.132.64`, Linux sim-itl1), Maint (`itl.service@10.21.132.202`, Linux maint-itl1), VeriStand (PXI target `10.21.128.130`, = `VERISTAND_IP` on maint). No birdwatch/ornithology/DCS800 anywhere; no process running. What the ITL runs instead = a SEPARATE repo **`Joby/Integration-Test-Lab`**, main app **"ITL Launch"** (`ITL Launch.lvproj`, author Yi Zhang) — VeriStand/PXI-driven, dyno = Kollmorgen/Siemens (`ActuatorDynoDrive`), NOT ABB DCS800; launched via `run_itl.py` on maint; last TDMS 2026-06-03 (not currently active). NOT cloned to the box yet.

**FUTURE DIRECTION (Rashad, 2026-11-13):** may use BirdWatch on the ITL to control "the backdoor" = the **inverter/motor backdoor**. BirdWatch's `Drivers/JOBY Backdoor` driver = motor control over UDP (Set Speed/Position/Current, PF Mode, Auto Max Speed, Clear Faults, Start/Stop, + tilt/blade-pitch angle math). The ITL already has its own `Backdoor_GUI_Launcher` on maint-itl1 (`~/Documents/lab-automation/Backdoor_GUI_Launcher/`, PyQt5 "Inverter Control Launcher", inverter addressing in its `config.yaml`, launched from GUI_launcher.py). Same target inverter, different front-end; BirdWatch would add synced monitoring + TDMS + Stop-Conditions. When pursued: run on maint-itl1 (Linux LabVIEW/RTE already present for ITL Launch; Backdoor driver is UDP-only, no DCS800 needed), match UDP endpoint to the ITL config.yaml, avoid both front-ends commanding the inverter at once.
