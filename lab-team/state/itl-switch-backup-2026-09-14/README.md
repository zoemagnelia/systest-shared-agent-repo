# ITL switch running-config backup — 2026-09-14

Fresh, read-only `show running-config` pull taken 2026-09-14 15:07:57 -0700 via the
sanctioned `~/lab-team/config-snapshot-pull.sh` (CONFIG_SNAPSHOT_SKIP_PUSH=1, no push).
Also committed (local-only, not pushed) as config-snapshots branch commit `095611f`
(worktree: ~/lab-team/config-snapshots-wt).

- swnet01-itl1_2026-09-14T15-07-57-0700.cfg — CHANGED vs the prior committed snapshot
  (commit b00c6c7): interfaces 1/26,1/27,1/28,1/31,1/37,1/38,2/43,2/44,2/45 lost their
  "no power-over-ethernet" line (PoE now enabled where it was explicitly disabled).
  Ports 1/27-1/28 are untagged members of vlan 651 (netA-blue-ground).
- swnet07-itl1_2026-09-14T15-07-57-0700.cfg — UNCHANGED vs commit b00c6c7 (byte-identical).

Rollback reference: commit `b00c6c7` (config-snapshots branch, local repo at
~/repos/git.na.joby.aero/lab-automation via the worktree above) is the last-known-good
committed snapshot for both files, predating today's diagnostic pull. No switch config
was changed by this backup process — read-only pull only.
