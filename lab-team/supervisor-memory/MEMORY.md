# Memory index

## Who / environment
- [user-rashad](user-rashad.md) — ITL/systems-test engineer at Joby; does PDIF repo management; learning agent-deck
- [ai-thai-reviewer](ai-thai-reviewer.md) — "Ai" = Ai Thai, a REAL person (reviewer, Vietnam), not "AI"/artificial intelligence; don't misread her name
- [lab-pc-git-attribution](lab-pc-git-attribution.md) — lab-PC commits show as noah.brinton but are actually Rashad's; lab-automation is effectively his solo repo
- [dev-box-systest-dev01](dev-box-systest-dev01.md) — remote Ubuntu box, key-based SSH from Windows; gh authed for github.com + git.na.joby.aero; repos under ~/repos. IP DRIFTS (DHCP, no reservation) — currently 10.1.140.234 (was 10.1.141.147); Kata 6mkh
- [lab-automation-fleet](lab-automation-fleet.md) — lab-automation repo, the 5-lab/9-PC fleet, dev→push→fan-out-pull; box ssh's all 9 PCs by IP; real constraint = agent write-gate [[agent-lab-write-gate]]
- [ssh-remote-command-quoting](ssh-remote-command-quoting.md) — send remote commands to the box via a nested quoted heredoc, not a single-quoted ssh arg (apostrophes break it)

