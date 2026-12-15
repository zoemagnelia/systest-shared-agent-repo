# lab-activity.md — updated 2026-12-13 21:30 PST by lab-project-manager (data: 12-13 21:30 gather; scheduler prompt mislabeled 12-13 20:35/21:35)
[STATUS] Lab Activity - 2026-12-13 21:30 PST

## Δ Since last report (prev written 12-09 21:30)
- **⚠ RE-GATE scitl2 — teamcity ACTIVE again (procs=4) → RESERVED.** scitl2 was `failed`/OFF/FREE on 12-09 (3 reads); as of **12-13 21:30 it is ACTIVE = reserved/in-use** again — the flapping we flagged. **git-branch-manager's `hot_keys_config.yaml` commit-or-revert must RE-DEFER** — scitl2 is NOT free right now. (Messaged git-branch-manager directly this cycle.)
- **🔌 critl UNREACHABLE** (SSH refused on 10.29.96.64 + .202) — SW/VFT/AMS unreadable this cycle. Correlates with critl teamcity reserved/busy (git-branch-manager live probe: critl pair unreachable 2nd+ cycle). Treating as reserved, not a fault; re-read when its run ends.
- **scitl1 SW rolled** `s4tc-v3.13.01` → **`s4tc-v5-b075`** (v5 line, new USID `26b2f9d9`). scitl2/itl1 hold `s4tc-v3.13.02`; mcl holds `s4tc-v5-b083`.
- **AMS worse-diverged — now 3 distinct accessors.** scitl1 individually refreshed → **29d** (new acc `gDttR7x7`, was EXPIRED on 12-09); scitl2 **25d** (`XxYDaKSu`), itl1 **25d** (`vuKVXiAy`); **critl EXPIRED/MISSING** (+ unreachable). Three accessors = three separate manual logins; still not unified (NEED #1).
- Tickets 45→**46** open (+1), 0 closed. ENV drift 65→**60** (−5). Aging set unchanged (now 86–87d).

## Fleet status
| Lab | Loaded SW | VFT | Top issue |
|---|---|---|---|
| scitl1 | `s4tc-v5-b075` (USID 26b2f9d9) | vft-6.2.1 | SW rolled to v5 line; AMS refreshed 29d but on its own accessor (diverged) |
| scitl2 | `s4tc-v3.13.02` (USID ebd59c30) | vft-6.2.1 | **teamcity ACTIVE → RESERVED again** (re-gates hot_keys op); AMS 25d |
| critl | unreachable (SSH refused) | unreachable | **UNREACHABLE = reserved/busy**; AMS EXPIRED/MISSING; re-read when run ends |
| itl1 | `s4tc-v3.13.02` (USID ebd59c30) | vft-6.1.3 | `.env` gaps (SWITCH_PASS + SW_UPDATE_* + VAULT_ADDR); AMS 25d (diverged) |
| mcl | `s4tc-v5-b083` (USID unknown) | vft-6.1.3 | SW tag holds since 12-09 — confirm intended load on no-redundancy PC (git-bm NEED #3) |

## Fleet metrics
| Metric | Today | Prev (12-09) | Δ |
|---|---|---|---|
| ENV drift issues | 60 | 65 | −5 |
| AMS Vault (days left) | scitl1 29d / scitl2 25d / itl1 25d / **critl EXPIRED** — **3-way DIVERGED** | 2/4 fresh, 2 EXPIRED | scitl1 refreshed; still diverged + critl expired |
| Open tickets | 46 | 45 | +1 |
| Closed today | 0 | 0 | 0 |

⚠ **AMS Vault — refresh DUE (3-way divergence + critl EXPIRED).** scitl1/scitl2/itl1 are on **three different accessors** (`gDttR7x7`/`XxYDaKSu`/`vuKVXiAy`) from separate manual logins; critl is EXPIRED/MISSING (and currently unreachable). Run `~/lab-team/refresh-ams-tokens.sh` on the box (one interactive LDAP login; fans one shared ~30-day token to all 4 and re-unifies the accessors). **critl must be reachable for its token to be fanned** — re-run once critl's reservation ends if it's still unreachable at refresh time. Only Rashad can run it (LDAP password); I never enter credentials.

## Schedule
No baseline drift. scitl2 teamcity active at 21:30 (within/near its 22:00–08:30 window); scitl1/itl1 OFF; critl unreachable (reserved). Full schedule: dashboard Schedules tab.

## Lab state (git-branch-manager guard)
| Lab | Automation state | Reservation |
|---|---|---|
| scitl1 | OFF | free |
| scitl2 | **ARMED/RUNNING** (teamcity active, procs=4) | **reserved/in-use — RE-GATE: hot_keys op must re-defer** |
| critl | ARMED/RUNNING (unreachable = reserved/busy) | reserved/in-use (automation) |
| itl1 | OFF | free |
| mcl | OFF (no teamcity window) | free, but note hands-on SW load `s4tc-v5-b083` still dirty |

## Aging tickets
| short_id | age (days) | owner | title |
|---|---|---|---|
| f3mw | 87 | Pirlo | env-consistency-check (section F) shows stale results — itl1 |
| fwtp | 87 | Pirlo | 33 stray/duplicate .env files flagged by env-consistency-check |
| qc9h | 87 | Rashad | Improve the .env config system (stale/contradictory SW_UPDATE_*) |
| ss31 | 87 | Pep | VFT does not show tuning parameters whose names embed an unsigned int |
| pzax | 87 | Rashad | MDC netplan monitoring blocked: fan-out opt-in, sudo -n fails |
| jxtx | 87 | Gattuso | mdc2-critl has an ACTIVE NetworkManager-written netplan |
| rtbb | 86 | Gattuso | ESC/BCDM CBIT reset fails with exit 1 during turn-on housekeeping |
| bt06 | 86 | Ronaldinho | podl_launcher_client after-read fail-open: no alarm on failure |

Recommend: the `.env`-hygiene trio (`fwtp`, `f3mw`, `qc9h`) is one root cause — the −5 ENV-drift improvement this cycle suggests cleanup is progressing; push for a single owner-driven close once drift hits zero rather than three nudges. `pzax`/`jxtx` (MDC netplan) are real standing cross-team work (status nudge). `rtbb`/`bt06` are genuine open defects needing owner progress.

## NEED
1. **⚠ RE-GATE scitl2 to git-branch-manager — scitl2 is RESERVED again (teamcity active 12-13 21:30).** The hot_keys commit-or-revert they had queued on your go must re-defer until scitl2 frees. Relayed directly this cycle; no action needed from you unless you want to override.
2. **⚠ AMS Vault re-unify (run `~/lab-team/refresh-ams-tokens.sh`).** 3-way accessor divergence + critl EXPIRED. One LDAP login re-unifies all 4; re-run after critl is reachable if it's still busy at refresh time. Highest-priority maintenance item.
3. **mcl SW tag `s4tc-v5-b083` — confirm intended load** (no-redundancy PC; holds since 12-09). git-branch-manager holds mcl git ops pending this (their NEED #3) + wants `load_software.py` banked.
4. **itl1 `.env` gaps** — missing `SWITCH_PASS` + `SW_UPDATE_*` + `VAULT_ADDR` (3/4 labs have them). Flag only — `.env` edits are human-approved; I never edit them.
5. Standing git-branch-manager asks carry forward (branch prune, sim-itl1 `run_itl.py` intent, itl1 Backdoor-launcher WIP diagnostic) — all approval-gated on your go; see git-fleet.md.
