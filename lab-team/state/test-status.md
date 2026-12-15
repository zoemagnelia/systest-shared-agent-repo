# test-status.md — tester (Buffon)

## 2026-09-17 — hosts.json missing mcl vft_server entry (commit `d8067fb`, `lab-team#gt8t`) — PASS
Worktree: `~/lab-team/worktrees/mcl-vft-hosts`, branch `fix/mcl-vft-server-hosts-json` @ `d8067fb` (parent `8a873a0`, ahead of `origin/main` by 1, held with Puyol, not pushed). Offline verification only, no network calls, no lab touched.

- `hosts.json` still valid JSON: 21 entries (was 20), 5 `vft_server` entries (was 4).
- Exactly one `vft_server` entry for `lab==mcl` — the new one: `{"type": "vft_server", "ip": "10.14.1.130", "hostname": "vft-mcl.joby.aero", "web_port": 80, "api_port": 80, "label": "vft-mcl", "lab": "mcl"}`. `api_port` is 80, correctly NOT copied from critl/itl1's 8080.
- Diffed all 4 pre-existing `vft_server` entries (scitl1/scitl2/critl/itl1) field-by-field against the pre-edit file (`git show 8a873a0:hosts.json`) — byte-identical. Confirmed every non-`vft_server` entry in the file is also unchanged — the diff is a pure append.
- Found the actual consumer, `resolve_vft_tag()` in `software_update.py` (feature/itl-software-update; does not exist on main): `next((h for h in all_labs_functions.HOSTS if h.get('type')=='vft_server' and h.get('lab')==lab_name), None)`. Ran that exact expression against the edited `hosts.json` for all 5 labs directly (no network call, no `get_vft_server_version()` invocation): mcl now resolves the new entry (was `None` before the fix); all other labs unchanged.
- Re-verified the fan-out safety claim independently by reading `all_labs_functions.py`: ssh fan-out (`hosts`/`switches`, lines 997-998) and `--vft-version-check` (`vft_servers`, line 1394) are three disjoint `HOSTS` type-filters — no unfiltered iteration exists. Confirmed the flagged stale comment/hardcoded `vft_exclude = set(exclude) | {"mcl"}` at line 1393 is real and now factually wrong (mcl does have a VFT server) but harmless — it independently keeps mcl out of `--vft-version-check`, matching the "fan-out unaffected" requirement via a second mechanism. Not in scope to fix; left as Ronaldinho flagged it.

Verdict: PASS on all 5 verification items from the ticket. Clear for Puyol to confirm fast-forward, Supervisor to push. Not closing the ticket myself (owned by Ronaldinho, closed by him per the close-with-evidence workflow, per prior pattern on f9yt/ca09).

## 2026-09-17 — Add six MDC hosts to hosts.json (commit `1ef0220`, `lab-team#zjxk`) — PASS
Same worktree/branch, `1ef0220` stacked directly on `d8067fb` (already verified above as `gt8t`). Offline only, no network, no lab touched.

- `hosts.json` still valid JSON: 27 entries (was 21 after `d8067fb`), 15 `type=="host"` entries (was 9, +6 as expected).
- All 6 new entries (`mdc1-scitl1`/`mdc2-scitl1`/`mdc1-scitl2`/`mdc2-scitl2`/`mdc1-critl`/`mdc2-critl`) checked field-by-field (ip/user/lab/netplan_file) against the ticket spec — exact match, including `user: joby` (not itl.service) and `netplan_file: 50-cloud-init.yaml` on all six.
- Diffed every pre-existing entry (all 21 from `d8067fb`, including the mcl vft_server fix and the 4 original vft_server entries) against this file with the 6 MDC entries removed — byte-identical, same order.
- Confirmed placement matches the ticket's per-lab grouping convention (each MDC pair sits after that lab's `sim`/`maint` host lines, before its switch line).

Verdict: PASS on all items. Clear for Puyol to confirm fast-forward, Supervisor to push both commits together (`d8067fb` + `1ef0220`) per the ticket's instruction. Not closing (owned by Ronaldinho). Known/accepted follow-on (MDCs have no repo/venv, will fail `--git-status`/`--git-pull`/`--packages-check`/`--apt-check`/`--act-upgrade`/`--pip-upgrade` fan-out) is explicitly out of scope here and tracked separately on `lab-team#pzax` — not something I verified or need to.

## 2026-09-18 — SAFETY: guard both PoDL entry points against energizing an unpowered lab (commit `466f916`, `lab-team#qs33`) — PASS, HIGH PRIORITY
Branch `feature/itl-software-update` @ `466f916` (on top of `fd002b8`), worktree `~/lab-team/worktrees/dev-sandbox`. Held with Puyol, not pushed. Offline only — did **not** contact the real itl1 VeriStand endpoint (10.21.128.16); that's a live-lab action requiring the user+lab-pm coordination gate, not something to do off a peer's request (flagged as a separate NEED, not performed).

- `py_compile` clean on both `software_update.py` and `itl_software_update.py`, both `python3` and `~/venvs/itl_venv/bin/python3`.
- `itl_software_update.py`: confirmed by direct read that the new "Lab Power Check" guard (lines 511-534) sits unconditionally before **both** `podl_launcher_client()` call sites (line 548 Phase 1, line 599 Phase 2) — no `if args.dry_run`/`-s`/`--yes` branch wraps it, sequential top-to-bottom control flow, no way to reach either call site without passing through it first.
- `software_update.py`: confirmed the exclusion narrowed from `lab_name not in ('itl1', 'mcl')` to `lab_name != 'mcl'` — itl1 is now guarded like every other lab; `mcl`'s exclusion (genuinely no VeriStand) is untouched. Confirmed the separate, unrelated `lab_name not in ('itl1', 'mcl')` exclusion a few lines below (Baseline PoDL Numbers section, line 1802) is byte-unchanged — correctly out of scope.
- `lab_is_powered()` exercised directly (not re-derived) with fully mocked `requests.get`, no live contact, 3 cases: itl1's actual OFF readback (~-0.18/-0.17/-0.27/-0.37V) → `False`; the observed incident's energized readback (665.282/665.894/664.574/661.901V) → `True`; simulated `ConnectionError` → `False`, no crash (fail-safe). All three matched Ronaldinho's reported results exactly.
- **Both directions, end-to-end, per Rashad's explicit ask**: extracted the exact guard source lines verbatim from each file (not rewritten) and replayed them in an isolated harness with fake `results`/`section`/`status_line`/`info` collaborators and a stubbed `lab_is_powered`:
  - `itl_software_update.py` guard, unpowered → `sys.exit(1)` raised, `results.step("lab_power_check","FAIL",...)` + `add_failure()` + `finalize()`/`write()` all called, PoDL-push marker past the guard **not** reached.
  - `itl_software_update.py` guard, powered → no exit, `results.step("lab_power_check","OK")`, execution proceeds past the guard to the Phase-1 PoDL push.
  - `software_update.py` guard, `lab_name="itl1"`, unpowered → now aborts (previously excluded — this is the actual bug fix, confirmed live in the harness).
  - `software_update.py` guard, `lab_name="itl1"`, powered → proceeds.
  - `software_update.py` guard, `lab_name="mcl"` → proceeds regardless of the power reading (exclusion intact, no regression).
  - `software_update.py` guard, `lab_name="scitl1"`, unpowered → still aborts (pre-existing protection unaffected, no regression).

Verdict: PASS on all items, both directions confirmed in both files. Clear for Puyol to confirm fast-forward, Supervisor to push. Not closing (owned by Ronaldinho, priority-0 safety ticket — his call plus the broader podl_launcher_client redesign work still open on the same ticket).

**NEED (separate from this verification, not blocking it):** live reachability/state check of the real itl1 VeriStand endpoint (10.21.128.16) was requested by the developer but requires the user+lab-pm coordination gate before I'll touch it — not performed here.

## 2026-09-18 — Independent re-verification of `466f916` for Rashad, pre-push gate — PASS with 1 non-blocking discrepancy
Same commit as above (`466f916` @ `feature/itl-software-update`, `~/lab-team/worktrees/dev-sandbox`), re-run independently at Rashad's explicit request as the gate before he pushes. Fully offline/mocked, no live VeriStand/lab contact, no hardware touched.

| # | Check | Result |
|---|---|---|
| 1 | `py_compile` both files, `python3` | PASS |
| 2 | `py_compile` both files, `~/venvs/itl_venv/bin/python3` | PASS |
| 3 | `software_update.py`: exclusion is `lab_name != 'mcl'` | PASS |
| 4 | `software_update.py`: itl1 aborts when unpowered (the fix) | PASS |
| 5 | `software_update.py`: itl1 proceeds when powered | PASS |
| 6 | `software_update.py`: scitl1/scitl2/critl still abort when unpowered (no regression) | PASS |
| 7 | `software_update.py`: mcl still skips the guard entirely regardless of power | PASS |
| 8 | `software_update.py`: separate "Baseline PoDL Numbers" guard (`lab_name not in ('itl1','mcl')`, a few lines below) left untouched | PASS |
| 9 | `itl_software_update.py`: guard sits before ANY `podl_launcher_client()` call (line 523 guard vs. line 548 Phase 1, line 599 Phase 2) | PASS |
| 10 | `itl_software_update.py`: guard sits before `group_index`/`total_groups` setup | **FAIL** (see below) |
| 11 | `itl_software_update.py`: aborts with `sys.exit(1)` when `lab_is_powered()` is False, `results.step(...,"FAIL",...)` + `add_failure()` + `finalize()`/`write()` all run, PoDL push never reached | PASS |
| 12 | `itl_software_update.py`: does NOT block when `lab_is_powered()` is True, `results.step(...,"OK")`, execution proceeds to the PoDL push | PASS |
| 13 | `itl_software_update.py`: guard block not wrapped by any `-s`/`--yes`/`--dry` conditional — grepped lines 511-534 directly, no `if args.*` present | PASS |
| 14 | `lab_is_powered()`: OFF readback (itl1's actual current state, ~-0.18/-0.17/-0.27/-0.37V) → `False` | PASS |
| 15 | `lab_is_powered()`: energized readback (the observed incident, 665.282/665.894/664.574/661.901V) → `True` | PASS |
| 16 | `lab_is_powered()`: simulated `ConnectionError` → fails safe to `False`, no crash | PASS |

**Check #10 detail (the one discrepancy):** the commit message and Ronaldinho's ticket comment both state the guard was "placed before group_index/total_groups setup." Direct read of `itl_software_update.py` shows `total_groups = len(PHASE1) + len(PHASE2)` and `group_index = 0` at lines 508-509, with the "Lab Power Check" guard starting at line 511 — i.e. the guard is actually placed AFTER those two assignments, not before. This is a description/code mismatch, not a safety gap: `total_groups`/`group_index` are pure local-variable assignments (no I/O, no hardware/network contact, no operator-facing action, no `podl_launcher_client` call), so the guard still precedes every actual PoDL push and every VeriStand-facing effect — checks #9, #11-13 all hold regardless. Flagging as a documentation-accuracy discrepancy for Ronaldinho to correct in the commit message or code comment, not as a blocker to push.

Verdict: PASS on all 15 substantive safety/behavior checks; 1 documentation-only discrepancy (non-blocking). Recommend proceeding with fast-forward + push; Ronaldinho should tighten the commit-message wording (or reorder the two assignments below the guard) in a follow-up, not as a gate on this push.

## 2026-09-18 — ADVERSARIAL review of `c882cb1` (podl_launcher_client: preserve lab power state), authored directly by Rashad, no independent review yet — DESIGN NOT YET SAFE, 4 critical/high findings
`feature/itl-software-update` @ `c882cb1`, `~/lab-team/worktrees/dev-sandbox`. Fully offline/mocked, no HTTP, no hardware, no Slack. Wrote independent adversarial tests (did NOT reuse or look at `/tmp/test_podl.py`'s 27 assertions, per instruction). Requested to try to break it, not confirm it — this is the result.

**py_compile**: clean on all 3 touched files (`software_update.py`, `itl_software_update.py`, `podl_launcher_client_fn_scitl.py`), both interpreters. PASS.

**Baseline sanity (developer's own claims, quick re-check)**: noisy cold itl1 readback (-1.462/1.662/1.662/-1.172V) → target 0V, correctly cold. PASS. Energised lab → target 650V, 665 never appears. PASS.

**Adversarial findings, in severity order:**

1. **CRITICAL — partially-energised lab commands HV onto packs that were cold.** Readback `[650, 0, 0, 0]V` (one pack hot, three cold), switch closed → the code computes a single `powered` boolean (`any(v>400)`) and broadcasts ONE `target_v` to all four `packN_voltage` keys. Confirmed empirically: posted payload is `pack1..4_voltage: 650` for all four, i.e. it **actively commands 650V onto the three packs that were reading 0V.** This directly contradicts the stated invariant ("never command power the lab does not already have") and is worse than doing nothing. The `ANY`-above-400 rule is fine for the binary "is the lab powered at all" question `lab_is_powered()` asks, but is unsafe when reused as the source of a value broadcast uniformly across four independently-readable packs. Needs per-pack logic (or refuse to act when packs disagree), not a single aggregate boolean feeding all four.

2. **CRITICAL — the 50–400V "dead zone" is misclassified as cold, and the action taken there is not a passive hold.** All four packs at 200V, switch closed (plausible mid-ramp state) → classified `powered=False` (not >400V) → commands `pack*_voltage: 0` while leaving `battery_switch: True` (preserved as read). Confirmed empirically. This is an **active forced-ramp-down command** issued into a lab that may be legitimately transitioning toward the 650V setpoint (this file's own comments describe a ~43s BCDM boot window), not a "hold where it is." Worse: the post-push re-read then sees the same 200V/switch-closed state, which trips `energised_unexpectedly=True` — a **false "SAFETY FAILURE: lab-team#qs33 recurring" alarm** on a lab that was never actually cold. The classification boundary and the alarm boundary share the same flaw. Recommend treating the dead zone like a pre-read failure (post nothing, refuse to act) rather than defaulting to "cold."

3. **HIGH — malformed readback values crash instead of triggering the "post nothing" path.** A non-numeric `Voltage1` value (e.g. `"abc"`) raises an uncaught `ValueError` inside `read_power_state()` (`float("abc")`), which propagates straight out of `podl_launcher_client()` — the intended "if we can't read the state, post nothing" safety net (which correctly handles a `ConnectionError`, confirmed PASS) has a hole: a response that parses as JSON but contains a bad value type is not treated as a pre-read failure, it kills the process. Same failure mode for a syntactically-valid-JSON-but-wrong-shape payload (e.g. a JSON list instead of an object → `AttributeError: 'list' object has no attribute 'get'`). Neither orchestrator's `main()` has a top-level `try/except`, so this exception reaches the interpreter directly — no `results.finalize()`/`results.write()` runs, so a crash here leaves **zero audit trail** at exactly the moment something anomalous is happening on the box. Fix: wrap the voltage/switch parsing in `read_power_state()` in the same try/except discipline `get_response_data()` already uses, and treat any parse failure as equivalent to a pre-read failure.

4. **HIGH — the `energised_unexpectedly` safety signal has no consumer; the function has no way to fail the run.** All 5 call sites (`software_update.py` lines 1897/1983/2079; `itl_software_update.py` lines 546/597) call `podl_launcher_client(...)` and discard the returned dict entirely — confirmed by direct read, not just grep for a capture. `podl_launcher_client()` is never passed a `results` object at any call site, so structurally it has no path to `results.add_failure()`, no way to flip `results.data['success']`, and no way to affect the exit code — the loud `*** SAFETY FAILURE ***` message is `print()`-only. Given this function exists specifically because the 2026-09-17 incident was invisible until someone read a raw log by hand, shipping its own detector in the same invisible form is a regression in enforcement, not a missed nice-to-have. Needs the return value threaded into `results` (or the caller checking `energised_unexpectedly` and calling `add_failure()`) at all 5 sites before the detection is worth anything operationally.

**Lower-confidence / minor:**
5. `batterySwitch_state` as an integer (`1`) or numeric string (`"1"`) is misread as switch-open regardless of the true state (only `"true"`-after-`str().lower()` matches) — confirmed empirically. No evidence VeriStand actually returns this shape (observed incidents show string/bool `"true"`/`True`), so this is speculative, but there's no defensive validation either. Low priority relative to 1-4.
6. String/case variants of `"true"`/`"True"`/`"TRUE"` and Python `bool True` all parse correctly — PASS, no finding.
7. `jewell_data | data` merge collision: confirmed the safety-derived `data` values win over a colliding key in `jewell_data` (dict-union right-hand precedence) — this is protective, not a bug. Confirmed via grep that no real `jewell_data` ever legitimately contains a power-key name (`esc*_podl_fi` only), so the collision path is currently unreachable in practice, but the precedence is the safe direction if it ever became reachable. PASS (no finding).
8. Pre-read connection error → `send_post_request` never called, posts nothing, matches design intent exactly. PASS.
9. Missing/`None`/empty-string voltage fields (no crash, correctly cold) — PASS, no finding.
10. Guard relaxation (abort→WARN) downstream-safety review: read through the rest of `software_update.py`'s LRU-load loop (VSC power-on, ping waits, ESC/act loads, `vsc_podl_restore`) and `itl_software_update.py`'s Phase 1/2 flow (LOCAL→REMOTE gate, ping waits, `load_group`, HRR phase, AMS/git-status, PDIF snapshot) — nothing downstream issues an HVDC command outside of `podl_launcher_client()` itself; on a genuinely cold lab these steps will fail to ping / fail to load (unproductive, as the commit message says) but that is a functional outcome, not a new safety hazard. The unrelated `switch_network_mode()` no-dry-run-awareness issue (previously flagged, standing finding, not introduced by this commit) still applies to radio-group ESC loads regardless of lab power state — not new here. PASS (no new hazard from the guard relaxation itself, contingent on findings 1-4 above being fixed, since it's `podl_launcher_client()` — not the guard — that has to hold in all cases now that the guard no longer aborts).

**Design verdict (asked to state plainly):** the direction — hold/preserve the lab's actual power state instead of asserting a hardcoded one — is the right fix and clearly better than the abort-only guard it replaces. But this implementation is **not yet safe to run against real HVDC**: findings 1 and 2 are cases where the new code actively commands power the lab did not have, which is strictly worse than doing nothing and is the exact failure category lab-team#qs33 exists to prevent. Finding 3 means the "post nothing when we can't read state" safety net has a hole for a plausible malformed-response shape, not just a hypothetical one. Finding 4 means the loud safety detector this design is built around currently cannot stop or flag a run through any machine-checkable path. I would not sign off on pointing this at itl1 or any real-hardware lab until 1-4 are addressed; 1 and 2 in particular need a design change (per-pack targets or refuse-to-act on disagreement/ambiguity), not just a bugfix.

## 2026-09-19 — Adversarial re-review of `5b9d2fb` (echo redesign, supersedes `c882cb1`/`57cb33c`) — SIGN OFF, with one new finding + one disclosed accepted gap
`feature/itl-software-update` @ `5b9d2fb`, `~/lab-team/worktrees/dev-sandbox`. Fully offline/mocked, no HTTP/hardware. Wrote independent tests, did not reuse `/tmp/test_podl.py` or `/tmp/check_echo.py`.

**py_compile**: clean, all 3 touched files, both interpreters. PASS.

**Confirming the 4 earlier findings are resolved, not moved:**
- **C1 (partial-energise)** — RESOLVED, confirmed empirically. `[650,0,0,0]` readback now posts `pack1..4_voltage = [650,0,0,0]` exactly — a genuine per-pack no-op, not a broadcast. The three previously-cold packs are never commanded up.
- **C2 (dead zone)** — RESOLVED, confirmed empirically. There is no threshold left in the code (`HOT_ABOVE_V`/`HVDC_SETPOINT_V`/`_classify_power` all deleted, confirmed by grep — zero hits). 200V echoes 200, 25V echoes 25, 550V (BCDM bootstrap voltage) echoes 550 — none escalate toward 650, none flag `energised_unexpectedly`.
- **H3 (malformed readback crash)** — RESOLVED, confirmed empirically. Non-numeric `Voltage1`, a non-dict (list) payload, and missing-fields-entirely all now go through `read_power_state()`'s explicit `try/except (AttributeError, TypeError, ValueError)` and return `None` on genuine unparsability → `podl_launcher_client()` posts nothing (`reason: "pre-read unparsable"`), no exception reaches the caller. (Missing Voltage keys alone still default to 0 via `.get(..., 0)` and are *not* treated as a parse failure — that's intentional and correct, matches the old "missing = cold" behavior, confirmed still posts.)
- **H4 (detection has no consumer)** — RESOLVED, confirmed by direct read + a standalone test of `check_podl_energise_result()` against a fake `Results` object. All 5 call sites (`software_update.py:1913/2000/2097`, `itl_software_update.py:548/600`) now capture `podl_result = podl_launcher_client(...)` and immediately call `check_podl_energise_result(results, podl_result, label)`, which calls `results.add_failure(...)` (containing the label and `lab-team#qs33`) when `energised_unexpectedly` is set — and `add_failure` does flip `results.data['success']` via `finalize()`. Also confirmed it doesn't crash on a pre-read-failure dict that has no `energised_unexpectedly` key at all.

**Echo-specific adversarial hunt:**
- Rounding/floor boundaries (`0.4→0`, `0.5→0` banker's-rounding, `0.6→1`, `1.5→2`, `2.5→2`, `-0.4→0`, `-0.6→0`, `-50→0`) — all correct, `max(0, round(v))` never produces a negative pack voltage regardless of Python's round-half-to-even behavior. PASS.
- Mixed negative + hot packs (`[-50, 300, 300, 300]`) — pack1 floors to 0 independently while packs 2-4 echo 300 each, confirming true per-pack independence, not a shared floor/ceiling. PASS.
- `ENERGISE_MARGIN_V` boundary — re-confirmed independently: exactly 5.0V over → not flagged, 5.01V over → flagged, 4.99V → not flagged, a pack *dropping* 100V → not flagged (by design, echo only cares about "reads higher than commanded"). Matches the developer's own stated boundary exactly. PASS.
- **Disclosed hole, confirmed real and unmodified: no upper ceiling.** A 5000V sensor-fault-shaped readback is echoed straight back as the command (`[5000,5000,5000,5000]`), uncapped. This is the gap the commit message explicitly flags rather than fixes. I agree with leaving it as an accepted, disclosed gap for this commit — Rashad's brief was specifically to stop classifying, and any ceiling is itself a (small) classification. Recommend a follow-up ticket for a sanity ceiling (e.g. reject/refuse-to-act above some physically-implausible bound like 700V) rather than blocking this commit on it.
- **New finding (not previously flagged): the post-push safety check fails OPEN, not closed, when the after-read is itself unreadable.** If the re-read after posting fails (`_get_quiet` returns `None`) or is unparsable (`read_power_state()` returns `None`), `energised_unexpectedly` stays at its default `False` — i.e. an unverifiable post-state is treated as "no alarm" rather than "unknown, investigate." Confirmed empirically both for a transport failure and for parseable-but-garbage after-data. This is the opposite direction from `lab_is_powered()`'s explicit fail-safe philosophy elsewhere in this codebase ("any persistent error → False", i.e. assume *not* powered on doubt). Here, doubt about the post-push state is silently resolved as "assume fine." Severity: moderate, not blocking — the pre-push side of the safety net (posts nothing on unreadable state) is intact and is the primary defense; this only affects the secondary after-the-fact detector, and an unreadable VeriStand endpoint post-push is a distinguishable, logged condition (`out("... UNKNOWN ...")`) even though it doesn't fail the run. Recommend a future tweak: treat post-push read failure as a WARN/failure too, not silence.
- **Meta-observation, not a defect in this commit:** each `podl_launcher_client()` call verifies only its own before/after window. A slow drift spread across multiple separate calls in the same run (e.g. +3V per call across baseline/VSC-power-on/restore, 9V cumulative) never trips any single call's 5V margin, since each call's "target" is freshly derived from that call's own fresh reading rather than compared against the run's original state. This is an inherent property of a stateless per-call design, not something echo introduced or something I'd block on — flagging for awareness in case a future incident ever looks like "the lab crept up gradually over a run and nothing caught it."
- VeriStand's handling of four *differing* pack-voltage values in one `/webservice/post` (vs. the old uniform-value pushes) is unverifiable from here, as the developer's own commit message already discloses — I have no hardware access to confirm this and am not attempting to from an offline session. Noting it stays an open, acknowledged unknown pending a live-lab check, not something I can pass or fail.

**Sign-off:** YES, plainly. All four of my earlier findings (C1, C2, H3, H4) are genuinely resolved by the echo redesign, not relocated — confirmed with fresh, independent tests against the actual code, not by re-reading the commit message. The one new finding (fail-open on an unreadable after-read) and the one disclosed-and-accepted gap (no upper ceiling) are both real but neither is in the same severity class as the criticals this redesign fixes — neither one causes this code to *command power the lab did not have*, which was the bar for blocking c882cb1. I recommend proceeding with the push. The after-read fail-open behavior and the missing ceiling are worth their own small follow-up tickets, not a hold on this one.

## 2026-09-19 — `show_lab_schedule.sh` [disabled] cron rows (commit `1ba893a`, `lab-team#qf7n`, self-filed) — script PASS, dashboard claim FALSE
`lab-automation` repo, branch `fix/show-lab-schedule-disabled-cron`, worktree `~/lab-team/worktrees/schedule-disabled-cron`. Time-sensitive: scitl2 enters a reserved automation window at 22:00 tonight. Fully offline — no live crontab/SSH, no hardware.

**Shell script itself — own independent tests, `bash -n` clean, all PASS:**
- Exact requested example, no-space-after-`#` variant, commented `@daily`, header/legend line (zero rows), plain prose comment (zero rows), bare `#` (zero rows, no crash), `clean_cmd` flock/timeout stripping applied to disabled rows too, commented `@keyword` with no command (skipped) — all confirmed exactly as claimed.
- Active (uncommented) row parsing confirmed byte-for-byte unchanged via diff, then re-run — identical output to before.

**Two narrow gaps found (own adversarial tests, low priority):**
1. A prose comment with exactly 5 numeric-looking tokens (e.g. `# 1 2 3 4 5 backup slots reserved for maintenance`) is misclassified as a disabled cron entry — false-positive row, nonsense time, cosmetic only.
2. Disabled-row detection requires strict `^[0-9*/,-]+$` on all 5 fields — stricter than active-row parsing, which never validates field shape. A commented line using valid cron day-name syntax (`# 0 22 * * mon echo test`) is silently dropped by the new detector even though the equivalent *active* line still produces a row today. Narrower than the pre-fix behavior (most cases now show) but a real inconsistency with the stated "no commented cron entry silently dropped" goal.

**Main finding, high priority given tonight's window — the commit's premise is false.** The commit message states "the dashboard (which already dims/strikes [disabled] rows)". I located and read the actual live dashboard code (`renderSchedule()` — found via `grep -rl renderSchedule /` since it isn't in either repo I have open, it's dashboard-side JS) and confirmed:
- Its row regex, `^(\d{2}:\d{2})\s+\((maint-pc|sim-pc)\)\s+\[[^\]]+\]\s+(.+)$`, matches the bracket tag but **never captures it** — the "[disabled]"/"[daily]"/"[dom=...]"/"[one-off ...]" text is read and discarded.
- The row's visible label and CSS class come entirely from `friendlyCmd(cmd)`, which pattern-matches the **command text** only (`"teamcity"+"start"` → "TeamCity agent starts — automation window begins", class `k-tc`) — it has no notion of active vs. disabled at all.
- Net effect: a commented-out `systemctl start teamcity-agent` row will render on the dashboard **identically** to a real active TeamCity-start event — same label, same styling, no dimming, no strikethrough, no "(disabled)" marker of any kind. For a dashboard whose whole purpose is spotting real automation-window collisions and judging BUSY status, this isn't a missed cosmetic feature — it's actively misleading, and worse than not showing the row at all in the one scenario (a real vs. a decommissioned look-alike) this schedule view exists to disambiguate.
- Recommend a companion dashboard fix (capture the bracket-tag group, thread a `disabled` flag into the row object, apply a muted style and/or an explicit "(disabled)" suffix) before or alongside this backend change landing, not as a follow-up after the fact — otherwise the backend fix ships without delivering its stated purpose, on the same night a real reserved window needs to be read correctly.

Filed as `lab-team#qf7n` (self-filed, no prior ticket existed) with priority 1, since I have no dashboard-repo access to fix it myself and it needs routing. Did not touch any live crontab/SSH — the developer's "double-check against a real crontab dump" ask needs either a provided dump or user+lab-pm coordination for a live read; neither has happened.

## 2026-09-19 — Adversarial re-review of `d3cdb50` (amends `1ba893a`: adds the stock-template guard), authored+tested by Rashad himself, no independent eyes yet — 2 real FAILs found
Same branch `fix/show-lab-schedule-disabled-cron`, worktree `~/lab-team/worktrees/schedule-disabled-cron`, now at `d3cdb50` (amend of `1ba893a`, same branch head). Fully offline — own tests, extracted `_disabled_cron_row`/`cron_rows` from the actual file and fed crafted crontab text, no live crontab/SSH, `bash -n` clean.

**PASS (developer's own suggested angles, confirmed independently):**
- Commented `@reboot` entry — PASS.
- Commented line with a leading space *after* `#` (`#  @reboot ...`) — PASS.
- Prose comment that starts with digits but isn't all 5 fields numeric-shaped (`# 5 minute intervals...`, `# 2 jobs run here...`) — correctly zero rows. PASS.
- Legend line (`# m h dom mon dow command`, single-space variant) — zero rows. PASS.
- Commented entry whose command itself contains a literal `#` — captured intact (`echo hello # trailing note`), not truncated. PASS.
- Step/list/range time fields (`*/5`, `0,30`, `9-17`/`1-5`) — correctly accepted by the field-validation regex, not misclassified as prose and hidden. (The resulting "time" string is a non-clock value like `*:*/5` — confirmed this is symmetric with how the pre-existing, untouched ACTIVE-row parser already formats the same field shapes; not a new weakness, not in scope for this commit, not blocking.)
- Exact stock-template match (`0 5 * * 1 tar -zcf /var/backups/home.tgz /home/`) — correctly hidden. PASS.
- A real, differently-targeted backup job with the same shape (`tar -zcf /var/backups/projectx.tgz /home/projectx/`) — correctly NOT hidden by the guard. PASS.
- Active entry and a commented entry at the same time with the same command, through this script's own combined-view sort — both rows survive, correctly tagged `[daily]` and `[disabled]` respectively; the script's own pipeline has no `uniq`/dedupe, so no clobbering happens *here*. PASS at the shell-script level. (Flagging the cross-reference: this exact scenario is where the dashboard-side gap already filed on `lab-team#qf7n` would bite — `renderSchedule()`'s per-lab dedupe keys on `time+label` without the tag, so on the dashboard these two rows would collide and one would silently vanish. Not a defect in this commit; already tracked.)
- Active-row output confirmed byte-identical (diff shows only the `#*)` case-statement branch changed).

**FAIL #1 — leading whitespace before `#` is not treated as a comment at all; it's misparsed as a garbage ACTIVE row.** `case "$line" in \#*)` requires the line to *start* with `#`. A line with any leading whitespace — space or tab, both tested — before the `#` (`"   # 0 22 * * * echo x"`, `"\t# 0 22 * * * echo x"`) does not match, so it falls straight into the **active**-row parser instead of `_disabled_cron_row()`. Confirmed empirically: it produces a nonsensical row — `0:#␉(test-host)␉[dom=22,mon=*,dow=*]␉* echo x` — with the literal `#` character showing up as a parsed field and a garbage time. This is worse than the pre-fix behavior (silent drop): an indented commented-out job now displays as if it were a real, active, oddly-timed scheduled job. The `case "$line" in \#*)` structure itself predates this commit (this specific line is untouched), so this isn't a new regression from the `[disabled]` feature — but the developer explicitly asked me to check this exact scenario as part of this review, and the result is a genuine defect that undercuts the feature's own goal ("surface, don't silently drop or misrepresent, a commented job"). Recommend trimming leading whitespace off `$line` (or matching `[[:space:]]*#*` in the case pattern) before this ships — real hand-edited or templated crontabs can plausibly have indented comments.

**FAIL #2 — the stock-template guard hides real jobs, not just the stock example, when asked to check exactly this.** The guard is a glob-style prefix match with a trailing wildcard: `"0 5 * * 1 tar -zcf /var/backups/home.tgz /home/"*`. Confirmed empirically: a commented line that starts with that exact literal text and then appends anything else (`# 0 5 * * 1 tar -zcf /var/backups/home.tgz /home/ && aws s3 cp /var/backups/home.tgz s3://mybucket/`) is **also silently hidden**, even though it's a real, customized job someone extended from the stock template rather than a copy of the harmless documentation line. This directly reintroduces the "silently dropped" failure this whole feature exists to fix, for the specific case of someone building on top of the template instead of replacing it outright. Confirmed the guard correctly does NOT over-match a genuinely different job (different tgz name/path) — the false-hide is specifically the trailing-wildcard append case. Recommend anchoring the guard to an exact whole-body match (drop the trailing `*`) rather than a prefix match.

**Carried over from the previous review (`1ba893a`), unchanged by this amend, still present:** the 5-numeric-token prose false-positive (`# 1 2 3 4 5 backup slots...` → spurious `[disabled]` row) and the day-name-in-`dow` silent-drop gap (`# 0 22 * * mon echo test` → correctly produces nothing, but so does the real intent — still narrower than the active-row parser's tolerance). Neither is new; both remain low priority relative to FAIL #1/#2.

**Documentation note:** `d3cdb50`'s commit message is essentially unchanged from `1ba893a`'s and does not mention the newly-added template guard at all, despite the diff clearly adding it — looks like an amend that updated the code but not the message. Minor, not functional.

**Verdict, stated plainly as asked:** not clean. Two real, verifiable defects (leading-whitespace misparse, template-guard over-match) survive independent testing, both directly among the angles asked to check, both real. Recommend fixing both before this ships — FAIL #1 in particular because it turns a silently-dropped row into a garbage-but-visible fake active row, which is a worse failure mode than the one this commit sets out to fix. Not recommending push as-is.

## 2026-09-19 — Re-verification of `a1d5016` (fixes for both FAILs on `d3cdb50`) — CLEAN, both resolved, no regressions
Same branch/worktree, now at `a1d5016`. Fully offline, own crafted input (not reused from prior runs verbatim — new combinations), `bash -n` clean, no live crontab/SSH.

**FAIL #1 (leading whitespace) — RESOLVED, confirmed.** `cron_rows()` now strips leading whitespace off `line` before the comment check. Tested:
- Two-space-indented real cron entry → correct `[disabled]` row, clean command, no garbage `#`-as-field. PASS.
- Tab-indented real cron entry → same, correct `[disabled]` row. PASS.
- Indented copy of the stock template → correctly skipped (zero rows, not shown, not garbage-active). PASS.
- Indented prose comment → zero rows, not garbage-active. PASS.
- Whitespace-only line (all spaces) → strips to empty, correctly produces nothing, no crash. PASS.
- Normal active entry, no leading whitespace → byte-identical output to before. PASS.
- Active entry *with* leading whitespace → still parses correctly as active (not accidentally swallowed by the new stripping logic). PASS.

**FAIL #2 (template guard over-match) — RESOLVED, confirmed.** Guard is now an exact whole-body match, trailing `*` dropped. Tested:
- Exact stock template line → still correctly skipped. PASS.
- Same template prefix with a real command appended (`... /home/ && aws s3 cp ...`) → now correctly shown as `[disabled]` instead of hidden — this was the core defect, now fixed. PASS.
- A real job with a genuinely different target (different filename/path) → still correctly shown, never was hidden, still isn't. PASS (no regression).
- The template text with an incidental trailing space appended → no longer byte-exact, so it now shows as `[disabled]` too rather than being silently swallowed — a reasonable consequence of the stricter match (errs toward showing, which is the whole point of this feature), not a problem.

**Regression sweep — all previously-passing angles re-confirmed on `a1d5016`, no regressions:** commented `@reboot`, legend line, commented `@daily`, command containing a literal `#`, bare `#`, and an active + a disabled row at the same time with the same command both surviving through this script's own (dedupe-free) pipeline, correctly tagged `[daily]`/`[disabled]` — all PASS, byte-identical to the prior passing runs.

**Verdict, stated plainly:** clean. Both FAILs from the `d3cdb50` review are genuinely fixed, not just relocated, and nothing regressed across the full previous test set plus new boundary cases (whitespace-only line, active-with-leading-whitespace, template-with-trailing-space). No outstanding blockers from me. Clear to push. (The two low-priority carried-over items from earlier — the 5-numeric-token prose false-positive and the day-name-in-`dow` silent-drop — were not in scope of this fix round and remain as previously reported; not blocking.)

## 2026-09-19 — Verification of `006d9d0`(main)/`c997bf5`(feature/itl-software-update) — CR/whitespace-tolerant template guard, already pushed+fanned out to all 4 maint PCs — items 1/2/4 PASS, item 3 (live scitl2 check) PENDING lab-pm coordination
Requested by Supervisor, closing the loop on a solo live-debugging fix. Confirmed `main@006d9d0` and `feature/itl-software-update@c997bf5` carry byte-identical file content, so one test pass covers both. `bash -n` clean.

**Item 1 (skip all whitespace/CR variants of the stock example) — PASS.** Own crafted variants, all correctly skipped (zero rows): plain, trailing `\r` on the whole line, tab-separated fields, double-spaced fields, trailing spaces after the command, and a combined leading-whitespace+CR+double-space case.

**Item 2 (do NOT skip real jobs that merely start the same way) — PASS.** Confirmed still shown as `[disabled]`: same prefix + `--exclude=/x` appended; a different backup target entirely; a `run_itl.py` job at the same 05:00 time with an unrelated command; and — the important combined case — the stock prefix + a real appended arg *with* a trailing CR, confirming the new normalization doesn't accidentally cause a false-hide when combined with genuine extra content. The earlier FAIL #2 fix stays intact.

**Item 4 (sanity: genuinely commented real jobs still render) — PASS.** Commented `@reboot`, a commented 5-field real job, the legend line (still zero rows), and an unaffected active row all confirmed exactly as expected.

**Item 3 (live scitl2 check, no fake tar row) — NOT YET DONE.** This requires SSH to scitl2's maint PC — a live-lab action. Per standing coordination rule (memory: lab-pm's own explicit confirmation reply is required before touching a lab, no exceptions, independent of who is asking or how directly), I messaged lab-project-manager requesting a BUSY-hold confirmation for this specific read-only check and am waiting on their explicit reply before running anything against scitl2. Not performed, not assumed, not skipped — just pending. Lab-pm replied that scitl2 is under a standing weekend BUSY hold (`lab-team#ved2`) for the continuous TeamCity queue and is checking with Rashad directly rather than granting an exception themselves — correct call, still waiting on a real answer.

## 2026-09-19 — TeamCity per-lab finished-build count fix (`teamcity-queue.py`, `gather_nightly_report.py`), read-only verification for Supervisor
Not a lab-hardware action — these scripts query the TeamCity build server's REST API (CI orchestration, not physical lab equipment), so no lab-pm coordination gate applies here; ran directly, read-only (GETs only, confirmed by reading both scripts before running).

**Item 1 (both scripts run clean) — PASS.** `teamcity-queue.py`: exit 0, wrote `webroot/teamcity-queue.json`, printed a clean per-lab summary, no exceptions. `gather_nightly_report.py`: sourced `~/lab-team/teamcity.env` (`set -a`) first since it reads `os.environ[...]` directly rather than parsing the file itself — exit 0, wrote `webroot/nightly-report.json`, no exceptions.

**Item 2 (critl now matches a direct count of critl-sim01, ~17-18; sanity-check scitl1/scitl2) — PASS, confirmed independently, not by trusting the scripts' own numbers.** Wrote a standalone script (not reusing either script's code) that authenticates with the same `teamcity.env` credentials and queries `/app/rest/builds?locator=agent:(name:<agent>),state:finished,sinceDate:<same window>` directly for all three sim agents:
  - `critl-sim01`: 17 total (7 passed / 10 failed) — matches both scripts exactly, and lands in the expected ~17-18 range (was ~2-5 under the old method).
  - `itl-sim03` (scitl2): 17 total (0 passed / 17 failed) — matches both scripts exactly.
  - `itl-sim05` (scitl1): 0 total — matches both scripts exactly; genuinely no finished builds on that agent in this window, not a bug (see below, this agent has no truncation risk since the count is a direct per-agent query with no shared cap).
  Both scripts' outputs agreed with this independent direct query byte-for-byte on all three labs.

**Item 3 (itl1/mcl unaffected, still name-based method) — PASS, with a pre-existing (not new) limitation worth flagging.** Confirmed via `git diff` against the last-committed version of `teamcity-queue.py` (`~/lab-team` is a git repo, commit `4b2f3c7`) that the itl1/mcl code path is structurally the same global-list/`lab_of()`-token method as before — the only change there is restricting that loop to itl1/mcl only (`if lab not in ("itl1","mcl"): continue`) plus a skip for builds whose agent is actually one of the three sim agents (avoids double-counting a mislabeled buildTypeId under the wrong lab). The underlying capped query (`count:500`/`count:800` on the global finished-builds list) is unchanged from before this fix.
  Both scripts report itl1=0/0 and mcl=0/0. I did not just accept that at face value: I independently queried TeamCity's `buildTypes` list (168,449 total build configurations on this server) for anything matching ITL1 or MCL as a clean token (`(?<![A-Za-z])(ITL1|MCL)(?![A-Za-z0-9])`, avoiding false hits like "itl" appearing inside "SCITL"/"CRITL") — **zero matches**. There are currently no TeamCity build configurations on this server classifiable as itl1 or mcl at all by this method, on either the old or new code. So the 0/0 output is correct given the classifier and the current server state — not a bug in today's change.
  Flagging, not fixing (Supervisor to route): I confirmed the global finished-builds list IS truncated in this window (`nextHref` present at both the default page size and at `count:800`; the fleet has 800+ finished builds in 12h, likely far more) — the exact same cap-truncation failure mode that motivated today's fix for scitl1/scitl2/critl still exists, unaddressed, for itl1/mcl's `fin` query. It happens to not matter *right now* only because there's apparently no itl1/mcl TeamCity data on this server at all to be truncated away. If that ever changes (itl1/mcl builds start showing up under this project), the same undercount bug that was just fixed for the other three labs would silently recur for these two, since the code comment's justification ("low volume, so the cap isn't a problem for them") is stated, not verified against evidence of a truncation-proof volume ceiling.

**Item 4 (output JSON shape unchanged) — PASS.** For `teamcity-queue.py`, confirmed directly via `git diff` against the committed pre-fix version: the `labs[lab]` dict initialization (`{queued, running, passed, failed, running_names, agents}`) and the top-level `write()` call (`{updated, status, window_hours, queue_total, labs}`) are both outside the diff — untouched. Cross-checked against the actual written `teamcity-queue.json`: keys match exactly (`labs`, `queue_total`, `status`, `updated`, `window_hours` at top level; `agents`, `failed`, `passed`, `queued`, `running`, `running_names` per lab). For `gather_nightly_report.py` (not under git, no historical diff available): confirmed the same `add_build()` helper and `labs[lab]` dict shape (`{builds, passed, failed, total}`) are used for both the new per-agent path and the unchanged itl1/mcl path — one shared code path builds every entry, so the shape can't have diverged between labs. Verified against the actual written `nightly-report.json`: schema is uniform and matches the script's own structure across `critl` and `itl1`.

Did not fix anything — reporting back per instruction. No lab hardware touched; this whole check was TeamCity-API-only.

## 2026-09-17 — Sim/HRR build-name split (commit `fd002b8`, `lab-team#ca09`) — **build-name-split part: PASS; registry pre-validation stays open (out of scope for me)**

Verified offline in `~/lab-team/worktrees/dev-sandbox`, no hardware, no registry access, nothing
pushed. Claim on the ticket correctly refused (`409`, still owned by Ronaldinho, same as `f9yt`)
— posted a start comment instead.

### `py_compile`, both files/interpreters — PASS. `itl_software_update.py` genuinely untouched — PASS

`python3`/`itl_venv` `py_compile` both clean. `grep -n
"SIM_HRR_BUILD_NAME\|SIM_BUILD_NAME\|HRR_BUILD_NAME\|resolve_build_ref_tag" itl_software_update.py`
→ **zero matches**, confirming it doesn't reference any of this at all (it doesn't use
`--load-by-build-name` yet, as claimed).

### `collect_distinct_build_names()` — 6 names, correct order — PASS

```
['tttech_hercules_v2_12_6switch', 'all_zynq_2p1', 'all_zynq_safe_rtos', 'safe_rtos_e3950', 'flight_simulation_2p1_gcc', 'free_standing_data_relay']
```
— ESCs/Emulators/LRUs/Mission Displays/Sim/HRRs, exactly as claimed (asserted the exact list,
not just eyeballed).

### `resolve_build_ref_tag()` — the actual bug-fix case: sim and HRR tags now genuinely differ — PASS

```
build_refs = {flight_simulation_2p1_gcc: id=36557874, free_standing_data_relay: id=36566233}
resolve_build_ref_tag(..., SIM_BUILD_NAME, ...)  -> 'tc-buildid-36557874'
resolve_build_ref_tag(..., HRR_BUILD_NAME, ...)  -> 'tc-buildid-36566233'
```
**Different values** — this is the whole fix (previously one shared `sim_hrr_ref` would have
forced these to be identical). Also confirmed: a `tag`-kind entry passes through unchanged; a
missing entry in build-name mode returns `None` (signals skip); and **`-t` whole-lab mode**
(`load_by_build_name=False`) makes both sim and HRR fall back to `args.build_tag` regardless of
what's in `build_refs_by_name` — confirmed unaffected.

### `prompt_build_refs()` — 6 rows, correct labels, alignment intact — PASS

Live `--dry` run with 6 answers reached all 6 prompts in order, correct labels (`Sim
(flight_simulation_2p1_gcc)`, `HRRs (free_standing_data_relay)`), correctly captured id-kind
values. Re-ran under a real pty (`script -qec`) to confirm column alignment survived the extra
row — labels still padded to the widest (`Mission Displays`, 16 chars), build-names still padded
to the widest (`free_standing_data_relay`/`tttech_hercules_v2_12_6switch`), colors unchanged
(bold cyan label / green build-name) — this logic isn't touched by the diff, and behaves
identically with 6 rows as it did with 5.

### `pdif_snapshot()` description includes both new labels — PASS

Isolated call (`subprocess.run` mocked, chain never executed) with both a `Sim` and `HRRs`
build-ref entered:
```
act snapshot -t itl -d 'itl snapshot for build refs: ESCs=100001 Sim=36557874 HRRs=36566233'
```
Both new short labels (`Sim`, `HRRs`) present, correctly space-free per
`BUILD_NAME_SNAPSHOT_LABELS`.

### Regression check — per-group `--build-id` retry commands unaffected — PASS

Same live run: `emulator_zynq` etc. still show `--build-id 100002 --build-name all_zynq_2p1` as
before — the hardware-group load path (which never used `SIM_HRR_BUILD_NAME`/the split names at
all) is untouched.

### Bottom line

| Check | Result |
|---|---|
| `py_compile` (both files/interpreters); `itl_software_update.py` unaffected | **PASS** |
| `collect_distinct_build_names()` — 6 names, correct order | **PASS** |
| `resolve_build_ref_tag()` — sim/HRR tags now genuinely differ (the actual fix); tag-kind, blank, and `-t` whole-lab fallback all correct | **PASS** |
| `prompt_build_refs()` — 6 rows, labels, alignment | **PASS** |
| `pdif_snapshot()` description includes both new labels | **PASS** |
| Per-group `act load` retry commands unaffected | **PASS** |

No script changes made. No hardware/registry touched. Nothing pushed.

**Kata:** commented on `lab-team#ca09` with the above — **not closed**. Only the build-name-split
part of this ticket is done/verified; the registry-pre-validation recommendation (fail fast on a
nonexistent tag before the ~10-min k8s rollout deadline) is explicitly deferred by Ronaldinho and
is genuinely out of scope for me to verify (needs registry path/image-name/auth specifics I don't
have) — that's lab/systems investigation territory per the new routing rules (Gattuso), not mine
to close out. Left the ticket open with the un-park trigger already stated in Ronaldinho's own
comment (needs Gattuso/Rashad to supply the confirmed registry access details).

**NEED:** Puyol to confirm the fast-forward on `fd002b8` (the split part is clear to push),
then Supervisor pushes. Separately: Gattuso/Rashad to supply registry path/auth specifics so the
pre-validation half of `ca09` can be implemented — un-park trigger, not blocking the split's push.
Standing, unrelated: `switch_network_mode()` dry-run awareness; the file-wide `NO_COLOR`-env-var
gap noted previously; still holding on itl1's on-lab run pending Pirlo's explicit power/BUSY
confirmation with Rashad present.


## 2026-09-17 — HRR false-success bug (commit `ccd2dd0`, `lab-team#f9yt`) — **PASS on all checks**

Verified offline in `~/lab-team/worktrees/dev-sandbox`, no hardware, nothing pushed. Kata ticket
`lab-team#f9yt` claimed/commented at start (already owned by Ronaldinho per the ticket's own
handoff — claim call correctly refused with `409 already_claimed`, so I posted a start-of-work
comment instead to keep in-flight visibility without stealing ownership), closed with evidence
below.

### `py_compile`, both files, both interpreters — PASS

`python3 -m py_compile` and `~/venvs/itl_venv/bin/python3 -m py_compile` on `software_update.py` +
`itl_software_update.py` both clean.

### `hrr_update_failed()`/`hrr_failure_excerpt()`, 3 cases — PASS

| Case | `hrr_update_failed(out, rc)` | `hrr_failure_excerpt(out)` |
|---|---|---|
| **Exact reported scitl2 output**, `rc=0` (`ERROR: Update to <ip> failed: ... exceeded its progress deadline`) | **`True`** — this is the fix; old `rc==0` check would have missed it | `'ERROR: Update to 192.168.144.160 failed: Deployment/data-relay exceeded its progress deadline'` |
| Clean success, `rc=0` | `False` | — |
| Genuine crash, `rc=2`, no recognized failure string | `True` (via `rc!=0`) | Falls back to last lines (the traceback) — reasonable |

Confirms both detection paths (output-pattern match, and the pre-existing `rc!=0` path) still
work, and the happy path is unaffected.

### Both HRR loops gate correctly, end-to-end `Results` simulation of the exact 3-HRR bug scenario — PASS, both files independently

**`itl_software_update.py`**: called the real `run_hrr_phase()` (switch/HRR-host lookups mocked,
`subprocess.run` stubbed to return the exact scitl2 failure text with `rc=0` for all 3 hosts):
```
hrr:192.168.144.160  FAIL  exit 0 — ERROR: Update to 192.168.144.160 failed: ...
hrr:192.168.145.160  FAIL  exit 0 — ERROR: Update to 192.168.145.160 failed: ...
hrr:192.168.144.162  FAIL  exit 0 — ERROR: Update to 192.168.144.162 failed: ...
failures: [3 entries, each with the real excerpt folded in]
SUCCESS: False
```
This is the exact live bug reproduced and confirmed fixed — previously this would have been 3×
`[ OK ]` and `SUCCESS: True`.

**`software_update.py`**: reproduced the identical inline `main()` HRR branch verbatim (same
logic from the diff) against a fresh `Results` object with the same 3-host scenario — **identical
result**: all 3 `FAIL`, all 3 folded into `add_failure()`, `SUCCESS: False`.

Also confirmed the happy path directly: clean success text → `OK` step, no failure recorded,
`success` stays `True` — no regression.

### Bottom line

| Check | Result |
|---|---|
| `py_compile` (both files, both interpreters) | **PASS** |
| `hrr_update_failed`/`hrr_failure_excerpt` — exact bug output, clean success, no-signature crash | **PASS** |
| Both HRR loops (`software_update.py`, `itl_software_update.py`) gate on the new check; exact 3-HRR scenario now correctly flips `success` to `False` | **PASS** |
| Happy-path regression check | **PASS** — no change |

No script changes made. No hardware touched. Nothing pushed.

**Kata:** closed `lab-team#f9yt` with evidence (`--commit ccd2dd0`) — see ticket comment for the
same summary as above.

**NEED:** Puyol to confirm the fast-forward, then Supervisor pushes. Standing, unrelated:
`switch_network_mode()` dry-run awareness; the underlying rollout root cause itself is Gattuso's
`lab-team#5e4h` (out of scope here, per the ticket); the scitl2 HRR version-reporting quirk
(understood); the file-wide `NO_COLOR`-env-var gap noted previously; still holding on itl1's
on-lab run pending Pirlo's explicit power/BUSY confirmation with Rashad present.


## 2026-09-17 — FIX 1 (`c6c32e2`, leading dash) + FIX 2 (`548de3d`, ams-update misdiagnosis) — **PASS on all 8 items**

Verified offline in `~/lab-team/worktrees/dev-sandbox`, no hardware, no modifications, nothing
pushed.

### FIX 1 — leading dash dropped from sim/HRR build-id tag

**1a) Constructed value has no leading dash — PASS**
```python
sim_hrr_tag_value = f"tc-buildid-{sim_hrr_ref['value']}" if sim_hrr_ref['kind']=='id' else sim_hrr_ref['value']
# sim_hrr_ref = {'kind': 'id', 'value': '100005'}
```
→ `'tc-buildid-100005'`. Asserted `== 'tc-buildid-100005'` and `not .startswith('-')` — both hold.

**1b) Zero remaining `-tc-buildid-` anywhere; comment updated; `itl_software_update.py` doesn't build it — PASS**
- `grep -rn -- "-tc-buildid-" --include="*.py" .` → **zero matches** repo-wide.
- New form present: `software_update.py:1942: sim_hrr_tag_value = f"tc-buildid-{sim_hrr_ref['value']}"`.
- Comment now reads `# id" (NO leading dash -- "tc-buildid-<id>"; a leading dash breaks both the ...` — no longer calls the dash intentional.
- `grep -n "buildid" itl_software_update.py` → **zero matches** — confirms it doesn't build this string at all.

### FIX 2 — accurate ams-update failure diagnosis

**2a) Exact scitl2 failure text → SIM-LAUNCHER hint, not Vault — PASS**

Fed the literal reported text (benign `Credentials: using Vault` / `succeeded` lines, then
`Error: Unable to parse Preset (simulator preset) from sim-daemon launcher status`, then
`Launcher Not Running`) through `ams_failure_excerpt()` + `print_ams_failure_hint()`:
```
excerpt: 'Error: Unable to parse Preset (simulator preset) from sim-daemon launcher status\nLauncher Not Running\nams-update failed'
```
— correctly scoped starting at the actual `Error:` line, **excluding** the earlier benign Vault
lines entirely. Hint dispatch: **sim-launcher hint fired, Vault hint did not** (confirmed by
patching `print_vault_token_hint`/`print_sim_launcher_hint` and counting calls: `{vault: 0, sim:
1}`). The false positive is gone.

**2b) Genuine auth failure → Vault-token hint — PASS**

`"Error: 401 Unauthorized - token expired"` → excerpt scoped to that line, Vault hint fires
(`{vault: 1, sim: 0}` in the isolated `print_ams_failure_hint` test), sim-launcher hint does not.

**2c) Unrecognized failure → neutral, no guessing — PASS**

`"Error: connection reset by peer"` → neither hint fires; prints
`"ams-update failed — see output above."` only.

**2d) Excerpt folded into `results.step`/`add_warning` in BOTH files; WARN/non-fatal unchanged — PASS, both files independently confirmed**

- **`itl_software_update.py`**: called the real `run_ams_and_git_status_phase()` end-to-end
  (`run_remote_ams_update` stubbed to return the scitl2 text, rc=1; `confirm` stubbed True):
  ```
  steps: [{'name': 'ams_update', 'status': 'WARN', 'detail': 'exit 1 — Error: Unable to parse Preset ... Launcher Not Running\nams-update failed'}]
  warnings: ['ams-update exit 1 — Error: Unable to parse Preset ...']
  SUCCESS: True
  hint calls: {'vault': 0, 'sim': 1}
  ```
  (First attempt patched the hint functions on the wrong module — `itl_software_update`'s own
  namespace — and showed 0/0; re-patched on `software_update`, where `print_ams_failure_hint`
  actually resolves its calls, and got the correct `sim: 1`. Noting this so the methodology is
  transparent, not just the clean result.)
- **`software_update.py`**: reproduced the identical inline `main()` WARN branch verbatim
  (same 4 lines from the diff) against a fresh `Results` object — **identical output**: same
  detail/warning text, `SUCCESS: True`, `{'vault': 0, 'sim': 1}`.

`add_failure`/`"FAIL"` never touched in either file — `success` stays `True` in both, confirming
the WARN/non-fatal contract is unchanged by this diagnostic improvement.

**2e) `py_compile` clean, both files, both interpreters — PASS**

`python3 -m py_compile software_update.py itl_software_update.py` and the `itl_venv` equivalent
both clean.

### Bottom line

| Item | Result |
|---|---|
| 1a. Sim/HRR tag has no leading dash | **PASS** |
| 1b. Zero `-tc-buildid-` repo-wide; comment fixed; `itl_software_update.py` unaffected | **PASS** |
| 2a. Exact scitl2 text → sim-launcher hint, not Vault (false positive gone) | **PASS** |
| 2b. Genuine auth failure → Vault hint | **PASS** |
| 2c. Unrecognized failure → neutral, no guessing | **PASS** |
| 2d. Excerpt folded into step/warning in both files; WARN/non-fatal unchanged | **PASS** — both files independently confirmed |
| 2e. `py_compile` clean (both files, both interpreters) | **PASS** |

No script changes made. No hardware touched. Nothing pushed — verify-only, as instructed.

**NEED:** none new from this pass. Standing, unrelated: `switch_network_mode()` dry-run
awareness; scitl1's real ams-update failure mode (this fix should make future diagnosis of that
much clearer, worth re-checking once observed); the scitl2 HRR reporting-quirk (understood); the
file-wide `NO_COLOR`-env-var gap noted previously; still holding on itl1's on-lab run pending
Pirlo's explicit power/BUSY confirmation with Rashad present.


## 2026-09-17 — `--load-by-build-id` → `--load-by-build-name` generalization (commit `833949a`) — **PASS on all 6 items**

Verified offline in `~/lab-team/worktrees/dev-sandbox`, no hardware, no modifications made,
nothing pushed.

### 1) Rename fully applied, no leftover old names — PASS

```
grep -rn "load_by_build_id\|prompt_build_ids\b\|build_ids_by_name\|software_update_buildid" --include="*.py" --include="*.sh" .
```
→ **zero matches anywhere in the repo.** New names present (`load_by_build_name`,
`prompt_build_refs`, `build_refs_by_name`, `software_update_buildname`) — 22 occurrences in
`software_update.py`. The `if not args.load_by_build_name and args.build_tag is None:` guard and
the `software_update_buildname` log prefix both confirmed present by direct read.

### 2) `prompt_build_refs` classification, no reject/re-prompt loop — PASS, live

Fed one numeric ID, one tag, one blank, and two more IDs (5 answers for 5 prompts — confirms no
extra re-prompt consumed a line):
```
[id=100001]           ESCs (tttech_hercules_v2_12_6switch)
[tag=s4tc-v4-b147]    Emulators (all_zynq_2p1)
[ SKIP ]              LRUs (all_zynq_safe_rtos)
[id=100004]           Mission Displays (safe_rtos_e3950)
[id=100005]           Sim and HRRs (flight_simulation_2p1_gcc)
```
All-digits → `id`, non-blank non-digit → `tag` (accepted immediately, no rejection/re-prompt),
blank → `SKIP` — exactly as spec'd.

### 3) Per-build-name id/tag dispatch, mixed in the same run — PASS, live + isolated

**Live** (same run as above — ESCs=id, Emulators=tag, in one run): retry commands show every
`all_zynq_2p1` group (Emulators build-name: `emulator_zynq`, `quad_inverter_emulator_zynq`,
`vehicle_sensor_emu`, `radio_lru_zynq`, `ecc_lru_zynq`) using **`--build-tag s4tc-v4-b147`**
(the tag entry), while `mission_display` (Mission Displays build-name, `id=100004`) uses
**`--build-id 100004`** — different ref kinds, correctly dispatched independently, in the same
run.

**Isolated** (`format_act_load_retry_cmd`, three calls):
```
id ref  -> act load --env env1 --build-id 100001 --build-name all_zynq_2p1 ...
tag ref -> act load --env env2 --build-tag s4tc-v4-b147 --build-name all_zynq_safe_rtos ...
no ref  -> act load --env env3 --build-tag fallback-tag --build-name safe_rtos_e3950 ...
```
Clean three-way branching confirmed directly.

### 4) A tag entry does not alter `major_version`/safe-RTOS swap — PASS

`effective_build_name()` doesn't take a `build_ref` parameter at all (confirmed by signature —
unchanged except docstring) — structurally impossible for a build-name's ref *kind* to affect it.
Confirmed by direct call: `effective_build_name(aircraft_lru_zynq_env, major_version=None,
'safe')` → `all_zynq_safe_rtos`; same with `major_version='2'` → same result — driven purely by
`major_version`/`--rtos`, exactly as the commit claims.

### 5) `-t` whole-lab mode unchanged; prompts still always run regardless of `-s` — PASS

`software_update.py --dry -p inhabited -t s4tc-v4-b147 -s` (no `--load-by-build-name`): **zero**
`"Build IDs / Tags"` sections, retry commands all correctly use `--build-tag s4tc-v4-b147` as
before — whole-lab tag mode completely unaffected. Separately, every `--load-by-build-name` run
above used `-s` throughout and the prompts still appeared identically each time — confirms they
remain unconditional regardless of `-s`.

### 6) `py_compile` clean, both interpreters — PASS

`python3 -m py_compile software_update.py` and `~/venvs/itl_venv/bin/python3 -m py_compile
software_update.py` both clean.

### Bottom line

| Item | Result |
|---|---|
| 1. Rename complete, no leftover old names anywhere in the repo | **PASS** |
| 2. `prompt_build_refs` classification (id/tag/blank), no re-prompt loop | **PASS** |
| 3. Mixed id+tag dispatch in the same run, correct flag per build-name | **PASS** — live + isolated |
| 4. Tag entry doesn't alter `major_version`/safe-RTOS swap | **PASS** |
| 5. `-t` whole-lab mode unchanged; prompts unconditional on `-s` | **PASS** |
| 6. `py_compile` (plain + itl_venv) | **PASS** |

No script changes made. No hardware touched. Nothing pushed — verify-only, as instructed.

**NEED:** none new from this pass. Standing, unrelated: `switch_network_mode()` dry-run
awareness; scitl1's real ams-update failure mode; the scitl2 HRR reporting-quirk (understood);
the file-wide `NO_COLOR`-env-var gap noted previously; still holding on itl1's on-lab run pending
Pirlo's explicit power/BUSY confirmation with Rashad present.


## 2026-09-16 — surface PDIF snapshot URL (commit `0ea682b`, local on `feature/itl-software-update`, on top of `908f820`) — **PRE-PUSH verification: PASS on all items**

Held locally per instruction — verified in `~/lab-team/worktrees/dev-sandbox`, no lab touched,
nothing pushed. **Deliberately did not run this via a full `main()` invocation** — for
`LAB_NAME=itl1`, a non-`--dry` `main()` run reaches `switch_network_mode()` in the HRR phase,
which would attempt a real login to itl1's actual production Aruba switch from this dev box (no
dry-run awareness, a standing known gap) — and `--dry` skips `pdif_snapshot()` entirely, so
neither mode is safe/useful for testing this specific change via `main()`. Called the real
`pdif_snapshot()` function directly instead (`subprocess.run` monkeypatched to return canned
`act snapshot`-shaped output, never executing the real chain) — same safe methodology used for
every `pdif_snapshot()` commit so far.

### 1) `py_compile` — PASS

### 2) URL parsed and surfaced in both places — PASS, 2 input shapes

| Input | `pdif_snapshot` step | `status_line` | `results.data['snapshot_url']` |
|---|---|---|---|
| Plain `act snapshot` output containing `View snapshot: http://go/snapshots/cadadb71-...` | `OK, "tag=itl url=http://go/snapshots/cadadb71-..."` | `[ OK ] PDIF snapshot (itl)  http://go/snapshots/cadadb71-...` | set correctly |
| **ANSI-coloured** version of the same output (color codes surrounding the URL line) | same, URL extracted identically | same | set correctly — confirms `_ANSI_RE.sub("", out)` stripping runs before the regex search, so coloured act output doesn't break extraction |

Reproduced the exact `Summary` snippet from the diff (`if results.data["snapshot_url"]:
info(f"Snapshot: {...}")`) against a `Results` object with the URL set — printed exactly
`Snapshot: http://go/snapshots/cadadb71-9927-4509-9422-3db05b0a8e37`, matching the "right after
Load reports:" placement in the diff.

### 3) No-URL case — PASS, no error

Canned output with no `http://go/snapshots/...` line anywhere: `pdif_snapshot` step recorded
`OK, "tag=itl"` (no `url=` suffix), `results.data['snapshot_url']` stayed `None`, **no
exception, no crash**. Confirmed the Summary snippet correctly does nothing when `snapshot_url`
is `None` (it's a plain `if`, and a full `--dry` run — where `pdif_snapshot` is `SKIP`ped and
`snapshot_url` never gets set — shows no stray `Snapshot:` line anywhere in its output).

### 4) No regression to `908f820`'s prompt/description behavior — PASS

Re-ran the same tag-free `--dry` flow used to verify `908f820`: prompt order/labels intact
(`ESCs (tttech_hercules_v2_12_6switch)`, `LRUs (all_zynq_safe_rtos)`, etc.), per-group
`--build-id` keying unchanged, `[ SKIP ] pdif_snapshot — dry-run` still correct. Also confirmed
the build-ids description logic still works alongside the new URL parsing — the captured
`act snapshot` command line in the isolated test above shows
`-d 'itl snapshot for build-ids: ESCs=1'`, exactly as `908f820` built it, unaffected by this
change.

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` | **PASS** |
| 2. URL parsed + surfaced in step/status line AND Summary `Snapshot:` line, incl. ANSI-coloured input | **PASS** |
| 3. No-URL case doesn't error | **PASS** |
| 4. No regression to `908f820` prompts/description | **PASS** |

No script changes made. No lab touched (deliberately avoided a full `main()` run for the reason
above — this is itself worth noting: `pdif_snapshot()` can only be safely exercised via direct
isolated calls on this dev box, not end-to-end, given the standing `switch_network_mode()` gap).
Nothing pushed.

**NEED:**
- Green light to push `0ea682b` (my end is clean).
- Still holding on itl1 until (a) it's confirmed powered up and (b) Pirlo's explicit BUSY
  confirmation, with Rashad present for the real run.
- Standing, unrelated: `switch_network_mode()` dry-run awareness (now the specific reason a full
  end-to-end `pdif_snapshot()` test can't safely run against itl1 from this dev box either);
  scitl1's real ams-update failure mode; the scitl2 HRR reporting-quirk (understood); the
  file-wide `NO_COLOR`-env-var gap noted in the `908f820` pass.


## 2026-09-16 — `--load-by-build-id` polish (commit `908f820`, local on `feature/itl-software-update`, on top of `0a6464d`) — **PRE-PUSH verification: PASS on all items, one pre-existing note**

Held locally per Rashad's instruction — verified in `~/lab-team/worktrees/dev-sandbox` before
push, no lab touched.

### 1) `py_compile` — PASS

### 2) Rendered `prompt_build_ids()` output — PASS, confirmed with a real pty

Redirected-to-file (non-tty) run: **zero ANSI escape codes** in the output — confirms clean
non-tty degradation (readable plain text, correct spacing still present).

Then rendered under a **real pseudo-terminal** (`script -qec ...`) to see the actual color codes
rather than just reading the source:
```
  <CYAN+BRIGHT>ESCs            <RESET>  <GREEN>tttech_hercules_v2_12_6switch<RESET>  build ID:
  <CYAN+BRIGHT>Emulators       <RESET>  <GREEN>all_zynq_2p1                 <RESET>  build ID:
  <CYAN+BRIGHT>LRUs            <RESET>  <GREEN>all_zynq_safe_rtos           <RESET>  build ID:
  <CYAN+BRIGHT>Mission Displays<RESET>  <GREEN>safe_rtos_e3950              <RESET>  build ID:
  <CYAN+BRIGHT>Sim and HRRs    <RESET>  <GREEN>flight_simulation_2p1_gcc    <RESET>  build ID:
```
Measured the actual padded segment lengths (not just eyeballed): every label is padded to **16**
chars (= `len("Mission Displays")`, the widest), every build-name padded to **30** chars (=
`len("tttech_hercules_v2_12_6switch")`, the widest) — confirms columns genuinely align, widths
computed dynamically as claimed, not hardcoded. Label color is bold cyan (`Fore.CYAN` +
`Style.BRIGHT`), build-name color is **`Fore.GREEN`** (plain, no `BRIGHT`) — matches the ask
exactly ("GREEN, not dim").

**One pre-existing note, not a regression from this commit:** tested `NO_COLOR=1` while still
attached to a real pty — **color codes still appeared** (203 ANSI-escape lines in the captured
output). Reading `_c()`/`_USE_COLOR` (both pre-existing, unrelated to this diff): `_USE_COLOR =
bool(sys.__stdout__ and sys.__stdout__.isatty())` — purely tty-detection-based, does **not**
check the `NO_COLOR` env var at all. So "degrades cleanly under non-tty" is fully confirmed;
"degrades cleanly under `NO_COLOR`" specifically is **not** true today, but this is shared,
pre-existing behavior across the *entire* file's coloring (every other `_c()` call site has the
same characteristic) — not something this polish commit introduced or was expected to fix by
reusing the existing helper. Flagging for awareness, not as a defect in `908f820`.

### 3) PDIF snapshot description with entered build IDs — PASS, isolated (no real chain run)

Called the real `pdif_snapshot()` directly (`subprocess.run` monkeypatched to capture, never
execute):
```
all 5 filled:  act snapshot -t itl -d 'itl snapshot for build-ids: ESCs=36556132 Emulators=36556105 LRUs=36556088 MissionDisplays=36556104 Sim&HRRs=36557874'
LRUs blank:    act snapshot -t itl -d 'itl snapshot for build-ids: ESCs=36556132 Emulators=36556105 MissionDisplays=36556104 Sim&HRRs=36557874'
```
Matches the developer's own example byte-for-byte; blank entries correctly omitted from the
description; **`-t itl`** (the snapshot tag) is completely unaffected by this change, as
expected. `dry_run=True` → `SKIP` step, **0** `subprocess.run` calls — unchanged.

### 4) No regression to tag-free/prompts/keying/blank-skip from `0a6464d` — PASS

Re-ran the same tag-free full flow (`LAB_NAME=itl1 -p inhabited --load-by-build-id`, no `-t`):
`Build tag: (none — loading by build ID)` banner intact, identical per-group `--build-id` keying
(`radio_lru_zynq`/`ecc_lru_zynq` → `100002` Emulators, all 5 safe-RTOS groups → `100003` LRUs,
`mission_display` → `100004`), `[ SKIP ] pdif_snapshot — dry-run` still correct. Byte-for-byte
identical to the pre-polish results — zero regression.

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` | **PASS** |
| 2. Column alignment + colors (bold cyan label, green build-name), non-tty degradation | **PASS** — `NO_COLOR` env var specifically not honored, but that's pre-existing/shared, not new |
| 3. PDIF snapshot description lists entered build IDs, blanks skipped, tag unchanged, SKIP under `--dry` | **PASS** |
| 4. No regression to `0a6464d`'s tag-free/prompts/keying/blank-skip | **PASS** |

No script changes made. No lab touched. Nothing pushed — held per instruction for this
verification pass.

**NEED:**
- Green light to push `908f820` (my end is clean).
- Still holding on itl1 until (a) it's confirmed powered up and (b) Pirlo's explicit BUSY
  confirmation, with Rashad present for the real run — message sent to Pirlo, awaiting reply.
- Standing, unrelated: `switch_network_mode()` dry-run awareness (confirmed live on scitl1);
  scitl1's real ams-update failure mode; the scitl2 HRR reporting-quirk (now understood); the
  file-wide `NO_COLOR`-env-var gap noted above, if it's ever worth a dedicated fix.


## 2026-09-16 — `--load-by-build-id` tag-free fix (commit `0a6464d`, local on `feature/itl-software-update`, on top of `9d4435a`) — **PRE-PUSH verification: PASS on all checks**

Verified against Puyol's local commit in `~/lab-team/worktrees/dev-sandbox` (already HEAD there,
not yet on origin) — everything below is local/no-lab, per instructions, done **before** the
push. No re-report of the tag-required issue (already fixed here, as expected).

### 1) `py_compile` — PASS

### 2) Tag-free invocation reaches the 5 prompts, no error — PASS, confirmed two ways

- `LAB_NAME=scitl1 software_update.py --dry -p remote --load-by-build-id` (no `-t` at all):
  **no** "Build Tag must be provided" error. Banner shows `Build tag: (none — loading by build
  ID)`, log filename correctly uses the `software_update_buildid_...` prefix. (Ran here past
  `act_update()`'s pre-existing, unrelated dev-box crash with dummy `SIM_PC_*` env vars to reach
  the prompts — same known gap as every prior local pass, not new.)
- Reached the identical 5 prompts, in order, tag-free:
  ```
    Build IDs
  Enter a TeamCity build ID for each build below, or leave blank to skip everything on that build.
  [100001]    ESCs (tttech_hercules_v2_12_6switch)
  [100002]    Emulators (all_zynq_2p1)
  [100003]    LRUs (all_zynq_safe_rtos)
  [100004]    Mission Displays (safe_rtos_e3950)
  [100005]    Sim and HRRs (flight_simulation_2p1_gcc)
  ```
- `LAB_NAME=itl1 -p inhabited` (no `-t`) reaches the same prompts too, then proceeds — used this
  path for the rest of the checks below since it skips the (unrelated) Lab Power Check gate that
  `scitl1`/`remote` hits next (itl1/mcl are exempted from that gate — pre-existing, not part of
  this feature).

### 3) Prompt order + labels, blank-skip — PASS, unchanged from before the fix

Identical to the tagged-mode results verified earlier — order/labels match exactly; leaving
`LRUs` blank skips exactly the 5 `all_zynq_safe_rtos` groups (`aircraft_lru_zynq`,
`quad_inverter_lru_zynq`, `fcc_lru_zynq`, `real_aircraft_lru_zynq`, `bcdm_lru_zynq`), nothing else.

### 4) `effective_build_name()` keying with `major_version=None` — PASS, live run + isolated logic

**Live** (tag-free itl1 run, all 5 IDs filled): retry commands show `radio_lru_zynq` →
`--build-id 100002` (rides Emulators), `ecc_lru_zynq` → `--build-id 100002` (Emulators,
freeRTOS-only), all 5 `all_zynq_safe_rtos` groups → `--build-id 100003` (LRUs, shared),
`mission_display` → `--build-id 100004` — **identical resolution to the tagged-mode run**,
confirming `major_version=None` correctly falls into the same `v2+/zynq` branch (driven purely
by `--rtos`), not the `v1` legacy path.

**Isolated** (direct function calls, `major_version=None`):
```
collect_distinct_build_names(hardware_group, None, 'safe')
  -> ['tttech_hercules_v2_12_6switch', 'all_zynq_2p1', 'all_zynq_safe_rtos', 'safe_rtos_e3950', 'flight_simulation_2p1_gcc']
effective_build_name(radio_lru_zynq env, None, 'safe')     -> all_zynq_2p1        (Emulators)
effective_build_name(aircraft_lru_zynq env, None, 'safe')  -> all_zynq_safe_rtos  (LRUs)
effective_build_name(ecc_lru_zynq env, None, 'safe')       -> all_zynq_2p1        (Emulators)
```
Confirms the safe-RTOS swap still applies correctly with no tag-derived version at all — purely
`--rtos`-driven, exactly as the fix intends. `mission_display`'s `major_version == "1"` gate
correctly evaluates `False` on `None` (confirmed live — `mission_display` appears in the normal
`--build-id` retry-command list, not routed to the legacy v1 path).

### 5) `--build-id` vs `--build-tag` command branching — PASS, isolated

```
format_act_load_retry_cmd(..., build_id='42')   -> act load --env env1 --build-id 42 --build-name all_zynq_2p1 ...
format_act_load_retry_cmd(..., build_id=None)   -> act load --env env1 --build-tag s4tc-tag --build-name all_zynq_2p1 ...
```
Clean mutual exclusivity confirmed directly — `--build-id` never coexists with `--build-tag` in
the same command.

### 6) `-tc-buildid-<ID>` Sim/HRR tag — PASS (unaffected by this fix, re-confirmed)

Pure string construction, doesn't depend on `major_version` at all — already verified in the
prior pass (`'-tc-buildid-100005'` filled / `None` blank); this fix doesn't touch that code path.
Its real-world validity against `hrr-app-update`/`sim_control` still requires the real run
(unchanged conclusion from before).

### 7) `-s` interaction — PASS, unchanged

Same as before: build-ID prompts appear identically regardless of `-s`; downstream `confirm()`
gates are still correctly skipped by it (no hang waiting on exhausted stdin).

### Bottom line

| Check | Result |
|---|---|
| 1. `py_compile` | **PASS** |
| 2. Tag-free invocation reaches the 5 prompts, no error | **PASS** — confirmed on two labs |
| 3. Prompt order/labels + blank-skip | **PASS** — unchanged from tagged mode |
| 4. `effective_build_name()` keying with `major_version=None` (radios→Emulators, safe-RTOS→LRUs, v1 gate stays False) | **PASS** — live + isolated |
| 5. `--build-id`/`--build-tag` mutual exclusivity | **PASS** — isolated |
| 6. `-tc-buildid-<ID>` Sim/HRR tag | **PASS in isolation** — real-world validity still needs the real run |
| 7. `-s` interaction | **PASS** |

No script changes made. No lab touched. Nothing pushed — this was explicitly a pre-push
verification per Rashad's reordering of the plan.

**NEED:**
- Green light to push (my end is clean) — then the supervised on-lab dry+real run on itl1 can
  proceed, which needs the push + Rashad present.
- Still not touching itl1 until (a) it's confirmed powered up and (b) Pirlo's explicit BUSY
  confirmation — unchanged from before, no exceptions.
- Standing, unrelated: `switch_network_mode()` dry-run awareness (confirmed live on scitl1);
  scitl1's real ams-update failure mode; the scitl2 HRR reporting-quirk (now understood).


## 2026-09-16 — `--load-by-build-id` (commit `9d4435a`, `feature/itl-software-update`) — **item 1 (dry pass): PASS with one finding + one structural limitation; item 2 (real run): pending coordination**

Coordinated with the developer (`dev-sandbox-d3`) first per instructions — confirmed committed
+ pushed before starting. All of item 1 done locally on the dev box (`LAB_NAME=itl1`, dummy
`SIM_PC_*` env vars to get past a known pre-existing dev-box gap), no lab touched.

### ⚠️ Finding: `-t`/`--build-tag` is still required, contrary to the task's own example command

The task's literal example (`software_update.py -p inhabited --dry --load-by-build-id`, no `-t`)
**aborts immediately**:
```
$ software_update.py -p inhabited --dry --load-by-build-id
Build Tag or Build ID must be provided as an argument
```
(exit 1, confirmed empirically). Reading `main()`: the `if args.build_tag is None: sys.exit(1)`
check was **not** exempted for `load_by_build_id` mode, and `args.build_tag` is genuinely
load-bearing even in build-id mode — `get_software_version_numbers(args.build_tag)` derives
`major_version`, which `effective_build_name()` needs for the safe-RTOS swap decision (build IDs
carry no version-format info the way tags do). It's also still used for the log filename,
`Results` metadata, and the PDIF snapshot description. **So a placeholder `-t` is still
mandatory in practice** — flagged to the developer; not necessarily a design flaw (a tag really
is needed for reasons unrelated to the load itself), but worth being explicit that
`--load-by-build-id` is additive, not a full replacement for `-t`, and that those downstream
labels will show the placeholder tag, not the per-group build IDs actually used.

### Prompt order, labels, blank-skip — PASS

Ran with all 5 build IDs filled (`100001`–`100005` in prompt order), then again with `LRUs` left
blank:
```
  Build IDs
Enter a TeamCity build ID for each build below, or leave blank to skip everything on that build.
  ESCs (tttech_hercules_v2_12_6switch) build ID: ...
Build IDs:
[100001]    ESCs (tttech_hercules_v2_12_6switch)
[100002]    Emulators (all_zynq_2p1)
[100003]    LRUs (all_zynq_safe_rtos)          -- or [ SKIP ] when left blank
[100004]    Mission Displays (safe_rtos_e3950)
[100005]    Sim and HRRs (flight_simulation_2p1_gcc)
```
Exact order and labels match spec. With `LRUs` blank: **exactly** the 5 groups whose effective
build-name is `all_zynq_safe_rtos` (`aircraft_lru_zynq`, `quad_inverter_lru_zynq`,
`fcc_lru_zynq`, `real_aircraft_lru_zynq`, `bcdm_lru_zynq`) show
`[ SKIP ] ... detail:no build id entered for 'all_zynq_safe_rtos'` — every other group (different
build-name) proceeds normally. No over- or under-skipping.

### Per-build-name `--build-id` keying, incl. radios/safe-RTOS sharing — PASS

Generated retry commands (from the failed-groups summary, since no real ACT service is reachable
from this dev box):
```
emulator_zynq            --build-id 100002 --build-name all_zynq_2p1        (Emulators)
radio_lru_zynq           --build-id 100002 --build-name all_zynq_2p1        (rides Emulators ID ✓)
ecc_lru_zynq             --build-id 100002 --build-name all_zynq_2p1        (freeRTOS-only, rides Emulators ID)
aircraft_lru_zynq        --build-id 100003 --build-name all_zynq_safe_rtos  (LRUs ✓)
quad_inverter_lru_zynq   --build-id 100003 --build-name all_zynq_safe_rtos  (LRUs, shared ✓)
fcc_lru_zynq             --build-id 100003 --build-name all_zynq_safe_rtos  (LRUs, shared ✓)
real_aircraft_lru_zynq   --build-id 100003 --build-name all_zynq_safe_rtos  (LRUs, shared ✓)
bcdm_lru_zynq            --build-id 100003 --build-name all_zynq_safe_rtos  (LRUs, shared ✓)
mission_display          --build-id 100004 --build-name safe_rtos_e3950    (Mission Displays ✓)
```
Confirms exactly what the task specified: radios ride the Emulators ID, safe-RTOS LRUs share the
LRUs ID. `--build-tag` never appears in any of these commands when a build ID is set — `--build-id`
correctly replaces it.

### `-s` interaction — PASS

Every run above used `-s` and the build-ID prompts appeared identically each time — confirms `-s`
does not skip them (matches the code: `prompt_build_ids()` never references `args.skip_conf`).
Downstream `confirm()` gates were correctly skipped (no hang waiting for more stdin after the 5
build-ID answers were consumed) — confirms `-s` still governs those as before.

### `-tc-buildid-<ID>` string construction — verified in isolation, **cannot be exercised via `--dry`**

Isolated check: `f'-tc-buildid-{sim_hrr_build_id}' if sim_hrr_build_id else None` →
`'-tc-buildid-100005'` (filled) / `None` (blank) — string format itself is correct, leading dash
present. **But under `--dry`, both the HRR fsdr load and the sim-launcher checkout take their
`if args.dry_run:` SKIP branch before ever reaching the `elif sim_hrr_tag_value is None:` check**
— so neither the blank-Sim/HRR-ID skip path nor the tag's real-world validity against
`hrr-app-update`/`sim_control` can be exercised in `--dry` mode at all, structurally. This is the
exact risk area the developer flagged as unverifiable locally — confirmed, and it genuinely
requires the real run.

### Bottom line — item 1 (dry pass)

| Check | Result |
|---|---|
| `-t` still required (deviation from task's example) | **Flagged** — confirmed, reported to developer |
| Prompt order + labels | **PASS** |
| Blank skips exactly that build-name's groups | **PASS** |
| Per-build-name `--build-id` keying (incl. radios→Emulators, safe-RTOS LRUs→LRUs) | **PASS** |
| `-s` doesn't skip ID prompts; still skips downstream confirms | **PASS** |
| `-tc-buildid-<ID>` string construction | **PASS in isolation** — real-world validity **cannot be tested via `--dry`**, needs the real run |

No script changes made. No lab touched for item 1. Nothing pushed.

### Item 2 (supervised real run on maint-itl1) — **not yet started, coordination in progress**

Per the standing agreement with lab-project-manager (Pirlo): I will not touch itl1 until I get
their **explicit** reply confirming it's marked BUSY for this — sent a heads-up already, waiting
on that before any SSH/checkout/run against itl1. Will also need confirmation itl1 is actually
powered up (per the task, Rashad supervises that step). Do NOT run a real lab load unsupervised —
holding here until both are confirmed.

**NEED:**
- Rashad/developer decision on the `-t`-still-required finding — is a placeholder tag the
  intended design, or should the `args.build_tag is None` check be exempted when
  `load_by_build_id` is set?
- Confirmation itl1 is powered up + Pirlo's explicit BUSY confirmation before I proceed to item 2.
- Standing, unrelated: `switch_network_mode()` dry-run awareness (now confirmed live on scitl1);
  scitl1's real ams-update failure mode; the scitl2 HRR reporting-quirk (now understood, see
  memory).


## 2026-09-12 — SUPERVISED TRIAL part 2, RETRY: scitl1 mini-lab `--dry` run — **GATE CLEARED, run completed clean**

Retry of the immediately-prior denied attempt, after the "Lab Software Update" auto-mode rule
was strengthened. Same exact command, same scitl1 (still up, still BUSY per Pirlo/Rashad),
already on `feature/itl-software-update` @ `0874426`.

### Gate cleared: **YES**

`python3 software_update.py -p inhabited --dry -s -t s4tc-v4-b147` (activated `itl_venv`,
`.env` sourced, `LAB_NAME=scitl1` already set) ran to completion over SSH — no denial this time.
It ran long enough to exceed the tool's 120s foreground window and continued in the background;
I monitored it through to completion (total wall time ~2m37s per its own Summary).

### Full Summary (from the run's own console output)

```
Started:   2026-09-12 13:50:35
Ended:     2026-09-12 13:53:12
Duration:  2m 37s

[  OK  ]  act_update — act 1.25.19790 (maint + sim PC)
[  OK  ]  lab_power_check
[  OK  ]  baseline_podl
[  OK  ]  lru_ping
[  OK  ]  Group:ethernet_switch_computer  ... detail:all reachable (dry-run ping)
[  OK  ]  Group:emulator_zynq              ...
[  OK  ]  Group:quad_inverter_emulator_zynq ...
[  OK  ]  Group:quad_inverter_lru_zynq      ...
[  OK  ]  Group:fcc_lru_zynq                ...
[  OK  ]  Group:aircraft_lru_zynq           ...
[  OK  ]  Group:mission_display             ...
[  OK  ]  Group:vehicle_sensor_lru          ...
[  OK  ]  Group:vehicle_sensor_emu          ...
[  OK  ]  vsc_podl_restore
[  OK  ]  maint_mode:hrr
[  OK  ]  hrr — all reachable (dry-run ping)
[  OK  ]  air_mode:hrr
[ SKIP ]  sim_update — dry-run
[ SKIP ]  ams_update — dry-run
[ SKIP ]  pdif_snapshot — dry-run

[  OK  ]  SOFTWARE UPDATE
Results JSON: ~/Documents/lab_config_reports/software_update/results_latest.json
```

**`results_latest.json`** (fetched and parsed): `success: True`, `dry_run: True`, `lab: scitl1`,
`build_tag: s4tc-v4-b147`, `pilot_config: inhabited`, `duration_seconds: 156.8`, **20 steps, 0
`failures`, 0 `warnings`**.

**One correction to the task's own expectation:** `sim_update`/`ams_update`/`pdif_snapshot` are
indeed unconditionally `SKIP` under `--dry` (matches the ask exactly) — but the **8 hardware
load groups are `OK`, not `SKIP`**. This is correct, expected behavior, not a discrepancy: `--dry`
means each group still attempts a real *dry* act-load (`load_zynq(dry_run=True)`) against the
real, reachable ACT service on this powered-up lab, and that dry attempt genuinely succeeded for
every group — hence `OK`. (On my earlier dev-box-only tests, these came back `FAIL` purely
because no real ACT service was reachable there — nothing to do with `--dry` itself.) So: overall
`OK` ✓, the 3 named steps `SKIP` ✓, groups `OK` (not `SKIP`, correctly).

### Anomaly vs. a normal mini-lab dry-run — **real, worth flagging clearly**

During the `HRR: FSDR + VFT Bridge` phase, `switch_network_mode()` **logged into and
reconfigured scitl1's real Aruba switch, twice, for real** — not simulated:
```
Login to switch: https://10.1.186.2/rest/v5/login-sessions is successful
Executing the command 'interface 2/26 disable' is successful
Executing the command 'interface 2/23,2/24 untagged vlan 300' is successful
Executing the command 'interface 2/39 disable' is successful
Executing the command 'interface 2/35,2/36 untagged vlan 301' is successful
Logged out! Status: 204
[  OK  ]  Switched to maintenance mode (hrr)
...
Login to switch: https://10.1.186.2/rest/v5/login-sessions is successful
Executing the command 'interface 2/23,2/24 untagged vlan 3003' is successful
Executing the command 'interface 2/26 enable' is successful
Executing the command 'interface 2/35,2/36 untagged vlan 3013' is successful
Executing the command 'interface 2/39 enable' is successful
Logged out! Status: 204
```
This is **not new** — it's the exact standing finding I've flagged in every pass since the
`switch_network_mode()` dry-run-awareness NEED first came up (confirmed there via a `sudo`
shim on the dev box; confirmed here for real, live, on scitl1's actual production switch, for
the first time). Interfaces were correctly restored to their prior (air-mode) state by the
second call — net effect after the run is a no-op on the switch's persistent config — but a real
maint/air toggle genuinely happened on live network equipment during what was authorized and
run as a `--dry` trial. Everything else about the run matched a normal mini-lab dry-run.

### Bottom line

| Item | Result |
|---|---|
| Gate cleared | **YES** — strengthened rule worked |
| `sim_update`/`ams_update`/`pdif_snapshot` SKIP under `--dry` | **PASS** |
| Hardware groups | **OK** (correct — real dry act-loads succeeded against reachable ACT; not literally "SKIP", and that's expected) |
| Overall | **`[ OK ] SOFTWARE UPDATE`**, `success: True`, 0 failures, 0 warnings |
| Anomaly | **`switch_network_mode()` reconfigured the real switch live** (known gap, now confirmed on real hardware) — net-neutral (restored), but a real side effect during a nominally "dry" run |

No `--power-cycle`, no real (non-dry) run performed. scitl1 left powered up, unchanged branch/SHA,
BUSY hold in effect. Nothing pushed.

**NEED:**
- The `switch_network_mode()` dry-run-awareness decision is now more urgent — this trial just
  demonstrated it firing for real on live production network gear, not just in a dev-box
  simulation. Recommend prioritizing before any further `--dry` runs are done against powered-up
  labs.
- Rashad's decision on next steps for this trial (real run? stop here?) — per instructions, I'm
  stopping now; no further action taken.
- Standing, unrelated: scitl1's real ams-update failure mode still needs its own supervised
  check (this run correctly `SKIP`ped it under `--dry`, so it wasn't exercised here either).


## 2026-09-12 — SUPERVISED TRIAL part 2: scitl1 mini-lab `--dry` run — **STOPPED: gate DENIED, no workaround attempted**

Rashad approved and watched live; Pirlo had scitl1 marked BUSY (confirmed directly by Rashad in
the task, per the process correction just agreed — flagged to Pirlo that I was proceeding on
Rashad's live real-time statement rather than waiting for a separate async reply this time).

### (a) Did the SSH commands clear the "Remote Shell Writes" gate?

- **Read-only SSH checks** (branch/status check, `git fetch && git checkout
  feature/itl-software-update`) — **cleared without any denial.**
- **The actual `software_update.py -p inhabited --dry -s -t s4tc-v4-b147` SSH invocation** (via
  `bash -l` fed the activate+run script) — **DENIED**:
  ```
  Permission for this action was denied by the Claude Code auto mode classifier.
  Reason: [Remote Shell Writes]
  ```
  Per the task's explicit instruction ("If it's STILL denied, STOP and report the exact denial —
  do NOT work around it"), **I stopped immediately** — no retry, no alternate phrasing, no
  attempt to split/disguise the command to route around the classifier. The scoped "Lab Software
  Update" auto-mode rule did **not** let this specific action through.

### (b) Branch HEAD sha

`0874426fad7c3e67c51f1f3b0fe2262192382449` — matches the expected `0874426` prefix exactly.
(Was already on `feature/itl-software-update`, clean working tree, before the fetch/checkout;
`git fetch && git checkout` ran and confirmed up to date with `origin/feature/itl-software-update`.)

### (c) `--dry` Summary

**Not obtained** — the run never executed; it was denied before `python3 software_update.py`
ever started. No Summary, no results JSON, nothing to report from the run itself.

### (d) Anomalous vs. a normal mini-lab dry-run

The anomaly **is** the denial itself, relative to what this trial was meant to validate: the
"Lab Software Update" auto-mode rule was specifically installed to let this exact class of
action (SSH `software_update.py` on a maint PC) through the "Remote Shell Writes" gate, and it
did not. Everything else about the setup was normal (repo clean, correct branch/SHA, `LAB_NAME`
already set in `.env` as expected).

### Bottom line

| Item | Result |
|---|---|
| (a) Gate clearance | Read-only checks cleared; **the actual `software_update.py --dry` SSH command was DENIED** ("Remote Shell Writes") |
| (b) HEAD sha | `0874426fad7c3e67c51f1f3b0fe2262192382449` — matches expected `0874426` |
| (c) `--dry` Summary | Not obtained — run never started |
| (d) Anomaly | The denial itself — the new auto-mode rule did not clear this action |

**Per instruction: stopped here.** No `--power-cycle`, no real/non-dry run, no lab power-off, no
workaround attempted. scitl1 left exactly as found (powered up, on `feature/itl-software-update`
@ `0874426`, BUSY hold with Pirlo still in effect). Nothing pushed.

**NEED:** Rashad's decision on the auto-mode rule itself — it did not clear the gate as intended
for this trial; the rule likely needs adjustment (scope/match pattern) before a `--dry` mini-lab
run can proceed via this path. Standing, unrelated: `switch_network_mode()` dry-run decision,
scitl1's real ams-update failure mode, HRR reporting-quirk follow-up (now understood — see
memory: HRR "version" mismatch is self-reported app version vs. deployed image tag, not a load
failure).


## 2026-09-12 — commit `24c02f2` (persist results JSON on the PoDL FI Box abort path) — **PASS on all 4**

Directly resolves the persistence gap I flagged in the `37677be` pass. Applied by Xavi, dev
session still down — independently re-verified, not re-checking Xavi's own test. Local-only, no
real hardware fired, nothing pushed.

### 1) `py_compile` — PASS

### 2) `except EOFError:` branch order — PASS, confirmed by direct diff read
```python
results.step("podl_fi_box_remote", "FAIL", "no interactive stdin to confirm LOCAL->REMOTE")
results.add_failure("PoDL FI Box switch could not be confirmed (no interactive stdin)")
results.finalize(log_path)
results_path = results.write(basename="itl_results")
info(f"Results JSON: {display_path(results_path)}")
sys.exit(1)
```
Exact order requested: `step(FAIL)` → `add_failure` → `finalize` → `write` → `info(...)` → *then*
`sys.exit(1)`. Only this one file/branch touched (`git show --stat`: 1 file, 6 insertions).

### 3) Live run — PASS, all sub-checks

`itl_software_update.py -t s4tc-v3.11 -v vft-5.4.3 --dry -s < /dev/null`:
- **exit 1**
- Console now shows `Results JSON: ~/Documents/lab_config_reports/software_update/itl_results_latest.json` (new line, wasn't there pre-commit)
- **Zero** `"Phase 1"`/`"Applying"` lines — gate still blocks first, unchanged
- Fresh files confirmed by mtime, both created at the run's own timestamp: `itl_results_2026-09-12_01-59-44.json` **and** `itl_results_latest.json`
- Content of `itl_results_latest.json`:
  ```
  success: False
  steps: [{'name': 'podl_fi_box_remote', 'status': 'FAIL', 'detail': 'no interactive stdin to confirm LOCAL->REMOTE'}]
  failures: ['PoDL FI Box switch could not be confirmed (no interactive stdin)']
  ```
  Exactly matches the ask: `success=False`, the `FAIL` step, and the failure string, all persisted.

### 4) OK path unaffected — PASS

Reused the exact same isolated driver from the prior pass (monkeypatches
`load_hardware_config` to raise a sentinel the instant it's called, so nothing real ever fires;
fed `printf '\n'` as stdin): same outcome as before this commit —
`recorded steps so far: [{'name': 'podl_fi_box_remote', 'status': 'OK', 'detail': 'operator
confirmed LOCAL->REMOTE'}]`, sentinel reached at the same point. The OK branch is untouched by
this diff (confirmed by the diff itself, which only adds lines inside the `except EOFError:`
block) and behaves identically.

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` | **PASS** |
| 2. `except EOFError:` order (step→add_failure→finalize→write→info→exit) | **PASS** |
| 3. Live run: exit 1, fresh JSON + latest, `success=False`, FAIL step + failure string, no Phase-1/PoDL | **PASS** |
| 4. OK path unchanged (sentinel-isolated, no real hardware) | **PASS** |

No script changes made. No real PoDL/hardware call fired. Nothing pushed. This closes the
persistence gap flagged in the previous pass — the abort path is now fully auditable via the
results JSON, matching the OK path's existing behavior.

**NEED:** none new — this was the one open item from the prior pass, now resolved. Standing,
unrelated: `switch_network_mode()` dry-run awareness decision; scitl1's real ams-update failure
mode; the scitl2 HRR `.144.162` unreachability + "which PDIF snapshot shows v3.08" open questions.


## 2026-09-12 — commit `37677be` (itl_software_update: mandatory PoDL FI Box LOCAL→REMOTE gate) — **PASS on all 5**

Applied directly by Xavi (dev session still down) — independently re-verified, not re-checking
Xavi's own confirmation. Local-only, dev-box-only (no real hardware/lab touched, no
`podl_launcher_client`/act/VeriStand call ever fired for real in any test below). Nothing
pushed.

### 1) `py_compile` — PASS
`itl_software_update.py` + `software_update.py` both compile clean.

### 2) Placement + mechanism — PASS, confirmed by direct read

Read `main()` directly: the gate (`section("PoDL FI Box — Manual Action Required")` through
`results.step("podl_fi_box_remote", ...)`) sits **after** the `"ITL Software Update"` banner's
`info()` lines (Lab/Build tag/.../Log file) and **before** `hardware = load_hardware_config(...)`
— i.e. before any Phase 1/PoDL/hardware code runs at all. It calls `input()` directly, not
`confirm()` — `args.skip_conf` is never referenced anywhere in this block (confirmed: grepped
the block, no `skip_conf`/`args.skip_conf` token present). Records
`results.step("podl_fi_box_remote", "OK"|"FAIL", ...)` on both paths.

### 3) `-s` does not skip it — PASS, both variants, live

- `itl_software_update.py -t s4tc-v3.11 -v vft-5.4.3 --dry -s < /dev/null`:
  ```
  >> Press Enter ONLY once the PoDL FI Box is set to REMOTE... No interactive terminal available to confirm the PoDL FI Box switch — aborting rather than bypassing it.
  ```
  **exit 1**, zero `"Phase 1"`/`"Applying"` lines anywhere in the output (grepped, 0 matches) —
  confirms it never reaches Phase 1/PoDL.
- `itl_software_update.py -t s4tc-v3.11 -v vft-5.4.3 < /dev/null` (no `-s`, no `--dry`): **same
  abort, same message, exit 1**, same zero Phase-1/PoDL output. Proves the gate fires
  identically regardless of `-s`/`--dry` — it's genuinely unconditional, not accidentally tied
  to either flag.

### 4) Enter passes the gate — PASS, isolated safely (method below)

**Isolation method:** built a small driver script that imports the real, unmodified
`itl_software_update` module and monkeypatches exactly one thing —
`itl_software_update.load_hardware_config` (the very next real call after the gate) — to raise a
distinct `GateReachedSentinel` exception the instant it's invoked, before it does anything (not
even the harmless local YAML read it would normally do). Also wrapped `Results.step` (calling
the real implementation, just also recording every call into a local list) so the step could be
inspected without touching any other behavior. Fed `printf '\n'` as real stdin via a pipe.
```
>> Press Enter ONLY once the PoDL FI Box is set to REMOTE... [  OK  ]  PoDL FI Box set to REMOTE (operator-confirmed)

=== RESULT ===
outcome: SENTINEL (expected): load_hardware_config called with lab_name='itl1', pilot_config='inhabited' -- gate was passed, stopping here
recorded steps so far: [{'name': 'podl_fi_box_remote', 'status': 'OK', 'detail': 'operator confirmed LOCAL->REMOTE'}]
```
This proves: the newline was consumed (no `EOFError`), the `OK` step was recorded, `status_line`
printed, and execution advanced to exactly one line past the gate — where my sentinel caught it
before any real `podl_launcher_client`/VeriStand/act call could ever fire. Nothing beyond the
gate ran for real.

**Also confirmed via the existing full mock-drive harness** (`podl`/`ping`/`switch_network_mode`
mocked, everything else real, same as prior passes' `itl_software_update.py --dry` verification):
fed `printf '\n'`, the run proceeded past the gate into `Phase 1 — Emulators` and completed
end-to-end normally, with `[ OK ] podl_fi_box_remote — operator confirmed LOCAL->REMOTE` in the
final Summary table — a second, independent confirmation that Enter genuinely unblocks the rest
of the flow, not just the sentinel-truncated path above.

### 5) `podl_fi_box_remote` step in the results JSON / summary — PASS for OK, **one nuance worth flagging for FAIL**

- **OK case** (full mock-drive run above, completed to `results.write()`): confirmed directly in
  `itl_results_latest.json` — `{"name": "podl_fi_box_remote", "status": "OK", "detail":
  "operator confirmed LOCAL->REMOTE"}` present, exactly as expected.
- **FAIL case**: the step **is recorded in memory** (confirmed via a second isolated driver that
  wraps both `Results.step` and `Results.write`, run with `< /dev/null`): `recorded steps:
  [{'name': 'podl_fi_box_remote', 'status': 'FAIL', 'detail': 'no interactive stdin to confirm
  LOCAL->REMOTE'}]`, `exit_code: 1` — **but `Results.write()` is called 0 times**. Reading the
  code confirms why: the `except EOFError:` branch calls `sys.exit(1)` directly, which happens
  **before** `results.finalize(log_path)` / `results.write(...)` (both much later, at the very
  end of `main()`). **No results JSON file is ever produced for the abort/FAIL path** — only the
  console output (and the in-memory step, which is never persisted) shows the FAIL. Confirmed
  independently by file-mtime: `itl_results_latest.json`'s mtime stayed unchanged across both
  `< /dev/null` abort runs in item 3.

This isn't a functional bug relative to what the commit set out to do (the gate does correctly
block/abort either way, which is the safety property that matters) — but it does mean nothing
downstream (a dashboard, a log scraper, `worker.py`'s `/run-update` response) that reads the
results JSON will ever see *why* a run aborted at this gate — only the console/log output would
show it. Worth a decision on whether that's acceptable or whether the `FAIL` path should also
call `results.write()` before exiting.

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` both files | **PASS** |
| 2. Placement (after banner, before hardware load) + mechanism (`input()`, ignores `skip_conf`) | **PASS** |
| 3. `-s` doesn't skip it, neither does `--dry`, both live, both abort exit 1 before Phase 1 | **PASS** |
| 4. Enter passes the gate — isolated via sentinel-raising `load_hardware_config` stub + real stdin | **PASS** |
| 5. Step recorded + persisted (OK) / recorded but never persisted (FAIL, `results.write()` never reached) | **PASS**, with the persistence nuance flagged above |

No script changes made. No real PoDL/VeriStand/act call fired in any test. Nothing pushed.

**NEED:**
- A decision on whether the `FAIL` (no-tty) path should also persist a results JSON (currently
  it doesn't — `Results.write()` is never reached before `sys.exit(1)`) — not blocking, just
  worth confirming is intentional.
- Standing items from prior passes, unrelated: `switch_network_mode()` dry-run awareness
  decision still pending; scitl1's real ams-update failure mode still needs a supervised run to
  diagnose; the scitl2 HRR `.144.162` unreachability + "which PDIF snapshot shows v3.08" open
  questions from the prior investigation.


## 2026-09-12 — READ-ONLY investigation (Rashad-authorized): why scitl2 HRRs report data-relay=s4tc-v3.08/vft-6.1.0 despite the Sep 11 v3.11 update

Scitl2 only. Auth mechanism reused exactly as `reboot_hrrs()`/`hrr-app-update` do: `HRRPASS` read
from scitl2's own `.env` on the maint PC, exported as `SSHPASS`, `ssh -o
PreferredAuthentications=password -o PubkeyAuthentication=no ... hrr@<host>` — password never
printed, presence-checked only (`PRESENT (non-empty)`). Every command on the HRRs was
`cat`/`ls`/`grep`/`kubectl get`/`kubectl describe`/`systemctl list-timers`/`crontab -l`/`ping`.
**No `kubectl apply/delete/patch/rollout`, no `sed -i`, no `cp`, no reboots, no `hrr-app-update`
run.** Nothing pushed, nothing mutated anywhere.

### ⚠️ Important clarification first: my own `pdif_snapshot()` runs (from the two live tests
earlier today) **do not report HRR FSDR/VFT-Bridge versions at all**

Re-checked the output of both real `act snapshot` runs I did on scitl2 earlier today
(`cadadb71-...`, `8e49be6a-...`): every discovered HRR device (`.144.160` ×2, `.145.160`) was
logged `PDIF values: ... - Skipped(NotZynq), 0 instance(s)` — the generic Zynq-hardware PDIF
discovery `act snapshot` performs explicitly **skips** these HRR hosts (they're Linux/k8s boxes,
not Zynq boards) and never extracts a `data-relay`/`vft-bridge` tag through that path at all.
**This means "today's PDIF snapshot" showing `v3.08`/`vft-6.1.0` is not something my
`pdif_snapshot()` verification runs could have produced or can directly reproduce** — it must be
coming from a different report/view (ACT Central's PDIF Workbench UI, or a separate HRR-specific
version-query path) than the `act snapshot` command I've spent today verifying. Worth getting
the exact URL/report Rashad is looking at to close this out with certainty — noted as the
biggest open question below.

### 1) Current `kustomize_template.yaml` + backup history

**`.144.160`** — current file (grepped `image:` lines):
```
free_standing_data_relay_plugin:s4tc-v3.11
...
bridge:vft-6.1.1
```
**Currently pinned to v3.11/vft-6.1.1 — matches the Sep 11 update, not reverted.**
`ls -la` on the directory shows the active `kustomize_template.yaml` has mtime **Sep 12 02:24**
(UTC) — identical to the last backup filename's embedded timestamp,
`kustomize_template.yaml_2026-09-11-19:24:16` (19:24 PDT = 02:24 UTC — exactly the Sep 11 update
event). **No file activity on the active config since the update** — nothing has touched it
since.

**`.145.160`** — same check: current file also shows `free_standing_data_relay_plugin:s4tc-v3.11`
(data-relay-only host, no vft-bridge line, correctly).

### 2) Live running pods

| Host | Namespace | Pod | Image (live) | Created | Restarts | Currently stable since |
|---|---|---|---|---|---|---|
| `.144.160` | `joby-data-relay` | `data-relay-bddd8859c-ndhdt` | **`...free_standing_data_relay_plugin:s4tc-v3.11`** | `2026-09-12T02:24:28Z` (= update time) | 3 | `02:44:25Z` |
| `.144.160` | `joby-vft-bridge` | `vft-bridge-0` | (namespace confirmed reachable, `1/1 Running`, AGE 6h2m, 2 restarts) | ≈ same | 2 | — |
| `.145.160` | `joby-data-relay` | `data-relay-db7887bf8-s7cpj` | **`...free_standing_data_relay_plugin:s4tc-v3.11`** | `2026-09-12T02:25:41Z` | 8 | `08:09:56Z` (last restart `07:56:50Z`, ~30 min before this check) |

**Both reachable HRRs are running v3.11 right now — matching the Sep 11 update exactly, on-disk
config and live pod both agree.** No revert visible on either.

### 3) GitOps reconciler / scheduled re-apply — **none found**

On `.144.160`: no `flux`/`argocd` namespaces or API resources (`kubectl get ns` /
`kubectl api-resources` grepped for `flux|argo|kustomization|gitrepository` — zero matches).
`systemctl list-timers --all` shows only stock Ubuntu maintenance timers (`apt-daily`,
`fwupd-refresh`, `logrotate`, `fstrim`, `man-db`, etc.) — nothing HRR/deploy/sync-related.
`crontab -l` (both `hrr` and `root`) — **no crontab for either user**. Nothing here could revert
or re-apply the kustomize config on a schedule.

### 4) `.144.162` — **currently unreachable**, the one open thread

`ssh hrr@192.168.144.162`: **`No route to host`**. `ping`: **100% loss, "Destination Host
Unreachable"** from the maint PC's own interface. `ip neigh`/`arp -n`: **`INCOMPLETE`** — the
maint PC can't even get an ARP reply on the directly-connected subnet. This is an L2/host-down
signal, not an application-level issue — **I could not inspect its current
`kustomize_template.yaml` or running pods at all.**

**But** — read the Sep 11 update log (`software_update_s4tc-v3.11_2026-09-11_18-15-55.log`,
lines 162041–162090) for `.144.162` specifically, and it complicates the easy story:
- Its **pre-update** data-relay tag was `s4tc-v3-b278` (a nightly build tag, not literally
  `s4tc-v3.08`).
- Its **vft-bridge was already `vft-6.1.1` before this update even started** (`Skipping update
  of vft-bridge... The requested version (vft-6.1.1) is already configured`) — **it was never
  recently on `vft-6.1.0`** either.
- The update *did* proceed and verified: `data-relay:...s4tc-v3.11: Running`,
  `vft-bridge:...vft-6.1.1: Running`, then `[ OK ] HRR 192.168.144.162 (fsdr s4tc-v3.11, vft
  vft-6.1.1)`, followed by a reboot that the log confirms came back reachable 49s later
  (`HRR all reachable after 49s`).

So `.144.162` was fully, successfully updated and confirmed-reachable as of the Sep 11 run — its
going offline is something that happened **later**, and even its pre-update history doesn't
literally match `v3.08`/`6.1.0`.

### Timing correlation

| Event | Time (UTC) |
|---|---|
| Update / sed-patch / kubectl apply (all 3 HRRs) | ~2026-09-11 19:24–19:26 PDT (= Sep 12 02:24–02:26 UTC) |
| Reboots issued, all 3 confirmed reachable | 49s after, same window |
| `.144.160` data-relay pod created | `02:24:28Z` — same window, consistent |
| `.145.160` data-relay pod created | `02:25:41Z` — same window, consistent |
| Both pods' last restart | `.144.160`: none recent (stable since `02:44:25Z`); `.145.160`: `07:56:50Z` (this morning, ~5.5h after creation) |
| This investigation | `.145.160.160` checked ~`08:26–08:30` UTC |
| `.144.162` reachability | Confirmed reachable ~49s post-reboot on Sep 11; **unreachable now** (Sep 12 ~08:xx UTC) — no evidence of exactly when in between it dropped |

No revert timestamp exists anywhere on the two reachable hosts — their config/pod state has been
consistent with v3.11 since the moment of the update, with no intervening change.

### Root cause — top candidate, and what would confirm it

**I could not find any evidence of an actual rollback on the two HRRs I could fully inspect** —
their on-disk kustomize config and live running pods both agree, both correctly on v3.11/6.1.1,
with no GitOps/cron mechanism present that could have reverted and reapplied anything. **The
`pdif_snapshot()`/`act snapshot` mechanism I've been verifying today does not read HRR
versions at all** (confirmed live — every HRR is `Skipped(NotZynq)`), so whatever "today's PDIF
snapshot" the report references is a different data source than anything I have direct access
to reproduce.

**Top candidate:** `.144.162` is the one HRR that (a) I cannot currently inspect at all (offline,
L2-level unreachable) and (b) is the *only* one of the three not independently re-verified by me
just now as correctly running v3.11 — but its own update-log history argues against it being a
clean match for "v3.08/6.1.0" either (its pre-update tags were `s4tc-v3-b278`/`vft-6.1.1`, not
literally `v3.08`/`6.1.0`).

**What would confirm/refute it:**
1. Find out why `.144.162` is offline (physical/network check — beyond what's reachable from
   this dev box or the maint PC) — once it's back, re-run the same read-only checks against it
   that I ran against `.144.160`/`.145.160` above.
2. **Get the exact report/URL "today's PDIF snapshot" refers to** — since my own `act snapshot`
   runs demonstrably don't carry HRR version fields, whatever does show `v3.08`/`6.1.0` is reading
   from somewhere else (ACT Central's own UI/DB, a different discovery job, or a cached/stale
   record) — identifying that source is the single fastest way to actually explain the `v3.08`
   number, since none of the 3 real HRRs' recent history matches it literally.
3. If that other source turns out to be reading a snapshot **older** than Sep 11's update (e.g.
   a stale ACT Central record never refreshed because the live discovery path skips these
   devices, per point 1's finding), that alone would fully explain it — no rollback ever
   happened, the displayed number was just never live-updated in the first place.

### Bottom line

| Check | Result |
|---|---|
| `.144.160` on-disk config | **v3.11/6.1.1 — matches update, unreverted** |
| `.144.160` live pods (data-relay + vft-bridge) | **v3.11/6.1.1 — Running, matches update** |
| `.145.160` on-disk config | **v3.11 — matches update, unreverted** |
| `.145.160` live pod (data-relay) | **v3.11 — Running, matches update** |
| GitOps reconciler / cron revert mechanism | **None found** |
| `.144.162` | **Currently unreachable (L2/ARP level) — could not inspect; its pre-update history doesn't literally match v3.08/6.1.0 either** |
| `pdif_snapshot()`/`act snapshot` reporting HRR versions | **It doesn't — confirmed live, HRRs are `Skipped(NotZynq)`** |

No script/config changes made anywhere. No HRR mutated. Nothing pushed.

**NEED:**
- **The exact "today's PDIF snapshot" report/URL** — this is the single blocker to fully closing
  this out, since it's evidently not sourced from the `act snapshot` command I've been
  verifying/running all day.
- Physical/network-level attention to `.144.162` — it's genuinely offline right now, unrelated
  to (or at least not yet provably related to) the version-drift question.
- Standing items from prior passes, unrelated: `switch_network_mode()` dry-run awareness
  decision still pending; scitl1's real ams-update failure mode still needs a supervised run to
  diagnose.


## 2026-09-12 — **LIVE RUN #2 (Rashad-authorized)**: pdif_snapshot on scitl2, explicit `build_tag=s4tc-v3.11` — **SUCCESS, real ACT Central snapshot created**

Second real, non-dry execution of the `pdif_snapshot()` chain (commit `22920d8`), scitl2 only,
`build_tag` supplied explicitly this time (no launcher-status derivation needed). Coordinated
with lab-project-manager before and after (scitl2 IDLE, no `software_update.py`/`run_itl.py`
process running, confirmed live). Same method as the first live run: captured the **literal**
command via a monkeypatched (capture-only) call to the real `pdif_snapshot()` function with
`lab_name='scitl2'`, `build_tag='s4tc-v3.11'` — never hand-typed — then piped it via stdin to
`bash -l` over SSH (avoids the SSH argument-rejoining quoting trap hit on the very first attempt
last time).

**Tag / description used:** `-t scitl2 -d 'scitl2 snapshot for s4tc-v3.11'` — confirmed
byte-for-byte from the captured real-function output before running anything.

**Exact command executed:**
```
source ~/svops/bin/activate && SVOPS_DIR=$([ -d ~/SVOps ] && echo ~/SVOps || echo ~/Joby/SVOps) && cd "$SVOPS_DIR" && git checkout develop && git pull && act start && act snapshot -t scitl2 -d 'scitl2 snapshot for s4tc-v3.11'
```

### Per-step results

| Step | Result |
|---|---|
| `SVOPS_DIR` resolution | **PASS** — `~/SVOps` again (`Already on 'develop'` — same checkout as run #1) |
| `git checkout develop` | **PASS** — `Already on 'develop'. Your branch is up to date with 'origin/develop'.` |
| `git pull` | **PASS** — `Already up to date.` (no new commits landed since run #1 minutes earlier — expected) |
| `act start` | **PASS** — same clean stop/remove/restart cycle as run #1 (same 2 harmless pre-existing env-var warnings, unrelated) |
| `act snapshot` | **PASS** — discovered the same 3 devices (`192.168.144.160` ×2, `192.168.145.160`, all `Skipped(NotZynq)`, expected), **`Snapshot created: 8e49be6a-c525-4901-a66f-0f0b91a70bab (3 devices)`** |
| Exit code | **PASS — exit 0** |

### Snapshot URL

**`http://go/snapshots/8e49be6a-c525-4901-a66f-0f0b91a70bab`**

### Post-run confirmation

- `~/SVOps` on scitl2: `develop` @ `8ef478e` (same commit as run #1 — consistent, nothing else
  landed on `develop` in between).
- `~/Joby/SVOps`: **still untouched**, still `feature/S4TC-92149` — isolation holds on a repeat
  run too.
- No other lab touched. Nothing pushed.

### Bottom line

Second live run, full success, real ACT Central snapshot persisted:
**http://go/snapshots/8e49be6a-c525-4901-a66f-0f0b91a70bab** — `tag=scitl2`,
`description='scitl2 snapshot for s4tc-v3.11'`.

**NEED:** none. Standing items from prior passes, unrelated: `switch_network_mode()` dry-run
awareness decision still pending; scitl1's real ams-update failure mode still needs a supervised
run to diagnose.


## 2026-09-12 — **LIVE RUN (Rashad-authorized)**: pdif_snapshot workflow, real scitl2 maint PC — **SUCCESS, real ACT Central snapshot created**

First real, non-dry execution of the `pdif_snapshot()` chain (commit `22920d8`), on scitl2 only,
as explicitly authorized. Coordinated with lab-project-manager before and after (scitl2 IDLE, no
`software_update.py`/`run_itl.py` process running, confirmed live). Ran the **literal** command
`pdif_snapshot()` builds — captured via a monkeypatched (capture-only) call to the real function
with `lab_name='scitl2'`/`build_tag` filled in, never hand-typed/reimplemented — over SSH on
`itl.service@10.1.187.202`, fed via stdin to `bash -l` (avoids SSH's argument-rejoining quoting
trap that corrupted a first attempt via `bash -lc "$INNER"`).

**Resolved tag / build_tag used:**
- `tag = scitl2`, confirmed via `resolve_snapshot_tag()` against `lab_configs/scitl2/software_update_config_inhabited.yaml` (same result as every prior pass).
- `build_tag`: the launcher-status derivation command
  (`SimController().launcher_status().tag`) **errored** on scitl2's maint PC — `ConnectionError:
  ... 127.0.0.1:8500 ... Connection refused` (the sim-daemon API it queries isn't reachable from
  the maint PC context I ran it in) — so, per the explicit fallback instruction, used
  **`build_tag = "manual-test-20260912"`**. (For context only, not used as the value:
  lab-project-manager's most recent fleet report separately lists scitl2's actual currently
  loaded build as `s4tc-v3-b278` — the launcher-status query itself, not that report, was the
  specified source, and it failed as described.)

**Exact command executed** (one `bash -l` chain, fed via stdin):
```
source ~/svops/bin/activate && SVOPS_DIR=$([ -d ~/SVOps ] && echo ~/SVOps || echo ~/Joby/SVOps) && cd "$SVOPS_DIR" && git checkout develop && git pull && act start && act snapshot -t scitl2 -d 'scitl2 snapshot for manual-test-20260912'
```

### Per-step results

| Step | Result |
|---|---|
| 1. `SVOPS_DIR` resolution | **PASS** — resolved to `~/SVOps` (confirmed both by the `git checkout`/`pull` output shape — "Already on 'develop'", not a branch switch — and by a separate, direct read-only echo afterward: `SVOPS_DIR would resolve to: /home/itl.service/SVOps`) |
| 2. `git checkout develop` | **PASS** — `Already on 'develop'. Your branch is up to date with 'origin/develop'.` |
| 2. `git pull` | **PASS** — real fast-forward `b81727d..8ef478e`, 14 files changed (503 insertions, 60 deletions) — confirmed post-run: `~/SVOps` now at `8ef478e`, branch `develop` |
| 3. `act start` | **PASS** — stopped/removed the old `act_local_api` container, restarted (two harmless pre-existing warnings: `USERNAME`/`ACT_LOG_PATH` env vars not set — unrelated to this chain) |
| 4. `act snapshot` | **PASS** — `Creating snapshot...`, discovered 3 devices (`192.168.144.160` ×2, `192.168.145.160`, all `Skipped(NotZynq)` — expected, these are HRR hosts not Zynq LRUs), **`Snapshot created: cadadb71-9927-4509-9422-3db05b0a8e37 (3 devices)`** |
| 5. Exit code | **PASS — exit 0**, full chain succeeded in order, no step skipped or failed |

### Snapshot URL

**`http://go/snapshots/cadadb71-9927-4509-9422-3db05b0a8e37`**

### Side-effect confirmation (read-only checks after the run)

- `~/SVOps` on scitl2: now `develop` @ `8ef478e` — the real, intended update.
- `~/Joby/SVOps` on scitl2: **untouched**, still on `feature/S4TC-92149` — confirms the
  single-dir-resolve design (`22920d8`) did exactly what it was built to do: update the
  `~/SVOps` checkout only, leave the feature-branch checkout on `~/Joby/SVOps` alone.
- No other lab touched. Nothing pushed (this is a live-host git checkout/pull + ACT Central
  write, not a repo commit in `lab-automation` itself).

### Bottom line

**Full success.** Every step of the real `pdif_snapshot()` chain executed in order, on the real
scitl2 maint PC, exactly matching the byte-for-byte command the shared engine builds. A real,
persisted PDIF snapshot now exists in ACT Central for scitl2:
**http://go/snapshots/cadadb71-9927-4509-9422-3db05b0a8e37**

**NEED:** none — this closes out the multi-pass `pdif_snapshot()` verification arc (spec →
re-scope → both-checkouts → single-dir-resolve → this live confirmation). Standing items from
prior passes, unrelated: `switch_network_mode()` dry-run awareness decision still pending;
scitl1's real ams-update failure mode still needs a supervised run to diagnose.


## 2026-09-12 — commit `22920d8` (pdif_snapshot: single-dir resolve, prefer `~/SVOps`) — **PASS on all 4**

Supersedes `447d304` (the both-checkouts loop, passed last turn). Rashad's final call: don't
touch both checkouts — resolve to one, prefer `~/SVOps` (the develop-tracking one on our maint
PCs), fall back to `~/Joby/SVOps` only if `~/SVOps` is absent. Applied directly by Xavi (dev
session still down) — independently re-verified, not re-checking Xavi's own stub run.
Read-only/mocked throughout; **no real hardware run** (explicitly told to ignore the autosuggest
about a live scitl2 run — not authorized).

### 1) `py_compile` — PASS
Both files compile clean.

### 2) Inner-string structure, both-checkouts loop fully gone — PASS

`grep -n "for d in\|SNAP_DIR" software_update.py` → **0 matches** — the `447d304` loop
construct is completely gone, no residue. Captured (via monkeypatch, never executed) the live
`inner` string:
```
source ~/svops/bin/activate && SVOPS_DIR=$([ -d ~/SVOps ] && echo ~/SVOps || echo ~/Joby/SVOps) && cd "$SVOPS_DIR" && git checkout develop && git pull && act start && act snapshot -t itl -d 'itl snapshot for s4tc-v3-b278'
```
- Single-dir `SVOPS_DIR` resolver, `~/SVOps` preferred, `~/Joby/SVOps` fallback — mirrors
  `act_update()`'s `JOBY_DIR` idiom exactly, as claimed.
- `cd "$SVOPS_DIR" && git checkout develop && git pull && act start && act snapshot` — one flat
  `&&` chain, no braces/loop.
- `-t`/`-d` still built via `shlex.quote()` (description correctly single-quoted).
- Description confirmed **lowercase**: `'itl snapshot for s4tc-v3-b278'`.
- `timeout=240` unchanged.
- SKIP-under-`--dry` and WARN-not-FAIL structure (the `try`/`except` + `if proc.returncode == 0`
  branching) untouched by this diff — confirmed via the diff itself (only the `inner` string
  construction changed).

### 3) `--dry` → SKIP, zero `subprocess.run` calls, both scripts — PASS

- `itl_software_update.py --dry` (mock-driven harness): `PDIF Snapshot` → `Dry-run — skipping
  PDIF snapshot.` / `[ SKIP ] PDIF snapshot`.
- `software_update.py`'s `pdif_snapshot()` called directly, `dry_run=True`, `subprocess.run`
  stubbed to raise if ever called: `SKIP, "dry-run"` recorded, **0 calls**.

### 4) Stub logic (real captured inner string, temp dirs, stub `git`/`act`) — PASS, all 4 cases

Ran the **literal captured `inner` string** (not a re-implementation) via `bash -lc` with `HOME`
overridden to 4 synthetic homes:

| Case | Setup | Result |
|---|---|---|
| (a) both present | `~/SVOps` + `~/Joby/SVOps` both exist | **Picks `~/SVOps`** (confirmed by `pwd` in the stub log — `checkout`/`pull`/`act start`/`act snapshot` all ran there, `~/Joby/SVOps` never touched at all) — exit 0 |
| (b) only `~/SVOps` | | Picks it — exit 0 |
| (c) only `~/Joby/SVOps` | | Correctly falls back to it (git/act all ran there) — exit 0 |
| (d) neither present | | `SVOPS_DIR` still resolves to a (non-existent) path — the `$([ -d ~/SVOps ] && echo ~/SVOps || echo ~/Joby/SVOps)` substitution always produces *some* string, it doesn't check the fallback path exists either — but `cd "$SVOPS_DIR"` then genuinely **fails** (`No such file or directory`), and the `&&` chain **short-circuits right there**: `git`/`act` are **never invoked** (stub log empty, 0 calls). **Exit code 1.** |

**One correction to the task's own phrasing on (d):** the ask described this case as "git/act
still get called with an empty `cd` target so the chain fails" — that's not quite what happens
mechanically: `cd` to a non-existent path fails on its own (exit 1) and the `&&` chain stops
*before* `git checkout` ever runs — `git`/`act` are **not** invoked at all in this case (better
than the described mechanism, not worse). Either way, the practical outcome the task cares about
holds: **a non-zero exit (1)**, which the unchanged `if proc.returncode == 0: ... else: WARN`
branching maps to `WARN` + `add_warning`, never `"FAIL"`/`add_failure` — confirmed by the
unmodified surrounding code (this commit didn't touch that branching at all) and by the
WARN-path testing already done against `1dee6bc`/`447d304` for other non-zero-exit causes (same
code path, same guarantee, exit code doesn't change which branch is taken).

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` both files | **PASS** |
| 2. Inner structure — single-dir resolve, prefer `~/SVOps`, loop construct fully gone, quote/lowercase/timeout intact | **PASS** |
| 3. `--dry` SKIP, 0 `subprocess.run` calls, both scripts | **PASS** |
| 4. Stub logic: (a) both→`~/SVOps`, (b) only-`~/SVOps`, (c) only-`~/Joby/SVOps`→fallback, (d) neither→non-zero exit, no git/act calls, maps to WARN | **PASS**, all 4 |

No script changes made. No real `git`/`act` operations executed on any real host or repo — all
4 shape checks used synthetic temp directories with stub `git`/`act` binaries; SKIP/command-
capture checks used monkeypatched `subprocess.run` that never executes the real command. No
hardware run attempted, per instruction. Nothing pushed.

**NEED:**
- Explicit authorization still required before any real end-to-end run of this chain on
  hardware — unchanged from every prior pass on this feature.
- Standing items, unrelated: `switch_network_mode()` dry-run awareness decision; scitl1's real
  ams-update failure mode still needs a supervised run to diagnose.


## 2026-09-12 — commit `447d304` (pdif_snapshot: put every SVOps checkout on develop, then snapshot) — **PASS on all 4**

Follow-up to my `4ea4126` finding (scitl2 has two live SVOps checkouts, the old resolver picked
the non-`develop` one). This commit replaces "pick one" with "update every checkout that exists,
snapshot from whichever was updated last." Applied directly by Xavi (developer session still
down) — independently verified, not re-checking Xavi's own stub run. All local/read-only; **no
real snapshot run, no push.**

### 1) `py_compile` — PASS
`software_update.py` + `itl_software_update.py` both compile clean.

### 2) `--dry` → SKIP, zero `subprocess.run` calls, both scripts — PASS

- `itl_software_update.py --dry` (mock-driven harness): `PDIF Snapshot` section →
  `Dry-run — skipping PDIF snapshot.` / `[ SKIP ] PDIF snapshot`.
- `software_update.py`'s `pdif_snapshot()` called directly, `dry_run=True`, `subprocess.run`
  stubbed to **raise if ever called**: `SKIP, "dry-run"` recorded, **0 calls**.

### 3) Inner-string structure — PASS, confirmed both by source read and a captured live string

Captured (via monkeypatch, never executed) the exact `inner` string for `tag='itl'`:
```
source ~/svops/bin/activate && { SNAP_DIR=; for d in ~/SVOps ~/Joby/SVOps; do [ -d "$d/.git" ] || continue; ( cd "$d" && git checkout develop && git pull ) && SNAP_DIR="$d"; done; [ -n "$SNAP_DIR" ] || { echo "pdif_snapshot: no SVOps checkout could be put on develop" >&2; exit 3; }; cd "$SNAP_DIR" && act start && act snapshot -t itl -d 'itl snapshot for s4tc-v3-b278'; }
```
All required elements confirmed present, individually checked by substring match:
- `for d in ~/SVOps ~/Joby/SVOps` — loops both candidates
- `[ -d "$d/.git" ] || continue` — skips a missing candidate
- `( cd "$d" && git checkout develop && git pull ) && SNAP_DIR="$d"` — updates each *present*
  checkout in a subshell (so a failed `cd`/checkout/pull can't leave the outer shell's cwd
  wrong), only advances `SNAP_DIR` on success
- `[ -n "$SNAP_DIR" ] || { ...; exit 3; }` — WARN-exits (non-zero) only if **no** checkout could
  be updated
- `cd "$SNAP_DIR" && act start && act snapshot ...` — snapshot runs from the last-updated dir
- `-t`/`-d` still built via `shlex.quote()` (confirmed in source, unchanged from prior commits)
- Description confirmed lowercase: `'itl snapshot for s4tc-v3-b278'`
- `timeout=240` unchanged

### 4) Logic check with real stubs (fake `git`/`act` on `PATH`, real temp dirs, real `bash -lc`) — PASS, all 3 required cases + 1 bonus

Built stub `git`/`act` executables (log every invocation + cwd, configurable exit code) and 3
synthetic `$HOME`s, ran the **literal captured `inner` string** (not a re-implementation) via
`bash -lc` with `HOME` overridden:

| Case | Setup | Result |
|---|---|---|
| (a) both `~/SVOps` and `~/Joby/SVOps` present | both have `.git/` | **Both updated** (`checkout develop` + `pull` logged in both dirs' own `pwd`), `act start`/`act snapshot` run from `~/Joby/SVOps` (the last one in loop order) — **exit 0** |
| (b) only `~/SVOps` present | no `Joby/SVOps` at all | `~/Joby/SVOps` correctly `continue`d (no git calls logged for it), `~/SVOps` updated, snapshot runs from `~/SVOps` — **exit 0**. This is exactly the itl1 shape (no `~/Joby/SVOps`) that the old single-pick resolver would have handled fine too, but now via the tolerant loop |
| (c) neither present | no `.git` anywhere | `pdif_snapshot: no SVOps checkout could be put on develop` printed to stderr, **exit 3**, **zero** `git`/`act` calls logged — confirms this maps to `WARN` (non-zero exit), never blocks silently |
| **Bonus** (not explicitly asked, added for rigor): both present, `~/SVOps`'s `git checkout` forced to fail (exit 1) | | `~/SVOps` correctly **not** set as `SNAP_DIR` (no `pull` call logged for it — the `&&` short-circuited), loop **continued to `~/Joby/SVOps`** anyway (checkout+pull both succeed there), snapshot ran from `~/Joby/SVOps` — **exit 0**. Confirms the loop is tolerant of a *failed* update on one candidate, not just a *missing* one — directly resolves the `4ea4126` finding (scitl2's non-`develop` `~/Joby/SVOps` no longer determines the outcome on its own; if it ever fails to update, `~/SVOps` — already clean-on-`develop` there — still gets tried and would still produce a snapshot) |

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` both files | **PASS** |
| 2. `--dry` SKIP, 0 `subprocess.run` calls, both scripts | **PASS** |
| 3. Inner-string structure (skip/update-each/`SNAP_DIR`/exit-3/quote/lowercase) | **PASS** |
| 4. Logic with real stubs: (a) both, (b) only `~/SVOps`, (c) neither, + bonus partial-failure tolerance | **PASS**, all 4 |

No script changes made. No real `git checkout`/`pull`/`act start`/`act snapshot` executed on any
real host or real repo — all logic verified against synthetic temp directories with stub
`git`/`act` binaries, or via monkeypatched `subprocess.run` that never executes the real
command. Nothing pushed.

**NEED:**
- This directly addresses the `4ea4126` scitl2 finding (idiom picking the non-`develop`
  checkout) — recommend re-confirming on the real scitl2 host once a real end-to-end run is
  authorized, to see which dir actually ends up as `SNAP_DIR` there in practice (my loop-order
  logic check above predicts `~/Joby/SVOps`, same as before, but now `~/SVOps` updates too and
  would act as a fallback if `~/Joby/SVOps`'s checkout/pull ever fails).
- Explicit authorization still required before any real end-to-end run of this chain on
  hardware — unchanged from prior passes.
- Standing items, unrelated: `switch_network_mode()` dry-run awareness decision; scitl1's real
  ams-update failure mode still needs a supervised run to diagnose.


## 2026-09-12 — commit `4ea4126` (pdif_snapshot: lowercase desc + per-PC SVOps resolver) + live discovery — **PASS 1-5**, one real discovery finding on scitl2

Applied directly by Xavi (developer session down) — independent verification carries extra
weight here, per the request. All local/read-only; **no real snapshot run, no push.**

**Resolves my own earlier flag:** the "uncommitted `180→240` timeout drift" I noted in my prior
pass is this exact commit landing shortly after — confirmed via `git show 4ea4126` (the diff
includes that same timeout bump). Not stray drift, just this commit arriving mid-session.

### 1) `py_compile` — PASS
`software_update.py` + `itl_software_update.py` both compile clean.

### 2) `SVOPS_REPO` gone — PASS
`grep -rn "SVOPS_REPO" . --include="*.py"` → **0 matches**, anywhere. Replaced by the in-subshell
`SVOPS_DIR` resolver, confirmed present at the right spot in `pdif_snapshot()`.

### 3) Built command well-formed — PASS

Captured (never executed) the real `inner` string for `tag='itl'`, `build_tag='s4tc-v3-b278'`:
```
source ~/svops/bin/activate && SVOPS_DIR=$([ -d ~/Joby/SVOps ] && echo ~/Joby/SVOps || echo ~/SVOps) && cd "$SVOPS_DIR" && git checkout develop && git pull && act start && act snapshot -t itl -d 'itl snapshot for s4tc-v3-b278'
```
- `source ~/svops/bin/activate` present and unchanged ✓
- `SVOPS_DIR` resolver present, mirrors `act_update()`'s `JOBY_DIR` idiom exactly ✓
- `cd "$SVOPS_DIR"` (quoted) ✓
- `git checkout develop && git pull && act start` all present, in order ✓
- `-t`/`-d` both still built via `shlex.quote()` (confirmed in source; `shlex.quote('itl')` →
  `'itl'` unquoted since it has no special chars — expected, still passed through the function,
  not a regression; `shlex.quote('itl snapshot for s4tc-v3-b278')` → correctly single-quoted)
- **Description is lowercase**: `'itl snapshot for s4tc-v3-b278'` confirmed (`"Snapshot for"`
  capitalized form absent)
- `timeout=240` on the captured `subprocess.run` call, matching the diff

### 4) `--dry` → SKIP, no subshell built — PASS, both scripts

- `itl_software_update.py --dry` (mock-driven harness): `PDIF Snapshot` section →
  `Dry-run — skipping PDIF snapshot.` / `[ SKIP ] PDIF snapshot`, immediately before Summary.
- `software_update.py`'s `pdif_snapshot()` called directly with `dry_run=True` and
  `subprocess.run` stubbed to **raise if ever called**: 0 calls, step recorded
  `SKIP, "dry-run"`. Confirms no subshell is ever built or spawned under `--dry`, for either
  script.

### 5) `SVOPS_DIR` idiom sanity — PASS

Ran the literal resolver line under `bash -lc` against 3 synthetic `$HOME`s:
- `~/Joby/SVOps` exists → picks `~/Joby/SVOps`.
- Neither exists → falls back to `~/SVOps` (matches `act_update()`'s `JOBY_DIR` idiom, which
  also doesn't verify the fallback path actually exists).
- Only `~/SVOps` exists → picks `~/SVOps`.

All 3 branches behave exactly as intended.

### DISCOVERY — live, read-only, both real maint PCs

| Check | itl1 (`itl.service@10.21.132.202`) | scitl2 (`itl.service@10.1.187.202`) |
|---|---|---|
| `~/Joby/SVOps` | **absent** | **present**, git repo, branch **`feature/S4TC-92149`** |
| `~/SVOps` | present, git repo, branch **`develop`** | present, git repo, branch `develop` |
| `~/svops/bin/activate` | present | present |
| `act` under svops venv | resolves (`~/svops/bin/act`) | resolves (`~/svops/bin/act`) |
| **Which one the idiom selects** | `~/SVOps` (only option) — already clean, already on `develop` | **`~/Joby/SVOps`** (exists → takes precedence over `~/SVOps`) — **not** on `develop` |

**The idiom + venv assumptions hold on both PCs** — nothing is missing, `act` resolves correctly
under the svops venv on both. No "won't snapshot there at all" case found.

**⚠️ Real finding on scitl2, worth flagging:** scitl2 has **two live SVOps checkouts**
(`~/Joby/SVOps` on `feature/S4TC-92149`, and `~/SVOps` already clean-on-`develop`) — and the
`[ -d ~/Joby/SVOps ] && ... || ...` idiom **prefers the one that's on a feature branch**, not the
one already sitting on `develop`. Checked `~/Joby/SVOps`'s working tree (read-only, `git
status --short`): one untracked file (`pdif_tools/pdif_viewer.py`), no staged/unstaged changes
to tracked files — so `git checkout develop && git pull` there would very likely **succeed**
(the chain's own design already always forces `develop` regardless of starting branch, so this
isn't a crash risk) — but every `pdif_snapshot()` run on scitl2 will **silently switch
`~/Joby/SVOps` away from `feature/S4TC-92149`** as a side effect. If anyone (human or another
automation) is relying on that checkout staying on that feature branch between runs, this would
surprise them. Not a defect in `4ea4126` itself (the idiom does exactly what it says, and mirrors
`act_update()`'s existing, already-accepted `JOBY_DIR` pattern) — flagging as a real-world
consequence worth knowing about before this runs unattended on scitl2.

### Bottom line

| Item | Result |
|---|---|
| 1. `py_compile` both files | **PASS** |
| 2. `SVOPS_REPO` fully removed | **PASS** |
| 3. Built command well-formed, `shlex.quote` intact, lowercase description | **PASS** |
| 4. `--dry` SKIP, no subshell built, both scripts | **PASS** |
| 5. `SVOPS_DIR` idiom sanity (3 branches) | **PASS** |
| Discovery: idiom + venv assumptions hold on itl1 & scitl2 | **PASS** — nothing missing |
| Discovery: scitl2 has 2 SVOps checkouts, idiom picks the non-`develop` one | **⚠️ flagged, not blocking** |

No script changes made. No real snapshot run (`git checkout`/`pull`/`act start`/`act snapshot`)
executed on any host — command construction verified via monkeypatch, discovery via read-only
`ls`/`git status`/`git branch`/`command -v` only. Nothing pushed.

**NEED:**
- Awareness for whoever owns scitl2's `~/Joby/SVOps` checkout: an unattended `pdif_snapshot()`
  run there will switch it to `develop` (and pull) every time, away from
  `feature/S4TC-92149` — confirm that's acceptable, or that nothing depends on that checkout's
  current branch persisting between runs.
- Explicit authorization still required before any real end-to-end run of this chain on
  hardware — unchanged from the prior pass.
- Standing items from prior passes, unrelated: `switch_network_mode()` dry-run awareness
  decision; scitl1's real ams-update failure mode still needs a supervised run to diagnose.


## 2026-09-11 — `pdif_snapshot()` re-scoped to svops/SVOps/act chain (commit `1dee6bc`) — **PASS on (a)(b)(c)(d)**

Verified **without ever executing the real chain** — `subprocess.run` was monkeypatched to
capture-and-return, never to actually invoke `bash -lc "... git checkout develop && git pull &&
act start && act snapshot ..."`, per the explicit instruction (a real run would be a genuine
`git checkout`/`pull` write and a persisted ACT Central snapshot artifact — flagging that for
separate authorization, not doing it here).

### Diff review

`git show 1dee6bc --stat`: `software_update.py | 27 ++++++++++++++++++++------, 1 file changed` —
only this file. `git diff 81da101 1dee6bc -- itl_software_update.py` → **empty**, confirming
`itl_software_update.py` needed no changes (it just imports the same `pdif_snapshot`). Diffed
`resolve_snapshot_tag()`'s literal source text between `27cd5ba` (original) and `1dee6bc`
(current) — **identical, byte-for-byte** (`diff` returned nothing).

### (a) dry-run SKIP — PASS

`pdif_snapshot(results, hw, 'itl1', 's4tc-v3-b278', dry_run=True)`: `subprocess.run` **never
called** (0 invocations, confirmed by a call counter), step recorded `SKIP, "dry-run"`.

### Built command — byte-for-byte match to spec, confirmed independently

Captured (never executed) the exact command for `lab_name='itl1'`, `build_tag='s4tc-v3-b278'`:
```
['bash', '-lc', "source ~/svops/bin/activate && cd ~/repos/git.na.joby.aero/SVOps && git checkout develop && git pull && act start && act snapshot -t itl -d 'itl Snapshot for s4tc-v3-b278'"]
```
`timeout=180` confirmed on the captured call. Matches the spec's worked example exactly,
including the fixed description bug (`-d 'itl Snapshot for ...'`, using the resolved `tag`, not
`'itl1 Snapshot for ...'` with the raw `lab_name`).

### (b) WARN-on-failure — PASS, both failure modes, against the real `Results` class

| Case | Simulated | Step | `failures` | `warnings` | `success` after `finalize()` |
|---|---|---|---|---|---|
| Non-zero exit (bad `git checkout`) | `rc=1`, `"error: pathspec 'develop' did not match..."` | `WARN, "exit 1 (tag=itl)"` | `[]` | `["pdif snapshot exited 1: ..."]` | **`True`** |
| Exception (`TimeoutExpired`, realistic given the 180s bound — e.g. a hung `git pull`) | raises | `WARN`, full exception text | `[]` | `["pdif snapshot: Command ... timed out after 180 seconds"]` | **`True`** |

`add_failure`/`"FAIL"` never touched in either case — confirms a failure anywhere in the
`&&`-chain (venv activate, checkout, pull, `act start`, or `act snapshot` itself) surfaces
identically as a single non-zero-exit or exception, both landing on the same unconditional WARN
path.

### (c) `resolve_snapshot_tag()` unchanged — PASS

Re-ran all 8 `lab_configs/<lab>/software_update_config_*.yaml` variants against the current
function: `scitl1→scitl1, scitl2→scitl2, critl→critl, itl1→itl, mcl→mcl` — identical to the
pre-re-scope pass. Combined with the byte-for-byte source diff above, this is unchanged in both
text and behavior.

### (d) `act` resolves to `~/svops/bin/act`, parent process/env untouched — PASS, verified empirically (not just by code review)

Ran two **read-only, no-write** commands (no `git checkout`/`pull`, no `act start`/`snapshot`)
to verify this directly rather than taking the isolation guarantee on faith:
```
$ which act                                    # itl_venv activated
/home/rashad.ajward/venvs/itl_venv/bin/act
$ bash -lc "source ~/svops/bin/activate && which act && echo VIRTUAL_ENV=$VIRTUAL_ENV"
/home/rashad.ajward/svops/bin/act
VIRTUAL_ENV=/home/rashad.ajward/svops
```
Confirms `~/svops/bin/activate` resolves to a genuinely **different `act` binary** than
`itl_venv`'s, exactly matching the intent. Then, in the same (parent) shell, immediately after:
```
$ echo VIRTUAL_ENV=${VIRTUAL_ENV:-<unset>}
VIRTUAL_ENV=<unset>
$ which act
(not found)
```
confirms the parent process's own environment is **completely untouched** after the subshell
ran — expected, since `subprocess.run()` forks a genuinely separate child process; a `source`
inside that child can never mutate the parent's `os.environ`. `~/repos/git.na.joby.aero/SVOps`
confirmed present, on branch `develop`, `git status --short` clean (read-only check only).

### ⚠️ Note for the record: uncommitted working-tree drift found during this pass

While testing, `git status --short` on the shared `dev-sandbox` worktree showed `software_update.py`
as locally modified — `git diff` shows the `pdif_snapshot()` subprocess timeout was changed from
`180` to `240` (one line), **uncommitted**, not present in `1dee6bc` (confirmed via `git show
1dee6bc:software_update.py`, which still shows `180`). This is **not something I changed** — the
worktree is shared, and this looks like a concurrent in-progress edit (likely the developer's
own session iterating further). Not flagging it as a defect in `1dee6bc` (the commit under
review has `180`, exactly as documented and verified above) — just noting it so nobody is
surprised the working tree currently differs from the last commit, and so it doesn't get
mistaken for something I introduced.

### Bottom line

| Item | Result |
|---|---|
| (a) dry-run SKIP, no `subprocess.run` call | **PASS** |
| Built command byte-for-byte match to spec (incl. description-tag fix) | **PASS** |
| (b) WARN-on-failure (non-zero exit + exception), `success` stays `True` | **PASS** |
| (c) `resolve_snapshot_tag()` unchanged, 8/8 labs | **PASS** |
| (d) `act` resolves to `~/svops/bin/act`; parent env/venv untouched | **PASS** — verified empirically |

No script changes made by me. **The real chain (`git checkout`/`pull` + `act start`/`act
snapshot`) was never executed** — every check above used either a monkeypatched
capture-not-execute `subprocess.run`, or a genuinely read-only `which`/`git status` probe.
Nothing pushed.

**NEED:**
- **Explicit authorization required before any real end-to-end run** of this chain — it performs
  a real `git checkout`/`pull` on the SVOps repo and persists a real ACT Central snapshot
  artifact. Flagging to the Supervisor/Rashad, as instructed — not running it without that.
- Noting (not requesting action on) the uncommitted `180→240` timeout edit found mid-session on
  the shared worktree — surfacing it for awareness in case it wasn't intentional or gets lost.
- Standing items from prior passes, unrelated to this commit: `switch_network_mode()` dry-run
  awareness decision still pending; scitl1's real ams-update failure mode still needs a
  supervised run to diagnose.


## 2026-09-11 — Commit `81da101` re-verify, structured 1–4 (Supervisor's checklist) — **PASS on all 4**

Same commit as my prior pass (that entry has full evidence for items 1/2/4); this entry adds the
one item not yet explicitly covered (item 3) and restates the rest against this exact checklist.

### 1) VFT precedence, both scripts — **PASS**

- **(a) `-v` given → used + validated**: explicit `-v badtag` → immediate `Invalid
  --vft-bridge-tag 'badtag': ...`, exit 1, `resolve_vft_tag()` never called (the `if
  args.vft_tag:` branch validates directly). Valid explicit `-v vft-5.4.3` → used as-is, no
  `(auto-derived)` suffix (see item 3 below for the full mini-lab run).
- **(b) no `-v`, `SW_UPDATE_VFT_TAG` set → that value used**: this tier is resolved by the
  *callers* (`lab_software_update.sh`/`worker.py`) into an explicit `-v` before
  `software_update.py`/`itl_software_update.py` ever sees it — confirmed in both wrappers, see
  item 2.
- **(c) neither → `resolve_vft_tag()` runs**: confirmed live, both scripts read `resolve_vft_tag`
  from the same shared `software_update.py` function.
- **`resolve_vft_tag()` unit behavior — tested against all 5 real labs, not synthetic mocks:**

  | Lab | Result |
  |---|---|
  | `mcl` | `None` — no `vft_server` entry in `hosts.json` at all |
  | `itl1` | `vft-5.4.3` |
  | `scitl1` | `vft-6.1.3` |
  | `scitl2` | `vft-6.1.1` |
  | `critl` | **`None` — genuinely unreachable** (`Connection refused` on port 8080, live, not mocked) |

  Ran the abort path for real: `LAB_NAME=critl software_update.py -p inhabited -t s4tc-v3-b278
  -y` (no `-v`) → `No --vft-bridge-tag given and couldn't auto-derive one from the VFT server --
  pass -v/--vft-bridge-tag explicitly.`, **exit 1**, before any other output. Ran the success path
  for real too: `LAB_NAME=scitl1 ... -y` (no `-v`) → `VFT bridge: vft-6.1.3 (auto-derived)` in the
  printed banner.

### 2) Wrappers — **PASS**

- `scheduler/lab_software_update.sh`: `bash -n` clean. Extracted and ran the exact `PASS_ARGS`
  construction logic: `SW_UPDATE_VFT_TAG` unset → prints `SW_UPDATE_VFT_TAG not set in .env —
  omitting -v; software_update.py will auto-derive it.`, `PASS_ARGS` has **no `-v`** — no abort
  (the old `ERROR: ... Aborting` path is gone). Set → `PASS_ARGS` includes `-v <value>`.
- `worker.py`: imported the real module, `subprocess.run` monkeypatched to capture the built
  command, across all 3 tiers: request-provided always wins; request-omitted + `.env`-set → `-v`
  from `.env`; both unset → **`-v` entirely absent from the command, no `HTTPException`/400**
  (confirms the 400 is genuinely removed, not just relocated).

### 3) Mini-lab regression: `software_update.py -p inhabited --dry` still works WITH `-v` given — **PASS**

Ran the mock-driven full `-p inhabited --dry` flow for scitl1 with `-v vft-5.4.3` explicit
(`sys.argv = [..., '--dry', '-y', '-p', 'inhabited', '-t', 's4tc-v3-b278', '-v', 'vft-5.4.3']`)
against current `HEAD` (`81da101`):
```
VFT bridge:    vft-5.4.3
```
— printed with **no** `(auto-derived)` suffix (confirms the explicit-tag branch is taken, not
overridden), full run completes end-to-end (6s, no crash, `act_update`/`podl`/`wait_for_ping`/
`switch_network_mode`/`poe_control.*` mocked as in prior mini-lab-regression passes), ends
`[ FAIL ] SOFTWARE UPDATE` for the same pre-existing, unrelated reason as always (no real ACT
service on this dev box) — identical shape to every prior mini-lab dry-run pass before this
commit existed. No behavior change when `-v` is given explicitly.

### 4) WARN property — **PASS, both scripts, live**

- `itl_software_update.py`'s real `run_ams_and_git_status_phase()`, 4 isolated cases: non-zero
  exit (auth-looking output) → `WARN` step, **Vault hint fires**, no `add_failure`,
  `success=True`; non-zero exit (generic output) → `WARN`, hint correctly doesn't fire;
  exception → `WARN`, no `add_failure`; success + `generate_git_status_report()` raising → step
  is now `WARN` (was `FAIL` pre-commit — this closes the exact inconsistency I flagged in an
  earlier pass, where a `"FAIL"`-labeled step flipped `success` to `False` despite only calling
  `add_warning`). `success` stayed `True` in **all 4**.
- `software_update.py`'s own inline `main()` block, exercised in a **live, real, full mini-lab
  run** (not just relied on the byte-identical diff): forced `run_remote_ams_update` → `(3, "401
  unauthorized: token expired")` and `generate_git_status_report` → raise, everything else
  mocked (no real hardware): `[ WARN ] AMS update`, `ams-update exited 3` appears **only in
  Warnings, never Failures** (the Failures section contained exclusively genuine, unrelated
  `Failed to connect to ACT service` entries), Vault hint fired once. `git_status_report`
  **never appears as a step at all** — confirms the `ams_update_ok` gate still holds when
  `ams_update` WARNs instead of FAILs, for the mini-lab path specifically, live.
- Doesn't mask anything that should abort: the loads' own `FAIL` steps (act-load connect
  failures, etc.) are completely untouched by this commit and still correctly drive the overall
  `[ FAIL ]` — confirmed in the same live run above.

### Bottom line

| Item | Result |
|---|---|
| 1. VFT precedence (a/b/c) + `resolve_vft_tag()` (5 labs, incl. 2 real failure/success cases) | **PASS** |
| 2. Wrappers (`lab_software_update.sh`, `worker.py`) | **PASS** |
| 3. Mini-lab `-p inhabited --dry` unchanged with explicit `-v` | **PASS** |
| 4. WARN property, both scripts, live, Vault hint, git-status gating held | **PASS** |

No script changes made. No real lab hardware touched with a mutating action (VFT-server queries
are read-only Admin-API GETs; the two live `software_update.py` invocations aborted/crashed
before any load/power step, by design or a known pre-existing gap). Nothing pushed.

**NEED:** none new. Standing, unrelated to this commit: `switch_network_mode()` dry-run
awareness decision still pending; scitl1's real ams-update failure mode (now that
`AMS_ASSET_ID` there is confirmed fine) still needs a real supervised run to diagnose.


## 2026-09-11 — Commit `81da101`: VFT tag optional + auto-derive (Change A), ams/git WARN-not-FAIL (Change B) — **PASS on both**

Local-only, no push, no real-lab writes — everything below is either a real (read-only) query
to fleet VFT servers this dev box can already reach (same access class as the config-snapshot
pulls), or an isolated call to the real, unmodified functions.

### CHANGE A — `-v`/`--vft-bridge-tag` optional, precedence `-v > SW_UPDATE_VFT_TAG > auto-derive`

**`resolve_vft_tag()` — real calls against all 5 labs, not just the one the developer tried:**

| Lab | Result | Notes |
|---|---|---|
| `mcl` | **`None`** | No `vft_server` entry in `hosts.json` at all (confirmed by inspection) — short-circuits before any network call, exactly as the task asked me to check |
| `itl1` | `vft-5.4.3` | Matches the developer's own finding |
| `scitl1` | `vft-6.1.3` | New — real successful auto-derive, not previously tried |
| `scitl2` | `vft-6.1.1` | New — real successful auto-derive, not previously tried |
| `critl` | **`None`** | **New — a genuinely unreachable case, found live, not mocked**: `get_vft_server_version()` returns `{"ok": False, "stderr": "...Connection refused..."}` for critl's port `8080` from this box |

**critl's natural failure is a real, live exercise of the abort path** — better evidence than a
monkeypatch. Ran `LAB_NAME=critl software_update.py -p inhabited -t s4tc-v3-b278 -y` (no `-v`,
no mocking at all) end to end:
```
No --vft-bridge-tag given and couldn't auto-derive one from the VFT server -- pass -v/--vft-bridge-tag explicitly.
```
**Exit code 1**, printed before any other output (before the `Software Update` banner even
prints, before `Results` is constructed) — confirms the abort happens as early as claimed, with
zero side effects.

**Success/auto-derive path, also live (not mocked):** `LAB_NAME=scitl1 software_update.py -p
inhabited -t s4tc-v3-b278 -y` (no `-v`), capturing just the header before the script hit an
unrelated, pre-existing dev-box crash (missing `SIM_PC_PASS`, confirmed pre-existing in earlier
passes) in `act_update()`:
```
VFT bridge:    vft-6.1.3 (auto-derived)
```
Confirms the `(auto-derived)` suffix and the derived value flow through into the printed banner
correctly for a lab other than the one the developer tried. No hazardous side effects occurred —
the run crashed (safely, on a known pre-existing gap) before reaching any load/power step.

**Explicit `-v` still validates, independent of auto-derive:** `-v badtag` → `Invalid
--vft-bridge-tag 'badtag': must match 'vft-X.X' or 'vft-X.X.X' ...`, exit 1, immediately — the
`if args.vft_tag:` branch validates directly and never calls `resolve_vft_tag()` at all when a
tag is given, matching the code.

**Wrapper precedence chains — both wrappers, isolated:**
- `scheduler/lab_software_update.sh`: `bash -n` clean; extracted and ran the exact `PASS_ARGS`
  construction block with `SW_UPDATE_VFT_TAG` unset → `SW_UPDATE_VFT_TAG not set in .env —
  omitting -v; ...` message, `PASS_ARGS: -t s4tc-v3-b278 -p inhabited` (**no `-v` at all**, no
  abort); with it set → `PASS_ARGS: -t s4tc-v3-b278 -p inhabited -v vft-5.4.3`. Both branches
  match the diff exactly.
- `worker.py`: imported the real module (subprocess.run monkeypatched to capture the built
  command) across all 3 precedence tiers:
  - `req.vft_tag` given (regardless of `.env`) → **always wins**: `... -v vft-1.2.3` in the cmd.
  - `req.vft_tag` omitted, `SW_UPDATE_VFT_TAG=vft-9.9.9` in env at import time → `... -v
    vft-9.9.9`.
  - `req.vft_tag` omitted, `SW_UPDATE_VFT_TAG` unset → **`-v` completely absent from the
    command**, and — critically — **no `HTTPException`/400 raised** (confirms the old hard
    error is genuinely gone, not just relocated).

### CHANGE B — ams-update / git-status-report failures are WARN, not FAIL — **PASS, both scripts, live**

**`itl_software_update.py`'s real `run_ams_and_git_status_phase()`, called directly** (own
isolated harness, 4 cases): non-zero exit + auth-looking output → `WARN` step, **Vault hint
fires** (1 call), `add_failure` never touched, `success=True` after `finalize()`; non-zero exit +
generic output → `WARN`, hint correctly does **not** fire; exception → `WARN`, no `add_failure`;
success-then-`generate_git_status_report()`-raises → `git_status_report` step is now `WARN` (was
`FAIL` before this commit — this closes the exact inconsistency I flagged in my prior pass, where
a `"FAIL"`-labeled step flipped `success` to `False` even though only `add_warning` was called).
`success` stayed `True` in **all 4 cases**.

**`software_update.py`'s own inline `main()` block, exercised live in a full mini-lab run** (not
just relying on the byte-identical-diff argument): drove a real `-p inhabited` (non-dry, so the
AMS/git-status block is actually reached) run for scitl1 with `AMS_ASSET_ID` forced present and
`run_remote_ams_update`/`generate_git_status_report` forced to fail (rc=3, `"401 unauthorized:
token expired"`, and a raising `generate_git_status_report`), everything else mocked to avoid
real hardware:
```
[ WARN ]  AMS update
...
Warnings:
  ...
  • ams-update exited 3
```
`ams-update exited 3` appears **only in the printed Warnings section, never in Failures**
(confirmed by grepping the Failures block — it contains exclusively genuine, pre-existing,
unrelated `Failed to connect to ACT service` entries from this hardware-less dev box). Vault
hint fired once (401 matches the trigger regex). `git_status_report` **never appears as a step
at all** — confirms the `ams_update_ok` gate still holds when `ams_update` WARNs instead of
FAILs (item (c) from the prior pass, now re-verified against the WARN-based code).

**Does this mask something that should actually abort a run?** No — by design and by
construction: `ams_update`/`git_status_report` are strictly *end-of-run, best-effort* steps that
run after every load has already completed; nothing about them can retroactively make a load
that already succeeded not have succeeded. The loads' own failures (act-load `FAIL`s, ESC
verification, HRR) are untouched by this commit and still record `"FAIL"`/`add_failure`
correctly (confirmed above — the mini-lab run's overall `[ FAIL ] SOFTWARE UPDATE` came entirely
from real act-load failures, not from Change B's steps).

### Bottom line

| Item | Result |
|---|---|
| A: `resolve_vft_tag()` — success (4 labs), failure (mcl: no server; critl: unreachable, both live) | **PASS** |
| A: explicit `-v` still validates independent of auto-derive | **PASS** |
| A: scheduler precedence (both branches) | **PASS** |
| A: worker.py precedence (all 3 tiers, no more 400) | **PASS** |
| B: WARN not FAIL, both scripts, `add_failure` never touched, Vault hint still fires correctly | **PASS** |
| B: `git_status_report` gating on `ams_update_ok` still holds under WARN | **PASS** |
| B: doesn't mask anything that should abort — load failures still FAIL correctly | **PASS** |

No script changes made. No real lab hardware touched with a mutating action (critl/scitl1/scitl2
VFT-server queries are read-only Admin-API GETs, same class already used for config-snapshot
pulls; the two live `software_update.py` invocations crashed/aborted before any load/power step
by design or by a known pre-existing gap). Nothing pushed.

**NEED:** none new. Standing items from prior passes, unrelated to this commit: `switch_network_mode()`
dry-run awareness still pending; scitl1's real ams-update failure mode (now that `AMS_ASSET_ID`
is confirmed fine there) still needs a real supervised run to diagnose.


## 2026-09-11 — itl1 gets AMS Update + Git Status Report (commit `9275cb0`, mini-lab parity) — **PASS on (a), (b), (c)**

### Diff review — byte-identical logic, `software_update.py` untouched

- `git diff d5c9f9a 9275cb0 -- software_update.py` → **empty** — confirms the claim exactly:
  zero changes to `software_update.py`, zero mini-lab regression risk.
- Diffed `run_ams_and_git_status_phase()`'s body against `software_update.py` `main()`'s AMS/Git-
  status block (its lines ~1700–1754) side by side: **identical**, only `lab_name` → `LAB_NAME`.
  Every branch (dry-run SKIP, `AMS_ASSET_ID`-absent SKIP, `confirm()`-decline SKIP, success OK,
  non-zero-exit FAIL + conditional Vault hint, exception FAIL, the `ams_update_ok`-gated
  `Git Status Report` block with its FAIL-but-`add_warning`-only quirk) matches verbatim.

### (a) Step ordering — **PASS**

Confirmed both at the code level (`main()`: `run_hrr_phase()` → `run_ams_and_git_status_phase()`
→ `pdif_snapshot()` → `results.finalize()`) and via a live `--dry` run (mock harness, `podl`/
`ping`/`switch_network_mode` mocked, this new phase left **completely unmocked**):
```
══════════════════════════════════════════════════════════════════════
  AMS Update (sim PC)
══════════════════════════════════════════════════════════════════════
Dry-run — skipping ams-update.
[ SKIP ]  AMS update

══════════════════════════════════════════════════════════════════════
  PDIF Snapshot
══════════════════════════════════════════════════════════════════════
Dry-run — skipping PDIF snapshot.
[ SKIP ]  PDIF snapshot

══════════════════════════════════════════════════════════════════════
  Summary
══════════════════════════════════════════════════════════════════════
```
HRR → AMS Update → PDIF Snapshot → Summary, exactly as claimed. **`Git Status Report` section
correctly absent** (see (c)).

### (b) AMS SKIP/FAIL/OK paths + Vault-hint trigger — **PASS, 7 isolated cases**

Called `run_ams_and_git_status_phase()` directly against a fresh `Results` object, monkeypatching
`run_remote_ams_update`/`confirm`/`print_vault_token_hint`/`generate_git_status_report` per case
(own test, not a re-run of the developer's):

| Case | Input | `ams_update` step | Vault hint fired? |
|---|---|---|---|
| `dry_run=True` | — | `SKIP, "dry-run"` | no (0 calls; `run_remote_ams_update` stubbed to raise if called — never was) |
| `AMS_ASSET_ID` absent | — | `SKIP, "AMS_ASSET_ID not set"` | no |
| `confirm()` declines | — | `SKIP` (empty detail) | no |
| Success | `rc=0` | `OK` | no |
| Non-zero exit, generic output | `rc=1`, `"generic failure, disk full"` | `FAIL, "exit 1"`, `add_failure` | **no** (correctly doesn't fire on a non-auth-looking failure) |
| Non-zero exit, auth-looking output | `rc=2`, `"Error: 403 Forbidden - invalid token"` | `FAIL, "exit 2"`, `add_failure` | **yes** (1 call — matches `403`/`token`/`forbidden` in the trigger regex) |
| Exception | `RuntimeError("connection reset")` | `FAIL, "connection reset"`, `add_failure` | no (exception path never checks output text, matching the reused code — same as the mini-lab path) |

All 7 match the shared engine's documented behavior exactly.

### (c) `Git Status Report` gating on `ams_update_ok` — **PASS**

- Success case: `ams_update_ok=True` → `generate_git_status_report()` **called exactly once**,
  step recorded `OK` with the correct `"N/M clean, X dirty, ..."` detail string.
- All 6 non-success cases above (dry-run, asset-id-absent, confirm-decline, both FAIL variants,
  exception): `generate_git_status_report()` **never called** (0 invocations each) — the gate
  holds for every non-`OK` path, not just the obvious ones.
- **Faithfully-preserved quirk, confirmed in practice (not just claimed):** made
  `generate_git_status_report()` raise inside a successful-AMS case — the `git_status_report`
  step is recorded `"FAIL"` with only `results.add_warning()` (never `add_failure()`), exactly
  matching the developer's stated intent to replicate, not fix, this existing behavior. Went one
  step further and called `results.finalize()` on that exact case: **`success` still comes out
  `False`** — because `Results.finalize()`'s `step_failed` check counts *any* step with status
  `"FAIL"`, regardless of whether `add_failure` was ever called for it. This is a genuine,
  pre-existing inconsistency in the shared engine (a "FAIL"-labeled step that only ever adds a
  warning still flips overall success) — **not introduced by this commit**, confirmed identical
  in `software_update.py`'s own block via the diff comparison above. Noting it for the record
  since it's a real behavior worth knowing about, not something to fix here.

### Bottom line

| Item | Result |
|---|---|
| (a) Step ordering: HRR → AMS Update → Git Status Report → PDIF Snapshot → Summary | **PASS** |
| (b) AMS SKIP/FAIL/OK paths + Vault-hint trigger (only on auth-looking output) | **PASS** — 7 isolated cases |
| (c) `Git Status Report` gated on `ams_update_ok` | **PASS** — success calls it once, every other path calls it zero times |
| `software_update.py` untouched | **PASS** — empty diff |

No script changes made. Nothing run against real lab hardware in this pass (all mocked/isolated,
per the developer's own dev-box self-test scope). Nothing pushed.

**NEED:** none new. Flagging the FAIL-step-flips-success-even-via-add_warning-only quirk above
for awareness (pre-existing, shared by both scripts, correctly not "fixed" as part of this
commit) — worth a deliberate decision later if it's ever surprising in practice. Standing items
from prior passes remain open and unrelated: `switch_network_mode()` dry-run-awareness decision;
scitl1's real ams-update failure mode (now that `AMS_ASSET_ID` there is confirmed fine) still
needs a real supervised run to diagnose.


## 2026-09-11 — itl1 `.env` prep for ams-update + git-status steps

Coordinated with lab-project-manager before and after (itl1 confirmed IDLE per its latest
report; no `software_update.py`/`run_itl.py`/`ams_update`/`itl_software_update.py` process
running at time of check).

### 1) Audit — presence only, no values printed

| Key | Status |
|---|---|
| `AMS_ASSET_ID` | ABSENT (before this task) |
| `VAULT_ADDR` | ABSENT (before this task) |
| `SIM_PC_USER` | **PRESENT (non-empty)** |
| `SIM_PC_IP` | **PRESENT (non-empty)** |
| `SIM_PC_PASS` | **PRESENT (non-empty)** |
| `SLACK_BOT_TOKEN` | **PRESENT (non-empty)** |
| `SLACK_CHANNEL_ID` | **PRESENT (non-empty)** |

**Correction to my own earlier NEED:** I'd flagged "itl1's Slack channel/token if absent" as an
open item last time — that was speculative (itl1's `SECRET` table showed those keys `absent` in
the env-consistency-check.sh report because itl1 was a **non-core** lab structurally excluded
from that comparison, not because they were actually missing). Directly checked now: **both
`SLACK_BOT_TOKEN` and `SLACK_CHANNEL_ID` are already present and non-empty on itl1** — no Slack
secrets are actually missing there.

### 2) Set the two non-secret keys — both were ABSENT, both appended as single new lines

- `AMS_ASSET_ID=6678` — appended (was absent, not present-empty, so a straight append, not a
  `sed` edit). Verified: `grep -c "^AMS_ASSET_ID=6678" .env` → **1**.
- `VAULT_ADDR=https://vault.common.di.joby.aero` — appended. Verified:
  `grep -c "^VAULT_ADDR=https://vault.common.di.joby.aero$" .env` → **1** (exact-match check,
  value never printed to the transcript beyond confirming this one designated string).
- Confirmed no duplicate lines for either key (`grep -c "^AMS_ASSET_ID="` / `"^VAULT_ADDR="` both
  → 1). No full-file rewrite; no new `.bak` created by this edit (a pre-existing
  `.env.bak.1787083972` was already on disk from before — not something I created, matches the
  stray-`.env.bak` drift already flagged by env-consistency-check.sh in an earlier task).

### 3) Secrets — not touched, not copied from another lab, reported for Rashad to supply

None needed here — see the audit above: `SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID`, and `SIM_PC_PASS`
were **all already present** on itl1 before I started. Nothing was missing in this category, so
there's nothing to request.

### Bottom line

| Key | Before | After | Action |
|---|---|---|---|
| `AMS_ASSET_ID` | absent | `6678` | appended |
| `VAULT_ADDR` | absent | `https://vault.common.di.joby.aero` | appended |
| `SIM_PC_USER/IP/PASS` | present | unchanged | none |
| `SLACK_BOT_TOKEN`/`SLACK_CHANNEL_ID` | present | unchanged | none |

No `.env` file rewritten wholesale. No new `.bak` created. No secret values printed, copied, or
touched. Nothing pushed (this is a live-host `.env`, not tracked in git).

**NEED:**
- None on secrets — itl1's `SLACK_BOT_TOKEN`/`SLACK_CHANNEL_ID`/`SIM_PC_PASS` are already
  configured; my prior turn's flag on this was based on a mis-scoped report table, now
  corrected.
- Whether `itl1` should actually route through `software_update.py`'s
  `ams_update`/`git_status_report` path at all is still an open design question (per my prior
  NEED) — `itl_software_update.py` is itl1's dedicated orchestrator and currently has **no**
  ams-update or git-status-report step; these two `.env` keys are now ready if/when that gets
  wired in, but the wiring itself hasn't happened.
- Standing items from prior passes, unrelated to this task: `switch_network_mode()` dry-run
  awareness decision still pending; scitl1's real ams-update failure mode (post-`AMS_ASSET_ID`
  correction) still needs a real supervised run to diagnose, out of my current scope.


## 2026-09-11 — AMS_ASSET_ID config fix (Rashad's option A) — **CORRECTION to my own earlier finding; no edit was needed on scitl1**

Coordinated with lab-project-manager before and after (scitl1 confirmed IDLE — no
`software_update.py`/`run_itl.py`/`ams_update` process running at time of check).

### ⚠️ Correcting my own earlier root-cause report

My prior conclusion that scitl1's `AMS_ASSET_ID` was "unset/empty" was **wrong** — it was based
on a flawed check: `grep -oE "^[A-Za-z_]*(SW_UPDATE|AMS)[A-Za-z_]*=" .env`, which (with `-o` and
no capture group after the literal `=`) **structurally can only ever print `KEY=`, regardless of
whether a real value follows** — it cannot distinguish "empty" from "has a value." I
misread that truncated output as evidence of emptiness. Re-checked properly this time with a
value-anchored regex (`^AMS_ASSET_ID=.+`) before touching anything.

### 1) scitl1 `AMS_ASSET_ID` — **already correctly set to 10643, no edit made**

```
grep -c "^AMS_ASSET_ID=10643" .env  →  1
```
One line matches, at line 30 of `.env` (line number + key name only shown above — value never
printed beyond confirming the exact target string). Per the task's own instruction ("If already
=10643 → leave it"), **I made zero changes** — the file is untouched, no `.bak`, no rewrite.
`grep -nc "^AMS_ASSET_ID="` also confirms exactly one such key line exists (no duplicates to
worry about).

**This means my earlier stated root cause for scitl1 specifically ("AMS_ASSET_ID unset → every
run skips ams-update → git_status_report never attempted") does not hold as I described it.**
`AMS_ASSET_ID` has been fine on scitl1 the whole time I could verify. The `ams_update_ok` gating
mechanism itself is still real and still verified from the code (see the prior entry above) —
but *why* it fails/skips on scitl1 in practice (if it does) must be something else in that
chain: `confirm()` behavior in non-interactive mode, or (more likely) `run_remote_ams_update()`
itself failing for a real reason (Vault token, sim-PC reachability, etc.) — **not** covered by
this task's scope (no `ams-update`/`software_update.py` was run, per instructions).

### 2) `AMS_ASSET_ID` presence — check only, no writes — scitl2 / critl / itl1

| Lab | `AMS_ASSET_ID` |
|---|---|
| scitl2 | **PRESENT (non-empty)** |
| critl | **PRESENT (non-empty)** |
| itl1 | **ABSENT/empty** |

(scitl1, for reference: present, `=10643`, confirmed above.) All checks used a value-anchored
regex (`^AMS_ASSET_ID=.+`); no value ever printed for any lab.

### Bottom line

| Lab | `AMS_ASSET_ID` | Action taken |
|---|---|---|
| scitl1 | present, `10643` | **None — already correct** (verified: `grep -c "^AMS_ASSET_ID=10643" .env` = 1) |
| scitl2 | present, non-empty | none (check-only, as scoped) |
| critl | present, non-empty | none (check-only, as scoped) |
| itl1 | absent/empty | none (check-only, as scoped) |

No `software_update.py` or `ams-update` run. No `.env` file rewritten wholesale on any host. No
`.bak` files created. Nothing pushed.

**NEED:**
- **Correction acknowledged**: my earlier scitl1 root-cause claim (empty `AMS_ASSET_ID`) was
  based on a flawed check and is retracted — `AMS_ASSET_ID` was already fine there. The actual
  reason git-status/Slack posting may still be missing on scitl1 (if it still is) needs a
  **real, supervised `software_update.py`/ams-update run** to observe — out of scope for what
  I was authorized to do this session (explicitly told not to run it).
- `itl1`'s `AMS_ASSET_ID` is absent — if itl1 is ever meant to go through the same
  `ams_update_ok`-gated git-status path (unclear, since itl1 now has its own dedicated
  `itl_software_update.py`, which doesn't include an ams-update or git-status-report step at
  all), that's a design question for Ronaldinho/Rashad, not something to silently fill in.
- Standing items from prior passes, unrelated to this task: `switch_network_mode()` dry-run
  awareness decision still pending; the dev-box `SIM_PC_*`/VeriStand environment gap (confirmed
  pre-existing) still blocks non-mocked full mini-lab `--dry` runs from this box.


## 2026-09-11 — LIVE test (Rashad-authorized, one-time): git_status_report.py on scitl1 + scitl2 — ROOT CAUSE FOUND

**Coordination:** notified lab-project-manager before and after (requested BUSY hold given both
labs were IDLE per its own last report; confirmed done afterward). Read-only except the one
authorized Slack post per lab, exactly once each, as scoped. No `--key`/`--branch` override —
ran the script exactly as an operator or `software_update.py` would.

### scitl1 (itl.service@10.1.186.202)

- **SLACK_BOT_TOKEN**: PRESENT (non-empty). **SLACK_CHANNEL_ID**: PRESENT (non-empty).
  (presence-only check, no value ever printed)
- Ran `python3 git_status_report.py` from `~/Documents/lab-automation`:
  ```
  Querying git status on scitl1 hosts...
  Report written to /home/itl.service/Documents/lab_config_reports/git-status-report_scitl1_2026-09-11_223255.pdf
    2 hosts queried, 2 reachable.
  Posted report to Slack channel C0A9NPNM5B4, thread 1789178472.671219.
  ```
  **PDF generated. 2/2 hosts reachable. Posted successfully.** No `ImportError`/traceback. Exit
  code 0.

### scitl2 (itl.service@10.1.187.202)

- **SLACK_BOT_TOKEN**: PRESENT (non-empty). **SLACK_CHANNEL_ID**: PRESENT (non-empty).
- Ran the same way:
  ```
  Querying git status on scitl2 hosts...
  Report written to /home/itl.service/Documents/lab_config_reports/git-status-report_scitl2_2026-09-11_223450.pdf
    2 hosts queried, 2 reachable.
  Posted report to Slack channel C09TPE8KXPS, thread 1789180169.954179.
  ```
  **PDF generated. 2/2 hosts reachable. Posted successfully** (different channel ID than
  scitl1 — expected, each lab has its own dedicated channel). No `ImportError`/traceback. Exit 0.

### The two hinted defaults were checked and RULED OUT as the cause

- `--key ~/.ssh/id_rsa`: **`id_rsa` exists and works on both maint PCs** (confirmed via
  `ls ~/.ssh/` on scitl1: `id_ecdsa`, `id_ed25519`, **and `id_rsa`**, all present) — 2/2 hosts
  reachable on both labs proves this key is valid/authorized on the fleet, contrary to the
  background note's premise. Not the blocker.
- `--branch lab_upgrade` vs. actual `main`: confirmed both maint PCs are on `main`. This only
  feeds `build_pdf(..., expected_branch=branch)`'s **cosmetic** "off-branch" flag column — it
  never gates or blocks the Slack-post code path (`post_to_slack` runs unconditionally on
  `stats`, whatever they are). Real, worth fixing for report *accuracy*, but not why Slack posts
  are missing.

### ROOT CAUSE — confirmed by reading the actual gating code + live `.env` state

`git_status_report`'s call site in `software_update.py`'s `main()` is **gated on `ams_update_ok`**,
not on "not dry-run":
```python
# ── Git status report (fleet-wide audit, only after a successful ams-update) ─
if ams_update_ok:
    section("Git Status Report")
    ...
```
`ams_update_ok` starts `False` and is set `True` **only if `run_remote_ams_update()` returns
exit 0**. It stays `False` (and the entire block — including the Slack post — is **silently
skipped, with no `results.step` recorded at all**, unlike every other SKIP path in this file)
whenever:
- `args.dry_run` is set, **or**
- `AMS_ASSET_ID` is unset/empty in `.env`, **or**
- the operator declines the `confirm()` prompt, **or**
- `run_remote_ams_update()` itself fails (non-zero exit / exception).

**Live-confirmed on scitl1: `AMS_ASSET_ID` is unset/empty in its `.env`** — meaning *every*
`software_update.py` run on scitl1, dry or not, unconditionally prints `"AMS_ASSET_ID not set in
.env — skipping ams-update."`, sets `ams_update_ok=False`, and **never even attempts**
`git_status_report`/the Slack post — by design, every single time, with zero trace of this in
the run's Summary (the `git_status_report` step name doesn't appear at all when this branch is
taken, unlike `ams_update` itself which does get a visible `SKIP` row).

scitl2, by contrast, **does** have `AMS_ASSET_ID` set — so for scitl2 the same gate depends on
`run_remote_ams_update()` actually succeeding on a given run, which I did not test (out of
scope — I was authorized only to run `git_status_report.py` directly, not `software_update.py`
or a real ams-update). Standalone, `git_status_report.py` itself is proven fully correct and
functional on both labs (see above) — the defect is entirely in the **coupling**, not in the
report/Slack code.

### Recommended fix (not applied — verification/diagnosis only, per scope)

1. **Decouple `git_status_report` from `ams_update_ok`.** These are unrelated features (a JIRA
   asset sync vs. a fleet git-drift audit) with no real dependency between them — gate
   `git_status_report` on `not args.dry_run` alone (matching every other end-of-run best-effort
   step in this file: PDIF snapshot, sim/ams updates each have their own independent dry-run
   gate, not each other's success).
2. At minimum, if the coupling is intentional, make the skip **visible**: add an `else:
   results.step("git_status_report", "SKIP", "ams-update did not succeed")` so it's not a silent
   no-op in the Summary — this alone would have made the actual cause obvious months ago instead
   of "we never see it."
3. Separately (lower priority, doesn't block Slack posting, but affects report accuracy): update
   `git_status_report.py`'s `--branch` default from `lab_upgrade` to `main` (or pull `BRANCH` from
   `all_labs_functions.py`, which may itself need updating) so the PDF's off-branch flagging
   reflects reality; the `--key` default is fine as-is (confirmed `id_rsa` is the fleet's actual
   authorized key on both labs tested).
4. Fill in `AMS_ASSET_ID` for scitl1 if AMS/Jira-asset sync is actually wanted there, or leave it
   blank deliberately — either way, fix #1/#2 so that decision doesn't also silently suppress the
   git-status Slack post.

### Bottom line

| Lab | SLACK_* present | PDF + hosts reachable | Slack post |
|---|---|---|---|
| scitl1 | Both present | Yes, 2/2 reachable | **Posted** (channel `C0A9NPNM5B4`) |
| scitl2 | Both present | Yes, 2/2 reachable | **Posted** (channel `C09TPE8KXPS`) |

**Root cause: `git_status_report` (and its Slack post) inside `software_update.py`'s automated
runs is silently gated on `ams_update_ok`, not on dry-run alone — on scitl1, `AMS_ASSET_ID` is
unset, so this gate fires on every single run, unconditionally, with no visible trace.** The
report/Slack code itself is fully functional (proven by two clean, successful live runs on two
different labs, real PDFs, real Slack posts, in two different channels).

No further test runs performed — exactly one live run per lab, as authorized. Nothing pushed, no
git mutations made anywhere.

**NEED:**
- Decision from Rashad/Xavi on the recommended fix (decouple the gate, and/or add a visible SKIP
  step) — this is a code change for Ronaldinho, not something I should apply unilaterally.
- If scitl2 (and other AMS_ASSET_ID-configured labs) are *also* "never seen in Slack" in
  practice, the next diagnostic step would be checking `run_remote_ams_update()`'s actual
  success rate there — out of scope for what I was authorized to touch live this session.
- Two standing items carried from prior passes, both unrelated to this task: `switch_network_mode()`
  dry-run-awareness decision still pending; the dev-box `SIM_PC_*`/VeriStand environment gap
  (confirmed pre-existing) still blocks non-mocked full mini-lab `--dry` runs from this box.


## 2026-09-11 (follow-up) — PDIF Snapshot: both scripts' `--dry` path + pre-existing-gap confirmation — **PASS on all 3, gap confirmed pre-existing**

Extends the prior PDIF pass: this time (a) is confirmed for **both** `software_update.py`
(mini-lab, `-p inhabited`) and `itl_software_update.py`, and the flagged `SIM_PC_*` crash is
empirically confirmed to exist on the **parent commit** too (not introduced by
`27cd5ba`/`d5c9f9a`). Local only; no push; **no real `act snapshot` was ever run** — every check
below either short-circuits before `subprocess.run` (the `dry_run` branch) or monkeypatches
`subprocess.run` itself.

### (a) `--dry` → SKIP row + no `act snapshot` subprocess, both scripts — **PASS**

- **`itl_software_update.py --dry`** (mock harness, `podl`/`ping`/`switch_network_mode` mocked,
  `pdif_snapshot` itself left untouched): prints
  ```
  ══════════════════════════════════════════════════════════════════════
    PDIF Snapshot
  ══════════════════════════════════════════════════════════════════════
  Dry-run — skipping PDIF snapshot.
  [ SKIP ]  PDIF snapshot
  ```
  immediately before `Summary`, and `[ SKIP ]  pdif_snapshot — dry-run` in the final step table.
- **`software_update.py -p inhabited --dry` for scitl1** (mock harness reused from the
  mini-lab-regression pass — `podl`/`ping`/`switch_network_mode`/`act_update`/`poe_control.*`/
  `lab_is_powered` mocked to route around this dev box's unrelated environment gaps;
  `pdif_snapshot` itself again left completely unmocked): same section, same
  `Dry-run — skipping PDIF snapshot.` / `[ SKIP ]  PDIF snapshot`, immediately before `Summary`,
  right after the pre-existing `sim_update`/`ams_update` `SKIP` rows in the step table
  (`[ SKIP ]  sim_update — dry-run`, `[ SKIP ]  ams_update — dry-run`, `[ SKIP ]  pdif_snapshot
  — dry-run`).
- **No `act snapshot` subprocess ran in either case**: `subprocess.run` was never monkeypatched
  for this call in either driver — `pdif_snapshot()`'s own `if dry_run: ... return` fires before
  reaching the `subprocess.run(cmd, ...)` line, so a real invocation would have shown up as a
  normal act-CLI error/hang on this box (no `act` tooling configured here) — its total absence
  from both logs is itself the confirmation, not an artifact of over-mocking.

### (b) WARN-not-FAIL — **PASS** (unchanged from prior pass, reconfirmed)

Already verified in the prior PDIF pass with 4 isolated cases against a fresh `Results` object
(non-zero exit, exception, `dry_run=True`, success) — `add_failure`/`"FAIL"` never touched in
either failure mode, `success` stayed `True` in all 4 cases. Re-read `Results.finalize()`'s logic
again to confirm the mechanism is unchanged: `success = (not failures) and (not any FAIL step)`.
Standing.

### (c) `resolve_snapshot_tag()` per-lab — **PASS** (unchanged from prior pass, reconfirmed)

Already independently recomputed against all 8 `lab_configs/<lab>/software_update_config_*.yaml`
files directly — `scitl1→scitl1, scitl2→scitl2, critl→critl, itl1→itl, mcl→mcl`, 8/8 match.
Standing.

### `SIM_PC_*` crash: confirmed pre-existing, NOT introduced by `27cd5ba`/`d5c9f9a` — verified two ways

1. **Diff-level**: `git diff e376c85 27cd5ba -- software_update.py` → `50 insertions(+), 0
   deletions(-)`, and grepping that diff for `def act_update` context returns **nothing** —
   `act_update()` (where the crash lives, in its sim-PC SSH branch building
   `["sshpass", "-p", sim_password, ...]` with `sim_password=None`) is **byte-identical** between
   the parent commit and `27cd5ba`.
2. **Empirically reproduced on the parent commit itself**: extracted `software_update.py` at
   `e376c85` (`git show e376c85:software_update.py`) into a scratch dir, ran `act_update()` from
   *that* file directly:
   - With `SIM_PC_USER`/`SIM_PC_IP`/`SIM_PC_PASS` unset: **crashes identically** —
     `TypeError: expected str, bytes or os.PathLike object, not NoneType` (same exception, same
     cause — `None` reaching a `subprocess.run` argument list).
   - With dummy values set (`SIM_PC_USER=dummy SIM_PC_IP=192.0.2.5 SIM_PC_PASS=dummy`,
     `subprocess.run` stubbed to avoid an actual SSH attempt): **no crash** — confirms the
     workaround Ronaldinho suggested also applies cleanly on the parent commit, symmetric with
     current `HEAD`'s behavior.

This closes the loop: the gap is real, reproducible on the commit *before* this feature existed,
and completely unaffected by `27cd5ba`/`d5c9f9a` (which never touch `act_update()`).

### Bottom line

| Item | Result |
|---|---|
| (a) `--dry` SKIP row + no `act snapshot` subprocess — **both scripts** | **PASS** |
| (b) WARN-not-FAIL (non-zero exit + exception) | **PASS** |
| (c) `resolve_snapshot_tag()` per-lab, 8/8 variants | **PASS** |
| `SIM_PC_*` crash pre-existing, not introduced by this feature | **CONFIRMED** — reproduced on parent commit `e376c85`, `act_update()` byte-identical across the diff |

No `act snapshot` ever run. No script changes made. Nothing pushed.

**NEED:** none new. Two open items carried forward from prior passes, both untouched by this
feature: (1) `switch_network_mode()` still has no `dry_run` awareness (Supervisor/developer
decision still pending); (2) the `SIM_PC_*`/VeriStand dev-box environment gap (now confirmed
pre-existing, present since before this feature and unrelated to it) still blocks a from-scratch
(non-mocked) full mini-lab `--dry` run from this box — needs either those env vars populated or
a real mini-lab host, whenever that level of end-to-end check is wanted.


## 2026-09-11 — PDIF Snapshot feature (commits `27cd5ba`, `d5c9f9a`, per Pep's `pdif.md` spec) — **PASS on all 3 (a/b/c)**

Independently re-verified Pep's three NEED items. Diff review first, then reproduced every
claim myself rather than trusting the developer's self-report.

### Diff review — verbatim-to-spec, correctly placed

- `git show 27cd5ba`: `resolve_snapshot_tag()` and `pdif_snapshot()` in `software_update.py` are
  **byte-for-byte identical** to the function bodies in `~/lab-team/state/pdif.md` (diffed the
  two texts side by side). Call site — `pdif_snapshot(results, hardware_group, lab_name,
  args.build_tag, args.dry_run)` — sits exactly where the spec says: right after the existing
  Git Status Report step, immediately before `# ── Summary` / `results.finalize(log_path)`.
- `git show d5c9f9a`: `itl_software_update.py` imports `pdif_snapshot`/`resolve_snapshot_tag`
  from `software_update` and calls `pdif_snapshot(results, hardware, LAB_NAME, args.build_tag,
  args.dry_run)` right after `run_hrr_phase()`, before its own `results.finalize()` — same
  relative placement (last step before Summary) as `software_update.py`'s own `main()`. No new
  engine logic in this file, just the wiring — confirmed, diff is a clean 5-line addition.
- `Results.finalize()` (read directly, not assumed): `step_failed = any(s["status"] == "FAIL"
  for s in self.data["steps"]); self.data["success"] = (not self.data["failures"]) and (not
  step_failed)` — confirms structurally that a `"WARN"` step + `add_warning()` (never touching
  `self.data["failures"]`) **cannot** flip `success` to `False`. This is the mechanism (b) relies
  on, and it's already there unmodified — `pdif_snapshot()` just uses it correctly.

### (a) `--dry` → SKIP, no `act snapshot` call — PASS, reproduced independently

Reused my existing full-drive mock harness (`itl_software_update.py --dry`, with `podl`/`ping`/
`switch_network_mode` mocked, subprocess.run for `act snapshot` **never patched at all** — if the
code path were wrong it would have tried to run a real `act snapshot` and failed loudly since
`act` isn't set up on this box):
```
══════════════════════════════════════════════════════════════════════
  PDIF Snapshot
══════════════════════════════════════════════════════════════════════
Dry-run — skipping PDIF snapshot.
[ SKIP ]  PDIF snapshot
```
immediately before the `Summary` section, and in the final step table: `[ SKIP ] pdif_snapshot —
dry-run`. No `act snapshot` subprocess was ever spawned (confirmed by the absence of any
`act`-related error/output — the mock harness didn't touch `subprocess.run` for this call at
all, so a real invocation would have surfaced as a normal act-CLI error, not silence).

### (b) WARN-on-failure never flips `success` to `False` — PASS, 4 isolated cases

Called `pdif_snapshot()` directly against a fresh `Results` object (subprocess.run
monkeypatched per case, not touching the rest of the engine) — own test, not a re-run of the
developer's:

| Case | `subprocess.run` behavior | Recorded step | `failures` | `warnings` | `success` after `finalize()` |
|---|---|---|---|---|---|
| 1. Non-zero exit (3) | returns exit 3 | `WARN`, `"exit 3 (tag=itl)"` | `[]` (empty) | `["pdif snapshot exited 3: ..."]` | **`True`** |
| 2. Exception (`TimeoutExpired`, the realistic case given `timeout=120`) | raises | `WARN`, full exception text | `[]` (empty) | `["pdif snapshot: Command ... timed out after 120 seconds"]` | **`True`** |
| 3. `dry_run=True` | never called (0 calls, verified via a call-counting stub that raises if invoked) | `SKIP`, `"dry-run"` | `[]` | — | **`True`** |
| 4. Success (exit 0) | returns exit 0 | `OK`, `"tag=scitl2"` | `[]` | — | **`True`** |

`add_failure()`/`"FAIL"` never occurred in any failure path (1 or 2) — confirms the WARN-only
contract holds for both failure modes (non-zero exit and exception), not just one. Case 2 also
incidentally confirms the description format: `'itl1 Snapshot for s4tc-v3-b278'` — exactly
`"<lab_name> Snapshot for <build_tag>"` per spec, no name/person prefix.

### (c) `resolve_snapshot_tag()` per-lab values — PASS, all 8/8 recomputed independently from raw YAML

Read every `lab_configs/<lab>/software_update_config_*.yaml` directly (not reusing the
developer's counts) and ran the actual `resolve_snapshot_tag()` logic against each:

| Config file | Resolves to | pdif_tag counts (independently counted) |
|---|---|---|
| `critl/..._inhabited.yaml` | `critl` | `{'critl': 3}` |
| `critl/..._remote.yaml` | `critl` | `{'critl': 3, 'itl': 1}` |
| `itl1/..._inhabited.yaml` | **`itl`** | `{'itlemulator': 1, 'itl': 6}` |
| `mcl/..._mcl.yaml` | `mcl` | `{'mcl': 1}` |
| `scitl1/..._inhabited.yaml` | `scitl1` | `{'scitl1': 1}` |
| `scitl1/..._remote.yaml` | `scitl1` | `{'scitl1': 2, 'itl': 1}` |
| `scitl2/..._inhabited.yaml` | `scitl2` | `{'scitl2': 3}` |
| `scitl2/..._remote.yaml` | `scitl2` | `{'scitl2': 4, 'itl': 1}` |

All 8/8 match Pep's spec table exactly (`scitl1→scitl1, scitl2→scitl2, critl→critl, itl1→itl,
mcl→mcl`), including the itl1 case which is the only one where the mode differs from the
literal lab name (6 `itl` vs. 1 `itlemulator` outlier — correctly picks the majority, not the
lab name itself, matching the one real confirmed example: itl1's actual snapshot tagged `itl`).

### Bottom line

| Item | Result |
|---|---|
| (a) `--dry` SKIPs the `act snapshot` call | **PASS** — reproduced independently, no real `act` invocation |
| (b) WARN on failure/exception never flips `success=False` | **PASS** — 4 isolated cases, both failure modes covered, `add_failure` never touched |
| (c) `resolve_snapshot_tag()` per-lab correctness | **PASS** — 8/8 pilot-config variants recomputed independently from raw YAML |

**Flag acknowledged, not a blocker:** a full live mini-lab (scitl1) end-to-end run of the PDIF
step from this dev box hits a pre-existing, unrelated crash in `act_update()`'s sim-PC SSH branch
(missing `SIM_PC_USER/IP/PASS`) before ever reaching the PDIF snapshot section — same gap I hit
independently in an earlier verification pass on this same dev box, confirmed pre-existing and
unrelated to this change. `resolve_snapshot_tag()`'s correctness doesn't depend on that
environment (verified directly against config, no network needed, see (c) above), and (a)/(b)
are both verified at the function level, which doesn't require a live mini-lab either. No `act
snapshot` write was performed by me at any point. No script changes made; nothing pushed.

**NEED:** none new from this feature. The standing `switch_network_mode` dry-run-awareness NEED:
from prior passes is unrelated and still open, unaffected by these two commits.


## 2026-09-11 — ITL SW-update `--dry` fixes: FULL-DRIVE re-verification (mocked harness) — **PASS all 3**

Previous pass verified these fixes via a real (slow, ~2min) run plus a live mock-VeriStand
scitl1 run. This pass drives BOTH scripts to full, fast completion via a Python-level mock
harness (monkeypatching `podl_launcher_client`, `wait_for_ping`, `switch_network_mode`,
`act_update`, `poe_control.enable_group/disable_group`, `lab_is_powered` — recording every call's
arguments instead of touching real hardware/network) so the entire control flow, group order,
and PoDL values can be checked directly and quickly, without 45s ping-wait stalls or DNS-failure
delays. The **act dry-loads themselves were never mocked** — `load_zynq(dry_run=True)` ran for
real in every case (fails cleanly, no ACT service reachable, as expected). No script changes
made; nothing run against real hardware; nothing pushed.

### 1) `itl_software_update.py`: PoDL + ping-waits run under `--dry`, act dry-loads still run — **PASS, fully driven**

Drove `itl_software_update.py --dry -y -t s4tc-v3-b278 -v vft-5.4.3` to completion in **1
second** (vs. ~2 real minutes) with `podl_launcher_client`/`wait_for_ping`/`switch_network_mode`
mocked to record-and-return instead of doing real I/O:

- **`podl_launcher_client` called exactly twice** (once per phase, not skipped) — recorded args
  cross-checked **byte-for-byte against the raw `podl_fi_config.yaml`**:
  - Phase 1 call: `esc1_podl_fi=18444492271710109111` … `esc6_podl_fi=18444351534221721023` —
    matches `jewell_data_emulated_{b1..g3}` exactly (esc1↔b1, esc2↔b2, esc3↔b3, esc4↔g1,
    esc5↔g2, esc6↔g3).
  - Phase 2 call: `esc1_podl_fi=18444492271710633463` … `esc6_podl_fi=18444492271747857919` —
    matches `jewell_data_mode4c_{b1..g3}` exactly, same mapping (this phase's values weren't
    independently cross-checked in the prior pass — now confirmed too).
- **`wait_for_ping` called exactly twice** (Phase 1: 53 IPs, Phase 2: 35 IPs — matches the
  `emulator_ips.txt` Phase1/Phase2 group sizes from the prior structural review) — confirms the
  real polling function is used, not the old instant `ping_step`.
- **Act dry-loads still ran**: `"Setting act loader to dry run"` appears **11 times** — once
  for every non-ESC group (12 groups − `ethernet_switch_computer`, which uses its own
  ping-check branch) — confirms `load_zynq(dry_run=True)` is untouched by this fix.
- **Group order preserved**: `[1/12] emulator_zynq` … `[12/12] ethernet_switch_computer`, exact
  same sequence as the prior structural review.
- **`switch_network_mode` still called exactly twice** (`maint`/`hrr` then `air`/`hrr`,
  `lab_name='itl1'`) — unaffected by this fix, as expected (still an open finding, see below).
- Full driver script + logs available in the scratchpad for audit if needed.

### 2) `software_update.py` `act_update()`: `act start` without `setup.sh` under `--dry` — **PASS, both paths, both directions**

Re-ran the isolated check (subprocess.run monkeypatched to capture constructed commands, plus
this time also captured the actual logged text via a `logging.StreamHandler` on `su.LOGGER`
rather than trusting stdout redirection):

| `dry_run` | Maint-PC command | Sim-PC (SSH) command | Logged label |
|---|---|---|---|
| `False` | `...activate && ./setup.sh && act start` | same, wrapped in the `sshpass`/`ssh` command | `Running: setup.sh && act start (maint PC)` / `(sim PC, over SSH)` |
| `True` | `...activate && act start` (no `setup.sh`) | same, wrapped, no `setup.sh` | `Running: act start only (dry-run: skipping setup.sh) (maint PC)` / `(sim PC, over SSH)` |

Both the constructed command strings **and** the printed log labels flip correctly and only on
the `setup.sh` clause — everything else in the command (`JOBY_DIR` detection, `cd`, venv
`activate`) is identical either way, confirming the diff's surgical scope. Additionally,
confirmed via the scitl1 full-drive run below (item 3) that `main()`'s call site wires
`args.dry_run` through correctly in situ: the mocked `act_update` recorded
`{"lab_name": "scitl1", "dry_run": true}` when the mini-lab is run with `--dry` — not just an
isolated unit call, the real call site passes it.

### 3) Mini-lab `--dry` regression (scitl1, full-drive) — **PASS, no behavior change**

Drove `software_update.py --dry -y -p inhabited -t s4tc-v3-b278 -v vft-5.4.3` with
`LAB_NAME=scitl1`, mocking `podl_launcher_client`/`wait_for_ping`/`switch_network_mode`/
`act_update`/`poe_control.enable_group`/`disable_group`/`lab_is_powered` (the last three purely
to get past this dev box's missing `.env`/VeriStand/switch-config — not part of what's under
test) to completion in under a second, all the way through Lab Power Check → Baseline PoDL →
LRU ping check → all groups → VSC PoDL restore → HRR phase → Summary, no crash:

- `act_update` invoked once, correctly receiving `dry_run=True` from `main()`'s call site.
- `podl_launcher_client` invoked 3 times (baseline, VSC power-on during a group load, restore)
  — all recorded, none skipped, matching pre-existing non-dry mini-lab behavior (this diff
  doesn't touch any of these call sites for mini-labs).
- `switch_network_mode` invoked exactly twice (`maint`/`hrr`, `air`/`hrr`, `lab_name='scitl1'`)
  — **identical to how it behaved before `f276714`/`e376c85`** (those commits don't touch
  `switch_network_mode` at all) — confirms no new behavior change for mini-labs from *these*
  two fixes, on top of the already-established proof that the *earlier* `switch_network_mode`
  guard commit (`cc23b35`) was also a no-op for mini-labs.
  - Note: one iteration of the harness crashed on my own mock gap (forgot to also stub
    `poe_control.disable_group`, only `enable_group`) — that was a bug in **my test harness**,
    not the product code; fixed and the re-run completed cleanly. Flagging for transparency
    since the task asked for evidence, not just a clean final number.
- Overall run correctly ends `FAIL` (real `load_zynq` act-connect failures — same as the
  itl1 run, expected/unrelated).

### Bottom line

| Item | Result |
|---|---|
| 1. itl1 PoDL + ping-waits run under `--dry`, act dry-loads unaffected, group order/PoDL values correct | **PASS** — fully driven, values cross-checked against raw YAML for both phases |
| 2. `act_update()` dry_run: `act start` only, both maint-PC and sim-PC-SSH paths, both directions | **PASS** — command strings + log labels both verified |
| 3. Mini-lab (scitl1) `--dry` regression | **PASS** — fully driven, zero behavior change from these two commits |

**NEED:** unchanged from the prior pass — `switch_network_mode()` still has no `dry_run`
awareness (confirmed again here: mocked out only because I chose to, not because the product
code skips it) and still needs the Supervisor/developer decision before any real-lab `--dry`
run of either script. These two commits don't touch that function and don't change its risk
profile one way or the other.


## 2026-09-11 — ITL SW-update, `--dry` correctness fixes (commits `f276714`, `e376c85`): re-verify — **PASS**

Re-verifying the two follow-up commits (on top of `aa59c04`): `itl_software_update.py` now runs
PoDL + phase ping-waits for real under `--dry` (only the act load itself stays dry), and
`software_update.py`'s `act_update()` gained a `dry_run` param that keeps `act start` but skips
`setup.sh`. Local-only, sudo-shimmed as before (the `switch_network_mode` safety finding is
still unresolved — see below — so the shim stays in place).

### Diff review

- `git show f276714`: 25 insertions/24 deletions, `itl_software_update.py` only. Confirmed the
  diff does exactly what the commit message says and nothing more: removed the `if
  args.dry_run: SKIP` guards around both `podl_launcher_client()` calls and swapped both
  phases' dry-run `ping_step()` for the same unconditional `wait_for_ping()` used in the
  non-dry path. `load_group()` and `run_hrr_phase()` are **untouched** by this diff (confirmed
  by the diff hunks — only the `main()` Phase 1/Phase 2 sections changed) — the act loads
  (`load_zynq(dry_run=...)`) and ESC/HRR dry-run behavior are unaffected, exactly as claimed.
- `git show e376c85`: 14 insertions/8 deletions, `software_update.py` only. `act_update()` gains
  `dry_run=False` (default-safe — no other caller passes it, so nothing else changes), builds
  `act start` instead of `./setup.sh && act start` when true, updated logging to match. Call
  site: `act_update(results, lab_name, args.dry_run)`. Confirmed `itl_software_update.py` still
  does **not** import or call `act_update` at all — this change only affects
  `software_update.py`'s own `main()` (mini-lab flow), not itl1.
- **Independent isolated unit check** (own script, not just trusting the commit message):
  monkeypatched `subprocess.run` to capture the constructed command instead of executing it,
  called `act_update(FakeResults(), lab_name='itl1', dry_run=...)` for both `True`/`False`:
  confirmed `dry_run=False` → `.../activate && ./setup.sh && act start`; `dry_run=True` →
  `.../activate && act start` (no `setup.sh`) — for both the maint-PC and sim-PC (SSH) command
  strings. Matches exactly.

### Live re-run of `itl_software_update.py --dry -y -t s4tc-v3-b278 -v vft-5.4.3`

Ran to completion (sudo-shimmed, no lab reachable): **Duration 2m 02s** (developer reported
~2m03s — matches, consistent with the two real 45s-capped `wait_for_ping` calls now actually
blocking instead of returning instantly).

- **PoDL now runs for real, not SKIP**: `podl_launcher_client()` fired an actual HTTP POST+GET
  attempt each phase (`An error occurred: HTTPConnectionPool(host='none', port=80)...
  NameResolutionError` — `VERISTAND_IP` is unset on this dev box, so it tries to resolve
  literal hostname `"none"`; caught cleanly by the function's own internal `try/except`, no
  crash) — both `podl_phase1`/`podl_phase2` steps show `[ OK ]` (this "OK regardless of
  underlying connectivity" is pre-existing behavior unrelated to this diff, worth noting but not
  a defect introduced here — the non-dry path already worked the same way before this fix).
- **Ping-waits now genuinely poll and time out**, not the old instant `ping_step`:
  `Waiting for Phase 1 LRUs to power on and ping back (up to 45s)...` ticking `[1s]…[43s]`
  before giving up — confirmed for both phases (`[ WARN ] Phase 1/2 LRUs did not all ping
  back`, correct given no lab reachable).
- **No unhandled Python exception** anywhere in the ~2-minute run (grepped for `Traceback`: none
  tied to a crash — the only "error occurred" lines are caught-and-logged, from
  `podl_launcher_client`'s own request-layer handling, exactly as the commit claims).
- Group order, envs/build-names, and retry-cmds unchanged from the prior verification pass
  (still `[1/12]`…`[12/12]` in spec order, same build-name swaps) — this diff didn't touch that
  logic and it shows.
- `switch_network_mode` for HRR **still fires for real** (`[ OK ] maint_mode:hrr` / `[ OK ]
  air_mode:hrr`, 22 real `sudo` calls captured by the shim — 11 from
  `maint_mode_interface_configuration.sh` + 11 from `air_mode_interface_configuration.sh`,
  matching those scripts' actual content) — **this is expected and unchanged**: these two
  commits don't touch `switch_network_mode()`, and my prior safety finding (still unresolved,
  still needs the Supervisor/developer decision) stands exactly as before. `ip -br link show`
  before/after: no interface changes (shim caught everything real).
- `itl_results_latest.json` written; process exited 1 (`[ FAIL ] ITL SOFTWARE UPDATE` — expected,
  driven by no-ACT-service/unreachable-IPs on this hardware-less dev box, not a bug).

### Bottom line

| Check | Result |
|---|---|
| `f276714`: PoDL + ping-waits run for real under `--dry`, act load stays dry | PASS (diff review + independent live re-run) |
| `e376c85`: `act_update()` keeps `act start`, skips `setup.sh` under `dry_run` | PASS (diff review + independent monkeypatch unit check) |
| No regression to group order / envs / retry-cmds / ESC-HRR dry behavior | PASS (unchanged from prior pass) |
| `switch_network_mode` safety finding | **Still open, unaffected by this fix** — not in scope of these two commits |

No script changes made. Nothing run against real lab hardware (sudo-shimmed throughout, `--dry`
run only, no push). **Note for the record:** with this fix, `--dry` now makes real PoDL/VeriStand
calls and real network-mode-switch calls (the latter pre-existing/still open) — the developer's
own updated docstring is accurate that `--dry` is "meant to run on the real itl1 maint PC, not
purely locally" going forward. The `switch_network_mode` NEED: from the prior pass still stands
unchanged.


## 2026-09-11 — ITL SW-update, itl_software_update.py (dev-sandbox @ aa59c04): full verification pass — **PASS on 1-3, safety finding CONFIRMED + widened on 4**

Local-only verification, no hardware, nothing pushed. Read `dev-status.md`'s handoff first.
Used a `sudo` shim (logs the command, always returns 0, never executes it) for every live run
below as an extra safety belt on top of the dev box's own lack of matching hardware.

### 1) Static/structural review — PASS

- **Phase 1 order** (`PHASE1` list, `itl_software_update.py:85-91`): `emulator_zynq,
  quad_inverter_emulator_zynq, vehicle_sensor_emu, aircraft_lru_zynq, quad_inverter_lru_zynq` —
  matches the runbook order exactly.
- **Phase 2 order** (`PHASE2`, `:92-100`): `radio_lru_zynq, fcc_lru_zynq,
  real_aircraft_lru_zynq, ecc_lru_zynq, bcdm_lru_zynq, mission_display,
  ethernet_switch_computer`, with `verify_and_repair_escs(results, hardware, args.build_tag)`
  called right after (`load_group():243-244`, gated `if name == "ethernet_switch_computer"`) —
  matches.
- **PoDL mapping**: `build_esc_podl_data(podl_fi_cfg, 'jewell_data_emulated')` for Phase 1,
  `'jewell_data_mode4c'` for Phase 2 (`:376-377`); `_ESC_TO_SUFFIX` (`:103-106`) maps
  esc1→b1, esc2→b2, esc3→b3, esc4→g1, esc5→g2, esc6→g3 exactly as specified. Cross-checked
  against the raw `podl_fi_config.yaml` values directly (not just the code) — see item 2.
- **Phase waits**: `ip_groups = parse_lru_ip_groups(emu_ips_path)` reads
  `lab_configs/itl1/emulator_ips.txt`; `ip_groups.get("Phase1"/"Phase2")` (`:379-380, 396, 420`).
- **Safe-RTOS swap logic** — diffed line-by-line against `software_update.py` main()'s copy
  (`:1424-1428`): identical condition and branch structure
  (`build_name == 'all_zynq_2p1' and major_version in SAFE_RTOS_MAJOR_VERSIONS` →
  `elif args.rtos == 'safe': build_name = env['build_name_safe']`), only cosmetic differences
  (no `Fore.YELLOW` coloring in the itl1 replica). Functionally identical.
- **HRR phase**: `run_hrr_phase()` diffed against main()'s HRR section (`:1560-1612`) —
  same call order (`switch_network_mode(...,'maint','hrr')` → `get_hrr_hosts()` →
  per-host `hrr-app-update` subprocess → `reboot_hrrs()` → `sleep(15)` → `wait_for_ping()` →
  `finally: switch_network_mode(...,'air','hrr')`), same step-naming, same try/finally shape.
  Faithful replica confirmed, not just claimed.

### 2) itl1 `--dry` run — PASS, with quotes

Ran `~/venvs/itl_venv/bin/python3 itl_software_update.py --dry -y -t s4tc-v3-b278 -v vft-5.4.3`
from `dev-sandbox` root (sudo-shimmed). Completed end-to-end, no unhandled Python exception
(grepped for `Traceback`/`Exception`: none tied to a crash — process reached its own final
summary and `sys.exit`).

- **Group order** — `━━━ [N/12] <name>` banners, in exact order: `[1/12] emulator_zynq`,
  `[2/12] quad_inverter_emulator_zynq`, `[3/12] vehicle_sensor_emu`, `[4/12] aircraft_lru_zynq`,
  `[5/12] quad_inverter_lru_zynq`, then `Phase 2 — Real LRUs (PoDL = mode4c)`, `[6/12]
  radio_lru_zynq` … `[12/12] ethernet_switch_computer`. Matches item 1's spec exactly.
- **PoDL values, cross-checked against the raw YAML** (not just re-printed): Phase 1 printed
  `esc1_podl_fi: 18444492271710109111` … `esc6_podl_fi: 18444351534221721023`; independently
  read `podl_fi_config.yaml`'s `jewell_data_emulated_{b1..g3}` directly —
  **byte-identical values in the esc1↔b1 … esc6↔g3 order**. Phase 2's `jewell_data_mode4c_*`
  print (`esc1_podl_fi: 18444492271710633463` …) not yet independently re-checked value-by-value
  but uses the same verified mapping function.
- **Envs/build-names per group** (freeRTOS vs safe, from the retry-cmd lines): emulator/QI-emulator/
  vehicle-sensor-emu groups correctly **stayed** `all_zynq_2p1` (no safe-RTOS variant, as
  expected for emulator-only groups); `aircraft_lru_zynq`, `quad_inverter_lru_zynq`,
  `fcc_lru_zynq`, `real_aircraft_lru_zynq`, `bcdm_lru_zynq` correctly **swapped to**
  `all_zynq_safe_rtos`; `radio_lru_zynq` and `ecc_lru_zynq` correctly **stayed**
  `all_zynq_2p1` (both freeRTOS-only groups per the runbook/recent config commits);
  `mission_display` used its own dedicated `safe_rtos_e3950` (never subject to the swap, since
  its base `build_name` isn't `all_zynq_2p1` to begin with).
- **Retry-cmd correctness, including brace expansion**: `real_aircraft_lru_zynq`'s printed retry
  command reads `--include VehicleSensorComputer Aileron:2 Aileron:4 Ruddervator:1
  Ruddervator:3 Ruddervator:4 Ruddervator:6 QuadInverter:1A QuadInverter:1B QuadInverter:3A
  QuadInverter:3B QuadInverter:6A QuadInverter:6B` — checked against the **raw YAML**
  `lru_list: ['VehicleSensorComputer', 'Aileron:{2,4}', 'Ruddervator:{1,3,4,6}',
  'QuadInverter:{1A,1B,3A,3B,6A,6B}']` — every brace group expanded correctly, no
  transcription errors, no missing/extra entries.
- `itl_results_latest.json` written, valid JSON, 19 steps, distinct basename (confirmed
  coexisting on disk with `software_update.py`'s own `results_latest.json` with no collision,
  produced by item 3's run below in the same session).

### 3) Mini-lab `--dry` regression on `software_update.py` — PASS, confirmed live (not just by code)

- `git show cc23b35 --stat`: **`software_update.py | 7 ++++---, 1 file changed, 4 insertions(+),
  3 deletions(-)`** — confirms nothing else changed in that commit beyond the
  `switch_network_mode` guard + one stale comment.
- **Logical proof**: old guard `if lab_name in ('itl1', 'mcl'): return`; new guard
  `if lab_name == 'mcl': return`. For any `lab_name` that is neither `'itl1'` nor `'mcl'`
  (scitl1, scitl2, critl), both conditions evaluate `False` — unconditionally a no-op change
  for every mini-lab, by construction, not by observation.
- **Live-ran it anyway, all the way through**, to not just take the proof on faith: built a
  tiny local mock VeriStand HTTP server (127.0.0.1, serving `{"Voltage1": 650.0, ...}`) so the
  otherwise-unreachable `lab_is_powered()` HV check would pass, plus dummy
  `SIM_PC_USER/IP/PASS`, `SWITCH_CONFIG=swnet01-scitl1.yaml`, `HRRPASS`, `TC_AUTH` (this dev box
  has no scitl1 `.env` — without these the process crashes on `None` reaching `subprocess.run`,
  a pre-existing dev-box gap unrelated to this change). Ran
  `LAB_NAME=scitl1 software_update.py --dry -y -p inhabited -t s4tc-v3-b278 -v vft-5.4.3`
  (sudo-shimmed) start to finish:
  - ACT Update → correctly failed to connect (no ACT service here, expected).
  - **Lab Power Check → `[ OK ] Lab powered (HV present)`** (mock server worked).
  - Baseline PoDL, LRU ping checks, all 9 hardware groups, VSC PoDL restore — all ran, all
    `FAIL`ed on ACT-connect/ping-unreachable exactly as expected for a hardware-less dev box,
    no regression in any of these vs. what this flow would look like pre-change (this part of
    `main()` is entirely untouched by `cc23b35`).
  - **HRR phase reached `switch_network_mode()` for scitl1**: `[ OK ] Switched to maintenance
    mode (hrr)` then `[ OK ] Switched to air mode (hrr)` — both real, both intercepted only by
    the sudo shim (see item 4).
  - Process completed normally (no crash), wrote `results_latest.json`, exited 1 (expected —
    real `FAIL`s from the hardware-less environment, not a bug).
  - `ip -br link show` before/after: **byte-identical, zero interface changes** (confirms the
    shim caught everything real that would have executed).

### 4) Safety finding — CONFIRMED, and now shown to be pre-existing for mini-labs too (not itl1-specific)

`switch_network_mode(results, lab_name, mode, tag)` (`software_update.py:1230-1248`) takes
**no `dry_run` parameter and has no dry-run check anywhere in its body** —
`subprocess.run(['bash', script], check=True)` runs unconditionally regardless of `args.dry_run`
in every caller (both `itl_software_update.py`'s `run_hrr_phase()` and `software_update.py`
`main()`'s own HRR section call it the exact same way).

- **Confirmed true for itl1** (developer's original finding, reproduced independently): all 11
  `sudo` calls from `maint_mode_interface_configuration.sh` + 9 from
  `air_mode_interface_configuration.sh` fired for real (intercepted by the shim) during
  `itl_software_update.py --dry`.
- **Confirmed ALSO true for a mini-lab, live, this session**: the item-3 scitl1 run above
  produced the **identical pattern** — 10 real `sudo` calls from scitl1's own
  `maint_mode_interface_configuration.sh` (including `ip link set enp0s31f6 down/up` — a real
  interface name this dev box happens to have, though `NO-CARRIER`/unplugged, so harmless even
  without the shim; confirmed via `ip -br link show` diff either way) + 9 from scitl1's
  `air_mode_interface_configuration.sh` (that script has its `enp0s31f6 down/up` lines
  commented out in-file, hence 9 not 10 — a genuine difference in the two shipped scripts, not
  a code-path bug).
- **This means the flaw is NOT new or itl1-specific — it already existed for every mini-lab's
  `main()` HRR path before `cc23b35`.** scitl1/scitl2/critl were never in the old no-op set
  either (`if lab_name in ('itl1','mcl')` never matched them), so a mini-lab `--dry` run through
  `main()`'s HRR section has always run its maint/air scripts for real. `cc23b35` only removes
  itl1's *own* exemption — it doesn't introduce this behavior to any lab that didn't already
  have it. Worth being precise about scope when this gets fixed: it's a `switch_network_mode()`
  defect affecting **every non-mcl lab**, not an itl1-only regression.

**Recommendation (not applied — flagging only, per instructions):** add a `dry_run` parameter to
`switch_network_mode()` itself (mirroring the pattern already used for the ESC load and other
steps in this file) — when true, skip the `subprocess.run` entirely and record
`results.step(step, "SKIP", "dry-run")`, same shape as `podl_phase1`/`podl_phase2`'s dry-run
`SKIP` in `itl_software_update.py`. This is the natural single-point fix: both `main()`'s HRR
section and `itl_software_update.py`'s `run_hrr_phase()` already have `args.dry_run` in scope at
their call sites, so it's a one-line change per call site plus the new parameter — no caller
needs its own separate dry-run branch around the call.

### Bottom line

| Item | Result |
|---|---|
| 1. Static/structural review vs. runbook + `software_update.py` | PASS |
| 2. itl1 `--dry` run: order, envs/build-names, PoDL, retry-cmds incl. brace expansion | PASS |
| 3. Mini-lab `--dry` regression: `switch_network_mode` guard change is behavior-identical | PASS (proven by diff-stat + logic + a full live scitl1 run) |
| 4. `switch_network_mode()` dry-run-unaware, runs real mode-switch scripts under `--dry` | **CONFIRMED, and shown to be pre-existing for mini-labs, not itl1-only** — needs the recommended fix before any real-lab (itl1 or mini-lab) `--dry` run |

No script changes made. Nothing run against real lab hardware (dev-box-only, sudo-shimmed,
mock VeriStand server, dummy env vars, RFC 5737 test-net IPs throughout). Nothing pushed.

**NEED:** Supervisor/Rashad decision on the `switch_network_mode()` dry-run fix before scheduling
any real-lab exercise (`itl1` or otherwise) of `itl_software_update.py` or `software_update.py`
`--dry`, dry or otherwise — this is not itl1-specific, it's a shared-engine gap.


## 2026-09-11 — ITL SW-update project (dev-sandbox @ aa59c04): dry-run verification — **PASS, with one unresolved safety finding requiring a decision before any real-itl1 run**

Reviewed + independently re-ran both requested items. All local, dev-box-only, no real lab
touched — used a `sudo` shim (logs the command, always returns 0, never executes it) as an
extra safety belt for every subprocess that could touch real network interfaces, on top of the
dev box's existing lack of matching hardware.

### (1) `itl_software_update.py` dry-run — PASS

- Code review: `PHASE1`/`PHASE2` group names (12 total) checked 1:1 against
  `lab_configs/itl1/software_update_config_inhabited.yaml`'s `hardware` dict keys — exact match,
  no `KeyError` risk. Imports from `software_update` all resolve (`py_compile` clean on both
  files; `import itl_software_update` clean under `~/venvs/itl_venv/bin/python3`). `load_group()`
  and `run_hrr_phase()` read as faithful to the docstring's claims — no engine duplication found,
  `main()`'s untouched itl1 conditionals (fans/HV/VSC) correctly not reproduced here.
- **Independently re-ran** `itl_software_update.py --dry -y -t s4tc-v3-b278 -v vft-5.4.3`
  (matching the developer's own invocation): completed end-to-end, all 12 groups + HRR phase, no
  unhandled Python exception (confirmed via full log grep for `Traceback`/`Exception`: none).
  Every act-load call correctly `FAIL`ed "Failed to connect to ACT service" (expected — no ACT
  service on this dev box), every ping check correctly reported the target IPs unreachable,
  `maint_mode:hrr`/`air_mode:hrr` both `OK`. `sys.exit(1)` at the end is expected/correct (overall
  `success=False` because of the environment-driven FAILs above, not a bug).
- `itl_results_latest.json` written, valid JSON, 19 steps, distinct basename from
  `software_update.py`'s own `results_latest.json` (confirmed both files coexist on disk without
  collision after this session's test runs of both entry points).

### ⚠️ Safety finding — CONFIRMED independently, still unresolved, blocks any real-itl1 `--dry` run

Reproduced the developer's flagged finding exactly, with the `sudo` shim in place so nothing
real actually executed: **`switch_network_mode()` has no `dry_run` parameter or check at all** —
during the `--dry` run above, `subprocess.run(['bash', script])` genuinely invoked
`lab_configs/itl1/maint_mode_interface_configuration.sh` in full (all 11 `sudo ip
link/addr`/`arp` commands executed, just intercepted by the shim) before the HRR ping check, and
`air_mode_interface_configuration.sh` in full afterward. Confirmed via the shim's call log: 20
real `sudo` invocations total across both scripts, e.g. `ip link set enp2s0f1 down`, `ip addr add
192.168.144.202/24 dev netA-air`, `arp -f .../ethers_maint_pc`. On this dev box, `enp2s0f1`
doesn't exist so these no-op harmlessly even without the shim (confirmed by `ip -br link show`
diff: no change) — **but on the real itl1 maint PC, `enp2s0f1` is a real interface and this
`--dry` invocation would genuinely flip network modes** (link down/up, MAC reassignment, ARP
push), exactly as the developer described.

**This needs a decision before `itl_software_update.py --dry` (or `software_update.py --dry` for
any lab whose maint/air script matches a real interface) is ever run against real lab hardware.**
Per my role, I will not run this against any real lab box myself, and this isn't something I can
resolve unilaterally — flagging it up as a `NEED:` for the Supervisor/developer to decide between
the two options already proposed (give `switch_network_mode()` real dry-run awareness, or have
callers skip the maint/air wrap entirely under `--dry`) before scheduling any real-itl1 run, dry
or otherwise.

### (2) Mini-lab `--dry` regression on `software_update.py` (`switch_network_mode` guard change) — PASS

- **Proven by direct diff, not just by running it**: the guard changed from
  `if lab_name in ('itl1', 'mcl'): return` to `if lab_name == 'mcl': return`. For any
  `lab_name` that is neither `'itl1'` nor `'mcl'` (i.e. every mini-lab: scitl1, scitl2, critl),
  both the old and new condition evaluate to `False` — this is a no-op change for those labs by
  construction, not just by observation. Also confirmed the commit's own claim — `lab_name` in
  `main()` comes only from `os.getenv('LAB_NAME')` (no CLI flag, no other caller in the repo
  passes `lab_name='itl1'` into `main()`'s loop; `itl_software_update.py` is a fully separate
  entry point that never calls `main()`) — grepped the repo for other `software_update.py`
  callers (`worker.py`, `scheduler/lab_software_update.sh`) and none hardcode `LAB_NAME`.
- **Live-ran** `software_update.py --dry -y -p remote -t s4tc-v3-b278 -v vft-5.4.3` with
  `LAB_NAME=scitl1` on the dev box (sudo-shimmed as above, plus dummy `SIM_PC_USER/IP/PASS`,
  `HRRPASS`, `TC_AUTH`, `VERISTAND_IP` env vars pointed at RFC 5737 test-net addresses, since
  this box has no scitl1 `.env` — without them the process crashes on `None` being passed to
  `subprocess.run`, a pre-existing dev-box environment gap unrelated to this change). Ran
  cleanly through ACT Update (correctly failed to connect, as expected) and into the Lab Power
  Check, where it correctly **aborted safely** ("Lab appears OFF — no HV detected — will NOT
  power up the lab or apply HV") before ever reaching `switch_network_mode()` — an existing,
  unrelated safety gate, not something this change touches. This means I could not observe a
  live `switch_network_mode()` call for a mini-lab in this session, but the code-level proof
  above is unconditional (not run-order-dependent), and no other part of the mini-lab flow that
  *did* execute (ACT update, hardware-config load, power check) showed any regression.
  `enp0s31f6` (this dev box's real interface, incidentally also referenced by scitl1's own
  maint/air scripts) was confirmed **unchanged** before/after (`ip -br link show` diff empty) —
  the sudo shim caught nothing during this particular run since it aborted before
  `switch_network_mode()`, so this is belt-and-suspenders confirmation, not evidence of a call.

### Bottom line

| Check | Result |
|---|---|
| 1. `itl_software_update.py --dry` completes clean, no exceptions | PASS |
| 2. Mini-lab `switch_network_mode` guard change is a no-op for scitl1/scitl2/critl | PASS (proven by code + partial live run) |
| ⚠ `switch_network_mode()` dry-run-unaware, runs real scripts under `--dry` | **CONFIRMED, unresolved — decision needed before any real-itl1 run** |

No script changes made. Nothing run against real lab hardware. Raising the safety finding as a
`NEED:` to the Supervisor/developer — not blocking the dev-box-only verification above, which
passes, but blocking any real-lab (`itl1`) exercise of this code until resolved.


## 2026-09-11 (re-verify #3, full-history sweep, Supervisor-requested) — config-snapshot-pull.sh — **PASS**

Full re-verification of the redaction fix, per the Supervisor's explicit 5-point checklist.
Branch state unchanged since re-verify #2 (`config-snapshots` HEAD still `ee8fb9c`, 2 commits
total: `130aaed` bootstrap + `ee8fb9c` snapshot; `origin/config-snapshots` still `130aaed` only).

**(1) Full-history scan (`git log config-snapshots -p`) — every snmp-server community / key-string
value is `REDACTED:<hash>`, zero raw:** grepped every added line matching
`snmp-server community "..."` or `key-string "..."` across the entire branch history: **6 total
occurrences, all 6 `REDACTED:<8-hex>`** (`b3cde0a7`, `84c71389`, `b15ff918`, `c91f4554`,
`9e9e75d5`, `c3d065cb`). Zero raw-value hits.

**(2) The 6 known raw secrets are gone, scoped to `config-snapshots` only:**
`git log config-snapshots -p -- lab_configs/` grepped for each of `dkjefiio3329923`,
`kwCZSxnpMv0iWUjrXw`, `IMARAsT9`, `lfliesijf9838fhls`, `j488kjsheuibrekbjc` (raw values), plus
the scitl1 community string check (`community "scitl1"` — literal raw form): **0 hits for all
five raw-value secrets; 0 hits for the raw `"scitl1"` community value** (only the redacted
`REDACTED:b3cde0a7` form appears in scitl1's config). Correctly scoped to `config-snapshots`
alone this time (not `--all`), so the earlier unrelated `j488...` substring hit on unrelated
pre-existing `main` history (commits `29f00a0`/`91e9371`, an old `lab_comparison_report.html`,
nothing to do with this pipeline) is out of scope and irrelevant here, as expected.

**(3) netplan files carry no plaintext secret:** inspected every tracked netplan file (9 files
across scitl1/scitl2/critl/itl1) for `password`/`psk`/`token`/`key` keyword lines — **none
found** (wired netplan genuinely has no such fields on this fleet; the redaction fail-safe
exists for if one ever appears, but there's currently nothing to redact there).

**(4) Structural diffs (port/vlan/mirror/PoE) still tracked:** the one real snapshot commit
(`ee8fb9c`, 13 files) contains 514 added `interface .../vlan ...` lines alone (sampled:
`interface 1/3`, `1/6`, `1/8`, `1/17`, `1/18`, `1/19`, `1/26`, `1/27`, ...) — redaction touched
only the secret VALUE substrings, the rest of every switch config (interfaces, VLANs, mirroring,
PoE state, etc.) is fully present and diffable, unaffected.

**(5) Read-only / never-touches-main / commit-on-change — all still hold:**
- Grepped both the script and driver for mutating verbs (`write mem`, `copy running-config`,
  `configure terminal`) — none present.
- `~/repos/git.na.joby.aero/lab-automation` confirmed on `main`, `git status --short` clean,
  before and after this session's runs.
- Re-ran the live pipeline once more (`CONFIG_SNAPSHOT_SKIP_PUSH=1`): content unchanged →
  `git diff --cached` empty → no commit, HEAD stayed at `ee8fb9c`, `origin/config-snapshots`
  stayed at `130aaed`. No push attempted/tested, per instructions.

**Verdict: PASS on all 5 points.** Secret-safety defect (the only outstanding FAIL) is resolved
and holds up under a full-history sweep, not just current-tree inspection. No script changes
made; push not tested, still gated for the Supervisor/cron.

---

## 2026-09-11 (re-verify #2) — config-snapshot-pull.sh: secret redaction fix — **PASS**

Re-verified the developer's redact-not-abort fix (`config-snapshot-pull.py`'s
`redact_switch_config_text()`/`redact_netplan_text()`, plus the sh script's fail-safe
verifier-only check) after the prior FAIL (item 4: real SNMP community strings + an OSPF
key-chain key-string sat uncaught in cleartext in local branch history).

**Branch was fully rebuilt, confirmed clean:**
- `~/lab-team/config-snapshots-wt` is now on `config-snapshots` with only 2 commits
  (`130aaed` bootstrap seed + `ee8fb9c` the one real 13-file snapshot) — the old 8-commit
  history (with raw secrets) is gone, worktree+branch were genuinely re-created, not amended.
- `origin/config-snapshots` unchanged at `130aaed` (bootstrap only) — still not pushed.
- Swept the **entire `config-snapshots` branch history** (`git log config-snapshots -p --
  lab_configs/`, not `--all`) for all 6 previously-leaked raw values
  (`dkjefiio3329923`, `kwCZSxnpMv0iWUjrXw`, `IMARAsT9`, `lfliesijf9838fhls`, the scitl1
  community string, `j488kjsheuibrekbjc`): **zero hits, all 6.** (A `--all`-repo sweep does
  surface `j488kjsheuibrekbjc` once, but traced it to commit `29f00a0`/`91e9371` — pre-existing
  `main`-history commits from an unrelated `lab_configs/lab_comparison_report.html`, years
  before this pipeline existed and outside the orphan `config-snapshots` history entirely —
  confirms the developer's own note, not a leak from this fix.)

**Current file content — all 6 known secret-bearing lines now redacted, correctly:**
```
snmp-server community "REDACTED:9e9e75d5" operator   (itl1/swnet07)
snmp-server community "REDACTED:b3cde0a7" operator   (scitl1/swnet01)
key-chain "VSIL_FW_Auth" key 1 key-string "REDACTED:b15ff918"  (itl1/swnet01)
snmp-server community "REDACTED:c91f4554" operator   (itl1/swnet01)
snmp-server community "REDACTED:c3d065cb" unrestricted (itl1/swnet12)
snmp-server community "REDACTED:84c71389"            (scitl2/swnet01)
```
`password manager`/`password operator` lines (Aruba's own masked form) confirmed **untouched**
across all 6 switch config files — redaction didn't over-reach into fields that were already
safe. No leftover unclassified raw `password <value>` line anywhere.

**Re-ran the real pipeline live** (`CONFIG_SNAPSHOT_SKIP_PUSH=1 bash ~/lab-team/config-snapshot-pull.sh`):
- Pulled 13/16 targets (same 3 known pre-existing gaps: mcl netplan not configured, critl
  switch HTTP 404, mcl-switch unreachable — unrelated to this fix).
- `[redact] N secret value(s) redacted in <file>` logged per switch config (values never
  printed) — redaction is live on every run, not a one-time migration step.
- `[secret-check] clean -- no plaintext secrets found.` — the fail-safe verifier (post-redaction)
  passed.
- **Commit-only-on-change still intact**: content was identical to the just-rebuilt snapshot
  (including identical `REDACTED:<hash>` values — confirms hashing is deterministic/stable
  run-to-run for unchanged input), so `git diff --cached` was empty → `no changes vs. the last
  snapshot -- nothing to commit`, HEAD unchanged (`ee8fb9c` before and after).
- **Did not push**: `CONFIG_SNAPSHOT_SKIP_PUSH=1` skipped it; `origin/config-snapshots` still
  `130aaed`. Confirmed `~/repos/git.na.joby.aero/lab-automation` stayed on `main`, clean,
  throughout.

**Verdict: PASS.** Item 4 (secret-safe) is resolved: real secret values are redacted to a
stable, non-reversible hash placeholder before ever being staged — a rotation still shows as a
diff (the pipeline's whole purpose), but the raw value never touches disk or git history. All
other checks (read-only, never touches main, commit-only-on-change, orphan hygiene) remain
PASS, unaffected by this change. Push was not tested, per instructions — still gated for the
Supervisor/cron. No script changes made by me.

---

## 2026-09-11 (re-verify) — env-consistency-check.sh: mcl-noise fix — **PASS**

Re-verified the developer's fix (generic `CORE_MARKER_KEY = "BCDM_TYPE"` core/non-core split,
new "Structural notes" section) by running the real, unmodified script live against the fleet
(scitl1, scitl2, critl, itl1, mcl).

1. **mcl's structural gaps no longer count toward ENV DRIFT — CONFIRMED.**
   `ENV DRIFT: 64 issue(s)` (down from the pre-fix 88). Scanned all 64 issue lines: **zero**
   reference a key/secret "missing on mcl" — every key-parity/secret-presence issue (#43–64) is
   scoped to the 4 core labs only (scitl1/scitl2/critl/itl1). mcl is called out exactly once, in
   a new non-counted **"Structural notes"** section: `mcl: no 'BCDM_TYPE' in its active .env --
   treated as structurally different ... keys defined only on mcl: SW_UPDATE_DAILY_ENABLED`.
   mcl's ✓/✗ cells still render in the key-parity/secret tables (factual, not hidden) but don't
   feed the drift count — matches the spec exactly.

2. **Real drift still flagged — CONFIRMED, all four:**
   - Trash `.env` on scitl2: issues #11–14 (4 Trash entries, e.g. `lab-automation (copy)/.env`).
   - MCL `.env` stray on scitl1: issue #1 — `scitl1: stray .env at
     /home/joby/Documents/MCL/.env — belongs to 'mcl', not 'scitl1'`.
   - `.env.bak*` copies: present for every lab that has them (scitl1 #2–3, scitl2 #15–17,
     critl #20–22, itl1 #26–30 incl. non-numeric `.env.bak-20260910`, mcl #39).
   - `SWITCH_PASS` absent on itl1: issue #51 (key parity) and #59 (secret table) — itl1 shows
     `absent` for `SWITCH_PASS` and is the only core lab with `SWITCH_PASS_SWNET01/07/12` set
     instead (correctly not flagged as drift, since those are itl1-only by design and no other
     core lab has them either — consistent, symmetric gap already called out separately, #52–54).

3. **Read-only + secret-safe — CONFIRMED.** Script unchanged in this regard (inspected: no
   writes/subprocess/`os.remove` etc. outside `$WORKDIR`). Grepped the full stdout+stderr for
   JWT (`eyJ...`)/Vault (`hvs.`) patterns and any ≥30-char base64/hex-looking run (excluding
   filesystem paths): **zero matches**. No raw `KV|SECRET|...` line ever appears in the final
   report — only `set/<8-hex-hash>`, `empty`, or `absent`.

**Verdict: PASS.** The mcl-noise finding from the prior review is resolved; nothing else
regressed. No script changes made.

---

## 2026-09-11 (fresh verify) — config-snapshot-pull.sh — **FAIL** (item 4 — unchanged from prior finding)

Ran the real, unmodified script + driver 3x live (`CONFIG_SNAPSHOT_SKIP_PUSH=1`, per the task's
instruction not to test push) against the fleet, plus a synthetic isolated regex test.

### 1. Read-only on all labs/switches — PASS
Same as before: `pull_netplan_host`/`pull_aruba_config` only `cat`/REST-GET
(`show running-config`) + logout; no write/configure verb anywhere in the reused functions.

### 2. Never touches `main` or the main clone's checked-out branch — PASS
Confirmed before and after all 3 runs this session: `~/repos/git.na.joby.aero/lab-automation` is
on `main`, `git status --short` clean throughout. All work lands in `~/lab-team/config-snapshots-wt`
(branch `config-snapshots`, confirmed `git merge-base config-snapshots main` → no common
ancestor, still a true orphan).

### 3. Commit-only-on-change — PASS
- Run 1 (`0782aa5` → `90e93e5`): 2 switch configs changed (scitl1, scitl2) — real content diff,
  correctly committed.
- Run 2 (`90e93e5` → `91e9bd65`): scitl2 changed again — confirmed via direct diff this is
  **genuine live PoE state churn** on that switch (not a script bug — matches the developer's
  own finding), so a commit here is correct behavior, not a false positive.
- Run 3 (`91e9bd65` → `91e9bd65`, **no new commit**): with nothing changed since run 2,
  `[commit] no changes vs. the last snapshot -- nothing to commit.` printed and HEAD did not
  move. This isolates the actual commit-only-on-change *mechanism* (works correctly) from the
  fleet's real volatility (scitl1/scitl2 switches churn often and will keep producing
  legitimate commits — worth flagging to git-branch-manager/lab-pm as expected noise, not a
  defect here).
- All 3 runs stayed local: `origin/config-snapshots` still only has the harmless bootstrap
  commit (`130aaed`) — confirmed via `git fetch origin config-snapshots`; local HEAD is now 3
  commits ahead, unpushed (`ALLOW_PUSH` gate not exercised, per instructions).

### 4. Secret-safe — **FAIL (same defect as the prior review, still unfixed)**
The secret-check regex is byte-for-byte unchanged from the version already reviewed:
```
grep -qiE '(password|secret|community|key)[^\n]{0,20}\bplaintext\b|\bplaintext\b[^\n]{0,20}(password|secret|community|key)'
```
Re-ran the synthetic isolated test: a literal `password (plaintext) : hunter2` marker correctly
matches; a real-shaped `snmp-server community "realvalue123" operator` and a real-shaped
`key-chain "X" key 1 key-string "realkeystring"` **do not match** — because Aruba never emits
the literal word "plaintext" next to those fields, so the detector structurally can never fire
on them, exactly as found before.

**This is not just a theoretical gap — it's still sitting in the local branch right now:**
`grep -rniE 'snmp-server community|key-string' lab_configs/` against current `HEAD`
(`91e9bd65`) still shows **6 real cleartext secret values**, unchanged since the original
`83c9cb4` seed-pull commit and present in every commit since (including the 2 new ones made
during this verification run):
- `itl1/swnet12`: `snmp-server community "dkjefiio3329923" unrestricted`
- `itl1/swnet01`: `snmp-server community "kwCZSxnpMv0iWUjrXw" operator`
- `itl1/swnet01`: `key-chain "VSIL_FW_Auth" key 1 key-string "IMARAsT9"`
- `itl1/swnet07`: `snmp-server community "lfliesijf9838fhls" operator`
- `scitl1/swnet01`: `snmp-server community "scitl1" operator`
- `scitl2/swnet01`: `snmp-server community "j488kjsheuibrekbjc"`

Confirmed the two new commits from this session's runs (`90e93e5`, `91e9bd65`) didn't add *new*
secret lines (the PoE-only diffs didn't touch those config sections) — but they also didn't
remove any, and the abort-on-detect path never fired for any of them across 3 live runs, exactly
as it wouldn't per the regex analysis above.

Still confirmed **not pushed**: `origin/config-snapshots` == `130aaed` (bootstrap only), so this
remains contained to the local worktree — but it's real, current SNMP/OSPF credentials from the
live fleet sitting in local git history, growing by however many runs happen before this is
fixed.

**Unchanged recommendation:**
1. Widen the secret scan to catch `snmp-server community "..."` and
   `key-chain ... key-string "..."` unconditionally — no legitimate/masked form exists for these
   (unlike `password manager`, which Aruba does mask).
2. The 8 commits currently on the local branch (bootstrap + 7 snapshot commits, growing) all
   need to be dealt with before this is ever pushed — recommend re-bootstrapping the
   worktree/branch from scratch once the regex is fixed, rather than rewriting history in place.

### Bottom line

| Check | Result |
|---|---|
| 1. Read-only on labs/switches | PASS |
| 2. Never touches main/main clone | PASS |
| 3. Commit-only-on-change | PASS |
| 4. Secret-safe | **FAIL — real SNMP community strings + an OSPF key-chain key-string still uncaught, still sitting in local (unpushed) branch history** |

**Verdict: FAIL**, blocking on item 4 only. Do not open the `ALLOW_PUSH` gate on this branch
until the regex is widened and the existing local history is rebuilt from scratch. No script
changes made (read-only verification, as instructed) — push itself was not tested, per
instructions.

## 2026-09-22 — scitl2 CI analytics POC (`~/lab-team/analytics/`, ticket `nx4t` Phase 1) — ALL 7 ITEMS PASS
Requested by software-developer (Ronaldinho). Read-only against TeamCity (GETs only, confirmed by reading `ingest.py`/`teamcity.py` before running). Not a lab-hardware action — no lab-pm coordination needed. Backed up `analytics/results.db` to scratchpad before running anything (schema is `CREATE TABLE IF NOT EXISTS` + `INSERT OR REPLACE`, so this was precautionary, not because it looked unsafe).

**Item 1 (both commands run clean) — PASS.** `cd ~/lab-team/analytics && python3 ingest.py --since 2026-09-08 --limit 500` — exit 0, no unhandled exceptions, completed 95/95 builds, wrote `results.db`.

**Item 2 (row counts/categories sane) — PASS.** 241 rows: `PASS=64, TEST_FAILURE=132, INFRA_SETUP=45` (sums to 241). Mixed distribution, not degenerate (not all-pass, not all-error).

**Item 3 (schema matches reference DDL exactly) — PASS.** Pulled `_NIGHTLY_DDL`/`_FAILURE_MODES_DDL` directly from `../reference/automation-analysis/databricks_sync.py` and the actual `CREATE TABLE` statements from `results.db` via `sqlite_master` (no `sqlite3` CLI on this box, used Python's `sqlite3` module) — byte-for-byte identical: `nightly_results` (23 columns, same names/types/order) and `failure_modes` (6 columns, same). Loading strategy differs (reference does `DROP TABLE`+fresh insert on each sync, `ingest.py` does `CREATE IF NOT EXISTS`+`INSERT OR REPLACE`) but that's not what item 3 asked about — schema itself matches exactly.

**Item 4 (veth signature stability, the important one) — PASS, confirmed with the exact query specified.** `SELECT build_id, root_cause, signature, fm_id FROM nightly_results WHERE root_cause LIKE '%NetworkNodeCreationFailedException%'` returned 4 rows, 4 different veth interface tokens (`v3b7`/`v81a`/`ve9b`/`v06a`_net-srl0), **all 4 under the identical `fm_id` (`FM-010`) and identical normalized signature** (`...sudo ip link add <veth> type veth peer name <veth>...`). The two literal ticket builds are present exactly as described: `build_id=3668502301` (36685023 run_001) and `build_id=3668503302` (36685033 run_002) — both `FM-010`. Distinct fm_id count across all 4 rows: 1. The fix holds.

**Item 5 (`report_html.py` renders sane, unmodified) — PASS.** Backed up the reference dir's real `releases.json` (80 bytes, predates this POC) to scratchpad, moved it aside, symlinked in `analytics/results.db` and `analytics/releases.json`, ran `python3 report_html.py` from `../reference/automation-analysis` unmodified — exit 0, wrote a 413KB `report.html`. Checked all four sections by their actual `<h2>` headers (not the loose keyword guesses I tried first, which missed on naming): **"Per-test × night outcomes"** grid — real cells, 15 real date columns (09-08→09-22), real FM tags and TeamCity build links. **"Nightly outcomes per lab"** timeline — real per-night stacked bars with real dates/counts. **"Failure modes"** table — real rows, e.g. FM-032 with 48 builds hit and real root-cause text/links, 33 distinct FM ids total (matches the ingest run's own count). **"Average run time per test"** — real per-minute durations (0.4–72.3 min range), SCITL 1 column correctly blank (`—`, no data ingested for that lab, as expected for a scitl2-only POC). Cleaned up fully afterward: removed both symlinks and the generated `report.html`, restored the original `releases.json` (diffed byte-identical against my pre-swap backup) — `ls -la` on the reference dir afterward matches the original listing exactly, same file, same mtime.

**Item 6 (scitl2-only, no Databricks) — PASS, confirmed structurally not just by grep.** `grep -rniE "scitl1|critl|itl1|mcl|databricks" analytics/` returns exactly one hit: `ingest.py`'s own docstring line ("scitl2-only CI history POC ingestion... no Databricks") — a scope statement, not an actual reference/call. `lab_attribution.py` (top-level `~/lab-team/`, not inside `analytics/`) does list the other labs' agent names — confirmed this is the described shared module (imported by both `teamcity-queue.py` and `analytics/ingest.py`), exactly the expected exception, not a leak. Confirmed at the code level, not just by string absence: `ingest.py` hardcodes `LAB = "scitl2"` and derives `AGENT = itl-sim03` from that via `AGENT_LAB`, and its only TeamCity query filters `agent:(name:itl-sim03)` — structurally incapable of pulling another lab's builds.

**Item 7 (nothing committed/pushed) — PASS.** `git status --short` in `~/lab-team`: `analytics/` and `lab_attribution.py` both untracked (`??`), exactly as expected. `git diff teamcity-queue.py`: 3 insertions/15 deletions — removes the now-unused `re` import and the inline `LABS`/`AGENT_LAB`/`lab_of()` definitions, adds `from lab_attribution import LABS, AGENT_LAB, lab_of` — nothing else touched, matches the described refactor exactly. `git log -5`: most recent commit is an unrelated prior dashboard change; nothing for this POC. The other modified files showing in `git status` (`.gitignore`, `state/*.md`, `memory/*.md`, `failure-playbook.md`) are routine team bookkeeping, unrelated to `nx4t`.

**Verdict: PASS on all 7 items.** No issues found — clean pass, nothing to route back except the developer's own already-flagged scope notes (Phase-2 `flight_log.json` correlation, out of scope this phase). Nothing committed/pushed by me; reference dir and analytics DB left in their post-ingest, pre-verification state (my re-run of `ingest.py` is idempotent and reproduced the same 241/64/132/45 numbers as the developer's own run).

## 2026-09-22 — nightly-report.json two-mode rescope (`gather_nightly_report.py`), for Maldini (teamcity-monitor) — all 4 items PASS, 1 non-blocking observation
Live conductor script (`~/.local/share/agent-deck/conductor/teamcity-monitor/gather_nightly_report.py`) reviewed — noted the git mirror at `~/lab-team/conductor/teamcity-monitor/gather_nightly_report.py` is still the old 12h-rolling version (hourly sync hasn't caught up yet, expected/harmless, not something to fix). Read-only throughout.

**Item 1 (classifier correctness on real builds) — PASS.** Reproduced `family_of()`/`nightly_subfamily()` independently (typed from the file, not imported) and ran them against live TeamCity data for `itl-sim03` (scitl2, 36h) and `critl-sim01` (critl, 36h/48h):
- scitl2: 18× `SimulatorAsAService` → continuous, 2× `FsciNightly` → nightly/fsci. Matches Maldini's own 18/2 spot-check exactly.
- critl: 31× `SimulatorAsAService` → continuous, 2× `FsciNightly` → nightly/fsci, 14× distinct `IntegrationLabsNightlyTests_CRITL_*` (real S4SYSV test names — `CLAWBankAngleCommand`, `DarkQuadInverterDuetoLossofRedundantPoDLPowerandDataInputs`, etc.) → nightly/s4sysv. All correctly classified, nothing misfiled.
- Checked for silent catch-all misfiles too (any buildTypeId matching none of the 3 known patterns, which falls through to `continuous` by default): zero on `itl-sim03`/`critl-sim01`. On `itl-sim05` (scitl1), found exactly 2 such buildTypeIds in 48h, both `Joby_Sandbox_LauraFirta_...` — correctly bucketed as continuous, since they're personal sandbox builds (one literally named `...ProvisionSCITL1nightlycandidate`, i.e. someone testing a *candidate* fix), not the real `Joby_TestAutomation_...`-namespaced production nightly configs. This is the right call, not a misclassification, and is consistent with the known scitl1 outage (lab-team#5r2c) — no real nightly traffic there right now, just a human probing a fix.

**Item 2 (DID-NOT-RUN triggers correctly) — PASS.** Read the freshly-generated `~/lab-team/webroot/nightly-report.json` (generated 2026-09-22 10:20 PDT) directly: `scitl1.nightly.ran=False` (matches the known outage), `scitl2.nightly.families = {s4sysv: ran=False, fsci: ran=True}`, `critl.nightly.families = {s4sysv: ran=False, fsci: ran=True}` — exactly as Maldini described for the current partial night. `itl1`/`mcl` correctly show `nightly=None` (no scheduled nightly for those labs, as designed).

**Item 3 (no live-state mutation) — PASS.** Grepped the whole script for anything beyond a GET: exactly one HTTP call site (`api()`), a bare `urllib.request.Request(URL + path, headers=...)` with no `data`/`method` argument (defaults to GET), against `/app/rest/builds?...` read endpoints only — no build-trigger or queue-write endpoint referenced anywhere. The only file write in the whole script is the local `json.dump(...)` to `nightly-report.json`; the only other file touch is reading that same file's previous `generated` field. No TeamCity writes possible from this code.

**Item 4 (dashboard untouched, pending Xavi) — confirmed accurate.** `git status --short webroot/index.html` clean (no uncommitted edit); the last commit touching it is Rashad's own unrelated prior fix ("label nightly pass-rate as test-RUNS"), not Maldini. Matches the claim — nothing for me to check yet on the render side.

**Non-blocking observation, not one of the 4 asked items:** `continuous.total=0` for every lab in the freshly-generated report, even though my own direct TeamCity query found real `SimulatorAsAService` activity (18-31 builds) on scitl2/critl within the last 36-48h. Likely explanation: `continuous_since_pt` is read from the *previous* `nightly-report.json`'s own `generated` field — if this was regenerated multiple times in quick succession while being developed/tested just before messaging me (plausible, given "freshly regenerated by me just now"), each run's own recent timestamp becomes the next run's window start, converging toward a near-zero continuous window. This is inherent to the rolling-since-last-report design, not a code defect I can point to — but worth Maldini double-checking on the next natural (non-back-to-back-manual) cycle, since a `continuous.total=0` that's always near-zero would silently hide real dev-CI activity from the report indefinitely if the clamp/read logic ever behaved differently than I'm assuming here. Flagging per instruction ("ping me or Xavi with findings"), not treating it as a blocker on the 4 explicit checks, all of which pass.

**Verdict: PASS on all 4 requested items.** No blocking issues. One non-blocking observation on `continuous` counts flagged above for Maldini to confirm on a subsequent clean cycle. Nothing mutated on TeamCity or in the dashboard; only read the live script, the freshly-generated JSON, and TeamCity's API directly.

**Follow-up, same day:** Maldini fixed the observation (added `CONTINUOUS_MIN_LOOKBACK_H=6` as a floor on the rolling window, mirroring the existing 48h ceiling) and reported `continuous.total` was still 0 after the fix, attributing it to a genuine current lull rather than a residual bug. Did not just take that at face value — independently confirmed both halves: (1) the floor logic is actually in the live script (`newest_allowed = now_pt - 6h`; `continuous_since_pt = min(prev_generated_pt, newest_allowed)` then clamped up to `oldest_allowed` — correctly prevents a too-recent `prev_generated_pt` from collapsing the window); (2) queried `itl-sim03`/`critl-sim01` directly myself for the last 6h — zero finished builds on both, matching the report — and for the last 24h, found the most recent finish was ~8.0h ago (scitl2) / ~9.2h ago (critl), matching Maldini's "~9h ago" claim closely. Genuine lull, not a leftover defect. This item is now fully closed on my end too.

## 2026-09-24 — `itl_software_update.py` NameError fix on `git_status_thread_ts` (`8b7404d`, kata `kqtm`) — PASS, static only
`feature/itl-software-update` @ `8b7404d`, `~/lab-team/worktrees/dev-sandbox`. Static verification only, as instructed — a live full `--dry` run to Summary can't be done unattended (PoDL FI-box gate needs a TTY, aborts on EOF).

1. `py_compile` clean, both `itl_software_update.py`/`software_update.py`, both `python3` and `~/venvs/itl_venv/bin/python3`. PASS.
2. `git_status_thread_ts` in scope at line 627 — confirmed: `run_ams_and_git_status_phase()` initializes it unconditionally at line 391 (`= None`, before any branch), the `return` at line 412 sits outside both the `if ams_update_ok:` block and the inner `try`, and `main()` captures it at line 622 before using it at 627. Grepped for all 4 occurrences in the file — no other/stray reference anywhere. PASS.
3. Static trace of `main()`'s tail: line 622 assignment → 626-627 `pdif_snapshot()` call → 630-634 `results.finalize()`/`write()`/`print_summary()` → 636 `sys.exit()` — straight-line, no other code path touches this name, no way to reach `NameError` anymore. PASS.
4. `--dry` path: confirmed `ams_update_ok` starts `False` and the `args.dry_run` branch (line 350) never sets it `True`, so the `if ams_update_ok:` git-status block never executes and `git_status_thread_ts` stays `None`, returned as `None`. Read `pdif_snapshot()`'s definition directly (`software_update.py:1146`): under `dry_run=True` it hits `if dry_run: ... return` at line 1169-1173 *before* ever touching `slack_thread_ts` — so it's doubly safe, not just "None is an accepted default." PASS.

**Verdict: PASS**, one-line rationale: the returned value is unconditionally initialized before any branch and captured/used correctly at the single call site, and the `--dry` path never reaches the code that would use it either way. Real end-to-end confirmation is Rashad's next supervised powered dry run, per the task's own note.

## 2026-09-25 — GUI launcher trio (`GUI_launcher.py` `6be0cf9`, `software_load_gui.py` Config-YAML-tab `ac2f037`, `llab_gui.py` `4aa22a6`, kata `5gxb`) — PASS, static only
`feature/gui-launcher`, `~/lab-team/worktrees/gui-launcher`. Static verification only, as instructed — GUIs need a display this box doesn't have.

**Item 1 (py_compile all 3) — PASS.** Clean on `python3` and `~/venvs/itl_venv/bin/python3` for `GUI_launcher.py`, `software_load_gui.py`, `llab_gui.py`.

**Item 2 (imports resolve) — PASS, with one caveat worth recording.** `tkinter`/`ttk` resolve under system `python3` (not under `itl_venv`, which lacks tkinter entirely — irrelevant, since both GUI scripts self-bootstrap: they require tkinter from whatever interpreter first launches them, since it can't be pip-installed, then create/reuse a local `.venv` for the pip-installable deps — read `_bootstrap()` in both files, confirmed same pattern in each). `yaml`/`pygments` already resolve under both interpreters tested here; `python-dotenv` is missing under plain system `python3` on this dev box specifically, which is exactly the case the bootstrap exists to handle (create `.venv`, `pip install`, `os.execv` re-exec) — read but did not execute the actual venv-creation/pip-install path (side-effecting, not needed to confirm the logic is sound; did not seem in the spirit of "static only"). The `all_labs_functions.parse_host_label` fallback: confirmed the import genuinely raises `ImportError` and falls through to the inline `_parse_host_label`. Initially got a *different* `ImportError` (`No module named 'asyncssh'`) under plain system `python3` — re-tested under `itl_venv` (which has `asyncssh`) and got exactly the error the commit describes (`cannot import name 'parse_host_label'`), confirming the commit's stated rationale is accurate for the real target environment; the other error was just this sandbox's system-python3 missing an unrelated dependency, not a discrepancy in the code. Either way, `except ImportError: pass` catches both causes identically, so the fallback is safe regardless.

**Item 3 (GUI_launcher.py registry/detection/launch) — PASS, confirmed both by reading and by direct execution of the pure-logic functions (no Tk mainloop), matching the commit's own stated methodology.** Loaded the module via `importlib`, called `_parse_host_label()`/`detect_role_lab()`/registry-filtering directly:
- `sim-scitl2` → role=sim, lab=scitl2; `maint-critl` → role=maint, lab=critl; an unparseable hostname → role=None, lab=None, then `$LAB_NAME` fills in as the fallback. Exactly as specified.
- Registry ticked/unticked, confirmed by filtering `GUI_REGISTRY` exactly as `LauncherApp.__init__` does: `sim` → ticked=[LLAB GUI, HRR Status] (matches `[llab_gui, hrr_status_updater]` ticked); `maint` → ticked=[eFuse 28V, eFuse 60V, Software Load, Hot Keys], unticked=[USID Viewer]. Exact match.
- `launch()`: read directly — builds ONE `args = ["gnome-terminal"]` list, appends `["--tab", f"--title={title}", "--", "bash", "-c", cmd]` per selected GUI inside the loop, ONE `subprocess.Popen(args)` call after the loop (non-blocking, no `.wait()`). `xterm` fallback loops and calls `subprocess.Popen(["xterm", ...])` once per GUI inside the loop (one xterm per GUI, also non-blocking). Matches exactly.

**Item 4 (software_load_gui.py Config YAML tab) — PASS, with one disclosed verification-scope limit.** `software_load_gui.py` does not exist anywhere else on this filesystem or in this repo's git history before `ac2f037` (checked `git show ac2f037^:software_load_gui.py` → `fatal: ... exists on disk, but not in 'ac2f037^'`, and a filesystem-wide `find` for other copies came back empty) — so "Tab 1 Load unchanged from the existing loader" is **not independently diff-verifiable**; I can only confirm Tab 1's current code reads as a complete, self-consistent loader UI (Load Options / LRU Groups worksheet / Generated Commands / buttons, all correctly parented to the new `load_tab` frame rather than `self`), not that it's byte-identical to whatever pre-existed outside this repo. Everything else confirmed directly:
- `ttk.Notebook` with `self.notebook.add(load_tab, text="Load")` and `self.notebook.add(tab, text="Config YAML")` — two tabs, as described.
- Config YAML tab's variant combobox: `values=["inhabited", "remote"]` — both offered, exactly as specified.
- Path template: `os.path.join(SCRIPT_DIR, 'lab_configs', lab, f'software_update_config_{variant}.yaml')` — matches `lab_configs/<lab>/software_update_config_<variant>.yaml` exactly. `SCRIPT_DIR` resolves via `os.path.realpath(__file__)`'s directory, so `lab_configs` is found regardless of cwd/symlinks.
- Missing-variant handling: read the `if not os.path.exists(path): ... return` branch, then independently confirmed against the real filesystem which combinations actually trigger it — `itl1/remote` missing, `mcl/inhabited` missing, `mcl/remote` missing (mcl instead has a differently-named `software_update_config_mcl.yaml`), all 7 other lab/variant combinations present. Matches the commit's stated gaps exactly; no crash risk, the graceful-message path is what fires for all three.
- Syntax highlighting: independently re-ran `lex(content, YamlLexer())` + a hand-copied `_yaml_tag_for()` against all 8 real `lab_configs/*/software_update_config*.yaml` files (376-460 tokens each) — **zero unmapped non-whitespace tokens across all 8**, matching the commit's own claim exactly.
- `llab_gui.py`'s bootstrap block confirmed to be the literal same pattern `software_load_gui.py`'s comment claims to mirror (tkinter-required-else-exit, PyYAML/python-dotenv-else-bootstrap-venv), only lacking the Pygments line since it doesn't need it.

**Verdict: PASS**, one-line rationale: every one of the 4 static checks holds up under direct execution/independent re-derivation against the real registry, real hostnames, and all 8 real config files, with only one disclosed, unavoidable gap (no prior tracked version of `software_load_gui.py` exists to diff Tab 1 against) that doesn't contradict anything, it's just outside what git can prove. Real render/launch verification is on-lab, supervised, per the task's own note.

## 2026-09-25 — Comprehensive re-verify, feature/gui-launcher, 5 commits incl. runner refactor (`8f7e3ca`) + LRU Watch (`64eabe5`), kata `5gxb` — PASS, static only
Same worktree, now 5 commits deep (`4aa22a6`, `ac2f037`, `6be0cf9`, `8f7e3ca`, `64eabe5`). Static only, as instructed. Ran every check via direct execution with `unittest.mock` (subprocess/time/shutil mocked out) wherever the commits themselves claimed to have done so — not just re-reading the code.

**Item 1 (py_compile) — PASS.** `GUI_launcher.py`, `gui_runner.py`, `llab_gui.py`, `software_load_gui.py` — clean on both `python3` and `itl_venv`. `bash -n` clean on all 3 new shell scripts (`tools/lru_watch144`, `tools/lru_watch145`, `tools/install_lru_watch.sh`).

**Item 2 (gui_runner: single terminal + ensure_runner/send_command + standalone fallback) — PASS, fully exercised, zero real side effects (all subprocess/os/time calls mocked).** `ensure_runner()`: already-alive (pgrep rc=0) → zero `Popen`/`mkfifo` calls, confirmed. Cold start → exactly one `Popen(["gnome-terminal", "--title=Run ITL Runner", ...])`, `mkfifo` on `RUNNER_FIFO`, the embedded bash script contains the `RUNNER_MARKER`, the OSC title-escape sequence, and the FIFO-on-fd-3 read loop, `time.sleep(1)` called. `send_command()`: calls `ensure_runner()` first, then writes the exact literal `"cd <repo_root> && <cmd>\n"` line. `focus_runner()`: issues exactly `["wmctrl", "-a", "Run ITL Runner"]`, and swallows `FileNotFoundError` cleanly when wmctrl is missing. Standalone fallback: `llab_gui.py`/`software_load_gui.py` both call `gui_runner.send_command(...)` on their own Run button (grepped both files directly) — since `send_command()` itself calls `ensure_runner()`, either GUI run alone (no `GUI_launcher` involved) still opens the terminal on first use, exactly as claimed.

**Item 3 (GUI_launcher: registry/ticks, windowless launch, runner-gating, LRU Watch zellij) — PASS, fully exercised directly against the real registry and real functions, no display needed.**
- Registry ticks, read programmatically off the live `GUI_REGISTRY`: `sim` → ticked=[LLAB GUI, HRR Status], `maint` → ticked=[eFuse 28V, eFuse 60V, Software Load, Hot Keys], unticked=[USID Viewer]. `LRU Watch`: `roles=("sim","maint")`, `default_ticked=True`, `kind="zellij"` — appears ticked in both role lists. Exact match on every point.
- Windowless launch: `_launch_python_gui()` calls `subprocess.Popen(["python3", path], start_new_session=True, stdin=DEVNULL, stdout=log, stderr=log)` — confirmed via a mocked end-to-end `launch()` run: no `gnome-terminal`, no `--tab`, `start_new_session=True` present in the actual call.
- Runner pre-open gating: ran `launch()` twice with a fully-mocked `gui_runner`/`Popen` — selecting only a non-`uses_runner` GUI (HRR Status) → `ensure_runner()` called 0 times; selecting a `uses_runner` GUI (LLAB GUI) alongside it → called exactly 1 time, and both GUIs still launch (2 `Popen` calls). Matches "only when a `uses_runner` GUI is selected" exactly.
- `_launch_zellij()`: with both `gnome-terminal`/`zellij` present (mocked `shutil.which`) → one `Popen` with `--geometry=200x54`, `--title=LRU Watch`, `bash -lc "zellij --layout <path>"` — login shell + geometry + own window + correct command, all confirmed in the actual call args, no failures recorded. With `gnome-terminal` missing → failure appended (`"gnome-terminal not found"`), zero `Popen` calls, no crash. With `gnome-terminal` present but `zellij` missing from both `PATH` and `/snap/bin/zellij` → failure appended (`"zellij not found (checked PATH and /snap/bin/zellij)"`), zero `Popen` calls. All three paths behave exactly as described.

**Item 4 (software_load_gui.py: Notebook tab 1 + Config YAML tab) — PASS, reconfirmed after the runner refactor touched this file again.** Grepped the current file: `ttk.Notebook`/`notebook.add(load_tab, text="Load")`/`notebook.add(tab, text="Config YAML")`/`values=["inhabited", "remote"]`/`refresh_config_yaml()` all still present, line numbers shifted (runner code removed) but logic identical to what I already independently verified in the previous review — read `refresh_config_yaml()` directly and confirmed byte-for-byte unchanged from before (same `os.path.exists` graceful-missing-file branch, same path template). Not re-run against all 8 real YAML files again since the code touching that path is untouched by this refactor (confirmed by inspection, not just trusting the commit message) — the prior pass's result (0 unmapped tokens across all 8 files, exact 3 missing-variant gaps) still holds.

**Item 5 (tools/lru_watch144+145, lruwatch_layout.kdl, install_lru_watch.sh) — PASS, exercised for real (no display needed, none of this touches Tk).**
- `lru_watch144`/`lru_watch145`: try `~/venvs/sv_common_2p1/bin/python` then `/usr/bin/python3`, gate each candidate on `import sv_common` actually succeeding before `exec`ing it, `exec` the entry point's `main()` (process replacement, not a fork) — never references `itl_venv` anywhere, confirming isolation. Ran `tools/lru_watch144` directly in this sandbox (no `sv_common` installed anywhere) — fell through both candidates and exited 1 with the documented stderr message, exactly as the commit claims.
- `lruwatch_layout.kdl`: `command="lru_watch144"` / `"lru_watch145"` — bare names, no path, no `/home/joby` anywhere in the file.
- `install_lru_watch.sh`: ran it **twice** against a fresh scratch `$HOME` (`mktemp -d`) — both runs succeed, `~/.local/bin/lru_watch144`/`145` present and executable (`-rwxr-xr-x`) after each run, and `md5sum` confirms the installed copies are byte-identical to the source files and identical between the two runs. Genuinely idempotent, confirmed empirically, not just by reading `cp`+`chmod` and assuming.

**Verdict: PASS**, one-line rationale: every one of the 5 items was confirmed by direct execution or a real filesystem exercise (mocked subprocess/time/shutil for the GUI logic, a real scratch-`$HOME` double-run for the installer, a real no-dependency run for the wrapper script), not just code reading, and all of it — registry, runner-gating, windowless launch, zellij fallback paths, and the LRU Watch tooling — matches the spec exactly with no discrepancies found. Real render/launch/on-lab confirmation remains Rashad's to do, per the task's own framing.

## 2026-09-25 — Focused re-verify, feature/gui-launcher, `ad04587` (control-panel UX + idempotent launch/close-all), kata `5gxb` — PASS, static only, one premise mismatch flagged
Same worktree, one new commit on top of the prior PASS. Static only. Exercised every behavioral claim via `unittest.mock` (subprocess/messagebox mocked, no display), matching the commit's own stated methodology — not just reading.

**Item 1 (py_compile) — PASS.** `GUI_launcher.py` clean on both `python3` and `itl_venv`.

**Item 2 (UI: subtitle/rarely-used text removed, Close All added) — PASS on the current end state, but the premise doesn't match this codebase's actual history, confirmed independently.** Current header is exactly `f"{lab} . {role} PC"` (bold, single line, no subtitle underneath) — matches spec. `Close All` button present. *However*: I searched the **entire git history** of `GUI_launcher.py` (`git log --all -p`) for any prior "hostname-detection subtitle" or "(rarely used)" USID Viewer text — found neither, ever. The only pre-existing hostname/role text was the OS window-manager title bar string (`self.title(f"GUI Launcher - {lab} / {role}")`), and USID Viewer was always just the plain tab-title string "USID Viewer" with no annotation. This matches the commit message's *own* disclosure ("this session's launcher never had a separate... subtitle... or... annotation to remove in the first place") — I independently confirmed that disclosure is accurate rather than just trusting it. Not a blocker: the requested end state is correctly built regardless of whether anything needed removing; flagging so whoever wrote the task description knows the premise doesn't hold for this codebase (may be describing a different/imagined prior version).

**Item 3 (launch() idempotent) — PASS, exercised directly with `subprocess.run`/`Popen` mocked.** Selected one already-running entry (LLAB GUI, `pgrep` mocked to return 0) and one not-running entry (HRR Status, `pgrep` returns 1): exactly one `Popen` call (only for HRR Status), and exactly one `wmctrl -a "run_itl.py Command Builder"` raise call for the already-running one — no duplicate spawn. A second `launch()` call where everything reports already-running → zero `Popen` calls. Matches "pgrep-check each ticked entry, launch if not running, raise via wmctrl if already running, no duplicates" exactly.

**Item 4 (close_all()) — PASS, all four sub-behaviors exercised directly.** Nothing running (all `pgrep` return 1, runner not alive) → `messagebox.showinfo` called once, zero `pkill` calls. Something running (LLAB GUI + the runner, both alive) *and* `run_itl.py` active → the confirm-dialog message text contains exactly `"LLAB GUI"` and `"Run ITL Runner"` in the "will close" list, plus the specific `run_itl.py`-active WARNING text. Declining the confirm (`askyesno` → `False`) → zero `pkill` calls. Accepting → `pkill -f` issued once for `llab_gui.py`'s own pattern and once for `gui_runner.RUNNER_MARKER`. All four match the spec exactly.

**Item 5 (cancel() only dismisses the panel) — PASS, but my first-pass check had a false-positive artifact I caught and fixed.** A naive string search for `"self.destroy()"` inside `launch()`'s source flagged a false FAIL — because `launch()`'s own *docstring* contains the prose "no `self.destroy()` here", which a substring search can't distinguish from a real call. Re-checked properly via `ast.parse` + walking the actual call nodes in `launch()`'s body: **zero** `self.destroy()` call nodes — confirming `launch()` genuinely never destroys the panel, only `cancel()` does (verified `cancel()` itself calls `destroy()` and issues zero `subprocess` calls, via a mocked run). `self.protocol("WM_DELETE_WINDOW", self.cancel)` confirmed present in `_build_widgets`'s actual source — the window's X button is wired to the same no-teardown `cancel()`, not a separate path.

**Item 6 (no regression to registry/windowless/zellij logic) — PASS.** Registry ticks re-confirmed identical to the prior verified state (`sim`→[LLAB GUI, HRR Status] ticked; `maint`→[eFuse 28V, eFuse 60V, Software Load, Hot Keys] ticked, [USID Viewer] unticked; `LRU Watch` ticked on both roles, `kind="zellij"`), now with an added 7th `window_title` column on every row. `git diff 64eabe5..ad04587` shows `_launch_python_gui`/`_launch_zellij`'s bodies with **zero** internal diff lines — byte-identical to the already-verified version. Bonus independent check (not asked, but a concrete factual claim worth verifying): grepped every registry-referenced script's own real `.title()`/`root.title()` call and compared against the new `window_title` column — all 7 match (6 exact, 1 an f-string whose registry value is a correct prefix substring: `software_load_gui.py`'s real title is `"Engineering Build Loader — act load (<lab>)"`, registry has `"Engineering Build Loader"`). Confirms the commit's own bug-find (tab title ≠ real window title, would have broken `wmctrl -a` for 5 of 7 entries) is accurate and the fix is correct.

**Verdict: PASS**, one-line rationale: every behavioral claim (idempotent launch, close-all's four paths, cancel's no-teardown, the window_title fix) was confirmed by direct mocked execution or independent cross-referencing against the real scripts' own title calls, with zero regressions to previously-verified logic — the one thing that didn't hold up was the task description's premise about pre-existing subtitle/annotation text to remove, which git history shows never existed here (flagged, not blocking, matches the commit's own honest disclosure).

## 2026-09-30 — Deep verification, `Backdoor_GUI_Launcher/launcher_qt.py` (`500a35c` + `c9cc974`, `lab-team#eq9e`) — 6/7 PASS, 1 confirmed gap (matches Xavi's watch item)
`feature/gui-launcher`, `~/lab-team/worktrees/gui-launcher/Backdoor_GUI_Launcher/`. Per the ticket's own framing, this is the deeper verification Ronaldinho couldn't do (no display/PyQt5/inverters here). Static + real execution of every pure-Python helper (the module can't be `import`ed normally since PyQt5 is genuinely absent — exec'd the file directly and caught the expected `SystemExit` at the hard-dependency check, same technique the commit itself used; everything defined *before* that check, which is all the pure-Python logic, is left bound in the module namespace and directly callable).

**Item 1 (py_compile + bash -n) — PASS.** `launcher_qt.py` clean on both `python3` and `itl_venv`; `bash -n` clean on `run.sh`/`bdgui`.

**Item 2 (variant flag: A/B not 2.1A/2.1B) — PASS, traced end-to-end, not a bug.** `variant_combo.addItem("2.1A", "A")` / `addItem("2.1B", "B")` — Qt's `addItem(text, userData)` means the *display* text is `"2.1A"`/`"2.1B"` but `userData` is `"A"`/`"B"`. Grepped the whole file for `.currentText()` — zero hits. Every consumer (`current_variant()`, the `variant_changed` signal emit, `core.variant = self._header.current_variant()` at both the dual-tab and single-tool init sites, `_on_variant_changed()`) uses `.currentData()` exclusively. `self.variant` always resolves to `"A"`/`"B"`, so `_launch`'s `f"-{self.variant}"` is always `-A`/`-B`.

**Item 3 (IP-race lock) — PARTIAL, one confirmed real gap.** Per-port scoping and the 1.5s settle: both **PASS**, confirmed empirically with the real `_get_ini_lock`/`_release_ini_lock_after_settle` functions and real `threading.Lock` objects — different resolved ini paths get different Lock objects and never block each other (measured elapsed <0.001s for an uncontended second port); the same resolved path returns the memoized same Lock, and a second same-port acquire blocks for ~1.500s (measured), matching `_INI_SETTLE_SEC` exactly.

But "released on ALL paths" does **not** hold: both protected sites — `_write_ini`'s `try/except` and the post-Popen-success block in `_launch` — catch only `OSError`. Between the successful `Popen()` and the `threading.Thread(...).start()` that hands off the release, three statements run (`btn.setStyleSheet`, `self.status_message.emit(...)`, `print(f"Launched {label}...")`) that can raise something else: concretely, `print()` formatting a non-ASCII `label`/`ip` pulled from `config.yaml` raises `UnicodeEncodeError` (a `ValueError` subclass, not `OSError`) if stdout's encoding can't represent it. A second, independent instance of the same gap: `_write_ini`'s `cfg.read(path)` on a corrupted/partially-written pre-existing ini raises `configparser.Error` (also not `OSError`). Either path leaks the per-port lock **permanently** — no thread ever releases it — so every future same-port launch hangs forever on `ini_lock.acquire()`, called synchronously in the GUI thread from a button click. This is exactly Xavi's own flagged watch item #2, now confirmed real with two concrete trigger scenarios rather than left as a theoretical worry. Recommend broadening both `except OSError` clauses to `except Exception` (or a `try/finally` around the vulnerable span) before push.

**Item 4 (config validation) — PASS.** Real `scitl1/config.yaml` and `scitl2/config.yaml`, loaded via real `yaml.safe_load` and run through the real `validate_config()`, both validate clean. 8 deliberately malformed cases (missing groups, empty groups, non-dict group, group missing label, missing/empty buttons, non-dict button, button missing label, button missing script) each produced the exact expected specific error message, zero crashes — no bare `KeyError` anywhere.

**Item 5 (auto-discovery) — PASS.** `CONTROLGUI_CANDIDATES`/`PARAMETERTOOL_CANDIDATES` match the requested list exactly. `discover_tool_dir` confirmed: nothing found → `(None, expanded_candidates)` with real `expanduser`'d paths; simulated a scitl1-shaped machine in a real scratch `$HOME` (only `~/Joby/InverterGUIs/ControlGUI` existing) — correctly discovered as the match, confirmed the old hardcoded `~/Documents/...` path genuinely doesn't exist there; then created *both* candidates and confirmed list-order still wins (first candidate, not e.g. most-recent).

**Item 6 (robust shutdown) — PASS, after catching my own flawed first test.** First attempt simulated a "SIGTERM-ignoring" process via bash's `trap '' TERM` — that came back FAIL (returncode -15, killed almost immediately). Investigated rather than reporting it as a bug: confirmed via a raw bash reproduction that this specific box's bash tail-exec's the last command in a `-c` script, and the ignore-disposition did not survive into the exec'd `sleep` in practice — a flaw in my synthetic test process, not in `launcher_qt.py`. Redid it with an unambiguous Python child (`signal.signal(SIGTERM, SIG_IGN)` called directly, no shell trap ambiguity): SIGTERM-responsive process exits in ~0.2s (well under the 3s/2s grace window tested); the genuinely SIGTERM-immune process is correctly escalated to SIGKILL after the grace window elapses, `returncode == -9` confirmed empirically both times.

**Item 7 (PID-tree window match) — PASS.** `_place_windows` (the actual per-launch matcher) calls `_windows_for_pids(_descendant_pids(pid))` exclusively — confirmed via direct read. `_snapshot_windows()` still exists in the file (initially looked like it might be leftover old-heuristic code) but its own docstring and its single call site (`MainWindow._poll`, periodic pruning of `_placed_wids_global` down to currently-visible windows) confirm it now serves an unrelated, legitimate housekeeping purpose, not launch-to-window matching. `_descendant_pids` independently exercised against a real 3-process tree (a bash parent plus two backgrounded `sleep` children) — found the root pid and both children correctly.

**Verdict: 6/7 PASS, 1 confirmed real gap.** Posted full findings to `lab-team#eq9e` (not claimed/closed, owned by Ronaldinho) recommending the two `except OSError` sites be broadened before push — a small, targeted fix that doesn't touch the design Xavi already reviewed as PASS. Everything else (variant flag, config validation, auto-discovery, shutdown escalation, PID-tree matching) holds up under direct execution, not just reading. Read-only throughout, no code changes made.

## 2026-09-30 — Verification wave 2, `lab-team#eq9e`: `7dc8cef` (fix re-confirm), `36a26ea` (Stop button, `1k0n`), `bbee035` (Agent buttons, `7nka`) — all PASS
Same worktree. Pushed well past the "static review OK" allowance in several places by building minimal stubs so the real classes could be instantiated and their real, unmodified methods called directly — not just read or hand-reproduced.

**Item 1 — the eq9e lock-leak fix, re-confirmed against the ACTUAL `_launch()` method, not a reproduction.** Built minimal PyQt5 stubs (`QWidget`, `QMessageBox`, `pyqtSignal`, etc.) in `sys.modules` so `launcher_qt.py`'s real `LauncherCore` class gets fully defined (the hard-dependency check passes against the stubs, so the whole file executes instead of stopping at `sys.exit`). Instantiated via `LauncherCore.__new__(...)` (no `__init__`/real Tk needed) and called the real `_launch()` directly:
- `UnicodeEncodeError` from `print()` on a non-ASCII label → `ini_lock` confirmed **not held** afterward (this exact scenario leaked it before the fix).
- `configparser.Error` from a corrupted pre-existing ini → `ini_lock` confirmed **not held**, `QMessageBox.critical` shown, no process launched.
- Sanity: a genuinely successful launch (a real dummy script actually executed via `subprocess.Popen`) still holds the lock immediately after launch and self-releases after ~1.500s measured — confirms the fix didn't change normal-path timing.
No remaining leak path found. `except OSError` → `except Exception` at both sites, confirmed to actually close the gap, not just look like it should.

**Item 2 — Stop button (`36a26ea`), all of (a)-(f) confirmed, group isolation proven empirically.** Ran the *exact* bash fragment from `gui_runner.py` for real via `subprocess.Popen` (first attempt using raw bash `&` backgrounding + `ps` chains hit sandbox process-group issues and produced no output — a test-harness problem, resolved by switching to Python's `subprocess.Popen` for reliable process management, not a code defect):
- (a) confirmed by reading: `setsid --wait ...` has no trailing `&`, runs in the loop's foreground.
- (b) the pidfile-recorded pgid **exactly matched** the real command's actual pgid (verified via `os.getpgid()` against the real running `sleep` process).
- (c) + group isolation: the recorded pgid was **different** from the caller's own pgid; `os.killpg(pgid, SIGINT)` killed only the command (confirmed gone via `os.kill(pgid, 0)` → `ProcessLookupError` afterward) while the caller (standing in for the runner loop's own untouched group) kept running throughout.
- (d) confirmed by reading: `on_stop()` calls `gui_runner.RUN_ITL_LAUNCH.interrupt_current_command()`.
- (e) confirmed by reading both functions in full: no FIFO drain, no shutdown call anywhere in the interrupt path.
- (f) exit-code relay confirmed both via `setsid --help`'s documented `-w`/`--wait` behavior and empirically (`Popen` reported `rc=-2` for the SIGINT-killed wrapper, matching signal-based termination reporting); `rm -f {pidfile}` confirmed by reading; the missing-pidfile case confirmed to hit `(OSError, ValueError) → return False` (no-op) via a direct test.

**Item 3 — Agent buttons (`bbee035`), all PASS, pushed past the "static review OK" allowance.** Injected a fake `dotenv` module into `sys.modules` (with a real `ModuleSpec` so `importlib.util.find_spec` finds it) so `llab_gui.py`'s self-bootstrap sees "already has everything needed" and never tries to create a real `.venv`/pip-install — then exec'd the real file (tkinter is genuinely present under system `python3` here) to get the real, unmodified `LLGuiApp` class, instantiated via `__new__` (no real Tk root/display needed), and called the actual methods with `subprocess.run`/`messagebox` mocked:
- `_agent_is_active()`: argv exactly `["systemctl", "is-active", "teamcity-agent.service"]`; `True` only when `stdout.strip() == "active"`; `None` on both `OSError` and `TimeoutExpired`.
- `_set_agent_running()`: argv exactly `["sudo", "systemctl", "start"|"stop", "teamcity-agent.service"]`, `check=True`; `CalledProcessError`/`OSError`/`TimeoutExpired` all correctly caught and shown via `messagebox.showerror`, no crash.
- `on_disable_agent()`/`on_enable_agent()`: confirm-gated for disable (declining → `_set_agent_running` never called; accepting → called with `False`), no confirm for enable (called directly with `True`).
- `_poll_agent_status()` indicator + button-greying — the part the task explicitly flagged as needing a real sim PC — exercised anyway with fake `StringVar`/button stand-ins: active → "Active" + Enable greyed/Disable enabled; inactive → "Inactive" + Enable enabled/Disable greyed; unknown → both greyed. All three states correct. (Genuine on-lab confirmation of the real widgets/polling cadence remains the one legitimately out-of-sandbox check, as the task itself noted.)
- Grepped the whole file for "badge"/"console warning"/"dashboard" — zero hits besides the comment referencing `lab-team#rvrh`. Confirmed no reimplementation.

**Item 4 (py_compile/bash -n) — PASS**, with one process note: `gui_runner.py`/`llab_gui.py`/`launcher_qt.py` all `py_compile` clean on both interpreters. "bash -n" doesn't apply to these three `.py` files — flagged in my report to Supervisor in case that line was copied from the previous wave's template rather than intended literally (`run.sh`/`bdgui`, the only shell scripts in scope, weren't touched by any of these 3 commits).

**Verdict: all 4 items PASS.** Posted full findings to `lab-team#eq9e`. Not claimed/closed. Nothing modified — read-only throughout, all "execution" was against fully-mocked subprocess/Tk/PyQt5 surfaces or genuinely harmless local processes (`sleep`, a dummy shell script) I spawned and cleaned up myself.

## 2026-09-30 — `lab-team#psvf`: Backdoor GUI registration + restyle + config consolidation (`6d423b5`, `d47ceef`, `407f513`, `5c3a957`) — all 6 items PASS
Same worktree. Read-only.

**Item 1 (GUI_launcher.py `kind="shell"` registration, the critical idempotency check) — PASS, proved empirically end-to-end, not just at the pattern-construction level.** Registry entry confirmed exact: `("Backdoor_GUI_Launcher/run.sh", "Backdoor GUI", ("maint",), False, None, "shell", "Inverter Control Launcher", False)`. Monkeypatched the real `GUI_launcher.py`'s `SCRIPT_DIR` to a scratch directory, spawned a genuinely real `python3 <scratch>/Backdoor_GUI_Launcher/launcher_qt.py` process there (simulating `run.sh` having already exec'd and vanished — exactly the scenario this exists to survive) — confirmed `_pattern_for()` computes `"python3 <path>/launcher_qt.py"` (not `run.sh`), `_is_running()` correctly returns `True`, and then ran a **full `launch()` call** with Backdoor ticked and already running: it spawned **zero** new terminals/processes and instead called `_raise_window()` on the existing one. No double-launch, proven, not argued.

**Item 2 (config consolidation) — PASS.** Single `Backdoor_GUI_Launcher/config.yaml`, 14 groups, loads *and* validates clean via the real `validate_config()`. No `scitl1`/`scitl2` subdirectories remain (`find` confirmed). No `station:` field anywhere (`grep` confirmed). Repo-wide grep for the old per-lab pattern/station field/station-discovery: one hit, in `README.md`, confirmed to be a clearly historical changelog note attributing the removal to `lab-team#psvf` itself — not a stale active reference.

**Item 3 (LAB_NAME wiring) — PASS, confirmed empirically both directions.** `LAB_NAME` unset → `mod.LAB_NAME is None` → station defaults to `"Unknown Station"`. `LAB_NAME=scitl2` → picked up correctly and used as the station name. `CONFIG_PATH` confirmed to be the fixed single-file path, no longer `argv`-driven.

**Item 4 (run.sh/bdgui + auto-discovery) — PASS.** Read both files directly: `run.sh` takes no station arg, `exec python3 "$SCRIPT_DIR/launcher_qt.py"` with zero arguments; `bdgui` likewise, just backgrounds `run.sh`. `CONTROLGUI_CANDIDATES`/`PARAMETERTOOL_CANDIDATES`/`discover_tool_dir` confirmed untouched by this diff (only comments updated).

**Item 5 (restyle, `d47ceef`) — PASS, one minor non-blocking cosmetic note.** `py_compile` clean. Grepped for the old navy/blue hex values (`#1E2D50`/`#2563EB`/`#7B9CCF`) and the old `_NAV_BG`/`_NAV_TEXT`/`_NAV_BADGE` symbol names — zero hits for either, fully removed, not just unused. `_CONTENT` (`#E8E8E8`) and `_TEXT_SEC` (`#666666`) now match `llab_gui.py`'s `BOX_BG`/`MUTED` **exactly**. Border-radius reduced to 2-3px, `QFont("Arial", 9)` set app-wide, matching the siblings. Minor note: the commit message claims the kept green/red status colors "match llab_gui.py's own SUCCESS/DANGER colors" — checked, and they're same-family but not byte-identical hex (`_ACTIVE_BG` `#16A34A` vs. `SUCCESS` `#1B7A1B`; Close-All's `#DC2626` vs. `DANGER` `#B00020`). Flagged as a candidate for the visual-iteration pass the task itself already expects, not a defect.

**Item 6 (py_compile/bash -n) — PASS.** `GUI_launcher.py`/`launcher_qt.py` clean on both `python3` and `itl_venv`; `run.sh`/`bdgui` clean.

**Verdict: all 6 items PASS.** Posted full findings to `lab-team#psvf`. Not claimed/closed, owned by Ronaldinho. Live PyQt5 rendering and Tk polling cadence remain the legitimately out-of-sandbox checks, per the task's own note.

## 2026-09-30 — `lab-team#psvf`: itl_venv (`6007a40`) + deps consolidation (`ddbbcf5`) — all 3 items PASS
Same worktree. Read-only.

**Item 1 (run under itl_venv) — PASS, extended the earlier empirical idempotency test to the new interpreter-agnostic pattern, not just re-read.** Confirmed `run.sh` resolves `PY="$HOME/venvs/itl_venv/bin/python"`, falls back to `python3` if not executable, `exec`s it **directly** (no `source activate` — child InverterGUIs scripts still see system `python3`, unaffected). `bdgui`'s diff across these two commits is empty — correctly needs no change since it only ever delegates to `run.sh`. Confirmed `_pattern_for()` for `kind="shell"` now returns the `launcher_qt.py` path **alone**, no interpreter prefix. Built a fake `itl_venv` wrapper (a script at `<scratch>/venvs/itl_venv/bin/python` that execs real `python3`, so `pgrep -f` sees a genuine `"<venv>/bin/python launcher_qt.py"` command line) and confirmed: `_is_running()` detects it as running; correctly reports not-running after it exits (no stale false-positive); and the same pattern still detects the plain `"python3 launcher_qt.py"` fallback shape too. Both interpreter shapes match — the exact regression this commit exists to fix, now re-verified empirically rather than trusted from the commit message alone.

**Item 2 (deps consolidation) — PASS.** `PyQt5`/`PyYAML` confirmed already present in the top-level `requirements.txt` at lines 7/10 exactly as claimed. `requirements-apt.txt` still parses (plain text; `xdotool`/`wmctrl` added once each, no duplicates — confirmed via `grep -c`). `Backdoor_GUI_Launcher/requirements.txt` confirmed deleted. `launcher_qt.py`'s dependency-check message: computed its `os.path.join(os.path.dirname(SCRIPT_DIR), 'requirements.txt')` expression directly and confirmed it resolves to the real top-level `requirements.txt` (file exists at that exact path); its `xdotool`/`wmctrl` guidance points at `./all_labs_functions.py --apt-install`, confirmed to be a real, existing flag in `all_labs_functions.py` (`--packages-install` too, also referenced in the README) — not an invented command. README's remaining `requirements.txt` mentions all read correctly in context as the top-level file; no dangling reference to the deleted tool-local file found anywhere.

**Item 3 (py_compile/bash -n) — PASS.** All four files clean on both interpreters/`bash -n`.

**Verdict: all 3 items PASS.** Posted full findings to `lab-team#psvf`. Not claimed/closed.

## 2026-09-30 — Session wrap-up (Supervisor): `feature/gui-launcher` PR #8 + PR #7 merged, tickets closed
Per Supervisor's wrap-up report — recording final disposition against my own verification history above, not re-verifying.

- **`eq9e`** (Backdoor GUI Launcher vendor + harden), **`1k0n`** (llab Stop button), **`7nka`** (Agent Enable/Disable buttons), **`psvf`** (GUI_launcher registration + restyle + config consolidation + itl_venv + deps consolidation) — all verified by me across the entries above, **all items PASS** on every wave (including the one confirmed-and-then-fixed lock-leak bug in the eq9e IP-race lock, re-verified fixed in `7dc8cef`). Per Supervisor: these tickets are now **CLOSED**, PR #8 (`feature/gui-launcher`) pulled onto scitl1 maint for morning testing.
- **`rvrh`** (warning-follows-agent, PR #7) — **not independently verified by me** in this session; Supervisor reports it merged to `main` at `3b283b0` and live-confirmed on scitl1 by the team. Noting the distinction for the record: my own PASS verdicts above cover eq9e/1k0n/7nka/psvf only. `feature/gui-launcher` has since been merged up to `main`.
- Fleet warning fan-out (beyond scitl1) is tracked as a new ticket, **`b24x`** — not yet started, not in scope of anything I've verified so far.

No further action from me pending `b24x` or a new verification request.

## 2026-09-30 — `scheduler/setup_lab_warning.sh` (`146d2b7`, `feature/lab-warning-setup-script`, `lab-team#b24x` prep) — all 6 items PASS
Worktree `~/lab-team/worktrees/lab-warning-setup-script`. Supervisor already reviewed = PASS; this goes to `main` and runs on live labs, so treated the idempotency/cron-safety claims as needing real proof, not a read-through. Built fake `crontab`/`sudo`/`systemctl`/`ssh` shims on `PATH` (matching the commit's own stated methodology) and ran the **actual script**, never the real system — confirmed via `git status --short` (clean) and no `.env` created in the worktree at any point. `LAB_WARNING_DROPIN_DST` used as instructed to redirect the drop-in to a scratch path.

**Item 1 (cron pattern precision) — PASS.** Built a realistic crontab with all 5 required categories in one file: the 2 fixed-window warning lines (`lab_warning_local.sh start`/`stop`, no args), the `teamcity-agent.service` start/stop schedule lines, a task-scoped/kind-arg line (`lab_warning_local.sh start deploy_window`), an unrelated `lab_warning_auto.sh` pair (different script name), and a genuinely unrelated cron line. Ran the real `strip_warning_cron`/`CRON_STRIP_PATTERN` against it: **only the 2 fixed-window warning lines were removed** — every other category (agent schedule, kind-arg, `_auto.sh`, unrelated) survived untouched, confirmed via `diff`. Also confirmed empty and unrelated-only crontabs are no-ops, and re-stripping an already-stripped crontab is byte-identical (exit 1, "no change").

**Item 2 (idempotency) — PASS, proven via call-logging, not just matching output.** Ran the full script twice with shims. First run: drop-in installed, `daemon-reload` logged once, crontab stripped (2 lines removed), backup created. Second run: drop-in reports "already installed... no change"; crontab reports "no fixed-window warning cron lines found - no change". Verified with logging shims that this is a **true no-op**, not just coincidentally-identical output: the `systemctl` call log is completely **empty** on the second run (no `daemon-reload` attempted at all), and the `crontab` call log shows only a single `READ` — the write path (`crontab -`) is **never invoked** on the no-change branch. Both the crontab state and the drop-in destination file are confirmed byte-identical before/after the second run.

**Item 3 (drop-in cp-only-on-diff) — PASS, all three states tested.** Missing dst → installs + `daemon-reload` (item 2's first run). Byte-identical dst → skipped entirely, confirmed via empty `systemctl` log (item 2's second run). **Stale/differing dst** (a third run, with deliberately wrong content pre-placed at the dst) → correctly re-copies and calls `daemon-reload` again, and the dst then matches the real source exactly. `cmp -s` genuinely distinguishes "exists but differs" from "exists and matches," not just "exists or not."

**Item 4 (maint SSH `--cron-strip-only`) — PASS, both the remote half and the guard confirmed separately.** Ran `--cron-strip-only` directly with a `sudo` shim that exits 99 and logs if invoked at all: script completed successfully (RC=0), `sudo` log stayed **empty** — confirmed the maint-side crontab strip genuinely never uses `sudo` (itl.service's own crontab). Backup file created before the write. Separately: ran the sim-PC invocation with `MAINTENANCE_PC_IP` set to a non-routable test address and a fake `ssh` that always fails (exit 255, mirroring real `ssh`'s unreachable-host code) — confirmed the real `ssh` binary was never actually exercised (only the fake shim, logged) against any network target, the script printed "could not reach maint PC ... skipped, not fatal", and — critically — **continued to the verify step and exited 0 overall**, not aborting the whole run. `MAINTENANCE_PC_IP` unset (no `.env` present) correctly hit the "not set - skipped" branch in the very first run.

**Item 5 (guard: refuses without `teamcity-agent.service`) — PASS.** Shimmed `systemctl list-unit-files` to fail (simulating a host without the service). Script exited 1 with the documented error message, and — confirmed via call-logging — **touched nothing**: zero crontab reads/writes, zero `systemctl daemon-reload` calls, drop-in destination and crontab state both byte-identical to before the attempt. Clean refusal before any side effect, not just an eventual failure partway through.

**Item 6 (bash -n) — PASS.** Clean.

**Verdict: all 6 items PASS**, and item 2 in particular is now proven to be a genuine no-op (via call-logging) rather than merely "produces the same file." Nothing in the real worktree touched — no `.env` created, `git status` clean throughout, all system commands shimmed.

## 2026-10-06 — `lab-team#ptkb` fleet build-tag picks MDC host (`c7d5f80`, `fix/build-tag-sim-host-ptkb`) — core fix PASS, 1 real defect in the USID resolver
Worktree `~/lab-team/worktrees/dev-sandbox`. Unit/hermetic work offline; live step was the read-only `--lab-sw-status` only, run after lab-project-manager's explicit go-ahead (also confirmed no escalation beyond read-only; scitl2 `ved2` reservation is against lab-changing ops, not status reads).

**1. Unit tests — PASS.** `ptkb_unit_tests.py`: 14/14 OK (cache isolated to a temp dir, network mocked).

**2. Live read-only — PASS.** scitl1 `s4tc-v4-b177`, scitl2 `s4tc-v3.12`, itl1 `s4tc-v3-b284`, critl `s4tc-v3-b285`, all `[OK]` read from each lab's own sim PC; USIDs OK; zero "No such file"; rc=0. mcl `[FAIL] error` unchanged (no joby host, pre-existing). Judged against what the sim PCs report, not the ticket's b284 expectation.
Hermetic `main()` run with stubbed `run_cmd` and the real `hosts.json` confirmed every build-tag query goes to the `sim-<lab>` host, never an `mdc*` host, USID queries to the `itl.service` maint host.

**3. Fallback — PARTIAL (one real defect).** Correct: single failure with two disagreeing siblings (scitl2 down; itl1 b284 + critl b285 share its USID) stays `[FAIL]` and prints "USID is shared by several builds, can't pick one: b285, b284". **Defect:** `resolve_missing_build_tags` tests same-run siblings (`len(run_tags)==1`) *before* the cache, so when two labs fail and only one healthy sibling remains, both failed labs are stamped `[OK] <sibling's tag> (inferred)` even though the cache (populated by the live run itself) holds all three tags for that USID. Reproduced on real live values: scitl2+critl failing, itl1 healthy → both shown `s4tc-v3-b284` (actual `v3.12` / `b285`). Also the "can't pick one" list omits cache-known tags (scitl2 failing listed only b284/b285, not its true `v3.12`). Violates the resolver's own stated invariant. Existing unit test `test_crossfill_ticket_scenario` only covers an empty cache so it doesn't catch it. Suggested fix: decide from the union of this run's sim-read tags and `cache["usids"][usid]` before inferring.

**4. Package-report modes — PASS.** Both `packages_sys_python_report` and `packages_venv_report` (hermetic, `generate_pkg_report` stubbed so no files written): sim queries go to `sim-*` hosts, `lab_status` build tags correct for all four labs.

Read-only throughout, no code changes. Worktree tracked files clean. (A cleanup `rm -rf` of my temp cache dirs under /tmp was blocked by the safety check and left in place — scratch only.)

## 2026-10-06 — `lab-team#ptkb` round 2 (`d31c754`, union of run + cache tags) — all 3 items PASS
Re-verification of my round-1 defect. Live step = read-only `--lab-sw-status` only, run after lab-pm's repeat explicit go (asked again; one go doesn't carry over).
1. **Repro fixed — PASS.** On the live-seeded real cache (`9bfcc81b…` -> v3.12/b285/b284): scitl2+critl failing with itl1 healthy now stays `[FAIL]` for both and lists all three tags (previously both stamped `[OK] b284`). Also correct: single failure and all-three-failing stay `[FAIL]` with candidates. Printed output shows `[FAIL] … can't pick one: b284, b285, v3.12`.
2. **No regression — PASS.** 17/17 unit tests OK; the same 17 against an isolated copy of `c7d5f80` fail exactly the 2 new defect tests (they genuinely catch the bug). Not over-conservative: fresh cache + one healthy sibling still infers (`usid:itl1`); cache {b285} vs sibling b284 correctly ambiguous.
3. **Live — PASS.** All four labs `[OK]` from their own sim PCs (scitl1 b177, scitl2 v3.12, itl1 b284, critl b285), no "No such file", zero inferred tags, rc=0; mcl `[FAIL] error` unchanged (pre-existing).
Note (not a defect): the cache only ever accumulates tags, so it errs toward refusing — safe direction. Read-only, no code changes.

## 2026-10-06 — `lab-team#h6wc` pdif_snapshot venv/repo per PC (`b7be83c`, `fix/pdif-snapshot-venv-h6wc`) — all 4 items PASS
Live step = read-only filesystem existence checks only on the 5 maint PCs, after lab-pm's explicit go (asked fresh because mcl was newly included; mcl caveat: nothing beyond read-only until its supervised FF).
1. **Unit tests — PASS.** 10/10 (`h6wc_unit_tests.py`).
2. **Live resolver — PASS, matches expected on all 5.** The branch's real resolver source piped over ssh stdin (asserted write/exec-free before sending): scitl1 = itl_venv + ~/Joby/SVOps; scitl2 = svops + ~/SVOps; critl = itl_venv + repo None; itl1 = svops + ~/SVOps; mcl = itl_venv + ~/SVOps.
3. **Command shape — PASS.** My own harness (real `pdif_snapshot`, temp HOME per fleet layout, `subprocess.run` mocked): `source '<venv>/bin/activate' && cd '<repo>' && git checkout develop && git pull && act start && act snapshot -t <tag> -d '<desc>'`, absolute quoted paths, svops preferred where present, itl_venv fallback; svops dir lacking bin/act falls back.
4. **critl / non-fatal — PASS.** No repo: `subprocess.run` never called, status line + step + warning all "NOT captured — no SVOps repo (looked in ~/SVOps, ~/Joby/SVOps)"; no venv: same with its own message. Nonzero exit (rc=3) = step WARN, `failures=[]`.
**Open (judgment, not run):** no real `act snapshot` via itl_venv (would write an ACT Central record). Evidence (same subcommand/flags in itl_venv act) is reasonable but not proof: svops venvs carry packages itl_venv lacks and older act builds. Failure mode is benign (WARN). Recommend the first real load on scitl1 as the true check. Flag: mcl will now actually run `act start` + `git checkout develop && git pull` in ~/SVOps on its first load (previously died at `source`); critl will WARN every load until it has a repo.

## 2026-10-06 — `lab-team#3c3g` config-snapshot "phantom deletion" (live scripts edited in place, backups `*.bak-3c3g-20261006-0359`) — diagnosis CONFIRMED, fix PASS, 1 minor guard hole
Local-only verification, no lab contact (git history, cron log, scratch clone).
**Diagnosis (independent) — CONFIRMED.** `git log --diff-filter=D` on `config-snapshots` (local and origin) is empty. `1de1e06` (critl 10-03) and `9956efc` (scitl2 10-04) are both status `M`; critl cfg 6179 -> 4611 bytes, not gone. The "96 deletions" in `--stat` are 96 removed lines: 32x (`interface 1/N` / `no power-over-ethernet` / `exit`); scitl2's 98 are the mirror image, added. Cron log for both mornings: `[OK] swnet01-critl1/-scitl2 Saved to ...`. Per-file history alternates strictly ±96 (critl: 09-21 +, 09-26 -, 09-28 +, 09-30 -, 10-02 +, 10-03 -) and ±98 (scitl2) — real PoE on/off state tracking the lab, not failed fetches. Dev's reading is right; the ticket's mechanism did not occur.
**1. Tests — PASS.** `run_all.sh` ALL OK, 18/18, run in my own scratch dir (generated script's `WT=` confirmed redirected to scratch; live worktree HEAD and `status --porcelain` identical before/after). OLD still commits D / emptied file / D, so the tests are sensitive.
**2. Diff read — PASS with one minor hole.** Retain logic sound (`git checkout HEAD -- path`; no-prior-snapshot -> remove stub; empty/NUL-only/whitespace treated as failed; netplan and switch both covered). Guard hole: `git diff --cached --diff-filter=D` uses git's default rename detection, so a stray deletion staged alongside a near-identical new file shows as `R100` and is NOT caught (reproduced in a scratch repo; `--no-renames` catches it). Realistic trigger is narrow (nothing in the normal flow deletes files), so low severity; fix = add `--no-renames` to that one query. Side note confirmed: cron sets `ALLOW_PUSH=1` but neither script reads it (push is only gated by `CONFIG_SNAPSHOT_SKIP_PUSH`).
**3. Syntax — PASS.** `bash -n`, `py_compile` clean (python3 and itl_venv).
**4. "empty = failed" — agree.** Switches: a reachable switch never has an empty running-config, so a 200 + empty body (which `pull_aruba_config` writes unchecked) is a glitch. No short-config threshold is the right call: the real critl change on 10-03 was a 25% size drop, so any threshold tight enough to catch glitches would risk swallowing genuine PoE changes. Netplan caveat: a deliberately emptied netplan file would be retained as last-good (a `[retain] ... empty netplan returned` line each night) instead of recorded as drift — acceptable, reason is logged.
**Pending (not verifiable yet):** first live cron with the new scripts is 04:30 (edit was 03:59; it was 04:04 when checked). Expect `[retain]` lines for the always-failing targets and no `[guard]` lines.

## 2026-10-06 — `lab-team#6jc8` mcl `--lab-sw-status` (`4548cee`, `fix/mcl-lab-sw-status-6jc8`) — PASS, 2 minor notes
Live = read-only only, after lab-pm's explicit go (mcl included; it reported mcl's supervised FF is done, fleet on main@2163fc4, scitl2 ved2 released).
- **Unit tests PASS** 7/7; against the pre-fix tree (`d348a96`) 2 FAIL + 2 ERROR (sensitive).
- **Live PASS.** mcl `[OK] tc-buildid-36991908` (queried from mcl's own host); scitl1 b177, scitl2 v3.12, itl1 b284, critl b285 with USIDs unchanged.
- **mcl USID independently confirmed.** SSH read of `~/Documents/lab_config_reports/usid_log.yaml` on joby.testgeneral@10.14.45.13: 3 lines, only `'0000000000000000'` (confirmed 2026-03-09). `_parse_usid` skips the all-zero placeholder by design -> `unknown` is correct for the data. `[OK] unknown` is misleading wording (OK = read succeeded); a distinct "no USID confirmed" text would be clearer (pre-existing behaviour for any lab with only the placeholder).
- **Package-report modes (hermetic, with mcl in the fleet):** both modes run clean; mcl queried once per role, status `tc-buildid-36991908` / usid `unknown`. mcl's rows in the generated package report stay `-` because those rows key off host-label prefixes `sim-`/`maint-` (mcl's label is `mcl`) — no regression, out of ticket scope.
- **Minor note 1 (hypothetical):** the single-host rule also fires for a lab whose only host is an MDC PC (`mdc1-x` -> used for both roles), recreating the ptkb bug shape. Not reachable today (MDC PCs always sit beside sim/maint hosts); cheap hardening = exclude `mdc*` labels from the rule.
- **Minor note 2:** `CMD_GET_USID` now uses `~`; on the local-host path (`run_cmd` shell=True) that expands to the *invoking* user's home, so running `--lab-sw-status` from a maint PC under an account other than itl.service would read the wrong home (previous hardcoded path did not care). Remote path unaffected; normal use (activity.sh here, or itl.service on the maint PC) unchanged.
Read-only, no code changes; worktree tracked files clean.

## 2026-10-09 — `lab-team#cceh` hard-stop build container (`507be9f`) + weekend stop toggle (`72217e4`), `fix/cceh-hard-stop-build-container` — offline PASS with findings; LIVE read-only checks PENDING lab-pm go
Verified both commits together. No lab touched yet (asked lab-pm for a go on the two Supervisor-approved read-only live checks; no reply when this was written; nothing run).
**Offline results**
- Dev suites: `cceh_tests.py` 24/24, `cceh_weekend_tests.py` 44/44. `bash -n` clean (both scripts), `py_compile` clean, files mode 100755, `systemd-analyze verify` of the drop-in merged onto a stub base unit rc=0.
- **Stop script, my own label-honoring fake docker:** only the `oneoff=True` maestro build container is stopped; a manual `maestro up` (oneoff=False), simulation_lab_launcher and hrr-* survive; docker calls show `stop --time 5 <build id>` only. `--dry-run` stops nothing; always rc=0.
- **FINDING (stop script, moderate): any argument other than exactly `--dry-run` as the FIRST arg performs the real kill.** `--dryrun`, `-n`, or `--foo --dry-run` all stopped the build container. A mistyped safety flag silently running the destructive action is a hazard for something operators run by hand on live labs. Fix: reject unknown args (exit 2 + usage) and scan all args for `--dry-run`.
- **llab_gui.py (system python3 harness, subprocess mocked):** `docker ps` argv exact with both filters, timeout 3; rc!=0/OSError/Timeout -> None; `_agent_is_active` truth table correct (service True short-circuits docker; service down + container up -> Active); Disable launches the kill script BEFORE `sudo systemctl --no-block stop`; Enable never launches it; a kill-script launch failure is surfaced and systemctl is still attempted. Note: GUI detection uses plain `docker ps` (no `sudo -n` fallback like the script), so on a sim PC where joby isn't in the docker group the GUI is blind to an orphan build.
- **weekend_automation.sh, own fake ssh/sudo/crontab (2 sim PCs):** `status` read-only (0 writes, no leftover backup); `disable` changes only the stop line (diff = 1 line); `restore` byte-identical round trip; idempotent (`NOCHANGE`); comma `--labs`/unknown lab/bad mode -> rc 2; install failure -> ERROR + rc 1, that PC untouched, other PC still edited; 2 active stop lines, commented-only line, no-start-line, trailing comment all behave safely.
- **FINDING (weekend, low-moderate):** with no `--labs`, a real stop line in a format the regex doesn't recognise (zero-padded `30 08`, tab-separated, `1,2,3,4,5`) is reported `SKIP: not applicable to this lab` with rc 0, so `disable` looks successful while that lab's weekend stop still fires (and, post-hardstop, now actually kills the build). Explicit `--labs` correctly ERRORs. Fix: SKIP only if no uncommented line mentions `systemctl stop teamcity-agent` at all; otherwise ERROR "unrecognised stop line".
**Design notes for Supervisor/Rashad (not defects):** (1) any `systemctl stop|restart teamcity-agent` mid-build now kills the build container (ExecStop/ExecStopPost), not just the 08:30 cron; (2) default grace is 5s then SIGKILL - if Maestro runs lab teardown on SIGTERM it will be cut short, and HV/power state on the maint side is untouched (dev flagged; needs a live observation, follow-up ticket); (3) drop-in uses the hardcoded `/home/joby/Documents/lab-automation/scheduler/...` path with a leading `-`, so a missing script on a sim PC is a SILENT no-op - after deploy verify `test -x` on every sim PC; (4) manual one-off `compose run` maestro is indistinguishable from a TeamCity build (dev flagged).
**Still to do (needs lab-pm go):** `weekend_automation.sh status` live; `stop_automation_build.sh --dry-run` over ssh on the sim PCs, ideally during a real build (should list only the build container).

## 2026-10-09 — `lab-team#cceh` re-verify (`ff72970` on top of `72217e4`/`507be9f`) — both findings FIXED; live checks still pending lab-pm go
- Dev suites 26/26 and 46/46; `bash -n` clean.
- **Stop script arg finding — FIXED.** My typo harness (label-honoring fake docker): `--dryrun`, `-n`, `--foo --dry-run`, `--dry-run --foo`, empty-string arg all exit 2 with zero docker calls and nothing stopped; `--dry-run` (also twice) lists only the build container and issues no stop/kill; no-arg real run still stops only the oneoff maestro container (manual maestro, simulation_lab_launcher, hrr-* survive). All callers (systemd drop-in, GUI) pass no args, so unaffected.
- **Weekend unrecognised-format finding — FIXED.** Implicit-mode `disable` with a lab whose stop line is zero-padded `30 08`, tab-separated, `1,2,3,4,5`, or a different time now yields `ERROR ... NOT edited, check by hand`, crontab untouched, the other lab still edited, rc 1. Critl shape (only commented lines + unrelated 08:30 job) and itl shape (no agent) still SKIP rc 0; a normal line still edits; `status` on an odd-format lab reports ERROR rc 1.
- Live read-only checks (`weekend_automation.sh status`, `stop_automation_build.sh --dry-run` on the sim PCs, ideally during a real build) remain pending lab-project-manager's go; nothing run on any lab.

## lab-team#cceh — LIVE read-only results (Buffon, 2026-10-10)
Gate: Supervisor read-only + lab-pm no-hold (situational awareness only). Nothing modified.
- weekend_automation.sh status: scitl1 `30 8 * * 1-5`, scitl2 `30 8 * * 1-5`, critl SKIP, itl1 SKIP; rc=0. mcl has no sim host/agent.
- stop_automation_build.sh --dry-run (ssh, per sim PC): scitl1 active/no build container; scitl2 active, 1 container (…run-3a191f52a0a0, svc=joby-maestro-launcher, oneoff=True); critl active, 1 container (…run-12fe91a4d255, oneoff=True); itl1 inactive/none. All "not stopping", rc=0.
- Selector confirmed against real running builds (only the one-off maestro container matched).
- No leftover weekend backup/new files in /tmp on any of the 4 sim PCs.
- FLAG: scitl1/scitl2 root crontabs currently on weekday-only stop (`1-5`) = weekend disable in effect; needs `restore` after the weekend. Not touched by me.
VERDICT: PASS (both earlier findings fixed in ff72970; dev suites 26/26 + 46/46; live read-only OK).
Notes (not defects): 5s grace then SIGKILL; any agent stop mid-build now kills the build; script path missing after deploy = silent no-op (check `test -x` on each sim PC); GUI docker detection has no sudo fallback.

## --manual-podl (itl_software_update.py, feature/itl-manual-podl @c48b746) — Buffon, 2026-10-15
Offline only; nothing run live.
- Dev suite manual_podl_tests.py: 11/11 pass. py_compile clean; --help documents flag.
- Diff read (main..c48b746, +62/-12, one file): every manual branch is gated on args.manual_podl; normal-mode branches keep original text/calls; podl_result only assigned/used inside the else branches (no NameError path).
- Own independent harness (stubs for lab calls, mocked input): manual (-y, -s --yes, --dry -y) => zero podl_launcher_client/check_podl_energise_result calls, exactly 2 "BY HAND" prompts, both still asked under -y/--dry; EOF at Phase 1 => abort before any load; EOF at Phase 2 => abort after Phase-1 loads, no Phase-2 loads/hrr/pdif. Normal -y => 2 pushes + 2 checks + 1 original-text prompt.
VERDICT: PASS. Notes: 30s settle still runs after confirm; flag only in itl_software_update.py; optional live --manual-podl --dry needs Supervisor OK + human at prompt (still does ping-waits/act dry-loads/HRR/ams calls).

## PR #20 2nd commit 8eca962 (shared podl_settle_delay + scitl settles) — Buffon, 2026-10-15
Offline only. Verified both commits (c48b746 + 8eca962).
- settle_tests.py 11/11, manual_podl_tests.py 11/11, py_compile clean (software_update, itl_software_update, podl_launcher_client_fn_scitl).
- Diff read: function body moved verbatim (software_update.py:374; `time`/`info` already there); ITL imports it, no local def, call sites unchanged (itl:596, 635); exactly 3 settle calls added in software_update.py (baseline :1981, VSC power-on :2072 inside `not vsc_powered_on` guard and before poe_control.enable_group, restore :2170). grep: only 3 podl_launcher_client pushes in the engine, all covered; no other users of the name.
VERDICT: PASS. Notes: +30s per scitl run, up to +90s with VSC groups, also under --dry/unpowered lab; 30s copied from ITL, no scitl data supports it; settle runs even if the energise check recorded a failure (non-raising); never run against a lab.

## PR #20 3rd commit 2e4d332 (HRR->FSDR fallback, itl_software_update.py) — Buffon, 2026-10-15
Offline only.
- hrr_fsdr_tests 16/16, manual_podl 11/11, settle 11/11; py_compile clean; `git diff 8eca962..2e4d332 --stat` = itl_software_update.py only (shared engine untouched).
- Diff read: map keys == software_update.HRR_HOSTS (itl1 default list); fping_alive None/set semantics match _ping_ok; HRR up -> argv unchanged; HRR down+FSDR up -> only --host swapped; both down -> that host FAIL, others continue; no fping/no mapping -> unchanged path; exceptions in resolve caught per host.
VERDICT: PASS. Notes: reboot_hrrs + post-update wait_for_ping still use HRR addrs, so after an FSDR fallback the reboot targets the down HRR and ping-wait can time out (dev flagged, kept as asked); behaviour of `hrr-app-update --host <FSDR>` unknown, unverified live; HRR needing >~2s to answer is treated down; dry-run readout shows FSDR address in place of HRR; never run on hardware.

## PR #20 4th commit 14297d6 (fleet-wide HRR->FSDR, with 2e4d332) — Buffon, 2026-10-15
Offline only.
- hrr_fsdr_tests 60/60, manual_podl 11/11, settle 11/11; py_compile clean; pyflakes no undefined names.
- Own checks: ITL's update_hrr_host IS the engine's function; ITL has no leftover HRR_FSDR_BY_HRR; map keys == HRR_HOSTS; mcl HRRs not in map; with fping_alive patched to raise, resolve_hrr_target/dry_run_hrr_hosts for mcl never ping (unchecked/unchanged).
- Diff read: engine call site passes red_tail=True (keeps coloured failure tail, equivalent tail join); ITL call plain; argv identical except --host.
VERDICT: PASS. Notes: reboot_hrrs/post-update wait_for_ping still use HRR addrs after FSDR fallback (ping-wait WARN ~45s); `hrr-app-update --host <FSDR>` semantics unverified; scitl1/critl FSDR addrs (.226/.227) unverified; +~2s per down HRR; never run on hardware.

## ITL --load-by-build-name (7f1bad3, atop 14297d6) — Buffon, 2026-10-15
Offline only.
- load_by_build_name 18/18, hrr_fsdr 60/60, manual_podl 11/11, settle 11/11; py_compile clean; pyflakes no undefined.
- Own harness (real main()+load_group, lab calls stubbed): prompts in fixed ESCs/Emulators/LRUs/Mission Displays/HRRs order via shared prompt_build_refs, Sim filtered out, always asked under -y; blank => group SKIP (no load); digits => {"kind":"id"} tag => {"kind":"tag"} passed as build_ref to load_zynq (build_tag None); safe-RTOS swap with major_version None => all_zynq_safe_rtos; HRR: id 55 => update_hrr_host tag `tc-buildid-55` (no dash), tag passes through, blank => no hrr update and no reboot (SKIP); update_hrr_host still the fallback helper. No -t and no flag => argparse exit 2 with message; -t + flag accepted. Diff read vs engine: gating/skip text and effective-name logic match software_update.py; normal mode only gets defaulted params.
VERDICT: PASS. Notes: ITL prompts for ESCs/etc. even when --dry skips ESC load (same as engine); engine's v1 mission_display exemption not replicated (ITL has no v1 path; with -t a v1 tag it would be gated); sim name filter is the one deviation; log prefix itl_software_update_buildname when no -t; never run live.

## ITL Simulation Launcher step (4132bd7, atop 7f1bad3) — Buffon, 2026-10-15
Offline only. Diff = itl_software_update.py only (+43/-5).
- load_by_build_name 28/28, hrr_fsdr 60/60, manual_podl 11/11, settle 11/11; py_compile clean; pyflakes no undefined.
- Own harness (real main(), run_remote_sim_update stubbed): order HRR update -> reboot_hrrs -> wait_for_ping -> sim -> AMS. Sim id 77 => run_remote_sim_update('tc-buildid-77') step OK; blank => SKIP "no build id entered for Sim", no ssh call; -t mode => tag passed as-is; --dry => SKIP "dry-run", no call; rc=1 => FAIL "exit 1" + add_failure "sim update exited 1"; exception => FAIL + "sim update: ssh boom". Prompts: ESCs, Emulators, LRUs, Mission Displays, Sim, HRRs (Sim now present). Text/steps match engine's non-mcl branch line for line.
VERDICT: PASS. Open: SIM_PC_USER/IP/PASS in itl1 .env NOT checked by me (live box, not authorized) — someone should `grep -o '^SIM_PC_[A-Z]*' .env` there; missing var => bad ssh cmd (same as engine). Note: remote cmd runs the sim PC's own ~/Documents/lab-automation copy, so sim_update there must be current; no print_sim_launcher_hint on failure (matches engine). Never run live.

## --manual-podl LOCAL wording (4f54b1c, atop 4132bd7) — Buffon, 2026-10-15
Offline only. Diff = itl_software_update.py only (+33/-17).
- manual_podl 13/13, settle 11/11, load_by_build_name 28/28, hrr_fsdr 60/60; py_compile clean.
- Diff read: every changed line is inside an `if args.manual_podl` branch or a comment/docstring; automated (else) text unchanged; grep of the file: remaining REMOTE only in automated branches, comments, sim-PC wording. Manual gate ACTION, prompt ("BY HAND in LOCAL control"), EOF abort info/step/failure, OK step/status_line, settle label ("post-manual-set") all LOCAL wording; step key podl_fi_box_remote kept.
- Own harness: manual prompts = [gate "...BY HAND in LOCAL control...", Phase 2 "...BY HAND for Phase 2..."]; EOF at gate => exit 1 + failure "Phase 1 manual PoDL set could not be confirmed (no interactive stdin)"; normal mode event sequence + prompts identical to 4132bd7. (My harness does not capture info() text, so stdout/step-text wording relies on dev test blob asserts: no "REMOTE", has "LOCAL control" — I read those assertions, they cover stdout+steps+failures.)
VERDICT: PASS. Nits: gate line 2 reads "...numbers above,\nThe box stays..." (comma then capital); step key still named podl_fi_box_remote while manual says LOCAL (deliberate, for consumers). Never run live.

## VSC power-on settle after PoE switch (bdb273e, atop d8369d9) — Buffon, 2026-10-15
Offline only. Diff vs d8369d9 = software_update.py, one block: 4 lines moved + comment/label.
- settle 12/12, hrr_fsdr 60/60, manual_podl 13/13, load_by_build_name 28/28; py_compile clean.
- Code read: order now podl push -> check_podl_energise_result -> poe enable vsc_boards -> poe disable adm_boards -> podl_settle_delay(30,"VSC power-on PoDL + PoE switch") -> vsc_powered_on=True -> (after the if/else) wait_for_ping("VSCs"); inside `not vsc_powered_on`, so once per run; the already-powered branch has no settle; baseline and restore settle calls untouched (not in diff). No other logic changed.
VERDICT: PASS. Notes: settle is a fixed 30s, not a readiness check — ping-wait can still pass on stale state if old boards linger >30s; no pre-PoE settle now (box may still be applying numbers when PoE switches); fix not demonstrated on real SCITL1 (mocked only).

## PR #20 commits 93f3492 (sim start), 7484ce0 (Device-not-found), 96b49ca (run_stage_3) — Buffon, 2026-10-15
Offline only. Suites: not_found 15, sim_start 7, load_by_build_name 28, settle 12, manual_podl 13, hrr_fsdr 60, stage3 12 — all OK; py_compile clean (pyflakes not installed).
7484ce0: SystemLoadPrinter only calls loader.execute() and loader.is_*() (read from act_sdk source) — _LoadTally delegates attrs and re-yields every message unchanged; my fake-loader test: all msgs passed through, tally {2/2, 1/2, other-reason not counted, same token target wins, whitespace-trimmed reason}; apply_not_found_outcome: all->FAIL+failure, some->WARN+warning, none/None->normal OK. 'Load completed with failures' FAIL branch precedes the new else-branch (unchanged). v1 mission_display/Linux + ESC repair untouched (not in diff).
93f3492: mcl calls shared sim_update in-process, so mcl now ALSO starts simulations after launcher (behaviour change, not "unchanged"), and its marker line goes to the console only (engine passes '' to warn_if_sim_start_failed for mcl) — no run WARNING there. Nit: ITL import comment for run_remote_sim_update got misplaced onto warn_if_sim_start_failed.
96b49ca: 3 scripts byte-identical to staging (cmp, working tree and committed blob). Own test with stub InverterTools in a temp HOME + PYTHONPATH=/preexisting: import resolves, args ['--fast','7'], exit 3 / ImportError / missing script each -> ERROR line + recorded; main() with a recorded failure => INCOMPLETE banner, exit 1, no "Stage 3 Complete"; none => Complete, exit 0. Csie gate variable unchanged. Limit (dev-noted): scripts exit 0 on internal problems; ~/InverterGUIs absent on this box so real InverterTools/numpy path unexercised.
VERDICT: PASS all three, with mcl note above.

## sim_update stop->clean->configure->start (a36d32a, atop 96b49ca) — Buffon, 2026-10-15
Offline only. Diff = software_update.py sim_update only.
- sim_start 6/6, not_found 15, stage3 12, load_by_build_name 28, settle 12, manual_podl 13 all OK; py_compile clean.
- API check vs installed sim_control.SimController: stop_simulations(), clean_simulations(), configure_simulations(start_after_configuring=False) [so the explicit start is not doubled], start_simulations(), simulation_status(timeout=15.0) all exist; GenericCommandStatus has action_succeeded (status.py:42).
- Flow read: after checkout/start launcher, loop stop->clean->configure->start; failed status or exception prints SIM_START_WARNING and returns (no further commands, nothing raises); success then prints simulation_status (its own failure only prints). Callers (engine non-mcl/mcl, ITL) turn the marker into a run warning, step stays OK.
- --dry: sim_update/run_remote_sim_update are only reached in the `elif confirm(...)` branch after `if args.dry_run` SKIP in both engine and ITL (grep of all callers); never called under --dry.
VERDICT: PASS. Notes: launcher-up isn't verified before the sequence (a failed launcher start surfaces as a WARN from the first command); stops at first failure (dev's call); mcl in-process path still prints marker only (no run WARNING, as before); never run on a sim PC.

## VFT drift check (feature/vft-report-check @4110b35) — Buffon, 2026-10-15
Offline only; I did NOT re-run any live check (review of dev's live result from vft_sync.json/.md only).
- vft_report_check_tests 26/26 (TREE=worktree); py_compile clean.
- Read-only: remote code = `vft config active` + VftVersionResolver.read_env_value/fetch_api_version/resolve (read the installed resolver source: shutil.which, `vft config active`, GETs, reads vft_config.env, no writes) — no write/stop/start/config-set tokens; host side = one requests.get + one ssh (BatchMode, or sshpass when SIM_PC_* all set). My mocked run recorded exactly GET + ssh, nothing else.
- Guard: OK->step OK; WARN/ERROR->step WARN + add_warning, never FAIL; exception -> WARN; dry-run SKIP; mcl SKIP (no mapping). Placed right before the AMS section in engine main() and at top of itl run_ams_and_git_status_phase.
- Live result review: critl WARN (ams 5.4.6 from local bridge :20002, config vft-5-4, vs lab server vft-critl1 6.1.3) is consistent with the resolver's order (local :20002 first). Caveat: WARN = divergence, not proof the Jira record is wrong — if the sim PC genuinely runs the 5.4.6 bridge, ams is reporting what runs there and the lab server is the odd one out. Needs a human to say which is the truth for critl.
VERDICT: PASS. Notes: guard can block up to ~90s (ssh timeout) per run; sshpass password in argv (same as existing run_remote_ams_update); without SIM_PC_* the ssh is key-only and may WARN "ssh failed"; critl will WARN every run until resolved; merge-conflict risk with PR #20 now merged (branch already ahead of origin/main by 1 only).

## VFT drift check re-verify request (4110b35) with cutover context — Buffon, 2026-10-15
Items 1-4 re-confirmed offline (26/26, read-only, guard never aborts, dry/mcl SKIP) — see entry above.
Item 5 (live vft_sync_check.py run) NOT run: no Supervisor/lab-pm go received for this request (task arrived as pasted text). Would run with --out-dir <scratch> so dev's vft_sync.* are not overwritten; read-only (4 GET + 4 ssh).
Offline simulation of critl cutover (local :20002 answers 6.1.4, server 6.1.3, config vft-6-1): status WARN (not ERROR), guard => step WARN + warning only. FINDING: reason text says "VFT 5.x shadowing" though config is vft-6-1 — wrong for a 6.x local stack; needs wording fix (e.g. "local bridge :20002 reports X, lab server reports Y").
Opinion: patch-only skew (same major.minor) should be OK/INFO with a note, WARN kept for major/minor mismatch or wrong-server; ams reports what the sim PC actually runs.

## VFT drift check — LIVE read-only run (4110b35) — Buffon, 2026-10-15 19:04
Authorized by Supervisor GO (Rashad-directed). 4 GET + 4 ssh, read-only; output to scratchpad --out-dir (dev's vft_sync.* untouched).
scitl1 OK 6.1.3/6.1.3 (vft-6-0) | scitl2 OK 6.1.3/6.1.3 (vft-6-1) | critl WARN ams 6.1.4 vs server 6.1.3 (vft-6-1, local :20002) | itl1 OK 6.1.3/6.1.3 (vft-6-1, via SERVER_HOST). rc=0.
Matches expectations. Confirmed: critl reason still says "VFT 5.x shadowing" for a vft-6-1 config (wording bug). VERDICT: PASS (checks 1-5).

## feature/act-retry-and-itl-act-update (7afd0ea + 548f62f) — Buffon, 2026-10-15
- 7afd0ea retry-cmd presentation: PASS. Both FAIL sites (engine loop + ITL load_group) call report_load_failure right after `[ FAIL ]`; prints labelled yellow line + command on own 8-space line; summary entry "<step>: <reason> — retry manually:\n      <cmd>" renders under the existing `  • ` bullet (engine/ITL/flight_config_loader all use `• {fail}`). results.step FAIL + add_failure unchanged -> success/exit logic unchanged; retry_cmd passed through verbatim. Mock-rendered: OK. Side effect: failure strings in results JSON now contain "\n".
- 548f62f ITL act_update: PASS on mirroring (same shared fn, same args `(results, LAB_NAME, args.dry_run)`, same spot as engine main(): after header, before load_hardware_config). --dry => `act start` only, no setup.sh (inherited). 
- FINDING (not a regression of the commit, but new exposure for ITL): act_update has no try/except and builds `sshpass -p <SIM_PC_PASS>`; with SIM_PC_* unset subprocess.run raises TypeError (None in argv) => ITL run crashes at the first step, contradicting "never abort". Mock-confirmed. itl1 .env SIM_PC_* still unverified (not authorized on live box). Also missing sshpass => FileNotFoundError.
- Tests: act_retry_itl_act_tests 9/9, vft_report_check 27/27 (itl_venv python; system python3 lacks dotenv).
- Re-verify (Supervisor GO, checks 1-5): all PASS. -h rc=0 both scripts, py_compile ok; `-d` main() mocked: act_update called once with ('itl1', True) before load phase; diff 65c9429..548f62f touches only report_load_failure + 2 call sites x2 files + act_update import/call (28 changed lines). Real act_update NOT run per instruction. Finding stands: act_update crashes with TypeError if SIM_PC_* unset.
- 6d164fd act_update SIM_PC_* guard: PASS. Skip only when lab!=mcl and any of USER/IP/PASS falsy (no TypeError); maint update still runs; step WARN + add_warning when maint OK, FAIL (+add_failure) when maint fails; all-set path and mcl untouched (diff read). Tests 14/14 + vft 27/27. Residual: missing sshpass binary (FileNotFoundError) still unguarded; not run live.

## feature/mode-guard eb762bc (interim 2e hard-stop) — Buffon, 2026-10-15
PASS. mode_guard_tests 11/11. Independent end-to-end main() harness (subprocess.run/Popen/input patched; ANY call other than `sim-daemon launcher status` raises; act_update patched to raise if reached), both engines, with and without --load-by-build-name:
- 2e preset -> SystemExit 1 before act_update/prompts/PoDL/loads; only call = the read-only launcher status (ssh; local bash for mcl).
- 4c preset / launcher down (no Preset) -> proceeds to act_update (WARN for unreadable).
- --skip-mode-check / --allow-2e: no read at all (cmds []), proceeds even with 2e preset.
Notes: runs under --dry too (read-only); fail-open on unreadable by design; 4C_BRINGUP_CMD still placeholder; harness may have written results JSON/log files under the normal report dirs (abort path writes them).

## feature/mode-auto-adapt 6aed8c0 — Buffon, 2026-10-15 (CODE REVIEW + MOCKED ONLY, no live)
mode_auto_adapt_tests 25/25. Own mock probes of load_other_mode_devices: happy order stop->4c->load->2e->start OK; stop-fail => no switch/no load, FAIL; PoDL->4c raises / load raises / KeyboardInterrupt => revert (2e + sim start) still runs, exception re-raised; restore raises => sim apps still restarted, mode_restore WARN; 4c ping fail => loads attempted, WARN; restart fail => WARN+manual cmd. git diff -w eb762bc..6aed8c0: load_groups move = only def/nonlocal/enumerate-offset lines changed (claim holds); no inner-only name read outside load_groups. 2e baseline/restore PoDL gated on start_mode; only other podl/PoE flips are the vsc_powered_on block (pre-set True on 2e) and the helper.
Findings: (1) partial sim stop (timeout/1 of 2 apps) => sims_stopped False => no restart; (2) set_lab_power_mode returns True even when check_podl_energise_result recorded a qs33 failure, so mode_restore says OK; PoDL failure does not stop loads; (3) --dry on 2e never dry-loads the real-only groups; (4) flags 1/4 (ADME/VSC resets, ESC order) unverifiable offline.
- Re-verify per Supervisor task (checks 1-6): 1 PASS 25/25. 2 CONFIRMED STALE: all 11 mode_guard_tests errors are AttributeError (check_lab_mode removed from software_update/itl_software_update) -> retire file. 3 PASS w/ gaps (see above; run_sim_apps unset/timeout/no-sshpass => (False,msg), never raises; stop/start argv correct; podl_launcher_client_fn_scitl.py untouched, set_lab_power_mode calls it + check_podl_energise_result each push). 4 PASS. 5 PASS (diff -w + AST; did not re-run 4c event-stream compare). 6 PASS: ITL diff = pure removal of the interim guard; itl1 has no mode guard/adapt now.

## feature/mode-auto-adapt 99996de — Buffon, 2026-10-15 (REVIEW + MOCKED ONLY)
mode_auto_adapt_tests 39/39. Own probes (nested borrow_remote inside borrow_4c, 2e-inhabited): happy order stop MDC->4c->rest->stop radios->remote_on->load->remote_off->start radios->2e->start MDC; inner load raises / KeyboardInterrupt / remote power-on fails / 4c enter fails / MDC stop fails => every revert level still runs in reverse, _SIM_APPS_DOWN empty, exception re-raised. sim-daemon argv: double-quoting verified by executing the ssh payload through bash with a stub: args = application stop -y -r ^(a|b)$ exactly. podl_launcher_client returns dict with posted/reason/energised_unexpectedly (podl_push_ok keys match). run_sim_apps/_sim_ssh graceful when SIM_PC_* unset. sims-up: ensure_sim_apps_up sits right before section("Simulation Launcher") on the common path (normal + --load-by-build-name), skipped under dry.
FINDINGS: (1) BUG 2e-REMOTE start: borrow_remote depower = (start_flight != 'remote') ignores mode -> depower=False -> vscg/edrg left powered after restoring 2e (mock-confirmed). Should be not(start_mode=='4c' and flight=='remote'). (2) stop_sim_apps/start: pre-stop state not recorded; apps that were already STOPPED get started by the restore; stop-confirm treats status output other than SimApplicationState.RUNNING as UNKNOWN -> a successful stop could be judged failed if STOPPED prints differently (live-only). (3) flight-undetectable abort fires after act_update (setup.sh already ran). (4) remote_power_on omits run_itl's inv_boards enable (assumed already on in 4c) and runs act_reset blocking (run_itl non-blocking); 4c borrow still lacks adme/vsc/qi/fcc resets. (5) -r/-y stop/start form untested live.

## feature/mode-auto-adapt 32c1c24 — Buffon, 2026-10-15 (REVIEW + MOCKED ONLY)
mode_auto_adapt_tests 63/63; act_retry/vft OK; all touched files py_compile; flight_config_loader --remote on scitl1 exits with the new message.
**FAIL (run_itl.py extraction NOT behavior-identical):** old `is_scitl_critl_and_piloted = lab in (scitl1,scitl2,critl) and args.mode=='4c'`; new default `piloted = lab in (...) and not automation` where automation = (mode=='2e' or -a). Differential test old-vs-new over mode{2e,4c,5b,None} x -a{0,1} x flight x 5 labs: 18/80 mismatches, all scitl1/scitl2/critl: (-m 4c -a 1) now SKIPS adme/vsc/qi/fcc resets; (-m other/None, -a 0) now RUNS them. itl1/mcl identical. Fix: run_itl passes piloted=(LAB in (...) and args.mode=='4c') explicitly. launch_shell move + log/info/sleep/poe wiring otherwise identical (PoE order, sleeps, prints, act_reset order). Deploy note: run_itl now imports lab_power_up at top; the file must ship with it.
Engine review: qs33/not-posted => borrow stops, nested False fails outer + both revert (probed earlier, tests cover); pre-state-only restores OK; depower = not(4c and remote) OK; dry runs load_fn with _PlannedResults (FAIL->WARN); detection+aborts precede act_update OK.
Findings: (a) snapshot_running treats UNKNOWN (unparseable) as not running -> fail-OPEN: if status format ever mismatches, MDC sim apps are NOT stopped and real devices powered anyway (RuntimeError only on ssh failure). (b) post-loop `native/rest` recomputation re-excludes REMOTE_GROUPS, so on a lab with remote-named groups but no remote config they would be dropped on a 2e start (n/a today after yaml deletes). (c) FCC reset is fire-and-forget with no trailing settle, overlaps first loads. (d) 2e-remote start: borrow_4c's power_up_lrus('remote') powers vscg/edrg during the real-only loads, then nested remote borrow depowers. (e) 4c borrow = set_lab_power_mode (30s) + power_up_lrus (30s+45s...) double settles. (f) -r/-y form, status parse, reset timing live-only.

## feature/mode-auto-adapt 06dbb0b — Buffon, 2026-10-15 (REVIEW + MOCKED ONLY)
63/63. Gate = remote yaml has vscg_lru_zynq (scitl2 only; verified: scitl1/critl have radio_lru_zynq only); yamls/flight_config_loader/GUI restored (diff vs 99996de empty). Parse/read error => False.
OPEN (unchanged from 32c1c24): (1) run_itl.py `piloted=` NOT fixed (grep: no piloted arg in run_itl) -> 18/80 scitl/critl mode/-a combos differ from HEAD~. (2) NEW LIVE-RELEVANT: post-loop `rest` (software_update.py ~L3042) re-excludes REMOTE_GROUPS while remote_groups was cleared to {} for non-borrow labs => on a 2e start of scitl1/critl with `-p remote`, radio_lru_zynq is in neither `others` nor remote_groups and is never loaded (silent skip). Fix: drop the post-loop recompute (reuse the earlier native/rest) or keep REMOTE_GROUPS in rest when not need_remote_borrow.

## feature/mode-auto-adapt a4740db — Buffon, 2026-10-15
PASS. 66/66, compiles. Differential old-vs-new run_itl power-up sequence now 0/80 mismatches with explicit piloted=(LAB in scitl1/2/critl and mode=='4c'). Post-loop native/rest recompute removed; earlier gate-aware definitions used (radio_lru_zynq stays in `rest` when no borrow). Carried non-blockers: snapshot fail-open on unparseable status, FCC reset overlap, double settles, live-only items.

## feature/mode-auto-adapt a92132a (final gate = file presence + fcc wrapper guard) — Buffon, 2026-10-15
PASS (review + mocked). NOTE: the dev worktree branch was reset back to a4740db after I began (reflog: `reset: moving to a4740db`); a92132a is now unreachable from the branch (only reflog/dangling) -> must be re-pointed/cherry-picked before push. I verified a92132a in a detached temp worktree (since removed): 69/69, compiles, remote yamls only for scitl2, diff vs a4740db = yaml deletions + flight_config_loader --remote guard + GUI + lab_has_remote_config (file presence) + scheduler/flight_config_loader.sh guard (bash -n ok, vars defined before use, message parity with the .py).
Ops flag: deleting scitl1/critl remote yamls => `remote fcc-only` / `remote all` timers/cron (fcc-remote-reload, flight-config-remote) on those labs now exit 1 cleanly BEFORE power-on; earlier dev note said scitl1's remote yaml fed fcc_remote_reload (hw_2p1_remote). Confirm FCC_REMOTE_RELOAD_ENABLED / FLIGHT_CONFIG_REMOTE_ENABLED are false on scitl1/critl (not checked: no live access).

## feature/mode-auto-adapt a4740db — FINAL consolidated verification, Buffon, 2026-10-15
HELD at a4740db (a92132a abandoned). PASS: HEAD=a4740db, clean (only untracked .claude/.mcp); mode_auto_adapt 66/66, act_retry OK, vft 27 OK; all touched py compile; -h rc 0 (software_update, itl_software_update, flight_config_loader); remote yamls present for scitl1/critl/scitl2, no diff vs 99996de in flight_config_loader/GUI/lab_configs/scheduler; no residue of interim guard (--skip-mode-check/check_lab_mode/4C placeholder gone). Earlier-verified items stand: run_itl power-up differential 0/80, qs33/nested revert, pre-state restores, depower matrix, dry, aborts before act_update, radio_lru_zynq not dropped. Nothing run live. Carried non-blockers + live-only list unchanged.
- Final re-probe at a4740db of borrow_4c with nested borrow_remote (9 failure cases: happy 2e/inh + 2e/remote, inner load raises, KeyboardInterrupt, remote power-on unsafe, 4c switch unsafe/qs33, MDC stop fails, restore-to-2e raises, sim restart fails): every case reverts in reverse order, restarts the apps that were stopped, re-raises exceptions; failed restart leaves apps in _SIM_APPS_DOWN for ensure_sim_apps_up before sim_update. depower=True on all 2e starts. Test names cover banner-iff-borrow, banner before act_update, all aborts before act_update, ESC-first, dry dry-loads, load_by_build_name sims-up, already-stopped not restarted.

## feature/mode-auto-adapt @ 129f2c2 (skip_resets + PDIF confirm gate) — Buffon — PASS (review + mocked only, no live)
- HEAD 129f2c2 clean; diff vs a4740db = lab_power_up.py + software_update.py only (run_itl.py untouched).
- mode_auto_adapt_tests 71/71, act_retry OK, vft 27/27; files compile.
- Differential old(a4740db) vs new power_up_lrus default: 0/60 mismatches over automation x flight x lab x piloted(None/T/F) => run_itl byte-identical (transitively still 0/80 vs original run_itl block, run_itl.py unchanged).
- skip_resets=True: no act_reset launched in any combo; PoE enable/disable sequence identical to default; only sleeps 30/45/10 remain. Borrow callers (power_up_borrowed_lrus -> borrow_4c, remote_power_on) are the only users passing True.
- PDIF: confirm() gate; --yes auto-yes; --dry skips prompt; decline => SKIP step "declined".
- Residuals: borrow no longer resets ADMe/VSC/QI/FCC (live: confirm the already-running lab needs none; scitl1 test by Rashad motivated it); earlier carried items unchanged.

## feature/mode-auto-adapt @ e1654e0 (text-only sim stop/restart output) — Buffon — PASS (review + mocked)
- Diff vs 129f2c2: software_update.py +6/-2, only info()/status_line() lines added/recoloured; no control-flow, argument or return change (started/not-started branch is the same condition re-expressed). join(stopped_apps) is safe (to_stop initialised () and set before stop_attempted). mode_auto_adapt 73/73, act_retry OK, vft OK.

## feature/mode-auto-adapt @ 8a2ace6 (plain-language summary labels + 'Software loaded' line) — Buffon — PASS (review + mocked)
- software_update.py only (+71/-17). Results.step gained display/title kwargs stored in results.human (index->labels), never in self.data/JSON: step name/status/detail records identical with/without labels (checked), 'human' absent from JSON. _PlannedResults forwards **kw. Borrow/restore control flow untouched; only title=/display= args added.
- Summary wiring: args.build_tag and build_refs_by_name ({} default at 2853, passed only if --load-by-build-name else None) in scope at the Summary; software_loaded_text handles tag / by-name (id #N, tag X, skips None) / empty. auto_adapt 'what' text uses remote_groups, which is still populated whenever need_remote_borrow (same dict feeds the existing banner line), so no KeyError.
- 77/77, act_retry OK, vft OK, compiles. Nit: _ADAPT_START module-global (human text only).

## mode-auto-adapt @ eb65fd3 (amend of 8a2ace6: restore labels name start mode) — Buffon — PASS: diff vs 8a2ace6 = _restore_title/_restore_display text only (+11/-7); step keys/JSON/flow unchanged; 77/77 + act_retry + vft; compiles.

## mode-auto-adapt @ e8bc470 (software_loaded_text one build-name per line) — Buffon — PASS: 1-line text change in software_loaded_text; output checked (tag / by-name list / none entered); 77/77 + act_retry + vft.

## mode-auto-adapt @ aada534 (pad build-names so colons align) — Buffon — PASS: text-only (+4/-2 in software_loaded_text); aligned output, empty/None entries OK (max default=0); 78/78 + act_retry + vft.

## feature/mode-auto-adapt @ 14c57b4 (9429334 remote groups from remote yaml, 7b48343 vscg maint->air, 14c57b4 act_update confirm) — Buffon — PASS (review + mocked, no live)
- 87/87, act_retry OK, vft OK, -h rc0 on software_update/itl_software_update.
- Independent probe (whole-main harness, scitl2, 2e/4c-inh/4c-rem x -p inhabited/remote): 2e & 4c-inhabited both borrow remote (stop radios -> remote power-up -> load vscg+radios from remote yaml -> off vscg/edrg -> restart radios); vscg/radio load counts identical across 2e and 4c-inh (1/1 inhabited, 1/3 remote), no duplicates; 4c-remote start: no borrow, no depower; -p remote 4c-remote loads vscg+radios natively. scitl1/critl: no remote borrow (real gate), unchanged; itl1/mcl skip mode step.
- vscg/radio each maint -> load -> air in finally, strictly alternating, ends in air; lab_power_up has no switch_network_mode. Build-name prompt gets {**hardware_group, **remote_groups}; total_groups counts remote groups once.
- act_update confirm in both scripts (confirm/status_line imported in itl); -s auto-yes; decline => SKIP step, run continues.
- Observations: (a) scitl2 4c-REMOTE start with -p inhabited loads NO vscg/radios (no borrow, not native) - arguably should load them directly since they are real+powered; (b) scitl2 now aborts on undetectable flight config even with -p inhabited (needed to decide the borrow); (c) maint switch failure doesn't block the group load (pre-existing for radios); (d) every scitl2 inhabited update now adds vscg+radios loads (as requested). Live-only: vscg maint-network script on scitl2.

## feature/mode-auto-adapt @ 14c57b4 — Buffon independent verify (VERIFY TASK c0c6) — PASS
- cmd: cd ~/lab-team/worktrees/dev-sandbox && PYTHONPATH=$PWD TREE=$PWD ~/venvs/itl_venv/bin/python3 ~/lab-team/state/mode_auto_adapt_tests.py -> 87/87 OK (dev suite; 73+14). New own file ~/lab-team/state/buffon_remote_verify_tests.py -> 11/11 OK (real collect_distinct_build_names via re-exec of run_main).
- Covered: scitl2 2e/4c-inh x both -p borrow remote+banner "remote (vscg+radios)"; loads between powerup/off from remote yaml; 4c-remote no borrow/no depower/no banner; depower expr; scitl1/critl no remote borrow; itl1 mode_check SKIP (mcl has no sw-update config: n/a); maint flip only vscg+radio (hrr flip pre-existing separate), brackets loads, ends air, air in finally; build-name prompt gets remote groups on borrow, none on gate-false; act_update confirm both scripts + decline SKIP.

## feature/mode-auto-adapt @ 215b9f9 (7b48343 reverted: maint flip radios-only again) — Buffon — PASS on code; 1 STALE dev test
- Diff vs 14c57b4 = software_update.py maint_group removed (-6/+4), back to radio_group-only flip. act_retry/vft OK; my buffon_remote_verify_tests 11/11 (updated: only radio maint/air, brackets loads, no vscg flip, air in finally; everything else in spec still passes).
- mode_auto_adapt_tests: 86/87 - the one failure is test_d_vscg_and_radios_flip_maint_then_air_and_lab_ends_in_air (encodes the reverted VSCG flip; expects [maint,air] for vscg) -> dev must update/remove. Not a code defect.

## feature/mode-auto-adapt @ 1e6bb8c (VSCG+radio ping-wait in remote_power_on; 4c borrow header excludes remote groups) — Buffon — PASS (review+mocked)
- diff vs 215b9f9: software_update.py +8/-1 only. remote_power_on: after powerup + VSCs wait, wait_for_ping("VSCG + radios", VSCG .132-.134 + Radios .16-.19 parsed from emulator_ips.txt, timeout=90); timeout => add_warning only, returns True (never aborts); runs before any load (enter_fn). Shared by both remote borrows (2e nested and 4c-inh). 4c borrow desc = others only; section "Borrow 4c" has neither remote group, "Borrow remote" has both.
- my buffon_remote_verify_tests 13/13 (2 new); dev suite 86/87 (only the known stale test_d vscg-flip test). Prior assertions all hold.

## fix/hqvm-nm-unmanage-air-vlans @ 4c104d1 (off main 4edb6d2) — Buffon — PASS (static review, nothing executed)
- diff main..HEAD = 6 files, 42 insertions / 0 deletions (--numstat); all 6 scripts bash -n OK.
- nmcli block is the first non-comment command in all 6 (scitl1/scitl2/critl x air/maint), 4 ifaces (netA-air, netA-air-jail, netB-air, netB-air-jail), `|| true`, stderr hidden; idempotent (repeat `managed no` harmless; runtime-only; no-op if VLAN absent at start).
- .202: air mode del .144/.145.202 on netA/B-air, add on netA/B-air-jail; maint mode del on -jail, add on netA/B-air — present in all 6, untouched.
- FLAG critl (both modes): `nmcli connection up netplan-enp0s31f6/netA-air/-jail/netB-air/-jail` run AFTER the unmanage and BEFORE the ip addr/mac lines. Beyond noise: explicit user activation of a profile can clear NM's runtime "unmanaged (user explicit)" flag, so these may RE-MANAGE the 4 VLANs and defeat the fix on critl (live-only to confirm; scitl1/scitl2 have no such lines). Recommend removing the 4 VLAN lines in critl (keep enp0s31f6 if needed) or re-running the unmanage loop after them.

## fix/hqvm-nm-unmanage-air-vlans @ 897469c (combined vs main) — Buffon — PASS (static)
- main..HEAD: 6 files; +42 (identical 7-line unmanage block x6), -8 (exactly the 4 netplan-net{A,B}-air[-jail] "nmcli connection up" lines in each critl script); nothing else changed. bash -n OK x6; block first command in all 6; critl keeps only `nmcli connection up netplan-enp0s31f6`; scitl1/2 have none; 4 .202 add/del lines per script unchanged (air: -jail gets .202; maint: netA/B-air gets .202). Critl flag resolved (live confirmation still needed).

## hqvm @ 897469c (VERIFY c0c6) — Buffon — PASS 5/5 (scripted static check: executable lines of each script == main minus intended removals; block first, before vlan_control/ip; .202 add present on correct ifaces; bash -n x6; diff +42/-8).

## fix/confirm-ctrlc-and-remote-gate @ b5df03f (off main af6119e) — Buffon — PASS on code (review + mocked + real-pty probe)
- diff: software_update.py only (+23/-2); itl_software_update.py untouched. ctrlc_remote_gate_tests 14/14; act_retry OK; vft OK.
- (1) REAL pty probe of get_single_key: \x03 -> KeyboardInterrupt with tty restored (ECHO+ICANON on); 'y', '\r', 'n', '\x1b' returned unchanged. __main__ wrapper -> "Aborted by user (Ctrl-C)" exit 130 (tested). Mid-borrow: KeyboardInterrupt hits borrow_config's except BaseException/finally -> exit_fn + sim restart run BEFORE propagating (unit + whole-main confirm-inside-borrow test).
- (2) gate right after lab_name (before any logging of lab state/PoDL/act/loads); scitl1/critl -p remote -> red message, exit 1, zero events; scitl2 -p remote proceeds on all 3 start presets; -p inhabited unaffected on all 3 labs; skipped when LAB_NAME unset.
- !! 3 tests in mode_auto_adapt_tests.py now FAIL on this branch (RemoteGating: test_lab_without_remote_config_skips_remote_borrow_entirely, test_gate_false_remote_named_groups_are_still_loaded_on_every_start_state, test_unknown_flight_does_not_abort_when_lab_has_no_remote_config): they run -p remote on gate-false labs (exit 1 now) - stale, need rewrite to -p inhabited/expect rejection. Not a code defect.
- Notes: software_load_gui PILOT_CONFIGS_BY_LAB only restricts scitl1 -> GUI can still offer "remote" for critl and then the script exits 1 (add critl); README line 134/-p remote example is generic; run_itl.py has its own get_single_key (no Ctrl-C handling; out of scope); Ctrl-C during the revert itself can interrupt it (pre-existing); scitl1/critl -p remote path (radios-only remote yaml) is intentionally dropped.

## fix/confirm-ctrlc-and-remote-gate @ 925a04e (b5df03f + scitl1 remote yaml removal) vs main af6119e — Buffon — PASS on code, 1 SAFETY FLAG + stale tests
- diff vs main: scitl1/software_update_config_remote.yaml deleted (-92) + software_update.py (+24/-3, gate comment updated). ctrlc_remote_gate_tests 16/16; act_retry OK; vft OK.
- Consumers of the scitl1 remote yaml (grep all py/sh/yaml/md/systemd): software_update.py lab_has_remote_config (missing file -> False; scitl1 False/critl False/scitl2 True verified), load_hardware_config (SystemExit "No config for scitl1 -p remote ... not found" - loud, before any action in software_update), software_load_gui (glob-driven: scitl1 simply stops offering remote; PILOT_CONFIGS_BY_LAB scitl1 entry now redundant), flight_config_loader.py --remote (load_hardware_config -> same SystemExit). Nothing else hard-requires it.
- !! SAFETY FLAG: scheduler/flight_config_loader.sh remote <all|fcc-only> --power-cycle powers the lab ON (run_itl stage 1 via SIM PC), sleeps 60s, THEN runs flight_config_loader.py, which fails on the missing yaml (exit 1), then ALWAYS powers off. If the scitl1 user timers fcc-remote-reload / flight-config-remote are enabled there (apply_schedule defaults false; README/apply_schedule say scitl2 only) each trigger = a pointless power-cycle + failed run. Wrapper has no pre-check. Recommend: confirm on scitl1 `systemctl --user list-timers` shows those timers disabled (read-only; needs Supervisor go), and/or add a wrapper/loader pre-check (yaml exists for <config>) BEFORE power-on.
- STALE dev-suite tests now (mode_auto_adapt_tests 82/87): the 3 RemoteGating ones noted earlier + RemoteGate.test_the_remote_yamls_are_all_still_there... and test_no_file_deletions_and_no_flight_config_loader_change_on_this_branch (assert scitl1 yaml present / no deletions). Need updating, not code defects.
- Also: flight_config_loader.py docstring references nonexistent scheduler/fcc_remote_reload.sh (stale, harmless).

## ctrlc-gate @ 925a04e re-verify (c0c6) — Buffon — PASS 1/2/3 (see entry above; tip confirmed: critl remote yaml kept, scitl1 gone, scitl1/critl -p remote -> clean message exit 1 with real lab_has_remote_config, scitl2 proceeds, itl untouched). Flags carried: wrapper power-cycle-then-fail if scitl1 remote timers enabled; 5 stale dev-suite tests.

## jqs1 Phase 1a — s4sysv-metrics.py @ 2cdc426 (+ webroot/s4sysv-catalogue.json, untracked) — Buffon — PASS
- Read-only: only urllib GET requests (no data/method/POST/PUT/DELETE in source; mocked run: 1 list + 1 param GET per S4SYSV config, nothing else). Token only in the Authorization header; stdout prints counts + new_tokens only; errors are swallowed/generic (no header/URL-with-token). teamcity.env is mode 600 and gitignored (*.env).
- Counts vs TeamCity (independent live read-only GETs): root project 296 configs; S4SYSV 271 (CRITL 157, SCITL2 114) == catalogue source_configs set exactly (0 only-in-either); 154 scenarios; 0 paused. Server-wide S4SYSV = 8490, ALL outside the root project (6754 sandbox + 1736 ACT-release etc.) => excluded by scope; sandbox/dsl in-root = 0; catalogue contains no sandbox/dsl string. No SCITL1 S4SYSV nightlies exist.
- scenario_id: from flight-script basename s4sysv_<id> (all 150 consistent, 0 mismatches), 4 CRITL configs w/o that pattern fall back to the config NAME "S4SYSV-<id>" (4389/4570/4763/6952, correct); id lengths 2-5 digits, no 1180960-style id; synthetic test: id 1817 from script/name for config "..._S4SYSV_181760knots", speed 60 parsed separately. Last-resort fallback is the buildTypeId digits (greedy, would give 181760) - never hit in real data; recommend dropping it or marking id_source.
- Unmapped path (synthetic): unknown subsystem (Hydraulics, ClawSmoke), unknown facet (SMOKE), unknown lab (MARS) all -> new_tokens with count/example, displayed "(unmapped: X)"; sandbox/dsl configs counted sandbox_excluded; non-S4SYSV ignored; missing FLIGHT_SCRIPT_FILE -> flight_script_missing+name fallback; multi-feature configs -> speeds [0,60], scalar speed null.
- Spot-check 6 random scenarios vs live FLIGHT_SCRIPT_FILE: ids and speeds consistent (speeds union across per-speed CRITL configs).
- Minor: fetch_flight_script swallows transient errors silently (shows only as flight_script_missing, no retry; script keeps going with name-derived id and no speed/release); EXCLUDE_RE 'dsl' is a substring match (0 false hits now).

## jqs1 Phase 1b — s4sysv-metrics.py @ 090f1cb (store + ingest + rollup) — Buffon — PASS (live read-only GETs + local DB copy)
- Tests: s4sysv_store_tests 8/8.
- Idempotence: ran `ingest` TWICE against a COPY of s4sysv-store.db (S4SYSV_DB override; real DB/rollup untouched): 274 configs, 2417 builds listed, 2417 skipped known, 0 new, 0 rows written, 0 errors, both runs. Upsert PK (build_id,run_idx,test_name): 0 duplicate keys in DB; failed fetches are not recorded so they retry.
- GET-only/token: only urllib GET (no method=/data=/POST/PUT/DELETE); retries only on 5xx/URLError; prints are the stats JSON only; token string absent from both run outputs; teamcity.env 600 + gitignored; store db gitignored (*.db? check-ignore output above).
- Rollup math: recomputed from the DB independently: total_rows 174,890, status SUCCESS 114,420 / FAILURE 7,411 / IGNORED 53,059 (not counted); tests 41,799, attempts 121,831, passes 114,420, ever_passed 39,479, never 2,320, flaky 1,770 - all equal to JSON; per-subsystem attempts/passes/pass_rate and by_source nightly(54,234/50,236, 904 builds) saas(67,597/64,184, 1,484 builds) match exactly.
- vs TeamCity (4 builds, live): row counts, SUCCESS/FAILURE/IGNORED split, test-name sets, summed durations, build status, finish time and env.FLIGHT_SCRIPT_FILE all equal (SCITL2 nightly 37312403: 66/1/2; CRITL nightly 37312407 63/1, 37312401 61/0; SCITL2 SaaS 37316921: 1 FAIL + 44 IGNORED).
- SaaS scope: only SCITL1/SCITL2/CRITL1 BDD configs. Other SaaS configs exist (CHIPS, CHIPS host tools, HEF SLL, PILSIM, Replay, 2p1, SLL, Scheduler CRITL1, HRR mirror). NOTE: sampling 15 latest builds each: CHIPS BDD 7/15 and SLL BDD 12/15 carry s4sysv FLIGHT_SCRIPT_FILE => deliberately excluded S4SYSV traffic (not lab sims); confirm that exclusion is intended. 4 SaaS builds + 25 builds have no S4SYSV tests (ntests NULL/0), recorded but not counted.
- Multi-feature rule: 27,012 nightly rows (75 `multi:<sid>#<n>:<hash>` variants, SCITL2) all multi=1 with feature NULL + candidates; 0 rows bound by name; 0 multi=0 rows inside multi-feature builds; stable sha1 hash; subsystem/facet carried when unanimous; speed NULL -> bucket "mixed (multi)"/N/A.
- Residuals: all branches counted (nightly develop 874 + feature/AVX-20007 38; SaaS develop only) - feature-branch nightlies feed pass rates; run_NNN multi attribution unresolved by design (reattribute available); 1,063 heuristic + 165 unclassified rows; rollup spans whole store, not just window_days (documented in note).
- !! BACKUP HAZARD: s4sysv-store.db (109 MB, grows daily) is untracked and NOT gitignored; backup-to-github.sh does `git add -A` -> it will be committed/pushed nightly. GitHub rejects files >100 MB (push would fail, possibly breaking the whole daily backup) and it bloats history. Add `s4sysv-store.db` (or `*.db`) to ~/lab-team/.gitignore (or relocate outside the repo) BEFORE the next backup.

## jqs1 rollup two-level identity @ 9b25158 — Buffon — PASS
- s4sysv_store_tests 9/9. rollup() is a pure recompute (no re-ingest; real DB/ingest untouched by me). JSON now {scenario_level, variant_level}; variant_level also carries by_subsystem_speed/by_speed.
- Independent recompute from s4sysv-store.db (plain SQL/py, identity = coalesce(scenario_id,variant_key), test_name): scenario level tests 12,198 / attempts 121,831 / passes 114,420 / ever_passed 11,123 / never 1,075 / flaky 1,402 and overlap both 8,057 (both_ever_passed 7,557) / nightly_only 1,926 / saas_only 2,215 - ALL EXACT vs JSON; nightly 9,983 tests (54,234 att/50,236 pass/9,132 ever), saas 10,272 (67,597/64,184/9,471) exact; nightly+saas_only+both partition = tests. by_subsystem (incl. (unclassified) 58) exact; subsystem and facet tallies each sum to 12,198; 0 identities with >1 subsystem (so the "best-attributed row" pick is unambiguous). Lists not truncated (1,075 never, 1,402 flaky). variant_level totals unchanged from Phase 1b (41,799/…).
- Semantics caveat: scenario level unions speeds/labs/sources, so ever_passed is "passed anywhere"; count of scenario tests spanning >1 variant where some variant never passed is reported in the message (masking).

## jqs1 by_source micro-fix @ e95a8dd — Buffon — PASS
- _summarize: by_source = 3 mutually exclusive buckets (both/nightly_only/saas_only: tests, ever_passed, never_passed, ever_passed_pct) + total (assert == tests); per-source attempts moved to per_source. store tests 9/9.
- Independent recompute from s4sysv-store.db at BOTH levels: scenario 8,057+1,926+2,215 = 12,198 (ever_passed 7,557/1,627/1,939; never 500/299/276); variant 4,760+9,895+27,144 = 41,799 (ever 4,733/9,053/25,693). Buckets sum to totals.tests and total ever_passed; pct = round(100*ever/tests,1); per_source tests/attempts/passes/ever_passed exact; both+nightly_only = nightly per_source tests.

## jqs1 enrich (software/USID) @ 9a0f446 — PASS (Buffon)
- tests s4sysv_store_tests.py 13/13. Read-only GETs only (own fetch, token not printed). Nothing modified/pushed.
- usid/build_tag vs launcher debug.log live (TeamCity artifact !/itl_launcher/debug.log): 36855187 nightly CRITL d164fd591f23ce3d/s4tc-v3.11, 36912759 + 37055365 saas CRITL 9bfcc81bed027628/s4tc-v3-b285 — all match store; vcs/maestro/preset match build params. NULL builds: 36693410 (empty log), 36720681 (log present, no USID line) — correct NULL.
- by_software/by_build_tag/by_maestro_tag/by_preset (44/14/7/1 groups, none truncated): every row's tests/attempts/passes/ever_passed/builds recomputed independently from store = 0 mismatches. e.g. e0d3a235d1: 9532 tests/27023 att/25307 pass/8697 ever/525 builds.
- Notes: software_note claims "USID is per-lab-sim" but 9bfcc81bed spans CRITL+SCITL2; coverage 2344/2417 builds with USID; slices cover 2388 builds (rest have no SUCCESS/FAILURE rows).

## jqs1 tweak @ ed6dd9c (tags[], drop by_preset) — PASS (Buffon)
- tests 13/13. by_software/by_build_tag/by_maestro_tag items: tags[] == sorted distinct build_tag per key recomputed from store, 0 mismatches (max 3 tags; 9bfcc81bed -> b284,b285,v3.12). by_preset gone from JSON; counts unchanged (e0d3a235d1 9532 tests/525 builds). Note text updated (also fixes per-lab claim). s4sysv-store.db now gitignored (.gitignore:48) — backup hazard CLOSED.
- Side effect: field renamed build_tags->tags in ALL slices (by_build_tag, by_maestro_tag too); consumers of build_tags must follow. Nothing modified/pushed.

## jqs1 follow-up @ 52516fe (breakdown[], full usid, v_results) — PASS (Buffon)
- tests 13/13. All 44 by_software items: sum(breakdown.tests)==item.tests and sum(ever_passed)==item.ever_passed (0 bad). Full `usid` == the single distinct builds.usid for each usid-kind key (0 bad); absent on vcs-kind rows; breakdown only on by_software.
- Independent recompute of 9bfcc81bed (10298 tests, 6 subsystem x facet rows incl. pass_rate) == JSON exactly. Fresh store (S4SYSV_DB temp file) -> open_db creates v_results; reopen idempotent; real store has v_results, 174,890 rows == results (join lossless). Temp db removed. Nothing modified/pushed.

## jqs1 by_lab pivot @ 637c464 — PASS (Buffon)
- tests 13/13. Independently recomputed EVERY by_lab cell (tests/ever_passed/pass_rate) for all usid-kind by_software items from the store (cell = global best-attributed subsystem/facet per scenario test, then per-lab pass counts): 0 mismatches, no empty-lab cells. Invariants hold: per-lab tests <= cell tests <= sum over labs (tests can run in both labs). Nothing modified/pushed.

## jqs1 last_night @ 78f499a — PASS (Buffon)
- tests 15/15. Window 2026-10-18T08:00-07:00 -> 2026-10-19T08:00-07:00 = 15:00Z..15:00Z (hand-derived PDT) matches. Independent SQL (builds.ts in [start,end), SUCCESS/FAILURE): totals 5221 tests/6456 att/5808 pass/648 fail/95 builds/48 failed builds; by_lab CRITL 4612/4612/4099/513/68b/34fb, SCITL2 1025/1844/1709/135/27b/14fb; by_source nightly 69b, saas 26b — all exact; subsystem attempts sum == totals. results.ts == builds.ts everywhere.
- PT boundary: synthetic in-memory rows at 14:59:59Z/15:00:00Z (both edges): start inclusive, end exclusive. last_night_window across DST (2026-11-01 PDT->PST, 2026-03-08 PST->PDT) stays 08:00 wall-clock, now-before/after-08:00 correct. Nothing modified/pushed.
- Note: by_lab tests sum (5637) > totals.tests (5221) — same test run in both labs (distinct per group); expected.

## jqs1 FULL VALIDATION (A-F) — see state/s4sysv-validation.md (Buffon)
A,B,C,D,F PASS; E FAIL: Datasette canned queries count IGNORED rows (kata ns8s -> Ronaldinho). Notes: 7 b285-tagged builds carry the v3.11 USID (launcher log), 6299 run-not-authored, funnel units cosmetic. Read-only; nothing modified/pushed.

## jqs1 scenario_health @ d4ac663 — PASS w/ 1 discrepancy (Buffon)
- tests 16/16. Independent recompute from store (own code): run 157, fully_green 44 (28.0%), strict 38 (24.2%), clean_run 97 (61.8%) overall; per subsystem (unclassified 1/1/1/1, Claw 40/4/3/6, Flight Sensors 48/13/12/34, Pilot Inceptors 31/9/7/20, Powered Network 37/17/15/36 as run/green/strict/clean) ALL exact; no scenario spans >1 subsystem so assignment unambiguous; sum by_subsystem=157; strict<=green<=run. authored_scenarios 219 == coverage.json authored_in_pipeline.
- DISCREPANCY: run_pct_of_authored 71.7 = 157/219 but 157 includes 6299 (not authored) + 4 HE-authored scenarios; coverage.json says 152/219 = 69.4%. Two different "% run of authored" on the same tab. Fix: numerator = run∩authored-in-pipeline (152), or relabel. Nothing modified/pushed.

## jqs1 per-USID scenario_health @ 629d576 — PASS (Buffon)
- tests 16/16. All 45 by_software items' scenario_health (run_scenarios/clean_run/fully_green + pcts) recomputed independently from store (build->key by usid[:10] else vcs[:10]; S/F rows only; clean = >=1 build 0 FAILURE & >=1 SUCCESS; green = every attempted test passed within that software): 0 mismatches. e0d3a235d1 156/79/74; 9bfcc81bed 152/82/75; 9a56c72c59 7/2/2. Bounds ok.
- Note: per-software fully_green (74/75) > global fully_green (44): per-software judges ever-passed WITHIN that software's builds, global across all; expected, but label it so the tab isn't read as a contradiction. Only by_software carries it (not by_build_tag). Nothing modified/pushed.

## jqs1 scenario ever/never/flaky @ d45cd7e — PASS (Buffon)
- tests 16/16. Per-build recompute from store (clean = 0 FAILURE & >=1 SUCCESS; failed = any FAILURE row): overall run 157 / ever_passed 97 (==clean_run) / never 60 / flaky 97 (61.8/38.2/61.8%), and all 5 subsystem rows (unclassified 1/1/0/1, Claw 40/6/34/6, FS 48/34/14/34, PI 31/20/11/20, PN 37/36/1/36) exact incl. pcts. Previous discrepancy FIXED: run_pct_of_authored now 69.4 = run_in_pipeline 152/219 == coverage.json.
- Observation: flaky == ever_passed in every row because every scenario with a clean build ALSO has a failed build (0 always-clean scenarios; all 97 clean scenarios have >=3 builds) and all 60 never-clean scenarios have failed builds. Metric correct but non-discriminating right now; a "stable" bucket (clean, never failed) would show 0. Nothing modified/pushed.

## jqs1 build_health @ 6627975 — PASS (Buffon)
- tests 17/17. Independent recompute (builds table ts+source; build = >=1 SUCCESS/FAILURE row; clean = 0 FAILURE rows): overall 2397 builds/772 clean/32.2%; 5 rolling 7d buckets ending as_of 2026-10-19T16:39:34-07:00 (builds 165/439/649/510/634, clean 19/113/187/186/267 = 11.5/25.7/28.8/36.5/42.1%), week_start/end PT dates, this/last week, delta_pts +5.6 — exact; by_source nightly 904/234 (this 46.0 vs last 33.9, +12.1) and saas 1493/538 (41.1 vs 38.9, +2.2) exact incl. every weekly bucket; sources sum to overall; buckets sum to 2397 (no build outside window); no build on a bucket edge ([lo,hi) semantics matched).
- Notes: oldest bucket (09-14..09-21) is PARTIAL (store starts 09-19 18:34Z, ~2 days) -> its 11.5% is not comparable; this_week bucket ends at generation time (not a calendar week). Nothing modified/pushed.

## jqs1 scenario_health.by_speed @ 8109f31 — PASS (Buffon)
- tests 18/18. Keys/order == variant_level.by_speed (13 buckets: 0..160kt, N/A, mixed (multi)). All 13 buckets' run_scenarios/clean_run/fully_green + pcts recomputed independently (own bucket fn: speed!=NULL->Nkt; multi w/ any candidate knots token->mixed; else N/A; judged on that bucket's rows only): 0 mismatches; dev speed_bucket() == my parse on every distinct (speed,multi,candidates). Overlap confirmed: 69 of 157 scenarios sit in >1 bucket; bucket run_scenarios sum 335 != 157 (by design). No multi row has a non-NULL speed.
- Illustration that green != clean: 80kt (scenario 6168): clean_run 0 / fully_green 1 — both builds have 1 FAILURE + 82 SUCCESS rows (every test eventually passed across repeat runs, no build clean). Nothing modified/pushed.

## jqs1 scenario_health.by_source @ 897fd0c — PASS (Buffon)
- tests 19/19. Independent recompute: both 114 (clean 91/79.8%, green 40/35.1%), nightly_only 40 (4/10.0%, 3/7.5%), saas_only 3 (2/66.7%, 1/33.3%) — exact; sums 157/97/44 == overall. Membership by all rows vs by SUCCESS/FAILURE rows gives identical sets (no scenario has only IGNORED rows from a source). Observation: nightly_only 40 = Claw 35 + Flight Sensors 5 (Claw is almost entirely nightly-only => its low health is a nightly-run story). Nothing modified/pushed.

## jqs1 drill-down scenario fields @ 756da95 — PASS (Buffon)
- tests 19/19. All 45 by_software items: 81 breakdown cells + 92 by_lab cells — run_scenarios and clean_run_pct recomputed independently (scenario -> its cell; clean = >=1 build 0 FAILURE & >=1 SUCCESS; by_lab = that lab's builds only): 0 mismatches. Per item sum(breakdown.run_scenarios) == item scenario_health.run_scenarios for all 45; lab run_scenarios <= cell. No scenario spans >1 (subsystem,facet) cell (0/157) so cell binning is unambiguous. Example 9bfcc81bed FS/FMET: 39 scenarios, 79.5% clean; CRITL 53.8% vs SCITL2 93.5% (31 scen). Nothing modified/pushed.

## jqs1 last_night scenario fields @ 8c7ca57 — PASS (Buffon)
- tests 19/19. Window unchanged (15:00Z..15:00Z). Recomputed run/clean/failed scenarios + clean_pct for all 12 groups (totals, 3 subsystems... incl facets, 2 labs, 2 sources) from builds.ts-window SUCCESS/FAILURE rows: exact. Totals 72 run / 35 clean / 37 failed / 48.6%; CRITL 68/34/34/50.0; saas 11/4/7/36.4; FS-FMET 21/9/12/42.9. clean+failed==run; no NULL-scenario rows in window. Not additive across labs/sources (lab sum 80, source sum 79 vs 72) because scenarios run in both (8 in both labs) — by design, but dashboard shouldn't sum them. Minor: last_night.note doesn't yet describe the scenario fields. Nothing modified/pushed.

## jqs1 last_night subsystem x lab @ cc1aa0a — PASS (Buffon)
- tests 19/19. by_subsystem[].by_lab {run_scenarios,clean_scenarios,clean_pct} recomputed for all 6 (subsystem,lab) groups from builds.ts window [15:00Z,15:00Z), S/F rows: exact, no missing/extra labs (only labs that ran). FS: CRITL 20/9/45.0, SCITL2 4/1/25.0; PI: 27/10/37.0, 1/0/0.0; PN: 21/15/71.4, 7/3/42.9. lab<=subsystem, clean<=run; per-lab column sums == by_lab run (CRITL 68). Labs not additive within a subsystem (scenarios in both labs). Nothing modified/pushed.

## 2026-10-19 jqs1 classification + feature-clean (4cac123) — Buffon  -> PARTIAL (code PASS, deployed tests.json FAIL)
READ-ONLY (store copied to scratchpad; no code/webroot touched).
- Unit tests s4sysv_store_tests.py: 32/32 OK.
- (1) PASS: old cc1aa0a rollup() vs new rollup() on the same store copy/same now, with every 'feature' key + by_release stripped: identical except two prose `note` strings (scenario_health.note, last_night.note, text appended only). On-disk webroot/s4sysv-rollup.json == fresh recompute (only updated/as_of stamps differ). 374 feature blocks, 0 in old.
- (2) PASS on committed code, FAIL on the deployed file: fresh tests_step() -> flipped==9 (list == rollup scenario_health.overall.feature.flipped_scenarios: 7062,7508,8674,12414,12415,12416,12418,12419,12553). On-disk webroot/s4sysv-tests.json (generated 21:44:15, AFTER the 21:43:54 commit) is the OLD/prototype schema: classes lack 'excluded', no n_excluded, 6057 test cls differ, and raw_clean==0&feat_clean>0 gives 60, not 9. Something overwrote it post-commit (prototype/old code); re-running `s4sysv-metrics.py tests` fixes it.
- (3) PASS: independent feature recompute from results + test_classes (feature build = no critical/review FAILURE & >=1 critical/review SUCCESS): run 157, fully_green 87, clean_run 105, flaky 95, never 52, flipped 9 - all equal rollup. 0 rows lacked a class. 7 scenarios have no critical/review rows at all.
- (4) PASS: last_night feature {clean,failed,clean_pct} recomputed for [2026-10-18T15:00Z,2026-10-19T15:00Z): 18/18 groups (totals, by_subsystem, by_subsystem[].by_lab x6, by_subsystem_facet, by_lab, by_source). run_scenarios unchanged; totals feature 36/36/50.0 vs raw 35/37/48.6.
- (5) PASS on fresh output (schema = prototype + n_excluded; n_critical+n_scaffolding+n_review+n_excluded == len(tests) for all 157). FAIL on deployed file (no n_excluded; see 2).
- (6) PASS: pipeline.sh bash -n ok; tests/runtotals steps use /usr/bin/python3 (3.12.3), tests_step runs under it. runtotals total_all 2426 == COUNT(builds); per-lab runs_all/30d/nightly/saas recomputed exact (cut = generated-30d UTC).

## 2026-10-20 nx4t v2 (6d7c4d5) — Buffon -> PASS
READ-ONLY (ingest check run on a scratchpad copy of analytics/, so the live backfill DB was untouched; TeamCity GETs only).
- (1) nx4t_occurrence_tests.py 6 OK; s4sysv_store_tests.py 42/42 OK (itl_venv and system python).
- (2) failure-modes.json: 121 FMs, all have the 5-key class_breakdown summing to occurrences, feature_fails=critical+review, feature_scenarios present; class_totals/total_feature_fails equal the per-FM sums (critical 544, review 34, scaffolding 468, excluded 302, unclassified 204; feature fails 578); catalogue_labs=[critl,scitl1,scitl2]. Independent recompute of every FM's breakdown and feature_scenarios (COUNT DISTINCT scenario) from results.db: 0 mismatches.
- (3) results.db (2249 rows at check time): occ_class NULL for all 697 PASS, set for all 1552 non-PASS. Independent re-implementation of occurrence_class vs all 2249 rows: 0 mismatches (5 spot rows incl. INFRA_SETUP->excluded, scaffolding, critical).
- (4) ingest.py --labs scitl2 --limit 3 --since 2026-10-15: 3 builds, 7 rows ingested, classify step ran, no NULL occ_class on non-PASS, none on PASS.
- Note: feature_scenarios counts distinct scenario STRINGS, so iteration variants (s4sysv_<id>_iteration_N_...) count separately; distinct s4sysv ids would be lower (FM-032 13 vs 11, FM-030 86 vs 63). 18 FMs differ. Definition, not a bug; worth labelling on the dashboard.

## 2026-10-20 lab-team#s13g orphan lab-warning fix (6f655a6, fix/s13g-lab-warning-orphan) — Buffon -> PASS
No live lab / sweep action run. (1) scheduler/test_lab_warning.py 11/11 OK (only ResourceWarnings from test file handles). (2) bash -n ok on lab_warning_auto.sh, lab_warning_local.sh, stop_automation_build.sh. (3) stop_automation_build.sh: trap EXIT set AFTER arg parsing => unknown arg exits 2 with no sweep; --dry-run returns early in sweep_warnings; docker-missing, no-container, stopped-ok paths sweep; docker-unreachable and still-running-after-kill set BUILD_ALIVE=1 => no sweep. (4) lab_warning_window.py: follow_state maps only inactive/failed -> inactive; active/activating/deactivating/reloading -> active; error/empty/other -> None; watch_loop needs 2 consecutive inactive, any other result resets; only kind auto gets FOLLOW_CMD (local systemctl, or sshpass ssh from maint PC; none if creds/sshpass missing).
Minor notes: (a) EXIT trap also fires on SIGTERM mid-run (e.g. systemd TimeoutStop during docker stop) with BUILD_ALIVE=0 -> sweep while container may still run; narrow. (b) sweep kills every kind of warning, not just auto, so a GUI Disable by day would also kill an unrelated overnight/other-kind popup. (c) lab_warning_auto.sh usage text still says start|stop. (d) sshpass password is passed via SSHPASS env of the window process (not argv) - ok.

## 2026-10-20 lab-team#3cvw phase A step 1 key flip (ebccb35, feat/3cvw-terminology-flip) — Buffon -> PASS
(1) state.s4sysv_store_tests + state.nx4t_occurrence_tests: 55 OK. (2) staging vs flip(live) via KEY_MAP: catalogue/releases identical; tests.json differs only by `generated`; coverage/runtotals only freshness/notes; failure-modes keys/paths identical (values differ = fresher data); rollup: re-ran new rollup() on a store copy with a live releases seed -> key-path sets identical to flip(live) (1351 = 1351). Legacy audit on staging: no scenario_health/scenario_level/scenario_clean/run_scenarios/clean_scenarios/authored_scenarios/feature_scenarios/builds_without_s4sysv_tests/test_name keys remain; new names present. (3) live webroot/*.json mtimes all pre-date the staging run (latest live rollup 09:33 vs staging 13:14); diff has no POST/PUT/DELETE; ingest untouched.
Notes: (a) staging rollup has by_release count 0 because the staging dir had no s4sysv-releases.json when rollup ran (RELEASES_JSON is read via OUT_DIR); seeding it gives the 12 items - run releases step before rollup when staging, or seed the dir. (b) failure-modes first_example.test_id ('run_001', a pytest run index) is published as `scenario_id` and `scenario` as `test`: follows the swap map but confirm intended since run_001 is neither feature id nor Gherkin scenario id. (c) rollup columns header strings flipped too ('test_id|variant_key','scenario_name').

## 2026-10-20 lab-team#3cvw FM first_example delta (b130d81) — Buffon -> PASS
55/55 tests OK. Staging failure-modes.json (regen 13:17): all 143 first_example = {run_date, build_number, run_id, test, build_url}; no test_id/scenario_id/scenario anywhere in the file; run_id == live test_id and test == live scenario for all 77 same-build examples; top-level/per-FM key sets otherwise unchanged (feature_tests only rename). Diff b130d81 touches only export_failure_modes.py + nx4t test.

## 2026-10-20 lab-team#3cvw step 2 store+Datasette migration (4fca152, feat/3cvw-store-migration) — Buffon -> PASS
Temp copies only (sqlite backup API into scratchpad m3/); live DBs/webroot untouched. (1) 61 tests OK. (2) --dry-run: lists renames, files byte-identical after. Real run: store builds 2602 / results 186889 / test_classes->scenario_classes 14244; results.db nightly_results 3426 / failure_modes 143: row counts equal before/after; column-sum checksums (lengths, ntests, tests_total/failed, failing_tests) equal to originals; no scenario_id/test_name/ntests/test_classes/tests_total/tests_failed/tests_skipped/failing_tests in any table/view schema; v_results recreated (test_id, scenario_name, 186889 rows). 2nd run = "nothing (already migrated)", dry-run likewise. (3) S4SYSV_DB/S4SYSV_OUT_DIR rollup+tests+runtotals+coverage on migrated store vs live webroot JSON: tests/runtotals/rollup/coverage identical except generated/updated/as_of stamps, coverage `store` path string, and rollup test_health.note embedding coverage 'updated' time (live rollup predates the coverage step); catalogue/releases identical. (4) all 4 datasette-metadata queries run on migrated store, no legacy names in metadata; one_usid_breakdown(9bfcc81bed027628) Claw RBV 1446 = rollup; never_passed_scenarios(:usid='') row count compared to rollup test_level.never_passed.count (see report).

## 2026-10-20 S4SYSV v5 block-out (feat/exclude-v5 @ 7e123ca) — Buffon -> PARTIAL: store JSON PASS; 2 leaks found
Temp copies only (store-copy.db copied to scratchpad v5/); live store/webroot untouched.
(1) unittest 59 OK. (2) Independent recompute from store-copy.db excluding the 72 build_tag LIKE 's4tc-v5%' builds: total_rows 182,644 (4,245 v5 rows dropped), builds 2,530, runtotals total_all 2,530 (CRITL 1478/SCITL2 659/SCITL1 393), by_build_tag count 10 (= 9 tags + '(none)'), fully_green 47, raw clean_run 97, run tests 156 (157 minus excluded_not_authored 6299) all == staged after/. v5-only scenario ids: none (157 with or without v5), so coverage run set unchanged. 0 'v5' occurrences in after/ and in my on/ tests/runtotals/coverage. (3) every FROM results/builds query in metrics/coverage/classify/releases carries KEEP/KEEP_R/KEEP_B/SCOPE.keep_builds, except store-maintenance (ingest/enrich/reattribute), the v_results view, and classify.py:293 (per-(scenario,build) ordering lookup on an already filtered pair). (4) toggle off (EXCLUDE_SOFTWARE_TAGS=()) reproduces before/ (only generated/updated stamps, 30-day rolling cut, store-path string, by_release/run_pct_of_authored ordering artefacts).
LEAK 1 (failure-modes.json): scope_nightly_results() filters nightly_results.build_id NOT IN <store excluded build_ids>, but nightly_results.build_id = TeamCity id*100+run slot (ingest.py), store build_id = TeamCity id. Real data: 0 rows match as written; 72 rows (72 v5 builds) match on build_id//100. So the FM catalogue is NOT scoped; the unit test only passes because it uses synthetic ids 1..5.
LEAK 2 (by_release): seeding the live (pre-change) s4sysv-releases.json, rollup(on) emits by_release key 's4tc-v5-b020' (1 test, 1 build: a build tagged s4tc-v4-b177 sharing USID cb0083d845b28427 with the v5 release). rollup runs before the releases step in the pipeline, so the first post-deploy rollup reads the old unfiltered releases.json. Staged runs show 0 'v5' only because by_release was empty there (no releases seed).

## 2026-10-21 readiness per-build list (feat/readiness-per-build @ a6ef90b, off exclude-v5) — Buffon -> PASS
Store copy only (/tmp/rpbtmp), live untouched. Unit suites 60 OK. Independent tier recompute (v5 builds excluded, trigger-failed builds inconclusive, critical/review rows, build_clean require_critical_pass, scope = overall minus excluded_not_authored) for ALL 45 by_software items: tiers equal item-by-item, len(tests)==run_tests, ready/failing/never counts == verified_ready/verified_failing/never_verified, ids sorted numerically; every id resolves in s4sysv-tests.json (157). 'sub' histogram per item == breakdown subsystem sums. Lists exist only under by_software (45 paths; base 0); by_build_tag/by_release/overall none. new minus lists vs base: see report. +44KB (1.21MB total).

## 2026-10-21 software x speed/lab (feat/software-speed-lab @ e07369f) — Buffon -> PASS
Store copy only. 61 tests OK. Independent recompute (v5 builds excluded) for e0d3a235d1 (latest v3-b289, CRITL), b3f4db06ba (latest v4-b177, SCITL1), 9bfcc81bed (mixed: 3 tags, CRITL+SCITL2): every by_speed bucket (incl. N/A, mixed (multi)) run_tests/clean_run/fully_green/clean_run_pct + readiness ready/failing/never exact; runs_by_lab runs_30d (all non-v5 builds of the usid with ts >= as_of-30d, incl. builds w/o S/F rows: 1/0/14) and run_tests per lab exact. by_build_tag/by_release/by_maestro_tag identical to base; no v5 tag in by_build_tag/by_software/by_maestro_tag. v5 label: cb0083d845b28427 = 5 v5-tagged builds + 1 s4tc-v4-b177 build; with the CURRENT live releases.json (no v5 mappings) by_release has no v5 key.

## last_night run counts (feat/lastnight-run-counts @ 30551d1) — PASS (Buffon, 2026-10-21)
- state.s4sysv_store_tests + s4sysv_scope_tests: 55 OK.
- Invariant on output: critical_runs 96 = sum(by_subsystem) = sum(by_lab); critical_clean_runs 60 likewise; each subsystem == sum(its by_lab); clean<=runs everywhere.
- Independent recompute from store copy (v5 excluded, trigger-failed builds dropped, CLS.build_clean on critical/review rows, subsystem = best (rank,rows) cell): totals, every subsystem, every subsystem x lab, every lab exact (0 diffs, 96 runs). Caveat: 0 trigger-failed builds that night, so that exclusion is covered by unit tests only.
- Master-built rollup (a4b6660) on same copy: everything outside last_night identical except build_health.as_of timestamp; last_night minus the two new fields and the note text == master (distinct-test fields unchanged).

## last_night test_clean_runs (feat/lastnight-testclean-runs @ d396f6f) — PASS (Buffon, 2026-10-21)
- state.s4sysv_store_tests + nx4t_occurrence_tests + s4sysv_scope_tests: 62 OK.
- Sums exact labs->subsystem->totals for critical_runs 47 / critical_clean_runs 21 / test_clean_runs 19 (supplied output and my rebuild); test_clean <= critical_clean <= critical_runs at all 13 grains (19 < 21, non-vacuous).
- Independent recompute (v5 excl., trigger-failed dropped, zero FAILURE over ALL run rows): 0 diffs at every grain on both supplied and rebuilt. 0 trigger-failed builds that night (unit-test coverage only).
- Master (337ee1a) rebuild same copy: outside last_night only build_health.as_of differs; last_night minus test_clean_runs (+note) == master, so critical_* unchanged.

## tests.json variants (feat/test-variants @ aa6e2da) — PASS (Buffon, 2026-10-21)
- state.s4sysv_store_tests + nx4t_occurrence_tests + s4sysv_scope_tests: 63 OK.
- All 157 tests: sum(builds)==builds, sum(clean)==critical_clean, sum(test_clean)==test_clean, Ready IFF some variant clean>0, tier rule, clean<=conclusive<=builds: 0 violations.
- Independent recompute from store copy (v5 excl. by build_tag; per-build flags anyFail/critFail/critPass/trigger; one variant per build = label with most file-bound rows, unbound multi-script label = sorted candidates joined; speed = modal): 0 diffs on variant set, multi, builds, conclusive, clean, test_clean, speed.
- Pre-existing fields identical to base/ in all 157 tests; same ids and top-level keys.
- variant_masked = 20 (8214 masked: 60kt Ready 8/6/1/1, 0kt Failing 6/3/0/0, 120kt Failing 9/6/0/0). Alternatives: 50 if multi entries counted (30 extra are multi-only non-Ready), 17 if Failing only; none gives 22.

## tests.json variants[].by_lab + adrian importer (feat/test-variants @ 927524f) — PASS (Buffon, 2026-10-21)
- state.s4sysv_store_tests + nx4t + scope + adrian_import_tests: 65 OK.
- by_lab: sum over labs of builds/conclusive/clean == variant totals, tier rule, clean<=conclusive<=builds: 0 violations. Independent recompute (builds.lab, v5 excl.) of by_lab for ALL 437 variants / 157 tests: 0 diffs (incl. 8651, 2904, 8214). results.lab == builds.lab on every build, 1 lab per build. 240 variants span >1 lab, 97 with differing tiers across labs. Pre-existing fields identical to base/; variant_masked still 20.
- adrian: report minus by_lab IDENTICAL to live webroot/adrian-report.json; headline reported_pass_pct_fixed=93 / eff_pass_pct=93 unchanged. First tabs re-parsed independently (header-name mapping; SCITL2 Toyota?/TC Link shift): CRITL 64 tests/93 pass/17 handling/10 fail/3 review/7 setup/2 note/67 other-lab cells; SCITL2 81/160/21/26/0/7/0/6: counts, pcts, every tests_detail iteration cell and verdict match; CRITL matches_headline_cells True.
- Note: by_lab CRITL eff 89% vs headline 93% is a different basis (by_lab excludes the 67 other-lab cells; headline is Adrian-reconciled) - label it so on the dashboard. Category rules (e.g. 'Handling limits failure' counted as handling) are the existing patch_categorize rules, reused, not independently re-derived.

## tests.json variants cells{lab:{v3|v4}} + excluded (feat/test-variants @ 78e2f5d) — PASS, 1 semantic flag (Buffon, 2026-10-21)
- 65 tests OK (store/nx4t/scope/adrian suites).
- 157 tests / 437 variants: sum over labs == overall per version, overall + excluded == variant totals, sum(variant builds/clean/test_clean) == id builds/critical_clean/test_clean: 0 violations. Independent recompute (builds.lab, build_tag s4tc-v3|v4 else excluded, v5 out): 0 diffs on cells, overall, excluded, multi, totals.
- Ready iff some cell clean>0: holds for 156; only 8213 differs (clean only in excluded, tc-buildid-*). 8214 60kt: v3 CRITL 3/2/1 Ready; v4 SCITL1 4/3/0 Failing; 1 excluded build.
- Existing fields identical to a master (67fbf49) tests build on the same copy (157/157). adrian: report minus by_lab identical to live, 93/93 unchanged, by_lab CRITL/SCITL2 and every tests_detail cell re-match independent parse.
- FLAG: variant_masked=67 uses "tested" = cell has >=1 build (clean==0 included Never-ran cells with conclusive==0). With "tested" = conclusive>0 it would be 58 (9 flip, e.g. 6191, 6255, 8654). Supervisor to decide intended meaning.

## test-variants 78e2f5d — 6-item assertion set (Buffon, 2026-10-21): 5 PASS, item 4 PASS on content / FAIL on literal bytes
- Item 4: adrian-report minus by_lab parses equal to live (same key order, 93/93), but importer writes indent=1; live file is indent=0 (patch_categorize.py) -> not byte-identical (49,387 vs 39,175 B). Re-serialised with indent=0 it IS byte-identical. Fix = json.dump(..., indent=0) in adrian_import.py (otherwise every deploy rewrites the whole file's formatting).
- Item 5: 67 flagged; all id-Ready; each has a non-multi cell with builds>0 and clean==0; 0 id-Ready tests with such a cell left unflagged; 0 non-Ready flagged. 8213 (Ready only via excluded builds) is flagged masked.
- Item 6: 8213 = 13 builds, 2 tc-buildid-*, 1 NULL tag (excluded), v5 build out of scope; no mis-bucketing; its real v3/v4 cells have clean 0.

## last_night.newly_clean_variants (feat/test-variants @ c2cdf9f) — PASS (Buffon, 2026-10-21)
- 65 tests OK. Store copy = fresh read-only backup of live store (dev's /tmp/tvtmp was gone); window 10-20 08:00 -> 10-21 08:00 PT.
- feature 14 / raw 13 entries (== dev's counts); independent recompute (v5 excl., variant = most file-bound rows, lab = builds.lab, feature = trigger ok + build_clean, raw = no FAILURE + >=1 pass, first-ever ts in [u0,u1)) gives identical sets; every entry has 0 clean builds before window.start and >=1 inside.
- id-level newly_clean (8214 / 8214) unchanged and each id has an entry; 8214 vnc_1_60_knots CRITL present. last_night minus the new key == master-built (c2cdf9f^) last_night; outside last_night only build_health.as_of differs.
- Note: 10 of 11 ids with entries are not in id-level newly_clean (first-ever flip of a variant/lab on an id already clean elsewhere) - by design.

## adrian headline rebuild (feat/adrian-headline @ cc8c06b) — PASS (Buffon, 2026-10-22)
- 67 tests OK. Temp S4SYSV_OUT_DIR only; live adrian-report.json md5 unchanged (85982ca3...).
- (1) headline -> import chain: 81 tests / 209 cells / 199 runs, buckets 167/24/8/0/8/2, raw 84 / eff 96; my independent parse of the CRITL first tab (s4tc-v3-b289) identical; all 209 cells match incl. category+cls+lab; verdicts 48/19/7; drill-down keys intact.
- (2) Adrian table (rows 114-117, data_only) 166/23/7 total 196 -> reported_iterations 196, pct 85, fixed 96: match. reported_tests 69 = tests with >=1 pass/handling cell (definition, not in sheet).
- (3) ifc5_scoped/_ids == live; by_lab SCITL2 == live; CRITL matches_headline_cells True (CRITL by_lab now 70 tests/135 runs/94%).
- (4) --src .bak reproduces live: equal as JSON except generated. NOT byte-identical: summary key order differs (verdict_*/reported_tests placed after reported_pass_pct_fixed vs live) - cosmetic.
- (5) bad src rc=1 (raw FileNotFoundError traceback), table header missing rc=1, resaved sheet w/o cached values rc=1 with clear message; out file untouched each time.
- (6) bash -n OK; headline+import lines 21-22: after releases (17), before datasette pkill (24).
- Note: dashboard prose still hardcodes 93%/87%/89% (dev flagged) - hero will read 96.

## sim_update MDC-first (lab-automation fix/sim-daemon-mdc-first-switch @ 156d615) — offline PASS with 3 parser/deploy flags; LIVE manifest step NOT run (Buffon, 2026-10-22)
- test_sim_update_mdc_first 8/8 OK. Mocked probes: all MDC ssh (launcher stop, checkout -t TAG -a -s) precede every host action; MDC_2 failure -> SimUpdateError naming MDC_2, host actions = []; empty manifest -> host-only path, "No active multihost MDCs"; unreadable manifest -> sim_update_main prints [FAIL] line, exit 2; tag shell-quoted; BatchMode key auth, sshpass only with MDC_SSH_PASS.
- FLAGS (manifest layout unverified): mdc_members_from_manifest (a) unnamed entries under one key collide ({"hosts":[{ip1},{ip2}]} -> only MDC at ip2; ["ip1","ip2"] -> one); (b) a top-level dict with its own "host":"<ip>" swallows nested members; (c) host/hostname values with port or DNS name -> [] -> silently single-host (version skew crash); (d) coordinator listed among hosts is ssh'd as an "MDC". Also remote call imports sim_update_main: sim PC's lab-automation checkout must already have this commit.
- Live step not run: needs Supervisor go + read of real /var/lib/sim-daemon/remote_host_manifest.json first.

## sim_update MDC-first 156d615 — ISSUES (1 blocker) (Buffon, 2026-10-22)
- Unit 8/8, order/failure/quoting/exit-2 verified by mocks (see prior entry).
- BLOCKER: SIM_REMOTE_HOST_MANIFEST (software_update.py:1791) = /var/lib/sim-daemon/remote_host_manifest.json. On scitl2 sim (joby@10.1.187.64, read-only cat) that file is a stale `{}` (2 B, Oct 2025) -> parser returns [] -> "sim host only" -> MDCs NOT converged -> skew crash returns. Live manifest is /var/lib/sim-daemon/launcher_volume/remote_host_manifest.json (276 B, root:docker 660, updated 2026-10-22 21:38): {"MDC_1":{"ip":"10.1.187.67","active":true,"simulator_id":null,"host_type":"sim-host"},"MDC_2":{...10.1.187.68...}}. Parser on that real shape returns [(MDC_1,10.1.187.67),(MDC_2,10.1.187.68)]; inactive skipped.
- sim_control 2.11.1 on sim PC: SimController.checkout(self, tag, start_after_checkout=False): no auto-switch kwarg -> CLI path used. sshpass present on sim PC. `sim-daemon multi-host` has no list command.
- Not checked: sim->MDC key ssh (outside the cat-only authorization). Parser flags from earlier entry still apply.

## 2026-10-27 — feature/usid-map-hrr-enrichment @ 0b9e56d (Buffon) — PASS (2 non-blocking flags)
- Suite: ./run_unit_tests.sh 103 run, only test_software_load_gui_esc errors (no tkinter). usid_map/actdiscover_hrr/resolve tests 21/21 OK.
- Part A: characterization test passes on ORIGINAL (778f1df via git archive) and on branch; 400-case differential fuzz of resolve_missing_build_tags (orig vs branch, fake docs, seeded caches) identical outputs + cache (branch only adds an empty "tag_usid":{} key). Diff of all_labs_functions is pure deletion + import swap.
- Import rules: esc_env_support does not import usid_map; esc_load_env imports neither usid_map nor requests; usid_map lazy-imports esc_env_support.
- usid_for_tag never raised across None/int/bytes/list/newline/space tags, raising get, corrupt/unwritable cache, TC error (falls back to docs); 2 USIDs on page -> None; failures not cached; usids/docs/tags sections untouched by tag_usid writes and kept across resolve_missing_build_tags round-trip.
- enrich_usid: s4tc only, vft-bridge/None skipped, memo once per tag incl. failures, resolver exception keeps placeholder.
- Flags: (1) TC-returned USID cached verbatim without 16-hex validation; (2) a malformed section (e.g. tag_usid a list) makes load return an EMPTY cache, so the next save wipes usids/docs (pre-existing pattern); (3) discovery does serial docs fetches (10s timeout) per distinct tag when offline. Pre-existing --json empty-output bug reported by dev not re-checked.

## 2026-10-27 — usid-map-hrr-enrichment re-verify @ 9494e9e (Buffon) — PASS
- Delta vs 0b9e56d: actDiscover.emit_json_and_exit uses sys.stdout.write+flush (4 lines) + 1 test. Suite 104 run, only tkinter error. New test fails (JSONDecodeError, empty stdout) on 0b9e56d's actDiscover and passes on 9494e9e; asserts stdout is pure JSON, no table/chatter, stderr empty; non-json tests unchanged and pass. Error paths (L99, L226) use the same function so now also emit.

## 2026-10-27 — feature/joby-dir-resolver @ fbc5eed (Buffon) — PASS (2 minor flags)
- ./run_unit_tests.sh: 138 run, 1 error = test_software_load_gui_esc (EXPECTED: no tkinter), 0 real failures.
- New site tests (test_joby_paths_sites 6 + test_launcher_tool_discovery 5) FAIL on 332bb3a (11/11 red: 6 FAIL + 5 ERROR) and pass on fbc5eed.
- Shell snippets executed under temp HOME (plain / "my home" / "o'brien") through bash -c, sh -c, ssh-style `sh -c "bash -lc <shell_quote(cmd)>"`: stray-empty ~/Joby/Joby -> picks ~/Joby; both present -> double; JOBY_DIR override; bad override -> loud rc1 naming JOBY_DIR; absent -> rc1 + chained command not run; prefix leaves JOBY_DIR set; python==shell. No single quotes in snippets.
- eFuse 28V/60V by eye: candidate order preserved (jnvt double,single then blue_sky double,single); trailing slash handled by existing rstrip("/"); error dialog now includes resolver message; ~ instead of hard-coded /home/itl.service. launcher_qt: monorepo first via joby_path, plain fallbacks after. Sweep: no remaining ad-hoc Joby/Joby heuristics.
- Flags: (1) _SUBPATH_RE uses $ so "Tools/act\n" and "a//b" are accepted (inert inside double quotes, constants only; use fullmatch). (2) Python expands ~ in JOBY_DIR, the shell snippet does not (JOBY_DIR=~/x literal from env fails in shell). Not run on a lab.

## 2026-10-27 — joby-dir-resolver follow-up @ 03ef1c9 (Buffon) — PASS
- ./run_unit_tests.sh: 143 run, OK (0 errors, 0 failures, 0 skips). test_software_load_gui_esc now imports and its 6 tests run and pass (was the expected tkinter error). Script launch under itl_venv (no tkinter): prints install hint, rc=1. c98424f: fullmatch rejects "Tools/act\n" ("a//b" still accepted, harmless); JOBY_DIR-absolute note added.

## 2026-10-27 — lab-automation PR #34 (S4TC-93923 agent-stop grace) @ ce38deb (Buffon) — REVIEW: tests PASS 54/54, 3 coverage gaps, timing holds with thin margin
- Ran `python3 -m unittest scheduler/test_stop_automation_build.py unit_tests/test_lab_warning.py` on a git-archive copy: Ran 54 tests in 212.8s, OK (the run is slow: real sleeps, ~3.5 min). No ./run_unit_tests.sh run: PR touches scheduler/ + unit_tests/test_lab_warning.py only.
- Covered: clean/0-failure, step failures, missing line, pre-stop line, 137, 143, unreadable/short exit status, hung docker stop (deadline), no-progress kill + progress restarts window, agent exits/hangs/never reports/survives SIGKILL, missing jhsdb, dry-run, unknown arg rc2, docker unreachable (+sudo path), ps failing at 3 points.
- NOT covered: concurrent stops/flock (script has none), follower dying -> stall rule, multi-pid agent, jhsdb failing/hanging, systemd-timeout budget, warning-swept-on-FAILED-teardown assertion.

## 2026-10-28 — itl gate-2 tests @ feature/itl-run-itl-upgrades (Buffon)
- unit_tests/test_run_itl_gate2.py: 35 tests, OK (1 expectedFailure = known gap). ./run_unit_tests.sh: 178 run, OK (expected failures=1). 5 mutants of the fix (drop rc check, drop missing-ESC check, drop no-maint check, wrong fping field, exception->True) all fail the suite.
- Finding: veristand_battery_switch_off raises TypeError on a JSON null/number body (key in data outside the try); gate 2 does not wrap it.
- stop-hardening tests were committed as 4cbc306 on feature/S4TC-93923-stop-hardening (86 tests OK pre lock-isolation; ./run_unit_tests.sh 104 run, only tkinter error on that base).

## 2026-10-28 — itl gate-1 read-back tests @ feature/itl-run-itl-upgrades b505486 (Buffon)
- unit_tests/test_run_itl_gate1.py: 51 tests OK; with gate-2 (35): 86 OK. ./run_unit_tests.sh 229 run, OK. 8 mutants (STILL_ACTIVE on invalid, any-vs-all, send-failed auto-continue, exception->VERIFIED, combiner order, rc ignored, Ctrl-C swallowed, position range) all caught.
- Notes: combiner lets STILL_ACTIVE on either host beat VERIFIED on the other (stricter than "VERIFIED from either host"); out-of-range positions (0,5+) are ignored even if active; real EAirframePosition labels unknown, so 0-based/digit-less stays UNVERIFIED (safe, never auto-continues); gate branch is inline in main() so tested by running main() to the next statement.

## BCDM re-ping wait tests (feature/itl-run-itl-upgrades, 70f8209, not pushed) — 2026-10-28
PASS. unit_tests/test_run_itl_bcdm_reping.py: 32 tests. gate1+gate2+bcdm 118 OK; ./run_unit_tests.sh 261 run, OK (no tkinter error on this branch). 9 mutants all caught. Not covered: gate block is exec'd from main() source (not run via main()); real fping/ssh; real BCDM re-ping time.

## lab-automation PR #40 (actDiscover HRR loaded tag, 4c1c3aa) review — 2026-10-28
Suite: unit_tests 155 OK (run_unit_tests.sh), scheduler 69 OK. Tests cover claimed paths except dual-resolve priority.
FLAG: when loaded tag AND application_version both resolve to different USIDs, application_version WINS (2nd enrich_usid overrides; probe test failed: got app_version USID). Loaded-tag-unavailable fallback == old output (enrich_usid(None) is a no-op). Independent of #39 (merge-tree clean; #39 hunk is at emulator ~L297). Timeout does not hang (run returns at timeout).

## software-update USID check (feature/software-update-usid-check @ fd099bf, local, not pushed) — 2026-10-28
PASS. ./run_unit_tests.sh 170 run OK; test_usid_summary 15 OK. Probed on git-archive copies w/ fake act_sdk: 1-line all-match, grouped header+lines mismatch, no ANSI, table suppressed, exit 0/2/1 distinct (empty->1, traceback->1; argparse-bad-value exit 2 has empty stdout -> software_update treats as unavailable WARN), -e table output identical to base 03b4eec (purple counts equal), HRR zeros skipped only for HRR_* rows (real LRU zeros flagged; real differing HRR flagged), EMU majority group-scoped. Flag: unresolved HRR zeros still VOTE in majority_usid (pre-existing); >= LRU count of zero HRRs makes majority 0000 and flags every LRU. ITL gap confirmed (itl_software_update.py untouched).

## usid-check re-verify (feature/software-update-usid-check @ 6a21661, not pushed) — 2026-10-28
PASS 7/7. run_unit_tests.sh 174 OK; test_usid_summary 19 OK. Single lab-wide majority (no emulator_majority residue); zero HRR_* excluded from vote (3 zero HRR + 1 BCDM -> BCDM majority, ok); real-LRU zeros still vote/flag, nonzero HRR still votes; emus-only/zero-HRR-only -> exit 1 unavailable, usid_log not written; table: odd LRU purple, zero HRR no longer purple, emus now purple vs lab majority; JSON keys ok/majority/lru_count/emu_count/mismatches. Note: table with no majority colours nothing (was all purple).

## Operational reliability per-run subtab (feat/operational-reliability @ fde6cc9, oprel worktree, read-only) — 2026-10-28
PASS 5/5. Independent recompute from a sqlite backup copy of s4sysv-store.db: all 7 by_software items with runs match (critical_runs/clean, sub/lab splits sum to total, by_speed sum==total, no overlap in current data). v4-b177 45.7% (21/46) vs per-test 30.4% (21/69): LEGITIMATE denominator difference, not a bug (46 runs on critical/review scenarios, each scenario ran in exactly 1 build, 0 trigger-failed; the other 23 of 69 scenarios have no critical/review row = 'inconclusive' in the per-test denominator). b297 tag group = USID 126da3ed1b (b296+b297) 176/211=83.4% confirmed. esprima 0 errors (base also clean). s4sysv_runs_tests 3 OK under itl_venv; 4/5 mutants caught. Notes: rcell subsystem pick differs slightly from last_night (per-row n, no sub tie-break); null pct shows as 0%; _slice accumulation untested by unit tests.

## refactor/store-human-vocab @ 4181bdb (store human vocabulary), copy-only verify — 2026-10-29
PASS 6/6 (2 nits). Copy /tmp/buffon-vocab.db: migrate run1 renamed 6 things, rows 3179/225316/14851 before==after; run2 idempotent (schema dump identical); post-schema results.test_id+scenario_name, scenario_classes(test_id,scenario_name,scenario_class), no test_classes. Pipeline (rollup/tests/runtotals/coverage/releases) rc=0 on branch+migrated and master+unmigrated copies of same snapshot: published JSON identical (only store filename + as_of timestamp differ); run_tests 156, clean_run 101 (64.7%), critical clean 109 (69.9%), last_night critical_runs 34 / clean 11, results rows 225316 both. Leakage grep clean (survivors intentional). state suites: store 52 OK, scope 5 OK, nx4t 7 OK; all 12 state suites give identical result lines vs master (9 pre-existing failing). Datasette (copy, :2999, stopped after): 4 canned queries + v_results run. LIVE store untouched (old schema, mtime unchanged). Nits: stale docstring/comment s4sysv_classify.py:186,302 + store_tests.py:62; migrate_store_vocab backup name is per-second so a 2nd run in the same second overwrites the pre-migration backup with the migrated copy (seen in my back-to-back run).

## PR #43 (S4TC-96651 release tags same line) test-coverage review — 2026-10-30
- Suites: test_esc_load_env + test_esc_env_support 49 OK (confirmed, scratch git archive of FETCH_HEAD). Nothing changed.
- 13 mutants on scratch copies: 10 caught; survivors: rank-3 outranking shaped tags, missing .strip() in _tag_rank, case-sensitive patterns.
- Probe: whitespace tag returned untrimmed from release_tag (PLAUSIBLE); bare s4tc-v5 loses to any shaped tag; empty/whitespace tags -> None.

## feature/sim-tuning-glibc-route @ 83f4ea0 (tuning-push centralisation) — 2026-10-30
- Equivalence PASS: own recording-fake harness (scratchpad eq43/harness.py), old=07f1593 vs new=83f4ea0, 48 scenarios (fn+CLI main), ordered payload items, dst ip/port, sleeps, rc, stdout, stderr: 48/48 identical wire (241 sends each); 38 fully identical; 10 differ only in the 2 declared diffs (7 connect-before-reject, 3 tuning_profile error wording). Real CMessageUdpConnection.connect sends 0 datagrams (spied).
- Tests added 1308d9b (not pushed): unit_tests/test_contactor_control.py (14), test_sim_tuning_push.py (22), helper cmessage_fakes.py; 20/20 mutants caught.
- Full: ./run_unit_tests.sh 190 OK; scheduler 59 OK (1 skipped, 311s).
- Sim PC sim-scitl2 (10.1.187.64): glibc 2.35, docker 27.5.1, NO esc-glibc-fix image (inspect rc=1) -> DEPLOY BLOCKER for sim_tuning_push routing.

## feature/sim-tuning-glibc-route @ 58121bb delta re-verify — 2026-10-30
- Rename grep (esc.glibc.fix|esc_glibc_fix, excl .git): 0 hits; docker/joby_glibc_shim, IMAGE, importers, requirements-apt, tests all new name. No all_labs_functions build step exists in this tree (dc17b18 only added docker-ce to apt reqs).
- Safety net: run_itl elif output_indicates_success restored (12c06c3); new tests 588755d unit_tests/test_run_itl_sim_tuning.py (9), 4/4 mutants caught.
- ./run_unit_tests.sh 199 OK; scheduler 59 OK (1 skipped).
- Equivalence replay on 58121bb: 48/48 wire-identical to 07f1593 (241 sends).

## fix/vsc-two-set-stale-load @ 0b0a752 (Kata 3v8f) code verification — 2026-11-02
- ./run_unit_tests.sh 208 OK; scheduler 69 OK. Read-only/offline; no live run.
- Mutants 18: down->up wait/first-ping/stable/reset/fping/timeouts caught; survivors: expected-vs-vote (no discriminating test), usid_log-untouched test is vacuous (checks wrong temp dir), scoped stream filter + early break untested.
- Risks flagged: fail-safe skips ALL set-2 loads on no-drop / any dead IP / empty vsc_ips; single lost ping counts as drop (F); group_build_refs set before confirm/skip.

## 3v8f RE-REVIEW fix/vsc-two-set-stale-load @163def5 (Buffon, code-only)
- ./run_unit_tests.sh: 225 tests OK.
- Real fping 5.1 streams line-by-line over a pipe; regex matches answers + "timed out".
- CONFIRMED (scratch repro): VscChangeoverWatch timeouts use wait()-time, not event time -> if PoE+PoDL ops before wait() take >60s the queued drops are never read: false "never went unreachable" FAIL.
- CONFIRMED: empty vsc_ips -> watch returns (True, VSC_NO_IPS) -> set1/set2 USID check runs with --only-ips '' (unscoped, lab-wide).
- Borrow path ordering changed (PoE leaving-set off BEFORE PoDL; old: PoDL first, PoE untouched on unsafe push).

## dbxwriter feat/databricks-s4sysv-writer @20fef0b (Buffon, dry-run/offline)
- PASS 17/17 under itl_venv + python3; counts 3834/267911/16411 (dry-run == independent SQL); DDL types exact; zero network + token never printed; no cron wiring.
- FAIL (escaping): NUL followed by 2 octal digits ('\0'+'12' -> Spark reads \012 = newline). Fix: emit \u0000 for NUL. No real NUL in store today. No injection breakout found.
- GAP: builds is append-dedup on build_id -> later enrichment (build_tag/usid/meta_at; 422 builds NULL now) never propagates.
- Scripts: scratchpad dbx_attack.py dbx_idem.py dbx_net.py

## dbxwriter RE-VERIFY @fbdf9c8 (Buffon)
- PASS all 7: 23/23 both pythons; NUL fix (19 cases + 54,810 pair sweep + 200k fuzz, 2 octal-aware decoders, 0 failures; only escapes emitted: \\ \' \n \r \t \uXXXX); builds full reload propagates enrichment w/o dup; empty-source guard aborts pre-DDL incl dry-run; resync-build/-all work, normal run keeps documented limitation; counts 3834/267911/16411; no network; token never printed incl HTTP-error path.
- Nits: guard exits via traceback rc1; --resync-build nonexistent id silent no-op; HTTP error body not token-redacted (server echo only); dry-run resync summary says 0 partial.

## lab_power_poll feature/lab-power-poll @ec449c9 (Buffon, offline)
- pytest: 22 new + full unit_tests 306 passed. Read-only: only GET to VeriStand on all paths (20 scenarios), parity sweep 20k vs lab-power.py 0 diffs, params typed, DDL exact, rc1 on DBX failure, no token leak.
- Findings: (1) tz-offset vs_ts ('-08:00') gets 'Z' appended without conversion (8h wrong); naive vs_ts stored as session tz. (2) --fixture --execute writes a fixture row to Databricks (help says dry-run only). (3) fetch_veristand binds requests.get at def time so test patches of lpp.requests.get are vacuous on --poll path. (4) parse-fail/garbage state='unknown' vs lab-power 'unreachable'.

## s4sysv_build_verdicts feat/s4sysv-build-verdicts @ea9a707 (Buffon, read-only, frozen store copy)
- PASS refactor: run_verdicts() extraction -> last_night/build_health identical to merge-base aaa6cdc at 14 `now`s; FULL rollup() identical (1.76MB); saved webroot rollup 57/45/40 + 475/60.2 agrees.
- PASS reconcile: writer == dashboard == my independent raw-SQL recompute (57/45/40; 475 60.2%; 444 23.2% at now=11:26 PT; build_health is rolling-7d so numbers move with now: 445/23.1 at 11:07).
- PASS edges: 0 builds >1 test_id, 0 v5 leaks, NULL test_id rows == 35 setup aborts (independent SQL 35), trigger_fail 11.
- Tests 88 (4+28+5+51) OK both pythons.
- Notes: 717/752 setup_abort rows carry a test_id (scaffold/excluded-only runs, not zero-row builds); compute_rows mislabels window if `now` not UTC; --sample 0 prints all rows; reconcile partly circular (shared run_verdicts) - refactor-identity check is the real guard.

## feat/tool-crash-sig11 @3d468de (Buffon; scratch DB copy + read-only TeamCity GETs)
- PASS tests: tool_crash 6 + nx4t_occurrence 7 + s4sysv_store 51 + scope 5 = 69 (pytest + unittest, both pythons).
- PASS detection on REAL logs: 13 builds / 14 runs detected, all 8 scenarios (2893,6256,6272,6278,6283,8650,8657,8675), run->row attribution 14/14 correct, no false positives (every log signal-11 line matched). 
- PASS scratch ingest+export: one new FM-419 TOOL_CRASH (14 occ) in failure-modes.json; no other row changed category; PASS rows untouched.
- NOTE item 4: crashes were NOT in waitforready/controlmodetimeout (FM-021/031/089 unchanged 308/137/4) but in INFRA_SETUP BIT/"one or more tests failed" modes (FM-014 13->8, 024, 029, 040, 054, 071, 179 -> 0).
- RISKS: occ_class excluded->unclassified for TOOL_CRASH (occurrence_class has no TOOL_CRASH rule); expired logs (404) refetched every ingest, never cached; first live run downloads ~hundreds of FAILURE-build logs; cache has no detector version; dashboard clean/crit rule (s4sysv store) unchanged so crash runs still count as failures there.
