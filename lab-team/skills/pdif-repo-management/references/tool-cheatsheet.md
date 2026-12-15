---
name: pdif-tool-cheatsheet
description: Every verified pdif_repo_client / pdif_compare / pdif_viewer.py operation and flag, cross-checked against source. Do not invent flags beyond what's listed here — re-read the source if something's missing.
---

# Tool cheatsheet

All commands below are console scripts from `pdif-tools`
(`~/repos/git.na.joby.aero/SVOps/pdif_tools/pyproject.toml`): `pdif_repo_client`, `pdif_compare`.
The GUI is `pdif_viewer.py`
(`~/repos/git.na.joby.aero/Integration-Test-Lab/itl-tools/itl-pdif-tools/`). All three require
`ACT_TOKEN` + a git token — see [[pdif-auth-setup]].

## ⚠️ The single most important gotcha

For **both** `--pdif_change --local_file_path <file>` and
`--pdif_change --merge_yaml <patch> ...`, the actual write (`update_lru_pdif_from_file`) binds and
groups PUTs **by the top-level tag key inside the YAML file** — not by `--association_tag`.

`--association_tag` (in the `--merge_yaml` flow) is used **only** to GET the current repo state to
merge your patch on top of. If your patch YAML's top-level key doesn't match the tag you actually
want to write to, `pdif_change` will still run — just scoped to whatever tag is in the file. Always
make the patch YAML's top-level key equal the `--association_tag` you pass on the command line.

## `pdif_repo_client` — full operation list

Source: `pdif_tools/pdif_repo_client.py`, `_build_arg_parser()` / `main()`.

### PDIF change — merge from repo + local YAML (the safe reconcile path)

```
pdif_repo_client --pdif_change --merge_yaml <patch.yaml> \
    --pdif_partition <partition> --association_tag <tag> --target_lru <LRU> \
    [--pdif_type <type>]
```
- Requires `--pdif_partition`, `--association_tag`, `--target_lru` (validated; exits 1 if any
  missing).
- `--pdif_type` optionally narrows the GET used to build the merge base.
- Behavior (`pdif_change_merge_repo_yaml`): GETs repo instances for
  partition/tag/target_lru(/type), writes
  `~/PDIF_Repo_Gets/GetRequest.<patch_stem>.json`, merges the patch YAML on top (patch wins on key
  conflicts — see [[pdif-domain-model]] for the YAML shape), writes
  `~/PDIF_Repo_Gets/<patch_stem>.merged.yaml`, then runs the same interactive change flow as below.
- If the GET returns nothing, prints a warning to stderr and proceeds with only the patch's own
  values (no repo values to fill in) — a sign your partition/tag/target_lru don't match anything.

### PDIF change — plain local file (no repo merge)

```
pdif_repo_client --pdif_change --local_file_path <path> --pdif_partition <partition>
```
- `.yaml`: parsed via `LruPdifLoad.from_local_input_yaml` (same tag-keyed/`targets` shape as
  above), grouped by tag found in the file, binds each proposed PDIF to an existing repo instance
  by `pdifType` + memberVar-key-subset match (`bind_pdif_change_to_existing` — matching instance's
  keys must equal or be a superset of your proposed keys; empty memberVars never match), writes a
  diff-report PDF per tag, prompts `Review the diff report at ... and type 'yes' to continue: `.
  Only on `yes` does it PUT.
- `.json`: PUTs directly with **no diff review** — this is why the reconcile workflow in this
  skill always uses YAML, never a hand-built JSON file.
- Use this only when you already have a complete, correct memberVars set for the instance (e.g.
  from a previous GET) — otherwise prefer `--merge_yaml`, which builds that set for you safely.

### GET

```
pdif_repo_client --request_type get --pdif_partition <partition> \
    [--pdif_type <type>] [--association_tag <tag>] [--target_lru <LRU>] \
    [--lru_serial_number <sn> --lru_part_number <pn>]
```
Writes results to `~/PDIF_Repo_Gets/GetRequest.0.json`. `--lru_serial_number` and
`--lru_part_number` must be given together (exits 1 otherwise).

