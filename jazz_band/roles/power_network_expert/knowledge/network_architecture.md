# JAS4-1 Powered Data Network — Architecture & Failure Reference (from JED00687 Rev A)

> Source: **JED00687, "Model JAS4-1 Powered Network System Design Report," Rev. A** (FAA Project TC17175LA-A). Joby confidential / proprietary; EAR ECCN 9E991. Internal use only — stays on Joby infrastructure.
> Distilled 2026-12-03. Where the report is silent, entries read "not specified in JED00687." Exact cmessage/enum field IDs live in the SW schema (see the telemetry-schema reference), not this design report.

---

## 1. Network Topology & Architecture

### 1.1 System composition
- **Powered Network System** = **six Ethernet Switch Computers (ESCs)** + the **JPoDL and power-only lines** + **two High-Resolution Recorders (HRRs)**. (Section 2)
- Part numbers (Table 1-1): **ESC = PN 203383 (6 per shipset)**; **HRR = PN 203868 (2 per shipset)**.
- Part of **IFPCS**, specifically the **Processing & Communications Subsystem** = Powered Network **+ the three Flight Control Computers (FCCs)**.
- Function: supply **low-voltage power** + **Ethernet data** to Joby equipment (**60 VDC**), supply **28 VDC** to third-party equipment (lights), and **record all network data**. ESCs convert HV power from the **ESDS** (Energy Storage & Distribution System) to LV and route data packets; HRRs record all network data.

### 1.2 Blue vs. Green networks & redundancy scheme
- Two networks by "color": **Blue** and **Green**. **Each network = three ESCs.** Identical in design/structure, but the **amount of equipment connected to each is not identical.** (Section 2.1)
- Networks provide **redundant** LV power + Ethernet to safety-critical LRUs.
- **Three ESC "critical pairs"**, each = two ESCs on different networks powering the same equipment set: **Blue1+Green1**, **Blue2+Green2**, **Blue3+Green3**.
- Individual critical equipment relies on the **same critical pair** for both LV power and data; **redundant** critical equipment is powered by a **separate critical pair**.
- **FCC exception:** each FCC receives power from **ESCs belonging to different critical pairs** (minimizes chance each FCC gets different inputs).
- Each **flight-critical** LRU has **two Ethernet ports (one per network)**, each with a **preconfigured static IP + MAC**.
- (Training-module convention: **Blue = PORT/left, Green = STARBOARD/right**; the two networks never talk to each other.)

### 1.3 Switches / nodes / routing
- **Switch/node = ESC.** Point-to-point, **full-duplex** between nodes.
- **Routing rule:** packets pass through **no more than two ESCs (hops)**.
- Per-ESC routing: same-ESC destination → transmit on that port; different ESC → send over an **ESC-to-ESC uplink**, which then transmits on the right port.
- **Static routing only** (manual static route tables); **no dynamic reconfiguration** except maintenance mode; **no packet fragmentation**; **no broadcast / no multicast** (avoids broadcast storms / babbling nodes).
- Network can **detect and recover from a misconfigured node**.

### 1.4 ESC port structure (Tables 2-1…2-4)
Total per ESC: **20 JPoDL + 2× 60V Power-Only + 2× 28V High-Power + 4× 28V Low-Power.**
- **JPoDL (Table 2-1):** 16× 100BASE-T1 Source 60V 0.84A (LRU); 2× 1000BASE-T1 Source 60V 1A (Output Uplink, HRR); 1× 1000BASE-T1 Sink 60V (Input Uplink); 1× 1000BASE-T1 Spare.
- **60V Power-Only:** 2× Source 60V 5A → Air Data Probe Heater, Environmental Ventilation Controller.
- **28V High-Power:** 2× Source 28V 5.357A → Avionics.
- **28V Low-Power:** 4× Source 28V 3.5A → Avionics, Lights.
- Per ESC: power+data over **sixteen 60V buses**; two other 60V buses + six 28V buses are **power only**.

### 1.5 HRR port structure (Table 2-5)
- 2× 1000BASE-T1 Sink 60V 0.84A (JPoDL to ESC); 1× 1000BASE-T1 Sink 48V 1A (Charge Uplink); 2× 1000BASE-T1 (ESC port, Spare); 1× 10/100BASE-TX Spare.
- Each HRR serves **only one network** but connects to **each ESC** in it. ESC→HRR ports are **mirror ports + data diodes** (copy all transmitted packets to HRR; **HRR cannot transmit onto the network**).
- HRR powered by any JPoDL source; on ground via **charge uplink**. The **utility port (ESC↔HRR)** is enabled **only in maintenance mode** (disabled in flight).

