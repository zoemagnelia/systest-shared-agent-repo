# Runbook — onboarding a new lab to PSU monitoring + auto-recovery (Kata b7yd)

Everything that has to be touched to give a new lab the **same** PSU stack we run on
scitl1 / scitl2 / critl: the two box-side watchers, the armed auto-recovery service, the
push notifier, and the dashboard. Work top to bottom; nothing here is optional unless marked.

Current labs: **scitl1, scitl2, critl**. Explicitly NOT monitored: **itl, mcl**
(different power topology; the recovery service even refuses to start there — allowlist guard).

---

## 0. Gather the lab's facts first
You need all of these before you start (ask the lab owner / read the switch):

| Fact | scitl1 | scitl2 | critl | where it comes from |
|---|---|---|---|---|
| Switch IP | 10.1.186.2 | 10.1.187.2 | 10.29.96.3 | lab network |
| Jump/sim host | joby@10.1.186.64 | joby@10.1.187.64 | joby@10.29.96.64 | must be on **UPS** |
| PSU switch ports | 1/3–1/6 | 1/5–1/8 | 1/5–1/8 | `show mac-address` + OUI `8c:1f:64` |
| PSU IPs | .186.128–131 | .187.128–131 | .29.96.128–131 | same `.128→lowest-port` ascending block |
| VeriStand IP | 10.1.186.96 | 10.1.187.96:8080 | 10.29.96.96 | jump `.env` `VERISTAND_IP` |
| Switch config yaml | swnet01-scitl1.yaml | swnet01-scitl2.yaml | swnet01-critl1.yaml | `lab_configs/<lab>/` |

Confirm the lab actually has: **4 EA supplies on Aruba ports** + a **VeriStand webservice**
(`GET /webservice/data` returns `Voltage1-4`, `batterySwitch_state`, `Deployed`; `POST
/webservice/post` accepts `pack1-4_voltage`). If it has neither, it is NOT a candidate
(this is why itl/mcl are out). A stale `Time Stamp` in the webservice is OK if the ports
show live packet traffic — trust `Deployed`, not the timestamp.

---

## 1. Box-side watchers (systest-dev01) — detection
These run from the box and already cover all current labs. Add the new lab to BOTH:

- [ ] `~/lab-team/psu-portwatch.py` — add to the `LABS` dict:
      `"<lab>": {"switch": "<switch-ip>", "jump": "joby@<jump-ip>"}`
- [ ] `~/lab-team/psu-rate-watch.py` — add the same lab entry (verify its map shape).
- [ ] Confirm the box can reach the new switch: `ssh <jump> ...` then switch REST/CLI.
      Switch password comes from the **jump's** `~/Documents/lab-automation/.env`
      (`SWITCH_PASS_*`) — never hardcode.
- [ ] Cron already runs both pollers (`*/15`); no new cron needed — they pick up the new
      lab automatically once it's in the map. Check `~/lab-team/psu-portwatch-cron.log`.

Verify: `python3 ~/lab-team/psu-portwatch.py` and `psu-rate-watch.py` now list the new lab.

---

## 2. Auto-recovery watchdog (on the new lab's sim PC) — recovery
Runs as a **cron `--once` job** (same convention as `scheduler/` tasks and the box monitors) —
NOT a systemd daemon, NOT system python. Deps come from the repo venv `~/venvs/itl_venv`.
- [ ] Add the lab to the **`LAB_PSU`** table at the top of `psu_watchdog.py`
      (repo: lab-automation): `'<lab>': {'ports': [...], 'ips': [...]}` (ascending = PS1..PS4).
      This is the ONLY code change — switch creds + VeriStand IP come from `.env`.
- [ ] On the sim PC `~/Documents/lab-automation/.env`, confirm `LAB_NAME`, `SWITCH_CONFIG`,
      `VERISTAND_IP` are set (they usually already are for an existing lab).
- [ ] Confirm `lab_configs/<lab>/<switch>.yaml` exists, and that `~/venvs/itl_venv` has the deps
      (`~/venvs/itl_venv/bin/python3 -c "import dotenv,yaml,requests"`). If a dep is missing,
      `pip install -r requirements.txt` into that venv — do NOT pip-install into system python.
- [ ] Deploy: `cp psu_watchdog.py ~/Documents/lab-automation/`
- [ ] **Validate in dry-run BEFORE arming:** `~/venvs/itl_venv/bin/python3 psu_watchdog.py --once`
      then `--status` — confirm it reads the lab's correct ports at healthy rates.
- [ ] Install the cron line in **joby's** crontab (`crontab -e`) — identical on every lab
      (`LAB_NAME` is read from `.env`):
      ```
      * * * * * /usr/bin/flock -n /tmp/psu_watchdog.lock /usr/bin/timeout 300 /home/joby/venvs/itl_venv/bin/python3 /home/joby/Documents/lab-automation/psu_watchdog.py --once --arm >> /home/joby/Documents/lab_config_reports/fix_psu/cron.log 2>&1  # psu_watchdog b7yd watchdog
      ```
- [ ] Confirm: `crontab -l | grep psu_watchdog`, and after a minute `--status` shows
      `armed: true` with a fresh `ts`.

Host must stay up (on UPS). `flock -n` prevents overlapping runs (a recovery can take a few min);
`timeout` is the backstop. State persists in `fix_psu/watch-state.json` between runs.

---

## 3. Push notifier (app scheduled task `psu-port-flap-notify`)
- [ ] Add the new lab's **jump IP** to the fix-psu `--pending` loop in the task prompt:
      `for J in 10.1.186.64 10.1.187.64 10.29.96.64 <new-jump-ip>; do ssh ... joby@$J ...`
- [ ] (portwatch + rate-watch `--pending` already cover every lab in their maps — no change.)
- [ ] The `--pending` lines are lab-tagged (`FIX-PSU[<lab>]:`), so pushes self-identify.
- Note: editing this task trips the auto-mode "Unsanctioned Communication" classifier —
  it needs Rashad's explicit retry-OK each time.

---

## 4. Dashboard (lab-team :2900)
- [ ] If the dashboard surfaces per-lab PSU status (Tooling / port tables), add the new lab
      there too. Verify after deploy. (Dashboard edits are pre-authorized routine work.)

---

## 5. Final validation checklist
- [ ] Box pollers list the new lab and log heartbeats.
- [ ] `psu_watchdog.py --status` on the sim PC shows the right ports, armed=True, fresh ts.
- [ ] `crontab -l | grep psu_watchdog` present; `fix_psu/cron.log` has no errors.
- [ ] A manual `--pending` from the box loop reaches the new jump without error.
- [ ] Kata b7yd updated with the new lab if tracking per-lab.

## Removing a lab (teardown)
Remove the psu_watchdog line from joby's crontab on the sim PC (`crontab -e`); remove the
lab from the two box pollers' maps, the notifier loop, and (if present) the dashboard. The
`LAB_PSU` entry can stay (harmless) or be removed.

---
_Companion: the tool's own deploy note lives at `deploy/psu-watchdog.README.md` in
the lab-automation repo. Mapping/facts: memory `psu-portwatch-mapping`._
