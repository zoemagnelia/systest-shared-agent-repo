---
name: enable-nightly-automation-agent
description: "How to enable/disable a lab's nightly TeamCity automation agent (the 22:00 start / 08:30 stop) — it lives in ROOT's crontab on the sim PC, not joby's"
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-22T05:10:41.488Z
---

The nightly S4SYSV CI "automation agent" = the **`teamcity-agent.service`** on a lab's **sim PC**, started/stopped by cron. KEY: those start/stop jobs live in **root's crontab on the sim PC** (`sudo crontab -u root -l`), NOT joby's crontab (joby's is empty — that misled me 2026-10-21). Per `lab-automation/scheduler/show_lab_schedule.sh:13`.

The two lines (commented `#` = disabled, uncommented = enabled):
- `0 22 * * * /usr/bin/systemctl start teamcity-agent.service`  — **22:00 start** (opens the automation window; this is "the nightly automation agent")
- `30 8 * * 1-5 /usr/bin/systemctl stop teamcity-agent.service` — **08:30 stop** Mon-Fri (closes the window; 08:30 = Rashad's manual-lab time per [[teamcity-automation-schedule]])

**Enable = uncomment; disable = comment.** Passwordless sudo as joby works on the sim PCs. Sim-PC IPs (ssh joby@IP, `~/.ssh/id_ed25519` from the box; use the IP, not maint-<lab>): **scitl1=10.1.186.64, scitl2=10.1.187.64, itl1=10.21.132.64** ([[lab-automation-fleet]]).

**USE THE TOOL, not hand sed (2026-10-21):** `lab-automation/scheduler/toggle_nightly_agent.sh` (PR [Joby/lab-automation#24](https://git.na.joby.aero/Joby/lab-automation/pull/24), sibling of `weekend_automation.sh`) does this properly — run from the box, hosts.json-driven, backs up + sanity-checks (line-count unchanged, only toggled lines differ, untouched teamcity line byte-identical), idempotent, byte-preserves the stop schedule:
```
cd ~/repos/git.na.joby.aero/lab-automation
./scheduler/toggle_nightly_agent.sh status  --labs scitl1 scitl2
./scheduler/toggle_nightly_agent.sh enable  --labs scitl1 scitl2   # or disable; --lines start|stop to scope
```
Legacy hand command (fallback only — backs up, idempotent, only the 22:00 start):
```
sudo crontab -u root -l > /tmp/root-cron.$(date +%F-%H%M).bak
sudo crontab -u root -l | sed -E 's@^#([[:space:]]*0 22 [^@]*start teamcity-agent\.service.*)$@\1@' | sudo crontab -u root -
```
The dashboard **Schedules tab (:2900)** shows the per-lab schedule (DISABLED rows = commented lines); `show_lab_schedule.sh` reads root's sim-PC crontab + itl.service's maint crontab. Don't confuse with `scheduler/apply_schedule.sh` — that's the systemd --user TIMERS (software-update / flight-config / databricks), a different mechanism.

**2026-10-21:** re-enabled the full window on both — scitl1 (22:00 start + 08:30 stop daily) and scitl2 (22:00 start; its 08:30 stop was already on, Mon-Fri). Both had been disabled out-of-band (kata#5r2c / scitl2 NEED#1). Note scitl1's stop is daily (`30 8 * * *`) vs scitl2's Mon-Fri (`30 8 * * 1-5`). This is lab-ops = Gattuso's lane, but agents are write-gated from state-changing lab ssh ([[agent-lab-write-gate]]) so the Supervisor executes the crontab edit; Gattuso knows the procedure (taught 2026-10-21).
