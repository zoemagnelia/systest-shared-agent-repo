---
name: cindy-scope-is-flight-events
description: "FEEDBACK: don't route PoDL/VeriStand/lab-power questions to Cindy — her scope is the flight-events/recorder datapath and build-pipeline questions"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-18T00:29:51.713Z
---

**Rashad, 2026-09-17, verbatim: "cindy has nothing to do with this stop using her."** Said when I suggested taking the PoDL FI box / `podl_launcher_client` 665V energizing question to Cindy.

**Why I got it wrong:** Cindy had been right and fast twice — the flight-events datapath (ground HRR → ethernet radio → ESCs → ESC-mirror → air recorder, and rejecting my utility-listen workaround) and the FSDR/`tc-buildid` pipeline split (`flight_simulation_2p1_gcc` no longer builds the FSDR container). I generalised "Cindy is the authority who answers instantly" into "ask Cindy about any hard lab question," which is not her scope.

**How to apply:** Cindy = the flight-events / recorder datapath, and build-pipeline/artifact-ownership questions. NOT PoDL, NOT the PoDL FI box, NOT VeriStand, NOT lab power/HVDC. For those, route to the lab-team ([[supervisor-role-lab-team]]): investigation → Gattuso ([[agent-lab-write-gate]] keeps him read-only), implementation → Ronaldinho, or hold it for Rashad when it touches live HVDC. More generally: a named human's demonstrated competence in one domain is not a licence to route unrelated domains to them — check scope before naming a person, same discipline as [[no-speculative-descriptive-detail]].

Related: [[itl-flight-events-hrr-investigation]], [[itl-software-update-project]].
