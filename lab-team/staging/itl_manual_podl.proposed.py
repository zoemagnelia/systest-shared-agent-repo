#!/usr/bin/env python3
"""
itl_software_update.py — two-phase software-update orchestrator for itl1.

itl1 is inhabited-only (no -p/--pilot-config here — pilot_config is fixed to
'inhabited') and runs its LRU loads in two runbook phases instead of iterating
every hardware group in YAML file order the way software_update.py's generic
main() loop does:

  Phase 1 — Emulators (PoDL = All Emulated): emulator_zynq,
    quad_inverter_emulator_zynq, vehicle_sensor_emu, aircraft_lru_zynq,
    quad_inverter_lru_zynq.
  Phase 2 — Real LRUs (PoDL = mode4c): radio_lru_zynq, fcc_lru_zynq,
    real_aircraft_lru_zynq, ecc_lru_zynq, bcdm_lru_zynq, mission_display,
    ethernet_switch_computer.

This file is a thin, LINEAR orchestrator on top of the shared engine in
software_update.py — it does not duplicate the engine (act loading, ESC
verification, HRR update, results/logging plumbing all come from there). The
only genuinely new logic here is: the two-phase group ordering + PoDL swap
(emulated vs. mode4c) between them, and load_group() (a faithful, itl1-scoped
replica of main()'s per-group load loop — see load_group()'s docstring for why
this is a replica rather than an extracted shared helper).

Run modes mirror software_update.py: interactive by default (confirm() before
each load), --skip-confirmation/-y for unattended runs, --dry for a dry run of
the act loads themselves (load_zynq(dry_run=True); ESC/HRR loads are
ping-checked instead of loaded — see each phase's `if args.dry_run` branch).
PoDL routing (podl_launcher_client) and the per-phase ping-waits (wait_for_ping)
run for REAL even under --dry — they're preconditions for an accurate dry-load
and self-restore the lab either way — so --dry is meant to run on the real
itl1 maint PC, not purely locally: a purely-local run (no lab reachable) will
still make real podl_launcher_client/VeriStand calls and block on the
Phase 1/2 ping-waits (up to 45s each) before the (harmless, still-dry) act
loads themselves run.

Example:
  ./itl_software_update.py -t s4tc-v3-b278 -v vft-5.4.3 --dry -y
"""

import argparse
import os
import re
import subprocess
import sys
import time
from datetime import datetime

import yaml

from software_update import (
    REPO_DIR,
    FAILURE_STRINGS,
    SAFE_RTOS_MAJOR_VERSIONS,
    ESC_SWITCH_IPS,
    Results,
    setup_logging,
    section,
    info,
    status_line,
    field,
    confirm,
    print_podl_numbers,
    lab_is_powered,
    capture,
    load_zynq,
    wait_for_ping,
    parse_lru_ip_groups,          # itl1's own Phase1/Phase2/... groups (emulator_ips.txt)
    podl_launcher_client,          # re-exported from podl_launcher_client_fn_scitl
    load_hardware_config,
    verify_and_repair_escs,
    reboot_hrrs,
    get_hrr_hosts,
    pdif_snapshot,
    resolve_snapshot_tag,          # noqa: F401  (used internally by pdif_snapshot; not called directly here)
    resolve_vft_tag,
    run_remote_ams_update,
    generate_git_status_report,    # re-exported from git_status_report.generate_report
    ams_failure_excerpt,
    print_ams_failure_hint,
    hrr_update_failed,
    hrr_failure_excerpt,
    check_podl_energise_result,
    get_software_version_numbers,
    format_act_load_retry_cmd,
    expand_lru_filters,            # noqa: F401  (requested import; load_zynq/format_act_load_retry_cmd already expand internally — not called directly here)
    group_header,
    print_group_details,
    ping_step,
    log_only,
    summarize_live_output,
    display_path,
    format_duration,
    format_fields,
)

LAB_NAME = "itl1"
PILOT_CONFIG = "inhabited"

