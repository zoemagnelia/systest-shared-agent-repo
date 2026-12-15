# Automation Run-Health Failure Playbook

Owner: **Gattuso (lab-operator)**. Purpose: recognize recurring TeamCity /
automation-run failures fast — symptom → root cause → fix — so a red lab is a
30-second recognition instead of a fresh investigation each time.

**How to use**
- When the dashboard (:2900) shows a lab red (failed > 0, passed 0, or builds
  aborting at setup), match the symptom below before digging in.
- First triage question: **setup abort vs. real test failure.** If builds die at
  the `lab_configuration` step with `passed: 0`, the lab didn't launch — it's a
  lab-state issue (this playbook). If the lab launched and specific tests fail
  (e.g. `passed: 20, failed: 1`), that's a test/software issue — route to the
  developer/tester, not lab ops.
- New distinct failure → add an entry here **and** open a Kata ticket. Keep
  entries terse.

Attribution/monitoring is automated: `teamcity-queue.py` + `lab-power.py` feed
the dashboard per-lab queued/running/passed/failed. This doc is the human/agent
knowledge layer on top of that.

---

## Entries

### FI box left in LOCAL mode → whole run aborts at lab setup
- **Symptom:** every build for the lab fails at the `lab_configuration` /
  `configure_lab` → `configure_simulations` step, `passed: 0`, before any test
  runs. Downstream you may also see the lab's MDC flight-critical NICs
  (FlightCriticalNetworkBlue/Green) reported DOWN — that is a *symptom* (the lab
  never launched, so those interfaces never came up), not the cause.
- **Root cause:** the PoDL **FI box was left in LOCAL mode instead of REMOTE.**
  In local mode the TeamCity automation cannot select the simulated mission
  displays (which run on the sim/MDC hosts), so the lab can't be brought up and
  the run aborts.
- **Fix:** set the FI box to **REMOTE** mode (physical, at the lab). After the
  flip, builds get past setup and start executing tests (Step 2/4+). Confirmed on
  scitl2, 2026-09-18: 8 builds aborted at setup while local; after switching to
  remote, builds began running the actual test steps again.
- **Verify:** `teamcity-queue.py` shows the lab moving from failed/0-passed to
  running with real test results; a healthy scitl2 build runs ~20 tests passing.
- **Class:** lab hardware state → **Gattuso**. Requires physical/authorized
  access; not an agent-fixable remote action.
- **Exact exception to match (added 2026-10-14):** the downstream symptom
  surfaces as a `LauncherApiError` at `sim_control` configure, full chain
  `joby_maestro/core/itl_manager.py:268 _run_test -> itl_launcher/core/
  lab_manager.py:531 configure_lab -> sim_control .../configure_simulations ->
  sim_lab_launcher/api_src/base.py:135 _issue_sim_action_command` raising
  `sim_control.exceptions.LauncherApiError: ERROR: [... simulation configuration
  failed ... Network assignment errors should be corrected prior to configuring:
  ['Network FlightCriticalNetworkBlue is connected to interface <enpXsYfZ> which
  is DOWN!', 'Network FlightCriticalNetworkGreen ... which is DOWN!']]` for
  `api='/simulation/configure-async'`. Match on **MDC_n FlightCriticalNetwork
  Blue/Green interface DOWN** at configure-async, not a specific interface name.
- **Recurred 2026-10-14 02:00 on scitl2** (itl-sim03): sustained outbreak, fail=23,
  all builds passed:0 at `lab_configuration`, build 37226890 run_001-005 identical
  `LauncherApiError` with **MDC_1 (10.1.187.67) enp2s0f0/enp2s0f1** and **MDC_2
  (10.1.187.68) enp3s0f0/enp3s0f1** FlightCriticalNetworkBlue/Green all DOWN. Same
  downstream NIC-DOWN symptom as the original 09-18 scitl2 FI-box-LOCAL abort.
  HYPOTHESIS (Gattuso confirms physically): FI box in LOCAL again, OR MDC_1/MDC_2
  powered off / NICs genuinely down. SETUP-ABORT → Gattuso. No Kata (SETUP-ABORT
  result per standing rule, 2026-10-12); tracked as failure MODE + this entry.
- **RECOVERED 2026-10-15 ~00:18 PT.** The 10/14 FM-025 outbreak (which wiped the
  whole 10/13→10/14 nightly + continuous, confirmed sustained through the 08:00
  report) cleared overnight: scitl2/itl-sim03 straddled from a last passed:0/
  ignored:91 setup-abort build at ~00:08 PT (07:08 UTC, id 37243100) to real test
  runs from ~00:18 PT onward (SUCCESS builds, 61/66 passed). Lab is launching again;
  residual is now ordinary REAL TEST FAILURES (e.g. cmessage-verify), not
  setup-abort. Matches the recovery shape of the original 09-18 FI-box flip — whether
  Gattuso physically cleared the FI-box/NIC state or it self-resolved is unconfirmed;
  worth asking so we record the actual remediation.

### Schedule-vs-cron-agent mismatch → builds queue and strand (CI lane, Maldini)
- **Symptom:** dashboard/queue shows a lab with `queued > 0` but `running: 0` for
  an extended window, no FAILURE builds accumulating (nothing is even starting).
  First confirmed on **scitl1**: 6 builds stranded in queue, seen 2026-09-18/19
  and still present 2026-09-19 00:55 PT snapshot.
- **Root cause:** two independent systems disagree. TeamCity's own schedule
  trigger for the lab's nightly build is **ENABLED**, but the lab-automation
  cron only starts/stops the `teamcity-agent` service on the sim host — for
  scitl1 that cron row (itl-sim05 agent-start) is **DISABLED**. The schedule
  fires and queues builds, but with no agent online to claim them they strand.
- **Fix:** either enable the cron agent-start row for the affected host, or
  disable the TeamCity nightly schedule trigger until agent-start is restored.
  Rashad's call — recommend via `NEED:`, do not toggle either side directly.
- **Verify:** queued count drops and `running` becomes non-zero within one
  scheduling window after whichever side is corrected.
- **Class:** CI-CONFIG → **Maldini's lane**, recommend only; Kata ticket lab-team#5r2c.
- **DUAL-AGENT RECURRENCE 2026-10-21 02:00:** BOTH sim agents unregistered and did
  not restart — `itl-sim03` (scitl2) `connected=false` / "Agent has unregistered"
  since **08:30 PT 10/20** (~17.5h), `itl-sim05` (scitl1) since **18:30 PT 10/20**
  (~7.5h); `critl-sim01` up. Different disconnect times = two independent instances
  of this same strand, not one network event. Both labs' schedules HAD fired
  (scitl2's full FSCI nightly chain `…_FsciNightly_FSCI_BDD` / `LaunchAllFSCINightlyJobs`
  / `Composite_GrafanaUpload` + S4SYSV-12988 all queued; scitl1 29 queued) but
  stranded with waitReason "no idle compatible agents." 46 builds stranded total.
  Maldini holds the standing scoped grant to restart `teamcity-agent.service` on a
  sim host (one-shot ssh, single `systemctl`); offered via NEED, did NOT execute
  (this run was dispatched read-only). Watch: once restarted, confirm they stay up
  (if they re-unregister, the cron agent-start row is the root, not a transient).
- **DUAL-AGENT RECURRENCE 2026-10-24→25 (critl-sim01 now joins the chronic set):** by
  2026-10-25 02:00 PT TWO agents were down and two labs stranded — `critl-sim01` went
  idle after its last build 10-24 14:23 UTC (~07:23 PT 10/24) → **331 critl builds
  stranded** (163 nightly incl. the full FSCI chain + 168 continuous), and `itl-sim05`
  (scitl1) still unregistered since 08:30 PT 10/23 (~41.5h) → 7 stranded. Only
  `itl-sim03` (scitl2) stayed UP and carried all fleet coverage. Progression this week:
  10/21 both sim agents; 10/23→24 itl-sim05 chronic; now critl-sim01 also drops and
  does NOT self-recover within a cycle. So all three sim agents have now exhibited the
  strand; itl-sim05 is the chronic non-recoverer, critl-sim01 newly non-recovering.
  Same 5r2c class → NEED Rashad/Gattuso (+ Maldini's restart grant, read-only dispatch
  so not executed). No new Kata — tracked under lab-team#5r2c.
  **Sustained the FULL 10/24→25 night (confirmed at the 08:05 nightly report):** both agents stayed
  unregistered the whole window — critl-sim01 down since ~07:23 PT 10/24 (331 stranded incl. FSCI chain),
  itl-sim05 down since 08:30 PT 10/23 (~47.5h, chronic). Net effect: only itl-sim03 (scitl2) produced ANY
  fleet coverage — 1 of 5 labs, the thinnest observability in weeks; if itl-sim03 also drops the fleet
  goes fully dark. Neither down agent self-recovered across multiple cycles → restart is the only path;
  host cron agent-start / host-health on critl-sim01 + itl-sim05 are the suspects. Read-only dispatch so
  restart offered, not executed.
  **FLAP 2026-10-27→28 — itl-sim05 came up briefly then RE-UNREGISTERED (host-side root confirmed):**
  after ~4 days down (since 08:30 PT 10/23), itl-sim05 reconnected ~21:34 PT 10/27 — ran exactly ONE
  SUCCESS (112 passed) plus a few lab_configuration aborts + a stale-maestro-container blocker — then
  DROPPED again (connected=false) before the 02:00 PT 10/28 cycle, <5h uptime. Live agent GET at 06:00
  confirms connected=false, q=7 stranded again. A plain `systemctl start` is therefore NOT sufficient:
  it brought the agent up for <5h and it re-unregistered → the root is HOST-SIDE (cron agent-start row /
  host health on itl-sim05), needs host inspection, not just a restart. NOTE a separate stacked blocker:
  while briefly up, scitl1's lab_configuration ALSO failed on the maint-host version skew (lab-team#4kpt).
  **ITL-SIM03 NOW JOINS THE NON-RECOVERERS 2026-10-31 02:00 — the reliable carrier failed to restart at 22:00:**
  itl-sim03 (scitl2) unregistered at the SCHEDULED 08:30 PT 10/30 window-close (disc reason "has not communicated
  since 2026-10-30 15:30:24" = 08:30 PT) and then did NOT come back at the 22:00 PT 10/30 cron agent-start — live
  GET at 02:00 PT 10/31 shows connected=false, last build 37575391 finished 10/30 08:03 UTC, nothing since. Result:
  scitl2's full nightly STRANDED — q=150, 146 builds all waitReason "There are no idle compatible agents" (the
  ADM/IMU/magnetometer S4SYSV_86xx FlightSensors set). This is the SAME 08:30-stop-then-no-22:00-restart shape as
  itl-sim05's chronic flap, now on the previously-reliable itl-sim03 → cron agent-start row / host health on
  itl-sim03 is the suspect, NOT a transient. So at 02:00 PT 10/31 BOTH sim agents are down (itl-sim03 since 08:30 PT
  10/30; itl-sim05 since 16:29 PT 10/29, ~33.5h) and only critl-sim01 is up — if critl-sim01 drops, the fleet goes
  FULLY dark. All three sim agents are now chronic non-recoverers. Read-only dispatch this cycle → restart offered
  via NEED, NOT executed (Maldini holds the scoped teamcity-agent restart grant but a bare restart won't hold given
  the host-side pattern; recommend host inspection first). Same 5r2c class → commented on lab-team#5r2c.
  **ROLE-FLIP 2026-11-01 02:00 PST — itl-sim03 RECOVERED, critl-sim01 DROPPED; the carrier rotated again:**
  overnight itl-sim03 (scitl2) came back (connected=true, lastActivity 11-01 10:00 UTC) and is now the SOLE carrier —
  drained from fully-stranded to q=130/run=1/pass=9/fail=8, running its FlightSensors nightly. Meanwhile critl-sim01
  UNREGISTERED at 10-31 17:47 UTC (~10:47 PDT 10/31, right after its last HRR-500 setup-abort build 37601855) and did
  NOT return at the 22:00 PT cron agent-start — ~16h down at snapshot, "Agent has unregistered." itl-sim05 (scitl1)
  still down since 16:29 PDT 10/29 (~2.5 days, chronic). So the pattern holds: at any given cycle ≤1 of the 3 sim
  agents carries and WHICH one rotates (10/31 02:00 critl-only; 10/31 21:30 scitl2-only recovering; 11/01 02:00
  scitl2-only, critl+scitl1 down). Same 08:30-stop/no-22:00-restart host-side 5r2c on all three; bare restart won't
  hold → host inspection of the cron agent-start row / host health on itl-sim05 + critl-sim01. Read-only dispatch →
  NOT executed. No new Kata (5r2c recurrence, not a new signature).

### Loaded lab-software version missing a tuning parameter → test_setup dies with TuningParameterNotInDatabaseException (Maldini)
- **Symptom:** every build for the lab fails at `test_setup` (specifically inside
  `_reset_fcs_and_send_tuning_parameters` → `send_lab_tuning_parameters`) with
  `passed: 0` — the lab launches (`lab_configuration` succeeds) but dies one
  step later trying to push tuning parameters. Traceback:
  `tuning_parameters.tuning_exceptions.TuningParameterNotInDatabaseException:
  No tuning value was found with name: <PARAM> and group: <GROUP>` (underlying
  `KeyError: '<PARAM>'` in `joby_schema_rest_api/impl/data_types/tuning_values.py`).
  Confirmed on scitl2, 2026-09-23: `EF_WeightOnWheelsUseResolverInput` /
  `GeminiFlightControlAlgorithmS4_2p1TuningDatabase`, builds #24/#25/#27, 0 passed
  each. A related variant, `SetTuningParameterException: After 30 retries, unable
  to set [<hash>] tuning parameters`, is the same underlying send-path failing
  differently (same param, by hash) — treat as the same signature family.
- **Root cause:** the lab is currently LOADED with an FCS/flight-software version
  that does not define `<PARAM>` in its tuning database — a **loaded-lab-
  software-version mismatch**, not a `develop`-branch test/dev-code defect and
  NOT self-resolving on its own (an earlier read of this exact symptom on
  2026-09-23 mistakenly assumed newer commits had "fixed" it — they hadn't; the
  lab had simply been manually reloaded to a compatible version in between).
  Confirmed instance: scitl2 was loaded with `s4tc-v3-b284` (lacks the param).
- **Fix:** reload the lab's FCS software to a version that defines the missing
  tuning parameter (here: `s4tc-v3-b284` → `s4tc-v3.11`), via the lab's own
  software-update tooling. This is a lab-software-load action, not a dev/FCS
  code fix and not an agent/hardware fix — **Gattuso's execution lane**
  (software-load tooling is explicitly NOT in Maldini's execution grant, which
  covers `teamcity-agent.service` lifecycle only).
- **Verify:** the next build after the reload gets past `test_setup` and runs
  the full suite (confirmed: scitl2 builds #32/#33/#34 all passed setup and
  ran 98-103 tests after the reload to `s4tc-v3.11`).
- **Class:** lab-software-load state → **Gattuso** to execute the reload;
  **Maldini's lane** to recognize the signature and recommend it (same
  diagnose-then-route split as everywhere else). Kata ticket lab-team#4pwp.

### Daily scheduled window: teamcity-agent runs 22:00→08:30 only — CHECK THE CLOCK FIRST (Maldini)
- **The schedule (Rashad, 2026-09-23):** root cron on every lab's sim PC
  **starts** `teamcity-agent.service` at **22:00** and **stops** it at
  **08:30**, daily, so Rashad can use the lab manually during the day. This
  is deliberate and standing, not a fault.
- **Symptom this produces (a FALSE ALARM, not an incident):** if a build is
  still running when the 08:30 stop fires, systemd's stop-timeout elapses
  before the build can finish, and it SIGKILLs the agent process — the build
  ends `Canceled (Exit code 143 ...)`, and `systemctl status
  teamcity-agent.service` shows `Active: failed (Result: timeout)`, Main PID
  `code=killed, signal=KILL`, journal shows a clean `Received stop command
  from console` right before it. This LOOKS identical to a real mid-build
  crash but is the normal, expected shape of the window closing.
- **Rule: before treating this signature as an incident, check the time.**
  Between **08:30 and 22:00** it is expected window-close — **do NOT recover
  it and do NOT file it.** Only an agent found down/failed with this same
  signature **during the 22:00→08:30 operating window** is a real crash
  worth the recovery grant below.
- **False-alarm instance:** 2026-09-23 08:30 PT, scitl2/itl-sim03 — FSCI
  nightly build 36765731 canceled by the window-close. Misfiled initially as
  an incident (checked ~09:45, after 08:30, without checking it against the
  schedule first) as **lab-team#56gb**; corrected and closed wontfix same day.
- **Real-crash instance (confirmed within-window):** 2026-09-22, scitl2/
  itl-sim03 — same failed(timeout)/SIGKILL signature but occurred mid-day
  during active use, i.e. *inside* the 22:00→08:30 window's runtime, 39 SaaS
  builds piled up. That one *was* a genuine crash worth recovering.
- **Fix (real crash, in-window, only):** `sudo systemctl reset-failed
  teamcity-agent.service` then `sudo systemctl start teamcity-agent.service`
  on that lab's sim PC. Within ~1-3 min the agent reconnects (already
  authorized, no manual re-auth) and drains the queue. Read-only diagnostics
  first (`systemctl status/is-active/is-enabled/show` + `journalctl -u
  teamcity-agent.service`, now allowed CHAINED in one command) to confirm
  it's actually in-window before touching anything.
- **Verify:** TeamCity agent `connected=true` + queue count dropping / a new
  build running.
- **Class:** CI-CONFIG/agent-lifecycle → **Maldini's execution grant**, but
  state-CHANGING verbs (`reset-failed`/`start`/`stop`/etc.) must still be
  issued ONE at a time, no chaining — only the read-only diagnostics chain.

### ESC not sending telemetry after HRR reboot → lab shuts itself down at test_setup
- **Symptom:** `test_setup` fails with `EscTelemetryUnrecoverableException: ESC
  position(s) <N> still not sending eProjectMonitorInformationMessage after
  rebooting the green HRR(s); the reboot succeeded, so this points to an ESC or
  network fault. The lab has been shut down.` Raised from `_ensure_esc_health`
  inside `run_scitl_lab_prep` (`itl_launcher/core/lab_prep.py`) — i.e. during
  lab prep, before the scenario itself runs, so this is a SETUP-ABORT even
  though the surrounding build may show other, unrelated test failures too.
  First confirmed on scitl2, 2026-09-24: S4SYSV-6249 build id=36790201,
  `run_001`, single occurrence. FM-039 in the FM catalogue.
