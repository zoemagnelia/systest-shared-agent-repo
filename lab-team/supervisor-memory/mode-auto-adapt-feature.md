---
name: mode-auto-adapt-feature
description: "REFERENCE — software_update mode auto-adapt (2e/4c + inhabited/remote borrow, VSCG/radio remote borrow); the VSCG-in-air + voltage-droop corrections"
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-16T09:06:54.285Z
---

Shipped 2026-10-16 to lab-automation `main` (merge `4edb6d2`, fanned out to all 9 PCs). Kata `avyx` (closed). The shared `software_update.py` engine auto-detects the lab's power mode (4c real / 2e emulated) + flight config (inhabited/remote) from the sim preset and auto-adapts the load. Extends [[itl-software-update-project]] (kqtm) to all 2e/4c labs.

Two corrections from live testing worth NOT re-litigating:

1. **VSCG + dual radios load fine in AIR mode on scitl2 — maint-mode flip is RADIOS-ONLY (DualRadioGround).** I inferred (wrongly) that the real VSCG needs maintenance mode because it sits on netA-air (VSCG=192.168.144.132-134, radios=192.168.144.16-19, both on the 144.x net the maint PC jails off in air mode). Rashad tested: VSCGs came up and were reachable in air mode. The `vscg_lru_zynq` maint flip was committed then REVERTED (215b9f9). Only `radio_lru_zynq` gets `switch_network_mode('maint'/'air')`. Don't re-add it without a live failure proving it.

2. **Voltage droop across repeated runs is the VeriStand sim battery discharging under LRU load — NOT the PoDL push.** `podl_launcher_client` ECHOES each pack's read-back voltage (`targets=[max(0,round(v)) for v in volts_before]`, rounds UP if anything), so `before==after` on every push. The droop (~0.5 V/min pack1, ~1 V/min pack2) happens between pushes over wall-clock time. The echo design is deliberate ([[pdif-skill-project]]-era qs33: the old code hardcoded 665V and energized a turned-off lab). To hold the bus you recharge/reset the pack voltage in VeriStand — Rashad declined that; software_update must NOT command voltage up.

Remote borrow mechanics (scitl2 only, gated on real VSCG in the remote yaml): remote-only groups (`vscg_lru_zynq`, `radio_lru_zynq`) are sourced from `software_update_config_remote.yaml` (NEVER in the inhabited yaml — that was the bug that stopped the borrow engaging). Sequence: stop sim dual radios → remote PoDL + PoE power-up (`run_itl -fc remote` style, skip_resets) → **ping-gate up to 90s for VSCG+radios to ping back BEFORE the load** (warn-on-timeout) → load → depower → restart sim radios. "Borrow 4c" header lists only real groups; "Borrow remote" lists the VSCG/radios.

**Follow-on hardening — PR #21 (merge `9bd751c`, Kata `3xte`, fanned out to all 9 PCs 2026-10-16):**
- **`-p remote` is now rejected on labs that can't run remote.** Only scitl2 has a real VSCG; an early guard in `main()` errors + exits 1 if `-p remote` and `not lab_has_remote_config(lab_name)` (which keys on `vscg_lru_zynq` presence → scitl2 only). scitl1/critl `-p remote` now error before any action. scitl2 `-p remote`, `-p inhabited`, mcl, and the auto-adapt BORROW are unaffected; `itl_software_update.py` untouched (itl1 runs remote via its own path).
- **scitl1's remote yaml was DELETED** (`lab_configs/scitl1/software_update_config_remote.yaml`) — vestigial dev leftover; scitl1 is not remote-capable and `fcc_remote_reload`/`flight_config_loader` never runs remote there. `software_load_gui.py` already hard-coded `PILOT_CONFIGS_BY_LAB={"scitl1":["inhabited"]}`. critl's remote yaml KEPT (fcc_remote_reload reads it). Verified live scitl1 has NO fcc-remote-reload/flight-config-remote timers (no stray power-cycle risk).
- **Ctrl-C now escapes Y/n prompts.** `get_single_key()` runs raw (`tty.setraw`), so Ctrl-C returned `\x03` not SIGINT and `confirm()` looped forever. Now `get_single_key()` raises `KeyboardInterrupt` on `\x03` (after restoring termios); top-level exits 130; a Ctrl-C mid-borrow still runs the revert/restore.
- Run-header labels aligned to the longest (`Non-interactive:`). This was the first PR where Rashad asked for the link to scan before merge ([[pr-link-for-review]]).