# ── Runbook phase → hardware-group order (explicit, not YAML file order) ─────
PHASE1 = [
    "emulator_zynq",
    "quad_inverter_emulator_zynq",
    "vehicle_sensor_emu",
    "aircraft_lru_zynq",
    "quad_inverter_lru_zynq",
]
PHASE2 = [
    "radio_lru_zynq",
    "fcc_lru_zynq",
    "real_aircraft_lru_zynq",
    "ecc_lru_zynq",
    "bcdm_lru_zynq",
    "mission_display",
    "ethernet_switch_computer",
]

# ── PoDL esc-dict mapping (podl_fi_config.yaml's b1/b2/b3/g1/g2/g3 -> esc1..esc6) ─
_ESC_TO_SUFFIX = {
    "esc1_podl_fi": "b1", "esc2_podl_fi": "b2", "esc3_podl_fi": "b3",
    "esc4_podl_fi": "g1", "esc5_podl_fi": "g2", "esc6_podl_fi": "g3",
}


def build_esc_podl_data(podl_fi_cfg, key_prefix):
    """Build a podl_launcher_client()-ready esc1_podl_fi..esc6_podl_fi dict from
    lab_configs/itl1/podl_fi_config.yaml's `<key_prefix>_{b1,b2,b3,g1,g2,g3}` keys
    (key_prefix is 'jewell_data_emulated' or 'jewell_data_mode4c')."""
    return {esc_key: podl_fi_cfg[f"{key_prefix}_{suffix}"]
            for esc_key, suffix in _ESC_TO_SUFFIX.items()}


def podl_settle_delay(seconds=30, reason=""):
    """Annunciated fixed wait after a PoDL push, giving the FI box time to
    settle before the phase is marked done (the box lags on a change; not
    waiting can leave LRUs mid-transition). Prints a countdown every 5s so the
    wait is visible, not a silent hang. Runs in all modes -- the PoDL push is
    real even under --dry, so the settle is too."""
    tail = f" ({reason})" if reason else ""
    info(f"Letting the PoDL box settle for {seconds}s{tail}...")
    remaining = seconds
    while remaining > 0:
        step = 5 if remaining >= 5 else remaining
        time.sleep(step)
        remaining -= step
        if remaining > 0:
            info(f"  ... {remaining}s remaining")
    info("  settle complete.")


# ══════════════════════════════════════════════════════════════════════════════
#  Argument parsing (mirrors software_update.py's semantics; no -p — itl1 is
#  inhabited-only)
# ══════════════════════════════════════════════════════════════════════════════
def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Two-phase software-update orchestrator for itl1 (inhabited-only).")
    parser.add_argument('-t', '--build-tag', required=True, dest='build_tag',
                         help='Specify a TeamCity build tag')
    parser.add_argument('-v', '--vft-bridge-tag', default=None, dest='vft_tag',
                         help='Specify the VFT Bridge image tag for HRR update (e.g. vft-5.4 or '
                              'vft-5.4.1). Optional: if omitted, auto-derives from itl1\'s VFT server.')
    parser.add_argument('-d', '--dry', action='store_true', dest='dry_run',
                         help="Dry run: skip PoDL/ESC/HRR real actions, dry-load LRUs via the act "
                              "loader, and ping instead of load/wait everywhere else")
    parser.add_argument('-s', '--skip-confirmation', '-y', '--yes', action='store_true', dest='skip_conf',
                         help='Skip all confirmation prompts (non-interactive)')
    parser.add_argument('-r', '--rtos', default='safe', dest='rtos',
                         help='Select safe|free RTOS builds for aircraft LRU load (default: safe)')
    parser.add_argument('--manual-podl', action='store_true', dest='manual_podl',
                         help='Do NOT drive the PoDL FI Box automatically. Instead, print the PoDL '
                              'numbers for each phase and pause for the operator to set the box BY '
                              'HAND, then continue. Lets the rest of the run (act loads, pings, HRR, '
                              'ams) be exercised while the automated PoDL path is still being brought '
                              'up. The manual pauses are unskippable (ignore -s/--yes).')

    args = parser.parse_args()

    # vft_tag validation happens in main(), once the -v > SW_UPDATE_VFT_TAG > auto-derive
    # precedence has been applied -- an explicitly-given tag is validated there too.
    return args


