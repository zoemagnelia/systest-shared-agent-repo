---
name: aruba-switch-config-scitl
description: REFERENCE — ArubaOS-Switch (ProCurve) VLAN-edit syntax gotchas + scitl1/scitl2 FI-box & MDC-trunk switch-port layout
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-09T00:04:33.998Z
---

The scitl lab switches **swnet01-scitl1 = 10.1.186.2**, **swnet01-scitl2 = 10.1.187.2** (user `manager`) are HP/Aruba **ProCurve / ArubaOS-Switch** (KB.16.11, JL076A 2-member stack). Port VLAN membership lives in `vlan <id>` blocks (untagged/tagged port lists), **not** interface blocks; only non-default ports get an `interface` block. Gattuso reads the switch pw from the sim-PC `.env` in-process (never printed). Switch writes are state-changing → Supervisor-gated; Rashad applies at the console (I can't hold the manager pw).

**SYNTAX GOTCHA (cost us a cycle):** the one-line `vlan <id> no untagged|tagged <ports>` is **REJECTED** ("Invalid input: no"). To REMOVE membership, use the vlan context: `vlan <id>` ⏎ `no tagged <ports>` / `no untagged <ports>` ⏎ `exit`. To ADD, the one-liner works: `vlan <id> tagged|untagged <ports>`. `vlan <id> tagged <port>` on a port currently *untagged* in that VLAN **auto-converts** untagged→tagged; `vlan X untagged <port>` auto-moves the port's single untagged/native VLAN. Verify any change with `show vlans ports <range> detail`.

**FI (fault-injection) boxes** = Xytronix/ControlByWeb units (MAC OUI `00:0C:C8`), **externally powered, NOT PoE** (they draw only the ~0.5 W detection floor; ports read PoE "Searching"/"Delivering" ~0 W — ignore it). FI config = **untagged VLAN 186** on ports **2/13–2/18** on BOTH labs. VLAN 186 = the lab/FI net, IP 10.1.186.2/23. scitl2 Pre-std-detect is ON (module 2), scitl1 OFF — irrelevant since the boxes aren't PoE.

**MDC data trunks:** scitl2 = ports **1/11/1/12**; scitl1 = **2/29/2/30** (relocated from 2/17/2/18 on 2026-10-08 to free the FI range — kata lab-team#rkqg). The MDC **data NIC** (mdc1 `enp6s0f0`, mdc2 `enp3s0f2`; scitl1 mdc1=.67 2/30, mdc2=.68 2/29) carries 802.1Q sub-ifs on only **4 VLANs — 303 (EthRadio-A), 304 (EthRadio-B), 306 (net-sim), 313 (net-rdc)** — though the switch port trunks all of 300–321. That over-broad trunk floods 18 unused VLANs at the 1 G NIC → ~55 M lifetime Tx drops; trimming the port to 303/304/306/313 stops it. MDC **mgmt is a SEPARATE NIC** (`eno1`, on 1/11/1/12, holds 10.1.186.67/.68) so re-cabling the data NIC never touches management; sim-daemon binds by **NIC name** (`/var/lib/sim-daemon/network_interface_assigments.json`) so a cable move to a new switch port needs **no host change**. MDCs also have FlightCritical Blue/Green NICs (`enp5s0f*` / `enp3s0f0/1` → netA/B-air) cabled elsewhere — don't touch.

Build switch change-sets by parsing the `config-snapshots` branch (`lab_configs/<lab>/switch_running_config/swnet01-<lab>.cfg`). See [[lab-automation-fleet]], [[config-snapshot-pipeline]].