### POST (new PDIF instance)

```
pdif_repo_client --request_type post --local_file_path <path> --usid <usid> \
    --pdif_partition <partition>
```
`.yaml` or `.json`. Not part of the reconcile workflow — POST creates a *new* instance; a reconcile
updates an *existing* one via `pdif_change`.

### DELETE — out of scope for this skill, never use for a reconcile

```
pdif_repo_client --request_type delete --pdif_type <type> --name_string <substr> \
    --pdif_partition <partition>
# or:
pdif_repo_client --request_type delete --persistent_id <persistentId>
```

### HIST (history report)

```
pdif_repo_client --request_type hist --pdif_partition <partition> --persistent_id <id>
# or, by tag/type/LRU list:
pdif_repo_client --request_type hist --pdif_partition <partition> \
    --association_tag <tag> --pdif_type <type> --include <substr>
```

### RETAG (add a tag to all instances under an existing tag)

```
pdif_repo_client --request_type retag --pdif_partition <partition> \
    --association_tag <existing_tag> --new_tag <new_tag>
```

### Common flags reference

| Flag | Meaning |
|---|---|
| `--pdif_partition` | PDIF Repo partition (e.g. `flight-test`). |
| `--association_tag` | Tag filter for GET/merge-base; **not** the write-target tag for `pdif_change` (see gotcha above). |
| `--target_lru` | `Category.Position`, e.g. `QuadInverter.1A`. |
| `--pdif_type` | Narrows by PDIF type. |
| `--local_file_path` | Path to a `.yaml` or `.json` PDIF file. |
| `--merge_yaml` | Path to a patch YAML; triggers the GET+merge+change flow. |
| `--usid` | Unified Schema Identifier, required for POST. |
| `--persistent_id` | Instance ID, for delete/hist. |
| `--api_token` | Overrides `ACT_TOKEN` env/credential-file value. |
| `--include` | Substring filter over LRU names (used by hist and by `pdif_compare`). |

## `pdif_compare`

Source: `pdif_tools/pdif_compare.py`, `_build_arg_parser()` / `main()`.

```
pdif_compare --git_ref <ref> --load_environment <env> [--base_ref <ref>] [--base_env <env>] \
    [--local_readback <dir>] [--generate_readback] [--discovery_report] \
    [--include <substr>] [--include_emu] [--no_cache] [--report_tag <tag>]
```
Comparison modes (pick based on what you have):
- **ref+env vs. ref+env**: pass `--git_ref`, `--load_environment`, and `--base_env` (compares two
  load environments at the same git ref).
- **ref vs. ref, same env**: pass `--git_ref`, `--base_ref`, `--load_environment`.
- **local readback vs. ref+env**: pass `--local_readback <dir>`, `--git_ref`, `--load_environment`.
- **generate a fresh readback and use it**: pass `--generate_readback` (requires a live ACT client
  session — needs hardware/emulator reachable).
Requires at least one ref+env combo or `--generate_readback`; exits 1 otherwise.
Output: diff PDF under `~/aircraft_logs/<session>/PDIF_logs/pdif_diffs/` (or
`~/aircraft_logs/misc_unknown_<date>/...` if no aircraft session is active).

## `pdif_viewer.py` (GUI) — equivalents for coach-me mode

Launch: `python3 ~/Integration-Test-Lab/itl-tools/itl-pdif-tools/pdif_viewer.py` (needs an X
display and `python3-tk`; `ACT_TOKEN` pre-fills from env).

- **GET PDIF** — Partition (default `flight-test`), Tag (default `itl`), optional PDIF Type /
  Target LRU (default field shows `QuadInverter.1A`). Populates a sortable table.
