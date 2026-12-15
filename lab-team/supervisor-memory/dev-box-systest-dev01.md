---
name: dev-box-systest-dev01
description: "The remote Ubuntu dev box the user works on and how it's accessed"
metadata: 
  node_type: memory
  type: project
  originSessionId: d7c0259e-02ad-4585-a822-7144974e0a87
  modified: 2026-11-19T23:29:10.803Z
---

The user's remote dev box: **systest-dev01** (Ubuntu 24.04), user `rashad.ajward`. As of 2026-09-05 an ed25519 SSH key was generated on the Windows PC (`~/.ssh/id_ed25519`) and installed in the box's `~/.ssh/authorized_keys`, so commands can run **non-interactively** from Windows via `ssh -o BatchMode=yes rashad.ajward@<box-ip> '<cmd>'`. Local `~/.ssh/config` has `Host systest-dev01` for convenience.

**IP is NOT pinned — it drifts.** The lab interface (`enp4s0f1`, MAC `a0:36:9f:05:cf:8c`) is NetworkManager+DHCP with no reservation, on a /23 (pool `10.1.140.0`–`10.1.141.255`). On reboot it can get a different address: it was `10.1.141.147` through ~2026-11-16, then after a reboot became **`10.1.140.234`** (current as of 2026-11-19). This looks like "the box is down" to anyone on the stale IP, but the box is fine — only its address moved (confirmed by identical SSH host key). To find the current IP when SSH fails: check `last -i` / sshd `Accepted` logs on a lab PC the box connects into (e.g. `itl.service@10.1.187.202`) for a recent source IP in the `10.1.14x` range, or try the candidate and compare the host key. Proper fix pending = DHCP reservation on the MAC (Kata `6mkh`). Update `~/.ssh/config` HostName when it moves.

`gh` CLI is authenticated on the box for **both** GitHub hosts: github.com (as `rashad-joby`) and the enterprise **git.na.joby.aero** (as `rashad-ajward`, GitHub Enterprise Server / Joby Aviation), both with SSH protocol. Repos are cloned under `~/repos/git.na.joby.aero/<repo>/` — currently: Integration-Test-Lab, SVOps, lab-automation, Joby (the ~6GB monorepo). To use `gh` for the enterprise host set `GH_HOST=git.na.joby.aero`.

`~/.local/bin` (agent-deck, claude) is on PATH interactively but not for non-interactive ssh — prepend `export PATH="$HOME/.local/bin:$PATH"`. See [[agent-deck-usage]] and [[pdif-skill-project]].

Python venvs set up (2026-09-05):
- `~/svops` (Python 3.12) — `pdif-tools 1.6.2` from Artifactory; provides `pdif_repo_client`, `pdif_compare` for [[pdif-skill-project]].
- `~/venvs/itl_venv` (Python 3.11, matching lab machines) — lab-automation deps: requirements.txt + requirements-joby.txt + delta-lake-io (--no-deps), ~135 pkgs incl. act-sdk, sim-control, hrr-deployment-tools, mts-*, joby-*. Used by lab-automation scripts (run_itl.py etc.).
- `~/.config/pip/pip.conf` points pip at Joby Artifactory (`artifactory.az.joby.aero`). Passwordless `sudo` works on this box. python3.11 installed via apt.
