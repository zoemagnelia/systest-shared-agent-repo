# S4SYSV holistic per-test report — Phase-0 discovery (Maldini, Kata jqs1)

_READ-ONLY discovery, 2026-10-19. No build/store/dashboard was created or changed. All findings from read-only TeamCity REST GETs against `https://teamcity.na.joby.aero`._

## TL;DR
- **The union is a TeamCity-INTERNAL join, not a cross-source merge.** Both the production S4SYSV nightly runs AND the "Avionyx" SaaS development runs live in THIS same TeamCity server, in two different project roots. No external data source is needed.
- **Union anchor = the build property `env.FLIGHT_SCRIPT_FILE`**, present on BOTH sources, carrying the scenario key `s4sysv_<id>_iteration_<n>_<name>`.
- **Per-test name+status+duration come back cleanly** from `/app/rest/testOccurrences`; test identity is the bare pytest name after stripping the `sim-automation.run_NNN: ` prefix.
- **SPEED is NOT in the individual test name.** It is a token in the SCENARIO name (`\d+knots`), and only for a SUBSET of scenarios (flight-sensor / pilot-inceptor). This contradicts the task premise "speed is encoded in the test name/params" — see §3b. Needs a decision.

## 1. Project / build-config enumeration (read-only)
TeamCity has **25,275 projects** total; most S4SYSV matches are per-release production trees plus a large number of per-engineer **sandbox** copies (`Joby_Sandbox_*`, `Joby_JobyRelease_Sandbox_*_Dsl*`) — these must be EXCLUDED from any real report (same sandbox-false-positive trap as the nightly classifier, failure-playbook).

**A. Production S4SYSV nightly (per-scenario build configs):**
- buildTypeId pattern: `Joby_TestAutomation_IntegrationLabsNightlyTests_<LAB>_<Category>_S4SYSV_<id><name>`
  - e.g. `Joby_TestAutomation_IntegrationLabsNightlyTests_CRITL_WeeklyPoweredNetworkFmet_S4SYSV_6259_LossofpoweranddatatoaFCC`
- projectName path: `Joby / test_automation / integration labs tests / <LAB> / <FMET|RBV> / <Subsystem>`
- `<Category>` tokens seen (THIS is the subsystem encoding, see §3a): `WeeklyFlightSensors`, `WeeklyPilotInceptors`, `WeeklyPoweredNetworkFmet`, `WeeklyPoweredNetworkRbv`, `WeeklyClawRbv`, `WeeklyFlightSensorsRbv`; SCITL2 variants use `Scitl2FlightSensors`, `Scitl2PilotInceptors`, `Scitl2PoweredNetworkFmet/Rbv`.
- One build config == one S4SYSV scenario. Build counts per config are tiny (sampled build had `number=4`) because each scenario runs on a weekly/nightly rotation, not every night.

**B. "Avionyx" SaaS development runs (THIS TeamCity):**
- Project: `Joby_Joby_TestAutomationProduction` (projectName `Joby / Joby / test_automation: production`).
- **No build config is named "Avionyx"** (name-locator returned empty). The SaaS dev runs are the `SimulatorAsAService_*_BDD` configs. Per-lab configs that matter for the union:
  - `Joby_Joby_SimulatorAsAService_SCITL1_BDD` — "Simulator As A Service - SCITL 1 - BDD"
  - `Joby_Joby_SimulatorAsAService_SCITL2_BDD` — "Simulator As A Service - SCITL 2 - BDD"
  - `Joby_Joby_SimulatorAsAService_CRITL1_BDD` — "Simulator As A Service - CRITL 1 - BDD"
  - (others not needed: CHIPS, PILSIM, SLL, HEF SLL, 2p1, Replay Capture, Scheduler)
- SaaS runs on branch `develop`, user-triggered, high volume (dozens/day). These are the rolling dev-CI runs I already report as "continuous".
- **=> SaaS and nightly are the same labs (SCITL1/SCITL2/CRITL) on the same server. The holistic report is one TeamCity query layer over two project roots, joined on the scenario key below — no second data source.**

