# Herbie Hancock (power_network_expert) -- TODO (Zoe queue)

Open items Zoe is tracking for this agent: tasks Zoe has queued for it, and anything that
needs Zoe's attention (a decision, confirmation, access, input, or approval). Worklog,
findings and references stay in MEMORY.md -- this file is just the queue Zoe reviews.

Format -- one item per line, newest first:
- [ ] (YYYY-MM-DD / by <who>) <the task or the ask> -- <why / context / where detail lives>

When done, check the box [x] and keep the line for history. For a diagnostic finding, also
add a reference case to MEMORY.md.

## Open
- [ ] (2026-12-17 / by lab-team xavi via kata) [awaiting closure] Review of systest-collab#6b4s SCITL1 ESC DataCommunicationNominal cBIT root cause + SCITL2 comparison -- review delivered to Zoe for posting on the kata ticket. MAC follow-up done: B3 not dark, no source-MAC data in HRR, no duplicate-path evidence. (detail: MEMORY.md RC-11)
- [ ] (2026-12-17 / by Zoe) [awaiting closure] Green 1 (e4) / Green 3 (e6) J2.3 eFuse + LowVoltagePowerSupplyNominal CBIT -- fresh last-24h re-run (SCITL1, HRR 269a) -- 269a has no data in last 24h (latest 12-16 01:53Z); that session shows both J2.3 eEnabled + CBIT passing after an apparent G1/G3 ESC swap. Confirm swap/dash number; e4 still ~0 A to GDU2. (detail: MEMORY.md RC-10)
- [x] (2026-12-14 / by e0acef46 dispatch) [closed 2026-12-14 by Zoe] PRACTICE CASE-20261211 STA3 VP homing -- orchestration drill only, not a real investigation; the practice case was deleted from Quincy's store. T2 power-bus draft was never finalized. (practice finding RC-9 removed from MEMORY.md 2026-12-14)
- [x] (2026-12-08 / by Herbie) Green 1 / Green 3 eFuse & LowVoltagePowerSupply CBIT investigation (SCITL1) -- CLOSED 2026-12-08 by Zoe. RC-7 (LVPS CBIT latched on Green1/Green3) and RC-8 (Green1 J2.3 eFuse onset) analyzed; root cause narrowed, waiting on Zoe to confirm closure (and a refreshed Grafana token for the final archive cross-check). (detail: MEMORY.md RC-7, RC-8)
- [x] (2026-12-08 / by Herbie) Grafana access is down (401 via gateway + expired cookie, no ~/.config/grafana/token.txt) -- CLOSED 2026-12-08 by Zoe (Green 1/3 cross-check closed; no longer needed). needed to cross-check e4 J2.3 onset in the influx sst old/current archives. Please refresh token/cookie. (detail: MEMORY.md RC-8)
- [ ] (2026-12-04 / by Herbie) Primary-source confirmations for the network primer -- exact CAS messages + crew responses for ESC/port failures (FCOM/AFM), the RDC's role, and which LRUs are the exceptions to "sends/receives twice." Needs Zoe to point to the source docs. (detail: knowledge/network_primer.md "Open items")
- [ ] (2026-12-03 / by Herbie) Dark-QI PoDL-loss FCS CRC/MAC on EPU PHY ports is OPEN / not root-caused -- confirm with the SME whether this is known on ESC PHY ports. (detail: knowledge/network_findings.md 2.2)