# ══════════════════════════════════════════════════════════════════════════════
#  Per-group load (faithful replica of software_update.py main()'s per-group
#  load loop, scoped to what itl1 actually needs)
# ══════════════════════════════════════════════════════════════════════════════
def load_group(hardware, name, index, total, args, results, major_version):
    """Load one hardware group from `hardware[name]`, mirroring
    software_update.py main()'s per-group load behavior: build_name ->
    build_name_safe swap (v2+, rtos=='safe', group actually has a safe variant),
    the two confirm() gates, format_act_load_retry_cmd() for the human-readable
    retry command, load_zynq() (honors --dry), and Results.scan()/FAILURE_STRINGS
    checking. ESC gets esc_parallel=3 and, on a real (non-dry) load, a
    verify_and_repair_escs() pass right after — same as main().

    This is a REPLICA, not an extraction into a shared load_lru_group() helper.
    main()'s loop also carries VSC PoDL power-on sequencing and a v1-era Linux
    mission_display load path that don't apply to itl1 (the VSC branch is
    already gated `lab_name != 'itl1'` in main() itself; the v1 Linux path needs
    extra TeamCity/docker helpers this file intentionally doesn't import — see
    the module docstring / handoff notes) and a radio_lru_zynq maint/air
    network-mode wrap that main() DOES apply unconditionally. Splitting out a
    single generic helper that's correct for both callers without dragging in
    that itl1-inapplicable complexity — or silently changing what mini-lab
    labs get — was judged higher-risk than a careful, narrowly-scoped replica;
    the mini-lab --dry regression is the gate for main()'s loop either way.
    """
    data = hardware[name]
    lru_list = data['lru_list']
    group_header(name, index, total)

    # Dry-run: skip the ESC load (doesn't honor the act loader's dry-run) and
    # just check the switches ping, exactly like main().
    if args.dry_run and name == "ethernet_switch_computer":
        step_fields = [("Group", name), ("LoadEnv", data['environments'][0]['name']),
                       ("BuildName", data['environments'][0]['build_name']),
                       ("PDIFTag", data['environments'][0].get('pdif_tag') or "—"),
                       ("# of LRU Types", 1)]
        ping_step("ESC (Ethernet Switch Computer)", list(ESC_SWITCH_IPS),
                  f"{name}:dry", results, fields=step_fields)
        return

    for env in data['environments']:
        environment = env['name']
        build_name = env['build_name']
        build_pdif_tag = env['pdif_tag']
        step_name = f"{name}:{environment}"
        lru_count = 1 if name == "ethernet_switch_computer" else len(lru_list)
        step_fields = [("Group", name), ("LoadEnv", environment),
                       ("BuildName", build_name), ("PDIFTag", build_pdif_tag or "—"),
                       ("# of LRU Types", lru_count)]

        # s4tc-2+ builds use a safe-RTOS build name where the group actually has
        # one; groups without a build_name_safe entry (driven by the yaml
        # itself) keep all_zynq_2p1.
        if build_name == 'all_zynq_2p1' and major_version in SAFE_RTOS_MAJOR_VERSIONS:
            if not env.get('build_name_safe'):
                info(f"  (v2+: no safe-RTOS build for {name} — keeping all_zynq_2p1)")
            elif args.rtos == 'safe':
                build_name = env['build_name_safe']
        step_fields[2] = ("BuildName", build_name)   # reflect the effective build

        print_group_details(lru_list, env, build_name)
        esc_parallel = 3 if name == "ethernet_switch_computer" else 0

        if not confirm(f"Are you ready to load {environment}? (Y/n)", args.skip_conf):
            results.step(step_name, "SKIP", fields=step_fields)
            status_line(step_name, "SKIP")
            continue

        if not confirm('Confirm correct load environment, pdif repo tag and hardware list (Y/n)', args.skip_conf):
            results.step(step_name, "SKIP", fields=step_fields)
            status_line(step_name, "SKIP")
            continue

        retry_cmd = format_act_load_retry_cmd(environment, build_name, args.build_tag,
                                               build_pdif_tag, lru_list, esc_parallel)
        try:
            # mirror_to_log=False: see software_update.py's capture() docstring —
            # the act loader's `rich` Live progress table would otherwise flood
            # the saved log file; a deduped summary is logged instead below.
            with capture(mirror_to_log=False) as buf:
                load_zynq(environment, build_name, args.build_tag, build_pdif_tag,
                          lru_list, args.dry_run, esc_parallel)
            captured = buf.getvalue()
            results.scan(captured)
            log_only(f"----- act load ({step_name}) -----\n{summarize_live_output(captured)}")
            if any(f in captured for f in FAILURE_STRINGS):
                results.step(step_name, "FAIL", "load reported failures", fields=step_fields)
                results.add_failure(f"{step_name}: load reported failures — retry manually: {retry_cmd}")
                status_line(step_name, "FAIL")
            else:
                results.step(step_name, "OK", fields=step_fields)
                status_line(step_name, "OK")
        except Exception as e:
            results.step(step_name, "FAIL", str(e), fields=step_fields)
            results.add_failure(f"{step_name}: {e} — retry manually: {retry_cmd}")
            status_line(step_name, "FAIL")

    # Verify the ESCs right after their (real) load; reload any that didn't take.
    if name == "ethernet_switch_computer":
        verify_and_repair_escs(results, hardware, args.build_tag)


