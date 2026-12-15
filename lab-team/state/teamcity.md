# teamcity.md — TeamCity / automation run health (owner: Maldini)

_Maldini overwrites this every cycle._

## S4SYSV FEATURE-HEALTH (nightly narrative, 2026-12-15 08:20 PST) — full text: conductor/teamcity-monitor/latest-report-narrative.txt
**41 of 69 critical-tests-clean (59.4%) = 41 Ready / 17 Failing / 11 Never ran** (conclusive 58: 70.7% Ready). SCITL2 13/14 (92.9%, 13/0/1) · CRITL 10/21 (47.6%, 10/4/7) · SCITL1 18/34 (52.9%, 18/13/3) · ITL1/MCL DARK. Rollup last_night stale (10th night) → rebuilt live from TeamCity GETs.
- REAL BREAKS (→ Ronaldinho+Buffon): SCITL1 3012 (102 crit), 8667 (45), 3565, 1724, 8649, 8213, 1817, 8675, 6172, 8656; CRITL GPS-valid, 2495 x2, 13278 (deterministic 21+15); review-only 7000/11791/12796. Pattern: SCITL1-only cbits/ISM-health divergence (8649, 8675 Ready on SCITL2).
- NEVER RAN (→ Gattuso): CRITL "Sim components asserted!" 10584 x3/2640 x2 (FM-487), 2691 vp6 HVDC rail3 0.0V, SCITL1 6168 node 192.168.145.61 unreachable; 07:30 stop cut SCITL2 FSCI + SCITL1 41/8671.
- NEWLY CLEAN: SCITL2 2896/8660 full 3 variants; CRITL Wingborne 200/0; CRITL 6173.
- DATA-QUALITY: no-verification 0/198, changes new/resolved empty. CI-CONFIG: composites still stranded (#5r2c), stop-cron mid-build overlap. No Kata, no playbook change (no new signature).

## Status — 2026-12-15 06:00 PST scheduled cycle (read-only)
Source: `latest-teamcity.txt` (UTC; PST = −8h, header "−7h" is wrong) + live GETs (agents, queue, builds by agent, testOccurrences) + read-only ssh of both SCITL SIM PCs.

**HEADLINE: All three agents connected and cron-driven runs are healthy, but the 02:00 composites STRANDED again: `full_system_ci_bdd_scitl_{1,2}_nightly` (38504126 SCITL1 / 38504125 SCITL2) went from "waiting to check for changes" to "no idle compatible agents" and have sat queued 4 h while itl-sim03/05 ran user builds — 4th night of the same CI-config strand (#5r2c). Meanwhile CRITL's FSCI Wingborne passed 200/0 for the first time (was 191/9 SCITL2, 26 failed CRITL 12-14) — newly clean. Queue fell 627→94: the 02:00 fan-out is gone; 81 remain "no idle compatible agents".**

| Lab | Agent | q/run/pass/fail | Trend since 02:00 |
|---|---|---|---|
| scitl1 | itl-sim05 ✓ connected, active | 53/1/14/12 | One-scenario user SaaS BDD every ~15 min (10:10Z→13:31Z = 02:10→05:31 PST, 14 builds: 8 PASS / 6 FAIL); 4153 running; 53 queued. |
| scitl2 | itl-sim03 ✓ connected, active | 7/1/8/2 | FlightSensors sweep: 8650 PASS 141, 8654 PASS 146, 8653 PASS 138, 8652 FAIL (setup death); 8657 running; 7 queued. ~40 min/build. |
| critl | critl-sim01 ✓ connected, idle | 0/0/6/4 | FSCI no_reposition 81/1/18 (CAS setup death) then **Wingborne 200/0 PASS** (00:16→02:54 PST); idle since, nothing queued. |
| itl1 / mcl | none | 0 | DARK, none expected. |

### Schedule-vs-cron (ssh `sudo -n crontab -u root -l`)
- Both SCITL SIM PCs identical: start `0 22 * * *`, stop `30 7 * * 1-5`; services active. **No cron mismatch.**
- **CI-CONFIG strand (#5r2c, 4th night):** composites 38504125/6 queued 02:00 PST, now "There are no idle compatible agents which can run" with both SCITL agents connected and running other builds. Compatibility, not cron. No scheduled S4SYSV sweep has started from the composite anywhere; SCITL1/2 work is all user-triggered. The SCITL2 FlightSensors sweep has ~45 min/build, 7 left — the 07:30 stop (Mon–Fri) will cut 8657 and re-add the rest.
- CRITL has nothing queued for tonight except what the schedule adds — idle capacity is fine.

### Failure triage
**REAL TEST FAILURE → Ronaldinho + Buffon** (SCITL1 user runs; lab launched):
- **8667 static pressure (38495188)** — 60 passed / 45 critical failed. Lead `test_check_for_fcc_cbits_for_gps[NavigationOutputPrimaryAngularVelocityBodyX…]` → `NotFoundBIT: BIT NavigationOutputPrimaryAngularVelocityBodyXChannel1CommunicationValid from test set CNavigationOutputContinuousIsmAlgorith…` (NotFoundBIT family, 5th+ night; BIT set vs loaded SCITL1 software).
- **1724 CLAW fly-mode safety interlocks (38495193)** — 51 / 14 (9 critical + 5 scaffolding): `test_initialize_aircraft_to_load_mode` → `AssertionError`; `test_fail_aileron_1_and_2` → `TimeoutError: verify_multiple_cmessage_members: Timed out waiting … eSingleInverterTelemetryMessage`. Was 25/1 on 12-01 (worse).
- **8656 dynamic pressure (38495183)** — 49 / 1 critical: `test_verify_that_fault_got_cleared` → `FailedAsyncTasks: Expected at least 3 successful tasks, but only got 2` (same shape as 8659, 12796).
- **7000 CLAW vertical axis (38495196)** — 13 / 4 review: `test_height_rate_commands_at_100_knots[…]` → `is_average_derivative_rate_within_bounds` (drift-bounds family).
- **7267 120 kt loss of LHI (38495195)** — 49 / 1 scaffolding: `test_take_off_and_test_flight_condition` → `AttitudeValueNotReached: Attitude true heading did not reach 0.0 degrees after 30.0 seconds (1.21)` — scaffolding-only, critical tests passed.
- Earlier (02:00 cycle, still red): 3012 117 fails, 3565, 1817, 8649 (loss-of-remote ISM-health / FaultIsolationNominal).

**SETUP-ABORT-in-prep → Gattuso (watch):**
- SCITL2 8652 AoA bias (38473778): `test_setup` → `SetTuningParameterException: After 30 retries, unable to set [1095039444] tuning parameters`; 89 / 1 / 39 ignored. Known family (also 2901 at 02:00) — it recurs on the SCITL2 FlightSensors sweep every night; same parameter id [1095039444] both times.
- CRITL FSCI no_reposition CAS `CrewAlertStatusUnavailableException` (00:00 PST) — known 12-01 entry; its Wingborne follow-on passed.
- No `lab_configuration` aborts.

**CI-CONFIG:** composite strand (above). critl-sim01 stable ~23 h since recovery — recommend closing the agent half of #9gze.

**New signature?** None (NotFoundBIT, SetTuningParameter, CrewAlertStatusUnavailable, FailedAsyncTasks, drift-bounds all known). No playbook change, no Kata (standing no-Kata-for-automation-results rule).

★ Newly clean: CRITL FSCI Wingborne 200/0 (the eFly→eLoad softkey failures did not appear); SCITL2 8650/8653/8654 clean.

## NEED
- NEED: Rashad/Supervisor — approve review of the composite agent requirements: `full_system_ci_bdd_scitl_{1,2}_nightly` stay "no idle compatible agents" 4 h with agents connected (4th night); no scheduled S4SYSV sweep has run (lab-team#5r2c).
- NEED: Ronaldinho + Buffon — SCITL1 NotFoundBIT (8667, 45 fails), 1724 regression 25/1 → 51/14, plus the open loss-of-remote ISM-health family (3012/3565/1817). Also the Wingborne softkey cleared on CRITL: confirm whether a software/test change landed.
- NEED: Gattuso (via Supervisor) — watch: SCITL2 `SetTuningParameterException [1095039444]` recurs on the FlightSensors sweep nightly; no lab_configuration fix pending. Supervisor may close #9gze agent half.