## 2. Per-test fetch — CONFIRMED working. ~15 VERBATIM sample names
`GET /app/rest/testOccurrences?locator=build:(id:37312400),count:60&fields=testOccurrence(name,status,duration)` returns per-test name/status/duration cleanly (duration in ms). Sample (nightly critl S4SYSV-6259, build 37312400, 74 tests):
```
sim-automation.run_001: test_setup
sim-automation.run_001: test_take_off_and_test_flight_condition
sim-automation.run_001: test_set_and_verify_airspeed
sim-automation.run_001: test_verify_initial_power_status_between_fcc_1_and_each_network[1]
sim-automation.run_001: test_verify_initial_power_status_between_fcc_1_and_each_network[5]
sim-automation.run_001: test_check_initial_txrx_rates[1]
sim-automation.run_001: test_check_initial_txrx_rates[5]
sim-automation.run_001: test_check_initial_sqi_conditions[1]
sim-automation.run_001: test_check_initial_sqi_conditions[5]
sim-automation.run_001: test_verify_initial_communication_status_between_fcc_1_and_each_network[1-eFlightCriticalNetworkBlue]
sim-automation.run_001: test_verify_initial_communication_status_between_fcc_1_and_each_network[5-eFlightCriticalNetworkGreen]
sim-automation.run_001: test_setup__record_sqi_and_txrx_of_redundant_esc
sim-automation.run_001: test_setup__start_recording_for_transient_limits
sim-automation.run_001: test_setup__inject_a_loss_of_power_and_data_to_fcc_1
sim-automation.run_001: test_check_for_cas_messages
```
SaaS build 37309241 (scitl2) shares the SAME vocabulary verbatim: `test_setup`, `test_set_and_verify_airspeed`, `test_check_initial_sqi_conditions[1]`, `test_check_initial_txrx_rates[1]`, `test_setup__start_recording_for_transient_limits`, etc. **=> test IDs overlap across the two sources; the union is real.**

- `status` ∈ SUCCESS / FAILURE / (IGNORED via `status:` dimension); `duration` present.
- Multi-run builds prefix `run_001`..`run_005` (property `env.NUM_RUNS`); each run is a separate sample of the same test → aggregate per (scenario, test) for pass-rate.

## 3. Proposed encodings & union key

### 3a. SUBSYSTEM — derivable, two ways
- **Nightly:** directly from the buildType project category / id token: `FlightSensors`, `PilotInceptors`, `PoweredNetwork` (`Fmet`=fault-injection vs `Rbv`=requirements-based verification), `Claw`. Also redundantly in the nightly `FLIGHT_SCRIPT_FILE` path (`.../powered_network/...`, `.../ifpcs/...`).
- **SaaS:** the SaaS `FLIGHT_SCRIPT_FILE` is the BARE basename only (no path, no category) — so SaaS has no direct subsystem token. **Recommended: build a `scenario_id -> {subsystem, speed, release}` catalogue from the nightly configs (which have the clean category + full feature path), then map SaaS runs into it by scenario_id.** Fallback heuristic from scenario-name tokens: `vsc|bcdm|fcc|esc|csi|quadphy|podl|inverter`→PoweredNetwork; `rhi|lhi|inceptor|isp`→PilotInceptors; `angle_of_attack|static_pressure|dynamic_pressure|magnetometer|gps|imu|adm|sideslip`→FlightSensors.

### 3b. SPEED — correction to the premise
- Speed is **NOT** in the pytest test name and **NOT** a per-test param in the samples (`test_set_and_verify_airspeed` had no `[speed]`). It is a token in the **scenario name** (the `FLIGHT_SCRIPT_FILE` / nightly buildType name), e.g. `S4SYSV-11809 60knots_vsc1_realistic_erroneous_adm_input_noise`, `..._120_knots`, `0knots_...`, `35knots_...`, `160knots...`.
- **Draft parse regex (scenario name):** `(?P<speed>\d+)[_ ]?knots` → {0, 35, 50, 60, 120, 160} knots seen.
- **Coverage is PARTIAL:** flight-sensor / pilot-inceptor scenarios carry a knots token; many powered-network scenarios (`loss_of_power_and_data_to_a_fcc`, `loss_of_data_to_a_bcdm`, `dark_quad_inverter`, `esc_network_configuration`) have **no** speed token → speed would be `unknown/NA` for those. Speed-slicing is therefore clean for Sensors+Inceptors, N/A for a chunk of Powered Network. **This needs Rashad's confirmation — he expected speed per-test.**

