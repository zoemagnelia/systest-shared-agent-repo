---
name: scitl1-fc-network-bringup-race
description: SCITL1 multihost MDC flight-critical NICs flaky on power-cycle → configure_simulations aborts bring-up; not a cable/rename
metadata:
  node_type: memory
  type: reference
  originSessionId: ce99b6d9-12e0-4de7-bb42-b06e67b8e234
  modified: 2026-12-01T02:10:22.345Z
---

On SCITL1 multihost BDD runs (preset mode_2e_inhabited_multihost_staticARP), bring-up intermittently aborts at `configure_simulations` with `LauncherApiError: Network assignment errors should be corrected prior to configuring: ['Network FlightCriticalNetworkBlue is connected to interface enpXsYfZ which is DOWN!']`.

The MDCs carry FlightCriticalNetwork Blue/Green: **mdc1-scitl1 10.1.186.67** = enp5s0f0 (Blue) / enp5s0f1 (Green); **mdc2-scitl1 10.1.186.68** = enp3s0f0 (Blue) / enp3s0f1 (Green). sim-daemon `/var/lib/sim-daemon/network_interface_assignments.json` maps these correctly.

**Root cause = a carrier race, NOT a cable or a rename.** On a cold power-cycle the far end comes up slowly/intermittently; the automated `configure_simulations` check reads NIC carrier immediately and aborts before the link establishes. Proof: assignments are correct (not the rename bug [[sim-pc-nic-rename-flight-critical]]); and when the lab is powered manually in 2e all four links read `operstate=up carrier=1`. The holdout is **mdc2 enp3s0f0 (Blue, MAC 98:b7:85:20:d2:8c)** — observed progression across attempts was 0/4 → 3/4 → 4/4 up. A run only succeeds when all four win the power-cycle lottery in time (bring-up ~372s).

Check carrier with: `cat /sys/class/net/<if>/carrier` and `ip -br link` on each MDC (ssh joby@.67/.68 from the box/sim). Fix directions: (a) add a carrier-wait/retry on the FC interfaces before `configure_simulations` (automation-side, reliable); (b) chase why mdc2 Blue's far-end is slow to power up. Surfaced during the s4sysv_10623 / s4sysv_10566 (AVX-15281) repro work for Paulette Pérez.
