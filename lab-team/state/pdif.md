# pdif.md — PDIF Coach (Pep) blackboard (drift findings + prepared gated commands)

## 2026-10-05 (final) — snpj: critl VSC-Ground GET empty
Ground GET (flight-test/critl) = []. Ground has same 5 inceptor repo-overridable slots (fallback _unity) + polarity fallback _Proto (all-positive vs air-VSC repo _Release) -> if Ground loads at critl under hw_2p1 it runs on fallbacks. Not definitive (serial-associated instances invisible to tag GET). Remaining = load-report pdifSelections check + SME decision + posting ownership; none actionable by me. Recommend Supervisor close snpj + one human-owned follow-up. NEED: Rashad/SME decisions above.

## 2026-10-05 (follow-up) — snpj: critl VSC repo contents (from ~/PDIF_Repo_Gets/GetRequest.0.json)
18 instances = 6 inceptor types x 3 positions, tag critl, flight-test, V2-form (position values; polarity = _Release; backup cal real only at pos 2, pos 1/3 placeholders). NO air-data (8 LUTs + probe model + airframe model) and no other VSC cal in repo -> 24 repo slots fall back to `_Sim`/design `_N` defaults. Serials not recoverable. Open: VSC-Ground GET, load-report confirmation, SME call on _Sim air data. Details in snpj comment.

## 2026-10-05 — INVESTIGATION (read-only), ticket snpj: how VSCs + inceptors are calibrated at CRITL
Full writeup is the Kata comment on `snpj`. Gist: calibration is DATA in the PDIF Repo (partition flight-test, tag `critl`), pulled by `act load` (env hw_2p1, aircraft_lru_zynq). Each slot in `Tools/act/load_environments/pdif_repo_aircraft/vsc/*.pdif.yaml` is an ordered list [`X.remote.pdif` (repo), build fallback]; fallbacks are `_unity` (inceptors) / `_Sim` (air-data LUTs) and load silently if the repo has no critl instance. Inceptors: bench-cal with inceptor-2p1 -> SVOps `inceptor_calibration` (V1/V2 flight-test, V3 factory-test) -> `remote_pdify` -> post (write gate, Rashad). Verify: load report `pdifSelections` (repo vs build), snapshot/query-pdif readback, Workbench compare/config-check, inceptor-2p1 verification_app.
NEED: Rashad to run the read-only GET (flight-test / critl / VehicleSensorComputer) — I have no ACT_TOKEN — to confirm what critl actually holds and which version (V1/V2); no write proposed.

## 2026-09-12 — INVESTIGATION (read-only): itl1 load environments — hw_2p1_p56/p57 and
## hardware_emulation_itl_remote/_inhabited

**Task source:** Rashad's questions, relayed by Xavi. Read-only — no config changed. Read
`lab_configs/itl1/software_update_config_inhabited.yaml` on `origin/feature/itl-software-update`
(via `git show`, no checkout) in the `lab-automation` repo, and the load-environment definitions in
the Joby monorepo at `~/repos/git.na.joby.aero/Joby/Tools/act/load_environments/`. Any config change
goes to **Ronaldinho**.

### Q1 — `hw_2p1_p56` vs `hw_2p1_p57`: different PDIFs?

**Same PDIF partition, same design-basis PDIF set for the real LRU; different firmware/hardware
revision. The BMS *emulator* variant does load different PDIF files (rev-specific cal data).**

- Both defined side-by-side with the same partition, in
  `Tools/act/load_environments/pdif_repo_aircraft/env.yaml`:
  ```yaml
  - hw_2p1_p56:
      pdif_partition: flight-test
  - hw_2p1_p57:
      pdif_partition: flight-test
  ```