- **Root cause:** the lab prep sequence reboots the HRR(s) as part of ESC
  health verification; the reboot itself reports success, but the named ESC
  position never resumes sending its telemetry message afterward — points at
  an ESC or network fault on that position, not a software/config issue.
- **Fix:** physical/hardware investigation of the named ESC position and its
  network path on the green HRR — **Gattuso's lane**. Not yet reproduced
  enough times to have a confirmed remediation step.
- **Verify:** the next build's `test_setup` completes `_ensure_esc_health`
  without raising for that ESC position.
- **Class:** lab hardware/network state → **Gattuso**. Kata ticket lab-team#wzr0.
  Recurred 2026-09-28 on the BLUE HRR / ESC position 3 (was green/position 5
  the first time) — treat any HRR color / ESC position as the same defect
  class, not just the originally-seen combination.
  **Recurred 2026-10-15 02:00 on a NEW lab — critl** (was scitl2 both prior
  times): build 37252036 run_001 `test_setup__scripted_flight_successfully_
  initialized` raised the identical `EscTelemetryUnrecoverableException: ESC
  position(s) 4 still not sending eProjectMonitorInformationMessage after
  rebooting the green HRR(s) ... The lab has been shut down.` at
  `lab_prep.py:1105 _ensure_esc_health` (green HRR, pos 4). SINGLE-RUN BLIP
  this time — runs 002-005 of the same build re-prepped and launched fine
  (then hit the persistent-CBIT real-test failures, s6jy), so not a full
  lockout. Now a 2-lab signature (scitl2 + critl). SETUP-ABORT -> Gattuso.
  No Kata (SETUP-ABORT result per standing rule 2026-10-12); FM-039 + this entry.
  **Escalated 2026-10-16 (08:00 report), critl — now a SUSTAINED OUTBREAK, not a
  blip.** 27 of 50 continuous builds over the 10/15->10/16 window at passed:0 /
  high-ignored, all identical `EscTelemetryUnrecoverableException: ESC position(s)
  **6** still not sending eProjectMonitorInformationMessage after rebooting the green
  HRR(s)` at `_ensure_esc_health` (sample build 37256239, testOccurrences pull). Same
  green-HRR ESC signature that was a single-run blip on critl on 10/15 (pos 4) — now
  the dominant failure on critl's dev-CI for a whole day, at pos 6. Reads as a real
  ESC/network fault on green-HRR position 6, not transient. critl's 00:00 FSCI nightly
  still LAUNCHED (passed:50), so the outbreak is on the continuous/dev path, not a hard
  full lockout. SETUP-ABORT -> Gattuso (physical ESC/network check, pos 6). No Kata
  (standing rule); FM-039 + this entry.
  **Recurred 2026-10-17 02:00 on scitl2 — SINGLE-RUN BLIP at the SAME pos 6.** Build
  37282450 run_003 `test_setup__scripted_flight_successfully_initialized` raised the
  identical `EscTelemetryUnrecoverableException: ESC position(s) 6 still not sending ...
  green HRR(s)`; runs 001/002/004/005 launched (hit real-test cbit/cmessage failures),
  so NOT a scitl2 lockout. Notable: it's the SAME position number (6) as critl's 10/16
  outbreak — two labs, pos 6. HYPOTHESIS (Gattuso): possible shared ESC config/firmware
  issue on green-HRR pos 6 across labs, vs coincidence. SETUP-ABORT -> Gattuso. No Kata.
  **Recurred 2026-10-23 02:00 on scitl1 — MOST SEVERE variant yet: ALL 6 ESC positions
  (1,2,3,4,5,6) silent after rebooting BOTH blue+green HRRs.** Build 37423511 run_001
  `test_setup` raised `EscTelemetryUnrecoverableException: ESC position(s) 1, 2, 3, 4, 5, 6
  still not sending eProjectMonitorInformationMessage after rebooting the blue, green HRR(s)`
  at `lab_prep.py:1109 _ensure_esc_health`; 6 consecutive passed:0 builds (06:57->08:03 UTC).
  Prior cases were single positions on one HRR color — this is the whole ESC telemetry bus /
  network path down on BOTH HRRs, not one pack. Now a 3-lab signature (scitl2 + critl + scitl1).
  scitl1 also has the open HVDC-ramp fault (e8yk/pt2m) concurrently. SETUP-ABORT -> Gattuso. No Kata.

### Mission display never comes ready → whole nightly aborts at test_setup (critl)
- **Symptom:** every build fails at `test_setup` /
  `test_setup__scripted_flight_successfully_initialized`, `passed:0` per build
  (except unrelated already-passing entries in FSCI builds), before any
  scenario-specific step runs. Confirmed identical across totally unrelated
  fault-injection scenarios (CLAW, propulsion, VNC, air data, GPS,
  magnetometer, etc.) in the same night — the tell that it's one shared
  setup-path failure, not per-scenario defects. First confirmed on critl,
  2026-09-27/28: ALL 65 nightly builds (63 S4SYSV + 2 FSCI) across the entire
  ~16-hour operating window.
- **Traceback:** `bdd_scripted_flight/interface_provider.py:205 session` ->
  `sim_if.wait_for_simulation_startup()` -> `sim_automation/interface/
  base.py:1766 wait_for_simulation_startup` raises:
  `sim_automation.exceptions.InterfaceExceptions.WaitForReadyException:
  ['MissionDisplayAircraft_2']`.
- **Root cause:** a named mission-display component never reports ready
  during simulation startup. Same general category as "FI box left in LOCAL
  mode" above (automation can't bring up/select a simulated mission display)
  but a distinct exception/component and seen on a different lab — treat as
  related, not identical, until confirmed against critl's own FI-box/MDC
  state. Also related to lab-team#5vek (same `wait_for_simulation_startup`
  function, different specific failure mode — a `flight_computer_control.
  wait_for_ready()`/`asyncio.TimeoutError` timeout rather than this named
  `WaitForReadyException`).
- **Fix:** physical/lab-state investigation of critl's mission-display
  hardware and FI-box mode — **Gattuso's lane**. Not yet reproduced enough
  times to have a confirmed remediation step.
- **Verify:** the next build's `test_setup` completes
  `wait_for_simulation_startup` without raising for the named component, and
  the suite proceeds past setup with nonzero `passed`.
- **Class:** lab hardware/state → **Gattuso**. Kata ticket lab-team#83yc.
  Recurred 2026-10-02: confirmed via full testOccurrences traceback pull (not
  just statusText) — identical `WaitForReadyException: ['MissionDisplayAircraft_2']`
  at the same `base.py:1771` raise site, across all 5 run instances in each of
  two consecutive multi-run builds (02:00 cycle window), plus several single-run
  builds in between showing the same passed:0/high-ignored shape — reads as a
  sustained ~2.5h outage that night, not a single blip like prior sightings.
  **Recurred 2026-10-12 (02:00 cycle), after 3 clean nights:** critl flipped back
  to a full setup-abort outbreak (pass=2 / fail=48 over the window; recent builds
  all passed:0 / high-ignored). Full testOccurrences pull on build 37169418
  (run_001 test_setup) confirms the IDENTICAL exception
  `WaitForReadyException: ['MissionDisplayAircraft_2']`, now raised at
  `base.py:1793` via `interface_provider.py:205 session ->
  wait_for_simulation_startup` (raise-site line drifted 1771->1793 with a code
  rev, same function/component/exception). This ENDS the lab-team#4q5x
  "recovery holding" run — 83yc is active again. SETUP-ABORT -> Gattuso
  (mission-display/FI-box state on critl). PENDING Kata (MCP down this session):
  comment the recurrence on lab-team#83yc + note 4q5x recovery ended.
  **Recurred 2026-10-31 02:00 on critl — now BOTH mission displays, with an HRR-reboot retry in the path.**
  Build 37601357 all 5 runs `test_setup__scripted_flight_successfully_initialized` raised
  `WaitForReadyException: ['MissionDisplayAircraft_1', 'MissionDisplayAircraft_2']` at `base.py:1897`
  (raise-site drifted 1771->1793->1881->1886->1897 across code revs), reached via
  `interface_provider.py:190 _wait_for_startup_with_hrr_reboot -> wait_for_simulation_startup` with a
  "raise second_failure from first_failure" — i.e. the lab prep tried an HRR reboot, re-waited, and BOTH
  displays still never came ready (prior cases named only _2). Sustained ~5.5h cluster: builds 37600072/
  37600260/37600274/37600276 (03:01->04:12) all passed:0/high-ignored same shape, then 37601357 (07:00->08:34).
  The 09:00 build was SUCCESS-so-far at snapshot (possible self-clear, as in prior 83yc/crmb episodes).
  SETUP-ABORT -> Gattuso (mission-display/sim-startup state on critl). No Kata (SETUP-ABORT result, standing rule);
  FM-tracked + this entry. NOTE: critl was the ONLY lab producing any coverage this cycle (both sim agents down).
  **Recurred 2026-11-08 06:00 on scitl2 (first time on scitl2) — BROADEST component list yet (10 components, not
  just displays).** Build 37754402 run_003 `test_setup` raised `WaitForReadyException: ['AutomaticAntennaTracker_1',
  'DualRadioAir_1','DualRadioAir_2','DualRadioGround_1','DualRadioGround_2','EnvironmentalControlComputer_1',
  'MissionDisplayAircraft_1','MissionDisplayAircraft_2','MissionDisplayGround_1','MissionDisplayGround_2']` at
  `base.py:1898 wait_for_simulation_startup`, reached via the same `interface_provider.py:190
  _wait_for_startup_with_hrr_reboot` "raise second_failure from first_failure" HRR-reboot-retry path as the 10/31
  critl case — i.e. lab prep tried an HRR reboot, re-waited, and the WHOLE sim-component set (radios + antenna
  tracker + ECC + all 4 mission displays) still never came ready. SINGLE-RUN BLIP: runs other than run_003 passed
  (build 1 fail / 275 passed / 124 ignored), so NOT a scitl2 lockout — transient whole-set sim-startup miss on one
  run. FM-021 (301-occ catalogue family, labs critl+scitl1+scitl2). Match on the exception class + function +
  HRR-reboot-retry path, ANY component list (now up to the full 10). SETUP-ABORT -> Gattuso (sim-startup/mission-
  display/radio state on scitl2). No Kata (SETUP-ABORT result, standing rule); FM-021 + this entry.

### HRR recorder upload-priority HTTP 500 / data-transfer api-tunnel refused -> lab_configuration setup-abort (NEW 2026-10-31)
- **Symptom:** build dies at `lab_configuration`, passed:0, before any scenario. Traceback ends:
  `joby_maestro/core/itl_manager.py:285 _run_test` -> `itl_launcher/core/hrr_manager.py:278 start_recording`
  (re-raises physical_error) -> `:383 _set_physical_priorities_deferring_errors` ->
  `:427 _update_physical_recorders_priorities` ->
  `RuntimeError: Failed to set upload priority for hrr314a: HTTP 500 from
  highres-recorder-admin-basic-auth.labs.di.joby.aero/api/v1/configuration/priority?hn=hrr314a&sid=hrr-0000314a`
  - underlying `HTTPConnectionPool(host='api-tunnel.data-transfer', port=50314): Max retries exceeded ...
  [Errno 111] Connection refused`.
- **Root cause (suspected):** HRR (high-res recorder) admin service cannot reach the data-transfer api-tunnel
  (`api-tunnel.data-transfer:50314` connection-refused) when lab-prep sets recorder upload priorities -> 500 ->
  lab config aborts. A recorder-tunnel / data-transfer infra outage. DISTINCT from the ESC-telemetry-after-HRR-reboot
  family (FM-039/wzr0, `_ensure_esc_health`) and from the mission-display WaitForReady (83yc) - different component
  (recorder upload path, not ESC telemetry, not displays) and different exception.
- **Scope/when:** critl-sim01, started 09:08 UTC (02:08 PT) 10/31, SOLID - 28 consecutive builds across every
  scenario type through at least 12:55 UTC (05:55 PT). Began immediately after the mission-display 83yc cluster's
  09:00 UTC self-clear. ~4h+ sustained, not a blip.
- **Class/route:** SETUP-ABORT -> **Gattuso** (restart/health-check the hrr314a recorder-admin service + the
  `api-tunnel.data-transfer` tunnel on critl). New failure mode, pending FM id. No Kata (SETUP-ABORT result,
  standing rule); FM-tracked + this entry. SEVERITY: with both sim agents (itl-sim03, itl-sim05) also down, this
  made the fleet effectively 100% dark from ~02:08 PT.

### TLS/SSL EOF to switch/mgmt REST (/rest/v5/cli) during lab_configuration → single-run setup-abort (FM-094, INFRA_SETUP)
- **Symptom:** a build's `lab_configuration` step fails, `passed:0` on THAT run (often a single run inside an
  otherwise-passing build → shows as "1 fail / passed N", counted as noise). Traceback ends in a REST call to
  a switch/management endpoint dying on a TLS handshake EOF, not a test:
  `ssl.SSLZeroReturnError: TLS/SSL connection has been closed (EOF)` → `urllib3.exceptions.SSLError` →
  `urllib3.exceptions.MaxRetryError: HTTPSConnectionPool(host='10.1.187.2', port=443): Max retries exceeded
  with url: /rest/v5/cli (...SSLZeroReturnError...)` → `requests.exceptions.SSLError`.
- **Root cause (suspected):** the lab-config path makes an HTTPS REST call to a switch/management device
  (`10.1.187.2:443`, `/rest/v5/cli` = Aruba AOS-CX v5 REST shape) and the TLS session is closed with an EOF
  mid-handshake (device unreachable / REST service down / cert-TLS reset), so config aborts before any test.
  DISTINCT from the 10/31 recorder-tunnel entry (that is HTTP 500 + `Connection refused` to the HRR
  recorder-admin / `api-tunnel.data-transfer`) — different host, different error class (TLS EOF, not conn-
  refused, not HTTP 500).
- **Scope/when:** FM-094 (INFRA_SETUP), first seen critl 2026-10-12; recurred scitl2 2026-11-05/06, build
  37725989 (`S4SYSV-8658 Erroneous Static Pressure - Bias`), SINGLE run — the build's other runs passed:83,
  so a transient single-run blip, NOT an outbreak. Now a 2-lab signature (critl + scitl2).
- **Fix:** check reachability/health of the switch/mgmt REST at `10.1.187.2:443` (`/rest/v5/cli`) on the
  affected lab's config path (service up? cert/TLS ok? device powered/on-net?) — **Gattuso's lane**.
- **Verify:** the next build's `lab_configuration` completes the REST call without the SSL EOF.
- **Class:** INFRA_SETUP → SETUP-ABORT → **Gattuso**. No Kata (SETUP-ABORT result, standing rule 2026-10-12);
  FM-094 + this entry. Match on **SSLZeroReturnError / TLS EOF to a `/rest/vN/cli` switch endpoint at
  lab_configuration**, not the specific host IP.

### Sandbox-namespace nightly builds satisfy the two-mode report's "nightly ran" classifier → false positive coverage signal (CI-CONFIG, Maldini)
- **Symptom:** `nightly-report.json`/`nightly-plan.json` shows `nightly.ran:true` (or a family `ran:true`) for a lab whose real production nightly is known to be broken (e.g. scitl1's standing lab-team#5r2c outage). The "nightly" build(s) satisfying the classifier are actually under a developer sandbox namespace (confirmed first with Laura Firta's `Joby_Sandbox_LauraFirta_TestAutomation_...` buildTypeIds candidate-testing a fix), not the real `Joby_TestAutomation_...` production nightly chain.
- **Root cause:** `gather_nightly_report.py`'s family classifier (`family_of()`) matches on buildTypeId SUFFIX/shape (S4SYSV/FSCI naming) to decide nightly-vs-continuous, but does not check the buildTypeId's PROJECT PREFIX — so a sandbox engineer testing a candidate fix for a broken nightly pipeline, using build configs with the same family-shaped names, gets counted as if the real schedule had run. First confirmed scitl1, 2026-10-02 (21:30 plan cycle, caught via a direct buildTypeId query) and again 2026-10-03 (08:00 report, `nightly.ran=true`/`families.fsci.ran=true` driven entirely by a `Joby_Sandbox_LauraFirta_...` FSCI_BDD build).
- **Fix:** `family_of()` (or the caller) should require the buildTypeId to be under the real `Joby_TestAutomation_...` project prefix (or explicitly exclude `Joby_Sandbox_*`) before counting a build toward `nightly.ran`/`families.*.ran`. Not yet applied — flagging as a recommended gatherer change, mine to make but not done unprompted mid-report-cycle.
- **Verify:** re-run the gatherer against a night with known sandbox activity and confirm `nightly.ran`/`families.*.ran` stay `false` when only sandbox builds exist in the window.
- **Class:** CI-CONFIG (reporting-tool accuracy, not a TeamCity/lab state issue) → **Maldini's lane**, recommend/fix the gatherer script myself once approved — does not touch TeamCity or lab state, same boundary as other gatherer-script changes already made unprompted (e.g. the two-mode rescope, cycle-window fix).

### VSC schema mismatch after reflash retry → lab_configuration dies before any test (SETUP-ABORT)
- **Symptom:** build fails at the `lab_configuration` step, `passed:0`, before any
  scenario runs. Traceback ends:
  `itl_launcher/core/lru_reflash.py:231 _reflash_vehicle_sensor_computers` →
  `lru_reflash.py:248 _verify_and_reflash_vehicle_sensor_computers` raises
  `itl_launcher.core.lru_reflash.ReflashError: VSC schema(s) still mismatched
  after retry: [('<ip>', '<schema-hash>')]`. First confirmed scitl1,
  2026-10-06, build 37051290 (`SCITL1TopHatHealth_TopHatHealth_
  TopHatInceptorCBITHealth`), VSC at 192.168.200.73, schema hash
  b3f4db06baeae748, single occurrence.
- **Root cause:** during lab configuration the launcher reflashes the Vehicle
  Sensor Computers to the expected schema; after a retry the named VSC's schema
  still doesn't match the expected hash — points at a VSC that won't take/hold
  the reflash (lab-software-load / LRU state), not a test-code defect.
- **Fix:** lab-state investigation of the named VSC's reflash/schema state —
  **Gattuso's lane** (LRU/software-load, explicitly NOT Maldini's teamcity-agent
  grant). Not yet reproduced enough to have a confirmed remediation step.
