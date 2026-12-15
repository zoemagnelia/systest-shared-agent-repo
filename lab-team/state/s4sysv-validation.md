# S4SYSV data-layer validation (Kata jqs1) — Buffon, 2026-10-19 ~15:30 PT
READ-ONLY. Store snapshot after the 15:06 pipeline run: 175,385 rows / 2,426 builds (== rollup total_rows/builds). No code/dashboard edited; nothing pushed. Token never printed. Scripts in scratch only.

## Verdict
A PASS · B PASS · C PASS · D PASS (2 data-quality notes) · E **FAIL** (canned queries count IGNORED; ticket ns8s -> Ronaldinho) · F PASS (2 cosmetic notes)

## A. Store vs TeamCity — PASS
Live `testOccurrences` (name,status,ignored; paged) vs store, multiset of (bare test name, status):
| build | src/lab | TC rows | store rows | match |
|---|---|---|---|---|
| 37163443 | nightly SCITL2 (has failure) | 119 (118 S / 1 F) | 119 (118 S / 1 F) | exact; F = run_003 test_verify_handling_limits__lateral |
| 37169221 | nightly CRITL (clean) | 45 S | 45 S | exact |
| 37274487 | saas CRITL (has failure) | 66 (1 F test_setup / 65 IGNORED) | same | exact |
| 37046069 | saas SCITL1 (clean) | 40 S | 40 S | exact |
- builds.flight_script == TC env.FLIGHT_SCRIPT_FILE for all 4. scenario_id 3263/6454/6272/6451 = the `s4sysv_<id>` in the script; variant_key `LAB|<feature basename>` for single-feature builds.
- 37163443 is a 3-feature SCITL2 config (0/60/120 kt) -> correctly `SCITL2|multi:3263#3:e12c600e`, multi=1, all 3 candidates recorded, feature NULL (run_001..3 == feature order is NOT applied, per design).
- IGNORED rows are stored (excluded from rates by rollup — correct; but see E).

## B. Rollup internal consistency — PASS (all recomputed from the store, 0 mismatches)
- scenario_level.totals: tests 12,236 / attempts 122,212 / passes 114,791 / ever 11,163 / never 1,073 / flaky 1,406 — all equal to independent distinct(scenario_id,test_name) recompute; ever+never==tests.
- flaky list == store set of tests with >=1 pass AND >=1 fail (1,406); never_passed list == store set with 0 passes (1,073); flaky∩never = 0 (flaky ⊂ ever-passed).
- by_source: both 8,057 + nightly_only 1,926 + saas_only 2,253 = 12,236 = total (=store intersection 8,057); ever_passed per bucket exact. Variant level: 4,760 + 9,895 + 27,243 = 41,898.
- by_subsystem (5 incl. "(unclassified)" 58 tests) and by_subsystem_facet (8): tests/attempts/passes/ever sum exactly to totals at both levels; each row ever+never==tests.
- variant_level.by_speed: 13 buckets sum to 41,898; arithmetic OK. (0kt 6,236, N/A 16,906, "mixed (multi)" 2,198.)
- by_software: 45 items / 92 lab cells: sum(breakdown.tests)==item.tests, sum(ever)==item.ever; per-lab tests <= cell tests <= sum over labs; per-lab ever <= per-lab tests <= cell; builds sum 2,397 == builds with S/F rows. (Earlier per-cell recompute of every by_lab cell also exact, see test-status.md.)
- last_night: window 2026-10-18T08:00-07:00 -> 2026-10-19T08:00-07:00 (= last completed 8am-8am PT; now is 15:2x PT on 10-19) ; totals 5,221 tests/6,456 att/5,808 P/648 F/95 builds/48 failed; by_lab CRITL, SCITL2; by_subsystem (FS 1,204; PI 2,001; PN 2,016) — all equal to a direct builds.ts-window store query. failed_builds=48 == builds with >=1 FAILURE row. (96 builds in window; 1 has only IGNORED rows -> not counted, consistent.)