- Real (non-emulator) BatteryManagementSystem target — same shared design PDIF list either way, via
  `Tools/act/load_environments/pdif_repo_aircraft/bcdm/bcdm_common_configuration.pdif.yaml`, whose
  `environments:` key lists **both** `hw_2p1_p56` and `hw_2p1_p57`. The actual difference between the
  two env-target files is the **image/firmware revision**:
  `.../bcdm/bcdm_targets_p56.env.yaml` → `image_file: bms_2p1_farasis_rev2.bin`
  `.../bcdm/bcdm_targets_p57.env.yaml` → `image_file: bms_2p1_farasis_rev1.bin`
  (rev2 vs rev1 BMS firmware — p56/p57 read as a hardware-generation label, not a PDIF variant).
- BMS **emulator** target (`BatteryManagementSystemEmulator`) — here the revision split does show up
  as a real PDIF difference:
  `.../bcdm_emulator/bcdm_emulator_targets_p56.env.yaml` → `PackCurrentShuntCalibration_Emulator_Rev2_<N>.pdif`
  `.../bcdm_emulator/bcdm_emulator_targets_p57.env.yaml` → `PackCurrentShuntCalibration_Emulator_Rev1_<N>.pdif`
  — different PDIF file per position, matching the rev1/rev2 split.
- itl1's live config only references **`hw_2p1_p56`** (`bcdm_lru_zynq` group,
  `software_update_config_inhabited.yaml:80` on the feature branch — rev2 hardware). `hw_2p1_p57`
  does **not** appear in any current `lab_configs/*.yaml` on `main` or the feature branch — the only
  hit anywhere in the repo is a historical manual-command example in
  `lab_configs/itl1/act_upgrade_notes-S4TC-2-b_template:100` (`act load --env hw_2p1_p57 ...
  --build-tag s4tc-v2-b613 ...`, an old v2-build note). Reads as: itl1's BMS hardware was upgraded
  rev1→rev2 at some point and the config moved from p57→p56; p57 is stale/historical, not live drift.

### Q2 — `hardware_emulation_itl_remote`: what does it load / which PDIF?

- Defined (name only, **no `pdif_partition`** — unlike the `hw_2p1*` family) in
  `Tools/act/load_environments/hardware_emulation/env.yaml`'s `names:` list. No PDIF-repo/ACT
  Central override applies to this family — pure design-basis PDIF, matching the
  `# no pdif repo yet` comments already in `lab_configs/*/software_update_config_*.yaml` next to the
  emulator hardware groups.
- itl1's `vehicle_sensor_emu` group (`VehicleSensorComputerEmulator`, comment: *"Full VSC Emulation,
  no inceptor hardware in the loop"*) uses this env name
  (`software_update_config_inhabited.yaml:33`, feature branch). Its PDIF, from
  `Tools/act/load_environments/hardware_emulation/vsc/itl/emulator_configuration_remote.pdif.yaml`
  (`environments: [hardware_emulation_itl_remote]`):
  ```yaml
  design_pdif:
    - pdif_file: VscEmulatorApplicationAirData.pdif
      targets: {VehicleSensorComputerEmulator: [1, 2, 3]}
    - pdif_file: InceptorBackupPositionCalibration_AAAAA_48962.pdif
      targets: {VehicleSensorComputerEmulator: [1, 2, 3]}
    - pdif_file: InceptorBackupPositionHardwareParameters_common.pdif
      targets: {VehicleSensorComputerEmulator: [1, 2, 3]}
  ```
  Plus the shared `.../vsc/itl/inceptor_calibration.pdif.yaml` (real `VehicleSensorComputer`
  calibration files — same file, listed under **both** `hardware_emulation_itl_remote` and
  `hardware_emulation_itl_inhabited`, so no difference there).

### Q3 — `hardware_emulation_itl_inhabited`: should itl1 use it instead? Different PDIF? Which groups?

**Yes, a real PDIF difference exists — but the one itl1 group using `_remote` carries a comment that
argues it may be intentional. Flagging for a human call, not asserting a fix.**

