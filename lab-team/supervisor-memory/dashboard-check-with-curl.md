---
name: dashboard-check-with-curl
description: "Verify the lab-team dashboard with curl-over-SSH, not the in-app browser (avoids per-site permission prompts)"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-11T09:12:53.257Z
---

When checking/verifying the lab-team dashboard served at `http://10.1.141.147:2900` (the [[config-snapshot-pipeline]]/[[lab-team-conductors]] dashboard, master at `~/lab-team/webroot/index.html` on [[dev-box-systest-dev01]]), use **curl over SSH**, not the in-app Browser pane.

**Why:** the in-app browser has site-level permissions disabled for `10.1.141.147`, so it prompts the user "Allow once" on *every* navigate/click. That got annoying — Rashad asked me to stop driving the browser for routine dashboard checks (2026-09-11). SSH/scp to the box do NOT prompt like this; only the in-app browser does.

**How to apply:** verify content changes with e.g. `ssh rashad.ajward@10.1.141.147 'curl -s http://127.0.0.1:2900/ | grep -oE "<pattern>"'` (curl from the box itself hits the local dashboard). Deploy is still `scp` the edited `index_full.html` to `~/lab-team/webroot/index.html`. Only fall back to the Browser pane when the check genuinely needs rendering/JS (e.g. confirming a JS renderer's visual output), and say so first. See [[ssh-remote-command-quoting]] for nested-ssh quoting.
