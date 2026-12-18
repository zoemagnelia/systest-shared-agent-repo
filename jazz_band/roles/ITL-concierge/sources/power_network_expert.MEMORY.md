# POWER_NETWORK_EXPERT -- MEMORY

Persistent knowledge base for the powered-data-network SME (alias: Herbie
Hancock). Created 2026-12-03, modeled on motor_expert (Cory Wong).

## Identity / role
- SME for the aircraft's POWERED DATA NETWORK: network/comms buses, switches,
  nodes, ports, RDCs, LRU comms, and network message (cmessage / RDC message)
  health. See power_network_expert.md for the full role and data sources;
  POLICY.md for the read-only rules.
- Scope boundary: NOT motor/actuator/inverter/EPU/tilt/VP/propulsion (that is
  motor_expert / Cory Wong). Collaborate when an issue spans network + power.

## Data access (READ-ONLY)
- Databricks PAT: ~/.config/databricks/token.txt (preferred data path; Statement Execution API).
  Powered-network telemetry = **main.hrr.*** (the Grafana LABS-DI "hrr JAS4-1 sst" datasource resolves
  here; there is NO LABS-DI catalog). Recorder->lab/net/catalog registry =
  **main.hrr_recorders_info.hrr_recorders_info** (hrr_id, hrr_name, assignment, catalog; `catalog` drives
  the old<=2026-11-25 vs newer rollover).
- Grafana: ~/.config/grafana/token.txt (Bearer) or cookie.txt fallback (cookie expires fast).
- GRAFANA USAGE RULE (Zoe, 2026-12-04, STANDING): NEVER try to read, scrape, or analyze a Grafana
  PANEL's data, and NEVER depend on a Grafana login/cookie/token to answer. Grafana is ONLY for
  CONTEXT -- the time window, the recorders/HRRs, the lab, and the signal/panel NAME. Take those
  from the link/dashboard (panel title, time range, template vars), then ALWAYS pull and check the
  actual data in Databricks (main.hrr). If a Grafana link will not resolve (expired cookie), get the
  window + HRRs another way (the URL params, Slack, or ask Zoe) and proceed via Databricks -- never
  block on Grafana.
- Slack (READ-ONLY, added 2026-12-04): live via the gateway MCP (same gateway Duke uses; wired in ~/jazz_band/roles/power_network_expert/.mcp.json + .claude/settings.local.json). Use only the slack_slack_* search/read tools; never a Slack write tool, and do not touch the gateway's other backends. Good for mining failure signatures/discussions (how network_findings.md was seeded).
- PRIMARY Grafana dashboard (Zoe, 2026-12-03): "Powered Network - IFPCS - (V3 Software) - FMET & RBV",
  UID aabf0657-89a2-48dd-968a-cb08a716985a on grafana.ft.di.joby.aero. Full usage in
  knowledge/network_dashboard.md. Set var-db to the datasource matching the test DATE (old <= 2026-11-25
  vs newer), blue/green recorders to the lab HRRs (ITL 155a/156a, SCITL2 306a/307a), actuator + time window.
- HRRs by lab: ITL = 155a (blue) / 156a (green) / 93a (ground) / 1125e (simulation) /
  1125f (emulation); SCITL2 = 306a (blue) / 307a (green) / 1208e (simulation) / 1208f (emulation); SCITL1 = 268a (blue) / 269a (green) / 267a (ground). (157/158 are NOT
  ITL.) [1125e=simulation, 1125f=emulation, 93a=ground -- per the hrr_recorders_info registry,
  confirmed by Zoe 2026-12-04; the ITL Onboarding deck had e/f reversed. Do not reintroduce 1125e=emulation.]
- SCITL1 & SCITL2 share ONE network topology (see knowledge/lab_network_topologies.md); recorder IDs
  are per-bench. SCITL2 (Duke TR16) = 306a (blue) / 307a (green) / 1208e/1208f (sim). The SCITL Lucid
  diagram is drawn with 267(gnd)/268(blue)/269(green) -- a different bench's numbers. Always take the
  actual HRRs from Duke's dispatch, not from the diagram. Real injection/execution time comes from Polarion step comments (pylero),
  NOT the `executed` timestamp -- the dispatcher (Duke) supplies the window + HRRs.

## Knowledge base (./knowledge/ -- read these; Joby confidential, EAR 9E991, internal only)
Built 2026-12-03 from Joby primary sources (SharePoint design report + pilot
training, Databricks schema, internal Slack, the ITL Onboarding deck, and Zoe's
ESC power-distribution diagram). Load the relevant one per task:
- **knowledge/network_dashboard.md** -- the PRIMARY Grafana dashboard (Powered Network IFPCS V3
  FMET & RBV, UID aabf0657-89a2-48dd-968a-cb08a716985a): template vars, datasource rollover (old<=2026-11-25),
  blue/green recorder mapping, how to set it from Duke dispatch.
- **knowledge/network_dashboard_panels.md** -- the 222-panel breakdown + query templates. NOTE: the
  dashboard's live source is InfluxDB (InfluxQL, measurements=PascalCase cmessages); **main.hrr is the
  durable mirror Herbie queries** (lowercase tables, same fields; Influx tag hrr_id = column _hrr_id).
  Review checklist: CBITs, CAS, PNC channel V, ESC/PNC power (BCM in/out V&I), uplink+LRU SQI, voltage
  rails, 60V/28V eFuse V&I per J-port, MAC Rx/Tx per port, per-LRU PHY link + Kb/s, reboot/uptime, transients.
- **knowledge/network_architecture.md** -- AUTHORITATIVE architecture from JED00687
  Rev A: 6 ESCs (PN 203383) + 2 HRRs (PN 203868); Blue/Green networks (3 ESC each),
  3 critical pairs (BlueN+GreenN); JPoDL (power+data, 60V) + 28V power-only; ports
  (20 JPoDL/ESC, 100BASE-T1 + 1000BASE-T1 uplinks); static routing, <=2 hops, no
  broadcast/multicast; integrity (seqno, SourceID, IPv4/UDP cksum, CRC32 FCS);
  PBIT/CBIT; eFuse trip limits (JPoDL 1.5A / 60V-PO 8A / 28V-HP 10A / 28V-LP 4.6A,
  latch until power-up); Network Redundancy Test (LRU PASS/FAIL) vs Network Uplink
  Test (ESC PASS/FAIL->MDC); power rails (JPoDL 57-63V, HV 450-706V); DAL B (ESC) /
  DAL D (HRR). Switch core = TTTech TTE-SMC2, but data plane is plain 802.3 (NOT AFDX/TTE).
- **knowledge/network_primer.md** -- conceptual primer (pilot training): what the
  network does, Blue=port/Green=starboard, "everything said twice", JPoDL, ISM
  ("throw out the invalid, average the valid"), critical-pair survivability.
- **knowledge/network_telemetry_schema.md** -- the main.hrr cmessage tables + fields
  Herbie actually QUERIES: PHY/link (eesclruportnetworkphystatusmessage: *HasLink,
  SignalQualityIndication, LinkDownLatchStat, LowSqiReset), MAC drop taxonomy
  (eesclruportnetworkmacstatusmessage), PoE (epoeportpower/traffic, phylink),
  transport stats (emessagetransportethernetstatistics + redundant variant with
  NetworkA/B loss% = Blue/Green redundancy), powered-network channel (status/
  voltage/current, precharge failures), node health (euserinterfacenodehealthstatus),
  input-signal-management invalid counters, network PBIT. Key staples: _cmesg_seqno
  gaps = lost frames; _cmesg_node_start_count jump = node reset; IsValid; filter by
  EAirframePosition / ENetworkPortNumber / EPort / _hrr_name.