### 3c. Stable union TEST-ID key (SaaS ⨝ nightly)
- **Scenario key:** normalize `env.FLIGHT_SCRIPT_FILE` on both sources → `s4sysv_(?P<id>\d+)_iteration_(?P<iter>\d+)_(?P<name>.+?)(\.feature)?$` (strip the nightly's leading path `bdd_scripted_flight/.../` and the `.feature` suffix; SaaS already bare).
  - nightly ex: `bdd_scripted_flight/feature_injections/releases/s4tc_3/ifpcs/legacy/powered_network/mini_itl/loss_of_power_and_data_to_a_fcc/s4sysv_6259_iteration_1_loss_of_power_and_data_to_a_fcc.feature`
  - SaaS ex: `s4sysv_6271_iteration_1_loss_of_data_to_a_vsc_air`
  - => scenario_id `6259` / `6271`.
- **Test key:** strip the `sim-automation.run_\d+: ` prefix from `testOccurrence.name` → bare pytest name incl. `[param]`.
- **Union row key = (lab, scenario_id, bare_test_name)**; attach speed+subsystem by scenario_id lookup; `source ∈ {nightly, saas}` as a dimension so ever-passed/pass-rate can be computed per-source and unioned. Speed-sliced pass-rate = group the union rows by the scenario's parsed speed.

## 4. Backfill depth (per-test history retention)
- **SaaS `SCITL2_BDD`:** 429 builds retained, oldest finishDate **2026-09-18**, newest 2026-10-19 → **~31 days**. `testOccurrences` STILL RESOLVE on the oldest build (36680644 returns test names+status) → per-test history is intact for the full retained window, not cleaned earlier than the builds themselves. ~31 days is the practical backfill ceiling for the high-volume SaaS source (count-based cleanup on a dozens/day config).
- **Nightly per-scenario configs:** very low build counts (sampled `number=4`) due to weekly/nightly rotation, so history is shallow in COUNT but effectively complete since the config's inception (not time-cleaned yet). Depth varies per scenario by how often it's rotated in.
- **Implication:** a holistic "ever-passed / pass-rate" is reliable for ~the last month on the SaaS side; the nightly side is sparse-but-complete per scenario. For deeper history than ~30 days, TeamCity alone is insufficient on the SaaS side → would need a persisted store (dev work, out of scope here).

## 5. Open questions / decisions needed (NEED)
- Speed premise correction (§3b): speed is scenario-level + partial, not per-test. Confirm the slice definition (unknown bucket for no-knots scenarios?).
- Confirm scope: SCITL1 + SCITL2 + CRITL1 SaaS configs only (exclude CHIPS/PILSIM/SLL/HEF/2p1/Replay)? And EXCLUDE all `Joby_Sandbox_*` copies.
- Confirm RBV vs FMET: treat as a subsystem sub-dimension (test-type) rather than separate subsystems?
- ~30-day SaaS retention ceiling: is TeamCity-only history acceptable for v1, or is the persisted store required up front?

## Appendix — exact read-only calls used
- `GET /app/rest/projects?fields=project(id,name,parentProjectId)` (enumerate; 25,275)
- `GET /app/rest/buildTypes/id:<id>?fields=id,name,projectId,projectName`
- `GET /app/rest/projects/id:Joby_Joby_TestAutomationProduction?fields=buildTypes(buildType(id,name))`
- `GET /app/rest/testOccurrences?locator=build:(id:<id>),count:N&fields=testOccurrence(name,status,duration)`
- `GET /app/rest/builds/id:<id>?fields=...,properties(property(name,value))` (found `env.FLIGHT_SCRIPT_FILE`)
- `GET /app/rest/builds?locator=buildType:(id:<id>),branch:(default:any),count:5000&fields=count,build(id,finishDate)` (retention)
- Token sourced read-only from `~/lab-team/teamcity.env`; never printed.
