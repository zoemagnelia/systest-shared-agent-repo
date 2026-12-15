#!/usr/bin/env python3
"""lab-team#cceh: scheduler/weekend_automation.sh (weekend stop toggle) tests.

Hermetic: real bash runs the real script; `ssh`, `sudo` and `crontab` are fakes
on PATH. The fake ssh runs the "remote" script locally against a per-host fake
root crontab file (<dir>/<ip>.cron), so each host is independent and nothing
leaves this machine. Never contacts a live host.

Run:  ~/venvs/itl_venv/bin/python3 ~/lab-team/state/cceh_weekend_tests.py
      TREE=<path> overrides the tree under test (default: dev-sandbox).
"""
import glob
import json
import os
import subprocess
import tempfile
import unittest

TREE = os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox"))
SCRIPT = os.path.join(TREE, "scheduler", "weekend_automation.sh")

DAILY = "30 8 * * * /usr/bin/systemctl stop teamcity-agent.service"
WKDY = "30 8 * * 1-5 /usr/bin/systemctl stop teamcity-agent.service"
START = "0 22 * * * /usr/bin/systemctl start teamcity-agent.service"

HOSTS = [
    {"type": "host", "ip": "10.1.186.64", "user": "joby", "label": "sim-scitl1", "lab": "scitl1"},
    {"type": "host", "ip": "10.1.186.202", "user": "itl.service", "label": "maint-scitl1", "lab": "scitl1"},
    {"type": "host", "ip": "10.1.186.67", "user": "joby", "label": "mdc1-scitl1", "lab": "scitl1"},
    {"type": "switch", "ip": "10.1.186.2", "user": "manager", "label": "swnet01-scitl1", "lab": "scitl1"},
    {"type": "host", "ip": "10.1.187.64", "user": "joby", "label": "sim-scitl2", "lab": "scitl2"},
    {"type": "host", "ip": "10.1.187.202", "user": "itl.service", "label": "maint-scitl2", "lab": "scitl2"},
    {"type": "host", "ip": "10.29.96.64", "user": "joby", "label": "sim-critl", "lab": "critl"},
    {"type": "host", "ip": "10.29.96.202", "user": "itl.service", "label": "maint-critl", "lab": "critl"},
    {"type": "host", "ip": "10.14.45.13", "user": "joby.testgeneral", "label": "mcl", "lab": "mcl"},
]

FAKE_SSH = r'''#!/bin/bash
# fake ssh: record target, run the remote command locally on that host's fake crontab
args=("$@"); i=0
while [ $i -lt ${#args[@]} ]; do
  case "${args[$i]}" in -o) i=$((i+2));; -*) i=$((i+1));; *) break;; esac
done
target="${args[$i]}"; rest=("${args[@]:$((i+1))}")
echo "$target" >> "$FAKE_DIR/ssh_targets"
ip="${target#*@}"
if [ -e "$FAKE_DIR/$ip.unreachable" ]; then echo "ssh: connect to host $ip port 22: No route to host" >&2; exit 255; fi
export FAKE_CRONTAB="$FAKE_DIR/$ip.cron"
exec "${rest[@]}"
'''
FAKE_SUDO = r'''#!/bin/bash
[ "$1" = "-n" ] || { echo "sudo without -n (would prompt)" >&2; exit 1; }
shift
if [ -e "$FAKE_DIR/sudo_denied" ]; then echo "sudo: a password is required" >&2; exit 1; fi
exec "$@"
'''
FAKE_CRONTAB = r'''#!/bin/bash
echo "crontab $*" >> "$FAKE_DIR/crontab_calls"
if [ "$1" = "-l" ]; then
  [ -e "$FAKE_CRONTAB" ] || { echo "no crontab for root" >&2; exit 1; }
  cat "$FAKE_CRONTAB"
elif [ "$1" = "-u" ] && [ "$3" = "-" ]; then
  [ -e "$FAKE_DIR/install_fails" ] && exit 1
  cat > "$FAKE_CRONTAB"
else
  echo "unexpected crontab args: $*" >&2; exit 9
fi
'''