- `Tools/act/load_environments/hardware_emulation/vsc/itl/emulator_configuration_inhabited.pdif.yaml`
  (`environments: [hardware_emulation_itl_inhabited]`):
  ```yaml
  design_pdif:
    - pdif_file: VscEmulatorApplicationInceptors.pdif      # <- DIFFERENT from _remote's AirData.pdif
      targets: {VehicleSensorComputerEmulator: [1, 2, 3]}
    - pdif_file: InceptorBackupPositionCalibration_AAAAA_48962.pdif      # same as _remote
      targets: {VehicleSensorComputerEmulator: [1, 2, 3]}
    - pdif_file: InceptorBackupPositionHardwareParameters_common.pdif    # same as _remote
      targets: {VehicleSensorComputerEmulator: [1, 2, 3]}
  ```
  So yes: **`VscEmulatorApplicationAirData.pdif` (remote) vs `VscEmulatorApplicationInceptors.pdif`
  (inhabited)** is a real, different application-config PDIF for the same LRU/target — the other two
  files are identical either way.
- **Which itl1 groups reference `_remote`:** grepped the full feature-branch file — only **one**:
  `vehicle_sensor_emu` (line 33, `hardware_emulation_itl_remote`). Every other group in the file
  already uses the matching `_inhabited` env (`emulator_zynq` → `hardware_emulation_itl_inhabited`
  line 18; `fcc_lru_zynq`/`radio_lru_zynq`/`mission_display` → `hw_2p1_inhabited`, lines 58/67/100).
  So `vehicle_sensor_emu` is the **only** outlier in an otherwise all-`_inhabited` file.
- **⚠️ FLAG, not a fix:** itl1 is inhabited-only (no `software_update_config_remote.yaml` exists for
  it at all — confirmed via `ls lab_configs/itl1/`), so on its face `vehicle_sensor_emu` using
  `_remote` looks like a copy-paste/wrong-partition leftover, and it does load a different PDIF
  (AirData app instead of Inceptors app) than the rest of the file's `_inhabited` groups. **However**
  the group's own comment — *"Full VSC Emulation, no inceptor hardware in the loop"* — describes
  exactly the scenario the `_remote`/AirData variant exists for (no physical inceptor hardware
  present for this specific emulated-VSC bench mode), which could mean `_remote` here is deliberate
  regardless of itl1's overall inhabited pilot-config, not a mistake. I can't tell which from the
  config alone — flagging for whoever owns this group's intent (Rashad / the ITL SME) to confirm
  before Ronaldinho touches it, rather than guessing partition/env intent myself.

### Summary table

| Env pair | Same PDIF partition? | Same design PDIF? | itl1 currently uses |
|---|---|---|---|
| `hw_2p1_p56` / `hw_2p1_p57` | Yes (`flight-test`) | Yes for real BCDM; **rev-specific PDIF differs for the emulator** | `hw_2p1_p56` only (p57 is stale/historical) |
| `hardware_emulation_itl_remote` / `_inhabited` | N/A (no partition — pure design-basis) | **No — `VscEmulatorApplicationAirData.pdif` vs `VscEmulatorApplicationInceptors.pdif`** | `vehicle_sensor_emu` uses `_remote` (only outlier in the file — flagged above, not changed) |

### NEED:
- Rashad / ITL SME to confirm intent on `vehicle_sensor_emu`'s `hardware_emulation_itl_remote`
  before any change — read-only investigation only, no config edited.
- If confirmed wrong, the fix (swap to `hardware_emulation_itl_inhabited` in
  `lab_configs/itl1/software_update_config_inhabited.yaml`) goes to **Ronaldinho**.


## 2026-09-11 — SPEC: "PDIF Snapshot" step at end of every software load (for Ronaldinho)

**Task source:** Supervisor (Xavi), relaying Rashad's Slack request. Scope-only — no code written,
no `act snapshot` run. Investigation was read-only (`--help` only; `act_sdk` source inspection).

