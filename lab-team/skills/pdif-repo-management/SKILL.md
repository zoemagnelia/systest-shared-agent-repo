---
name: pdif-repo-management
description: >
  Guides reconciling the PDIF Repo (ACT Central) with the Joby design_pdif monorepo for an
  ITL/systems-test engineer — e.g. after a design_pdif PR changes a memberVar such as
  InputResolverFeedbackLowerLimit and ITL's maintenance/override PDIF (which also pins
  maintenance-owned vars like OutputPositionSensorOffset under VpCalibrationDataType) goes stale
  because v3 repo overrides are all-or-nothing per instance. Covers classifying a memberVar as
  design-owned vs maintenance-owned, confirming drift with pdif_compare / pdif_viewer's "Compare
  with Design PDIF", building a minimal merge-patch YAML, and running
  `pdif_repo_client --pdif_change --merge_yaml` safely (diff review, explicit "yes" confirmation,
  post-change verification). Use for requests mentioning PDIF, PDIF repo/override/maintenance
  PDIF, ACT Central, reconcile/update repo PDIF, pdif_repo_client, VpCalibrationDataType,
  InputResolverFeedbackLowerLimit/OutputPositionSensorOffset, or "design PDIF changed, update
  ITL's copy".
---

# PDIF Repo Management

Helps an ITL / systems-test engineer (or an agent acting on their behalf) reconcile the **PDIF
Repo** ("ACT Central" — live per-LRU calibration instances) against the **design PDIF** (the
git-governed basis in the Joby monorepo) after a design change. See [[pdif-domain-model]] for the
full vocabulary if any term below is unfamiliar.

Read this file, pick a mode, then follow the decision tree. Push detail to `references/` — don't
duplicate it here.

## Two modes — ask if not already clear

- **Do-it-for-me**: you (the agent) run the commands, with the human present to type `yes` at the
  confirm gate and to state partition/tag/target_lru up front.
- **Coach-me**: you tell the human each command to run and what to look for in the diff; they
  execute it themselves. Default to this if the human seems unfamiliar with the tools, or if
  credentials aren't set up on this machine (see [[pdif-auth-setup]]).

Either way, **never skip the diff review or the confirmation step**, and never guess
partition/tag/target_lru — ask if the request doesn't specify them. Check [[pdif-memory]] first:
the request may already match a logged case or a known memberVar-ownership row.

## Decision tree

1. **Identify the memberVar(s) in the request and classify each one.**
   Is it maintenance-owned (ITL's to control — e.g. a per-unit calibration offset) or
   design-owned (governed by a design_pdif PR — rides along in ITL's override only because v3
   overrides are all-or-nothing)? Check the ownership table in [[pdif-memory]]; if the var isn't
   listed yet, ask the human or infer from the PR/ticket description, then add a row to
   [[pdif-memory]] once resolved.
   - **Design-owned var reported as wrong/stale** → this is the recurring reconcile case. Continue
     below. See [[pdif-recurring-tasks]] for the canonical PR #63675 walkthrough.
   - **Maintenance-owned var needs a new value** → same mechanics (merge patch + pdif_change), but
     there's no upstream design PR to check against; confirm the new value directly with the
     requester before patching.
   - **Unsure / mixed** → ask the human which memberVars actually need to change. Never widen the
     patch to "just match everything" — merge only what was asked for.

2. **Confirm drift before writing anything.** Don't take the request's word for it — compare the
   current repo value against design:
   - GUI: `pdif_viewer.py` → GET the instance (partition/tag/target_lru) → select it → **Compare
     with Design PDIF** (needs Build Tag/Git Ref + Load Environment).
   - CLI: `pdif_compare` against the relevant git ref/tag and load environment.
   - Live/hardware data: take an ACT snapshot (`act start`, then `act snapshot -t <tag> -d \"...\"`)
     and compare snapshots in the Workbench. Use when design is unchanged between builds but the
     *loaded* data may differ (e.g. MDC on SCITL-2). See [[pdif-tool-cheatsheet]] Snapshots.
   - Web: the **PDIF Workbench** (https://svops-api.lab02.joby.aero/pdif-workbench/) -> Viewer ->
     Snapshots to compare two snapshots, or LRU tree -> Compare with Design. The agent can't open it;
     hand the human the URL/view and interpret what they report (see [[pdif-tool-cheatsheet]]).
   See [[pdif-tool-cheatsheet]] for exact invocations.

3. **Build a minimal patch YAML** containing only the memberVar(s) that need to change, under the
   correct `type` / `targets` / tag-key shape — see [[pdif-recurring-tasks]] for a worked example.
   Do **not** hand-copy the full memberVars block from design or from a GET dump: the merge step
   (below) fills in everything you don't specify from the current repo value, so a wide patch
   risks silently overwriting a maintenance-owned var with a stale copy.

   ⚠️ **The patch YAML's top-level key is the tag that gets written to** — not whatever tag you
   pass on the CLI. Get this wrong and the diff/review will be computed against the wrong scope.
   See the warning in [[pdif-tool-cheatsheet]] before running anything.

4. **Run the merge change**:
   ```
   pdif_repo_client --pdif_change --merge_yaml <patch.yaml> \
       --pdif_partition <partition> --association_tag <tag> --target_lru <LRU>
   ```
   This GETs the current repo instance(s), merges your patch on top (patch wins on conflicts,
   repo fills the rest), writes a diff-report PDF, and stops for review.

5. **Review the diff report** the command points you to. Confirm:
   - Only the intended memberVar(s) show as changed.
   - Nothing you didn't ask to touch (e.g. a maintenance-owned var) appears in the diff.
   Only then type `yes` at the prompt. Anything else — cancel (any other input cancels; it does
   not re-prompt).

6. **Verify** with the same compare used in step 2 (pdif_compare or viewer's Compare with Design
   PDIF) to confirm the repo now matches design for the var(s) you changed, and still matches the
   prior maintenance-owned values.

7. **Log it** — append an entry to the log in [[pdif-memory]] (date, PR/ticket, LRU, memberVar(s),
   partition/tag) so the next person (or you) has a record.

## Hard safety rules

- Never guess partition, tag, or target_lru — confirm with the human before any write.
- Never skip the diff-review / `yes` confirmation step, even in do-it-for-me mode.
- Never delete PDIF instances as part of a reconcile (`--request_type delete` / viewer's Delete
  Instance are out of scope for this workflow).
- Merge, don't overwrite: the patch YAML should contain only the memberVars the request is about.
- If the "Compare against the repo as it is now" or a `pdif_compare` result comes back "Incomplete"
  or shows unreachable LRUs, treat that as unresolved — don't reconcile based on partial data (see
  [[pdif-domain-model]] on config-check verdicts).

## References

- [[pdif-domain-model]] — PDIF/LRU/partition/tag/USID vocabulary, design vs. repo-override YAML
  shapes, why v3 overrides are all-or-nothing, config-check verdict semantics.
- [[pdif-recurring-tasks]] — PR #63675 walked end-to-end with the actual patch YAML and command.
- [[pdif-tool-cheatsheet]] — every verified `pdif_repo_client` / `pdif_compare` / `pdif_viewer.py`
  operation and flag.
- [[pdif-auth-setup]] — ACT_TOKEN / git token setup, and the fact that this box isn't configured.
- [[pdif-memory]] — living memberVar-ownership table + append-only log of handled requests.
