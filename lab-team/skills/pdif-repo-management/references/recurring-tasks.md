---
name: pdif-recurring-tasks
description: End-to-end walkthrough of the canonical reconcile case (PR #63675 / InputResolverFeedbackLowerLimit) — the pattern to follow for any similar design-owned-var drift request.
---

# Recurring task walkthrough: design change → reconcile ITL's override

## The case

PR https://git.na.joby.aero/Joby/Joby/pull/63675 (S4TC-93820, "Update VP resolver integrity lower
limit") changed `InputResolverFeedbackLowerLimit` to `158` for **Variable Pitch Alpha4** (LRU
position `1A`) in
`Tools/act/design_pdif/inverters_s4_2p1/default_calibration_inverter_pdif_design.yaml`, entry
`VpCalibrationData1A_alpha4` (type `VpCalibrationDataType`).

At the time this skill was written, that entry read (memberVars trimmed to the relevant two):
```yaml
VpCalibrationData1A_alpha4:
  type: VpCalibrationDataType
  memberVars:
    OutputPositionSensorOffset: 1.736      # maintenance-owned — ITL keeps this
    InputResolverFeedbackLowerLimit: 0     # design-owned — PR #63675 sets this to 158
    ...
```
`InputResolverFeedbackLowerLimit` is design-owned; `OutputPositionSensorOffset` is
maintenance-owned (see [[pdif-memory]]'s ownership table — this is the seed row). ITL's repo
override for this LRU/tag has, until now, been carrying a stale `InputResolverFeedbackLowerLimit`
because v3 overrides are all-or-nothing (see [[pdif-domain-model]]).

**Always re-check the PR/design file for the current value before acting** — this example is
illustrative; don't assume `158` or `0` are still current.

## Step by step

### 1. Classify the memberVar

`InputResolverFeedbackLowerLimit` → design-owned (per [[pdif-memory]]). This is the reconcile
case: mirror the design PR's new value into ITL's repo override without touching
`OutputPositionSensorOffset` or anything else in that instance.

### 2. Confirm drift

```
pdif_compare --git_ref s4tc-v3-bNNN --load_environment hw_2p1 --include QuadInverter.1A
```
or, in `pdif_viewer.py`: GET the instance (Partition `flight-test`, Tag `itl`, Target LRU
`QuadInverter.1A`) → select it → **Compare with Design PDIF** with Build Tag/Git Ref set to the
build that contains PR #63675 and Load Environment `hw_2p1`. Confirm the repo shows the *old*
value (`0`) while design shows `158` — that's the drift this task fixes.

### 3. Write the minimal patch YAML

Only include the tag key, the PDIF name/type/targets, and the one memberVar that changed. Save as
e.g. `~/vp_alpha4_patch.yaml`:
```yaml
itl:
  VpCalibrationData1A_alpha4:
    type: VpCalibrationDataType
    targets:
      QuadInverter: ["1A"]
    memberVars:
      InputResolverFeedbackLowerLimit: 158
```
Notes:
- The top-level key `itl` **must match** the `--association_tag` you pass in the next step — see
  the warning in [[pdif-tool-cheatsheet]].
- `targets` must name the exact LRU category/position (`QuadInverter` / `1A`) matching
  `--target_lru QuadInverter.1A`.
- Do not add `OutputPositionSensorOffset` or any other var — the merge step pulls those in
  automatically from the current repo value (patch wins on conflicts; repo fills the rest).

### 4. Run the merge change

```
pdif_repo_client --pdif_change --merge_yaml ~/vp_alpha4_patch.yaml \
    --pdif_partition flight-test --association_tag itl --target_lru QuadInverter.1A
```
This writes `~/PDIF_Repo_Gets/GetRequest.vp_alpha4_patch.json` (the current repo state it fetched)
and `~/PDIF_Repo_Gets/vp_alpha4_patch.merged.yaml` (patch merged over repo state), then generates a
diff-report PDF and prompts:
```
Review the diff report at <path> and type 'yes' to continue:
```

### 5. Review the diff

Open the PDF. Confirm:
- Exactly one changed memberVar: `InputResolverFeedbackLowerLimit`, old `0` → new `158`.
- `OutputPositionSensorOffset` and everything else is unchanged.

If that's all it shows, type `yes`. If anything else appears as changed, **cancel** (type anything
other than `yes` — it will not re-prompt) and investigate before retrying.

### 6. Verify

Re-run the same compare as step 2. Confirm the repo now matches design for
`InputResolverFeedbackLowerLimit` (both `158`), and still matches ITL's intended
`OutputPositionSensorOffset` value.

### 7. Log it

Append to the log in [[pdif-memory]]:
```
2026-09-05  PR #63675 / S4TC-93820  QuadInverter.1A (VP Alpha4)  VpCalibrationDataType
  InputResolverFeedbackLowerLimit: 0 -> 158  tag=itl partition=flight-test  by: <requester>
```

## Generalizing this pattern

Any "design PR changed X, please update ITL's copy" request follows the same seven steps:
classify → confirm drift → minimal patch (tag key = target tag, correct targets) → merge
`pdif_change` → review diff → confirm → verify → log. The only things that change per-request are
the LRU, the PDIF type/name, the memberVar(s), and the tag/partition.

## Related

[[pdif-domain-model]] · [[pdif-tool-cheatsheet]] · [[pdif-memory]]