### 1.6 Physical media, data rates, protocol
- **IEEE 802.3 Ethernet** all end-nodes. **100BASE-T1 (802.3bw)** 100 Mbps (majority); **1000BASE-T1 (802.3bp)** 1000 Mbps (HRR mirror ports + ESC-to-ESC uplinks). Single twisted pair, simultaneous TX/RX (automotive/high-EMI).
- **JPoDL** = Joby Power-over-Data-Line (power + data combined via filter circuits on the network baseboard).
- Upper layers **IPv4 / UDP**. Compliance via **JED00297 Network Compliance Approach**, to **AC 20-156 Aviation Databus Assurance**.
- Switch core is COTS **TTTech TTE-SMC2** (ASIC + TI **TMS570 Hercules** MCU) on a Joby baseboard, but the data plane is **standard IEEE 802.3 with static routing — NOT time-triggered AFDX/TTE**. (ARINC 664/AFDX, TTE/AS6802, TSN, CAN are **not** referenced.) Vicor 60V→28V DC-DC; HRR = Intel Atom x6425E + 1 TB SSD (~18 h).

---

## 2. How LRUs communicate
- **IEEE 802.3 Ethernet**, point-to-point full-duplex; **IPv4/UDP** upper layers.
- **Addressing:** static IP+MAC per network port; ESC forwards a frame **only to the port whose preconfigured MAC matches the destination**; only **known IP/MAC** may participate.
- Any Joby component can reach any other, static tables + ≤2-hop rule.
- Traffic categories carried/recorded: **fault data, Built-In-Test (BIT) data, Crew Alerting System (CAS) data** (§4.2.1). Exact cmessage names/layouts: **not in JED00687** (see SW schema).
- On any detected transmission failure, the **end-node ignores the message** (§6.1).

---

## 3. Timing / health monitoring / integrity
### 3.1 Message integrity (§6.1)
- **IPv4 + UDP header checksum** (end-node SW); **Ethernet CRC32 FCS** (end-node HW); **message sequence numbers** (detect **missed** and **stale** messages); **Source IDs** (detect wrong LRU transmitting). Any detected failure → message ignored. ("heartbeat"/"watchdog" not named explicitly.)

### 3.2 BIT structure (§3.6)
- **PBIT (power-up):** checks incomplete/corrupted/incompatible/wrong-version software + correct network configuration.
- **CBIT (continuous):** HV + uplink input power failures; LV supply failures (validity + in-range); **data-comms failures: PHY fault, data link, signal quality, port throughput, CRC error**; processor voltage & temperature; inadvertent critical-config alteration; processing-system memory corruption.
- **Network PBIT (latent-fault coverage):** because the network is redundant, not all flight-critical faults are actively detectable; latent faults checked at power-up via a **Network PBIT coordinated across LRUs**. Faults to cover defined by **JED00639 (Powered Network SSA)**. Two defined tests in §4.4.

### 3.3 Timing / recording (HRR, §3.4–3.5)
- Data **timestamped by HRR to 1 ms**; reference synced to **Joby timer server** via charge port.
- HRR records **99% up to 75 Mbps/ESC and 120 Mbps aggregate/network**; recorded **within 10 s** of arrival. ESC applies LV **within 15 s** of HV input.

---

## 4. Failure modes & effects
### 4.1 Fault handling (§3.6)
- ESC **BIT + fault monitoring** → **detect, isolate, reconfigure** on random failures. **Annunciation:** all faults → **Mission Display Computer (MDC)**. **Logging:** local **NVM**, cleared only via **Field Maintenance Tool (FMT)**. Recorded fault/BIT/CAS → **Fault History Database (FHDB)** offline.

### 4.2 Redundancy / tolerance
- **Dual networks + critical pairs:** loss of one whole network leaves critical equipment powered by the opposite network (Network Redundancy Test).
- **ESC-to-ESC uplink:** keeps an ESC powered + communicating even if its own battery/main regulator input is lost (Network Uplink Test).
- **Per-port independence** of LV power and comms; **isolation resistances** between JPoDL ports/chassis and between 60V/28V ports; max Y-cap for EMI; min HV resistance for shock.

### 4.3 eFuses (overcurrent, §4.1.3/§6.1)
- **eFuse at every power-delivery port**; MOSFET switches off above threshold; resettable, **automatic only**. **No in-flight reset / no auto-retry** — resets at next ESC power-up.
- **Trip limits:** JPoDL **1.5A**, 60V-PO **8A**, 28V-HP **10A**, 28V-LP **4.6A**. ESC holds nominal output on other ports during a single-port overcurrent.