# ══════════════════════════════════════════════════════════════════════════════
#  HRR / FSDR + VFT Bridge — reuses get_hrr_hosts/reboot_hrrs/
#  hrr_update_failed/hrr_failure_excerpt from the shared engine; the
#  hrr-app-update per-host loop itself has no extracted function in
#  software_update.py to import, so it's reproduced here verbatim (same as
#  main()'s HRR section, including the hrr_update_failed()-based FAIL detection
#  -- hrr-app-update can exit 0 while its own output reports a failure).
#
#  No maint/air mode switch here: itl1's switch is now static (see
#  lab_configs/itl1/switches-itl1.yaml), so ground-HRR reachability no
#  longer needs a mode toggle around this phase.
# ══════════════════════════════════════════════════════════════════════════════
def run_hrr_phase(args, results):
    section("HRR: FSDR + VFT Bridge")

    hrr_hosts = get_hrr_hosts(LAB_NAME)
    if args.dry_run:
        # Dry-run: don't load FSDR/VFT — just check the HRRs ping back.
        ping_step("HRR", hrr_hosts, "hrr", results)
    elif confirm("Are you ready to load FSDR and VFT Bridge on HRRs? (Y/n)", args.skip_conf):
        hrr_app_path = os.path.join(os.path.expanduser('~'), 'venvs', 'itl_venv', 'bin', 'hrr-app-update')
        for host in hrr_hosts:
            info(f"HRR {host}: loading fsdr={args.build_tag} vft-bridge={args.vft_tag} …")
            try:
                proc = subprocess.run(
                    [hrr_app_path, "--host", host, "--fsdr", args.build_tag,
                     "--vft-bridge", args.vft_tag, "--verbose"],
                    capture_output=True, text=True)
                out = (proc.stdout or "") + (proc.stderr or "")
                log_only(f"----- hrr-app-update {host} -----\n{out}")
                results.scan(out)
                if not hrr_update_failed(out, proc.returncode):
                    results.step(f"hrr:{host}", "OK")
                    status_line(f"HRR {host}  (fsdr {args.build_tag}, vft {args.vft_tag})", "OK")
                else:
                    tail = "\n".join(out.strip().splitlines()[-15:])
                    if tail:
                        info("  " + tail.replace("\n", "\n  "))
                    excerpt = hrr_failure_excerpt(out)
                    detail = f"exit {proc.returncode}" + (f" — {excerpt}" if excerpt else "")
                    results.step(f"hrr:{host}", "FAIL", detail)
                    results.add_failure(f"HRR {host} update failed: {detail}")
                    status_line(f"HRR {host}", "FAIL")
            except Exception as e:
                results.step(f"hrr:{host}", "FAIL", str(e))
                results.add_failure(f"HRR {host}: {e}")
                status_line(f"HRR {host}", "FAIL")

        # Give the HRRs 15s before pinging (right after `reboot` is issued
        # the host is still up), then wait for them to actually come back.
        reboot_hrrs(results, LAB_NAME)
        time.sleep(15)
        wait_for_ping("HRR", hrr_hosts)
    else:
        results.step("hrr", "SKIP")
        status_line("HRR FSDR + VFT Bridge", "SKIP")


