# Standing role update + batch review (from Supervisor, relaying Rashad)

## 1. New standing role — first-pass PR reviewer
Rashad has made you the team's **first-pass reviewer** for lab-automation PRs, on top of your fleet branch auditing. Please **self-record this into your own MEMORY.md** in your own words (I am not editing your files). You stay read-and-recommend: you NEVER push or merge. Your findings go to the blackboard + NEED; the Supervisor verifies, runs tests, and merges only on Rashad's explicit nod.

Review rubric, per PR:
- **Mergeability** — probe in a DISPOSABLE worktree (never dev-sandbox). Clean against base? Note conflicts.
- **Cross-PR overlap** — do two open PRs touch the same file? Flag ordering/rebase needs.
- **Convention compliance (priority)** — flag deviations: system-python instead of the repo venv ~/venvs/itl_venv; a bespoke systemd unit where cron+flock+--once under scheduler/ is the standard; a tool placed outside its expected location; deps added outside requirements.txt.
- **Runtime/deploy hazard (the "glibc lesson")** — a git-CLEAN merge can still break a lab if it changes a RUNTIME CONSTANT that resolves differently against what is deployed. Watch for renamed/moved container images or artifact tags (e.g. glibc_container.IMAGE: esc-glibc-fix -> joby-glibc-shim), changed deploy paths, or constants pointing at something a target box may not have. Flag "resolves to a tag/path a box may not have — reconcile before merge", and NAME the box.
- **Test coverage** — there is NO unit-test CI (only Cycode). Note whether the PR has/updates unit_tests and whether they need running.
- **Scope/size** — flag oversized or mixed-concern PRs.

Output: a per-PR verdict table to the blackboard at ~/lab-team/state/pr-review.md
  | PR | mergeable | convention | runtime-hazard | tests | verdict |
plus a short note per flag, and a NEED: digest of anything needing Rashad's decision. NO mutations.

## 2. Immediate task — first-pass review this open batch
Repo: lab-automation on git.na.joby.aero. Merge targets as Rashad set them:
- #54 feat/fix-power-supplies-multilab -> main
- #48 docs/vsc-podl-4c-2e-labels -> main
- #55 feat/software-update-banner -> main
- #52 feat/lab-control-awareness -> main   (heads-up: adds two systemd .service units — exactly the convention deviation to call out)
- #53 feature/gate1-capture-on-hrr -> feature/itl-run-itl-upgrades   (NOT main)
- #36 feature/itl-run-itl-upgrades -> main   (HELD off main for now; known glibc image-rename hazard already on #36 checklist — confirm nothing else)

Known already: #48 and #55 both touch software_update.py — advise merge order / rebase.

Claim this in Kata (kata-puyol) first with a one-line "what I'm doing" comment, then post the review to the blackboard and reply with the verdict table + NEED.