### 4.4 Network latent-fault tests (§3.6) — PASS/FAIL ownership
- **Test 1 — Network Redundancy Test:** disable all power outputs on one network; verify flight-critical equipment runs on the opposite network, and ESC can depower 60V to **CSI (Control Surface Inverters)** and **QI (Quad Inverters)**. Method: ESCs temporarily **open the eFuses** supplying 60V JPoDL. **ESCs do NOT assess PASS/FAIL.** LRU criteria: (1) eFuses successfully opened; (2) each redundant power input can power the equipment individually.
- **Test 2 — Network Uplink Test:** disable power input to one ESC (battery-out sim); verify it stays powered via uplink + keeps comms. Method: each ESC temporarily **disables its main battery regulator**. **ESCs assess PASS/FAIL → MDCs.** ESC criteria: (1) regulator disabled; (2) ESC maintained comms on uplink power.

### 4.5 Overvoltage (§6.1)
- Power Board regulates ~700V HV → 60V LV via **LLC DC-DC** controlled by **ADP1074** with **OVP**. Self-induced overvoltage could defeat OVP (needs erroneous PWM + OVP processing) — cannot be fully ruled out. Transformer caps output at **VMAX = 143V**. **1500V galvanic isolation** between Blue/Green inputs ⇒ a 143V overvoltage **will not propagate between networks**. HV↔LV bridging needs a dual failure (mitigated by isolation + creepage/clearance per JBM08224 / IEC 60664).

### 4.6 HRR posture (§6.1)
- HRR is **non-required, No Safety Effect (NSE)**, non-interference; **no HRR failure can interfere** with Blue/Green operation (enforced by ESC **data diodes**).

### 4.7 Power-up startup states (§3.1)
Quad Inverters **Enabled**; Control Surface Inverters **Enabled**; Air Data Probe Heaters **Enabled**; Aircraft Lights **Disabled**; Maintenance Interface **Disabled**; all other loads **Enabled**.

---

## 5. Signals / fault conditions to watch (names from JED00687; exact IDs in SW schema)
- **CBIT:** HV input fail, uplink input fail, LV supply fail (validity + in-range), **PHY fault, data link status, signal quality, port throughput, CRC error**, processor voltage, processor temperature, critical-config alteration, memory corruption.
- **PBIT:** incomplete/corrupted/incompatible/wrong-version SW; network-config validity.
- **Network PBIT:** Redundancy Test PASS/FAIL (LRU-assessed); Uplink Test PASS/FAIL (ESC-assessed → MDC).
- **eFuse state per port** (tripped/open/closed) + overcurrent events (limits above; latch until power-up).
- **Message integrity:** sequence-number gaps (missed/stale), Source-ID mismatch (wrong LRU), IPv4/UDP checksum fail, Ethernet CRC32 FCS fail.
- **Power-rail windows:** JPoDL/60V-PO output **57–63V**; 28V H/L output **25–31V**; uplink input **54–63VDC** (1A cont., 1.3A inrush); HV input **450–706VDC** (3.03A cont.); ESC total 1000W (350W @28V). HRR input **54–63VDC** (0.56A cont., 0.84A inrush).
- Faults → MDC + NVM (clear via FMT); recorded → FHDB.
- Mode-dependent: maintenance-port enable (FCC/Aircraft-Mode); HRR utility port (maint mode only).

## 6. External standards referenced
IEEE 802.3 / 802.3bw-2015 (100BASE-T1) / 802.3bp-2016 (1000BASE-T1); MIL-STD-704F; RTCA/DO-160G; SAE AMS4027; SAE ARP4754A; SAE AS94900A; IEC 60664; IEC 61730-2; ARINC 615A-3 (data loading); AC 20-156 (via JED00297); 14 CFR Part 23, AC 23-17, AC 23.1309-1, AC 27-1; Form 8100-1 / Order 8110.4C; Joby Issue Papers G-1, S-2 (FBW FCS DAL), S-5, S-10.
**Assurance:** ESC **DAL B**, HIRF/Lightning **Level A**; HRR **DAL D**, HIRF/Lightning **Level E**.

## 7. Numbers worth pinning
- 6 ESC (PN 203383) + 2 HRR (PN 203868)/shipset; 3 ESC/network.
- ≤2 ESC hops; static routing; no dynamic reconfig (except maint); no fragmentation; no broadcast/multicast.
- ESC ports: 20 JPoDL + 2 (60V-PO) + 2 (28V-HP) + 4 (28V-LP); 16 JPoDL = 100BASE-T1 @60V 0.84A.
- eFuse trips: 1.5 / 8 / 10 / 4.6 A (JPoDL / 60V-PO / 28V-HP / 28V-LP); no in-flight reset.
- HV input 450–706 VDC @3.03A; uplink 54–63 VDC; ESC total 1000W; LLC 1.2 kW; VMAX=143V; 1500V inter-network isolation.
- HRR: 99% to 75 Mbps/ESC, 120 Mbps/network; 1 ms timestamp; record within 10 s; ≥12 h; 1 TB / 18 h.

> Reference/baseline signatures for Herbie's library must come from PASSED cases, never failed ones.
