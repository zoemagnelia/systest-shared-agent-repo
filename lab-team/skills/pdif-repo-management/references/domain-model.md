---
name: pdif-domain-model
description: PDIF/LRU/partition/tag/USID vocabulary, design vs. repo-override YAML shapes, why v3 repo overrides are all-or-nothing, and config-check verdict semantics.
---

# PDIF domain model

## Core vocabulary

- **LRU** (Line Replaceable Unit) — a physical/logical device on the aircraft (e.g.
  `QuadInverter.1A` = category `QuadInverter`, position `1A`).
- **PDIF** — a configuration/calibration record for one LRU: a **type** (e.g.
  `VpCalibrationDataType`) plus a set of **memberVars** (named values, e.g.
  `InputResolverFeedbackLowerLimit`).
- **partition** — top-level namespace in the PDIF Repo (e.g. `flight-test`). Default used by the
  ITL viewer: `flight-test`.
- **tag** — groups PDIF instances by aircraft tail number or GCS, or by a workflow like `itl`.
  Default used by the ITL viewer: `itl`. **The tag is also the top-level key of a patch/override
  YAML file** — see [[pdif-tool-cheatsheet]].
- **USID** (Unified Schema Identifier) — schema version identifier stamped on posted PDIF.
- **persistentId** — stable ID of one repo instance, used for GET-by-id, history, delete.
- **build tag / git ref + load environment** — identify a specific design PDIF snapshot for
  comparison, e.g. build tag `s4tc-v3-b160` + load environment `hw_2p1` (viewer defaults).

## Two places PDIF values live

1. **Design PDIF** — `Joby/Tools/act/design_pdif/**/*.yaml` in the Joby monorepo (e.g.
   `inverters_s4_2p1/default_calibration_inverter_pdif_design.yaml`). This is the *design basis*:
   governed by git + PR review. Entries here are keyed by name only, e.g.:
   ```yaml
   designPdif:
     VpCalibrationData1A_alpha4:
       type: VpCalibrationDataType
       memberVars:
         OutputPositionSensorOffset: 1.736
         InputResolverFeedbackLowerLimit: 0
         ...
   ```
   Note: **no `targets:` key** — the mapping from a named design entry to a specific LRU
   category/position happens elsewhere (load-environment / `zynq_targets` files), not in this file.

2. **PDIF Repo ("ACT Central")** — the live, per-LRU instance store, reached via the
   `act-central-api` REST API (through `pdif_repo_client` / `pdif_viewer.py`). ITL maintains
   **override / maintenance PDIFs** here that pin ITL-owned memberVars (e.g.
   `OutputPositionSensorOffset`) for specific LRUs under a tag/partition.

   A repo-override/patch YAML (the shape `pdif_repo_client --pdif_change` consumes) looks
   different from a design YAML — it's keyed by **tag**, then by PDIF name, and **does** carry a
   `targets:` block:
   ```yaml
   itl:
     VpCalibrationData1A_alpha4:
       type: VpCalibrationDataType
       targets:
         QuadInverter: ["1A"]
       memberVars:
         InputResolverFeedbackLowerLimit: 158
   ```
   Don't confuse the two shapes — a design YAML fed straight into `pdif_repo_client` will be
   rejected or silently mis-bound. (`LruPdifLoad.from_local_input_yaml` explicitly rejects a
   top-level `pdif_definitions` key with "Should be Tail Number instead".)

## Why drift happens: v3 is all-or-nothing per instance

In the current (v3) PDIF Repo, an override is scoped to an entire PDIF **instance** — you cannot
override just one memberVar. So when ITL needs to pin one maintenance-owned var (e.g.
`OutputPositionSensorOffset`), the *whole* instance's memberVars get written into the repo
override, including design-owned vars that just happened to be current at the time (e.g.
`InputResolverFeedbackLowerLimit`).

When a later design_pdif PR changes one of those design-owned vars, the design basis moves but
ITL's override — which captured a full snapshot — does not follow automatically. The override is
now stale for that one field, even though ITL never intended to own it. **v4 is expected to fix
this by allowing per-memberVar overrides**; until then, this reconcile is a recurring manual task,
made harder because one person currently manages it (training gap — a motivation for this skill).

## Config-check verdicts (context for "confirm drift")

A config check (installer Reports tab → PDIF Report, or a live compare) reads values back off
powered LRUs and compares against what the repo holds. Four verdicts:

- **Matches the repo** — every requested LRU answered and agreed. Only verdict that's a pass.
- **Differs from the repo** — at least one LRU disagreed (values differ, repo has a PDIF the LRU
  didn't report, or vice versa). A real finding; doesn't say which side is wrong.
- **Incomplete — not a pass** — nothing that was checked disagreed, but some requested LRU wasn't
  compared at all (didn't answer, or repo/readback has nothing for it). Treat as unresolved, not
  a clean result.
- **Not compared** — the check ran but produced no comparison at all.

A "reformatted" count (e.g. `true` vs `True`, or numeric values within tolerance) is not a
mismatch — don't chase those.

The "Compare against the repo as it is now" button on a stored report re-compares an *old*
readback against *today's* repo — a new mismatch there is repo drift since the check ran, not a
new finding about the aircraft.

## Related

[[pdif-recurring-tasks]] · [[pdif-tool-cheatsheet]] · [[pdif-memory]]