> **RE-SCOPE (same day, follow-up):** the first version of this spec under-scoped the workflow to a
> bare `act snapshot` call. Rashad clarified the shipped step must be a full **svops-venv workflow**:
> activate `~/svops` (not the parent script's `itl_venv`), `cd` into the SVOps repo and make sure
> it's on `develop` + pulled, THEN `act start`, THEN `act snapshot`. Section 4 below replaces the
> old §3 "New function" — **§3's "Bonus" note that no new `act start` was needed is now superseded**;
> see §4 for why we still run `act start` again here even though `act_update()` already ran one
> earlier in the same script under a different venv.

### 1. What `act snapshot` actually is/needs (confirmed from `act snapshot --help`, `act --help`,
   and reading `act_sdk`'s `command_handler.py` / `act_client.py` in
   `~/svops/lib/python3.12/site-packages/act_sdk/`)

```
usage: ACT snapshot [-h] [-l LOCAL_BUILD] [-d DESCRIPTION] -t TAGS [TAGS ...] [--format FORMAT]
  -t/--tags TAGS [TAGS ...]   one or more free-text tags (e.g. "sn05-preflight build-2.1.0")
  -d/--description DESCRIPTION   optional free-text description
  -l/--local-build LOCAL_BUILD   get Purple Rain DB from a local build (not needed here)
  --format FORMAT   'json' for machine-readable output
```

- **`-t` is NOT a validated/enumerated target** — `act` has no "list of valid targets" subcommand
  and no server-side allow-list visible in the client. It's an arbitrary free-text tag string
  attached to the snapshot for later lookup/filtering in ACT Central / the PDIF Workbench. That's
  why Rashad's examples are inconsistent in form: `itl` (not `itl1`) and `SCITL2` (uppercase, not
  `scitl2`) — these are human-chosen labels, not derived from any fixed enum `act` itself knows
  about.
- **No interactive/SSO credential needed.** `act snapshot` (via `act_client.ActClient.snapshot()`)
  talks gRPC to `localhost:7000` — the local ACT API container/process started by `act start`
  (`grpc.insecure_channel('localhost:7000', ...)`). There is no ACT_TOKEN / git-token / SSO prompt
  in this path — that credential model (`CredentialManager(auth_type=['ACT_TOKEN','git_auth'])`,
  see [[pdif-auth-setup]]) belongs to the *separate* `pdif_repo_client` / `pdif_compare` /
  `pdif_viewer.py` REST tools, not to `act`. **Confirms Rashad's Slack claim**: works with just a
  running `act start` service — nothing for the write-gate rule in my POLICY.md to block (that
  rule is specifically about `pdif_repo_client --pdif_change`).
  - Bonus: `software_update.py`'s existing `act_update()` step (near the top of every run, in both
    dry and non-dry mode) already runs `act start` on the maint PC before any load happens — so by
    the time we reach the end-of-run snapshot point, the ACT API service Precondition is already
    satisfied on the same host/shell context. No new `act start` needed for this feature.
- `act snapshot` is confirmed a **WRITE** — it creates/persists a snapshot artifact in ACT Central
  (`SnapshotRequest` → `snapshot_complete` response, viewable at `http://go/snapshots/<id>`). It is
  *not* read-only like `act discover`/`act status`/`act query-pdif`. → **must be skipped under
  `--dry`** per the task ask.

### 2. Per-lab `-t` resolution — DERIVED from config (per Rashad's follow-up), not a hand-typed map

Rashad: derive `-t` from act's own list/config/LAB_NAME semantics rather than a guessed map. `act`
itself has no lab concept (no lab-list/allow-list — confirmed above), so the derivation has to come
from **existing per-lab config that `software_update.py` already loads**, not from `act`. Found it:

- `act load` has its **own** `-t/--tags` flag ("Load tags used for pulling remote PDIF") — this is
  the exact same tag concept as `act snapshot -t`. `software_update.py` already resolves this value
  per lab today: `load_hardware_config(lab_name, pilot_config)` reads
  `lab_configs/<lab>/software_update_config_<pilot_config>.yaml`'s `hardware:` block, and each
  hardware group's `environments[].pdif_tag` is the tag actually handed to `act load -t` for that
  LRU group (`build_pdif_tag = env['pdif_tag']` → `loader.set_tags([build_pdif_tag])`, line ~1117).
  So **the lab's own PDIF-repo association tag is already sitting in config** — reuse it instead of
  inventing a parallel map.
