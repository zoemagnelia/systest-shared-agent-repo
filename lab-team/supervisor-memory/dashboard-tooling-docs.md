---
name: dashboard-tooling-docs
description: "lab-team dashboard \"Tooling\" tab + ~/lab-team/docs/*.md are the home for team tool/script reference docs; plus the sim-PC custom-presets path"
metadata:
  node_type: memory
  type: project
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-23T20:14:23.075Z
---

The lab-team dashboard (:2900, `~/lab-team/webroot/index.html`) has a **Tooling** tab (nav `data-p="tooling"`, purple dot, after "Latest Reports"; page `<section class="page" id="tooling">` sits just before `<!-- MISSION LOG -->`). It holds one collapsible `details.logcard` card per home-grown tool, same markup style as the Mission Log cards. First card = `timesync_pulse50.js` (the [[timesync-lru-investigation]] tool). Expand/collapse buttons use `document.querySelectorAll('#tooling .logcard').forEach(d=>d.open=…)`.

**Source of truth** for each writeup is a plain markdown file under `~/lab-team/docs/` on the box (e.g. `docs/timesync-tool.md`) — grep-able and readable by the agents (esp. Gattuso). Pattern when asked to "document a tool": write/update `docs/<tool>.md`, then add/update its `logcard` on the Tooling tab. Dashboard edits are pre-authorized ([[dashboard-edits-preauthorized]]); page is served straight from webroot (no build) so a curl check confirms it live ([[dashboard-check-with-curl]]).

Added 2026-10-07 on the "save that explanation somewhere" request. Backup before the edit: `webroot/index.html.bak-timesync`.

**Schedule-card header layout (2026-10-09):** the per-lab schedule cards (`renderSchedule()` in index.html) render the header as a **two-column flex**: `<h3>` = `display:flex;align-items:flex-start;gap:10px` with a `.labname` span (fixed width) + a `.hdrbadges` span (`display:flex;flex-wrap:wrap;gap:6px`, `>span{margin-left:0!important}`) holding the badges (automation-agent, power ⚡/undeployed, and `cardwknd` "runs through weekend"). This makes wrapped badges align to the badge-column's left edge for ANY name length. DO NOT revert to inline badges + a magic-number `margin-left` indent (that only aligns by luck for same-width names and breaks on wrap) — the inline/inline-flex approaches cost a painful iteration (red badges jumped to a new line). The `runs through weekend` badge is data-driven from `schedules.txt` cron `dow=1-5` (see [[teamcity-automation-schedule]]).

**Git-tab OPEN-PR daily report (2026-10-23):** the **Git Structure** page (`data-p="gitstruct"`, `<section id="gitstruct">`) has an "Open pull requests" panel (`<div id="openprs">`, a `<h2>` + div inserted right after the `#fleetlive` "Live fleet repo state" block) that lists live open PRs. NOTE: "git tab" = the **Git Structure** page (TEAM nav), NOT the Puyol agent page (`id="git"`, MEMBERS nav) — put it on gitstruct, which also has the scoped `.flt`/`.st-current`/`.st-behind` table CSS the PR table reuses. Lists them on Joby/lab-automation as a `.flt` table (#, title, branch→base, author, size, state draft/open, updated). Data = `~/lab-team/open-prs.sh` (`gh pr list --json … | python3 wrap` → `webroot/open-prs.json`, needs `GH_HOST=git.na.joby.aero`), run once-a-day by cron `10 9 * * *` (log `~/lab-team/open-prs.log`). JS loader `loadOpenPRs()` fetches `open-prs.json` on load + hourly, same idiom as `loadFleetLive()`. Live gh query so closed/merged PRs drop off automatically (no stale-item problem, cf [[reports-dont-carry-resolved-items]]). Backup before the edit: `webroot/index.html.bak.openprs.*`. Distinct from the every-15-min `git-fleet-live.json` (per-lab-PC repo state on the **Git Structure** page) — that's fleet checkout state, this is PRs.

**Related fact learned same day:** sim-PC custom launcher presets live at `/var/lib/sim-daemon/launcher_volume/custom_presets_v2/2p1/` (e.g. `mode_4c_remote_sim_v2_staticARP`, `..._vpbrake` — JSON, owned by `joby`). sim-scitl2 = `joby@10.1.187.64` (maint-scitl2 10.1.187.202); the box reaches sim PCs as `joby@<IP>` with id_ed25519. See [[lab-automation-fleet]].
