---
name: no-blind-stash-on-lab-pcs
description: "Don't `git stash -u` on lab PCs during bring-current pulls — inspect dirty/untracked first"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-30T18:55:54.436Z
---

On 2026-09-30, my "bring the safe ones current" fan-out ran `git stash push -u` + `git pull --ff-only` on **mcl** (single-PC lab, `joby.testgeneral@10.14.45.13`, repo `~/Documents/lab-automation`). The `-u` swept three **untracked** operational files into the stash (`safe_rtos_enable.sh`, `ethers`, `lab_configs/mcl/hot_keys_config.yaml`) AND the pull left four **tracked-but-uncommitted** mcl config files reverted to the committed version (`attach_net.sh`, `emulator_ips.txt` incl. the **EPU 2A/2B↔3A/3B real/emulated assignments**, `mcl-switch.yaml`, `software_update_config_mcl.yaml`). Aamod noticed "safe rtos enable scripts went missing" on the live MCL and hand-recreated the two scripts, but missed `hot_keys_config.yaml` and all four reverted configs (silently-wrong content, not missing files). Recovered surgically from `stash@{0}`: `git checkout stash@{0} -- <4 tracked>` + `git reset HEAD -- <them>` (unstage) + `git show stash@{0}^3:<path> > <path>` for the untracked one; stash kept as backup.

**Why:** lab PCs — especially single-PC labs like mcl — carry lots of **local-only, uncommitted operational config + scripts** that live only on the box. A blunt `stash -u` hides them, and a plain pull silently reverts uncommitted tracked edits. The most dangerous part isn't the missing file (obvious) but the reverted config (invisible) — e.g. wrong real/emulated inverter assignments that would misconfigure a live test.

**How to apply:** before stashing/pulling on a lab PC, **inspect `git status` + the actual diff first**; prefer a targeted `git stash push <specific paths>` or skip the stash if the pull is `--ff-only` and the dirty files don't collide; **never blind-`-u`** on a lab PC. If you must stash, tell the file owner exactly what is being stashed. The durable fix is to get lab-local operational config committed into the repo so it's not vulnerable (see the itl1 orphaned-changes capture). Links: [[lab-automation-fleet]], [[lab-pc-git-attribution]].
