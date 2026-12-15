---
name: lab-pc-git-attribution
description: "Commits authored on the Joby lab PCs show as noah.brinton but are actually Rashad's work (lab PC git config)"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-12T09:54:35.574Z
---

Git commits made from the **lab PCs** (the maint/sim boxes in the [[lab-automation-fleet]]) are authored as **`noah.brinton` / noah.brinton@joby.aero** because that identity is set in those PCs' git config — **but the work is Rashad's** ([[user-rashad]]). In `git.na.joby.aero:Joby/lab-automation`, the author breakdown (e.g. `noah.brinton` 158 of last 200 commits vs `Rashad Ajward` 31) is therefore **misleading**: it is effectively Rashad's solo repo, not an active-co-maintainer/team repo. Don't infer "there's another active maintainer to review this" from the commit-author stats. (Commits made from [[dev-box-systest-dev01]] / this session use the correct Claude co-author attribution.)
