# PR #52 lab-control-awareness — required changes before merge (from Supervisor, relaying Rashad)

Rashad ruled: ACCEPT the systemd daemon (it's a legit continuous /proc watcher, not a
periodic task), but it must move onto the repo venv and drop full-root before it can merge.
Branch: feat/lab-control-awareness. Files: scheduler/systemd/lab-control-watch-sim.service
and scheduler/systemd/lab-control-watch-maint.service. Work in your dev-sandbox worktree.

Two required changes (both units):
1. **Venv interpreter.** Change ExecStart from /usr/bin/python3 to the repo venv's python3
   (sim role runs as joby -> /home/joby/venvs/itl_venv/bin/python3). Confirm the correct venv
   path for the maint role's host/user and use that; if no venv exists there, say so in your
   report rather than guessing.
2. **Narrow privileges off full root.** The daemon only needs to read other users'
   /proc/<pid>/environ, which requires CAP_SYS_PTRACE, NOT full root. Preferred: run as a
   non-root user with
     AmbientCapabilities=CAP_SYS_PTRACE
     CapabilityBoundingSet=CAP_SYS_PTRACE
     NoNewPrivileges=true
   plus the existing Nice/IO/Memory limits, and add ProtectSystem=strict + ProtectHome=read-only
   if the watcher doesn't need to write under /home (it logs to LAB_CONTROL_LOG — allow that path
   via ReadWritePaths). If running non-root genuinely breaks something it needs root for (e.g. the
   GUI banner must be the joby desktop user), then KEEP root but still add
   CapabilityBoundingSet (drop all caps except what's needed) + NoNewPrivileges + ProtectSystem,
   and DOCUMENT precisely why root is required in the unit header and the scheduler README.
   Pick whichever actually works; verify with `systemd-analyze verify <unit>`.
3. Update scheduler/systemd install notes / README to match.

Do NOT deploy or enable on any lab — these stay hand-install only. Commit to the branch
(you can't push; the Supervisor pushes). Claim it in Kata (kata-ronaldinho) first. When done,
reply with: what you changed, the `systemd-analyze verify` result, and whether non-root worked
or root was retained (with the documented reason). Then it goes to Buffon to verify and back to
me to push + merge on Rashad's nod.