- **Verify:** the next build's `lab_configuration` completes the VSC reflash
  without raising for that node.
- **Class:** lab-software/LRU state → **Gattuso**. Kata ticket lab-team#s492.
  **Escalated 2026-10-08 06:00:** recurred on scitl1 and jumped from ONE node
  (192.168.200.73, hash b3f4db06…) to **ALL SIX VSCs** (192.168.144.71/72/73 +
  192.168.200.71/72/73) mismatched simultaneously, all against the SAME new
  expected hash `cb0083d845b28427` (build 37046111, continuous SaaS
  `lab_configuration`, a sustained passed:0 cluster that morning). All six
  expecting one new hash reads as "the EXPECTED schema changed and none of the
  VSCs have been flashed to it" (not six independent bad nodes) — consistent
  with scitl1 being mid-migration to a new config/software (cf. the same night's
  Aruba VLAN drift and the latent v5 resolver lab-team#9719). Match on the
  ReflashError class + lru_reflash.py:248, escalate scope via this note.

### Agent-start/stop cron rows commented out → lab goes fully dark, no auto-recovery (CI-CONFIG, Maldini)
- **Symptom:** a lab shows ZERO builds of any kind — nightly AND continuous both
  empty — for an extended window, distinct from the "queued but stranded"
  shape of the schedule-vs-cron-agent mismatch entry above. TeamCity agent
  `connected=false`. First confirmed on scitl2 (itl-sim03), 2026-09-29: no
  builds since a clean stop at 09/28 11:29 PT, ~21h dark by report time.
- **Root cause:** the lab sim PC's root `crontab -l` shows the
  `systemctl stop/start teamcity-agent.service` rows themselves **commented
  out** (`#30 8 * * * ...stop...`, `#0 22 * * * ...start...`) — not just one
  side disabled while the other still fires (that's the mismatch entry
  above), but no cron mechanism running at all. Once the agent is stopped by
  any means (console command, crash, etc.) nothing brings it back.
- **Fix:** confirm with Rashad/Supervisor whether this is intentional (a
  deliberate standing pause) or accidental fallout from other maintenance;
  if accidental, re-enable the cron rows and/or start the agent. Starting
  the agent is within Maldini's teamcity-agent execution grant, but do NOT
  self-execute when the stop was a clean console command and the cron being
  disabled could be deliberate — treat it as a NEED, same as the
  "intentionally disabled" scitl1 precedent (2026-09-23).
- **Verify:** `crontab -l` shows the rows uncommented, agent `connected=true`
  after the next scheduled/manual start, builds resume.
- **Class:** CI-CONFIG → **Maldini's lane**, recommend only. Kata ticket
  lab-team#09e2.

### HVDC alarm-voltage ramp fails on one battery pack → lab_configuration dies before any test (lab-team#pt2m)
- **Symptom:** build fails at the `lab_configuration` step itself (not `test_setup`),
  `passed:0`, before any scenario runs. Traceback:
  `joby_maestro/core/itl_manager.py:259 _run_test` → `itl_launcher/core/
  lab_manager.py:495 configure_lab` → `_ramp_hvdc_voltage` (652) →
  `_raise_supplies_to_alarm_voltage` (743) → `verify_battery_voltages` (1162)
  raises `itl_launcher.core.exceptions.FailedToSetHVDCVoltageException: Failed
  to achieve Alarm Voltage voltage range 24.0-27.0V after 5 retries. Last
  voltages: {...}` — one named battery pack stuck at 0.0V while the others
  read the expected ~25V. First confirmed scitl1, 2026-09-23 (pack 4 at 0V,
  build #... continuous SaaS, lab-team#pt2m); recurred 2026-09-28 (pack 2 at
  0V); recurred again 2026-10-02 (pack 3 at 0V, build id=36949438). Tracked
  in Kata/memory since 09-23 but never added here until now, despite 3
  occurrences across 3 distinct packs — match on the exception class, not
  the specific pack number, same rule as pt2m/wzr0/jfd0.
  **Recurred 2026-10-04 on a DIFFERENT lab (scitl2, was scitl1 all 3 prior
  times) and with ALL FOUR packs at 0.0V simultaneously** (`{1: 0.0, 2: 0.0,
  3: 0.0, 4: 0.0}`), not one named pack — a qualitatively worse variant
  (build id=37015268, real production `SCITL2Nightly_FsciNightly_FSCI_BDD`,
  not sandbox/continuous). Whole-bus-down reads as a different/bigger fault
  than a single stuck pack; strengthens the case for a broader HVDC
  power-system check rather than per-pack fixes, and now a 2-lab signature.
  **Recurred AGAIN 2026-10-05, 2nd CONSECUTIVE night, same lab (scitl2),
  identical all-4-packs-at-0.0V signature** (build id=37023222) — no longer
  a one-off worse variant, this is now a standing condition on scitl2.
  Treat as active/ongoing, not transient, until Gattuso confirms otherwise.
- **Root cause:** during lab power-up, the named HVDC battery pack fails to
  ramp to/hold the alarm voltage range after 5 retries — points at a hardware
  fault on that specific pack's supply/relay/sensing path, not a software or
  config issue (same general class as the Quad Inverter bounce-fault entry
  below, different subsystem).
- **Fix:** physical hardware check of the named battery pack — **Gattuso's
  lane**. Not yet reproduced enough times on the SAME pack to localize
  further; 3 occurrences so far have hit 3 different packs, which may mean
  the fault rotates (worth a broader power-system check rather than treating
  each as an isolated single-pack issue).
- **Verify:** the next build's `lab_configuration` step completes
  `_ramp_hvdc_voltage` without raising, and the suite proceeds to run tests.
- **Class:** lab hardware state → **Gattuso**. Kata ticket lab-team#pt2m.
  **Recurred 2026-10-12 (06:00), scitl2, back to a SINGLE pack:** build 37180194
  run_002 `lab_configuration` raised `FailedToSetHVDCVoltageException: ... 24.0-27.0V
  after 5 retries. Last voltages: {1: 0.0, 2: 25.0, 3: 25.0, 4: ...}` — pack **1**
  at 0.0V, others nominal ~25V (a return to the single-stuck-pack shape, not the
  all-4-at-0 variant seen 10/04-10/05). Only one of the build's 5 runs setup-aborted
  on this; the other runs launched fine (so a transient/one-run HVDC ramp miss this
  time, not a whole-batch outbreak). SETUP-ABORT -> Gattuso. Now 4 distinct packs
  across occurrences (packs 4,2,3 + all-4 + now 1) — reinforces fault-rotates,
  broader HVDC check over per-pack.
  **Recurred 2026-10-16 (02:00), scitl2, pack 2:** build 37273537 run_001
  `lab_configuration` raised `FailedToSetHVDCVoltageException: ... 24.0-27.0V after
  5 retries. Last voltages: {1: 25.0, 2: 0.0, 3: 25.0, 4: 25.0}` — **pack 2 at
  0.0V**, others nominal ~25V (single-stuck-pack shape). One-build blip only —
  surrounded by SUCCESS builds (passed:41) on itl-sim03, lab otherwise launching
  fine, so a transient ramp miss, not an outbreak. SETUP-ABORT -> Gattuso. Packs
  seen now 4,2,3 + all-4 + 1 + (again) 2 — fault keeps rotating across packs.
  **Recurred 2026-10-25 06:00, scitl2, pack 4 (single-run blips):** builds 37456095
  run_002 + 37456093 run_003 `lab_configuration` raised `FailedToSetHVDCVoltageException:
  ... 24.0-27.0V after 5 retries. Last voltages: {1: 25.0, 2: 25.0, 3: 25.0, 4: <stuck>}`
  — pack 4 stuck, others nominal ~25V. Only ONE run per build aborted (other runs passed
  → build reads "1 fail / passed 85"), so transient single-run misses while scitl2 otherwise
  runs its RHI-position nightly clean, not an outbreak. These are 2 of the scitl2 06:00
  "fail=4" window; the other 2 were Run-Flight-Script maestro exit-1 harness cancels, NOT
  HVDC. SETUP-ABORT -> Gattuso. Packs now 4,2,3 + all-4 + 1 + 2 + (again) 4 — rotation
  continues; broader HVDC power-system check over per-pack.

### Quad Inverter station stuck faulted after bounce attempts → test_setup dies during lab prep
- **Symptom:** `test_setup` fails, `passed:0`, before any scenario step runs.
  First confirmed on critl, 2026-09-29, continuous SaaS build id=36889813,
  single occurrence.
- **Traceback:** `run_scitl_lab_prep` (`itl_launcher/core/lab_prep.py:1066`)
  -> `_clear_inverter_faults` (918) raises:
  `itl_launcher.core.exceptions.InverterDriveStateFaultException: Stations
  still faulted after 7 bounce attempts: QI=['<station>'], CSI=[], ACT node
  IDs=[]` — first seen with QI station `6B`.
- **Root cause:** lab prep automatically "bounces" (power-cycles) faulted
  inverter stations to clear the fault; after 7 attempts the named station(s)
  were still faulted — points at a hardware fault on that Quad Inverter
  station rather than a transient glitch (7 retries already exhausted).
- **Fix:** physical hardware check of the named Quad Inverter station —
  **Gattuso's lane**. Not yet reproduced enough times to have a confirmed
  remediation step.
- **Verify:** the next build's `test_setup` completes `_clear_inverter_faults`
  without raising for that station.
- **Class:** lab hardware state → **Gattuso**. Kata ticket lab-team#jfd0.
  **Escalated 2026-11-03 02:00 — WHOLE-BUS + now a 2-LAB signature (was single-station critl only).**
  critl (critl-sim01, just recovered from ~44h down) aborts EVERY build at test_setup on this —
  build 37633537 run_001/003 `_clear_inverter_faults` (now at `lab_prep.py:969`, raise-site drifted
  918->969) raised `InverterDriveStateFaultException: Stations still faulted after 7 bounce attempts:
  QI=['1A','2A','2B','3A','3B','4B','5A','5B','6A','6B']` — i.e. **nearly the whole Quad Inverter bus
  (10 stations)**, not one pack; run_002 a 7-station subset. passed:0/ignored:122-182, 15 fails in the
  12h window, sustained ~05:38->09:19 UTC. CONCURRENTLY on **scitl2** (itl-sim03): SaaS build 37642294
  run_001 same exception, single station `QI=['2B']` — interspersed with passing nightly builds, so
  transient/one-station on scitl2 vs whole-bus-solid on critl. Whole-bus-stuck reads as a bigger fault
  (inverter power/comms bus or the bounce path itself) than one pack; match on the exception class +
  `_clear_inverter_faults`, escalate scope via this note. SETUP-ABORT -> Gattuso (physical QI check,
  critl bus-wide first). No Kata (SETUP-ABORT result, standing rule); FM-tracked + this entry.
  **SUSTAINED THE FULL 11/02->11/03 NIGHT, then self-cleared ~06:00 PT (confirmed 11/03 08:04 nightly report).**
  critl's whole-bus QI abort (same 10-station `QI=['1A','2A','2B','3A','3B','4B','5A','5B','6A','6B']`,
  re-confirmed on builds 37633746 all-3-runs + FSCI 37624441 all-5-runs) ran essentially the ENTIRE operating
  window (~12:28 PT 11/02 -> ~06:39 PT 11/03, ~18h) and ate critl's whole nightly + FSCI chain (~28 builds
  Never-ran, passed:0). It then RECOVERED on its own ~06:00 PT: late builds ran clean (S4SYSV-8675
  adm-input-bias 158 passed, S4SYSV-8655 dynamic-pressure-bias 39 passed, SaaS 35-47). scitl2's single-station
  `QI=['2B']` variant persisted as transient single-run blips (37642282/37642283/37642294) interspersed with
  29 clean builds. So the 2-lab QI signature held: critl whole-bus self-clearing, scitl2 2B transient. A
  whole-bus self-clear with no known physical intervention + a rotating scitl2 station points at an inverter
  power/comms-bus or bounce-path INTERMITTENT, not one dead station -> Gattuso, bus-level check while the
  fault is still characterizable. No Kata (SETUP-ABORT result, standing rule); FM-tracked + this entry.

### Build tag is a flight-software version the launcher doesn't know → nightly aborts at lab prep (UnknownFlightSoftwareVersionError)
- **Symptom:** the lab's scheduled nightly actually RUNS (the build is not
  canceled/stranded), but every run aborts at `test_setup__scripted_flight_
  successfully_initialized`, `passed:0`, before any scenario — same passed:0/
  high-ignored shape as the other lab-prep setup-aborts, but with a distinct
  traceback. First confirmed scitl1, 2026-10-06, FSCI nightly build 37051289,
  all 5 run instances identical, tag `s4tc-v5-b019`.
- **Traceback:** `bdd_scripted_flight/interface_provider.py:208 session` →
  `interface_provider.py:138 _verify_aruba_config_and_run_lab_prep` →
  `itl_launcher/core/lab_prep.py:1042 run_scitl_lab_prep` → `lab_prep.py:203
  _effective_tp_groups` → `itl_launcher/core/lab_manager.py:178
  resolve_flight_software_version` raises `itl_launcher.core.exceptions.
  UnknownFlightSoftwareVersionError: Build tag '<tag>' matches no known flight
  software version (v1–v4).`