# ══════════════════════════════════════════════════════════════════════════════
#  AMS Update (sim PC) + Git Status Report — faithful replica of
#  software_update.py main()'s end-of-run block (its AMS/Git-status section),
#  so itl1 runs get the same fleet-wide audit as the mini-labs. Reuses
#  run_remote_ams_update/generate_git_status_report/print_ams_failure_hint
#  directly from the shared engine; main() itself is untouched.
# ══════════════════════════════════════════════════════════════════════════════
def run_ams_and_git_status_phase(args, results):
    section("AMS Update (sim PC)")
    ams_asset_id = os.getenv('AMS_ASSET_ID')
    ams_update_ok = False
    if args.dry_run:
        info("Dry-run — skipping ams-update.")
        results.step("ams_update", "SKIP", "dry-run")
        status_line("AMS update", "SKIP")
    elif not ams_asset_id:
        info("AMS_ASSET_ID not set in .env — skipping ams-update.")
        results.step("ams_update", "SKIP", "AMS_ASSET_ID not set")
        status_line("AMS update", "SKIP")
    elif confirm(f"Run ams-update on the sim PC for {LAB_NAME}? (Y/n)", args.skip_conf):
        try:
            rc, out = run_remote_ams_update(ams_asset_id)
            if rc == 0:
                results.step("ams_update", "OK")
                status_line("AMS update", "OK")
                ams_update_ok = True
            else:
                # WARN, not FAIL -- this is an end-of-run sync step; the loads already
                # succeeded, so a sync failure here must not flip Results.success to False.
                # Fold the real ams-update error text into the step detail/warning
                # (run_remote_ams_update already printed the full output above) so
                # the actual error survives into the Summary and results JSON, not
                # just the scrollback -- e.g. "exit 1" alone hides whether this was
                # an auth failure or something unrelated like the sim launcher
                # being stopped.
                excerpt = ams_failure_excerpt(out)
                detail = f"exit {rc}" + (f" — {excerpt}" if excerpt else "")
                results.step("ams_update", "WARN", detail)
                results.add_warning(f"ams-update {detail}")
                status_line("AMS update", "WARN")
                print_ams_failure_hint(out)
        except Exception as e:
            results.step("ams_update", "WARN", str(e))
            results.add_warning(f"ams-update: {e}")
            status_line("AMS update", "WARN")
    else:
        results.step("ams_update", "SKIP")
        status_line("AMS update", "SKIP")

    # Read-only `git status` fan-out across the lab's hosts — no confirm() prompt.
    # Gated on ams_update_ok rather than just "not dry-run" so a SKIPped or
    # FAILed/WARNed ams-update doesn't trigger it either (same coupling as the mini-labs).
    git_status_thread_ts = None      # set only if the report actually posted
    if ams_update_ok:
        section("Git Status Report")
        try:
            with capture() as buf:
                out_path, stats, _ = generate_git_status_report(LAB_NAME)
            git_status_thread_ts = stats.get("slack_thread_ts")
            log_only(f"----- git status report -----\n{buf.getvalue()}")
            detail = (f"{stats['clean']}/{stats['total']} clean, {stats['dirty']} dirty, "
                      f"{stats['off_branch']} off-branch, {stats['drift']} drift, "
                      f"{stats['unreachable']} unreachable")
            info(f"  {display_path(str(out_path))}")
            results.step("git_status_report", "OK", detail)
            status_line(f"Git status report — {detail}", "OK")
        except Exception as e:
            # WARN, not FAIL -- same rationale as ams_update above: an end-of-run report
            # failure must not flip an otherwise-good run's Results.success to False.
            results.step("git_status_report", "WARN", str(e))
            results.add_warning(f"git status report: {e}")
            status_line("Git status report", "WARN")

    return git_status_thread_ts


