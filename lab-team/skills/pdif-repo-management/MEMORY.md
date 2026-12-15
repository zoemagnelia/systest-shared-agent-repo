---
name: pdif-memory
description: Living knowledge base for pdif-repo-management — memberVar ownership table, tag/partition/LRU conventions, and an append-only log of handled reconcile requests.
---

# PDIF memory

This file is meant to be edited by whoever (human or agent) uses this skill. Add rows as new
memberVars/types are encountered; append to the log for every handled request — never rewrite
history in the log, only add to it.

## MemberVar ownership by PDIF type

| PDIF type | memberVar | Owner | Notes |
|---|---|---|---|
| `VpCalibrationDataType` | `OutputPositionSensorOffset` | maintenance | Per-unit calibration offset; ITL sets and keeps this. |
| `VpCalibrationDataType` | `InputResolverFeedbackLowerLimit` | design | Governed by `design_pdif` PRs (e.g. PR #63675 / S4TC-93820). Rides along in ITL's override only because v3 overrides are all-or-nothing — see [[pdif-domain-model]]. |
| `ElectronicsVentilationControllerConfiguration` | chips/schedule/sensors/thermistors | design | ITL VSC tracks the `_SN08_{1,2,3}` entries in `Tools/act/design_pdif/vsc_s4_2p1/remote_io_evc_pdif.yaml` (203607-009 / SCRN 3, 60V 3-Fan Potted). Do NOT use the `SCRN3_{1,2,3}` entries (right chips, but gain 160 / offset -3000 → clamps). Per-position temp-sensor names: VSC1 Sensor5/6, VSC2 Sensor3/4, VSC3 Sensor1/2 (+Converter/Ambient). |
| `ElectronicsVentilationControllerConfiguration` | `FanSpeedSetPointScheduleOffset` | tuned (repo) | Use the SN101 repo value **-124815.19**, NOT the design yaml **-123651.09** (which predicts ~5940 RPM at low end vs 4700 target + 500 margin → trips the fan-speed CBIT). So a compare vs design will always show this one field differing — that is correct, not drift. |

**v3 all-or-nothing consequence for the EVC `itl` override (added 2026-09-08):** the reconciled override is a *full* PDIF instance — it now pins ALL ~21 EVC memberVars, with every field equal to design **except** `FanSpeedSetPointScheduleOffset` (the only field that genuinely needs overriding). The rest are redundant copies of design, present only because v3 can't override a single memberVar. **Implication:** if a future design PR changes any other EVC field (a thermistor β, fan gain, etc.), this override will silently go STALE again and need re-reconciling — same drift class as VP-alpha4. Only the offset should truly be an override; v4 granular overrides would let the rest track design live. Re-run the confirm-drift compare after any EVC design change.

Add new rows here as they come up. If a memberVar's ownership is genuinely unclear, ask the
requester and record the answer rather than guessing — a wrong row here will silently mis-scope
future patches.

## Write access

Rashad's normal SCP'd ACT token is READ-ONLY (GET works, PUT -> 401). A separate write-authorized ACT
token is required for reconcile PUTs. It's stored on the box at **`~/.config/pdif/act_write.env`**
(chmod 600, owner-only; line `ACT_WRITE_TOKEN=...`). **`~/pdif_dryrun/put_with_token.py <pos>`**
auto-loads it (env var `ACT_WRITE_TOKEN` overrides the file if set) and does GET -> show diff -> typed
`yes` -> PUT with that token. The official `pdif_repo_client --pdif_change` can't use it (CredentialManager
prefers the SCP read token), so use put_with_token.py for writes — or, to use the official diff-PDF flow,
replace the ACT_TOKEN in the portal/SCP auth file with the write token. Note: the .env holds a plaintext
write credential; root/domain admins on this AD-joined box can read it.

## Tag / partition / LRU conventions

- Default partition for ITL work: `flight-test`.
- Default tag for ITL work: `itl` (other tags: aircraft tail numbers like `N547JX`, or a GCS
  identifier).
- LRU format: `Category.Position`, e.g. `QuadInverter.1A`.
- Build tag / git ref examples: `s4tc-v3-b160`. Load environment examples: `hw_2p1`.
- Snapshot tags (for `act snapshot -t`): e.g. `itl`, `SCITL2`. Casing can differ from the PDIF repo
  tag (act uses `SCITL2`; the repo override tag is `scitl2`) — confirm the exact repo tag per lab via
  `lab-automation/lab_configs/<lab>/software_update_config_*.yaml` (`pdif_tag`).
- These are viewer-UI *defaults*, not universal truths — always confirm the actual
  partition/tag/target_lru for the request in hand (see hard safety rules in `SKILL.md`).

## Append-only log of handled requests

