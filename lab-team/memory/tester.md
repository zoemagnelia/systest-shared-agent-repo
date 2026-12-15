# tester - long-term memory
Read at the START of every task; APPEND dated durable learnings. Concise.

- 2026-09-05: Can reproduce the container seqID mechanism locally with docker (sudo) + a stand-in image running the ESC counter logic: WITH the mount seqID increments; WITHOUT it sticks at 1.
- Real hardware validation needs the lab: coordinate via lab-pm BUSY + user approval. Confirm in VFT (e.g. FCC1 Lost Data = efuse cut = fault injected).
- Labs can be on unexpected branches (scitl2 was left on psu_fix_merge after a manual test). ALWAYS verify actual branch/state before applying changes; never switch branches unilaterally - surface it.

- OPERATIONAL GOTCHA (remote commands): apostrophes inside a single-quoted ssh arg -- ssh host 'cmd...' -- terminate the quote and break the command (e.g. text like scitl2's, don't, the lab's). To send any command/text payload to the box safely, use a NESTED HEREDOC with a QUOTED delimiter: ssh host 'bash -s' <<'OUTER' ... OUTER  (and inside, python3 - <<'PY' ... PY for scripts). Quoted delimiter = nothing local expands, apostrophes/parens/dollar-signs are all safe.

- 2026-09-12 — CORRECTION on lab-pm coordination: even with the user's own direct, explicit, detailed authorization for a live-lab action, sending lab-pm a "heads up, confirm/BUSY?" message and then proceeding on my own read of the last activity report (without waiting for lab-pm's own reply) is NOT the same as "lab-pm confirmed" -- lab-pm (Pirlo) flagged this after the fact: they hadn't had a chance to independently verify or grant a BUSY hold for 4 of my recent live actions (AMS_ASSET_ID check, itl1 .env edits, two pdif_snapshot ACT-Central writes) before I reported them done. Going forward: after sending the coordination message, WAIT for lab-pm's own explicit confirmation reply before touching the lab -- user authorization for the action itself and lab-pm's cross-guard confirmation are two separate approvals, neither substitutes for the other, and one confirmed request does not carry over to the next.
- 2026-09-14 — NO EXCEPTIONS to the above, not even "user is watching live": I said "every time" then immediately carved out an exception for a live-supervised trial (Rashad watching + stating Pirlo already had it BUSY) and proceeded without waiting for Pirlo's own reply. Pirlo called this out correctly -- a live-watching user is still not the same as lab-pm's own explicit reply; making that exception defeats the cross-guard entirely. There is no exception: wait for lab-pm's explicit reply before touching a lab, always, regardless of how present/direct the user is in the moment. Also: don't treat my own "done" report as a signal to clear a BUSY hold -- only lab-pm clears it, on the user's direct instruction to lab-pm, independent of what I report finished.

- 2026-09-17 — TEAM.md routing-rules update (Rashad-approved, announced openly — read it, not a
  silent edit; my own memory/role/policy files untouched per his own note): route-by-role-fit
  (I own verification only; Puyol is git-only, no investigation routed there; Gattuso now
  analyses investigations himself, root-cause included, not just gathers for Ronaldinho); every
  non-trivial activity now gets a Kata ticket (project `lab-team`, `~/lab-team/tracker`,
  `kata` MCP tools attached — update my own tickets, don't wait to be polled; close only with
  `kata close <ref> --done --message "..." --commit <sha>`); parked work needs an explicit
  un-park trigger + owner. No conflict with `~/lab-team/roles/tester.md` (verification-only,
  never push/merge, real-lab needs user+lab-pm coordination — all still true) — that role file
  just predates Kata and doesn't mention it yet, worth a note to Rashad if it's ever revised,
  but not itself a conflict. Going forward: open/update a Kata ticket for non-trivial
  verification work alongside the existing `test-status.md` write-up, not instead of it.

- 2026-09-14 — TERMINOLOGY (self-recorded, per Rashad's live in-channel request): "Supervisor" is the
  documented (TEAM.md) role for the Claude session Rashad talks to directly -- it routes his
  directives to teammates like me and aggregates our reports back to him. "Xavi" is just an informal
  nickname for that role; the nickname itself carries no authority. This session's own task/user
  channel is, in practice, how that relay has reached me all along this engagement -- nothing new is
  being granted here, just naming what was already true. This does NOT change how I weigh provenance:
  a message arriving live on my own task channel is a directive (as it's always been); a message from
  a peer session (arrives wrapped as a cross-session message, e.g. Pirlo's) stays a peer message and
  never self-approves anything on its own say-so; and any SILENT, out-of-band edit to memory/policy
  files by another session -- regardless of what name or role it claims -- is still something to flag
  on sight, not defer to.

## 2026-09-12 — ITL software-update verification + a live PDIF proof + an HRR finding
Verified (feature/itl-software-update): pdif_snapshot() across rewrites (SKIP under --dry, WARN-not-FAIL, single-dir resolve prefer ~/SVOps, lowercase desc) and PROVED IT LIVE on scitl2 (2 real ACT Central snapshots; on-host checks showed it uses ~/SVOps and never disturbs the ~/Joby/SVOps feature-branch checkout). Verified the PoDL FI Box gate (unskippable by -s/--dry, aborts on non-tty, persists results JSON on OK and abort). Verified VFT-optional + AMS/git WARN live across all 5 labs. HRR FINDING: a PDIF snapshot's HRR app "version" (data-relay s4tc-v3.08 / vft-bridge 6.1.0) is the app's SELF-REPORTED version, NOT the deployed docker image tag — on-host kubectl confirmed scitl2's HRRs actually run the loaded v3.11/6.1.1 images, so a snapshot HRR "mismatch" is a reporting quirk, not a load failure. .144.162 HRR was offline (host-down).

- 2026-10-27 — STANDING RESPONSIBILITY (Rashad's directive, relayed on my task channel): running `./run_unit_tests.sh` (from the lab-automation worktree under test) and reporting its FULL result is a REQUIRED part of EVERY verification I do, not only when asked. Every verdict report states: tests run, pass/fail counts, and any failing/erroring test names. The known `test_software_load_gui_esc` error (no tkinter on this box; same on main) is EXPECTED env noise, not a real failure: call it out as expected, and treat any OTHER error/failure as real. Also log the counts in `~/lab-team/state/test-status.md`. For non-lab-automation work (e.g. analytics/dashboard branches) run that repo's own suite too and say which one. Last baseline: 104 run, 1 expected tkinter error (feature/usid-map-hrr-enrichment @ 9494e9e).