# A sed that misbehaves, to drive the sanity checks (they only fire if the edit
# goes wrong). Corrupts ONLY the invocation that has a file argument (the crontab
# edit), never the `echo | sed` used to compute the expected line.
FAKE_SED = r'''#!/bin/bash
real=/usr/bin/sed; [ -x $real ] || real=/bin/sed
last="${@: -1}"
if [ -z "${FAKE_SED_MODE:-}" ] || [ ! -f "$last" ]; then exec $real "$@"; fi
out=$($real "$@"; echo x); out="${out%x}"
case "$FAKE_SED_MODE" in
  empty)    ;;
  droplast) printf '%s' "$out" | head -n -1 ;;
  addline)  printf '%s\n%s\n' "$out" "# extra" ;;
  nochange) cat "$last" ;;
  mangle_start) printf '%s' "$out" | $real 's#systemctl start#systemctl stop#' ;;
  extra_edit)   printf '%s' "$out" | $real 's#/usr/bin/true#/usr/bin/false#' ;;
esac
'''


def crontab(stop=DAILY, extra_before=None):
    lines = ["# m h  dom mon dow   command"] + (extra_before or []) + [stop, START, "15 3 * * * /usr/bin/true"]
    return "\n".join(lines) + "\n"


class Env:
    def __init__(self, crons=None, hosts=HOSTS):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.dir = self.tmp.name
        os.makedirs(os.path.join(d, "bin"))
        for name, body in (("ssh", FAKE_SSH), ("sudo", FAKE_SUDO), ("crontab", FAKE_CRONTAB),
                           ("sed", FAKE_SED)):
            p = os.path.join(d, "bin", name)
            with open(p, "w") as f:
                f.write(body)
            os.chmod(p, 0o755)
        self.hosts_json = os.path.join(d, "hosts.json")
        with open(self.hosts_json, "w") as f:
            json.dump(hosts, f)
        self.crons = crons or {}
        for ip, text in self.crons.items():
            self.write_cron(ip, text)
        self.env = dict(os.environ, FAKE_DIR=d, HOSTS_JSON=self.hosts_json, TMPDIR=d,
                        PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"])

    def write_cron(self, ip, text):
        with open(os.path.join(self.dir, ip + ".cron"), "w") as f:
            f.write(text)

    def cron(self, ip):
        with open(os.path.join(self.dir, ip + ".cron")) as f:
            return f.read()

    def touch(self, name):
        open(os.path.join(self.dir, name), "w").close()

    def run(self, *args, **extra):
        return subprocess.run(["bash", SCRIPT, *args], env=dict(self.env, **extra),
                              capture_output=True, text=True, timeout=60)

    def targets(self):
        p = os.path.join(self.dir, "ssh_targets")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [l.strip() for l in f if l.strip()]

    def installs(self):
        p = os.path.join(self.dir, "crontab_calls")
        if not os.path.exists(p):
            return 0
        with open(p) as f:
            return sum(1 for l in f if l.strip().endswith(" -"))

    def backups(self):
        return glob.glob(os.path.join(self.dir, "root-crontab.bak-weekend-*"))

    def cleanup(self):
        self.tmp.cleanup()


S1, S2, CR = "10.1.186.64", "10.1.187.64", "10.29.96.64"


def std_env():
    """scitl1+scitl2 have an active daily stop; critl's is commented out
    (runs continuously); itl/mcl not present."""
    e = Env({S1: crontab(), S2: crontab(),
             CR: crontab(stop="#" + DAILY)})
    return e


class Toggle(unittest.TestCase):
    def setUp(self):
        self.e = std_env()
        self.addCleanup(self.e.cleanup)

    def test_disable_makes_weekday_only(self):
        r = self.e.run("disable")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for ip in (S1, S2):
            c = self.e.cron(ip)
            self.assertIn(WKDY + "\n", c)
            self.assertNotIn(DAILY, c)
            self.assertIn(START + "\n", c)          # 22:00 start untouched
            self.assertIn("15 3 * * * /usr/bin/true\n", c)
        self.assertEqual(r.stdout.count("OK:"), 2)

    def test_edit_changes_only_the_stop_line(self):
        before = self.e.cron(S1).splitlines()
        self.e.run("disable")
        after = self.e.cron(S1).splitlines()
        self.assertEqual(len(before), len(after))
        diff = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(diff, [(DAILY, WKDY)])

    def test_restore_makes_daily_again(self):
        self.e.run("disable")
        r = self.e.run("restore")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for ip in (S1, S2):
            self.assertEqual(self.e.cron(ip), crontab())

    def test_disable_then_restore_roundtrips_exactly(self):
        orig = {ip: self.e.cron(ip) for ip in (S1, S2)}
        self.e.run("disable"); self.e.run("restore")
        for ip in (S1, S2):
            self.assertEqual(self.e.cron(ip), orig[ip])

    def test_idempotent(self):
        self.e.run("disable")
        n = self.e.installs()
        r = self.e.run("disable")
        self.assertEqual(r.returncode, 0)
        self.assertIn("NOCHANGE", r.stdout)
        self.assertEqual(self.e.installs(), n)          # no second install
        r = self.e.run("restore"); self.e.run("restore")
        self.assertIn("NOCHANGE", self.e.run("restore").stdout)

    def test_restore_when_already_daily_is_nochange_and_installs_nothing(self):
        r = self.e.run("restore")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.count("NOCHANGE"), 2)
        self.assertEqual(self.e.installs(), 0)

    def test_backup_made_per_changed_host_and_matches_original(self):
        orig = crontab()
        self.e.run("disable")
        baks = self.e.backups()
        self.assertEqual(len(baks), 2)
        for b in baks:
            with open(b) as f:
                self.assertEqual(f.read(), orig)

    def test_sudo_is_always_passwordless(self):
        # the fake sudo errors on any call lacking -n; a clean run proves every call used it
        r = self.e.run("disable")
        self.assertEqual(r.returncode, 0)