# ══════════════════════════════════════════════════════════════════════════════
#  Summary (same shape as software_update.py main()'s, itl-specific label)
# ══════════════════════════════════════════════════════════════════════════════
def print_summary(results, time_start, results_path):
    section("Summary")
    info(f"Started:   {time_start.strftime('%Y-%m-%d %H:%M:%S')}")
    info(f"Ended:     {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    info(f"Duration:  {format_duration(results.data['duration_seconds'])}")
    info("")

    col_w = {}
    for s in results.data["steps"]:
        for k, v in s.get("fields", []):
            col_w[k] = max(col_w.get(k, 0), len(f"{k}:{v}"))

    for s in results.data["steps"]:
        if s.get("fields"):
            label = format_fields(s["fields"], col_w)
            if s["detail"]:
                label += f"  detail:{s['detail']}"
        else:
            label = s["name"] + (f" — {s['detail']}" if s["detail"] else "")
        status_line(label, s["status"])
    info("")

    if results.data["load_reports"]:
        info("Load reports:")
        for url in results.data["load_reports"]:
            info(f"  {url}")
    if results.data["warnings"]:
        info("\nWarnings:")
        for warn in results.data["warnings"]:
            info(f"  • {warn}")
    if results.data["failures"]:
        info("\nFailures:")
        for fail in results.data["failures"]:
            info(f"  • {fail}")
    info("")
    status_line("ITL SOFTWARE UPDATE", "OK" if results.data["success"] else "FAIL")
    info(f"Results JSON: {display_path(results_path)}")


# ══════════════════════════════════════════════════════════════════════════════
#  Main
# ══════════════════════════════════════════════════════════════════════════════
def main():
    args = parse_arguments()
    log_path = setup_logging(args.build_tag, prefix='itl_software_update')

    os.environ['LAB_NAME'] = LAB_NAME   # so shared helpers that read it directly (e.g.
                                         # turn_low_esc_fans, inside verify_and_repair_escs)
                                         # see the right lab.
    time_start = datetime.now()

    # VFT bridge tag: -v > auto-derive from itl1's own VFT server (same precedence/
    # validation as software_update.py's main() -- see resolve_vft_tag()'s docstring).
    vft_auto_derived = False
    if args.vft_tag:
        if not re.fullmatch(r'vft-\d+\.\d+(\.\d+)?', args.vft_tag):
            info(f"\nInvalid --vft-bridge-tag '{args.vft_tag}': must match 'vft-X.X' or "
                 f"'vft-X.X.X' (e.g. vft-5.4 or vft-5.4.1)\n")
            sys.exit(1)
    else:
        derived = resolve_vft_tag(LAB_NAME)
        if not derived:
            info("\nNo --vft-bridge-tag given and couldn't auto-derive one from the VFT "
                 "server -- pass -v/--vft-bridge-tag explicitly.\n")
            sys.exit(1)
        args.vft_tag = derived   # resolve_vft_tag() already validated the tag's format
        vft_auto_derived = True

    results = Results(LAB_NAME, args.build_tag, PILOT_CONFIG, args.dry_run)

    section("ITL Software Update")
    info(f"Lab:             {LAB_NAME}")
    info(f"Build tag:       {args.build_tag}")
    info(f"Pilot config:    {PILOT_CONFIG} (fixed — itl1 is inhabited-only)")
    info(f"VFT bridge:      {args.vft_tag}" + (" (auto-derived)" if vft_auto_derived else ""))
    info(f"RTOS:            {args.rtos}")
    info(f"Dry run:         {args.dry_run}")
    info(f"Non-interactive: {args.skip_conf}")
    info(f"Started:         {time_start.strftime('%Y-%m-%d %H:%M:%S')}")
    info(f"Log file:        {display_path(log_path)}")

    hardware = load_hardware_config(LAB_NAME, PILOT_CONFIG)

    version_list = get_software_version_numbers(args.build_tag)
    major_version = version_list[1][0]

    podl_path = os.path.join(REPO_DIR, 'lab_configs', LAB_NAME, 'podl_fi_config.yaml')
    with open(podl_path, 'r') as f:
        podl_fi_cfg = yaml.safe_load(f)['podl_fi']
    emulated_podl = build_esc_podl_data(podl_fi_cfg, 'jewell_data_emulated')
    real_podl = build_esc_podl_data(podl_fi_cfg, 'jewell_data_mode4c')

    emu_ips_path = os.path.join(REPO_DIR, 'lab_configs', LAB_NAME, 'emulator_ips.txt')
    ip_groups = parse_lru_ip_groups(emu_ips_path) if os.path.exists(emu_ips_path) else {}

    total_groups = len(PHASE1) + len(PHASE2)
    group_index = 0

    # ── Lab power check — INFORMATIONAL, not a gate ───────────────────────────
    # Was an abort. See the same block in software_update.py for the full
    # reasoning: podl_launcher_client() now preserves the lab's power state
    # (0V + switch open when cold, 650V when already energised, nothing posted
    # at all if the state cannot be read) and verifies afterwards that a cold lab
    # stayed cold, so configuring PoDL routing can no longer energise the lab.
    # Aborting also blocked testing PoDL box configuration with the lab
    # deliberately off (Rashad, 2026-09-18, lab-team#qs33).
    section("Lab Power Check")
    if lab_is_powered():
        status_line("Lab powered (HV present)", "OK")
        results.step("lab_power_check", "OK")
    else:
        status_line("Lab is OFF — PoDL pushes will hold it at 0V", "WARN")
        info("Continuing on an unpowered lab. The Phase 1/2 PoDL pushes will be "
             "applied with pack voltages commanded to 0V and the battery switch "
             "left open, so the lab stays cold. The LRU ping waits and the loads "
             "themselves will not accomplish anything on an unpowered lab.")
        results.step("lab_power_check", "WARN", "lab not powered — PoDL held at 0V")
        results.add_warning("lab not powered: PoDL pushes held the lab at 0V")

    # ── Phase 1 PoDL push — BEFORE the LOCAL→REMOTE gate (pre-stage config) ──
    # Push the Phase-1 (emulated) PoDL config to the FI box FIRST, so that when
    # the operator then flips the box LOCAL→REMOTE it already has the intended
    # config, instead of grabbing a stale/default one on the flip (which was
    # delaying and dropping LRUs, making them unloadable). PoDL routing runs for
    # real even under --dry (precondition for an accurate act dry-load; also
    # self-restores the lab). Only the act load itself stays dry.
    # CAVEAT (being tested on SCITL2): if the box can't accept a config while it
    # is still LOCAL, this push may error — intentionally NOT guarded, so the
    # box's actual behaviour is observable.
    section("Phase 1 — Emulators (PoDL = All Emulated)")
    print_podl_numbers("Applying All-Emulated PoDL numbers:", emulated_podl)
    if args.manual_podl:
        info("--manual-podl: NOT pushing PoDL automatically — set the PoDL FI Box")
        info("BY HAND to the All-Emulated numbers above.")
    else:
        podl_result = podl_launcher_client(emulated_podl, out=info, log=log_only)
        check_podl_energise_result(results, podl_result, "podl_phase1")

    # ── PoDL FI Box: LOCAL → REMOTE (mandatory manual gate) ───────────────
    # Now AFTER the Phase-1 push: the intended config is already staged on the
    # box, so flipping to REMOTE lands on it. Intentionally UNSKIPPABLE: it
    # ignores --skip-confirmation/-s and blocks for a human on EVERY run,
    # including --dry. A closed / non-interactive stdin aborts rather than
    # silently bypassing the switch. Under --manual-podl nothing was sent
    # automatically, so the operator sets the numbers by hand here too.
    section("PoDL FI Box — Manual Action Required")
    if args.manual_podl:
        info("ACTION: set the PoDL FI Box BY HAND to the All-Emulated numbers above,")
        info("then switch it from LOCAL to REMOTE. (--manual-podl: nothing was sent"
             " automatically.)")
    else:
        info("ACTION: switch the PoDL FI Box from LOCAL to REMOTE now.")
        info("The Phase-1 PoDL config has already been sent; flip the box so it applies it.")
    info("This step cannot be skipped (even with -s/--yes or --dry).")
    try:
        info("")
        input(">> Press Enter ONLY once the PoDL FI Box is set "
              + ("BY HAND and to REMOTE... " if args.manual_podl else "to REMOTE... "))
    except EOFError:
        info("No interactive terminal available to confirm the PoDL FI Box "
             "switch — aborting rather than bypassing it.")
        results.step("podl_fi_box_remote", "FAIL", "no interactive stdin to confirm LOCAL->REMOTE")
        results.add_failure("PoDL FI Box switch could not be confirmed (no interactive stdin)")
        # Persist the results JSON on this abort too, so the failure is auditable
        # downstream (step() alone does not flip success; add_failure does).
        results.finalize(log_path)
        results_path = results.write(basename="itl_results")
        info(f"Results JSON: {display_path(results_path)}")
        sys.exit(1)
    results.step("podl_fi_box_remote", "OK", "operator confirmed LOCAL->REMOTE")
    status_line("PoDL FI Box set to REMOTE (operator-confirmed)", "OK")

    # Settle now -- AFTER the operator confirmed REMOTE. The box only applies the
    # staged Phase-1 config on the LOCAL->REMOTE flip, so the settle window
    # starts here, not at the (LOCAL) push above.
    podl_settle_delay(30, "Phase 1 emulated PoDL, post-REMOTE")
    results.step("podl_phase1", "OK")
    status_line("PoDL numbers (Phase 1)", "OK")

    phase1_ips = ip_groups.get("Phase1", [])
    if wait_for_ping("Phase 1 LRUs", phase1_ips):
        results.step("phase1_ping", "OK")
    else:
        results.step("phase1_ping", "WARN", "not all Phase 1 LRUs pinged back")
        results.add_warning("Phase 1 LRUs did not all ping back")

    for name in PHASE1:
        group_index += 1
        load_group(hardware, name, group_index, total_groups, args, results, major_version)

    # ── Phase 2 — Real LRUs ────────────────────────────────────────────────
    # Same reasoning as Phase 1 above — PoDL + ping-wait run for real under --dry too.
    section("Phase 2 — Real LRUs (PoDL = mode4c)")
    print_podl_numbers("Applying mode4c (Real) PoDL numbers:", real_podl)
    if args.manual_podl:
        section("PoDL FI Box — MANUAL set required (--manual-podl)")
        info("ACTION: set the PoDL FI Box BY HAND to the mode4c (Real) numbers above.")
        info("Nothing is being pushed automatically. This cannot be skipped (even with -s/--yes).")
        try:
            info("")
            input(">> Press Enter ONLY once the PoDL FI Box is set BY HAND for Phase 2... ")
        except EOFError:
            info("No interactive terminal available to confirm the manual PoDL set — "
                 "aborting rather than bypassing it.")
            results.step("podl_phase2", "FAIL", "no interactive stdin to confirm manual PoDL set")
            results.add_failure("Phase 2 manual PoDL set could not be confirmed (no interactive stdin)")
            results.finalize(log_path)
            results_path = results.write(basename="itl_results")
            info(f"Results JSON: {display_path(results_path)}")
            sys.exit(1)
    else:
        podl_result = podl_launcher_client(real_podl, out=info, log=log_only)
        check_podl_energise_result(results, podl_result, "podl_phase2")
    podl_settle_delay(30, "Phase 2 mode4c PoDL")
    results.step("podl_phase2", "OK")
    status_line("PoDL numbers (Phase 2)", "OK")

    phase2_ips = ip_groups.get("Phase2", [])
    if wait_for_ping("Phase 2 LRUs", phase2_ips):
        results.step("phase2_ping", "OK")
    else:
        results.step("phase2_ping", "WARN", "not all Phase 2 LRUs pinged back")
        results.add_warning("Phase 2 LRUs did not all ping back")

    for name in PHASE2:
        group_index += 1
        load_group(hardware, name, group_index, total_groups, args, results, major_version)

    # ── HRR / FSDR + VFT Bridge ────────────────────────────────────────────
    run_hrr_phase(args, results)

    # ── AMS Update (sim PC) + Git Status Report ─────────────────────────────
    git_status_thread_ts = run_ams_and_git_status_phase(args, results)

    # ── PDIF snapshot (best-effort record of what was actually loaded) ─────
    # Same as the mini-labs: append the snapshot to the git-status Slack thread.
    pdif_snapshot(results, hardware, LAB_NAME, args.build_tag, args.dry_run,
                  slack_thread_ts=git_status_thread_ts)

    # ── Summary ─────────────────────────────────────────────────────────────
    results.finalize(log_path)
    results_path = results.write(basename="itl_results")   # distinct basename — don't
                                                             # collide with software_update.py's
                                                             # own results_latest.json
    print_summary(results, time_start, results_path)

    sys.exit(0 if results.data["success"] else 1)


if __name__ == "__main__":
    main()