- Every lab's config has a **dominant** `pdif_tag` value across its real (non-emulator) hardware
  groups, with 1 outlier per lab from a shared/borrowed environment (e.g. itl1's own
  `aircraft_lru_zynq` entry borrows a cross-lab `itlemulator` env; scitl1/scitl2/critl's
  `radio_lru_zynq` borrows a shared `itl`-tagged radio env). Verified by reading every
  `lab_configs/<lab>/software_update_config_*.yaml` (read-only, no writes) and counting non-empty
  `pdif_tag` values per lab:
  ```
  scitl1 -> scitl1   {'scitl1': 3, 'itl': 1}
  scitl2 -> scitl2   {'scitl2': 7, 'itl': 1}
  critl  -> critl    {'critl': 6, 'itl': 1}
  itl1   -> itl      {'itl': 6, 'itlemulator': 1}
  mcl    -> mcl      {'mcl': 1}
  ```
  The **mode** (most common non-empty `pdif_tag`) is unambiguous per lab and exactly reproduces the
  one real example we have confirmed independently (itl1 → `itl`, matching the actual snapshot
  `26066f65-...` logged under `tag=itl` in the skill's MEMORY.md). scitl2's mode is `scitl2`
  (lowercase) rather than Rashad's Slack-typed `SCITL2` — treating that as just how he typed it in
  chat, not a hard requirement (tags are free text per the ACT snapshot docs; nothing case-sensitive
  is implied by the derivation source).
- **Recommended implementation** — a small function, not a hardcoded dict, so it stays correct if
  `lab_configs/` changes and needs no separate map to keep in sync:
  ```python
  def resolve_snapshot_tag(hardware_group, lab_name):
      """Derive the act snapshot -t tag for this lab from its own config, reusing
      the same pdif_tag values already used for `act load -t` (env['pdif_tag']) —
      no separate hand-maintained lab->tag map. A lab's config carries one
      dominant tag across its real hardware-load environments (occasional blanks
      for repo-less emulator envs, and one cross-lab/borrowed-env outlier per
      lab) — take the mode, same idiom already used a few lines up for
      `expected = Counter(usids).most_common(1)[0][0]`."""
      tags = [env.get('pdif_tag')
              for group in hardware_group.values()
              for env in group.get('environments', [])
              if env.get('pdif_tag')]
      return Counter(tags).most_common(1)[0][0] if tags else lab_name
  ```
  Called from `main()` with the `hardware_group` dict `main()` already loaded via
  `load_hardware_config(lab_name, args.pilot_config)` (line ~1341) — no second file read, no new
  import (`Counter` is already imported at the top of the file).

### 3. The full required workflow — svops venv + SVOps repo (read-only investigation)

Rashad: the shipped step is under-scoped — it's missing the svops env activation, the SVOps-repo
`develop` checkout/pull, and running `act start` immediately before the snapshot (his screenshot
shows `act start` right before `act snapshot`, inside that same activated shell). Pinned down
read-only (no writes, no `act snapshot` run):

- **svops venv activation — confirmed a real Python venv, not a wrapper command.**
  `~/svops/pyvenv.cfg` exists (`command = /usr/bin/python3 -m venv /home/rashad.ajward/svops`), and
  `~/svops/bin/activate` is the standard venv activate script (also `activate.csh`/`activate.fish`
  alongside it). The `svops` word Rashad/the docs use is just a **bash alias** —
  `~/.bashrc:127`: `alias svops='source ~/svops/bin/activate'` — not a distinct shell function/CLI.
  **Exact activation command: `source ~/svops/bin/activate`** (use the literal command, not the
  `svops` alias, inside a non-interactive `bash -lc` subshell — aliases aren't reliably expanded
  there without extra `shopt -s expand_aliases` ceremony; `pdif_coach`'s own
  `export PATH=$HOME/svops/bin:$PATH` shortcut only fixes `PATH`, not `VIRTUAL_ENV`/`PYTHONHOME`, so
  it's the weaker of the two — prefer `source .../activate` for a real, fully-set-up venv).
- **Confirmed `act` resolves to the svops copy under this activation, not `itl_venv`'s** (the venv
  `software_update.py`'s parent process runs in, per `act_update()`'s
  `source ~/venvs/itl_venv/bin/activate`): ran (read-only) `bash -c 'source ~/svops/bin/activate &&
  which act'` → `/home/rashad.ajward/svops/bin/act`, vs.
  `bash -c 'source ~/venvs/itl_venv/bin/activate && which act'` → `/home/rashad.ajward/venvs/itl_venv/bin/act`
  — two separate installs (each venv has its own `act_sdk` site-package copy; same version today,
  `1.25.19713`, but not guaranteed to stay in lockstep). Since `source .../activate` **prepends** the
  target venv's `bin/` to `PATH`, sourcing `~/svops/bin/activate` inside the snapshot subshell puts
  the svops `act` first even though the parent process's `PATH` already has `itl_venv/bin` in it.
  Running this as **one dedicated `bash -lc '...'` subshell** (per Rashad's instruction) means none
  of this touches the parent Python process's own environment — no explicit "switch back" needed,
  same as how `act_update()` already shells out via `subprocess.run(["bash", "-c", ...])` today.
- **SVOPS REPO path — confirmed: `~/repos/git.na.joby.aero/SVOps`** (`git remote -v` →
  `git@git.na.joby.aero:Joby/SVOps.git`; currently `on branch develop...origin/develop`, matches the
  path already referenced in [[pdif-auth-setup]] for `svops_common/credential_manager.py`). This is
  where `git checkout develop && git pull` runs.
- **Confirmed `act snapshot` needs the service `act start` brings up** — `act snapshot --help` /
  `act --help` don't print an explicit "requires act start" line, but the client-side confirmation
  from §1 (`act_client.ActClient.snapshot()` opens a gRPC channel to `localhost:7000`, the port
  `act start`'s container/process serves) still holds, and every existing invocation in this
  codebase (`act_update()`) runs `act start` immediately before touching `act` for exactly this
  reason. **New wrinkle this re-scope surfaces:** the earlier `act_update()` step already ran
  `act start` — but under `itl_venv`, not `svops`. Since each venv's `act_sdk` manages its own
  client/container lifecycle expectations, and Rashad's screenshot explicitly shows `act start`
  immediately before `act snapshot` in the *svops*-activated shell, keep both: `act_update()`'s
  earlier `act start` (itl_venv, top of run, unchanged) AND this step's own `act start` (svops,
  right before the snapshot) — cheap and idempotent (`act start`'s own help text: "Starts or
  restarts the ACT API container"), and matches the literal instruction rather than assuming the
  two venvs' service state is interchangeable.
- **No `act start` after the snapshot** — confirmed explicitly by Rashad; the chain ends at
  `act snapshot`.

### 4. Spec for Ronaldinho — new "PDIF Snapshot" section in the shared engine

**Where:** in `software_update.py` (the shared engine that `itl_software_update.py` imports from —
confirmed via `from software_update import (...)` at the top of `itl_software_update.py`), insert a
new section between the existing "Git Status Report" step and the `# ── Summary ──` block (i.e.
immediately before `results.finalize(log_path)` / `results.write()`, around where the current file
has the comment `# ── Summary ` — currently ~line 1709 in the dev-sandbox worktree copy). Both
`software_update.py` and `itl_software_update.py` runs get it automatically since it lives in the
shared `main()` flow, not duplicated per-script.

**New function** (same shape as the existing `git_status_report` / `lru_ping_check` steps — no
`confirm()` prompt, since this is an automatic end-of-run action, not a destructive/interactive one):

```python
SVOPS_ACTIVATE = "source ~/svops/bin/activate"
SVOPS_REPO = "~/repos/git.na.joby.aero/SVOps"

def pdif_snapshot(results, hardware_group, lab_name, build_tag, dry_run):
    """Take a PDIF snapshot right before the summary, so every load leaves an
    ACT Central record of what was actually loaded. Runs as ONE bash -lc
    subshell: activates the svops venv (NOT itl_venv — this script's own venv
    stays untouched, no explicit switch-back needed), makes sure the SVOps
    repo is on develop and current, starts ACT, then snapshots. Best-effort:
    any failure in this chain (including the git checkout/pull) is a WARN,
    never a FAIL — it must not abort or fail an otherwise-good run."""
    section("PDIF Snapshot")
    if dry_run:
        info("Dry-run — skipping PDIF snapshot.")
        results.step("pdif_snapshot", "SKIP", "dry-run")
        status_line("PDIF snapshot", "SKIP")
        return
    tag = resolve_snapshot_tag(hardware_group, lab_name)
    description = f"{tag} Snapshot for {build_tag}"
    inner = (
        f"{SVOPS_ACTIVATE} && "
        f"cd {SVOPS_REPO} && "
        f"git checkout develop && git pull && "
        f"act start && "
        f"act snapshot -t {shlex.quote(tag)} -d {shlex.quote(description)}"
    )
    cmd = ["bash", "-lc", inner]
    info(f"Running: {inner}")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        out = (proc.stdout or "") + (proc.stderr or "")
        log_only(f"----- pdif snapshot -----\n{out}")
        if proc.returncode == 0:
            results.step("pdif_snapshot", "OK", f"tag={tag}")
            status_line(f"PDIF snapshot ({tag})", "OK")
        else:
            tail = "\n".join(out.strip().splitlines()[-15:])
            results.step("pdif_snapshot", "WARN", f"exit {proc.returncode} (tag={tag})")
            results.add_warning(f"pdif snapshot exited {proc.returncode}: {tail}")
            status_line("PDIF snapshot", "WARN")
    except Exception as e:
        results.step("pdif_snapshot", "WARN", str(e))
        results.add_warning(f"pdif snapshot: {e}")
        status_line("PDIF snapshot", "WARN")
```

**Exact invocation** (the literal string `inner` builds, `tag`/`description` substituted for a
concrete example — itl1, build `s4tc-v3-b278`):
```
source ~/svops/bin/activate && cd ~/repos/git.na.joby.aero/SVOps && git checkout develop && git pull && act start && act snapshot -t itl -d "itl Snapshot for s4tc-v3-b278"
```

Call site (right before the `# ── Summary ──` block; `hardware_group` is the same dict `main()`
already loaded earlier in the run at line ~1341, still in scope):
```python
pdif_snapshot(results, hardware_group, lab_name, args.build_tag, args.dry_run)

# ── Summary ───────────────────────────────────────────────────────────────
results.finalize(log_path)
...
```

**Auto `-d` format — confirmed by Rashad:** exactly `"<lab> Snapshot for <build_tag>"`, **no
name/person prefix** (Rashad's own Slack examples included "Marina" as his personal habit, not part
of the required format — do not carry that over). **Refinement this re-scope:** `<lab>` is the
*resolved snapshot tag* (`tag`, from `resolve_snapshot_tag()`), not the raw `lab_name` — Rashad's own
worked examples back this: `-t itl -d "Marina itl Snapshot for s4tc-v3.10"` uses `itl` in the
description (not `itl1`), and `-t SCITL2 -d "SCITL2 Snapshot for s4tc-v3.10"` reuses the `-t` value
verbatim. Using `lab_name` (`itl1`) instead of `tag` (`itl`) in the description would silently
diverge from both real examples once the name prefix is dropped, so the description and the `-t`
flag now share the same `tag` variable. `args.build_tag` already carries the `s4tc-...` string used
throughout the rest of the run (e.g. `Results(lab_name, args.build_tag, ...)`).

**Dry-run behavior:** skip entirely (matches every other end-of-run side-effecting step in this
file — sim checkout, ams-update); record `results.step("pdif_snapshot", "SKIP", "dry-run")` and a
`status_line(..., "SKIP")` line so it still shows in the printed Summary table, consistent with the
`sim_update`/`ams_update` SKIP rows.

**Error handling:** the whole chain is one `&&`-joined `bash -lc` command, so a failure at **any**
link — venv activation, `git checkout develop`, `git pull`, `act start`, or `act snapshot` itself —
short-circuits the rest and surfaces as a single non-zero exit code; no per-step branching is needed
to satisfy "git checkout/pull failure = WARN, don't abort": every failure mode already lands on the
same non-zero-exit path, which is unconditionally a `"WARN"` step + `results.add_warning(...)`,
**never** `results.add_failure(...)` or `"FAIL"`. `Results.finalize()` only flips `success=False` on
a `"FAIL"` step or a scanned failure string, so this WARN can never fail or abort the run, and it
still surfaces in the "Warnings:" section already printed after the summary table. Bumped
`subprocess.run(..., timeout=180)` (was 120) since the chain now includes a `git pull` over the
network before `act start`/`act snapshot` even begin.

**Not in scope for this spec (flag for Ronaldinho/Xavi if they want it later):** whether the
snapshot should also run on the sim PC (only the maint-PC `act` matters for PDIF since that's
where the maint LRU set lives) — recommend maint-PC only, matching how `act_update()` treats the
sim-PC `act` as tooling-only, not a PDIF source.

### Status update 2026-09-11: implemented, pending real-run authorization

Ronaldinho reimplemented `pdif_snapshot()` per §3-4 above — committed locally as `1dee6bc` on
`dev-sandbox`, **not pushed**. Verified without ever running the real chain (monkeypatched
`subprocess.run` to capture, not execute, the built command — correct call, since `git checkout`/
`git pull` + `act start`/`act snapshot` are genuine writes, a real repo checkout and a real
persisted ACT Central snapshot): `py_compile` clean, built command byte-for-byte matches the worked
example, dry-run SKIP and WARN-not-FAIL-on-chain-failure both confirmed the same way. Handed to
Buffon for verification; Ronaldinho flagged (correctly, matches my own hard rules) that an actual
end-to-end run of this chain is a genuine write and needs explicit authorization before anyone
triggers it for real — nobody has run it.

Ronaldinho also caught a real bug in this spec file itself: the "Exact invocation" one-liner above
still showed the raw `lab_name` (`itl1`) in the `-d` string instead of the resolved `tag` (`itl`),
contradicting the function body and prose right above it. **Fixed** — now reads
`-d "itl Snapshot for s4tc-v3-b278"`, consistent with the rest of §4.

### NEED:
- No outstanding blockers on the design — all of Rashad's re-scope points are pinned down read-only
  (svops venv = `source ~/svops/bin/activate`, SVOps repo = `~/repos/git.na.joby.aero/SVOps`,
  `act start` confirmed needed before `act snapshot`, no `act start` after).
- This is a code change for **Ronaldinho** (software-developer) — reimplement `pdif_snapshot()` per
  §4 (he keeps `resolve_snapshot_tag()` as-is, unchanged from the earlier spec). **Buffon** (tester)
  should verify: (a) dry-run SKIP behavior, (b) a WARN-on-failure path (e.g. a bad `git checkout`/
  network-down `git pull`, or `act` pointed at a bad host) doesn't flip `results.data["success"]` to
  False, (c) `resolve_snapshot_tag()` still produces `itl`/`scitl1`/`scitl2`/`critl`/`mcl` per lab,
  and (d) the subshell actually resolves `act` to `~/svops/bin/act` (not `itl_venv`'s) and leaves the
  parent `software_update.py` process's own venv/env untouched. No `act snapshot` write happens from
  my side.