- **Change PDIF** — select a row, edit the memberVars JSON in the lower pane, click **Change
  PDIF**. Shows a CHANGED/ADDED/REMOVED diff dialog; only PUTs on **Confirm Change**. This is the
  GUI's own review gate — equivalent in spirit to the CLI's `yes` prompt, but it edits the full
  JSON blob directly (no merge-from-patch step), so **coach the human to touch only the intended
  key(s)** in the JSON editor, same discipline as building a minimal patch YAML.
- **View History** — per-persistentId revision list with pairwise diffs, newest first.
- **Compare with Design PDIF** — uses the Build Tag/Git Ref (default `s4tc-v3-b160`) + Load
  Environment (default `hw_2p1`) fields; diffs design (BASE) vs. the selected repo instance (NEW).
  Use this for the "confirm drift" and "verify" steps.
- **Compare with LRU** — diff the selected instance against the same PDIF type on another LRU,
  either from already-loaded instances or by fetching a different tag/LRU pair.
- **Delete Instance** — irreversible; out of scope for reconciles (see hard safety rules in
  `SKILL.md`). Every deletion is logged to `~/pdif_diffs/delete_log.jsonl` regardless.
- **Save to File** on any compare dialog writes a plain-text report to `~/pdif_diffs/`.

## Snapshots (`act`) — capture the actual loaded/hardware state

A **snapshot** captures the live/discovered PDIF state from the lab hardware into ACT Central, so you
can diff *what is actually loaded on the aircraft/LRUs* — not just design-vs-repo. Use it for
confirm-drift when the design is unchanged between builds but a device's loaded data is suspect
(e.g. an MDC override on SCITL-2 where SW 3.10 == build b274, so git shows no design delta).

Take one (must be able to reach the lab hardware/emulators — will NOT work on a bare dev box):

```
svops                 # activate the ~/svops venv (or: source ~/svops/bin/activate)
act start             # start the ACT API container/session
act snapshot -t <TAG> -d "<description>"     # capture + upload to ACT Central, tagged
```

Examples (real):
```
act snapshot -t itl    -d "Marina itl Snapshot for s4tc-v3.10"
act snapshot -t SCITL2 -d "SCITL2 Snapshot for s4tc-v3.10"
```

- `-t/--tags` one or more tags; `-d/--description` free text; `--format json` for machine output.
- View a snapshot at `http://go/snapshots/<id>`; browse/compare two snapshots side-by-side in the
  **PDIF Workbench -> Snapshots** browser (base vs compare) or the ACT Central snapshots compare UI.
- Related live reads: `act discover` (list devices), `act query-pdif --ip <ip>|--id <id>`
  (read one LRU's PDIF live), `act inspect-pdif`.

## PDIF Workbench (web UI)

Hosted at **https://svops-api.lab02.joby.aero/pdif-workbench/** (SSO login; internal network — same
host as the credentials portal). ACT Central `go/snapshots/<id>` links open the same data.

The web UI is SSO-gated and internal, so an **agent cannot open it**. In coach-me mode: hand the human
the right URL/view and interpret what they paste back.

Key views:
- **Viewer -> Snapshots**: browse ACT hardware-discovery snapshots and **compare two side-by-side**
  (base vs compare). This is what a `.../snapshots/compare?base=<id>&compare=<id>` link shows. Use it
  to confirm drift in the *loaded data* (e.g. MDC on SCITL-2) when git shows no design change. Take the
  snapshots with `act snapshot -t <tag> -d "..."` (see Snapshots section above).
- **Viewer -> LRU tree** (compare panel): select a repo instance -> **Compare with Design PDIF**
  (Build Tag/Git Ref + Load Environment) -- the web equivalent of the confirm-drift step.
- **Viewer -> Config checks** (`/pdif-workbench/viewer/config-checks`): live-readback config-check
  reports with the four verdicts (match / mismatch / incomplete / not-compared).
- **Edit**: edit memberVars (schema-aware, diff preview) or apply a bulk pdif_change YAML -- same
  discipline as the CLI: review before write, only touch the intended keys.

## Related

[[pdif-domain-model]] · [[pdif-recurring-tasks]] · [[pdif-auth-setup]]
