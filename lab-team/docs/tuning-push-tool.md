# Tuning-parameter push

**One line:** tuning parameters reach the LRUs as fire-and-forget CMessage UDP packets. Two front-ends feed one shared send path (`cmessage_push.py`), all routed through the `joby-glibc-shim` glibc container.

## The two ways tuning reaches the LRUs
Every tuning value ends up identical on the wire — a small CMessage UDP packet saying "set this parameter on this LRU." What differs is where the values come from and what they target.

### Manual — `push_tuning_param.py` / `tuning_profile.py` (maint PC → real hardware)
- `push_tuning_param.py`: set **one knob** by name — `--group --param --value --target` (e.g. `S2_12VoltEnable=false` on `BatteryManagementSystem`). Resolves the param's hashId + type, finds the target LRU's address on the flight-critical network, sends the packet to the **real** hardware.
- `tuning_profile.py`: the same, **batched** — a saved YAML profile (a named set like "12V disable test") pushed all at once. Good for repeatable test setups.

### Startup — `sim_tuning_push.py` (sim PC → simulated nodes) — Mark's
- Pulls a whole setup script **fresh from the VFT Cloud** (`--vft-file`/`--vft-cloud-dir`, a `.vftscript` holding every tuning value for a lab config), turns each value into a message, pushes them all to the **simulated** nodes.
- Runs **automatically at lab startup** (wired into `run_itl` Stage 1).
- Also **locks the simulated battery SOC** (`--lock-soc`, default 95%, all 4 packs).
- Cloud script is the source of truth — no local copy to drift.

## One shared send path — `cmessage_push.py`
The scripts used to copy-paste the same scaffolding. Now centralized:
- `get_usid()`, `node_ip()` — shared helpers.
- `open_session(usid, port_name)` — loads the USID's decoder, resolves the send port, opens the UDP connection.
- `push_tuning(session, group, param, value, target, persistent)` — resolves + sends one parameter (`MSG_TYPE_MAP`, `tuning_payload` live here).
- `send_to_nodes()` — lower primitive `contactor_control.py` reuses.
- `route_through_container()` — the single glibc-container entry point.

Each CLI (`push_tuning_param`, `tuning_profile`, `sim_tuning_push`, `contactor_control`) is now a thin front-end: parse its own input, build the param list, call the shared primitives. Same pattern `lab_power_up` used for the power-up sequence.

## Why each message is sent 3×
The packets are **UDP** (no delivery guarantee) and there's **no read-back** — nodes publish their values to VFT, not to the sender, so "sent" is all the script knows. To ride out a dropped packet, each message is sent `--repeats` times (default 3, `--delay` 0.5 s apart). The SOC lock is not special — it's 4 ordinary tuning messages in the same batch. It's delivery insurance, **not** a keep-alive: once a copy lands, the node holds the value. (Contrast: the HRR-recording loop in `run_itl` genuinely re-sends every 30 min to beat a 59-min API cap — that one *is* a keep-alive.)

## Why it runs in a container — `joby-glibc-shim`
Loading the native CMessage decoder for a **v4** build needs **glibc 2.38+**, but the lab PCs run Ubuntu 22.04 (glibc 2.35) and can't upgrade glibc safely. So every decoder-loading script re-runs itself inside the `joby-glibc-shim` container (Ubuntu 24.04 / glibc 2.39) while the PC stays as-is — the same fix first built for the eFuse/ESC tools (renamed from `esc-glibc-fix` now that it's general-purpose). The decoder `.so` matching the loaded build's USID is fetched into the mounted `~/.Joby`. glibc is backwards-compatible, so older (v3) builds run in the container fine too.

## Where it lives
- Shared module: `lab-automation/cmessage_push.py`
- Front-ends: `push_tuning_param.py`, `tuning_profile.py`, `sim_tuning_push.py`, `contactor_control.py`
- Container: `docker/joby_glibc_shim/` (image `joby-glibc-shim:latest`); routing in `glibc_container.py`
- Centralization + sim path + rename land via the PR into #37. Deploy: build the image on the sim PCs (original fan-out was maint-only) and retag fleet-wide to the new name.
