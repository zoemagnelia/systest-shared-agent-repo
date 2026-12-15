---
name: scitl2-tv-wall-color
description: scitl2 sim-PC TV video wall — identical-EDID Samsungs defeat per-monitor color/arrange; the durable color-uniformity fix
metadata:
  node_type: memory
  type: reference
  originSessionId: f9602be8-cd49-4fd4-90f8-befc861b0382
  modified: 2026-11-10T02:00:26.041Z
---

**sim-scitl2 video wall** (`joby@10.1.187.64`, see [[dashboard-tooling-docs]]): three 85" **Samsung** 4K panels on **DP-0 (left) / DP-2 (middle) / DP-4 (right)**, plus a **Dell S3422DWG** ultrawide on **HDMI-0 (primary, below middle)**. GNOME/X11 (mutter + gsd-color), user `joby` uid 1002.

**ROOT CAUSE of the color + arrange headaches = the 3 Samsungs share ONE identical EDID** (`OutputEdidMd5=88d98af66f27220647dac5c5a08a68dc`, colord device id `xrandr-Samsung Electric Company-SAMSUNG-16780800`). So:
- **colord collapses all three into ONE device** (tagged `XRANDR_name=DP-0`), carrying the warm ICC profile `icc-bfeb270dcac1fcd591e7bca29feeab8a`. gsd-color therefore applies that profile (a warm/CTM correction that reads **"sepia"**) to **exactly one** output; the other two get no profile → **native/identity CTM** (reads cooler/**"blue"**). Which output gets the sepia is non-deterministic across logins (seen on DP-0, then DP-2). That's the "2 sepia / 1 blue" (or 1/2) mismatch.
- **per-monitor Identify/arrange in GNOME is unreliable** too (can't tell them apart). **Monitor POSITIONS are driven by physical cabling** — the 2↔4 swap was fixed by Rashad physically swapping the DP connectors, NOT by xrandr (mutter owns rendering and reverts raw xrandr position/mode pokes; `monitors.xml` had no transform).

**COLOR-UNIFORMITY FIX (durable, 2026-11-09):** disable color management on the Samsung colord device so gsd-color applies NO profile to any of them → all three render native/identity → uniform:
```
sudo colormgr device-set-enabled "xrandr-Samsung Electric Company-SAMSUNG-16780800" False
```
then **log out / back in** (gsd-color re-evaluates on fresh login; disabling alone does NOT claw back a CTM already pushed this session). Verified: after re-login all three = `CTM: 0 1 0 0 0 0 0 0 0 1 0 0 0 0 0 0`. The `Enabled: No` state **persists across logins/reboots** (colord DB), so it stays fixed. Dell keeps its own profile (separate device) — leave it. Re-enable with `... True` if all-calibrated is ever wanted instead (then the bulletproof route is the TV remotes → same Picture Mode on all 3).

**Remote-access gotchas (SSH from the box → sim):** `DISPLAY=:1`, `XAUTHORITY=/run/user/1002/gdm/Xauthority`, `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1002/bus`, `XDG_RUNTIME_DIR=/run/user/1002`. **`colormgr` modify-device needs root** (polkit denies a remote `joby` SSH session — "failed to obtain ...modify-device auth"); sudo is passwordless on sim PCs. **gsd-color can't be restarted** (`org.gnome.SettingsDaemon.Color.service` refuses manual start/stop). **NVIDIA `CTM` is NOT settable via `xrandr --set`** (18-value fixed-point blob; "failed to parse as a number") — don't try to copy a matrix by hand; drive it through colord + a re-login instead. Use `ssh -n` only when the inner command's stdin is NOT a heredoc; to run a staged script, `scp` it then `ssh host 'bash /path'` (see [[ssh-remote-command-quoting]]).
