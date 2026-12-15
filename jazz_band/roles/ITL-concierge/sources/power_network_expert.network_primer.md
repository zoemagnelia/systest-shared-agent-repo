# JAS4-1 Powered Data Network — Conceptual Primer (from Pilot Training Modules 1 & 2)

> Source: Joby S4 Pilot Training — "(LIVE) Powered Network 1 & 2." Joby proprietary / internal only.
> Note: Module 2's detailed **Failures** and **CAS** slides were image/diagram-only (no extractable text); those specifics are flagged below and should be pulled from the deck's failure slides + FCOM/AFM.

## 1. What it is
The Powered Network is the S4's **low-voltage backbone** doing **two jobs over one set of cables**:
- **Communication** — LRUs (the aircraft's computers) exchange data over Ethernet, instead of one giant central computer.
- **Power** — supplies **low-voltage DC (60 V and 28 V)** to every LV consumer (FCCs, VNCs, VSCs, displays, sensors, lights, HV-monitoring gear).

**Why a network:** direct point-to-point wiring of every computer would need **>4.3 miles** of cable; a single shared line causes message **collisions**. Solution = a **switch** (the **Ethernet Switch Computer, ESC**) that routes each addressed message to its destination, like a telephone switchboard. Extra simultaneous talkers double as **reserves** and improve accuracy. New risk introduced: **if an ESC fails, every LRU attached only to it goes silent** → hence the network is doubled.

**JPoDL — power + data on one cable:** most LRUs get LV power over the **same Ethernet cable** via **Joby Powered over Data Line (JPoDL)** (like USB carrying power+data). This is literally **why it's the "Powered" Network.** Non-networked devices (Garmin avionics, lights) get **power only**.

## 2. Blue & Green networks (redundancy)
- Two networks: **Blue** and **Green**. **Blue ESCs = PORT (left); Green ESCs = STARBOARD (right).**
- Virtually identical, carry the same traffic, **never communicate with each other** (two independent copies).
- **3 ESCs per network → 6 ESCs total** (Blue 1/2/3, Green 1/2/3).
- **Triple redundancy:** every flight-critical LRU exists as **three identical copies**, each with its own ESC.
- **"Everything is said twice":** almost every LRU **sends each message twice** (once per ESC it connects to) and **receives it twice** (once from a Blue ESC, once from a Green ESC).
- ESCs in the **same network** share connections (Blue1 & Blue2 do); ESCs in **different networks do not** (Blue1 & Green1 don't). Most LRUs connect to **two ESCs** (one Blue, one Green).

## 3. Components (plain language)
- **LRU** — any LV computer/device (FCC, VNC, VSC, sensors, displays, lights, HV-monitoring). Flight-critical types come in **three copies**.
- **ESC (Ethernet Switch Computer)** — the switch: routes Ethernet **and** supplies LV DC (60V/28V). Six total. Its failure silences LRUs attached only to it.
- **Buses / ports / uplinks** — each LRU attaches to an ESC via an Ethernet line; ESCs interconnect via **uplinks** so any LRU can reach any other. Failures can occur at an **ESC** or at its **network ports**.
- **JPoDL line** — the combined power+data cable.
- **HRR (High-Resolution Recorder)** — one **per network**; connects to each ESC on its network and gets a **copy of every message** (listen-only; **cannot transmit**). Automatic, no pilot action; ~12 h capacity; downloaded at recharge.
- **RDCs** — not covered by name in these pilot modules (treat as out of scope here until confirmed elsewhere).

## 4. Failure handling & Input Signal Management (ISM)
- **Single-ESC tolerance:** if Blue 1 fails, an FCC loses the Blue path but the **identical Green traffic still gets through** → no flight-critical LRU lost.
- **Critical pairs:** ESCs sharing a number (Blue N + Green N) share connections = a **critical pair**. Losing two **non-paired** ESCs still leaves all necessary data; losing **both of a critical pair** drops the LRUs connected only to those two — but **not catastrophic** due to triple redundancy (two other copies remain).
- **Key takeaway:** two near-identical independent networks + triple-redundant LRUs ⇒ no single ESC failure (and many two-ESC failures) causes loss of necessary data.
- **Input Signal Management (ISM)** — every component can do it; two functions:
  1. **Validity / source selection:** decide if an LRU's in/out signals are **invalid**; if so, tag own output invalid (don't trust) or tag incoming invalid and decline to use it — excludes bad sources.
  2. **Averaging of valid sources (voting):** for valid data, **average all valid sources** (e.g., FCC1+FCC2+FCC3 → Average). So "voting" = drop invalid, **average the survivors**.
- **Failure types:** an **ESC can fail**, or **its network ports can fail**. CAS warnings/cautions exist for switch failures with crew responses — but the exact CAS wording/steps were on image-only slides; **pull from the deck's failure slides + FCOM/AFM.**

## 5. Mnemonics / rules of thumb
- **Blue = port, Green = starboard.**
- **"Everything is said twice"** (once per network).
- **"3 and 3"** — 3 ESCs/network, 6 total; critical LRUs in 3 copies.
- **"Powered = power + data on one wire"** (JPoDL).
- **"Same number = critical pair"** (Blue N + Green N).
- **"Switch = switchboard."**
- **ISM:** *"Throw out the invalid, average the valid."*

### Open items (confirm from primary sources)
- Exact **CAS messages** + crew responses for ESC/port failures (image slides; see FCOM/AFM).
- **RDC** role (not in these modules).
- Which few LRUs are the exceptions to "almost every LRU" sends/receives twice (lights + Garmin = power-only; HRR = listen-only).