## C. Coverage — PASS
- Authored: `git ls-tree -r HEAD` of test_automation@develop (02083aa), `.feature` only, `/templates/` excluded (363 template files), id = `s4sysv_(\d+)` on basename: **317 distinct** == json authored_all; scripted_flight 219 == authored_in_pipeline; HE 99; overlap SF&HE 1; path-vs-basename regex gives the same 317; case-insensitive same.
- Run set == store distinct scenario_id: 157 (none NULL); run∩authored 156 = run_all; run∩SF = 152 = run_in_pipeline; never_run 67 and the 67 ids identical; 152/219 = 69.4%. HE run 4 / 99 matches.
- run_not_authored = ['6299']: 3 SaaS develop builds on CRITL (275 rows: 96 S/31 F/148 ignored, 10-12..10-15, usid e0d3a235..) ran `s4sysv_6299_iteration_1_loss_of_data_from_an_esc`, but no 6299 file exists in develop HEAD (0 path hits). Most likely the feature was renamed/removed after 10-15 (clone is shallow, so history can't confirm). Not a store/coverage bug.

## D. USID / release — PASS (2 notes)
- 13/14 store tags resolve (`tc-buildid-37292922` = untagged pseudo-tag, expected unresolved -> USID 9a56c72c59 has no date).
- Verified vs docs.az.joby.aero/releases/<tag>/index.html: v3-b289 -> USID e0d3a235d17ecbf2, 2026-10-07, SHA 16a4627 (json equal); v3.11 / v3.11-b001 -> d164fd591f23ce3d, 2026-09-11 (equal, aliases); v3.12 -> 9bfcc81bed027628, 2026-09-21 SHA 73ddc3f (json stores it under tag v3-b284: same USID/SHA = alias).
- Note D1 (data quality, not a store bug): 7 builds tagged `s4tc-v3-b285` (saas+nightly CRITL, 09-30..10-06, e.g. 36916689, 37054237) carry USID d164fd591f23ce3d = the v3.11 USID, but docs say b285 = 9bfcc81bed027628 (2026-09-28). The launcher log itself says `build_tag=s4tc-v3-b285 ... expected_usid=d164fd591f23ce3d` and `Discovered simulation USID: d164fd...` — store == log. So either the lab sim was on v3.11 while b285 was requested, or the launcher's expected_usid map was stale. The by_software USID key is the ground truth; tag pills for these rows are misleading. Worth a Rashad look (possible mis-deployed lab software for 7 builds).
- Note D2: releases.by_usid has one tag per USID though a USID can be several tags (9bfcc = b284/b285/v3.12; released date shown = 09-21, the first). Acceptable; docs b285 page says Date 2026-09-28.

## E. Datasette — **FAIL** (ticket ns8s, owner Ronaldinho)
- PASS: :2901 up; v_results count 175,385 == results 175,385 (via Datasette JSON and direct); by_usid_subsystem_lab for 9bfcc81bed027628 (11 rows) == a direct `GROUP BY subsystem,facet,lab` over v_results.
- FAIL (semantics): the four canned queries don't filter `status IN ('SUCCESS','FAILURE')`, so 53,173 IGNORED rows (30%) count as tests/non-passes. Same USID/cell vs the rollup: Claw RBV CRITL rollup 1446 tests/88.7% pass/89.2% ever vs canned 1750/65.5%/73.7%; Flight Sensors FMET SCITL2 2303/98.75% vs 2397/81.1%. never_passed_tests lists 3,015 tests vs rollup never_passed 1,073 (and is cut at 2,000 rows). Repro: curl `http://127.0.0.1:2901/s4sysv-store/by_usid_subsystem_lab.json?_shape=array&_size=max`, compare with by_software[usid].breakdown[].by_lab. Fix is metadata-only (add the status filter).

## F. Dashboard fidelity — PASS (read-only json/JS review; webroot served on :2900 byte-identical to files: rollup/coverage/releases/catalogue md5 equal)
- Every key loadS4sysv()/loadLastNight() reads exists with the expected shape (scenario_level.totals/by_subsystem/by_source, variant_level.by_speed, by_software[].tags/usid/key/kind/breakdown[].by_lab, coverage.totals/by_subsystem[].label/in_pipeline/never_run_ids, releases.by_usid[usid].released, last_night.window/totals/by_lab/by_subsystem).
- Cosmetic: (1) funnel mixes units — "Authored 219 / Ran 152" are scenarios but "Ever-passed 11,163" is scenario-level TESTS (labelled "% of run tests"). (2) by_speed keys are "0kt","120kt" so the dashboard's `^\d+$` numeric sort/label never matches; works only because the json is already ordered. (3) 58 tests are "(unclassified)" subsystem.