Format: `<date>  <PR/ticket>  <LRU>  <PDIF type>  <memberVar>: <old> -> <new>  tag=<tag>
partition=<partition>  by: <requester>`

```
2026-09-05  PR #63675 / S4TC-93820  VP Alpha4 (all 6 QuadInverter positions)  VpCalibrationDataType
  InputResolverFeedbackLowerLimit  VERIFIED already = 158.0 on all 6 instances (pids 524f33a3,
  70709586, 1e25e193, 05417242, 3b1ed783, 441a2c20). No drift; NO write made. tag=itl
  partition=flight-test  by: rashad.ajward (confirm-drift GET only — repo already matched design).
```

```
2026-09-05  Slack (Arpan, MDC on SCITL-2, SW 3.10)  MissionDisplayAircraft  --  NO ACTION (repo).
  INVESTIGATED: SW 3.10 == build s4tc-v3-b274 (identical git commit 61eaaf3c), so no design drift.
  GET partition=flight-test tag=scitl2 returns 51 overrides but ZERO MissionDisplay/MDC instances,
  so there is no scitl2 MDC repo override to reconcile. MDC config is design/load-driven via load
  env hw_2p1_remote (build safe_rtos_e3950). "References build b274" => a LOAD/config-check matter,
  not a pdif_change. Next: config-check / re-load MDC, or compare snapshot b8bc2f7a vs 3.10 design in
  the Workbench.  by: rashad.ajward (confirm-drift only, no write).
```

```
2026-09-08/09  Slack (Arpan/Jahshan; Polarion S427-46860; S4IC-9970)  VehicleSensorComputer.1/2/3
  ElectronicsVentilationControllerConfiguration  RECONCILED  tag=itl partition=flight-test.
  Fixed wrong chips (eAds7828/eAmc6821 -> eAds7138/eMax31790) that caused EVC comms + fan-CBIT
  failures; aligned schedule/sensors/thermistors to s4tc-v3.10 SN08 design. Fan offset set to the
  SN101 tuned repo value -124815.19 (NOT design -123651.09). VSC3 was an empty/eUnknown placeholder
  (loads 'disable') -> now populated. New revisions: VSC1 67f16fdc, VSC2 23640d09, VSC3 6b998d54
  (priorIds preserved). Applied via ~/pdif_dryrun/put_with_token.py using a WRITE-authorized ACT
  token (rashad's normal SCP read token -> PUT 401). by: rashad.ajward.
  FOLLOW-UP: repo only -- VSCs must be re-loaded (act load, tag itl) to apply on hardware.
  LOAD-VERIFIED ON HARDWARE 2026-09-12: ITL's first software load after the reconcile applied it.
  ACT snapshot 26066f65-c7d7-4b87-aa7e-e13a069cbe88 (tag itl) readback confirms all 3 aircraft VSCs
  now run the reconciled EVC values (eAds7138/eMax31790, offset -124815.19, gain 407.33, speed
  4700/10800, per-position sensor names). Full loop closed: repo -> load -> live readback matches.
  Snapshots are fetchable read-only via ACT Central REST: GET {ACT_CENTRAL_URL}/snapshots/{id} with
  X-API-Key (see ~/pdif_dryrun/fetch_snapshot.py, uses the act_write.env token).
```

<!-- Append new entries below this line, oldest first. -->