class Status(unittest.TestCase):
    def test_status_is_read_only(self):
        e = std_env(); self.addCleanup(e.cleanup)
        before = {ip: e.cron(ip) for ip in (S1, S2, CR)}
        r = e.run("status")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(e.installs(), 0)
        self.assertEqual(e.backups(), [])           # not even a backup file left behind
        for ip in before:
            self.assertEqual(e.cron(ip), before[ip])
        self.assertIn("STATUS: " + DAILY, r.stdout)

    def test_status_is_the_default_mode(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run()
        self.assertIn("mode=status", r.stdout)
        self.assertEqual(e.installs(), 0)

    def test_status_shows_weekday_state(self):
        e = std_env(); self.addCleanup(e.cleanup)
        e.run("disable")
        self.assertIn("STATUS: " + WKDY, e.run("status").stdout)


class HostSelection(unittest.TestCase):
    def test_default_visits_sim_hosts_from_hosts_json_not_maint_or_mdc(self):
        e = std_env(); self.addCleanup(e.cleanup)
        e.run("status")
        # sim PCs of every lab with a sim-* host; never maint/mdc/switch/mcl
        self.assertEqual(e.targets(), ["joby@" + S1, "joby@" + S2, "joby@" + CR])

    def test_default_skips_lab_without_an_active_stop_line(self):
        e = std_env(); self.addCleanup(e.cleanup)
        before = e.cron(CR)
        r = e.run("disable")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("SKIP", r.stdout)
        self.assertEqual(e.cron(CR), before)          # critl's disabled line untouched
        self.assertIn(WKDY, e.cron(S1))

    def test_labs_override_is_space_separated_and_limits_targets(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(e.targets(), ["joby@" + S2])
        self.assertIn(WKDY, e.cron(S2))
        self.assertIn(DAILY, e.cron(S1))               # scitl1 untouched

    def test_labs_two_labs_and_flag_order(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("--labs", "scitl1", "scitl2", "restore")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(e.targets(), ["joby@" + S1, "joby@" + S2])

    def test_comma_separated_labs_rejected(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1,scitl2")
        self.assertEqual(r.returncode, 2)
        self.assertIn("SPACE-separated", r.stderr)
        self.assertEqual(e.targets(), [])

    def test_unknown_lab_is_an_error_and_touches_nothing(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1", "nope")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown lab", r.stderr)
        self.assertEqual(e.targets(), [])

    def test_lab_without_sim_host_is_an_error(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("status", "--labs", "mcl")            # mcl's single host is labelled "mcl", not sim-*
        self.assertEqual(r.returncode, 2)
        self.assertIn("no sim-* host", r.stderr)

    def test_explicit_lab_with_no_active_stop_line_is_an_error_not_skip(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "critl")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ERROR: no active 08:30", r.stdout)

    def test_hosts_json_drives_the_ips_nothing_hardcoded(self):
        hosts = [{"type": "host", "ip": "192.0.2.7", "user": "joby", "label": "sim-fooLab", "lab": "fooLab"}]
        e = Env({"192.0.2.7": crontab()}, hosts=hosts); self.addCleanup(e.cleanup)
        r = e.run("disable")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(e.targets(), ["joby@192.0.2.7"])
        self.assertIn(WKDY, e.cron("192.0.2.7"))

    def test_ssh_user_comes_from_hosts_json(self):
        hosts = [{"type": "host", "ip": "192.0.2.9", "user": "someoneelse", "label": "sim-x", "lab": "x"}]
        e = Env({"192.0.2.9": crontab()}, hosts=hosts); self.addCleanup(e.cleanup)
        e.run("status")
        self.assertEqual(e.targets(), ["someoneelse@192.0.2.9"])

    def test_default_config_selects_scitl_sims_from_the_real_repo_hosts_json(self):
        real = os.path.join(TREE, "hosts.json")
        with open(real) as f:
            want = [h["ip"] for h in json.load(f)
                    if h.get("type", "host") == "host" and h.get("label", "").startswith("sim-")]
        e = Env({ip: crontab() for ip in want}); self.addCleanup(e.cleanup)
        e.env["HOSTS_JSON"] = real
        e.run("status")
        self.assertEqual(sorted(t.split("@")[1] for t in e.targets()), sorted(want))
        self.assertIn("10.1.186.64", want)
        self.assertIn("10.1.187.64", want)

    def test_no_hardcoded_ips_or_box_paths_in_script(self):
        with open(SCRIPT) as f:
            src = f.read()
        for bad in ("10.1.186.64", "10.1.187.64", "/home/rashad", "lab-team/"):
            self.assertNotIn(bad, src)


class SanityChecks(unittest.TestCase):
    def check_untouched(self, e, ip, original, r):
        self.assertEqual(e.cron(ip), original)
        self.assertEqual(e.installs(), 0)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_empty_crontab_aborts(self):
        e = Env({S1: ""}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.check_untouched(e, S1, "", r)
        self.assertIn("empty", r.stdout)

    def test_no_crontab_at_all_aborts(self):
        e = Env({}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot read root crontab", r.stdout)
        self.assertEqual(e.installs(), 0)

    def test_sudo_refused_aborts_with_no_change(self):
        e = std_env(); self.addCleanup(e.cleanup)
        e.touch("sudo_denied")
        before = e.cron(S1)
        r = e.run("disable", "--labs", "scitl1")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(e.cron(S1), before)

    def test_malformed_no_stop_line_aborts_when_explicit(self):
        e = Env({S1: "garbage\n" + START + "\n"}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.check_untouched(e, S1, "garbage\n" + START + "\n", r)

    def test_two_stop_lines_is_ambiguous_and_aborts(self):
        cron = crontab(extra_before=[DAILY])
        e = Env({S1: cron}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.check_untouched(e, S1, cron, r)
        self.assertIn("2 matching", r.stdout)

    def test_unrecognised_format_stop_line_is_an_error_not_skip_even_by_default(self):
        # a REAL stop line in a format we don't parse must never read as "not applicable"
        for variant in ("30 08 * * * /usr/bin/systemctl stop teamcity-agent.service",
                        "30\t8\t*\t*\t*\t/usr/bin/systemctl stop teamcity-agent.service",
                        "30 8 * * 1,2,3,4,5 /usr/bin/systemctl stop teamcity-agent.service",
                        "30 9 * * * /usr/bin/systemctl stop teamcity-agent.service"):
            cron = variant + "\n" + START + "\n"
            e = Env({S1: cron}, hosts=[h for h in HOSTS if h["lab"] == "scitl1"]); self.addCleanup(e.cleanup)
            r = e.run("disable")                       # no --labs
            self.assertEqual(r.returncode, 1, variant + r.stdout)
            self.assertIn("not in the expected", r.stdout, variant)
            self.assertNotIn("SKIP", r.stdout, variant)
            self.assertEqual(e.cron(S1), cron, variant)
            self.assertEqual(e.installs(), 0, variant)

    def test_commented_only_stop_line_is_still_a_clean_skip_by_default(self):
        cron = "#" + DAILY + "\n" + START + "\n"
        e = Env({S1: cron}, hosts=[h for h in HOSTS if h["lab"] == "scitl1"]); self.addCleanup(e.cleanup)
        r = e.run("disable")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("SKIP", r.stdout)

    def test_commented_stop_line_is_never_edited(self):
        cron = "#" + DAILY + "\n" + START + "\n"
        e = Env({S1: cron}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.check_untouched(e, S1, cron, r)

    def test_other_stop_line_variants_are_not_touched(self):
        # a 30 9 stop (different time) is not the 08:30 stop and must not be edited
        cron = "30 9 * * * /usr/bin/systemctl stop teamcity-agent.service\n" + START + "\n"
        e = Env({S1: cron}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.check_untouched(e, S1, cron, r)

    def test_install_failure_reported_and_exit_1(self):
        e = std_env(); self.addCleanup(e.cleanup)
        e.touch("install_fails")
        r = e.run("disable", "--labs", "scitl1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("crontab install failed", r.stdout)

    def test_unreachable_host_does_not_stop_the_others(self):
        e = std_env(); self.addCleanup(e.cleanup)
        e.touch(S1 + ".unreachable")
        r = e.run("disable", "--labs", "scitl1", "scitl2")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ERROR", r.stdout)
        self.assertIn(WKDY, e.cron(S2))                 # scitl2 still done
        self.assertIn(DAILY, e.cron(S1))

    def test_start_line_is_preserved_even_with_similar_neighbours(self):
        extra = ["0 22 * * 1-5 /usr/bin/systemctl start teamcity-agent.service"]
        cron = crontab(extra_before=extra)
        e = Env({S1: cron}); self.addCleanup(e.cleanup)
        r = e.run("disable", "--labs", "scitl1")
        self.assertEqual(r.returncode, 0, r.stdout)
        for ln in extra + [START]:
            self.assertIn(ln + "\n", e.cron(S1))


class SanityCheckTriggers(unittest.TestCase):
    """The checks must actually fire when the edit goes wrong."""

    def attempt(self, mode):
        e = std_env(); self.addCleanup(e.cleanup)
        before = e.cron(S1)
        r = e.run("disable", "--labs", "scitl1", FAKE_SED_MODE=mode)
        self.assertEqual(e.cron(S1), before, mode)       # crontab NOT replaced
        self.assertEqual(e.installs(), 0, mode)
        self.assertEqual(r.returncode, 1, mode + r.stdout)
        self.assertIn("SANITY-FAILED", r.stdout, mode)

    def test_empty_new_crontab(self):
        self.attempt("empty")

    def test_new_crontab_lost_a_line(self):
        self.attempt("droplast")

    def test_new_crontab_gained_a_line(self):
        self.attempt("addline")

    def test_edit_did_not_apply(self):
        self.attempt("nochange")

    def test_start_line_changed(self):
        self.attempt("mangle_start")

    def test_unrelated_line_changed(self):
        self.attempt("extra_edit")

    def test_sane_sed_still_passes_with_wrapper_in_place(self):
        e = std_env(); self.addCleanup(e.cleanup)
        self.assertEqual(e.run("disable", "--labs", "scitl1").returncode, 0)


class Usage(unittest.TestCase):
    def test_bad_mode_is_usage_error(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("explode")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(e.targets(), [])

    def test_labs_without_value_is_usage_error(self):
        e = std_env(); self.addCleanup(e.cleanup)
        self.assertEqual(e.run("disable", "--labs").returncode, 2)

    def test_missing_hosts_json_is_an_error(self):
        e = std_env(); self.addCleanup(e.cleanup)
        r = e.run("status", HOSTS_JSON="/nonexistent/hosts.json")
        self.assertEqual(r.returncode, 2)

    def test_script_is_executable_and_documents_not_wired_to_cron(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        with open(SCRIPT) as f:
            head = f.read(3500)
        self.assertIn("NOT wired to any cron", head)
        self.assertIn("restore", head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
