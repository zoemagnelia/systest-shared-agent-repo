---
name: sim-pc-nic-rename-flight-critical
description: "REF/RECURRING — after a sim-PC reboot the igb NIC re-enumerates to a different PCI bus, renaming enp131s0fX→enp130s0fX, so FlightCriticalNetwork Blue/Green interfaces go \"not found\" and the sim won't launch; fix = remap network_interface_assigments.json"
metadata:
  node_type: memory
  type: reference
  originSessionId: 7287f573-1622-44dd-a45f-86e73c9daa7b
  modified: 2026-11-21T01:31:59.042Z
---

**Recurring sim-PC launch blocker (confirmed scitl1 sim `joby@10.1.186.64`, fixed 2026-11-20; same class as the box IP drift [[dev-box-systest-dev01]]).**

SYMPTOM: `sd simulation status` (`sim-daemon simulation status`) shows the two **direct-IP flight-critical networks** failing:
```
FlightCriticalNetworkBlue    IP -> enp131s0f0
  └── Interface: "enp131s0f0" not found! Assign network to a different interface
FlightCriticalNetworkGreen   IP -> enp131s0f1
  └── Interface: "enp131s0f1" not found! ...
```
and the sim refuses to start (`ERRORS: Attempted to start sim applications from SystemState.IDLE` — it never reached READY because the interface was missing). All the **VLAN** networks (on `enp65s0`, atlantic driver) are fine; only the flight-critical pair is bound to raw interface NAMES on a second NIC.

ROOT CAUSE: the 4-port Intel NIC (igb driver) **re-enumerates to a different PCI bus across reboots**, so its predictable names shift. On 2026-11-20 scitl1 the card moved bus `0000:83:xx`→`0000:82:xx`, renaming `enp131s0f0..f3`→`enp130s0f0..f3`. The sim's stored assignment still pointed at the old names. Ports are matched by contiguous MACs `98:b7:85:1f:f1:54/55/56/57` (f0/f1/f2/f3); Blue=f0, Green=f1.

FIX (what unblocks launch): edit **`/var/lib/sim-daemon/network_interface_assigments.json`** to the CURRENT interface names. Passwordless sudo as `joby` works on sim PCs. Find the real names first with `ip -br link` (the 4-port igb card, all UP, contiguous MACs), then:
```
f=/var/lib/sim-daemon/network_interface_assigments.json
sudo cp -a "$f" "$f.bak_$(date +%Y%m%d)"
sudo sed -i -e 's/enp131s0f0/enp130s0f0/' -e 's/enp131s0f1/enp130s0f1/' "$f"   # adjust to the new names
```
Equivalent GUI path: `sim-daemon configure-networks` (interactive; `-c` cleans first). After the fix, `simulation status` shows Blue→f0 / Green→f1 as `NetworkState.REMOVED` (normal idle) with no "not found", and the sim launches.

DURABLE FIX — DONE 2026-11-20 on scitl1 + critl. Pinned the igb ports to stable names by MAC via systemd `.link` files: `/etc/systemd/network/10-pin-enp130s0f{0..3}.link` (one per port, `[Match] MACAddress=` → `[Link] Name=`), generated from live hardware so names can't drift across reboots. Additive only (no `udevadm trigger` → running sims untouched); verified with `sudo udevadm test-builtin net_setup_link /sys/class/net/<if>` → "Config file ... is applied" + `ID_NET_LINK_FILE=`. Takes effect at next boot. Same spirit as the box DHCP reservation (Kata 6mkh).

**ONLY scitl1 + critl needed this — they use the direct-IP-on-separate-NIC design (vulnerable).** Fleet sweep 2026-11-20 found: **scitl2** carries FlightCriticalNetworkBlue/Green as **VLANs (300/301) on enp65s0** → immune, empty assignments file is CORRECT (not a gap); **itl1** empty/`NOT_SET`, different NIC layout (enp65s0f*/enp66s0f*) → not this pattern. So the `.link` pin is NOT a blind fleet copy — the correct name differs per machine (enp130 on scitl1/critl, enp131 on scitl2) and per boot; always derive from live MACs. Sim-PC IPs: scitl1=10.1.186.64, scitl2=10.1.187.64, critl=10.29.96.64, itl1=10.21.132.64 ([[lab-automation-fleet]], [[enable-nightly-automation-agent]]). Distinct from the maint-PC NM air-jail VLAN issue [[nm-air-jail-vlan-conflict]].
