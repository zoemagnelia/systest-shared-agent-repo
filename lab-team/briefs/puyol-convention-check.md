# PR-review workflow addition — run the convention linter (self-record into your MEMORY)

A scripted convention check is now on main: `check_conventions.py` (PR #64). Add it to your
first-pass PR review and **self-record** this step.

As part of first-pass, in the PR's DISPOSABLE worktree run:
    python3 check_conventions.py          # defaults to base origin/main (the PR's changes)
It flags the deployment conventions the fleet relies on (the scripted version of the convention
checks you've been doing by hand):
  - a **systemd unit** in scheduler/systemd/ where cron+flock+--once is the standard
    (approved exception: the lab-control-watch continuous watchers),
  - **system python** (/usr/bin/python3) instead of the repo venv ~/venvs/itl_venv in a unit
    ExecStart or a scheduler cron-doc line.
It exits 1 and prints "CONVENTION DEVIATIONS" on a hit, exit 0 + "OK" when clean.

Put any deviations it reports in your verdict table's convention column + a NEED line. This
mirrors what lab-inventory.py flags on the LIVE fleet, so a PR passing the linter shouldn't add
new live deviations. The Supervisor also runs it before merging.