```
2026-09-11  Slack (Rashad) via Xavi  SCOPE ONLY -- new "PDIF Snapshot" feature (end of every
  software load, before Results summary)  --  read-only investigation + spec written to
  ~/lab-team/state/pdif.md, no code, no `act snapshot` run.
  CONFIRMED from `act snapshot --help`/`act --help` + act_sdk source
  (~/svops/lib/python3.12/site-packages/act_sdk/act_client.py, command_handler.py):
  - `act snapshot -t TAGS [TAGS...] -d DESCRIPTION` -- `-t` is free-text, NOT a validated/enumerated
    target; act has no lab-list/allow-list. `act_client.snapshot()` talks gRPC to localhost:7000
    (the local `act start` API container) -- NO ACT_TOKEN/git-token/SSO prompt in this path (that
    cred model is pdif_repo_client/pdif_compare/pdif_viewer only, see [[pdif-auth-setup]]). Confirms
    Rashad's Slack claim: needs only a running `act start`, nothing for my write-gate rule to block.
  - It IS a write (creates an ACT Central snapshot artifact, http://go/snapshots/<id>) -> must be
    skipped under --dry.
  - Per-lab -t tag is a human convention, not derivable from LAB_NAME mechanically: confirmed
    itl1->"itl" (also matches the real snapshot 26066f65... logged above under itl partition) and
    scitl2->"SCITL2" from Rashad's own examples; scitl1/critl/mcl tags are NOT yet confirmed --
    flagged as NEED: in the spec for Xavi/Rashad before Ronaldinho merges the SNAPSHOT_TAG_BY_LAB
    map.
  - software_update.py's existing act_update() step already runs `act start` on the maint PC near
    the top of every run (dry and non-dry) -- an end-of-run snapshot step needs no new `act start`.
  - Insertion point: shared engine software_update.py, right before the `# -- Summary --` block
    (results.finalize()); itl_software_update.py imports from software_update.py so it inherits the
    step automatically -- no separate implementation needed there.
  by: rashad.ajward (investigation + spec only; implementation goes to Ronaldinho, verify to
  Buffon).

  FOLLOW-UP same day: Rashad said derive -t from config, don't guess/hand-map it. Found it: `act
  load` has its own `-t/--tags` ("Load tags used for pulling remote PDIF") -- software_update.py
  already resolves this per lab via lab_configs/<lab>/software_update_config_*.yaml's
  hardware.<group>.environments[].pdif_tag (env['pdif_tag'] -> loader.set_tags(...)). Read every
  lab's yaml (read-only): each lab has one dominant non-empty pdif_tag with exactly 1 outlier
  (shared/borrowed env) -- mode gives scitl1->scitl1, scitl2->scitl2, critl->critl, itl1->itl,
  mcl->mcl. itl1->itl matches the confirmed real snapshot above exactly. Spec updated in
  ~/lab-team/state/pdif.md to derive via a `resolve_snapshot_tag(hardware_group, lab_name)`
  function (Counter(...).most_common(1), same idiom the file already uses for
  `expected = Counter(usids).most_common(1)[0][0]`) instead of a hardcoded SNAPSHOT_TAG_BY_LAB map.

  RE-SCOPE same day: Rashad's shipped pdif_snapshot() was under-scoped -- bare `act snapshot` isn't
  enough. Full required workflow (his screenshot): activate the SVOPS VENV (~/svops -- confirmed a
  real `python3 -m venv`, `source ~/svops/bin/activate`; the `svops` word is just a bash alias in
  ~/.bashrc, not a separate command) -> cd into the SVOPS REPO (~/repos/git.na.joby.aero/SVOps,
  confirmed via `git remote -v` = git@git.na.joby.aero:Joby/SVOps.git) -> `git checkout develop &&
  git pull` -> `act start` -> `act snapshot -t <tag> -d "<desc>"`, all as ONE `bash -lc '...'`
  subshell so the parent software_update.py process (running under itl_venv) is untouched -- no
  explicit switch-back needed. Confirmed (read-only `which act` under each activated venv) that
  svops's activate puts svops's own act (~/svops/bin/act) ahead of itl_venv's on PATH -- two
  separate act_sdk installs, same version today but not guaranteed to stay in sync. Also caught a
  description-format bug in my own earlier spec: Rashad's worked examples put the *-t tag* in the
  description ("itl Snapshot...", "SCITL2 Snapshot..."), not raw LAB_NAME (itl1/scitl2) -- fixed
  description to reuse `tag` from resolve_snapshot_tag(), not lab_name. Full exact `bash -lc` string
  + reasoning in ~/lab-team/state/pdif.md §3-4.
```


```
2026-10-06  Live demo (Rashad + Zoe, ITL)  STA1 (= QuadInverter 1A + 1B) secondary-resolver LUT read -- GET gotchas learned
  1) PdifType != instance name. Name carries position (TiltSecondaryResolverCorrectionLutX1A); PdifType is the schema class
     (..._Type / *DataType). `pdif_repo_client --pdif_type` matches PdifType EXACTLY: the bare stem returns ZERO instances and
     falsely looks like "no override / design default". Leave --pdif_type BLANK (all instances for target_lru) and filter
     client-side, or pass the exact ..._Type. Build Tag / Load Environment are not GET query params.
  2) Only the TILT resolver has Secondary LUTs (TiltSecondaryResolverCorrectionLutX/Y). VP side has MOTOR resolver LUTs
     (VpMotorResolverCorrectionLutX/Y); there is no VpSecondaryResolver instance.
  3) Non-interactive GET: CredentialManager prompts Username:/Password: + tries SCP to svops-api only if username non-empty;
     EMPTY username -> falls through to env ACT_TOKEN/GIT_TOKEN. Tokens persisted at ~/.config/pdif/pdif_tokens.env (Rashad
     sources it; agents don't read it). stdout>/dev/null hides the prompt so a scripted GET looks hung. Wrapper that feeds
     empty creds: ~/.config/pdif/run_sta1_get.sh.
  by: pdif-coach (self-recorded at Rashad's request via the Supervisor).
```
