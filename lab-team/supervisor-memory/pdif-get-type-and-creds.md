---
name: pdif-get-type-and-creds
description: "REFERENCE — PDIF GET gotchas: PdifType (_Type) vs instance name, the empty-username credential bypass, and Tilt-only Secondary resolver LUTs"
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-06T22:04:45.898Z
---

Learned 2026-10-06 doing a live STA1 secondary-resolver read for Rashad+Zoe (a Pep demo). Extends [[pdif-skill-project]].

**PdifType vs instance NAME.** Every PDIF instance has a NAME carrying the position (e.g. `TiltSecondaryResolverCorrectionLutX1A`) AND a separate **PdifType** = its schema/class (`TiltSecondaryResolverCorrectionLutX_Type` — note the `_Type` suffix; some are `*DataType`). `pdif_repo_client get --pdif_type` matches the **PdifType exactly**. Passing the bare variable-name stem (`…LutX`, no `_Type`) returns **zero instances** — this fooled me into reporting "no override / design default" when real ITL calibration existed (USID `246f5d971261b7a3`). FIX: leave `--pdif_type` **blank** → returns ALL instances for the `--target_lru` (what the PDIF Viewer does with PDIF Type empty; ~11 per QuadInverter LRU) and filter client-side, or pass the exact `…_Type`. Many instances share one PdifType (1A, 1B, other units, test copies). **Build Tag / Load Environment are NOT GET query params** (not in `get_pdif_instances` in `pdif_repo_client.py`) — don't treat them as filters.

**Non-interactive GET creds / the "looks hung" trap.** `CredentialManager.__init__` (svops_common) does `input("Username: ")` + `getpass("Password: ")`, then tries an SCP of the auth file from `svops-api.lab02.joby.aero` **first — but only `if self.username`**. So leaving the **username EMPTY skips SCP** and falls through to env `ACT_TOKEN`/`GIT_TOKEN` (`"Some credentials found in environment variables"`). The old `/home/shared/<user>.auth.py` auto-load file is gone; tokens now persisted at `~/.config/pdif/pdif_tokens.env` (chmod 600, `source` it). Setup script `~/.config/pdif/setup_pdif_tokens.sh` builds it from the two token files Rashad keeps at `C:\Users\rashad.ajward\Documents\Tokens\` (`itl-sv-ops.txt.txt`=ACT, `git-hub-sv-ops.txt.txt`=git). A scripted GET that redirects stdout to `/dev/null` **hides the `Username:` prompt and looks hung** — it's just waiting on stdin. Wrapper that feeds empty creds via `printf '\n\n\n' | setsid pdif_repo_client …`: `~/.config/pdif/run_sta1_get.sh`. `pdif_repo_client` also requires a git token present even for a pure ACT GET (unconditional check), though a GET doesn't use it.

**Domain:** only the **Tilt** resolver has Secondary LUTs (`TiltSecondaryResolverCorrectionLutX/Y`); the Vp side has **Motor** resolver LUTs (`VpMotorResolverCorrectionLutX/Y`) — there is no VpSecondaryResolver instance. The ITL QuadInverter real_aircraft_lru positions are 1A,1B,3A,3B,6A,6B; "STA1" = QuadInverter 1A + 1B. Pep holds the same learnings in its own MEMORY as of 2026-10-06.
