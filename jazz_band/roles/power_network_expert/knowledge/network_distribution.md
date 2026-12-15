# S4 Network Distribution — topology, IP ranges, uplink behavior (ITL + aircraft)

> Joby confidential (EAR ECCN 9E991 class). Keep on Joby infrastructure. Source: "ITL Onboarding"
> deck by Zijun Cheng (personal OneDrive), slides "S4 Network Distribution" (slide 3 diagram) + its
> "Notes" slide + "ITL Concept" + "Useful Links". Provided by Zoe 2026-12-03 as primary Herbie doc.
> Companion to network_architecture.md (the design report) and esc_power_distribution.md.

## Cable / line legend (on the network-distribution diagram)
- **Brown lines = HV power cables.**
- **Black lines = network cables for LRUs** (the JPoDL 60V power+data drops from an ESC to its LRUs).
- **Blue lines = uplinks between ESCs** (ESC-to-ESC), also 60V PoDL; **data travels over the uplinks
  between LRUs** (so an LRU on one ESC reaches an LRU/ESC on another via the uplink chain).

## Networks & IP ranges (KEY)
- **Blue ESCs provide the blue network: `192.168.144.xx`.**
- **Green ESCs provide the green network: `192.168.145.xx`.**
- They are **60V PoDL pairs** ("everything said twice" — blue and green carry the same data).
- An LRU's static IP tells you its network: `192.168.144.*` = blue, `192.168.145.*` = green. (In
  main.hrr, filter `_ip_src` / `_ip_dst`; the dashboard filters `_ip_src` e.g. `192.168.144.50`.)

## Uplink behavior — important diagnostic rule
- Uplinks are **60V PoDL** between ESCs. Static routing, <=2 hops (see network_architecture.md).
- **If the UPSTREAM ESC is powered by HV, it can still communicate with a DOWNSTREAM ESC and the
  LRUs further down through the uplink EVEN IF the downstream ESC is NOT powered by HV. HOWEVER, the
  60V power will be MISSING on the downstream PoDL.**
  -> **Signature to recognize:** downstream LRUs show *comms/data alive* (frames still flow over the
  uplink) but their *PoDL power is gone* (eFuse output 0V, LRUs unpowered). That is "downstream ESC
  lost HV, upstream ESC still feeding the data plane" — NOT a data-network fault. Check ESC HV/BCM
  input before blaming the network.

## Battery -> ESC mapping (LAB = AIRCRAFT — identical)
- **Both ITL lab and aircraft (confirmed by Zoe, 2026-12-03):** battery1->Blue1, battery2->Blue2+Blue3,
  battery3->Green1, battery4->Green2+Green3 (see esc_power_distribution.md).
- The ITL and aircraft battery->ESC maps are the SAME. (An earlier draft copied a deck note implying
  the lab differed; that is incorrect -- do not reintroduce it.)
- HV power supplies in the lab are emulated/real per side (see the deck's QI/CSI slides; that's Cory's
  domain): ITL has 2 high-power supplies matching battery 2 & 4 (real downstream) and 2 low-power
  matching battery 1 & 3 (emulated downstream).

## HRR recorder map — CORRECTED from the deck
**ITL HRR set:** `155a` (blue net) · `156a` (green net) · `93a` (ground) · `1125e` (**simulation**) ·
`1125f` (**emulation**).
- Registry-confirmed (hrr_recorders_info; Zoe 2026-12-04): **1125e = simulation, 1125f = emulation** (the deck had e/f reversed),
  and **93a = ground** is a distinct ITL recorder.
- SCITL2 (from Duke's triage): Blue `306a` / Green `307a` / sim `1208e`/`1208f`. (157/158 are NOT ITL.)
- HRR admin: https://hrr-admin.common.di.joby.aero/

## ITL concept (what is real vs emulated)
- **Real LRUs** + **Emulated LRUs** + **Simulation** feed the **Flight System**, with a **Test Pilot**.
- Sim supplies: actuator position/torque/speed, voltage/current, actuator loads, GPS, IMU, air data, temp, etc.
- So in ITL some LRUs are real hardware and some are emulated — a "fault" on an emulated LRU behaves
  differently from real hardware; confirm real-vs-emulated when a lab signature looks odd (lab artifact).

## Authoritative network DIAGRAMS (reference — login-gated; TRANSCRIBED via PDF export into lab_network_topologies.md)
- **ITL network drawing (Lucid):**
  https://lucid.app/lucidchart/05713038-ec7e-46b2-bb0f-66b9f45959c9/edit?page=Vl1uSXoTVIsy
- **SCITL network drawing (Lucid):**
  https://lucid.app/lucidchart/8bcb40af-3307-4e4f-9820-637022516e31/edit?page=0nw0tiXCy7dZ
- **ITL network mapping table (Excel, richard_owens OneDrive):** sourcedoc
  `{8b0c60de-d7c1-4760-a00b-0076df24d819}` on joby-my.sharepoint.com (richard_owens personal).
- These are the exact physical topologies; they require Joby SSO (Lucid). Transcribe into this file
  when a rendered/authenticated copy is available.

## Useful links (from the deck)
- ITL VFT: http://itl-vft01.lab01.joby.aero/
- Grafana (data review): https://grafana.ft.di.joby.aero/ (IFPCS dashboards; Herbie's primary =
  "Powered Network - IFPCS (V3 Software) - FMET & RBV", UID aabf0657-89a2-48dd-968a-cb08a716985a).
- Polarion (requirements / test cases / test runs).
- TeamCity (software builds): https://teamcity.na.joby.aero/