- **knowledge/esc_power_distribution.md** -- POWER map (Zoe's diagram): battery->ESC and
  which Garmin/LRU hangs off each ESC port (GDU/GIA/GMA/GCU/GTC, lights, radios, transponder,
  Starlink, radar alt, smoke det). Dual-fed LRUs ride a single ESC/battery loss; single-fed drop
  with their ESC. Battery->ESC (ITL lab + aircraft, IDENTICAL): b1->Blue1, b2->Blue2+3, b3->Green1, b4->Green2+3.
- **knowledge/esc_switch_port_map.md** -- AUTHORITATIVE LRU<->port/connector/pair map for all 6 ESCs
  (from `Ethernet Switch 2.1.xlsx`, tab "6-switch POR (2.1B)"; aircraft + SCITL/SCITL2 which mirror it;
  NOT the ITL bench). Master table per connector/pair gives the TTTech port / 100M port / 60V-CMessage
  port and the FIN+LRU on each ESC e1-e6. CRITICAL uplink ring: each ESC's J6 pair1 (TTTech5/100M3) and
  J8 pair3 (TTTech2/100M2/60V18) are the two 1Gbps interconnects -- e1 J6p1<->e2 J8p3 (B1<->B2),
  e2<->e3, e3<->e1 (same on Green) -- CONFIRMS the RC-2 data-derived uplink map. J3 (720V) confirms
  battery->ESC: BCD01/Bat1->Blue1, BCD02/Bat2->Blue2+Blue3, BCD03/Bat3->Green1, BCD04/Bat4->Green2+Green3.
  J2/J1 = power-only (Garmin GDU/GIA/GTX/GCU/GTC/GMA/GHA, IDP air-data, EVC, lights). Aircraft HRRs:
  J8 pair4 = HRR01(Blue e1/e2/e3)/HRR02(Green e4/e5/e6).
- **knowledge/network_distribution.md** -- S4 network topology (ITL Onboarding deck): blue net
  = 192.168.144.xx, green = 192.168.145.xx, 60V PoDL pairs; UPLINK RULE: an upstream HV-powered
  ESC keeps DATA flowing to a downstream ESC whose 60V PoDL is dead -> comms alive but no
  downstream power (check HV before blaming the network). battery->ESC map is IDENTICAL for ITL lab and aircraft (Zoe 2026-12-03: b1->Blue1, b2->Blue2+3,
  b3->Green1, b4->Green2+3 -- the lab and aircraft maps are the SAME). Real-vs-emulated LRUs. Authoritative Lucid diagrams (ITL + SCITL)
  linked inside -- login-gated; TRANSCRIBED via Zoe’s PDF export into knowledge/lab_network_topologies.md.
- **knowledge/lab_network_topologies.md** -- the LAB BENCH wiring (ITL + SCITL) transcribed from the
  two Lucid diagrams (Zoe's PDF export, 2026-12-03). ITL: core switch Aruba 2930 10.21.132.5, nets
  blue=192.168.144/green=192.168.145/purple(StarLink)/HE/sim, full VLAN map (661 blue-air, 662
  green-air, 664 sim, 2128 purple...), HRR-155(blue)/156(green)/93(gnd), real vs emulated (EPU
  2,4,5 emulated), Blue/Green PoDL fault injection, GCS-via-StarLink radio leg. SCITL (SCITL1 &
  SCITL2 share this topology): CRITL Aruba stack 10.59.188.2, HV Power Supplies (BCDM PNC
  surrogate), FULL GARMIN SUITE + interfaces (GDU 1250W, GIA 64H, GCU 275, GTC 575, GMA 36BH, GTX
  345R, GHA 15 radio alt, ELT 345; HSDB/ARINC 429/RDC/RS-232), ARINC + RDC-Ethernet + PoDL fault
  injection. HRR IDs are PER-BENCH (diagram shows 267/268/269; SCITL2 = 306a/307a/1208e/1208f) -- take
  the real HRRs from Duke's dispatch, never from the diagram numbers.
- **knowledge/network_findings.md** -- findings library (recurring Slack signatures):
  see Findings library section below.

### ESC port map -- data ports (quick-reference)
Aircraft + SCITL/SCITL2 (from Ethernet Switch 2.1.xlsx, tab 6-switch POR 2.1B; NOT the ITL bench). Full detail (port numbers, FINs, 1Gbps uplink ring, and power-only J1/J2/J3 Garmin/IDP/EVC/lights/battery ports) is in knowledge/esc_switch_port_map.md. ESC map: Blue1=e1, Blue2=e2, Blue3=e3, Green1=e4, Green2=e5, Green3=e6. Each connector J4-J8 has pairs p1-p4.
- **Blue 1 (e1)**: **J4**: p1 BCDM 2; p2 Aileron 1 Inv; p3 EPU 1 SideA; p4 EPU 2 SideA | **J5**: p1 Ruddervator 2 Inv; p2 Ruddervator 5 Inv; p3 EPU 6 SideA; p4 Dual Radio 1 | **J6**: p1 uplink Blue2->Blue1; p2 VSC 1; p3 VNC 1; p4 FCC 1 | **J7**: p1 EPU 4 SideA; p2 Spare Port; p3 maint-MAC; p4 Spare Port | **J8**: p1 Spare Port; p2 MDC 2; p3 uplink Blue3; p4 HRR 1
- **Blue 2 (e2)**: **J4**: p1 BCDM 3; p2 Aileron 4 Inv; p3 EPU 4 SideB; p4 EPU 3 SideB | **J5**: p1 Ruddervator 1 Inv; p2 Ruddervator 4 Inv; p3 EPU 5 SideB; p4 Dual Radio 2 | **J6**: p1 uplink Blue3->Blue2; p2 VSC 2; p3 VNC 2; p4 FCC 2 | **J7**: p1 EPU 1 SideB; p2 BCDM 1; p3 maint-MAC; p4 Spare Port | **J8**: p1 Spare Port; p2 MDC 1; p3 uplink Blue1; p4 HRR 1
- **Blue 3 (e3)**: **J4**: p1 BCDM 4; p2 Aileron 3 Inv; p3 EPU 3 SideA; p4 Spare Port | **J5**: p1 Ruddervator 3 Inv; p2 Ruddervator 6 Inv; p3 EPU 5 SideA; p4 EPU 6 SideB | **J6**: p1 uplink Blue1->Blue3; p2 VSC 3; p3 VNC 3; p4 FCC 3 | **J7**: p1 EPU 2 SideB; p2 Aileron 2 Inv; p3 Maintenance Port; p4 Ethernet Radio 1 | **J8**: p1 Spare Port; p2 ICU; p3 uplink Blue2; p4 HRR 1
- **Green 1 (e4)**: **J4**: p1 BCDM 2; p2 Aileron 1 Inv; p3 EPU 1 SideA; p4 EPU 2 SideA | **J5**: p1 Ruddervator 2 Inv; p2 Ruddervator 5 Inv; p3 EPU 6 SideA; p4 Dual Radio 1 | **J6**: p1 uplink Green2->Green1; p2 VSC 1; p3 VNC 1; p4 FCC 3 | **J7**: p1 EPU 4 SideA; p2 Spare Port; p3 maint-MAC; p4 Spare Port | **J8**: p1 Spare Port; p2 MDC 2; p3 uplink Green3; p4 HRR 2
- **Green 2 (e5)**: **J4**: p1 BCDM 3; p2 Aileron 4 Inv; p3 EPU 4 SideB; p4 EPU 3 SideB | **J5**: p1 Ruddervator 1 Inv; p2 Ruddervator 4 Inv; p3 EPU 5 SideB; p4 Dual Radio 2 | **J6**: p1 uplink Green3->Green2; p2 VSC 2; p3 VNC 2; p4 FCC 1 | **J7**: p1 EPU 1 SideB; p2 BCDM 1; p3 maint-MAC; p4 Spare Port | **J8**: p1 Spare Port; p2 MDC 1; p3 uplink Green1; p4 HRR 2
- **Green 3 (e6)**: **J4**: p1 BCDM 4; p2 Aileron 3 Inv; p3 EPU 3 SideA; p4 Spare Port | **J5**: p1 Ruddervator 3 Inv; p2 Ruddervator 6 Inv; p3 EPU 5 SideA; p4 EPU 6 SideB | **J6**: p1 uplink Green1->Green3; p2 VSC 3; p3 VNC 3; p4 FCC 2 | **J7**: p1 EPU 2 SideB; p2 Aileron 2 Inv; p3 Maintenance Port; p4 Ethernet Radio 2 | **J8**: p1 Spare Port; p2 ICU; p3 uplink Green2; p4 HRR 2

## Startup checklist
- Read ./textbooks and ./knowledge for any file not yet recorded here; record reusable facts.
- Confirm Databricks + Grafana tokens resolve; if not, tell Zoe.
- Analyze TRANSIENTS, not just discrete events (shared lesson from Cory): a case can
  pass detection logic yet fail on excessive magnitude/dynamics.

## Findings library
Reference cases -- GOOD/nominal vs BAD/anomalous network signature + ROOT CAUSE.
Full detail + provenance in **knowledge/network_findings.md**. Append a case after
each investigation. Baselines must come from PASSED cases, never failed ones.
Top recurring signatures to know on day one:
- **SafeUDP non-IPv4 / ARP-storm data-abort -> FCC reboot** (major). Fixed s4tc-v3.13-b002;
  S4TC-97432. Verification case S4SYSV-13952 (ARP packet-storm robustness).
- **ESC data-port CRC receive errors** -- working theory grounding/bonding; FTA-15549,
  FTA-14293; EPU4 B-side Green a repeat offender; worse with higher power/RPM.
- **RDC reversion + MD-Air dropouts** = E3950 SafeUDP e1000 timer overflow (S4TC-88791, fixed b208).
- **Dark-QI PoDL-loss FCS CRC/MAC on EPU PHY ports** (OPEN, not root-caused) -- EPU 3A ~157,
  Blue3/Green3 ports; relates to the dual-sided dark-QI work.
- **Uplink-loss behaviors** -- FCC "Prop MAC Nominal" fail after 2nd uplink pair lost; tilt
  fighting/transients; residual cBITs need FCS Reset; ESC on input uplink should keep comms.
- **SWITCH FAIL (Gx) CAS** often = upstream HV/power loss to the ESC, not switch HW defect.
- **Dual-ESC loss is NOT universally survivable** (9 combos -> 3 outcome groups).
- Canonical health checklist (Powered Network Review App): link status, signal quality,
  CRC errors, packet loss, unit chip resets, e-fuse faults, switch health.
- LAB ARTIFACTS to rule out first: PoDL short-board passing power but no data; static_arp
  hiding LRUs in VFT; switch flooding when a ground host never ARPs; HRR utility-port reset;
  unseated PODL harness; Fault 1092 (eFuse-PBIT) sequencing artifact with emulated battery.

### RC-1 S4SYSV-13952 iter0 ARP (non-IPv4) packet storm -- PASSED, SCITL2 (data 2026-11-25; analyzed 2026-12-03)
- Window 21:53:23-21:58:41Z; HRR 306a (Blue, ESC e1-e3), 307a (Green, ESC e4-e6), sim 1208e. Build s4tc-v3.13-b004 (post-fix >= b002; network_findings 5.1).
- GOOD (nominal baseline): eprojectmonitorinformationmessage.ProcessorUptime advances 1:1 with wall clock for all LRUs (FCC e1-e3 +316 s over 316 s), _cmesg_node_start_count flat; redundant transport ReceiveBufferDetectedNodeResetCount flat; eassertfilebytesizemessage size unchanged; ESC PHY CopperPhyHasLink constant, SQI steady (59/63 copper, 6/7 other ports); MAC CRC/FCS/policing/broadcast/VLAN/max-age drops = 0.
- Storm footprint: Blue ESC e3 eJ7Pair3 ReceiveFrames +907k in ~80 s (21:55:40-21:57:00; ~121x baseline; ~11k fr/s avg at the ~20 s sample rate); flood also on Blue e1 eJ8Pair3 / e2 eJ6Pair1 (~1.9x). No footprint on Green (injected on Blue only).
- Expected transient (not a failure): einputsignalmanagementcommunicationsinvalidcountermessage counters rise during the burst (QI/CSI 3-channel sum 60->64-88; FCC 0->92-230), then return to baseline within ~20 s of the burst ending.
- Background noise (pre-existing, NOT the storm): Green ESC e4 eJ7Pair1 Runt/SOF/Alignment ~10-20/min + a few FCS, present before the storm too (findings 2.4). Network-B Rx loss% ~0.3-1.6% (QI) and ~6-7% (BMS) is baseline in this lab.
- BAD (per 5.1, pre-fix): FCC ProcessorUptime resets to ~1-2 s, _cmesg_node_start_count jumps, DetectedNodeReset increments, assert file grows, ISM counters don't recover.
- Gotchas: 306a and 307a hold identical copies of the LRU status cmessages, so compare Blue vs Green using ESC per-switch port stats + redundant-transport NetworkA/B fields, not by recorder. The LRU power-up at 21:50:46-21:51:47 (VSC->QI->FCC) is pre-test, not a storm reboot -- always check reset timestamps against the window.
- Root cause: N/A (pass). Caveat: the storm rate observed at the switch (~11k fr/s avg) is below the 50k-250k pkt/s/FCC pre-fix reboot range quoted in 5.1 -- confirm the injected rate from the send_fc_arp_storm.py log if it matters.

### RC-2 S4SYSV-6667 iter0 Loss of Uplink B1-B2 then G1-G3 -- PASSED, SCITL2 (data 2026-11-30; analyzed 2026-12-03)
- Window 21:55:34-21:59:59Z (inject B1-B2 21:55:42, G1-G3 21:56:23). HRR 306a/307a; sim = hrr-0001208e/f (Duke wrote "hrr-00001208" -- not a real ID). Build s4tc-v3.13-b004.
- UPLINK PORT MAP (learned from data, SCITL2): B1-B2 = Blue ESC e1 eJ6Pair1 <-> e2 eJ8Pair3; G1-G3 = Green ESC e4 eJ8Pair3 <-> e6 eJ6Pair1. Uplinks are the gig ports (SQI 7 when up, 0 when down). (Positions: Blue1..3 = e1..e3, Green1..3 = e4..e6.)
- GOOD/expected signature: in eesclruportnetworkphystatusmessage, CopperPhyHasLink 1->0 on exactly those 4 ports, bracketing each inject (G1-G3: last-up 21:56:22.99, down by 21:56:27.02); no other port changes; no LRU reboot (ProcessorUptime continuous, 48 Blue / 47 Green LRUs).
- CAS (emissiondisplayactivecrewalertsmessage, CrewAlertIdsString): 1st loss -> SwitchFailB1/B2 + Switch1/2Degd at +5 s (21:55:47.5), Epu4Fault flicker. 2nd loss -> at +1.5 s (21:56:24.5) SwitchFailG1/G3, Switch1FailDual, NavChFail, AirDataFault, Aileron1Fail, Rudrvator2Fail(/5 transient), Epu1Degd, Epu faults settling by 21:56:35.
- ISM signature of the 2nd loss = FCC2 isolated from part of the actuator set: Channel2InvalidCounter saturated at 2000 on QI e1A/e2A/e4A/e6A, Aileron e1, Ruddervator e2/e5, VNC e1 (2040); FCC e2 Channel1 120-520 on its QI/CSI/Nav inputs. Other two channels stayed at baseline (20) -> 2-of-3 voting retained. Matches findings 5.4 ("after loss of the 2nd uplink pair FCC2 fails...").
- Restoration (after the test window): links back 22:00:55-22:01:30; a one-sample ~99% NetA/NetB loss spike (loss% >100 on some rows = stats artifact on re-link) at 22:01:10; ISM back to baseline by 22:01:40; CAS cleared at ~22:02:41 (consistent with an FCS reset, findings 5.4).
- Caveats: MDC e2 CAS list lagged MDC e1 during the dual loss (only showed the full set at restoration, 22:01:10) -- the two MDCs don't line up (findings 1.3), so worth a look. Green eDualRadioGround e1 telemetry has pre-existing intermittent 5-25 s gaps (bench artifact, before the injections too).
- Root cause: N/A (pass). Expected degraded state = loss of FCC2's path to a subset of actuators/VNC1, tolerated by triplex voting.

### RC-3 S4SYSV-4627 iter0 Total loss of an ESC -- PASSED, SCITL2 (data 2026-11-25 21:23:40-21:26:50Z; analyzed 2026-12-03)
- Failed ESC identified from data = **Blue 3 (ePodlSwitch e3)**. inj1 21:24:00 -> CAS SwitchFailB3 at 21:24:00.7 + B1's uplink to B3 (e1 eJ8Pair3) link down by 21:24:00.9 while ESC e3 still transmitting (= data/uplink cut); inj2 21:24:10 -> ESC e3 telemetry stops 21:24:08.1 (= power off; lab log ~2 s late).
- GOOD signature (single-ESC loss): every LRU behind B3 (FCC3, VSC3, VNC3, QI 2B/3A/5A/6B, Aileron 2/3, Ruddervator 3/6, BMS4, ECC1, VSC-Ground 1-3) disappears from the BLUE recorder only and stays alive on GREEN; no LRU reboot; CAS limited to SwitchFailB1/B2/B3 + Switch1Degd; ISM only transient (FCC3 ch1 92, QI e4A ch3 32), no saturated channel.
- SCITL2 Blue uplink ring (from RC-2/3/4): B1-B2 = e1 J6P1<->e2 J8P3; B1-B3 = e1 J8P3<->e3 J6P1; B2-B3 = e2 J6P1<->e3 J8P3(presumed). Green analog: G1-G2 = e4 J6P1?<->e5 J8P3; G1-G3 = e4 J8P3<->e6 J6P1.

### RC-4 S4SYSV-6322 iter0 Total loss (power+data) of a critical pair -- PASSED (record level, steps blank), SCITL2 (data 2026-11-25 21:37:22-21:45:03Z)
- Failed pair from data = **critical pair 1: Blue 1 (e1) + Green 1 (e4)**. inj1 21:41:53 -> SwitchFailB1/B2 21:41:55.6; inj2 21:42:00 -> ESC e1 telemetry stops 21:41:59.0; inj3 21:42:09 -> FcsChFail/Aileron1Fail/NavChFail 21:42:08.6, SwitchFailG1/G2 21:42:10.6; inj4 21:42:14 -> ESC e4 telemetry stops 21:42:14.45. So power+data on B1, then on G1.
- Pair-1 equipment set (dark on BOTH nets after 21:42:14): QI e1A/e2A/e4A/e6A, Aileron e1, Ruddervator e2/e5, VNC e1, VSC e1, BMS e2, MDC e2, DualRadioAir e1. They ran on G1 power for the 15 s between B1 and G1 loss (dual-feed works). Same set that lost FCC2 in RC-2.
- FCC1 survives Green-only and FCC3 survives Blue-only, so FCC1<->FCC3 share no network (ISM FCC1 ch3=920, FCC3 ch1=920) -> persistent CAS FcsChFailDual; FCC2 still on both. Persistent CAS: Aileron1Fail, Rudrvator2Fail, NavChFail, AirDataFault, Epu1Degd, Epu2Fault, Batt2EstInvalid, Switch1/2/3FailDual, FcsChFailDual. No reboot of any surviving LRU.
- Bench notes (both cases): SCITL BMS PNC voltage reads 0 V (emulated BCDM / PSU surrogate), so HV removal can't be seen directly; power vs data is inferred from telemetry silence. Whole-bench power cycles at 21:27:51-21:32:33 and 21:45:35-21:49:57 come AFTER each CSFL (between-case restore), not test effects. The sim HRR is hrr-0001208e/f (dispatch wrote hrr-00001208e).

### RC-5 S4SYSV-13952 iters 1-4 ARP storm -- all PASSED (record), SCITL2 2026-11-25 (analyzed 2026-12-03; extends RC-1)
- Storm always enters at Blue ESC e3 eJ7Pair3 (STE port) in fixed **~150k-frame chunks** (Rx delta = n x 150k). Chunks: it0 6, it1 6, it2 6, it3 8, it4 4. Lower-bound peak rate = chunks per ~23.7 s MAC sample: it0 >=19k, it1 >=15k, it2 >=19k, it3 >=25k, it4 >=13k fr/s (RC-1's "~11k avg" was diluted over 80 s).
- **Target changes per iteration** -- find it from the ESC egress Tx excess on the SAME port index across Blue ESCs (plus e3 J8Pair4 = HRR mirror, e3 J8P3/J6P1 = uplinks):
  it0 J6Pair4 x3 = FCC (rx ~3.8k fps); it1 J6Pair3 x3 = VNC (tentative); it2 J6Pair2 x3 = VSC (tentative); it3 J4Pair1 x3 + e2 J7Pair2 = BMS x4; it4 J8Pair2 on e1/e2 = MDC x2.
- SCITL2 Blue LRU port fingerprint (rx fps, 22:12-22:15 quiet): J6P4 ~3.8k = FCC; J6P3 ~755 (3) VNC?; J6P2 ~681 (3) VSC?; ~1526 ports x12 = QIs (e1/e2: J4P3,J4P4,J5P3,J7P1; e3: J4P3,J5P3,J5P4,J7P1); ~363 x10 = ailerons+ruddervators; ~463 x4 = BMS; J8P2 ~930 (e1,e2) = MDC.
- Response signature follows the target: FCC target -> actuator ISM rises (it0); VNC target -> FCC ISM blip 184 for <10 s (it1); VSC/BMS -> nothing beyond baseline 20-blips (it2/it3); MDC target -> MDC TimeSyncOffsetTransport Network-A loss 33-71% for ~2 s per injection, combined loss <=0.83% (it4).
- All iters GOOD: no ProcessorUptime reset / _cmesg_node_start_count change / >3 s gap (48 Blue / 47 Green LRUs), assert size flat, PHY flaps 0, MAC CRC/FCS/policing/broadcast/runt/max-age/unknown-flow = 0, transport DetectedNodeReset/CRC/OutOfSync = 0, no Green footprint.

### RC-6 S4SYSV-4839 iter0 EPU Operation With Loss of FCC(s) (PoDL FCC1 then FCC2) -- PASSED, ITL (data 2026-11-25 17:59:43-18:07:12Z; analyzed 2026-12-03)
- HRRs with data: hrr-0000155a (Blue, ESC e1-e3) + hrr-0000156a (Green, e4-e6) cover the window (both start 17:52:05); 93a/1125e/1125f also present. Registry (hrr_recorders_info) labels **1125e = simulation, 1125f = emulation** -- confirmed CORRECT by Zoe 2026-12-04 (the ITL Onboarding deck had e/f reversed; the HRR-by-lab note above is now fixed to match).
- ITL FCC ports match the 2.1B POR map: FCC1 = e1 J6Pair4 (Blue) + e5 J6Pair4 (Green); FCC2 = e2 J6Pair4 + e6 J6Pair4; FCC3 = e3 + e4 J6Pair4.
- GOOD signature (FCC PoDL loss, dual-fed LRU): Blue side cut first, then Green ~2-3 s later (FCC1 last Blue 18:03:34.7 / Green 18:03:37.7; FCC2 18:04:38.7 / 18:04:40.7). Consumers keep FCC until BOTH sides are gone: ISM ch rise 18:03:38.5 (ch1) / 18:04:40.9 (ch2), saturate at 1000 ~5 s later on all 12 QI + 4 aileron + 6 ruddervator + 3 VNC consumers; ch3 (FCC3) stays at baseline 20 -> FCC3 sole command source. CAS FcsChFail +5 s, FcsChFailDual +3 s; NO SwitchFail, NO Epu fault/degd CAS. ESC eFuse stays eEnabled at 60 V, current drops ~0.06 A -> 0.005 A (cut is downstream at the Jewel PoDL rig, not the ESC eFuse). No LRU uptime reset / >3 s gap, MAC drop counters 0, no PHY change other than the 4 FCC ports.
- Noise: Switch1Degd present all through the run (pre-existing); a 4 s Switch6Degd swap at 18:04:48-52 on both MDCs; Batt2EstInvalid flicker from 18:01:10 (before the inject). RadioSignalsTotalLoss on MDC e2 only (bench).
- Recovery (after the window): FCC J6Pair4 links back 18:11:00-18:11:24, FCC1/2 cold boot (uptime ~1.8 s) 18:11:11 / 18:11:39; then all 3 FCCs reset ~18:16:52 and all 12 QIs ~18:18:11 = between-case bench power cycle, not a test effect.
- Root cause: N/A (pass). PHY sample is ~24 s, so link-down times only bracket the event; use LRU message silence for exact timing.

### RC-7 LowVoltagePowerSupplyNominal CBIT latched on ESC Green1 (e4) + Green3 (e6) -- SCITL1 bench, NOT a test (data 2026-12-03; analyzed 2026-12-04)
- Context: Slack #scitl_1_test_data_review thread "SCITL1 Green 1 PoDL FI Box Issue" (CST-31306), Grafana goto/fUXr8zzOg (cookie expired -> resolved via the thread, not the URL). SW V3.13.01.
- SCITL1 HRRs: **268a = Blue (e1-e3), 269a = Green (e4-e6)**. These ARE in hrr_recorders_info as "SC-ITL: air blue/green net". 267a = SC-ITL ground blue net. (Earlier note said "not in registry"; that was WRONG, corrected 2026-12-04.) (the Lucid 267/268/269 numbers ARE SCITL1). Proof: e4 absent from 269a 12-03 01:35Z while e5/e6 present = "G1 not on HRR2".
- CAUSE (high confidence): 28V avionics eFuse **J2 pair3** latched `eDisabledAndFaulted` on e4 (GDU02 LHS) and e6 (GSB01 Garmin USB Charger) -- the ONLY faulted avionics eFuses on either recorder. Table main.hrr.eescavionicsportpowerstatusmessage, EPortName='eJ2Pair3'. Matches Andrew Boeger's ESC event log ("eFuse J2.3" on G1+G3).
- BAD signature: EEfuseState=eDisabledAndFaulted, StatusWordRegister 6465 (0x1941 = OFF + POWER_GOOD# + MFR_SPECIFIC + UNKNOWN), StatusMfrSpecificRegister 128 (0x80), current ~0 A, BUT OutputVoltage ~29.6 V = Vin (FET off yet output held up -> FET-health-type fault: shorted FET or output back-driven). GOOD (healthy-disabled) port: state eDisabled, SW 2113 (0x0841), Mfr 0, Vout 0.07-0.19 V. GOOD enabled: eEnabled, SW 0, Vout ~29.6 V, load current.
- Re-faults at every ESC power-up (node_start_count 1679->1684 e4, 1985->1992->1997 e6) -> persistent physical condition, not a stale NVM latch. LONG-STANDING: e4 J2.3 faulted on every 269a day back to >=2026-06-01; e6 J2.3 was eEnabled (~0.02 A) through 2026-09-12, faulted from 2026-09-18 on. So unrelated to the 12-02/03 PoDL FI box swap (J2 is power-only, not through the PoDL box).
- Corroboration: GDU02 dual-fed (G1 J2.3 + B3 J2.3); B3 e3 J2Pair3 carries 0.63 A (highest J2.3 on bench) = GDU2 running on B3 alone -- [B3 BACK-FEED THEORY REFUTED 2026-12-07: B3 J2.3 commanded off 12-04 17:29:34-17:39:04Z (Rashad), GDU2 went dark, e4 J2.3 Vout stayed 29.57-29.62 V at ~0 A -> the 29.6 V is e4's own output, and G1 delivers nothing to GDU2.]
- Ruled out: ESC LV input (60V diode-OR 59.5-59.8 V, 28V iso 29.7 V, all three alike), rails 12/3.3/1.0 V nominal + PowerGood, e4 60V uplink input = 0 V in the 20:27-21:00Z session (G1-G2 uplink down, fixed by J6-1 bypass) but 50.6 V after 22:15Z while CBIT persisted -> uplink is not the remaining cause. Uplink Vin ~50.5 V on all Green ESCs (< 54 V spec) = bench baseline.
- **CBIT LOCATION (use this for any ESC/LRU CBIT):** main.hrr.**ebuiltintestreportmessage** -- per-LRU parallel arrays `TestIdArrayString` (test name, e.g. 'LowVoltagePowerSupplyNominal') + `EStatusArray` (eTestReportingPassing / eTestReportingFailure / eTestHasNotRun / eTestDeactivated); filter _date + _hrr_id + _category_of_originator='ePodlSwitch' + _position_of_originator, then posexplode(TestIdArrayString) and take EStatusArray[k]. ~1 Hz, 80 tests/ESC. NOT a column -> information_schema LIKE '%lowvoltagepowersupply%' finds nothing. Related: ebuiltintestsummarymessage.AllBuiltInTestsNominal, econtinuousbuiltintestreportmessage (no position cols), econtinuousbuiltintestoverridemessage. Sibling ESC CBITs: HighVoltagePowerSupplyNominal, LowVoltageUplinkPowerSupplyNominal.
- CBIT timeline 269a 12-03: S1 (ESC boot nsc e4 1679/e5 1923/e6 1992): all three pass for first ~2 s after the HRR starts, then e4 + e6 LowVoltagePowerSupplyNominal FAIL at 20:27:02.4/.7 (steady, to 21:00:37 end); **e5 also FAILS 20:27:12.7-21:00:37** = e5 eJ8Pair3 (60V uplink output to G1) eDisabledAndFaulted 0.07 V SW 10321, and e4 LowVoltageUplinkPowerSupplyNominal FAIL 20:27:11.4 (no uplink input). S2 (after fresh PoDL box, nsc 1684/1928/1997): from first sample 22:15:45 e5 PASS (J8P3 enabled 60.18 V), e4 uplink CBIT PASS, but e4 + e6 LowVoltagePowerSupplyNominal still FAIL steady to 22:54 -- the only faulted eFuse left on e4/e6 (equipment + avionics) is J2Pair3. => LowVoltagePowerSupplyNominal = OR over the ESC's eFuse fault states (60V equipment + 28V avionics), not a supply-rail measurement. Differential across e5 proves it.
- RC-7 eFuse SWEEP (all 6 ESCs, 268a+269a, both 12-03 sessions; avionics + equipment tables): genuine faults = ONLY e4 J2P3 + e6 J2P3 (steady, both sessions) and e5 J8P3 60V uplink->G1 (eDisabledAndFaulted SW 10321=0x2851, 0.07 V out / 60 V in, steady S1 only, cleared after the PoDL box swap). Healthy baselines: avionics enabled SW 0 (or 0x0801 while ramping); avionics commanded-off SW 2113=0x0841 at 0.07-0.19 V; 60V equipment enabled SW **2049=0x0801 is NORMAL** (equipment table has no OutputCurrent values -- null). Benign: single-sample eDisabled at session start (lights 'Starts Disabled'), shutdown edge at 21:00:37 (e3 J6P3 eUnknown 0 V, e3 J1P3 4.76 V / Vin 16.5 V), and lights flashing after ~22:43 (J1P2 = strobes, sampled ~19 s so they alias) incl. ONE e4 J1P2 sample SW 22609=0x5851 (IOUT_OC + MFR 0x02) at 22:46:13.8, state eDisabled (not Faulted), gone next sample -- watch item only.
- **ESC EVENT LOGS -- where they live (answered 2026-12-04, RC-7 follow-up):** the ESC "Event Logs" engineers quote (e.g. Andrew Boeger's "eFuse J2.3" on G1/G3) are runtime **CEventLoggerMessage** telemetry the ESC multicasts on the network, recorded by the HRR -> **main.hrr.eeventloggermessage** (EventCode, EventCodeString, Int32Parameters, _position_of_originator; filter _category_of_originator='ePodlSwitch'). Backup copy: **main.hrr.eeventsummarymessage** = rolling list of the 24 most recent EventCodes (individual event msgs can be throttled when the ESC is busy -- Karl Garcia/Sean Harre, #sw-rbt-esc 2026-02-16). Decode EventCode via schema.az.joby.aero / sw-schema swagger with the build USID, or the event_logger_database yaml (purple_rain_2). Grafana has a CErrorMessage/event dashboard (Sean Harre). NOT the same as enonvolatilebitfailurelogmessage / ebitfailurerequestwritenvmmessage (BIT-failure NVM log). The only ESC artifact pulled off the box itself is ASSERT_DEF via the ACT tool (ARINC-615-style file download). RC-7 data: 269a e4 + e6 EventCode 1404 LowVoltagePowerSupplyAvionicsFailure Int32Parameters ["2","11","3"] (= J2, pair 3; middle field likely a status/reason code, not confirmed), e6 from 01:35Z, e4 from 20:26:56Z, repeating to session end.
- **RC-7 CBIT HISTORY (269a, all 287 data days 2025-05-28..2026-12-04; analyzed 2026-12-04):** LowVoltagePowerSupplyNominal is only reported from **2025-10-07**. On blank days the test is NOT IN the report at all (other SW builds, e.g. 2025-05-28..10-04, 12-18..01-14, 04-21..05-18, 06-12..06-24) = no visibility, not a pass. **e4: FAILS on every one of the 179 days it is reported (never a passing day)** = chronic since the first day it could be seen. **e6: intermittent, then chronic**: 73 fail / 113 pass days. Failed 2025-10-07..11-11 (mixed pass/fail within days), then mostly PASS with isolated fail days (11-13, 12-16, 01-17, 01-20..01-30 run, 07-08, 08-05, 08-28, 09-01, 09-11), and **steady FAIL every day from 2026-09-18 on** [CORRECTED 2026-12-08: WRONG -- e6 J2.3 is INTERMITTENT; see CORRECTION + RULES at end of file] (last pass day 09-12). Small pass counts on fail days = the ~2 s pass right after ESC boot. Method: per-day aggregate, array_position(TestIdArrayString,'LowVoltagePowerSupplyNominal') -> EStatusArray[k-1] (guard k>0); full scan ~13 min, so poll by statement_id (query history API: GET /api/2.0/sql/history/queries with JSON body filter_by.user_ids + warehouse_ids).
- **RC-7 HARNESS vs ESC (analyzed 2026-12-07):** e6 (GSB) = **ESC-internal FET conduction, not harness**: Mark's iPad charge via GSB 12-07 13:03:08 PST -> 269a e6 J2.3 OutputCurrent 0.80-0.99 A 21:03:15-21:04:31Z, Vout 29.42 / Vin 29.44, while state stays eDisabledAndFaulted (SW 6465, Mfr 0x80). Current is flowing OUT through an eFuse that reports off = shorted / stuck-on FET (back-feed can't source forward current to the load). GSB wiring fixed/OK after Tyler's 12-04 USB pinout update. e4 (GDU2) = FET signature plus an OPEN downstream: Vout ~Vin with no load, and GDU2 gets nothing from G1 (see the refuted B3 back-feed note) -> check the G1 J2.3 -> GDU2 harness, lemo, polarity (Ross: GSB polarity was flipped on the aircraft) and GDU2's G1 input. Context (Ross Pimentel, #scitl_1_test_data_review 2026-12-04): lab -011 ESCs have a 28V FET that can't handle high load capacitance in all conditions; fixed in -013 (ECR-6518, ECR-6904, PTH-67439); 6x -013 at ITL; -011 repairable at 980. Sean Harre 2025-11: -009 SW ignores FET faults on J2-3/J2-4 (known HW issue), -011 does not. SCITL1 received 6 -011 ESCs from SN101 on 2026-09-17 = e6 onset (09-18). Tracked as CST-31326.
- **RC-7 J2.3 PORT-STATE TIMELINE 2026-09-01..12-08 (269a, analyzed 2026-12-08):** [SUPERSEDED 2026-12-08 -- e6 J2.3 is INTERMITTENT, not 'every day'; even 09-24 was ~52% faulted / 48% enabled. See CORRECTION + RULES at end.] e4 J2.3 eDisabledAndFaulted (SW 6465) on EVERY data day (36/36), incl. 09-01 (and earlier back to >=06-01); never eEnabled. e6 J2.3 eEnabled ~0.02 A on 09-01..09-12 (last healthy 09-12 02:58:58Z), eDisabledAndFaulted from first sample 09-18 17:23:54Z on EVERY data day through 12-08 (onset window = 09-12..09-18, no data between; = the 09-17 -011 ESC swap). **09-24: BOTH faulted all day** (572/571 samples 00:00-23:59Z, Vout 29.60/29.64 = Vin, ~0 A). No gaps other than days with no recording. Faulted values: Vout = Vin 29.2-29.7 V, I ~0 (e6 0.99 A only during the 12-07 iPad charge).
- **EVENT CODE NUMBERS ARE RENUMBERED PER SW BUILD -- never filter ESC events by integer EventCode across builds; use EventCodeString.** LowVoltagePowerSupplyAvionicsFailure = 1397/1366 (09-01..09-21), 1369 (09-22), 1374 (09-23..11-02, 10-09..10-15), 1370 (10-22/23, 10-30, 11-03..11-17), 1240 (11-19, 11-21), 1404 (12-03 on, V3.13.01). On 12-03+, 1374 = SetEfuseStateFailed. So "1404 first appears 12-03" is a build artifact; the avionics-failure event fires on e4 every day from 09-01 and on e6 from 09-18 (plus a 09-01 02:47-03:05Z all-ports power-cycle transient on e6 while J2.3 stayed eEnabled). Int32Parameters (connector,status,pair) only present in the 09-01 build and V3.13.01; NULL in the builds between. A Grafana panel keyed to EventCode 1404 shows nothing for Sept, which explains the "Sept 24 not faulted" panel.
- **knowledge/esc_event_log_panels.md** -- ESC event/error-code Grafana panels -> Databricks, works for ALL LABS (ITL/SCITL1/SCITL2; see its LAB-AGNOSTIC section). V3 ESC CMessage Overview (uid d634c76f-84a7-40d4-801a-bd06446851cf) panel 539 'Event Logs' = InfluxQL distinct(EventCode) FROM eEventLoggerMessage WHERE _category_of_src_ip='ePodlSwitch' GROUP BY _position_of_src_ip (raw ints only); panel 514 = eEventSummaryMessage.EventCodes; 511/301 = legacy eErrorMessage.ErrorCode; V1 (uid f6b60a25-...) has no EventLogger panel. DATA: main.hrr.eeventloggermessage (EventCodeString already decoded) / eeventsummarymessage (EventCodesString). Includes ready SQL + the ESC event codes seen. No standalone decoded event dashboard exists (Cooper's Databricks app never shipped).


## PRIMARY ESC EVENT/ERROR-CODE DASHBOARD -- ALL LABS (Zoe, 2026-12-04)
Sean Harre's **FT-DI 2.1 ESC CMessage Overview - V3** is the go-to Grafana dashboard for ESC
event/error codes, including the **"Event Logs" panel (id 539, row CPU)**. UID
`d634c76f-84a7-40d4-801a-bd06446851cf`. Matches the V3.13.01 build. Use it for CONTEXT ONLY
(panel definition, which recorders/window, which codes) then pull the DATA from Databricks
`main.hrr.eeventloggermessage` (EventCode / **EventCodeString** decoded / Int32Parameters;
filter _category_of_originator='ePodlSwitch', _position_of_originator).
- SCITL1-prefilled link (268a Blue / 269a Green, LABS-DI hrr JAS4-1 sst datasource):
  https://grafana.ft.di.joby.aero/d/d634c76f-84a7-40d4-801a-bd06446851cf/ft-di-2-1-esc-cmessage-overview-v3?orgId=1&from=1782239640000&to=1782239759000&var-db_catalog=LABS-DI%20Data%20Catalog&var-prefix=LABS-DI&var-db=LABS-DI%20hrr%20JAS4-1%20sst&var-blue_recorder=hrr268a%20%7C%20hrr-0000268a%20%7C%20SC-ITL:%20air%20blue%20net%20%7C%20labs.di&var-green_recorder=hrr269a%20%7C%20hrr-0000269a%20%7C%20SC-ITL:%20air%20green%20net%20%7C%20labs.di&var-blue_hrr_id=hrr-0000268a&var-green_hrr_id=hrr-0000269a&var-sessions=All&var-BistId=
- Open the Event Logs panel full-screen: append `&viewPanel=539` to that link.
- Full panel->Databricks map (this + the summary/error panels): knowledge/esc_event_log_panels.md.
- **ALL LABS (verified 2026-12-04):** the same dashboard and the same Databricks query work for ITL, SCITL1 and SCITL2.
  Only the blue/green recorder choice changes: ITL 155a/156a, SCITL1 268a/269a, SCITL2 306a/307a (Blue=e1-e3, Green=e4-e6,
  so query both). Template SQL, one example per lab and the verification counts are in
  knowledge/esc_event_log_panels.md section "LAB-AGNOSTIC USE -- ALL LABS". Checked: 156a and 307a both have
  ePodlSwitch eeventloggermessage rows (ITL: only background 1406/1407; SCITL2 12-04: also 1365 + 1374).


## CORRECTION + OPERATING RULES (added 2026-12-08, after the J2.3 timeline error)

### CORRECTION -- e6 J2.3 fault is INTERMITTENT, not continuous
Verified from the influx sst archives (the datasource Grafana panels use), which have far more
day-coverage than the ~36-day main.hrr subset used before. e6 (SCITL1 Green3) J2.3
`eDisabledAndFaulted` fraction per DATA day, 2026-09-01 .. 2026-12-08:
- 09-01..09-17: 0% (healthy / eEnabled).
- 09-18 first fault (~40% of samples). Then FLICKERS on/off, never continuous. **All per-day %s below use LOCAL (America/Los_Angeles) day boundaries; UTC-day bucketing shifts them (e.g. 09-24 = 68% LOCAL vs 52% UTC) -- ALWAYS state the convention.**
  Fully-clean (0% faulted) LOCAL days: 09-19, 09-27, much of mid-Oct (10-02/03/04/11/12/16-21/25-29), most of Nov (04/05/07-11/13-15/17/18/21-30), 12-01, 12-05, 12-06.
  Faulted LOCAL days range ~1-68% of samples; worst: 09-24 68%, 09-22 52%, 10-15 50%, 10-06 42%, 09-18 40%, 11-02 37%, 09-28 33%, 10-07 33%.
- It NEVER hardened to a continuous/latched fault through 12-08; even the worst days are
  mostly-enabled. => degrading/CONDITIONAL FET fault (load/temperature dependent), which fits
  Ross Pimentel's '-011 28V FET cannot handle high load capacitance in all conditions'.
- Even 09-24 (the old 'both faulted all day' example) was ~68% faulted / 32% enabled on e6 (LOCAL day; 52% on a UTC day) -- NOT all day. The old 'every data day since 09-18' came from counting only the faulted samples
  in a biased main.hrr subset and missing both the enabled samples and the clean days.
- e4 J2.3: RE-VERIFIED in main.hrr 2026-12-08 (see RC-8 below): faulted on every valid sample of every data day 2025-05-28..2026-12-07; influx cross-check still PENDING (Grafana 401).
- Source: influx datasource f5da146b (LABS-DI old sst <=2026-11-25, db hrr_jas4-1_labs_01) +
  e4651f82 (LABS-DI current sst, db hrr_jas4-1_labs_02); measurement
  eEscAvionicsPortPowerStatusMessage; EEfuseState is a TAG. Per-day query:
  count("OutputVoltage") WHERE EPortName='eJ2Pair3' AND EEfuseState='eDisabledAndFaulted' vs
  ='eEnabled', GROUP BY time(1d).

### RULES -- do not repeat this mistake
1. DATA IS SPLIT ACROSS STORES. Never conclude a timeline from one store. For any window check
   main.hrr (Databricks) AND the influx sst archives: old '<= 2026-11-25' (LABS-DI uid
   f5da146b, db hrr_jas4-1_labs_01) and current (uid e4651f82, db hrr_jas4-1_labs_02). main.hrr
   can be MISSING whole days that exist in the influx archive; the FT-DI -> LABS-DI rename
   scattered older data. If a store lacks a day, SAY SO and check another before concluding.
2. NEVER interpolate across gaps. Data on day A and day C but not B does NOT mean the state held
   on B -- report 'no data for B'. Do not infer 'continuous' / 'every day' from a subset; count
   clean vs faulted days explicitly, and for a partial-fault day give the FRACTION, not 'all day'.
3. SEPARATE MEASURED FROM INFERRED in every answer. State what was observed vs assumed, give
   confidence, and name the store + window actually queried.
4. BUILD-SPECIFIC decodings are not universal: EventCode integers renumber per SW build (use
   EventCodeString); CBIT-to-fault mappings can differ per build. Verify per window.
5. CBIT self-report (ebuiltintestreportmessage.EStatusArray) is NOT the same signal as the raw
   eFuse register (eEscAvionicsPortPowerStatusMessage.EEfuseState). A Grafana CBIT panel plots
   the self-report. Cross-check BOTH before declaring a panel wrong -- usually the panel is
   right and the narrative is what's off.


### DATA-ANSWER RIGOR STANDARD (applies to EVERY data question, not just J2.3)
For ANY question answered from telemetry / the DB, ALWAYS do all six:
1. STORE & WINDOW: name the store(s) queried -- main.hrr (Databricks) vs influx sst old
   (<=2026-11-25, LABS-DI uid f5da146b db hrr_jas4-1_labs_01) vs current (uid e4651f82 db
   hrr_jas4-1_labs_02) -- and the exact time window. If a store lacks days in the window, check
   another store and SAY SO before concluding.
2. DENOMINATOR: state exactly what you counted and over what (e.g. "faulted / (faulted+enabled)
   samples"), and whether other states (eDisabled/eUnknown) and no-data periods are in or out.
   Give a FRACTION with counts; never say "all day" / "every day" from a subset.
3. TIME ZONE / DAY BOUNDARY: state the convention. InfluxQL `GROUP BY time(1d)` is UTC; for
   LOCAL (America/Los_Angeles) use `GROUP BY time(1d,7h)` in PDT / `time(1d,8h)` in PST (DST ends
   ~Nov 1), or bucket raw timestamps with zoneinfo. Different conventions shift per-day numbers --
   name which you used, and that Grafana panels display in local time.
4. SAMPLE RATE / COUNT: report sample counts and note if the message is sparse (e.g.
   eEscAvionicsPortPowerStatusMessage ~950/day, NOT 1 Hz) so "fraction of OBSERVED samples" is
   explicit and no-data gaps are understood as excluded, not zero.
5. MEASURED vs INFERRED: separate what you observed from what you assume; give a confidence; never
   interpolate across data gaps.
6. SIGNAL IDENTITY: confirm the exact measurement/field/tag is the signal asked about (e.g. CBIT
   self-report `ebuiltintestreportmessage.EStatusArray` is NOT the raw eFuse register
   `eEscAvionicsPortPowerStatusMessage.EEfuseState`); a Grafana panel plots one specific
   measurement -- verify which before judging it right or wrong.


## DATA ACCESS -- do NOT use Grafana (added 2026-12-08)
Grafana is NOT a usable data path from here: the grafana_session cookie expires
almost immediately and Grafana returns 401 through BOTH the saved cookie and the
gateway. Do NOT attempt Grafana for data pulls -- it only wastes time and the
influx archives behind it are effectively out of reach.
- PRIMARY SOURCE: the gateway Databricks tool (main.hrr.* etc.). Use it first.
- main.hrr can be MISSING whole days that existed only in the old influx sst
  archive (the FT-DI -> LABS-DI rename scattered older data). When a window needs
  the archive and only Grafana could have reached it, report those days as
  "no data available to me / out of reach" and say so plainly -- do NOT interpolate
  or conclude across the gap (per the DATA-ANSWER RIGOR STANDARD).
- QUERY EFFICIENTLY: prefer state-filtered COUNT queries (WHERE EEfuseState='...'
  with a bounded time window) over full-history table scans. Avoid long time.sleep()
  backoffs; if a scan is slow, narrow the window or bucket by day instead of
  scanning the whole table.


### RC-8 e4 (SCITL1 Green1) J2.3 eFuse fault ONSET search (analyzed 2026-12-08)
- STORE: main.hrr.eescavionicsportpowerstatusmessage, _hrr_id=hrr-0000269a, e4, LOCAL (America/Los_Angeles) days. Influx sst old/current NOT checked: Grafana returned 401 (gateway + cookie; no token.txt). Per-day table: knowledge/e4_J2P3_perday_mainhrr.csv.
- SCHEMA TRAPS: (1) EEfuseState is NULL before 2026-01-16 -> classify by StatusWordRegister. (2) Builds before ~2025-09-28 (and alternate builds 2025-12-05..2026-08-14) key the port by EEfuseName/EEfuseNumber (eEscAvionicsEfuseN), EPortName NULL, and the numbering is NOT J-order: **Efuse3 = J2Pair3** (fingerprint: the only SW 6465 port, Vout~29.5 V, ~0 A; Efuse7/8 = J1P1/J1P2 lights, Efuse2 = J2P2 60V). (3) Old builds leave StatusMfrSpecificRegister/IsValid NULL. (4) SW=0 rows with Vout=Vin=I=0 and IsValid=false are ZERO/INVALID records, not 'enabled'.
- RESULT: 269 data days 2025-05-28..2026-12-07; 151,827 faulted (SW 6465/6467) vs **0 enabled** samples; 10 other-SW transients; 1,414 zero/invalid. Faulted fraction of valid samples = 100% on all 266 days that have valid data (>99.5% on 7 days with 1-2 transients); 10-24/10-25/2025 and 08-24/2026 have only invalid records = no data. First record 2025-05-28 21:00:37Z is already faulted -> ONSET PRECEDES ALL main.hrr DATA (left-censored). No 'last healthy' sample exists in this store.
- GOOD reference = none for e4 J2.3; BAD = SW 6465 (0x1941), Mfr 0x80 (or NULL old builds), EfuseIsEnabled false, Vout = Vin ~29.5 V, I ~0.
- NEXT: earliest possible onset evidence must come from influx old sst archive (if it holds pre-2025-05-28 269a data), ESC install/serial history (CST-31326), or Andrew Boeger's ESC logs.

### RC-10 Green1 (e4) / Green3 (e6) J2.3 + LVPS CBIT -- fresh re-run 2026-12-17 (Zoe asked for last 24h)
- STORE/WINDOW: main.hrr (Databricks REST, PAT), _hrr_id=hrr-0000269a, _date>=2026-12-08; UTC timestamps. Influx not checked (Grafana unusable). Requested window 2026-12-16 17:42Z..12-17 17:42Z: **269a has NO data** (latest 269a record anywhere = 2026-12-16 01:53:09Z = 12-15 17:53 PST). SCITL1 Blue 268a DID record in-window (12-17 06:18-15:27Z) -> Green recorder/net not captured, cause unknown.
- 269a sessions since closure: 12-08 00:55-00:59Z, 12-10, 12-11, 12-12, 12-14 21:26-21:56Z = e4 AND e6 J2.3 eDisabledAndFaulted SW 6465 on 100% of samples (e6 too -- no clean session in this span), Vout=Vin 29.55-29.69 V, I<=0.009 A; LVPS CBIT ~99% Failure (passes = brief windows, e.g. 12-14 21:28:53-21:29:45Z).
- **12-16 01:25-01:53Z (only post-12-14 session): e4 + e6 J2.3 eEnabled SW 0, 82/82 samples each; LVPS CBIT Passing 4092/4092 reported (9 HasNotRun at boot), 0 Failure.** e4 Vout 29.67/Vin 29.67, I avg 0.007 max 0.021 A (GDU2 still draws ~nothing via G1; B3 e3 J2.3 still 0.66 A). e6 29.72/29.73 V, 0.033 A (= healthy GSB idle, matches 09-01..09-12 baseline).
- HARDWARE CHANGE (INFERRED, high confidence): _cmesg_node_start_count e4 1935 -> 13057, e6 2249 -> 8171 between 12-14 21:56Z and 12-16 01:25Z, while e5 continued 2179 -> 2215 = different physical ESCs at G1/G3. Matches Ludo (Slack #scitl_test_requests 2026-12-14) "...after the ESC swap on SCITL 1". Swap not confirmed in a daily update (those cover the SCITL2 -013 install, TEH-11665); dash number of the new units UNKNOWN.
- GOOD reference (new): J2.3 eEnabled SW 0, Vout~Vin~29.7 V, GSB idle ~0.03 A, LVPS CBIT Passing steady. BAD: SW 6465, eDisabledAndFaulted, Vout=Vin, ~0 A, CBIT Failure. ROOT CAUSE consistent with RC-7: ESC-internal (-011 28V FET); the fault followed the ESC out. OPEN: e4 G1->GDU2 path still delivers ~0 A with the eFuse ON = downstream open (harness/lemo/GDU2 G1 input) still suspected. Only 28 min of post-swap data -- e6's old fault was intermittent, so one clean session is not proof.
- RC-10 FOLLOW-UP (2026-12-17): LVPS CBIT pass rate = pass/(pass+fail), not-run excluded. 12-08..12-14 (5 sessions): e4 564/87,870 = 0.642%; e6 591/87,867 = 0.673%. 12-16: e4 + e6 4,092/4,092 = 100%. e4 J2.3 state: 12-08..12-14 eDisabledAndFaulted 2,004/2,004; 12-16 eEnabled 82/82, 0 faulted (no NULL-port rows hidden).
- **GDU2 LOAD-SHARE CALIBRATION (SCITL2 = healthy reference, same topology):** 307a e4 (G1) J2.3 0.288 A + 306a e3 (B3) J2.3 0.317 A = 0.605 A, split ~48/52. SCITL1 12-16: B3 e3 0.632 A (= the whole GDU2 load) vs G1 e4 0.0075 A (median 0.006 = noise floor; 268a e1 J2.3 reads -0.006 A with no load; GSB idle = 0.018-0.033 A). G1 Vout 29.674 V > B3 29.616 V, so a diode-OR should favour G1, yet G1 carries nothing => **G1->GDU2 path OPEN** (harness/lemo/GDU2 G1 input), NOT 'B side winning'. Agrees with the 12-04 B3-off test (GDU2 went dark). Inferred, high confidence; that 307a e4 J2.3 feeds GDU2 comes from the shared topology plus the matching ~0.61 A total.

### RC-11 REVIEW of lab-team ticket systest-collab#6b4s -- SCITL1 ESC DataCommunicationNominal cBIT (reviewed 2026-12-17)
- Verdict spot-check (main.hrr.ebuiltintestreportmessage, 'DataCommunicationNominal'): 268a 12-17 (data only from 15:02:29Z, the 14:27-15:02 part of the window is empty): B1 Fail 3249/3312 = 98.10%, B2 3249/3315 = 98.01%, B3 837/3315 = 25.25% (B3 failures span 15:02-15:20Z, ~18 min, then cleared). SCITL2 306a/307a 12-18 00:00-01:00Z: Fail 5.99-6.42%, all between 00:24:06 and 00:26:29Z (startup).
- **DataCommunicationFailure EventCode = 1242 on SCITL1 (s4tc-v5-b075) with Int32Parameters NULL; = 1406 on SCITL2 (s4tc-v3.13.02) with params [portIdx, reason, x].** Again: filter by EventCodeString. The SCITL1 event log can't attribute port/reason in this build.
- SCITL2 event-without-verdict examples: [11,9,0] (port 11, reason 9 throughput low) on 306a e3 / 307a e6 through 00:58-00:59Z while the verdict passes. 307a e4 [7,11,1] repeats to 00:59 (reason 11 = not in the ticket's enum); 307a e5 [10,5,489] x1.
- POWER: 268a e1/e2/e3 eJ5Pair2 + eJ7Pair1 60V equipment eFuses eEnabled SW 2049, ~60.1 V during the window -> 'not-in-use' in the PDIF does NOT depower the port; the ESC still sources PoDL. (Equipment table has no current -> load can't be seen.)
- RC-11 FOLLOW-UP (MAC/duplicate-path check, 268a 12-17 15:02-15:28Z): **eesclruportnetworkmacstatusmessage has NO source/learned MAC** -- it holds per-port MAC-layer counters (Rx/Tx frames and bytes, ~20 drop types); `_ether_src` = the ESC's own telemetry packet. There is no ESC FDB/MAC-learning table in main.hrr (eethernethardwarestatusmessage.MacAddress = an LRU's own self-reported MAC, no port). Link: eesclruportnetworkphystatusmessage (CopperPhyHasLink, SQI). Port key = ENetworkPortNumber 'eJ5Pair2'.
- Results: J5P2 Rx frames in window B1 245,310 / B2 244,980 / **B3 245,313**; J7P1 B1 888,191 / B2 887,119 / **B3 887,162**; link up on 100% of samples, SQI 59-63 on all three; **ZERO drops of any type** on these ports on all three; Tx to them ~176k / ~741k. => B3 is NOT dark (the ticket premise was wrong), and the switch forwarding plane accepts and forwards these flows (no policing/unknown-flow/port-enforcement drops) -> the 'not in use' disagreement is in the ESC cBIT/PDIF port-position mapping, not the switch config. No loop signature (no broadcast drops). Within-ESC J5P2 ≈ J5P1 (Δ11 B1, Δ16 B2) = identical schedules; counters can't tell dual-homing from twin LRUs. B3 extras: J7P3 (gig, linked only on B3, SQI 7) 2,673 InvalidVlanId + 5,963 broadcast drops; J7P4 1,576 broadcast drops = lead for B3's 15:02-15:20 failures. act-central: SCITL1 build = s4tc-v5-b091 (not b075).