## Other repos / apps
- [ornithology-birdwatch-repo](ornithology-birdwatch-repo.md) — BirdWatch: LabVIEW propulsion-dyno test-stand app (git.na.joby.aero/Joby/Ornithology); cloned to box + orientation doc + explainer artifact
- [fcc-arp-storm-robustness-test](fcc-arp-storm-robustness-test.md) — ARP-storm tool (send_fc_arp_storm.py) for FCC non-IPv4 fix (Joby/Joby PR 66558); scitl2 FCCs real hw, static-ARP; scapy venv on maint; PR into SVOps/network_hackery TODO
- [mcl-testconductor-poe](mcl-testconductor-poe.md) — MCL (Motor Control Lab, tdl-2305906 / 10.14.45.13 / joby.testgeneral, 10.14.x); TestConductor vendored → lab-automation/MCL_TestConductor/; poe.py retired → poe_control is the single PoE module; Backdoor_GUI rebuild SHIPPED (PR #65 — multi-inverter LANscope, Custom INI; MCL lanscope binary ported to scitl1/2 + itl1 maint)
- [isic-robustness-tool](isic-robustness-tool.md) — ISIC (IP Stack Integrity Checker), the planned standard header-mangling suite per Quint+Matt Bellizi; ethsic ethertype sweep = our #1; covers L2/L3/ICMP/UDP-header, GAPS = CMessage-structured fuzz + flood/availability (our arp_storm) + switch collateral [[fcc-arp-storm-robustness-test]]

## Lab team (agents) + how I work with them
- [lab-team-conductors](lab-team-conductors.md) — the multi-conductor "lab team" (git-branch-manager + lab-pm + software-developer + tester); blackboard comms, how to add teammates
- [supervisor-role-lab-team](supervisor-role-lab-team.md) — Rashad reaches the lab-team agents THROUGH Claude (Supervisor/Architect); route / aggregate / gate
- [agent-deck-usage](agent-deck-usage.md) — tmux TUI agent orchestrator on the box; commands, gotchas, teach-as-we-go, conductor pattern
- [kata-issue-tracker](kata-issue-tracker.md) — Kata local-first issue ledger on the box (project lab-team, ws ~/lab-team/tracker); shared human+agent, MCP-wired
- [auto-watch-lab-agents](auto-watch-lab-agents.md) — FEEDBACK: after dispatching Ronaldinho/Buffon, immediately launch ~/lab-team/agent-watch.sh via Bash bg so the harness auto-notifies; chain dev→verify
- [use-dev-tester-for-build-work](use-dev-tester-for-build-work.md) — FEEDBACK: route implementation→software-developer, verification→tester; Supervisor orchestrates/gates, doesn't build solo
- [match-tooling-to-task-size](match-tooling-to-task-size.md) — FEEDBACK: don't route small/trivial/critical-path changes through the multi-agent pipeline — edit+push directly. Refines [[use-dev-tester-for-build-work]]
- [route-git-ops-to-puyol](route-git-ops-to-puyol.md) — FEEDBACK: route git branch/PR/merge-strategy work to Puyol (git-branch-manager)
- [lab-team-agents-cannot-push](lab-team-agents-cannot-push.md) — FEEDBACK: lab-team agents have a HARD tool-layer git push block; agents commit/branch, SUPERVISOR pushes over SSH + opens PRs
- [pr-link-for-review](pr-link-for-review.md) — FEEDBACK: open a REAL PR + send Rashad the link to scan BEFORE merging; if already merged, give the /compare link
- [dont-hand-edit-agent-files](dont-hand-edit-agent-files.md) — FEEDBACK: never out-of-band edit an agent's MEMORY/CLAUDE/POLICY (flagged as tampering); have the agent self-record
- [agent-lab-write-gate](agent-lab-write-gate.md) — auto-mode "Remote Shell Writes" soft-deny blocks agents' state-changing ssh; scoped autoMode.allow enables run_itl power + software_update
- [cindy-scope-is-flight-events](cindy-scope-is-flight-events.md) — FEEDBACK: Cindy = flight-events/recorder datapath + build-pipeline ONLY; don't route PoDL/VeriStand/lab-power/HVDC to her
- [no-speculative-descriptive-detail](no-speculative-descriptive-detail.md) — FEEDBACK: don't invent descriptive detail or embellish for narrative; state known facts, omit the qualifier if unsure
- [no-blind-stash-on-lab-pcs](no-blind-stash-on-lab-pcs.md) — FEEDBACK: never blind `git stash -u` on a lab PC during bring-current pulls; inspect git status+diff first; targeted stash or none
- [no-kata-tickets-for-automation-test-failures](no-kata-tickets-for-automation-test-failures.md) — FEEDBACK: lab-team doesn't manage automation results; Maldini stop auto-filing Kata for REAL-FAIL/SETUP-ABORT; keep CI-CONFIG + safety only
- [reports-dont-carry-resolved-items](reports-dont-carry-resolved-items.md) — FEEDBACK: dashboard/reports re-surface closed items as live; verify vs git/kata, fix at the source agent + republish
- [dashboard-lab-software-maestro](dashboard-lab-software-maestro.md) — Schedules-tab per-lab SW tag/USID + per-lab maestro image (lab-software.py + cron); NO amber for versioned-vs-build tags (rejected)
- [puyol-pr-first-pass-reviewer](puyol-pr-first-pass-reviewer.md) — FEEDBACK: Puyol (git-branch-manager) is the standing first-pass PR reviewer for lab-automation; dispatch via send-to-conductor, he self-records, read-and-recommend only, Supervisor verifies + merges on nod
- [conductor-shared-login-expiry](conductor-shared-login-expiry.md) — PROJECT: the 3 conductors share ONE Claude login; expiry flips all to error + agent-deck refuses restart ("races the shared token"); only Rashad can /login; lab-inventory flags it

## Dashboard + reporting
- [dashboard-edits-preauthorized](dashboard-edits-preauthorized.md) — FEEDBACK: editing/publishing the lab-team dashboard is routine pre-authorized work (scp allowlisted); just do it. Trailing "want me to?" questions are fine
- [dashboard-check-with-curl](dashboard-check-with-curl.md) — FEEDBACK: verify the :2900 dashboard with curl-over-SSH, not the in-app browser (per-site perm prompts annoy)
- [dashboard-tooling-docs](dashboard-tooling-docs.md) — dashboard "Tooling" tab + ~/lab-team/docs/*.md = home for tool/script reference docs; sim-PC custom-presets path; sim-scitl2=joby@10.1.187.64
- [conductor-report-pipeline](conductor-report-pipeline.md) — Pirlo + Puyol daily reports (fixed-schema); DURABLE PUBLISH FIX: agent writes state/*.md, cron publishes the FILE on freshness
- [conductor-sync-live-to-repo](conductor-sync-live-to-repo.md) — sync-conductor-to-repo.sh (cron :17 hourly) mirrors LIVE conductor dir→repo one-way; fix the LIVE copy or a repo-only edit reverts
- [lab-team-backup-repo](lab-team-backup-repo.md) — REF/PROJECT: lab-team stack backed up at github.com/rashad-joby/lab-team (private); REDEPLOY.md; re-snapshot crontab + kata export before a box move
- [teamcity-automation-schedule](teamcity-automation-schedule.md) — sim-PC 22:00-start/08:30-stop window (08:30 = Rashad's manual time; morning-down EXPECTED); Maldini report cadence. scitl2 start MOVED to 00:00 (2026-12-02)
- [lab-scheduler-gui](lab-scheduler-gui.md) — PROJECT: scheduler_gui.py sim-PC tkinter GUI to enable/disable + re-time the automation-window + flight-config crontab jobs (surgical cron rewrite, both crontabs via sudo + sim→maint ssh, human-readable agenda); PR #71 MERGED (squash 90cb799) + fanned out fleet-wide
- [scitl2-flight-config-reload-schedule](scitl2-flight-config-reload-schedule.md) — SCITL2 twice-daily flight-config reload (21:00 inhabited / 08:40 remote, Mon-Fri, ESC+FCC+MDC, power-cycle) via maint crontab; cron not systemd (Linger=no)
- [enable-nightly-automation-agent](enable-nightly-automation-agent.md) — REF: enable/disable a lab's nightly agent = (un)comment root crontab start/stop lines on the SIM PC; scitl1=10.1.186.64 / scitl2=10.1.187.64
- [busy-idle-retired](busy-idle-retired.md) — PROJECT: BUSY/IDLE lab-status RETIRED team-wide (2026-10-01); coordinate via live agent state + reservations; don't reintroduce
- [lab-inventory-anti-sprawl-registry](lab-inventory-anti-sprawl-registry.md) — PROJECT: lab-inventory.py sweeps fleet crons/systemd/docker/venv + conductor health; flags convention deviations + DRIFT (new/orphaned vs --seed baseline); SHIPPED (hourly cron + dashboard tab); PR-review gate = check_conventions.py (PR #64, Puyol+Supervisor run it)
- [lab-control-watch-deployment](lab-control-watch-deployment.md) — PROJECT: #52 lab_control_watch — sim "lab in use" banner LIVE on scitl1/scitl2/itl1 (remote-control only); #60 keeps it on top; #62 ESC detect via fping. MAINT fans-low RETIRED (unworkable: mode_2e ESCs container-internal, maestro repo off-limits)

## software_update / run_itl / loading
- [vsc-two-set-stale-load-bug](vsc-two-set-stale-load-bug.md) — RESOLVED 2026-11-03 (PR #45, Kata 3v8f): VSC two-set stale-load; fix = VscChangeoverWatch (all-6 drop→return) + per-set USID check; on main + ops branch; documented in dashboard Tooling
- [mode-auto-adapt-feature](mode-auto-adapt-feature.md) — REF: software_update mode auto-adapt (2e/4c + inhabited/remote borrow) shipped 2026-10-16; VSCG+radios load in AIR; droop = sim battery; +PR #21 gates
- [itl-software-update-project](itl-software-update-project.md) — PROJECT: bring the ITL onto software_update.py; thin orchestrator + shared engine; pending emulator_ips.txt / HRR
- [run-itl-script](run-itl-script.md) — run_itl.py (ITL bring-up/shutdown launcher); ITL vs SCITL2 diffs (BCDM, reset order, PSU dwell); doc run_itl_tables.md
- [itl-run-itl-gates-project](itl-run-itl-gates-project.md) — PROJECT: run_itl ITL operator-gate automation (PR #36); gate-1 12V+BMS, gate-2 ESC ping-down; FAIL-SAFE; deploy-day validation items
- [itl-auto-deploy-on-0v](itl-auto-deploy-on-0v.md) — one-shot box cron: ff-pull run_itl on both ITL PCs next time ITL reads 0V (deployed-flag guarded, no-stash, self-disarms)
- [sim-daemon-version-switch](sim-daemon-version-switch.md) — REF/PROJECT: a build needing a different sim-daemon version breaks sim_update; manual fix MDC-FIRST then sim host; auto-switch fix in progress
- [joby-paths-resolver](joby-paths-resolver.md) — REF: joby_paths.py canonical Joby-monorepo path resolver (PR #33); ~/Joby vs ~/Joby/Joby two-layout; honors $JOBY_DIR else detects + fails loud
- [usid-unknown-ok-for-tc-buildid](usid-unknown-ok-for-tc-buildid.md) — REF: a tc-buildid-* loaded build legitimately has unknown USID (don't flag); mcl OFF/unreachable is normal
- [actdiscover-hrr-version-reporting](actdiscover-hrr-version-reporting.md) — REF: "HRRs old in act discover" = reporting artifact; HRR version = loaded kubectl tag IF HRRPASS in env else FSDR self-report; fixed via load_dotenv
- [ams-update-reports-local-vft](ams-update-reports-local-vft.md) — REF: ams-update "VFT Software" = LOCAL bridge (localhost:20002) version, not the remote server; fix = activate 6.x config + vft served restart -sim
- [ams-vault-token-workflow](ams-vault-token-workflow.md) — ams-update Jira Vault token (4 AMS labs + asset IDs); one-login fan-out refresh script; lab-pm monthly prompt; refresh when expired
- [ams-update-act-version-resources-root](ams-update-act-version-resources-root.md) — ams-update config comes from the ~/automation HOME CHECKOUT (--resources-root default, drifts stale, must git-pull), NOT the pip bundle; act version = `act --version` on the MAINT PC inside remote_venv=itl_venv (#4506/2.2.0), else stale pipx ~/.local/bin/act; 2026-12-02 fleet 2.2.0 upgrade + run; critl delta_lake_io OPEN

## PDIF
- [pdif-skill-project](pdif-skill-project.md) — the pdif-repo-management Claude skill we built + key PDIF domain facts + the safe write command
- [pdif-get-type-and-creds](pdif-get-type-and-creds.md) — REF: PDIF GET gotchas (PdifType exact match, empty-username env-token bypass, scripted-GET hides prompt, Tilt-only Secondary LUTs)

## Lab hardware / network / investigations
- [scitl2-tv-wall-color](scitl2-tv-wall-color.md) — REF: sim-scitl2 3× Samsung TV wall; identical EDID → colord 1-device collapse → sepia/blue color mismatch + unreliable arrange; fix = disable colord Samsung device + re-login (native/uniform)
- [aruba-switch-config-scitl](aruba-switch-config-scitl.md) — REF: ArubaOS-Switch VLAN-edit gotcha (use vlan-context) + scitl FI-box ports + MDC data-trunk layout
- [lab-device-ip-map](lab-device-ip-map.md) — REF: verified Appendix-B device IP map (SCITL1/2/CRITL/ITL1); per-lab octets, non-obvious IDs (.151-.156=HV FI boxes, .180/.181=Magewell, .185+=Ubuntu HE, CRITL switch=.3, ITL VFT on 10.21.128.24), how verified
- [config-snapshot-pipeline](config-snapshot-pipeline.md) — orphan config-snapshots branch (switch+netplan, redacted) + ALLOW_PUSH gate; daily cron 04:30; coverage LLDP-verified complete 2026-10-21
- [nm-air-jail-vlan-conflict](nm-air-jail-vlan-conflict.md) — PROJECT: NetworkManager hijacks air -jail VLANs on maint PCs → air mode fails after reboot; fix = nmcli device set <if> managed no (ticket hqvm)
- [lab-power-veristand-flag](lab-power-veristand-flag.md) — REF: VeriStand undeployed → /webservice/data serves STALE voltages; use the `deployed` flag not the timestamp; dashboard hides stale V
- [timesync-lru-investigation](timesync-lru-investigation.md) — LRU PPS time-sync accuracy test on scitl1 (WaveForms + Digital Discovery); parked with a clean 100 kHz baseline; open Qs for Kyle/Richie
- [itl-flight-events-hrr-investigation](itl-flight-events-hrr-investigation.md) — PARKED: ITL AIR recorder doesn't record VFT Flight Events; root = poe_control radios no-op (switch-name bug); RF hop still dead; open for Cindy
- [itl-stage3-prop-gain-recovery](itl-stage3-prop-gain-recovery.md) — PROJECT: recovering the latest itl_prop_gain_half.py via VS Code local-history; staged on maint-itl1, pending zijun + commit
- [sim-pc-nic-rename-flight-critical](sim-pc-nic-rename-flight-critical.md) — REF/RECURRING: sim-PC reboot re-enumerates the igb NIC (enp131s0fX→enp130s0fX) → FlightCriticalNetwork Blue/Green "interface not found" → sim won't launch; fix = remap /var/lib/sim-daemon/network_interface_assigments.json
- [scitl1-fc-network-bringup-race](scitl1-fc-network-bringup-race.md) — SCITL1 multihost MDC flight-critical NICs (mdc1 .67 enp5s0f0/f1, mdc2 .68 enp3s0f0/f1) flaky on power-cycle → configure_simulations aborts "interface DOWN"; carrier race not cable/rename; mdc2 enp3s0f0 Blue worst; fix = carrier-wait before configure
- [ea-psu-floating-low-is-benign](ea-psu-floating-low-is-benign.md) — FEEDBACK: EA PSU floating low no-load V (green LED, erratic 1-12V) = fine/recovered, NOT a fault; GUI reset to red is optional cosmetic; don't use alarming language; prove health by commanding it while floating
- [psu-portwatch-mapping](psu-portwatch-mapping.md) — power-supply switch-port/IP/MAC map (scitl1 1/3-6, scitl2+critl 1/5-8; .128-.131 block; OUI 8c:1f:64) + psu-portwatch.py flap monitor (cron */15); Kata b7yd (PSU ports flap, replug-to-recover)
- [veristand-webservice-fullform-podl](veristand-webservice-fullform-podl.md) — VeriStand /webservice/post is FULL-FORM (omitted fields reset); PoDL write-keys esc1-6_podl_fi + podl_fi_config words; psu_watchdog nudge was wiping PoDL every flap → fix PR #69 (last-known-good _PODL_ cache)

