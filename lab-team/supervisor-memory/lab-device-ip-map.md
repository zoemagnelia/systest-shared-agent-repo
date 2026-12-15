---
name: lab-device-ip-map
description: "Verified networked-device IP map (Appendix B) for SCITL1/SCITL2/CRITL/ITL1 — per-lab device octets, the non-obvious identifications, and how it was verified"
metadata:
  node_type: memory
  type: reference
  originSessionId: b39b65d1-ee33-4a68-af7a-65e7cb171eff
  modified: 2026-12-01T17:51:43.913Z
---

Rebuilt + live-verified 2026-12-01 the SCITL "Appendix B" device IP table for all four labs. Method: `hosts.json` (`~/repos/git.na.joby.aero/lab-automation/hosts.json` — authoritative for sim/maint/mdc/switch/vft) + per-lab switch YAML (`lab_configs/<lab>/swnet01-*.yaml`, PSU ports) + live fping ARP sweep from each sim PC + `tools/aruba_switch_tool.py --lab <lab> snapshot|locate` (ARP/LLDP/mac-table; needs SWITCH_PASS from the sim PC's `.env`; box has no switch creds). Export page = Artifact + a combined CSV.

**SCITL-class octets (10.1.186=scitl1, 10.1.187=scitl2, 10.29.96=critl), last octet → device:** .2 Aruba switch (CRITL is .3, not .2!) · .21 WebRelay stack-light/alarm (OUI 00:0c:c8) · .27 VFT · .32 NI PXIe (OUI 00:80:2f) · .64 sim/IVS · .67/.68 mdc1/mdc2 (the real MDCs are these Linux hosts, NOT the old ".110/.112 pfSense" in the template) · .96 VeriStand · .100 Garmin (ABSENT on CRITL) · .128–.131 HVDC PS1–4 (OUI 8c:1f:64; ports 1/3–1/6 scitl1, 1/5–1/8 scitl2+critl) · .202 maint/operator (s4tc-v2.x). **.198 (s4tc-1.x operator) is dead/decommissioned everywhere.**

**Non-obvious SCITL identifications (verified by banner/OUI):** .151–.156 = **HV fault-injection boxes** (Rashad-confirmed; the ControlByWeb/WebRelay OUI 00:0c:c8 is the relay hardware inside them). .180/.181 = **Magewell Pro Convert** video converters (SDI/HDMI↔IP, OUI d0:c8:57, `Magewell Embedded HTTP Server`). .185/.189/.190 = **Ubuntu 22.04 Linux HE/emulator compute** (SSH, OUI a8:b8:e0 / c4:cc:37); CRITL .205–.208 same family. On scitl1, .183/.187 are these HE hosts learned via **port 1/2 = the inter-switch trunk to swnet01-scitl2** (scitl1+scitl2 SHARE the VLAN-186 L2 domain [[aruba-switch-config-scitl]]), so they're physically scitl2 devices.

**ITL1 is a DIFFERENT build — do NOT extrapolate the SCITL octets:** 3 switches (.2 swnet01, .7 swnet07 offline, .12 swnet12); .32 NI PXIe-8881; .64 sim; .202 maint; .129/.134 = switch OOBM/stack (OUI 80:30:e0, NOT PSUs); .138/.150/.156 unidentified; **VFT on 10.21.128.24 (itl-vft01.lab01.joby.aero, separate subnet)**; emulators on a Docker net 192.168.144.x. No webrelay/Garmin/VeriStand/MDC/PSU-block at the SCITL octets.

Still unidentified: CRITL .2 (Intel a0:36:9f) + .10, ITL .138/.150/.156. Related: [[psu-portwatch-mapping]], [[config-snapshot-pipeline]].
