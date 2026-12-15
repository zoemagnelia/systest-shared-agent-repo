---
name: nm-air-jail-vlan-conflict
description: PROJECT/REFERENCE — NetworkManager hijacks the addressless air -jail VLANs on lab maint PCs, breaking air mode after a reboot; durable script-prepend fix SHIPPED to main (af6119e) for scitl1/scitl2/critl, hqvm CLOSED; critl live-confirm pending + itl1 missing-jails gap remains
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-16T08:42:39.165Z
---

**Discovered 2026-10-13** (scitl2 maint PC, after Rashad rebooted + `sudo netplan apply`/`act start`): the air/maint mode scripts (`lab_configs/<lab>/{air,maint}_mode_interface_configuration.sh`) are **stateful toggles** that move `192.168.144.202`/`192.168.145.202` + swap MACs between `netX-air` (VLAN 300/301, netplan-declared addr) and `netX-air-jail` (VLAN 3003/3013, netplan `addresses: []`) with raw `ip` commands. The addressless **`-jail` interfaces get claimed by NetworkManager** (active on the maint PCs), which assigns a `169.254.x.x` APIPA link-local and **reverts the script's manual MAC/IP within ~3s** (deletes+recreates the link, MAC → physical HW addr). So **air mode fails** (parks the live IP on the jails → NM stomps it; symptom: "can't find netA-air-jail", `.202` won't stick, `arp -f` → "Network is unreachable") while **maint mode works** (IP sits on the declared `netX-air`).

Key gotchas: `networkctl` shows the jail "unmanaged" = networkd doesn't own it → **NM does**. `netplan apply`/`try` only *reconciles*; it won't fully reset a link NM is fighting. Switching the netplan `renderer:` does NOT fix it — ANY manager that owns the interface overrules the imperative scripts. systemd-networkd = passive/declarative; NetworkManager = active/opinionated, won't leave a managed addressless iface bare (APIPA fallback).

**Runtime fix (non-persistent, reverts on reboot):** `sudo nmcli device set <iface> managed no` for netA-air, netA-air-jail, netB-air, netB-air-jail → script config then sticks. Applied + verified on scitl2 2026-10-13 (air mode up, 504 static ARP loaded, jail reaches .144.1).

**Durable fix — SHIPPED 2026-10-16 (ticket [lab-team#hqvm] CLOSED).** Chose the PREFERRED script-prepend: `for IF in netA-air netA-air-jail netB-air netB-air-jail; do sudo nmcli device set "$IF" managed no 2>/dev/null || true; done` as the FIRST action of BOTH mode scripts for scitl1/scitl2/critl. **critl also had its 4 contradictory `nmcli connection up netplan-net{A,B}-air[-jail]` lines REMOVED** (critl — unlike scitl1/scitl2 — had been bringing the air VLANs up THROUGH NM; kept only `netplan-enp0s31f6` mgmt). Merged to `main` **af6119e** (`--no-ff`) + fanned out to all 9 PCs. Buffon static PASS; scitl1/scitl2 use the pure-manual pattern already proven live on scitl2 2026-10-13. **CAVEAT: critl's change (prepend + nmcli-up removal) was NOT exercised on a live critl air/maint toggle — critl's next air mode is where to confirm the VLANs stay unmanaged + .202s stick.**

**Still open:** **itl1 = separate gap** — netplan `50-itl_vlan_config.yaml` defines NO `-jail` interfaces yet its air script references them (air mode broken there for a different reason; needs jails added, then the same NM rule); mcl = n/a. Related: [[aruba-switch-config-scitl]] (VLAN/port facts), [[lab-automation-fleet]], [[use-dev-tester-for-build-work]], [[pr-link-for-review]].