## S4SYSV analytics
- [s4sysv-holistic-status](s4sysv-holistic-status.md) — PROJECT: holistic S4SYSV status (Kata jqs1); SQLite store + rollup + coverage + USID enrich; dashboard subtab :2900 + Datasette :2901
- [s4sysv-classification-readiness](s4sysv-classification-readiness.md) — REF: test-classification + feature-clean/readiness model (classes, fault lifecycle P0-P5, readiness 3-tier); Ronaldinho owns the classifier
- [s4sysv-dashboard-dm-shipped](s4sysv-dashboard-dm-shipped.md) — PROJECT: Slack morning-DM (cron 25 8) + dashboard redesign (3-bar funnel) + run-level last_night counts; open Kata c8js reconcile
- [s4sysv-databricks-export](s4sysv-databricks-export.md) — PROJECT: export to Databricks main.system_test; 4-table mockup (Ai-approved); per-lab telemetry + box-central S4SYSV; creds on SIM PCs; writer building (feat/databricks-s4sysv-writer); human-convention names via boundary alias
- [s4sysv-block-v5](s4sysv-block-v5.md) — FEEDBACK: exclude v5 (s4tc-v5-*) builds from the S4SYSV analytics (dashboard+pipeline) for now; keep the dataset to v3+v4; toggleable
- [hum-automation-page](hum-automation-page.md) — PROJECT: add an "Automation" page to Ai Thai's system-test-hum Databricks webapp (Fly UI, cloned on box) mirroring our dashboard; MUST use our glossary (critical-scenarios-clean not raw TeamCity pass); DECIDED Option B = box publishes new s4sysv_build_verdicts table, page reads it; spec artifact; next = build the verdicts writer
- [adrian-import-hyperlink-dataonly](adrian-import-hyperlink-dataonly.md) — REF: adrian_import.py must load xlsx with data_only=True (newer tabs wrap cells in =HYPERLINK → false fails); fix line 68
- [sig11-cmessage-decoder-crash](sig11-cmessage-decoder-crash.md) — PROJECT: "Signal 11" = cmessage_decoder SIGSEGV decoding fault-state BIT Reports on SCITL2 (not critl); known since Aug 2026 (Adrián's Signal_11 tab), scored as Passes → inflates critical-clean, never a test failure; our TOOL_CRASH mode (PR #6, live 2026-11-10) tracks it
- [hotcontrolsurfacemotor-emulator-cbit](hotcontrolsurfacemotor-emulator-cbit.md) — PROJECT: #1 live automation "failure" (toolQualifiedConditionChecker / HotControlSurfaceMotor cBIT) = known control-surface-EMULATOR bug S4TC-95271 (HE team, Rashad filed), concentrated in full_system_ci; + shipped dashboard suite_breakdown column (s4sysv/fsci/saas/setup/other)