- **Root cause:** the nightly resolved/provisioned to a build tag whose flight-
  software version (`s4tc-v5-*`) is newer than anything `resolve_flight_software_
  version()` maps — the resolver only knows v1–v4 and raises on the rest. A
  launcher/test-automation **code gap** (no v5 support), NOT a hardware/lab
  fault, and distinct from the "loaded version missing a tuning parameter"
  reload fix (lab-team#4pwp). The tell it's this and not a hardware setup-abort
  is the exception class at `lab_manager.py:178`, not a `WaitForReadyException`/
  `Esc*`/`FailedToSetHVDC*`/`ReflashError`.
- **Fix:** depends on intent — (a) if the lab is intentionally moving to v5,
  teach `resolve_flight_software_version` (+ `_effective_tp_groups`) about v5 →
  **Ronaldinho** (code), **Buffon** verifies; (b) if the candidate pipeline
  resolving an `s4tc-v5-*` tag is wrong (lab shouldn't be on v5 yet), it's a
  build-tag-selection / CI-config issue → **Maldini's lane** + Rashad's call.
  Confirm which before fixing.
- **Verify:** the next nightly's `test_setup` clears lab prep (`_effective_tp_
  groups`) without raising and the suite runs with nonzero `passed`.
- **Class:** SETUP-ABORT shape, root cause = launcher flight-software-version
  support gap → primarily **Ronaldinho** (code) pending the intent decision.
  Kata ticket lab-team#9719. Related to lab-team#5r2c (this was the next-layer
  blocker revealed once 5r2c's candidate-chain blocker cleared 2026-10-06).

### Aruba switch VLAN config drifted from baseline → nightly aborts at lab-prep config verification (SETUP-ABORT)
- **Symptom:** build aborts at `test_setup` / `test_setup__scripted_flight_
  successfully_initialized`, `passed:0`, inside the Aruba config check at the
  START of `_verify_aruba_config_and_run_lab_prep` (`bdd_scripted_flight/
  interface_provider.py:138`) — i.e. BEFORE `run_scitl_lab_prep`'s later steps
  (so it fails earlier than the v5-resolver / tuning-param aborts). The failure
  detail is a VLAN port-membership diff, many lines of
  `[CHANGED] vlan <N>  tagged: '<expected>' -> '<actual>'`. First confirmed
  scitl1 FSCI nightly build 37111839, 2026-10-08: VLANs 314–321 tagged ports
  `'2/8,2/17-2/20' -> '2/8,2/19-2/20,2/29-2/30'` (2/17–2/18 dropped, 2/29–2/30
  added) and VLAN 400 untagged `'2/16' -> None`.
- **Root cause (CONFIRMED 2026-10-08 report cycle):** the Aruba switch's actual
  VLAN port membership no longer matches the baseline the automation verifies
  because the switch was INTENTIONALLY re-cabled under the approved **lab-team#rkqg**
  work (Rashad+Gattuso, 10/07 evening): MDC data trunks moved 2/17→2/29 and
  2/18→2/30 (full 300-321 trunk copied verbatim), 2/16 vacated, with the FI-port
  flip to untagged VLAN 186 (Stage 4) still HELD. The observed drift (2/17/2/18
  dropped + 2/29/2/30 added to VLANs 314-321, VLAN 400 off 2/16) is the exact
  footprint of that change. So this is the **stale-expected-baseline** case, not a
  switch fault — the switch is correct/intended, the automation's expected config
  is behind.
- **Fix:** **UPDATE the automation's expected Aruba baseline** to the new rkqg
  layout (and account for Stage 4 FI-flip still being pending) — do **NOT** restore
  the switch to the old baseline (that would undo the deliberate MDC re-cable).
  CI/config change → **Maldini (recommend) + whoever owns the expected-Aruba-config
  in test-automation (likely Ronaldinho)**; coordinate with the rkqg owner
  (Gattuso/Supervisor) on timing since the switch work is still mid-flight.
- **Verify:** the next nightly's lab prep passes the Aruba config verification
  and proceeds past `_verify_aruba_config_and_run_lab_prep`.
- **Class:** CI-CONFIG stale-baseline (this instance) → **Maldini + Ronaldinho**;
  tied to lab-team#rkqg (intentional switch re-cable). Commented on rkqg
  2026-10-08. Note: this is a scitl1 FSCI-nightly setup-abort layer alongside the
  candidate Run-Flight-Script blocker (lab-team#5r2c) and the v5 resolver gap
  (lab-team#9719); each night the chain that does run reaches a different wall.
  CAVEAT: if a future Aruba-verification abort shows a drift that does NOT match
  the rkqg footprint, treat it as a genuine switch fault (Gattuso), not this
  stale-baseline case — match on whether the diff equals rkqg's 2/29/2/30 move.

### Mission-display MFW softkey never matches expected label → test_setup aborts whole suite (SoftkeyLabelNotMatchedException) (critl)
- **Symptom:** sustained cluster of builds failing at `test_setup`, `passed:0` /
  high-ignored, before any scenario runs — same setup-abort SHAPE as the
  mission-display WaitForReady / ESC / HVDC aborts but a DISTINCT exception.
  First confirmed critl (critl-sim01), 2026-10-15 evening: ~14+ consecutive SaaS
  builds passed:0 over ~3h (01:37→04:25 UTC / 18:37→21:25 PT), e.g. build 37275311
  (uniform passed:0 shape across the whole cluster ⇒ same signature; one build's
  traceback pulled, not each).
- **Traceback:** `sim_automation/controllers/mission_display.py:103
  command_aircraft_mode` → `mission_display_decoder/base_softkey_encoder.py:241
  reset_button_bar` → `:236 _wait_for_label` raises
  `mission_display_decoder.softkey_exceptions.SoftkeyLabelNotMatchedException:
  After 7, unable to Press the MFW back softkey to reset MFW softkeys so key 1
  label is Apps`. I.e. while commanding aircraft mode the automation tries to press
  the MFW "back" softkey to reset the softkey bar, and after 7 attempts the expected
  key-1 label ("Apps") never appears.
- **Root cause (UNCONFIRMED, dual hypothesis):** either (a) the mission display is
  in a bad/wrong state and not rendering the expected MFW softkey bar → lab/
  mission-display state → **Gattuso**; or (b) the MFW softkey layout/labels changed
  and `mission_display_decoder`'s expected labels are stale → automation/decoder
  code gap → **Ronaldinho**. Distinct from FM-crmb/83yc
  (`WaitForReadyException:['MissionDisplayAircraft_2']` at
  `wait_for_simulation_startup` — component-never-ready AT startup) by exception
  class, code path (softkey encoder vs sim startup), and failure mode.
- **Fix:** Gattuso confirms the mission display is healthy and rendering the
  expected UI; if it is, hand to Ronaldinho for the softkey-label mapping. The
  outbreak CLEARED on its own before critl's 00:00 nightly (which launched,
  passed:50) — an evening outbreak, not a hard lockout.
- **RECURRENCE 2026-10-20 02:00 (SUSTAINED, revises the above):** same signature
  `WaitForReadyException ['MissionDisplayAircraft_2']` at `base.py:1881
  wait_for_simulation_startup` ran as a **~70-min sustained lockout** at critl
  (6+ consecutive builds 07:49→09:00 UTC, all `passed:0`, zero real coverage) —
  so it is NOT always a transient evening outbreak; it can hard-lock a lab for an
  extended window. Still SETUP-ABORT → Gattuso first (mission-display/sim-startup
  health); the 09:00 build looked SUCCESS-so-far (possible self-clear). No Kata
  (SETUP-ABORT result).
- **FOLLOW-ON 2026-10-20 06:00 (did NOT self-clear):** the 02:00 "09:00 running"
  build (37340723/37340743) ended `FAILURE passed:0` — the storm ran the **entire
  critl nightly batch to zero coverage** (last build finished 09:24 UTC). As of
  06:00 PT (13:00 UTC) critl is **quiet**: agent critl-sim01 healthy
  (connected/enabled/authorized), BDD queue EMPTY, no builds for ~4h. So the crmb
  storm's worst case = a full nightly cycle burned on setup-aborts, then a dark
  coverage gap. NOT agent-offline. Watch whether the continuous feed re-triggers
  next window; if critl stays dark with a healthy idle agent → escalate as a
  CI-CONFIG trigger issue. Still SETUP-ABORT → Gattuso for the crmb root. No Kata.
- **Verify:** next build's `test_setup` completes `command_aircraft_mode` /
  `reset_button_bar` without raising; suite proceeds with nonzero passed.
- **Class:** SETUP-ABORT shape → primarily **Gattuso** (mission-display state)
  pending the dual-hypothesis decision. Tracked as a failure MODE + this entry;
  **no Kata** (SETUP-ABORT result per standing rule 2026-10-12). Re-file as ONE
  deliberate tooling ticket only if Gattuso confirms the display is physically
  fine (→ decoder code bug, Ronaldinho).

  **Cross-lab 2026-11-22:** variant `SoftkeyLabelKeypressCheckException: Unable to get a label "Load" for softkey … key9` + `AircraftModeFailedToSet eLoad` on SCITL1 Wingborne (38085469, 35 pass/2 fail) matches critl 12551 (`Expected 'Load' for key9, actual 'Trip Settings'`) — same key9 'Load' mapping on two labs → software/mapping, not lab. (Maldini)

### Rollup ingested before the overnight batch → report narrative is a night stale but labeled fresh (CI-CONFIG, Maldini)
- **Symptom:** the morning nightly-report narrative/dashboard shows a night that doesn't match live reality — e.g. reports a lab DARK when it actually recovered, or misses the overnight setup-abort storm. `s4sysv-rollup.json` `last_night.window` is the night-BEFORE-last (e.g. 10/18→10/19 at an 08:00 report for the 10/19→10/20 night), and `nightly-report.json`'s `summary`/`narrative` inherit it, while `nightly-report.json.window` still LABELS it the fresh window. First confirmed 2026-10-20 08:03 report: rollup `updated` 01:28, newest DB row 10/19 14:57 PT — the whole overnight batch (critl crmb storm, scitl1 recovery) ingested AFTER.
- **Root cause:** the rollup ingest runs too early (~01:28), BEFORE last night's nightly/continuous builds finish, so its `last_night` 08:00→08:00 window resolves to the prior completed night. The report's prose fields read the stale rollup; only `nightly-report.json`'s `labs[]` two-mode block is pulled fresh from TeamCity at report time.
- **Fix:** move the rollup ingest to AFTER the nightly completes (post-08:00), or have the report narrative read the fresh `labs[]` aggregation (per-build crit/review/noise + FLIGHT_SCRIPT_FILE scenario resolution) instead of the stale rollup summary. Recommend/own in Maldini's CI lane; does not touch TeamCity/lab state.
- **Detection/workaround (until fixed):** cross-check `rollup.updated` / `newest_ts` and `nightly-report.summary`'s claimed dates against the dispatch date BEFORE trusting the aggregate; if stale, rebuild the feature-health lens from `nightly-report.json.labs[]` + live read-only GETs (what the 2026-10-20 report did).
- **Class:** CI-CONFIG reporting-accuracy → **Maldini's lane**, recommend/fix the gatherer. Kata ticket **lab-team#caf4** (filed 2026-10-20). Sibling to the sandbox-namespace false-positive entry above (both are gatherer-accuracy, not TeamCity/lab faults); same class as the recurring `latest-teamcity.txt` "snapshot frozen a window behind" note.
  **Recurred 2026-10-24 08:08 (4th straight cycle).** rollup.updated=10/23 15:00, last_night.window=10/22→10/23 at a 10/24 dispatch; nightly-report.summary inherited the stale 10/22→10/23 window. New wrinkle this cycle: the stale rollup listed feature **6299 as `newly_clean`**, yet fresh labs[] shows 6299 (loss-of-data-from-ESC, critl) as the MOST-broken scenario last night — so trusting the rollup would have celebrated a scenario that actually re-broke. Reinforces the fix: narrative must read nightly-report.json.labs[] (fresh), not the rollup summary. Report rebuilt from labs[] again.
  **Recurred 2026-10-25 08:05 (5th straight cycle).** rollup.updated=10/24 15:00, last_night.window=10/23->10/24 at a 10/25 dispatch; newest row 10/24 14:30. New wrinkle: nightly-report.json.summary (inherited from the stale rollup) claimed **CRITL "ran"** - but critl was DARK last night (agent down, 0 builds). So the stale summary now misreports COVERAGE, not just stale feature counts. Rollup newly_clean empty + a night old. Report rebuilt from labs[] again.
  **Recurred 2026-10-26 08:04 (6th) and 2026-10-27 08:05 (7th straight cycle).** 10/27: rollup.updated=10/26 15:00, last_night.window=10/25->10/26 at a 10/27 dispatch; summary inherited the stale "10-25->10-26, 89%" window. This cycle the stale summary UNDER-reported reality — critl RECOVERED and ran a real nightly AFTER the ~15:00 ingest, and 12990 (the prior night's biggest break) went CLEAN — neither of which the stale rollup/summary or its empty newly_clean could show. 7 straight cycles now; the fix (ingest post-08:00 OR narrative reads labs[]) is overdue. Report rebuilt from labs[] again.
  **Recurred 2026-10-30 08:05 (8th straight cycle).** rollup.updated=10/29 15:00, last_night.window=10/28->10/29 at a 10/30 dispatch; newest_ts 10/29 21:22. Stale summary claimed "7 of 15 critical-clean (47%), SCITL1/ITL1/MCL dark" for 10/28->10/29; fresh labs[] for 10/29->10/30 shows CRITL critical breaks on 9744/6258/12988/6259 (Powered Network) and stale newly_clean (7167 only, a night old). 8 straight cycles; fix still unshipped. Report rebuilt from labs[] again.
  **Recurred 2026-11-01 08:05 (9th straight cycle).** rollup.updated=10/31 12:03, last_night.window=10/30->10/31, newest_ts 10/31 17:40 at an 11/01 dispatch; nightly-report.json.summary inherited the stale "10-30->10-31, 41 of 46 critical-clean 89%, CRITL ran" window. Doubly wrong this cycle: (a) it claims CRITL "ran" (the stale 10/30->10/31 CRITL night) when the REAL last night (10/31->11/01) had critl DARK (agent down) and SCITL2 as the sole carrier; (b) nightly-report.json.labs[] is now just a list of lab-NAME strings, no per-lab two-mode struct, so even the "fresh" path had nothing to rebuild from — the narrative was rebuilt entirely from live read-only testOccurrences GETs on itl-sim03's window builds. 9 straight cycles; fix (ingest post-08:00 OR populate labs[] with the per-build crit/review/noise struct) now badly overdue. Report rebuilt from live GETs again.
  **Recurred 2026-11-15 08:05 (10th+ cycle).** rollup.updated=11/14 15:00, last_night.window=11/13->11/14, newest_ts 11/14 14:55 at an 11/15 dispatch; nightly-report.json.summary inherited the stale "22 of 38 critical-clean 58%, 11/13->11/14" window. This cycle labs[] WAS fully populated with the per-build two-mode crit/review/noise struct (93 builds), so the fresh rebuild was clean: real last night (11/14->11/15) = 52 of 77 tests critical-tests-clean (68%), 52 Ready / 19 Failing (10 crit) / 6 Never ran — a BETTER night than the stale 58% the summary showed (prior night was a worse CRITL night). Contrast: the stale rollup's 53 builds vs the fresh 93 confirm they are different nights. caf4 holds; narrative led from labs[] per the standing workaround.

### Switch-target compiled load-env file missing → scitl1 nightly-candidate provisioning aborts (FM-099)
- **Symptom:** the `Joby_TestAutomation_ProvisionSCITL1nightlycandidate` build (the scitl1
  nightly-candidate provisioning step, part of the 5r2c candidate chain) fails during
  provisioning with `[FAIL] ethernet_switch_computer:esc_scitl_alpha10_6_switch_targets_
  inhabited_flighttest - Compiled load env file not found (no LRU filter, attempt 3 of 3)` —
  `passed:0`, before any scenario. Distinct from the Aruba VLAN-drift and VSC-reflash
  setup-aborts (different step, different artifact). First seen 2026-10-11 (build 37174155),
  still recurring 2026-10-23 — 7 occurrences, **scitl1 only**.
- **Root cause (UNCONFIRMED):** the provisioning step can't find the *compiled* load-env file
  for the `esc_scitl_alpha10_6 ... inhabited_flighttest` switch target after 3 attempts —
  either the compiled artifact was never built/published for that target (a provisioning/
  CI-config gap, tied to the scitl1 candidate chain 5r2c/9719), or the lab's switch load-env
  state is missing it (lab-software-load state). Confirm which before routing hard.
- **Fix:** if the compiled load-env artifact is simply absent from the candidate build →
  provisioning/CI-config → Maldini's lane + whoever owns the scitl1 candidate pipeline; if the
  switch target genuinely lacks the load-env on the lab → lab-load state → Gattuso. Not yet
  diagnosed to one side.
- **Verify:** the next ProvisionSCITL1nightlycandidate build completes the switch-target
  load-env step without the "Compiled load env file not found" FAIL.
- **Class:** SETUP-ABORT shape on the scitl1 candidate chain → **Gattuso first** (confirm lab
  load-env state), CI-config fallback → Maldini. No Kata yet (provisioning-result abort; file ONE
  deliberate ticket only if confirmed a candidate-pipeline config gap in Maldini's lane). FM-099.

### VeriStand not deployed on the lab → every build aborts at passed:0 "Deploy via ITL Launch" (FM-180, critl) — AGENT-BACK ≠ LAB-PRODUCING
- **Symptom:** a lab's builds (seen first on critl's continuous SaaS feed) all end
  `passed:0` / `Tests failed: 1`, retrying (`retry attempt 1/3`, `reAddedOnStop`),
  each build only ~1-2 min long, with failure text:
  `VeriStand reports Deployed='false' on <ip> (e.g. 10.29.96.96). Deploy via ITL
  Launch on the VeriStand PC, then retry.` class = **excluded** (FM-180). The lab's
  TeamCity agent is CONNECTED and picking up builds — this is NOT the agent-strand
  (5r2c) shape (there the agent is `connected=false` and nothing starts).
- **Root cause:** the lab's VeriStand (the real-time sim target on the VeriStand PC)
  is not deployed, so the automation has nothing to run the scenario against and
  aborts before any test. A **lab-state / VeriStand-deploy** issue, distinct from the
  agent being offline. First confirmed critl (critl-sim01), **2026-10-26 08:00**: after
  critl-sim01 self-RECONNECTED overnight (~07:49 PT, having been unregistered since
  07:23 PT 10/24), all 8 continuous SaaS builds it picked up (ids 37456601-37456607,
  37464171) aborted FM-180 at `10.29.96.96`, and the 317-build nightly queue stayed
  stranded (did not drain). The tell this cycle: an agent coming back does NOT mean
  the lab is producing coverage — the next wall can be VeriStand-not-deployed.
- **Fix:** deploy VeriStand on the lab's VeriStand PC via **ITL Launch**, then the
  queued builds can run. Lab-state action → **Gattuso's lane** (not Maldini's
  teamcity-agent grant, which is agent-lifecycle only; and not an agent restart —
  the agent is already up).
- **Verify:** the next build on that lab gets past the VeriStand-deploy check and runs
  real tests (nonzero passed); the stranded nightly queue begins draining.
- **Class:** lab-state / VeriStand-deploy SETUP-ABORT → **Gattuso**. Tracked as
  FM-180 (INFRA_SETUP, excluded). **No Kata** (SETUP-ABORT result per standing rule
  2026-10-12). Watch: if the 317 nightly builds ALSO FM-180-abort once they start,
  it's the same deploy gap fleet-wide on critl, not a per-build blip.

### PoDL controller REMOTE request not confirmed — panel won't foreground → lab_configuration aborts (PoDLRemoteError) (critl)
- **Symptom:** build fails at `lab_configuration`, `passed:0`, before any test (SETUP-ABORT
  shape), seen on the SaaS continuous feed as short ~1-2 min builds ("Tests failed: 1,
  passed: 0") in a cluster. Traceback:
  `joby_maestro/core/itl_manager.py:268 _run_test` → `itl_launcher/core/lab_manager.py:530
  configure_lab` → `self._podl_controller.ensure_remote()` → `itl_launcher/hardware_managers/
  podl.py:145 ensure_remote` raises `itl_launcher.hardware_managers.podl.PoDLRemoteError:
  PoDL controller REMOTE request <uuid> was not confirmed: RuntimeError: PoDL panel is not
  foreground after two attempts (show=1, activate=0/0); ... class='Windows.UI.Core.CoreWindow',
  pid=<pid> ... Bring-up stopped.` First confirmed critl (critl-sim01), **2026-10-27 06:00**,
  build 37491802 (`Joby_Joby_SimulatorAsAService_CRITL1_BDD` #2255), a ~6-build passed:0 cluster
  11:54→12:05 UTC on the continuous tail — note the critl NIGHTLY chain itself ran fine the same
  window (24 passed + Grafana composite), so this is a continuous-feed abort, not a full lockout.
- **Root cause (dual hypothesis):** `ensure_remote()` brings the PoDL control-panel GUI (a Windows
  UWP app, `Windows.UI.Core.CoreWindow`) to the foreground and activates it to set the FI/PoDL box
  to REMOTE; after 2 attempts the panel would not foreground/activate (show=1 but activate=0/0,
  foreground stuck on another window's pid), so REMOTE couldn't be confirmed and bring-up stopped.
  Either (a) the PoDL panel app on critl's PoDL controller PC is in a bad window state (crashed /
  minimized / wrong desktop / another window holding foreground) → lab/host state → **Gattuso**; or
  (b) the `ensure_remote()` foreground logic is brittle → automation-tooling bug → **Ronaldinho**.
  DISTINCT from the "FI box left in LOCAL mode" entry (that is a downstream `LauncherApiError`
  NIC-DOWN at sim_control configure-async; this is the `ensure_remote` step itself failing to drive
  the panel UI — different code path `podl.py:145`, different root cause).
- **Fix:** Gattuso check the PoDL controller PC on critl — bring the PoDL panel app to a normal
  foreground state (restart it / clear whatever window holds foreground). If the panel is healthy and
  it's the automation's foreground logic that's flawed, hand to Ronaldinho for `ensure_remote()`
  robustness.
- **Verify:** next build's `lab_configuration` completes `ensure_remote()` without raising
  PoDLRemoteError; the lab launches and runs tests.
- **Class:** SETUP-ABORT (lab/host state) → **Gattuso** first (dual hypothesis). FM-tracked.
- **Variant (2026-12-14, critl-sim01):** same `podl.py:145 ensure_remote` abort but the message ends `was not confirmed: SystemExit: 2; state_after=None. Bring-up stopped.` (not the panel-foreground RuntimeError). Hit 8 CRITL builds in a row (10584 ×7, 1724) the minute critl-sim01 reconnected after ~63 h dark — an agent coming back does not mean the lab launches; check PoDL/FI box REMOTE + panel first. Same class → Gattuso.
  **NO Kata** (setup-abort result, standing rule 2026-10-12); re-file as ONE deliberate tooling
  ticket (Ronaldinho) only if Gattuso confirms the panel app is healthy → automation bug.
  **CROSS-LAB SPREAD 2026-10-27 08:00 (now 2-lab: critl + scitl2):** the same PoDLRemoteError signature
  appeared across BOTH labs in the 10/26→10/27 window — ~6 builds on critl's continuous feed
  (FM-185/186/188/190/191/192) AND ~3 on **scitl2**'s continuous feed (FM-184/187/189), each a distinct
  REMOTE-request UUID, all `passed:0` at `lab_configuration` → `ensure_remote` panel-not-foreground.
  So it's no longer critl-only: either the PoDL panel-foreground problem exists on both labs' PoDL
  controller PCs (→ Gattuso, per-lab) or the `ensure_remote()` foreground logic is brittle enough to
  fail on any lab (→ Ronaldinho, stronger now that 2 labs hit it). Nightlies on both labs still ran —
  this is a continuous-feed cluster, not a full lockout. SETUP-ABORT → Gattuso first. No Kata.
  **ESCALATED 2026-10-28 02:00 — now FLEET-WIDE and ON THE NIGHTLIES (full coverage loss), + NEW variant.**
  The PoDL abort jumped from continuous-tail clusters to WIPING the nightlies: scitl2 21 fail / 0 pass
  and critl 22 fail (recent builds all `lab_configuration` passed:0). testOccurrences details confirm:
  - **critl** (build 37525284): original variant "PoDL panel is not foreground after two attempts
    (show=1, activate=0...)".
  - **scitl2** (build 37524649, run_001-005 all): a **NEW RuntimeError sub-reason** — "PoDL panel
    **dimensions changed; no click was issued; state_after=None**" (the panel's window geometry moved so
    the automation's coordinate-based click was never issued). Distinct from "not foreground" but same
    `podl.py:145 ensure_remote` raise site and same PoDLRemoteError class.
  TWO distinct RuntimeError sub-reasons ("not foreground" + "dimensions changed, no click issued"), both
  from coordinate/window-driving of a UWP panel the automation can't reliably control, now breaking BOTH
  labs' NIGHTLIES → the balance tips hard to hypothesis (b): `ensure_remote()` UI-driving logic is
  brittle/broken (→ Ronaldinho), with Gattuso still to confirm the panels are physically healthy. This
  is no longer a minor tail — it is the dominant fleet-wide coverage loss this cycle. STILL SETUP-ABORT
  → Gattuso first (confirm panels healthy); the moment he does, this becomes ONE deliberate tooling
  ticket for Ronaldinho (ensure_remote robustness: re-query panel geometry/foreground before clicking,
  retry on dimension change). No Kata yet (gated on Gattuso's panel-health confirm, per this entry).
  **PERSISTED 2026-10-28 08:00 (2nd straight report window, still dominant):** the storm did not clear
  overnight. scitl2's ENTIRE nightly was PoDL-wiped AGAIN — 19 builds, 0 pass / 19 fail, the full FMET
  loss-of-power/data suite, all "dimensions changed; no click was issued" (FM-205 et al). critl kept the
  "not foreground" variant on its FSCI nightly + continuous tail (FM-204). Both sim agents were UP
  (itl-sim03/critl-sim01 connected=true) — so this is purely the ensure_remote UI-driving failure, not an
  agent/strand issue. Net: scitl2 gave ZERO feature coverage 2 windows running while its agent was
  healthy. Still SETUP-ABORT → Gattuso first (panels on BOTH labs); gating decision for the Ronaldinho
  tooling ticket is now overdue. No Kata yet (same gate).
  **PARTIAL CLEAR 2026-10-29 08:05 (3rd window — now SCITL2-ONLY, critl's variant cleared):** the storm
  split. critl's **"not foreground"** variant (FM-204) CLEARED — critl launched a real nightly this window
  (9743 clean 70-pass, 12988 real critical break, FSCI review-tier) and a 52-build continuous feed, so
  critl's PoDL abort is gone this cycle. scitl2 is the opposite: its ENTIRE nightly PoDL-wiped a 3rd
  straight window — 7 nightly builds (6259/6258×2/6256/6281/9744 FMET + FSCI) + 3 continuous, ALL the
  **"PoDL panel dimensions changed; no click was issued; state_after=None"** sub-variant (FM-253..262),
  each a distinct REMOTE-request UUID, passed:0 at `podl.py ensure_remote`. itl-sim03 connected=true the
  whole time → 3rd straight window of ZERO scitl2 feature coverage on a healthy agent. That the
  "not foreground" variant can clear on one lab while "dimensions changed" persists on another points at a
  PER-LAB panel/geometry state (scitl2's PoDL controller PC window geometry) as much as the shared
  ensure_remote robustness gap — strengthens the per-lab Gattuso check on scitl2 specifically. Still
  SETUP-ABORT → Gattuso first (scitl2 PoDL controller PC window state); Ronaldinho ensure_remote tooling
  ticket (re-query geometry/foreground before clicking, retry on dimension change) still gated on that
  confirm and overdue. No Kata yet (same gate).
  **RECOVERED 2026-10-30 02:00 (scitl2 PoDL storm CLEARED after 3 straight wiped windows).** scitl2's real
  production FSCI nightly (`...SCITL2Nightly_FsciNightly_FSCI_BDD`, build 37575391) LAUNCHED ~00:00 PT 10/30
  — 66 passed, lab brought up past `ensure_remote`, no PoDLRemoteError. The "dimensions changed" storm either
  self-cleared or the scitl2 PoDL controller PC was serviced between the 08:05 report and now — ASK Gattuso
  which, to record the actual remediation (same open question as the 09-18 FI-box recovery). PoDL abort now
  absent fleet-wide this cycle (critl cleared 10/29, scitl2 10/30); scitl2's residual is ordinary REAL TEST
  FAILURES (wait_for_aircraft_mode cascade + persistent-CBIT, see next entry), not setup-abort. Watch for
  re-flare; if it stays clear 2+ windows the ensure_remote tooling ticket can stand down from overdue to watch.
  **RE-FLARED 2026-11-01 06:00 PST on scitl2 — FULL LOCKOUT + a THIRD sub-variant ("failed (exit 1)" at
  mutex.acquire).** After 2 clean windows (recovered 10/30 02:00, healthy through 11/01 02:00 with real
  FlightSensors coverage), scitl2 flipped back to a solid PoDL abort storm at ~09:30 UTC (01:30 PST) and
  stayed solid: **128+ consecutive `lab_configuration` passed:0 builds**, the ENTIRE ~130 nightly queue
  churned to aborts (q drained 130→0 producing zero coverage), ~4.5h at snapshot, still running. NEW
  sub-reason (build 37601800, all 3 runs): `podl.py:130 ensure_remote` raises `PoDLRemoteError: PoDL
  controller REMOTE request <uuid> failed (exit 1)` with the PoDL phase log reaching `mutex.acquire.begin`
  before failing — i.e. the PoDL controller PowerShell script itself exited 1 during mutex acquisition,
  NOT the window-foreground ("not foreground") or coordinate-click ("dimensions changed") UI-driving
  variants. Same PoDLRemoteError class / same `ensure_remote` step, different raise line (130 vs 145) and a
  script/mutex failure mode → this sub-variant points MORE at the PoDL controller PC's script/host state
  (stuck mutex / prior PoDL process not released / controller service wedged) than at the UI-driving logic,
  shifting this instance back toward Gattuso's host check. itl-sim03 connected=true throughout → healthy
  agent, so this is purely the PoDL abort, not a strand. Match on PoDLRemoteError at ensure_remote
  regardless of the three sub-reasons (not-foreground / dimensions-changed / exit-1-at-mutex). SETUP-ABORT
  → Gattuso first (check scitl2's PoDL controller PC: clear any stuck PoDL mutex/process, restart the PoDL
  controller service/app). No Kata (setup-abort result, standing rule); FM-tracked. The ensure_remote
  robustness ticket (Ronaldinho) stays gated on Gattuso's host-health confirm but is now 2nd-flare overdue.
  **ROOT-CAUSE SURFACED 2026-11-02 02:00 on scitl2 — the PoDL script now names WHY it exit-1s: "requires
  exactly one logged-in desktop session for the SSH user."** scitl2's FSCI nightly (build 37611989,
  `...SCITL2Nightly_FsciNightly_FSCI_BDD`, all 5 runs) PoDL-aborted at 00:00 PT; full testOccurrences pull
  shows the PoDL phase log reaching `mutex.release.complete` then `phase=script.error` with the literal
  message: **`PoDL startup requires exactly one logged-in desktop session for the SSH user. ... Bring-up
  stopped; check the station before retrying.`** This is the SAME exit-1 family as 11/01 but the script's
  OWN self-diagnosis of the cause: the PoDL controller PC is NOT in the required state of exactly ONE
  interactive desktop session for the SSH `joby` user (zero sessions — console logged out / locked /
  RDP-disconnected — or more than one). Because `ensure_remote` drives a UWP panel GUI, it needs exactly
  one live desktop session to attach to; the host has drifted out of that state, so every bring-up exit-1s
  at mutex. This almost certainly explains the 10/27→11/01 PoDL storms too (same host-session root, less
  explicit message). FIX is now specific → **Gattuso:** on scitl2's PoDL controller PC, ensure exactly ONE
  logged-in interactive desktop session for the SSH user (log the console back in / reconnect the RDP
  session as the `joby` user, and close any duplicate sessions), then re-run. Agent itl-sim03 connected=true
  throughout (lastActivity 11-02 10:00 UTC) → purely the PoDL host-session abort, not a strand; scitl2
  produced ZERO coverage tonight (one FSCI nightly build, PoDL-aborted, then q=0). This is a NEW diagnostic
  sub-reason, NOT a new signature (same PoDLRemoteError/ensure_remote family) → recurrence on THIS entry,
  no new playbook entry. No Kata (setup-abort result, standing rule); FM-tracked. The sharper root cause
  also sharpens the Ronaldinho robustness item: `ensure_remote` should check for / surface the
  "exactly one desktop session" precondition up front instead of exit-1ing opaquely at mutex — still gated
  on Gattuso confirming the host-session fix holds.

### Maintenance-host service version skew → every scitl1 build aborts at lab_configuration (IncompatibleServiceVersionError) (CI-CONFIG, lab-team#4kpt)
- **Symptom:** every scitl1 build fails at `lab_configuration`, `passed:0`, before any test. Traceback
  ends: `itl_maintenance_host_client/api_client.py:290 check_service_version` → raises
  `itl_maintenance_host_client.exceptions.IncompatibleServiceVersionError: Maintenance host service
  version 0.10.0 does not match: client requires ~=0.9.0.` First confirmed scitl1, 2026-10-28 02:00,
  build 37512745 run_001.
- **Root cause (version skew):** scitl1's maintenance-host SERVICE is on **0.10.0** while the automation's
  `itl_maintenance_host_client` pins **~=0.9.0** (0.9.x only). The client refuses to proceed → the lab
  can't be configured. A toolchain version-compatibility problem, NOT a hardware fault or a test defect;
  blocks ALL scitl1 coverage until realigned. Distinct from the tuning-param (4pwp) and v5-resolver
  (9719) version mismatches by the exception class + raise site (`check_service_version`).
- **Fix (dual hypothesis, confirm which first):** (a) maint-host 0.10.0 was upgraded out-of-band /
  prematurely on scitl1 → roll the service back to 0.9.x (lab-software-load → **Gattuso**); or (b) 0.10.0
  is the intended new baseline and the client pin `~=0.9.0` is stale → bump the client constraint in
  test-automation (code → **Ronaldinho**, Buffon verifies). Gattuso confirms what/when the service was
  upgraded; that decides the side.
- **Verify:** next scitl1 build clears `check_service_version` without IncompatibleServiceVersionError
  and lab_configuration proceeds.
- **Class:** CI-CONFIG / toolchain version-skew → **Maldini's lane** to recognize + route; executes via
  Gattuso rollback or Ronaldinho pin-bump (Supervisor-gated). **Kata ticket lab-team#4kpt** (filed as ONE
  deliberate infra ticket — this is a systematic config blocker, not a per-build setup-abort result).
  Note: scitl1's agent itl-sim05 RECOVERED this cycle (no longer the 5r2c strand); a separate transient
  "a maestro container is still running on this host" blocker was also seen 21:16 PT 10/27.
  **UPDATE 2026-10-30 02:00 — itl-sim05 FLAPPED AGAIN and scitl1 is RE-STRANDED (5r2c), not recovered.**
  itl-sim05 came up briefly ~15:00 PT 10/29 (ran a handful of failing/canceled builds — 1-fail/0, exit-143
  Run-Flight-Script cancels, the maestro-container blocker), then re-unregistered; live GET at 02:00
  shows connected=false. The full SCITL1 nightly FSCI chain is now queued and stranded (10 queued,
  waitReason "There are no idle compatible agents which can run this build": ProvisionSCITL1nightlycandidate
  + FSCI_BDD + LaunchAllFSCINightlyJobs + Composite_GrafanaUpload + TopHatInceptorCBITHealth + continuous
  SaaS). So 4kpt (version skew) sits UNDER the 5r2c agent-down strand again — the agent must hold before
  4kpt even matters. Host-side root (flaps, restart won't hold) → 5r2c HOST inspection.
  **RECURRED 2026-11-04 02:00 on critl — now a 2-LAB signature (was scitl1-only), but TRANSIENT on critl.**
  critl build 37653213 run_001 `lab_configuration` raised the IDENTICAL
  `IncompatibleServiceVersionError: Maintenance host service version 0.10.0 does not match: client requires
  ~=0.9.0.` at `api_client.py:290 check_service_version` — i.e. critl's maint-host is ALSO on 0.10.0 vs the
  client's ~=0.9.0 pin. UNLIKE scitl1 (where it blocked EVERY build), on critl this was a SINGLE early-window
  blip (07:29 UTC / ~23:29 PT): the very next builds ran clean (passed 125/131/122). So on critl 4kpt is
  currently transient/one-build, not an all-builds block — but the host-version skew is now present on a 2nd
  lab, which strengthens hypothesis (b): 0.10.0 may be the intended new baseline rolling across hosts and the
  client pin `~=0.9.0` is stale (→ Ronaldinho pin-bump), rather than a per-lab out-of-band upgrade. Gattuso
  confirms whether critl's maint-host was upgraded to 0.10.0 deliberately. CI-CONFIG → Maldini's lane; no new
  Kata (recurrence on lab-team#4kpt).

### FSCI nightly aircraft-mode never reached → flight-phase cascade (wait_for_aircraft_mode) (REAL TEST, watch) (scitl2)
- **Symptom:** a REAL launched FSCI nightly (lab up, nonzero passed) fails a CLUSTER of flight-phase steps
  that all block on reaching an aircraft mode — `test_transition_state_to_efly`, `test_transition_state_
  to_eload`, `test_airplane_take_off_to_5_m`, `test_activate_trc`, `test_hover_climb`, `test_airplane_hover`
  — plus `test_verify_no_persistent_cbits_detected` (the known CBIT family) and `test_wait_until_load_
  configuration_is_achieved`. NOT a setup-abort (passed:66, lab clearly launched). First seen scitl2,
  2026-10-30 00:00 PT, build 37575391 (`...SCITL2Nightly_FsciNightly_FSCI_BDD`, 24 failed / 66 passed),
  the FIRST real nightly after scitl2's 3-window PoDL storm cleared.
- **Traceback (lead):** `sim_automation/controllers/flight_computer.py:317: in wait_for_aircraft_mode` —
  the automation waits for the flight computer to report the commanded aircraft mode and it never arrives,
  so every downstream flight phase that needs that mode fails. (cmessage part: `bdd_scripted_flight/core/
  verify_cmessage.py:467`; CBIT part: `pytest_bdd/scenario.py:174`.)
- **Root cause (UNCONFIRMED):** aircraft mode not being reached could be (a) lab/sim not fully settled on
  the first nightly right after the PoDL recovery (a one-night readiness blip), or (b) an FCS / flight-
  computer mode-command regression → REAL TEST, Ronaldinho+Buffon. Watch whether it recurs on the next
  scitl2 nightly before treating it as a confirmed code defect vs a post-recovery settle.
- **Class:** REAL TEST FAILURE (lab launched) → **Ronaldinho + Buffon**. No Kata (automation RESULT, standing
  rule 2026-10-12); tracked here + as a failure MODE. Single occurrence — WATCH for recurrence.

---

## Kata ref corrections (Maldini, 2026-10-13) — several carried refs were PHANTOM

Discovered this cycle (Kata MCP reconnected) that several Kata refs cited above and in
memory **do not exist** in the lab-team project (kata.show -> 404) — most likely "filed"
during earlier Kata-down windows where the create never actually flushed. Re-filed the
active ones fresh; **use the NEW refs going forward:**

- **83yc** (critl mission-display `WaitForReadyException['MissionDisplayAircraft_2']`) -> **re-filed as lab-team#crmb**.
- **pt2m** (HVDC `FailedToSetHVDCVoltageException`, rotating pack) -> **re-filed as lab-team#e8yk**.
- **s492** (VSC `ReflashError`, all-6-VSC cb0083) -> **re-filed as lab-team#c39y**.
- **NEW lab-team#1hcs** — CI-CONFIG: update the automation's expected Aruba baseline to the
  (now CLOSED/verified) rkqg layout. This is the concrete open action behind the Aruba
  stale-baseline entry above; rkqg itself is CLOSED (switch re-cable done+verified 10/09),
  so the only remaining work is the baseline update. scitl1's SaaS/nightly aborts at
  `ArubaConfigMismatchException: matches none of 2 known-good baselines`, diff = exact rkqg footprint.
- **NEW lab-team#s6jy** (P2) — cross-lab REAL TEST FAILURE: persistent CBITs detected
  (`test_verify_no_persistent_cbits_detected`, cbit.py:422, scitl2 + critl). Real-test-failure,
  tracked in Kata not this playbook.
- **STILL PHANTOM (not yet re-filed): m8n6** (scitl2 VNC-3 cmessage verify_multiple_cmessage_members
  @ cmessages.py:414). Re-file next time it recurs in a snapshot. Also UNVERIFIED (may be phantom):
  kg7w, bc4g, 9719, 4pwp, wzr0, jfd0, 09e2, 56gb, 83yc-relateds — verify before citing.

### [PROVISIONAL] SQI + VSC1-network comms fail "after fault clearance" on critl (REAL TEST — watch recurrence)
- **Seen:** 2026-10-22 02:00 cycle, critl build 37404097 (1 fail / 86 passed — low rate).
- **Cluster (appear together):**
  `test_check_sqi_conditions_after_fault_clearance[4]` — traceback through
  `pytest_bdd/scenario.py:174 scenario_wrapper` → `_execute_scenario` →
  `pytest_bdd_after_scenario` hook (fails in the after-scenario verification).
  `test_verify_communication_status_between_vsc_1_and_each_network_after_fault_clearance[eFlightCriticalNetworkBlue]`
  `…[eFlightCriticalNetworkGreen]` (likely cascade from the same scenario).
- **Shape:** fault-clearance RECOVERY verification — after a fault is cleared, SQI
  conditions and VSC1↔Blue/Green network comms are not verified. Lab launched fine
  (not a setup-abort). Distinct from crmb (wait_for_simulation_startup) and rz9v
  (GPS-CAS lookup_bits).
- **Route:** REAL TEST → Ronaldinho + Buffon. **No Kata** (real-test result, standing rule).
- **Status:** PROVISIONAL. **Update 2026-10-22 08:10 nightly report:** the pitch-bounds
  variant (FM-072, `VehicleMonitorException: Pitch value … outside of bounds`) RECURRED on
  critl — 2 builds this window (37404097, 37404418), crit=1 each, still low-rate. More
  importantly, the DOMINANT form of this "after fault clearance" recovery-verification family
  is **FM-037** (`VerifyMultipleCmessageException: Failed to verify cmessage within specified
  time`, 99 critical occ, cross-lab critl+scitl2+scitl1, ~8 critl builds/night at crit=5) hitting
  the SAME tests — `test_check_sqi_conditions_after_fault_clearance`, `test_check_txrx_rates_
  after_fault_clearance`, `test_verify_communication_status_of_lrus_after_fault_clearance`. So
  "recovery verification after a fault is cleared/removed" is a real cross-lab critical THEME
  (FM-037 cmessage-verify-timeout as the lead, FM-072 pitch-bounds + FM-030 assert-False health/
  ISM-verify-after-fault-removal as siblings), not a one-off flake. Still REAL TEST →
  Ronaldinho+Buffon, **no Kata** (result, standing rule); tracked as FMs. Kept here as a
  recognition aid, not promoted to a Gattuso/CI signature.

### Crew-alert CAS cmessage-verify fails across ALL power-loss scenarios → CrewAlertIds 53/61 never raised (REAL TEST, systemic) (scitl2)
- **Symptom:** the lab launches fine (passed 40–100 per build) but a SINGLE critical test,
  `test_check_for_cas_messages`, fails with the IDENTICAL exception across many unrelated power-loss
  scenarios: `sim_automation.exceptions.HelperExceptions.VerifyCmessageException: Failed to verify
  eMissionDisplayActiveCrewAlertsMessage.CrewAlertIds contains 53!` (even iterations) / `... contains 61!`
  (odd iterations). The tell it is ONE systemic break, not per-scenario defects: same test + same exception
  + the SAME two expected CrewAlertIds (53, 61) across totally different faults. First confirmed scitl2
  2026-11-04 06:00 across builds 37643509/510 (S4SYSV-6278 loss_of_data_to_a_vnc), 37643511/512 (S4SYSV-6331
  loss_of_data_through_quadphy_4), 37643559 (S4SYSV-6272 loss_of_power_to_a_bcdm), 37643608 (S4SYSV-9743
  loss_of_power_to_an_fcc), + S4SYSV-3672 (dark_fcc_loss_of_redundant_podl) seen at the 02:00 cycle.
  `test_check_for_cas_messages` is class=**critical** in every one of these scenarios.
- **Root cause (hypothesis, REAL-TEST → dev/test owns):** after a power-loss / loss-of-data fault the FCS is
  expected to raise crew-alert CAS ids 53 and 61 (on eMissionDisplayActiveCrewAlertsMessage), and they are
  consistently ABSENT. Either (a) a real FCS/CAS regression where those two alerts stopped being emitted for
  the whole power-loss family, or (b) the test expectation for ids 53/61 went stale vs a recent CAS-id
  change. One shared root across the family either way. NOT a setup-abort (labs launch) and NOT lab hardware.
- **Fix:** dev/test triage — Ronaldinho confirms whether 53/61 should still be raised post-fault (code) vs
  the expectation being stale; Buffon verifies. Starting point: diff recent FCS CAS-id / crew-alert changes
  against the test's expected-id list.
- **Verify:** `test_check_for_cas_messages` passes again across the power-loss scenarios (CrewAlertIds 53/61
  present), with the rest of each build still green.
- **Class:** REAL TEST FAILURE (critical), systemic across a scenario family → **Ronaldinho + Buffon**.
  Tracked as a FAILURE MODE (FM), NOT a Kata — standing rule 2026-10-12 forbids Kata for real-test RESULTS;
  this is a result-class break, so playbook-recognized + FM-tracked only, no ticket.
- **Recurred 2026-11-16 06:00 — now CROSS-LAB onto CRITL (in the PN-FMET sweep).** critl build 37915776
  (13:32→13:49 UTC, 1 fail / 19 passed / 41 ignored), test variant
  `test_verify_crew_alert_system_messages_for_loss_of_bcdm_3` — same systemic crew-alert CAS-verify family
  (crew-alert messages not raised post power-loss fault), here on the `loss_of_bcdm_3` Powered-Network
  scenario during critl's overnight FMET sweep. First tb line = the generic `pytest_bdd/scenario.py:174
  scenario_wrapper _execute_scenario` wrapper (snapshot truncates the underlying VerifyCmessage assert).
  Lab launched (19 passed) → REAL TEST, not a setup-abort. Confirms the crew-alert-absent break is a
  shared FCS/CAS family across labs (scitl2-origin → critl), not a per-lab defect. Same owner (R+B), same
  no-Kata result-class rule; one data point, not yet a sustained critl cluster.

### Build-tag system-metadata rows disagree on the USID → lab_configuration dies before any test (SchemaUsidResolutionError) (NEW 2026-11-05, scitl2)
- **Symptom:** every build for the lab fails at the `lab_configuration` step, `passed:0`, before any
  scenario runs — a whole-lab setup-abort outbreak (nightly + FSCI + continuous SaaS all identical).
  Traceback: `joby_maestro/core/itl_manager.py:275 _run_test` → `itl_launcher/core/lab_manager.py:609
  configure_lab` → `lab_manager.py:353 resolve_schema` → `itl_launcher/core/schema_usid.py:118
  resolve_schema_usid` → `schema_usid.py:287 _from_system_metadata` raises
  `itl_launcher.core.exceptions.SchemaUsidResolutionError: System metadata rows for build tag '<tag>'
  disagree on the USID: ['<usid-a>', '<usid-b>']`. First confirmed scitl2, 2026-11-05 02:00: build tag
  `s4tc-v3.13`, two conflicting USIDs `61d1c05a880b3438` vs `76e653bebbf2a52c`; builds 37706224 (FSCI, all
  5 runs), 37705607/37705613/37705617/37705618 (SaaS), 37658298/37658317 (FlightSensors nightly) — 13 fails
  passed:0, SUSTAINED from ~23:00 PT 11/04 onward. scitl2 had been LAUNCHING FINE through the 21:30 11/04
  plan, so the lab was reloaded/re-provisioned to `s4tc-v3.13` between 21:30 and the 22:00 window.
- **Root cause:** during lab config the launcher resolves the schema USID for the loaded build tag by
  reading system-metadata rows; for `s4tc-v3.13` the metadata store holds TWO rows with DIFFERENT USIDs, so
  resolution is ambiguous and the launcher refuses to guess (raises). The launcher behavior is arguably
  correct (fail-closed on ambiguous provisioning data) — the fault is the **duplicate/conflicting metadata
  rows for one build tag**, a provisioning/schema-metadata data-integrity problem, NOT a test defect. DISTINCT
  from s492 (`ReflashError`, lru_reflash.py:248 — VSC schema reflash) and from the v5
  `UnknownFlightSoftwareVersionError` (lab_manager.py:178 — unknown version). Match on `SchemaUsidResolution
  Error` at `schema_usid.py:287` + "disagree on the USID".
- **Fix:** investigate why `s4tc-v3.13` has two metadata rows with different USIDs — either (a) a stale/
  duplicate row from a prior provisioning left behind by the reload → **Gattuso** re-provisions / cleans the
  duplicate metadata row (lab-software-load / provisioning state, same lane as s492/4pwp); or (b) the
  provisioning pipeline itself is writing duplicate USID rows for a tag → a **tooling/CI data bug** →
  Ronaldinho (+ Rashad's call). Confirm which before remediating.
- **Verify:** the next build's `lab_configuration` completes `resolve_schema` without raising and the suite
  runs with nonzero `passed`.
- **Class:** SETUP-ABORT (lab_configuration), root = ambiguous provisioning metadata → **Gattuso** to
  investigate/clean the lab's metadata state; escalate to Ronaldinho IF confirmed a provisioning-pipeline
  bug. **No Kata this cycle** (SETUP-ABORT result, standing rule 2026-10-12; FM-tracked + this entry). IF
  next cycle confirms it is a recurring provisioning-TOOLING data bug (not a one-time bad reload), it then
  qualifies for ONE deliberate lab-team Kata as a tooling bug — NEED the infra-vs-reload disambiguation first.
- **RECOVERED 2026-11-06 ~06:00 UTC (≈22:00 PT 11/05).** After ~2 days whole-lab dark (sustained from ~23:00
  PT 11/04 through the 11/05 06:00 cycle), scitl2/itl-sim03 began launching real tests again overnight: builds
  from 06:00 UTC 11/06 onward are SUCCESS with big pass counts (93, 203, 206, 365 passed) running the queued
  flight-sensor nightly (static-pressure/ADM/magnetometer scenarios). Residual at 02:00 PT 11/06 = minor: one
  single-run `lab_configuration` blip on build 37725984 run_001 (other runs passed:190) + a `test_setup__input_
  commands___throttle` scaffolding fail — NOT the whole-lab abort. So FM-403 cleared around the 22:00 window.
  Whether Gattuso re-provisioned/cleaned the duplicate-USID metadata or a new build-tag reload resolved it is
  UNCONFIRMED — worth asking so we record the actual remediation (points at infra-reload vs provisioning-tooling
  per the Fix split above). This CLOSES the 02:00/06:00/08:06 Gattuso NEED. Treat a reappearance on a new tag as
  evidence for the provisioning-tooling-bug branch (b).

### s4sysv-rollup.json last_night is one cycle behind at 08:00 report time → "last night" shows night-before-last (CI-CONFIG, Maldini)
- **Symptom:** at the 08:00 nightly-report cycle, `s4sysv-rollup.json` `last_night` (and anything that leads on it, incl. `nightly-report.json.summary`) reports the night BEFORE last. The fresh two-mode `labs[]` block and live TeamCity show a different, redder/greener reality for the night that just ended. First caught 2026-11-09 08:05: rollup `updated` 2026-11-08 15:00, `newest_ts` 2026-11-08T22:59Z, `last_night` window = 11/07T08:00→11/08T08:00 PT, while `labs[]` + the 06:00 live snapshot covered 11/08→11/09 (CRITL 77 builds / 44 fail vs the rollup night's 72 builds / 28 fail — materially different).
- **Root cause (suspected):** the rollup regenerates ~15:00 daily, covering the most-recently-COMPLETED 8am→8am night. The 11/08→11/09 night isn't complete until 11/09 08:00 and the rollup won't refresh until ~11/09 15:00, so at 08:00 report time the rollup is always ~a cycle stale. Structural timing, not a crash.
- **Fix (recommend, not yet applied):** regenerate the rollup inside the 08:00 gather (so `last_night` advances to the just-ended night before the report reads it), OR have the nightly report lead its headline on the fresh `labs[]` window and use the rollup only for trailing/subsystem context. Confirm with Rashad whether the current lag is intended before changing the gather.
- **Verify:** at an 08:00 cycle, `rollup.last_night.window.end` == the just-ended 08:00 boundary, and the rollup per-lab counts match `labs[]` for that night.
- **Class:** CI-CONFIG / reporting-tool accuracy → **Maldini's lane**, recommend. No Kata yet (plausibly intended design — pending Rashad's intent confirmation; same posture as the sandbox-namespace gatherer entry above). Workaround in the meantime: lead the narrative on `labs[]` + live testOccurrences and date the rollup-derived context explicitly.

### Long-stranded SaaS queue drains into "failed to load build settings from VCS" when the agent returns (CI-CONFIG, Maldini)
- **Symptom:** after an agent has been down/unregistered for many days and its queue stranded, the agent reconnects and the old queued builds are finally claimed — but they immediately FAIL with `Unable to collect changes; failed to load build settings from VCS (new)` (no tests run, instant fail). Shows as a burst of FAILURE on that lab right after the agent comes back. First confirmed scitl1/itl-sim05, 2026-11-10 02:00: builds 37570371/372/373 (SaaS SCITL1 BDD, IDs from the ~10/29 strand) all failed this way when itl-sim05 reconnected after ~12 days (the chronic 5r2c strand).
- **Root cause:** the stranded builds carry a VCS ref (branch/commit) captured ~12 days earlier; by the time they run, that ref has moved/been pruned, so TeamCity can't load the build settings from the VCS root and aborts before execution. It is NOT a broken VCS root — fresh builds on the same lab load fine (confirmed: Provision SCITL 1 nightly baseline 37803368 SUCCEEDED the same cycle). It is stale-queue-drain fallout, specific to the long-stranded configs.
- **Fix:** purge/cancel the stale stranded builds so the drain stops producing red (don't let them run against dead refs). Recommend via NEED — do not cancel builds (READ-ONLY on TeamCity). Distinct from a real VCS-root outage (which would also fail fresh/provision builds).
- **Verify:** after purge, the lab's new scheduled/continuous builds load settings and run normally; no more `failed to load build settings from VCS` on that lab.
- **Class:** CI-CONFIG → **Maldini's lane**, recommend only. Facet of the 5r2c strand (the drain only happens because of the long strand) — commented on lab-team#5r2c rather than a new ticket.

### VeriStand host HTTP read-timeout during HVDC prime → FailedToSetHVDCVoltageException at lab_configuration (NEW 2026-11-12, scitl2)
- **Symptom:** build dies at `lab_configuration`, `passed:0` on THAT run (often a single
  run inside an otherwise-passing build → shows as "1 fail / passed N", counts as noise).
  Traceback ends: `itl_launcher/core/lab_manager.py:939 _prime_power_supplies` →
  `lab_manager.py:1180 set_hvdc` → `itl_launcher/hardware_managers/veristand.py:187 set_hvdc`
  raising `itl_launcher.core.exceptions.FailedToSetHVDCVoltageException: Failed to set HVDC
  voltage <V> volts to <veristand-host>:8080: HTTPConnectionPool(host='<ip>', port=8080):
  Read timed out. (read timeout=10.0)` (underlying `urllib3.exceptions.ReadTimeoutError` /
  `requests.exceptions.ReadTimeout`). First seen scitl2 2026-11-12 02:00, build 37848590
  run_006, VeriStand host 10.1.187.96:8080, single run (215 passed others).
- **Root cause (suspected):** during lab power-prime the launcher POSTs the HVDC set-voltage
  to the lab's VeriStand REST host (`:8080`) and the request exceeds the 10s read timeout —
  the VeriStand host/service is slow/unresponsive/overloaded at that moment. A VeriStand-host
  comms/health issue. **DISTINCT from pt2m** (`verify_battery_voltages` → "after 5 retries,
  pack N at 0.0V" = physical pack fault) — same exception CLASS, different path (set_hvdc
  comms vs voltage-verify) and different root (host read-timeout, not a stuck pack). Also
  distinct from FM-180 (VeriStand `Deployed=false` / "Deploy via ITL Launch").
- **Fix:** check health/responsiveness of the lab's VeriStand host REST at `<ip>:8080`
  (service up? host loaded? network latency?) — **Gattuso's lane**. Single-run/transient so
  far → likely a momentary host hiccup; escalate only if it becomes a sustained cluster.
- **Verify:** the next build's `lab_configuration` completes `_prime_power_supplies`/`set_hvdc`
  without the read-timeout.
- **Class:** INFRA_SETUP → SETUP-ABORT → **Gattuso**. No Kata (SETUP-ABORT result, standing
  rule 2026-10-12; Kata MCP also down this cycle). Match on **FailedToSetHVDCVoltageException
  + HTTPConnectionPool Read timed out to a VeriStand :8080 host at _prime_power_supplies/
  set_hvdc**, not the specific IP.

### Claw fly-mode safety-interlock cluster → cmessage-verify + aircraft never reaches cued mode (REAL TEST, sustained) (critl)
- **Symptom:** a REAL launched SaaS/continuous build (lab up, nonzero passed) fails a CLUSTER
  of Claw fly-mode-entry safety-interlock tests together: `test_attempt_to_enter_fly_mode_
  with_no_failures`, `test_attempt_to_enter_fly_mode_with_epu_1_failure`, `..._with_aileron_
  failures`, `test_reset_epu_1_failure`, plus the paired state checks `test_verify_mac_state_
  when_aircraft_is_in_fly_mode[15-1/16-1]`, `..._when_epu_1_fails[...]`, `..._when_aileron_1_
  and_2_fail[...]`. Scenario `s4sysv_1724_claw_fly_mode_safety_interlocks` (Claw). NOT a
  setup-abort (lab launched; builds show 11-204 passed). First confirmed critl/critl-sim01,
  2026-11-12 evening → 2026-11-13 02:00 PT: SUSTAINED across ~6 SaaS builds 02:48->09:32 UTC
  (37888033/37886841/37887197/37886505/37882xxx + latest 37890053), 8-12 fails each, the
  sole passing build being the separate FSCI CBIT nightly.
- **Traceback (two mechanisms, appear together):**
  (1) cmessage-verify: `sim_automation/interface/data_verification/cmessages.py:243 in
      verify_cmessage` (lead test `test_attempt_to_enter_fly_mode_with_no_failures`).
  (2) aircraft never reaches commanded mode: `sim_automation/controllers/flight_computer.py:348
      in wait_for_cued_aircraft_mode` (the EPU/aileron-failure enter-fly-mode tests) — DISTINCT
      line/function from the FSCI `wait_for_aircraft_mode:317` entry above.
- **Root cause (UNCONFIRMED):** after injecting an EPU/aileron failure the Claw safety
  interlock either should gate fly-mode entry (and the verify is stale) or the aircraft fails
  to reach the cued fly mode + the expected cmessage never verifies → every interlock check
  cascades. Same cmessage-verify / recovery-verification THEME as FM-037 family (lines ~971-996)
  but now a Claw fly-mode-ENTRY safety-interlock variant, escalated to a sustained overnight
  outbreak (Claw was the recovered subsystem in the 11/10 report — this is a Claw regression).
- **Class:** REAL TEST FAILURE (lab launched) → **Ronaldinho + Buffon**. No Kata (automation
  RESULT, standing rule 2026-10-12); tracked here + as a failure MODE. Match on the Claw
  enter-fly-mode / verify-mac-state cluster + `wait_for_cued_aircraft_mode` / `cmessages.py
  verify_cmessage`, scenario s4sysv_1724. WATCH whether it clears next cycle or holds.

### AircraftModeFailedToSet (eFly) at test_setup → single-run setup-abort (NEW 2026-11-14, Maldini)
- **Symptom:** build dies at `test_setup`, `passed:0` (+ ignored:N for the skipped
  remainder), before any scenario step. Traceback ends:
  `sim_automation.exceptions.InterfaceExceptions.AircraftModeFailedToSet: Failed to
  set aircraft mode eFly. Current aircraft mode: {0: 'ePr...'}`. First seen scitl2
  2026-11-14 06:00, build 37902318 run_001, scenario
  `s4sysv_8660_erroneous_static_pressure_freeze_vsc3_120_knots`. SINGLE-RUN BLIP —
  the same scenario's other runs/builds launched fine around it.
- **Root cause (suspected):** during lab prep `test_setup` commands the aircraft into
  eFly mode and it doesn't take (stays in a prior mode, e.g. eProbation/eGround) → setup
  aborts before the scenario runs. Reads as a lab/FCS-mode-state readiness issue (lab not
  accepting fly mode at prep), not a scenario defect. Same fly-mode-ENTRY theme as the
  CLAW fly-mode cluster on critl (s4sysv_1724), but at setup, not in-scenario.
- **Fix:** not yet reproduced enough to confirm a remediation. If it recurs, lab/mode-state
  check (will the lab/FCS accept eFly at prep?) — Gattuso's lane. If it proves a mode-logic
  defect rather than lab state, route R+B.
- **Verify:** next build's `test_setup` sets eFly without raising; scenario proceeds.
- **Class:** SETUP-ABORT (`test_setup`, passed:0) → **Gattuso** (watch — single blip so far).
  No Kata (SETUP-ABORT result, standing rule 2026-10-12); FM-tracked + this entry. Match on
  `AircraftModeFailedToSet` / "Failed to set aircraft mode eFly" at `test_setup`, any scenario.

### LRU reflash LoadOperationError "Load job failed: getting build info" → lab_configuration setup-abort (FM-122 family, NEW shape 2026-11-18)
- **Symptom:** build dies at `lab_configuration`, `passed:0`, before any test; ALL runs identical.
  Traceback: `joby_maestro/core/itl_manager.py:273 _run_test` → `itl_launcher/core/lab_manager.py:698
  configure_lab` → `reflash_misconfigured_lrus` (lab_manager.py:742) → `lru_reflash.py:333
  _run_load_with_one_retry` → `:384 _run_load_op` raises
  `itl_launcher.core.lru_reflash.LoadOperationError: Load job failed: An error occurred while getting
  build info`. First confirmed scitl2 2026-11-18 02:00, build 37986327 (scenario
  `full_system_ci.no_reposition.mini_itl`), all 5 runs — a SUSTAINED cluster: 3 consecutive scitl2
  FAILURE builds all passed:0 from ~06:00 UTC (23:00 PT 11-17) onward, after the 11-17 builds had
  launched fine (109/67 passed). So scitl2 flipped into this outbreak ~23:00 PT 11-17.
- **Root cause (suspected):** during lab config the launcher reflashes misconfigured LRUs; the LOAD
  JOB itself fails after retry because build-info retrieval failed ("error occurred while getting
  build info") — points at the LRU load/reflash SERVER or the build-info/artifact source being
  unavailable, NOT a VSC schema mismatch. DISTINCT from FM-090/s492 (`ReflashError: VSC schema still
  mismatched` at `_verify_and_reflash_vehicle_sensor_computers`) — different exception
  (LoadOperationError vs ReflashError), different method (`_run_load_op` vs verify/reflash), different
  message (load-job-failed-getting-build-info vs schema-mismatch). Same "load job failed" family as
  the older **FM-122** (INFRA_SETUP, "vsc emulator load failed after retry: load job failed", last
  seen 2026-09-10) — treat as FM-122 resurfacing / sub-variant.
- **Fix:** check health/reachability of the LRU reflash load service + the build-info/artifact source
  on scitl2's config path (load server up? can it fetch build info? artifact store reachable?) —
  **Gattuso's lane** (lab-software-load/LRU infra, explicitly NOT Maldini's teamcity-agent grant).
- **Verify:** next scitl2 build's `lab_configuration` completes `reflash_misconfigured_lrus` without
  the LoadOperationError; lab launches with nonzero passed.
- **Class:** INFRA_SETUP → SETUP-ABORT → **Gattuso**. No Kata (SETUP-ABORT result, standing rule
  2026-10-12); FM-122 + this entry. Match on **LoadOperationError / `_run_load_op` / "Load job
  failed ... getting build info"** at `lab_configuration`, any scenario/lab.
  **SUSTAINED through 2026-11-18 08:05 (nightly report), now FM-440:** the outbreak that began
  ~23:00 PT 11-17 held the WHOLE 11/17→11/18 overnight — scitl2 launched ZERO feature runs (nightly
  37960498 3-run + 37986327 5-run + continuous SaaS 37976278/37988199 all passed:0; 37960317 exec-
  canceled). The 08:00 testOccurrences pull shows the same inner cause re-raised on the FlightComputer
  LOAD path specifically: `lru_reflash.py:189 _reflash_flight_computers → :335 _run_load_with_one_retry`
  → `ReflashError: FlightComputer load failed after retry: Load job failed: An error occurred while
  getting build info` (inner `LoadOperationError`/`_run_load_op` unchanged). So the re-raise wrapper is
  `ReflashError` (FC-load) over the FM-122 `LoadOperationError` core — same signature family, FC is the
  specific LRU. Catalogued as **FM-440** (10 occ, scitl2). Still → Gattuso; still no Kata.

### LabShutdownError "verify voltage dropped to safe range: HVDC voltages did not reach 0-24.0V within 10 sec" → lab_configuration setup-abort (NEW 2026-11-21, scitl2, Maldini)
- **Symptom:** build passed:0, every run fails at `lab_configuration` (itl_manager `_run_test` → configure_lab) with `itl_launcher.core.exceptions.LabShutdownError: Lab shutdown completed with errors (all steps attempted): verify voltage dropped to safe range: HVDC voltages did not reach range 0-24.0V within 10.0 sec`. First seen scitl2 builds 38077996 (s4sysv_6273) and 38077997 (s4sysv_6259), 03:00–03:11 PT 11-21, 3 runs each.
- **Distinct from** the HVDC *ramp-up* `FailedToSetHVDCVoltageException` (alarm voltage 24–27 V not reached): this is the *discharge* leg (HVDC failed to fall below 24 V within 10 s on shutdown). Same lab/HVDC subsystem, opposite direction; arrived 2 hours after the pack-4-at-0V ramp-up abort (38077523, 01:00 PT) and after two 189-pass runs.
- **Suspected cause (inference):** HVDC supply/bleed or contactor slow to discharge, or voltage readback stuck high after the previous run — physical lab state.
- **Fix:** Gattuso to inspect scitl2 HVDC supplies/discharge (check the same channel behind the pack-4 0V reading) and confirm lab is in safe/discharged state.
- **Verify:** next scitl2 `lab_configuration` completes shutdown verify and launches with nonzero passed.
- **Class:** SETUP-ABORT → Gattuso. Kata: lab-team infra ticket only if it recurs as a pattern (standing no-Kata-per-build rule 2026-10-12); the HVDC flap is raised once in state/teamcity.md NEED.

### VeriStand "Deployed='false'" → lab_configuration setup-abort (VeristandNotDeployedException) (NEW 2026-11-22, scitl1, Maldini)
- **Symptom:** FSCI-BDD / FSCI-Wingborne builds 38085347, 38085348 (22:02/22:05 PST 11-21): all runs fail at lab_configuration, passed:0 — `itl_launcher.core.exceptions.VeristandNotDeployedException: VeriStand reports Deployed='false' on 10.1.186.96. Deploy via ITL Launch on the VeriStand PC, then retry.`
- **Root cause:** the VeriStand project is not deployed on the SCITL1 VeriStand PC (lab/host state, e.g. after provision/restart) — the launcher refuses to configure.
- **Fix:** Gattuso redeploys via ITL Launch on the VeriStand PC, then retry. **Class:** SETUP-ABORT → Gattuso. Lab-power poller `deployed` flag is the quick check.

### Provision candidate "Nothing flashed: the sim-lab-launcher still runs 's4tc-v5-b0xx'" (NEW 2026-11-22, scitl1, Maldini)
- **Symptom:** `Provision SCITL 1 nightly candidate` FAILS (38085334, 22:00 PST) with statusText "Nothing flashed: the sim-lab-launcher still runs '<build>', flashed by '<other Provision job>' …" — replaces the old 4-night "Exit code 1 at Maestro step".
- **Root cause:** a different Provision job (sandbox/user chain) already flashed the launcher; the nightly candidate sees nothing new to flash and fails by design. Sandbox rerun then Provisioned SUCCESS (22:01/22:02).
- **Fix:** none on the lab; check whether the failure is by-design noise vs a missing skip-if-current. **Class:** CI-CONFIG (provision-chain), not SETUP-ABORT.

### StepDefinitionNotFoundError "Testing Environment for VSC/VNC is initialized" → test_setup dies, passed:0 (NEW 2026-11-22, critl, Maldini)
- **Symptom:** the four FlightSensors scenarios s4sysv 4389 (VNC), 4570 / 4763 / 6952 (VSC) — builds 38078052/50/58/57 — each fail only `test_setup` with `pytest_bdd.exceptions.StepDefinitionNotFoundError: Step definition is not found: Given "Testing Environment for VSC|VNC is initialized"` (feature path under /opt/teamcity_agent/work/…), 14–84 ignored. Lab launched fine.
- **Root cause (inferred):** feature file / step-definition version skew in the checked-out test repo on critl-sim01 (steps module missing or renamed). Not lab state.
- **Fix:** Ronaldinho/Buffon restore the step def or pin the feature to a matching repo rev. **Class:** REAL TEST FAILURE (harness) → Ronaldinho+Buffon. These are hardware-emulation / no-verify scenarios — noise for the critical rate.

### Scheduled nightly queued with ZERO compatible agents although the lab agent is up (CI-CONFIG, NEW 2026-11-22, scitl1+scitl2, Maldini)
- **Symptom:** `Joby_JobyReleaseS4tcV3_full_system_ci_bdd_scitl_1_nightly` (38086181) and `…scitl_2_nightly` (38086180), queued by schedule at 02:00 PST, sit "There are no idle compatible agents" for hours while itl-sim05 (scitl1) is connected+enabled+idle. `GET /app/rest/buildQueue/id:<id>?fields=compatibleAgents(count)` → count 0.
- **Root cause (inferred):** the build config's agent requirements match no agent (parameter/requirement drift on the JobyReleaseS4tcV3 project), distinct from the agent-down/cron strand (5r2c). Not lab state.
- **Fix:** review the build config's agent requirements vs itl-sim03/05 parameters (Supervisor-gated; Maldini read-only). **Class:** CI-CONFIG. Commented on lab-team#5r2c.

#### Addendum 2026-11-23 (Maldini): PoDLRemoteError now on SCITL2, different focus-failure wording
- **Where/when:** SCITL2 itl-sim03 FSCI-BDD 38085862 (22:00 PST 11-22) and 38089798 (00:00 PST 11-23), 5x lab_configuration, passed:0. First scitl2 launch after ~30h agent-down.
- **Symptom:** `PoDLRemoteError: PoDL controller REMOTE request <id> was not confirmed: PoDL before confirmation: PoDL focus failed: No stable idle foreground within 1s: A menu, drag or mouse capture is active; Alt fallback skipped` (older critl wording: show=1 activate=0/0). Same family: PoDL panel will not take foreground so REMOTE cannot be confirmed.
- **New facts:** cross-lab (critl -> scitl2); new sub-message = a menu/drag/mouse-capture holds the foreground on the sim PC (stuck UI state). **Class:** SETUP-ABORT -> Gattuso (clear the open menu/mouse capture or restart the PoDL panel on itl-sim03); Ronaldinho if the ensure_remote() foreground check keeps tripping. No Kata (automation-result rule).

### SCITL1 "Provision with custom tag" fails at lab shutdown — "Sim Lab Launcher has not been started or is not initialized" (NEW 2026-11-23, Maldini)
- **Symptom:** `Joby_TestAutomation_ProvisionSCITL1withcustomtag` 38090171 (itl-sim05, 00:55→02:37 PST, 1h42m) FAILURE `Lab shutdown failed: Lab shutdown completed with errors (all steps attempted): stop simulations: Error when running stop_simulations: Sim Lab Launcher has not been started or is not initialized.; clean simulations: …`.
- **Root cause (inferred, not log-verified):** the provision ran its steps (3/6 at 00:55) then the end-of-run shutdown found no sim-lab-launcher running — launcher service down/never initialized on the SCITL1 sim PC after the flash step; the 1h42m runtime suggests a long wait before the failure. Distinct from "Nothing flashed" (lab already on the tag) and from the earlier Maestro "Exit code 1".
- **Fix:** Gattuso check the sim-lab-launcher service on SCITL1 (itl-sim05) and the provision step log; confirm the tag actually deployed. **Class:** SETUP-ABORT → Gattuso. Automation-result → no Kata (2026-10-12 rule).

#### Addendum 2026-11-24 (Maldini): HVDC pack-4-at-0V now on SCITL2, 20 repeats in 12 h (lab-team#pt2m)
- **Where/when:** SCITL2 itl-sim03, 11-23 16:00 → 11-24 01:53 PST; 20 S4SYSV builds (6443/6451/6452, 12990/12988/9743/9744/6331/6330/6329), all lab_configuration, passed:0.
- **Symptom:** `FailedToSetHVDCVoltageException: … 24.0-27.0V after 5 retries. Last voltages: {1: 25.0, 2: 25.0, 3: 25.0, 4: 0.0}` — identical every build (stuck pack 4, not flaky).
- **Note:** the queue keeps launching into the fault (~12 min per abort), so a persistent pack fault burns a whole nightly batch. **Class:** SETUP-ABORT → Gattuso (pt2m recipe). No Kata.

### Addendum 2026-11-25 — SCITL2 HVDC "all packs 0 V" variant of pt2m (SETUP-ABORT → Gattuso)
Symptom: `FailedToSetHVDCVoltageException … Last voltages: {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}` (earlier shape was {1-3: 25 V, 4: 0.0}); lab-power.json powered=false. Cause: whole HVDC supply output off/tripped (a prior build had launched fine). Fix: Gattuso bench check of HVDC supply/power; hold queue. Class: SETUP-ABORT. Ref lab-team#pt2m.

### SCITL2 Pilot Inceptors build: "Run Flight Script" exit 1 mid-suite, then Polarion upload `AttributeError: 'NoneType' object has no attribute 'get_text'` (NEW 2026-11-26, Maldini)
- **Symptom:** SCITL2 S4SYSV-6454 (120kt, build 38150547, 04:07→04:49 PST) FAILURE "Tests passed: 91; exit code 1 (Step: Run Flight Script with Joby Maestro); exit code 1 (Step: Upload Test Results To Polarion)". Zero failing-test rows (siblings pass 134 tests), so the flight script died partway, not an assertion. Step "Upload Test Results To Polarion" then raised `AttributeError: 'NoneType' object has no attribute 'get_text'`.
- **Root cause (inferred, not verified):** the maestro process exited non-zero mid-run (cause not in the tail of the log), leaving a truncated/incomplete results report; the Polarion uploader assumes an XML element is present and crashes. The Polarion error is a consequence, not the cause.
- **Fix/route:** Buffon/Ronaldinho check `flight_script_debug.zip` / `sim_daemon.zip` artifacts on 38150547 for why maestro exited 1 at test 91; Polarion uploader should tolerate a missing element. One occurrence, siblings 6455/6453 passed. **Class:** REAL TEST FAILURE (harness) → Ronaldinho+Buffon. No Kata (automation-result).

### NotFoundBIT "BIT <name> from test set <X> was not found in master test set" → critical/review test fails, lab fine (NEW 2026-11-26, critl, Maldini)
- **Symptom:** CRITL s4sysv_2684 (38149679, VariablePitchLocalControlSensorIntegrityIlmNominal / QuadInverterVariablePitchIlm) and s4sysv_6269 iteration 1 (38149786, LowVoltagePowerSupplyNominal / CEthernetSwitchComputerApplication PodlSwitch pos 4): `sim_automation.exceptions.BitMonitorExceptions.NotFoundBIT`. Lab launched, passed >0. 6269 iterations 1-3 then passed clean ~1h later.
- **Root cause (inferred):** test references a BIT name absent from the loaded software's master test set (test-repo vs software skew); 6269 clearing on rerun suggests a software/test-set change landed in between.
- **Fix/route:** REAL TEST FAILURE → Ronaldinho/Buffon: reconcile BIT names with the loaded software. Class: test/software, not lab.

### SCITL2 test_setup dies on Maintenance Host API — `reset_bit_latches` timeout / "ACT reset-bit-latches did not succeed … CMD_Fail" → passed 0 batch (NEW 2026-11-27, scitl2, Maldini)
- **Symptom:** 17 consecutive SCITL2 builds (38156374 21:05 PST 11-26 → 38164356 08:41) and the FSCI nightly 38162790: lab launches, then `test_setup` fails with `itl_maintenance_host_client.exceptions.MaintenanceHostApiError: Maintenance API call to http://10.1.187.202:8202/reset_bit_latches did not complete (not retried…): HTTPConn…` (timeout) or `Maintenance API error 500: {"detail":"ACT reset-bit-latches did not succeed for 192.168.144.50: CMD_Fail"}`. `passed 0`, 116-308 ignored. Intermittent (a few builds got 42-86 tests in).
- **Root cause (not verified):** maintenance host service (10.1.187.202) slow/unresponsive and/or ACT unit 192.168.144.50 rejecting the reset command. HVDC/power were fine. Cleared by ~11:22 11-27 without a known fix.
- **Fix/route:** SETUP-ABORT-class → Gattuso: check maintenance-host service + ACT 192.168.144.50; hold the SCITL2 queue if it recurs (each build burns ~35 min for no signal). Distinguish from HVDC aborts by the exception name (MaintenanceHostApiError vs FailedToSetHVDCVoltageException).

### Addendum 2026-11-27 — NotFoundBIT now surfaces as StepDefinitionNotFoundError (CRITL 6269 it1)
- 6269 it1 (38165951/52/53) fails `test_verify_loss_of_power_cbits_are_active` with `StepDefinitionNotFoundError … CBIT LowVoltagePowerSupplyNominal … PodlSwitch` — same missing BIT as 11-25; 6269 regressed after going clean. Test/software skew → Ronaldinho/Buffon.

### SCITL2 lab_configuration aborts: "Failed to set upload priority for hrr307a: HTTP 500 … api-tunnel.data-transfer:50307 Connection refused" (NEW 2026-11-28, scitl2, Maldini)
- **Symptom:** every build on itl-sim03 from 38165596 (16:05 PST 11-27) onward — 28 in a row by 02:00 11-28 — fails all 3 runs at `lab_configuration`, `passed 0`, ~22 min each: `itl_launcher/core/hrr_manager.py:427 _update_physical_recorders_priorities` → `RuntimeError: Failed to set upload priority for hrr307a: HTTP 500 from https://highres-recorder-…/api/v1/configuration/priority?hn=hrr307a&sid=hrr-0000307a - HTTPConnectionPool(host='api-tunnel.data-transfer', port=50307): … [Errno 111] Connection refused`. Power/HVDC fine; agent connected.
- **Root cause (not verified):** the physical HRR 307a data-transfer api-tunnel (port 50307) is not listening — recorder off/hung or tunnel service stopped.
- **Fix/route:** SETUP-ABORT → Gattuso: check/restart the 307a recorder tunnel service (or power-cycle the recorder). Hold the SCITL2 queue meanwhile (each queued build burns ~22 min). Match on `hrr_manager.py` / `upload priority`, not HVDC or MaintenanceHostApiError.

### ISM-health-status WaitUntilFailed cluster — erroneous IMU/GPS/ADM scenarios (REAL TEST FAILURE, NEW 2026-11-29)
- **Symptom:** `test_check_ism_health_statuses_for_all_imu_and_gps_signals[n]` / `test_primary_check_ism_health_statuses_for_all_imu_signals[n]` / `…_for_non_altitude_primary_filt…` → `WaitExceptions.WaitUntilFailedException` (health status never reaches the expected valid/failed value). CRITL 8673 (38171525 gps-CAS-25min), 6555 (38171529, 31 fails/10 new), 8672 (38171533), 8213 (38171532 → timeout 34 fails), 8674-family (38171534, 134 ignored) 11-28/29; SCITL2 6172 (38165565) same shape on ADM/AoA ISM signals.
- **Root cause (not verified):** ISM signal-health state machine not reaching the expected state after the injected erroneous-data fault — software behaviour or test timing; lab launched fine (tests ran). Cluster across 5+ scenarios in one night = shared cause, not per-scenario.
- **Fix/route:** REAL TEST FAILURE → Ronaldinho + Buffon: start from one scenario (6555 has the most fails), check ISM health-status wait vs fault-injection timing / recent flight-sensor software. Not a lab issue. No Kata (FM-tracked).
- **Addendum 2026-11-29 06:00:** cluster grew — CRITL 3047 (vnc1 60kt GPS+IMU drift, 38171542, 35 fails/1 new: 9× `check_ism_health_statuses_for_failed_signals_after_fault_injection` + 9× `…latched_ism_health_statuses…` WaitUntilFailed, 8× `check_for_fcc_cbits__secondary_signals` CannotVerifyCondition, 6× `verify_the_imu_faults_were_properly_injected` "Derivative rate of change out of expected bounds"). Fault-injection/derivative-bound + ISM-health family = VNC GPS/IMU erroneous-data scenarios (6555, 8673, 8672, 8213, 8674, 3047) + SCITL2 6172.

### CrewAlertStatusUnavailableException "No eMissionDisplayActive" in lab prep → test_setup dies, passed:0 (NEW 2026-12-01, critl, Maldini)
- **Symptom:** CRITL weekly S4SYSV-4929 (VNC static pressure common-mode, build 38171782, 08:51 PST 11-30): only `test_setup` fails, 0 passed / 29 ignored. Traceback: `itl_launcher/core/lab_prep.py run_scitl_lab_prep → reset_bit_latches_and_verify_batt_fire → _wait_for_batt_fire_clear → _active_batt_fire_alerts` raises `CrewAlertStatusUnavailableException: No eMissionDisplayActive`. Lab launched; prep could not read the mission-display crew-alert message to confirm battery-fire alerts cleared.
- **Root cause (inferred):** eMissionDisplayActive crew-alert message not published/available at prep time (MDC display feed down or late). One-off: the previous 4929 runs launched (26 pass/1 fail) and the next 37 CRITL builds launched fine.
- **Fix/route:** SETUP-ABORT-in-prep → Gattuso (watch; check the MDC / crew-alert feed only if it recurs). **Class:** SETUP-ABORT. No Kata (automation-result). Match on `_active_batt_fire_alerts`, not lab_configuration.

### "Category … not found in Node ID map for USI" ValueError mid-test (NEW 2026-12-01, critl SaaS 6250 it.2, Maldini)
- **Symptom:** CRITL1_BDD S4SYSV-6250 it. 2 (build 38186889, 15:37 PST 11-30): 27 fails — 13x `ValueError: Category 'category PodlSwitch' not found in Node ID map for USI: 61d1c05a880b3438`, 6x `Category '1'…'6'`, 5x `InvalidTestingTimeforAvroRecording: Testing time of 10.0 exceeds the AVRO record`, 1 `FileNotFoundError …PodlSwitch_1_…avro`; 113 passed. `joby_schema_rest_api/impl/base/node_id_map.py:86`.
- **Root cause (inferred):** schema node-id map missing the PodlSwitch category for that run (data-collection/schema resolution), not a product fault.
- **Resolution:** the rerun 38198805 (21:17) passed 140 tests — one-off. **Class:** REAL TEST FAILURE (harness/schema) → Ronaldinho+Buffon, watch only. No Kata.

#### Addendum 2026-12-01 — "Run Flight Script exit 1 + Polarion upload" second occurrence (SCITL2 6281)
- SCITL2 S4SYSV-6281 (build 38193096, 06:25 PST): "Tests passed: 94; exit code 1 (Step: Run Flight Script with Joby Maestro); exit code 1 (Step: Upload Test Results To Polarion)" — zero failing tests, same signature as the 11-26 entry (6454). Two occurrences on SCITL2 in 6 days → harness/maestro exit worth a look by Ronaldinho/Buffon. (Maldini)

#### Addendum 2026-12-02 — Maestro/Polarion exit-1: 3rd occurrence (SCITL2 8677)
- SCITL2 S4SYSV-8677 (38204563, 22:00 PST 12-01, 20 min): "Exit code 1 (Step: Run Flight Script with Joby Maestro); exit code 1 (Step: Upload Test Results To Polarion)", no test rows. Now 6454 (11-26), 6281 (12-01), 8677 — three on SCITL2 in 6 days → harness, Ronaldinho+Buffon. (Maldini)

#### Addendum 2026-12-03 — SCITL2 HVDC pack 3 = 0 V, intermittent per-run (not a streak)
- SCITL2 5437 run_001 (38193290, 01:52 PST) and 3672 run_002 (38193372, ~03:05 PST): lab_configuration `FailedToSetHVDCVoltageException … Alarm Voltage 24.0-27.0V after 5 retries. Last voltages: {1:25.x, 2:25.x, 3:0.0, 4:25.0}` — pack 3 specifically. Each time the next run (of the 3) launched and the build finished with 126–128 passed, so it costs one run, not the batch. Route: SETUP-ABORT → Gattuso (watch pack-3 supply; escalate only if consecutive runs abort). No Kata (automation result).

#### Addendum 2026-12-03 — CRITL 6327 setup-class KeyError + 8674 FailedAsyncTasks (Maldini)
- CRITL SaaS 6327 it.1 first run (38227797, 11:32→11:51 PST 12-02): `test_setup` fail + `KeyError: 'podl_position'` in test_verify_there_is_no_loss_of_power_on_redundant_mdc_and_controller_uplink, passed 0 / ignored 205 — launched-but-passed-0 = setup-class (one-off; later 6327 runs ran 205 tests). Watch only.
- CRITL 8674 (60 kt, 3 runs 12-02): `test_verify_the_imu_faults_were_reverted[…]` / `…gps_faults_were_reverted[…]` → `bdd_scripted_flight.core.exceptions.FailedAsyncTasks: Expected at least 1 successful tasks, but only got 0` + `test_verify_latching_after_fault_is_removed[4..15]`; critical count 6→13→21. Class: REAL TEST FAILURE (regression) → Ronaldinho+Buffon. No Kata.

#### Addendum 2026-12-04 — Maestro exit-1 root signature: `itl_manager.py:206 Exit codes: [0, 0, -11]` (SCITL2 8650, 3039)
- **Symptom:** "Tests passed: 94/151; exit code 1 (Step: Run Flight Script with Joby Maestro); exit code 1 (Upload Test Results To Polarion)" with NO failing test rows (8650 38193485 21:57 PST 12-03; 3039 38193528 00:20 12-04).
- **Evidence (build log):** after the last test, `[Step 3/7] ERROR itl_manager.py:206 Exit codes: [0, 0, -11]` then Traceback → one of three processes exits -11 (SIGSEGV); Polarion upload (Step 7/7) then fails on the missing results. A BIT-failure burst (eTestReportingFailure) appears earlier in run_001 but earlier builds (8677) died during it — here the tests finished.
- **Root cause (unverified):** crash of the Maestro/ITL helper process at teardown; not a lab-state fault. 6 hits on SCITL2 since 11-26 (6454, 6281, 8677, 8656, 8650, 3039), 3 in the last 24 h. **Class:** REAL TEST FAILURE (harness/tooling) → Ronaldinho+Buffon. Check other earlier cases' logs for the same -11. No Kata (automation-result rule); ONE tooling ticket recommended via Supervisor.

#### Addendum 2026-12-04 — `SystemAssertedException: Sim components asserted!` in test_setup (NEW, SCITL2 2898 run_002)
- **Symptom:** 2898 Erroneous Dynamic Pressure - Drift (38193774, 04:10 PST 12-04) run_002 (VSC2 60 kt): `test_setup` → `sim_automation.exceptions.InterfaceExceptions.SystemAssertedException: Sim components asserted! Check assert logs for more details.` raised at `interface::connect` (base.py:1508); remaining scenarios skipped, 43 ignored. run_001 collected "0 assert log files".
- **Root cause (unverified):** a sim component asserted before the run connected; assert logs not read. **Class:** setup flake inside a launched build → Gattuso (which component) / Ronaldinho+Buffon if it recurs. 1 hit; no Kata.
- **Same build, separate cause:** 3 critical `test_check_for_cbits[1..3]` → `CannotVerifyCondition: VehicleSensorCalibratedAirspeedChannel1FaultIsolationNominal not met` = same condition as 8655 (12-03) → cross-scenario REAL TEST FAILURE (dynamic-pressure family).

#### Addendum 2026-12-05 — Agent unregistered + queue stranded because the cron START is commented (CI-CONFIG, SCITL1/SCITL2, Maldini)
Symptom: scitl nightly queue (33 on scitl2) with 0 running for hours, agent `connected=false` / "Agent has unregistered", last build canceled "Build agent shutdown" at 08:30. Root cause (read-only `sudo -n crontab -u root -l` over ssh): `0 22 * * * …start teamcity-agent.service` (and the 08:30 stop) are `#`-commented, so nothing restarts the agent after the 08:30 stop. Fix: Supervisor-gated re-enable of the start line (toggle_nightly_agent.sh) or a scoped one-shot `systemctl start`. Class: CI-CONFIG. Kata lab-team#5r2c.

#### Addendum 2026-12-06 — SCITL1 Provision chain: `vft_version_check` tag mismatch + `hrr_update` data-relay rollout timeout (NEW, Maldini)
- **Symptom:** ProvisionSCITL1 nightly candidate 38312717 (22:00→23:38 PST 12-05) and baseline 38312720: "Exit code 1 (Step: Run Flight Script with Joby Maestro)", no S4SYSV test run. Log: `[FAIL] vft_version_check - software_update.vft_bridge_tag vft-6.1.3 does not match the currently running VFT server version 6.2.1`; `[FAIL] hrr:192.168.145.160 - kubectl -n joby-data-relay rollout status Deployment/data-relay` (~14 min, then failed; .144.160/.162 updated OK); `[FAIL] hrr_update - HRR update failed on: 192.168.145.160`. Baseline also: ESC `Green3` data load failed (esc_scitl_alpha10_6).
- **Root cause (unverified):** pinned VFT bridge tag is older than the server version on itl-sim05's lab; one HRR's data-relay deployment never became ready. Lab launch and shutdown were clean (HVDC 650 V ok, "Lab shutdown finished, 0 step failure(s)").
- **Class:** provisioning / CI-config (not lab_configuration, not a test failure) → Gattuso (HRR pod, VFT tag) + Ronaldinho (tag pin). One lab-team ticket recommended, not per-build.

#### Addendum 2026-12-06 — `AircraftModeFailedToCue: Failed to cue aircraft mode eFly … {eNone ×3}` (NEW, CRITL 12413, Maldini)
- **Symptom:** CRITL S4SYSV-12413 CLAW Sensor and Actuator Availability in FLY (38306266, 05:42 PST 12-06): `test_transition_state_to_efly` → `AircraftModeFailedToCue … Current cued aircraft mode: {2: 'eNone', 0: 'eNone', 1: 'eNone'}`, then `test_get_to_a_100_knots` and the propulsion-enable / EPU / CSE position checks fail (9 fails, 22 passed).
- **Root cause (unverified):** the three FCCs never left eNone, so everything after is a consequence. Sibling of the known `AircraftModeFailedToSet` eFly/ePreFly startup flake (cue vs set). **Class:** setup/startup flake inside a launched build → Gattuso (FCC mode cue) / Ronaldinho+Buffon if it repeats. Watch only; no Kata.

#### Addendum 2026-12-08 — Spread/variants of known signatures (Maldini)
- **PoDLRemoteError "PoDL panel is not foreground" now on SCITL1 (3rd lab; see entry at ~line 761):** 20 SaaS BDD builds 19:32–20:01 PST 12-07 + Provision candidate 38342347 died in ~7 s at bring-up (`class='XamlExplorerHostIslandWindow'`, show=1 activate=0/0), passed 0. Class: SETUP-ABORT → Gattuso (PoDL host UI). Also hits the Provision chain after the `vft_version_check` fail.
- **HRR upload-priority 500 variant:** SCITL2 FSCI-BDD 38343355 00:00 PST, hrr306a, `ConnectionResetError(104)` (earlier hrr307a was Connection refused). All 5 runs `lab_configuration`, passed 0. Class: SETUP-ABORT → Gattuso.

#### Addendum 2026-12-09 — Maintenance host "refusing to reset a disconnected node" at test_setup (NEW sub-signature, SCITL1, Maldini)
- **Symptom:** SCITL1 FSCI-BDD 38370797 (23:23 PST 12-08): `run_003: test_setup__scripted_flight_successfully_initialized` → `MaintenanceHostApiError: Maintenance API error 500: {"detail":"Device 192.168.145.62 is not reachable; refusing to reset a disconnected node"}`; 81 passed, 18 ignored (partial). Sibling of the reset_bit_latches Maintenance-Host entry (~line 1261) but cause is a disconnected device, not a CMD_Fail. **Class:** SETUP-ABORT/partial → Gattuso (check 192.168.145.62 power/link).
- **Recurrence:** SCITL1 Top Hat CBIT Health 38370798 (00:24 PST) again `ArubaConfigMismatchException … none of 2 known-good baseline(s)` (stale-baseline entry ~line 966). SCITL2 cron start/stop commented again 12-09 (tracked lab-team#5r2c).

#### Addendum 2026-12-10 — Spread of known signatures (Maldini)
- **NotFoundBIT now on CRITL, new BIT name:** CRITL 12949 (38400847, 00:17 PST 12-10) 12 of 13 fails `NotFoundBIT: BIT AssertLogNominal from test set CAssertLogTestSet was not found in master test set` (FCC/VNC/VSC/QI reboot checks). Same class as the 11-26 entry and SCITL1 8673/8661/2639 (12-08/09): BIT-catalogue vs loaded build, lab fine → Ronaldinho+Buffon.
- **Maintenance host "refusing to reset a disconnected node" now SCITL2:** FSCI-BDD 38401759 run_003 test_setup, Device 192.168.144.52 (earlier SCITL1 .62) → Gattuso.
- **Provision candidate "Nothing flashed" recurred (SCITL1 38401052, 23:19 PST 12-09):** launcher still on s4tc-v5-b075 from candidate #39 (11-29); baseline passed → Gattuso/Ronaldinho confirm launcher tag.

#### Addendum 2026-12-11 — Spread of known signatures (Maldini)
- **HVDC `FailedToSetHVDCVoltageException` on SCITL1, rotating channel:** 38422191 (22:02 PST) ch3 = 0.0 V, 38423842 (23:23 PST) ch1 = 0.0 V, both `lab_configuration` passed 0, 24.0–27.0 V after 5 retries; later builds ran. SETUP-ABORT → Gattuso (see ~line 1092).
- **SetTuningParameterException now on both labs:** SCITL2 8651 `test_setup` (38414779, 42 ignored) and SCITL1 4176 (38422080). → Gattuso.
- **NotFoundBIT new name:** `PropDclNominal` from `CQuadInverterControlCore` (SCITL1 2677, 38422079); same class as AssertLogNominal (CRITL 12949).
- **SCITL2 S4SYSV nightly capacity:** 25-build list at ~40 min/build vs 22:00→07:30 window → stop re-adds ~15 builds nightly (CI-CONFIG, Rashad decision).

#### Addendum 2026-12-11 06:00 — SCITL2 setup-death spread (Maldini)
- **SCITL2 maintenance host `192.168.145.62`:** 2898 (38414931) `MaintenanceHostApiError 500 … not reachable; refusing to reset a disconnected node` — .62 was SCITL1's address (12-09); SCITL2's earlier was .144.52 → check config. → Gattuso.
- **`WaitForReadyException` timeout** on `AutomaticAntennaTracker_1 / DualRadioAir_1,2 / DualRadioGround_1,2 / Environm…` at `test_setup` (SCITL2 6172 38414781; 157 passed, 78 ignored). → Gattuso.
