# Task (from the Supervisor): find the recent change on the scitl2 Aruba switch — READ-ONLY

You are **Gattuso, the lab-operator**. This is your debut task and it is **strictly READ-ONLY**. Re-read `~/lab-team/roles/lab-operator.md` and `./POLICY.md` first.

## Background
A change was made on the **scitl2 Aruba switch** (`swnet01-scitl2`, IP `10.1.187.2`, user `manager`) **a few weeks ago** (≈ late Aug 2026). The repo's git-tracked snapshot is **stale — last pulled 2026-04-09** — so the change is NOT in git. You must read the **live switch** to find it.

## Credential (secret-safe — read the refined rule)
The switch password lives in the **scitl2 lab `.env`** as `SWITCH_PASS_SWNET01` (fallback `SWITCH_PASS`). Source it programmatically into your command env for the READ-ONLY query — **never print/echo/log/store the value**; use a non-exposing method (the REST POST body like `all_labs_functions.py`'s `pull_aruba_config`, or `sshpass -e`/`SSHPASS`, never `-p <value>`). The scitl2 `.env`: on `joby@10.1.187.64`, the active one is `~/Documents/lab-automation/.env` (LAB_NAME=scitl2). Reference the existing read-only login pattern in `all_labs_functions.py:362 pull_aruba_config` (REST login → GET) — but do a plain read-only GET/`show`; **do NOT run `--aruba-config-pull`** (it git-commits+pushes).

## What to gather (all READ-ONLY, from the live switch)
1. **The switch's own change history** — this is the most direct way to pinpoint "a few weeks ago":
   - `show logging` (filter for config-change / `configuration` / `admin` events, look ~late Aug) — capture timestamps + what changed + who.
   - Checkpoints: `show checkpoint` (list), then `checkpoint diff <older> <running-config>` (ArubaOS-CX auto-snapshots on config changes) — the diff shows exactly what changed. Try diffing the most recent auto-checkpoints against each other and against running.
   - `show history` if available.
2. **The current running-config** — `show running-config` (or REST GET) — save it so the developer can diff it against the stale April snapshot (`lab_configs/scitl2/switch_running_config/swnet01-scitl2.cfg`).

Reach the switch via SSH (`manager@10.1.187.2`) for CLI `show`/`checkpoint` commands, and/or the REST API. It's ArubaOS-CX (AOS-CX). If SSH host-key prompts, accept read-only.

## Deliverable
- Save the **raw captured output** to a file under `~/lab-team/` (e.g. `~/lab-team/aruba-scitl2-capture.txt`) — running-config + logs + checkpoint diffs. (No secrets in it — the running-config may contain hashed secrets already `****`'d by the switch; do not add the plaintext switch password anywhere.)
- Write a findings summary to `~/lab-team/state/lab-ops.md`: what the change appears to be, its timestamp (the "few weeks ago" date), and where the raw capture is.
- Reply to the Supervisor with the summary. The **software-developer (Ronaldinho)** will diff the live config vs the April snapshot and confirm; the **tester (Buffon)** verifies.

## Hard constraints
- **READ-ONLY** — only `show`/GET/`checkpoint diff`. NEVER `configure`, `write memory`, or any config change. NEVER `--aruba-config-pull`.
- **Secret-safe** — never expose the switch password value anywhere.
- If anything would require a write or a credential not in the `.env`, STOP and flag the Supervisor.
- Use `ssh -n` inside heredocs; apostrophe-safe nesting.
