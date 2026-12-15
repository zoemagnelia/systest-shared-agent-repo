#!/usr/bin/env python3
"""feature/itl-manual-podl: HRR->FSDR fallback in itl_software_update.run_hrr_phase.

Each scenario runs the REAL run_hrr_phase() of a tree in a subprocess (this file
re-execs as the driver) with fping_alive / subprocess.run (hrr-app-update) /
reboot_hrrs / wait_for_ping / time.sleep mocked. Records the exact hrr-app-update
argv, steps, failures and messages. Never touches a lab.

Run:  ~/venvs/itl_venv/bin/python3 ~/lab-team/state/hrr_fsdr_tests.py
      TREE=<path> tree under test (default ~/repos/git.na.joby.aero/lab-automation)
      BASE=<path> baseline tree (default: `git archive main` of TREE)
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

TREE = os.environ.get("TREE", os.path.expanduser("~/repos/git.na.joby.aero/lab-automation"))
PY = sys.executable

H1, H2, H3 = "192.168.144.160", "192.168.145.160", "192.168.144.162"
F1, F2, F3 = "192.168.144.226", "192.168.145.226", "192.168.144.227"
ALL_HRR = [H1, H2, H3]
ALL_FSDR = [F1, F2, F3]


def driver(tree, which, lab, up, dry, update_rc, fping_missing, skip_conf):
    """which = "itl" (itl_software_update.run_hrr_phase) or "engine" (software_update.main(),
    run to the HRR block and stopped at the Simulation Launcher section)."""
    import contextlib
    from unittest import mock
    sys.path.insert(0, tree)
    sys.dont_write_bytecode = True
    os.chdir(tree)
    os.environ["LAB_NAME"] = lab
    import software_update as se
    m = None
    if which == "itl":
        import itl_software_update as m

    events, lines = [], []

    class FakeResults:
        def __init__(self, *a, **k):
            self.data = {"steps": [], "warnings": [], "failures": [], "success": True, "load_reports": []}
        def step(self, name, status, detail="", fields=None):
            self.data["steps"].append([name, status, detail])
        def add_failure(self, line): self.data["failures"].append(line)
        def add_warning(self, line): self.data["warnings"].append(line)
        def scan(self, out): return []
        def finalize(self, *a, **k): pass
        def write(self, *a, **k): return "/tmp/x.json"

    class Stop(Exception):
        pass

    def fping(ips):
        events.append(["fping", list(ips)])
        if fping_missing:
            return None
        return {ip for ip in ips if ip in up}

    class Proc:
        def __init__(self, rc, out):
            self.returncode, self.stdout, self.stderr = rc, out, ""

    def run(cmd, **k):
        events.append(["run", list(cmd)])
        host = cmd[cmd.index("--host") + 1]
        rc = update_rc.get(host, 0) if isinstance(update_rc, dict) else update_rc
        return Proc(rc, "ERROR: Update to x failed" if rc == 99 else "fine")

    def ping_step(label, ips, step_name, results, fields=None):
        events.append(["ping_step", list(ips)])
        results.step(step_name, "OK", "all reachable (dry-run ping)")

    def section(t, *a, **k):
        lines.append("section: " + t)
        if t == "Simulation Launcher":
            raise Stop()

    mods = [se] + ([m] if m else [])
    patches = [
        mock.patch.object(se.subprocess, "run", run),
        mock.patch.object(se.time, "sleep", lambda s: events.append(["sleep", s])),
        mock.patch.object(se, "fping_alive", fping),
    ]
    for mod in mods:
        patches += [
            mock.patch.object(mod, "info", lambda msg="", *a, **k: lines.append("info: " + str(msg))),
            mock.patch.object(mod, "status_line", lambda t, st="", *a, **k: lines.append("status: %s [%s]" % (t, st))),
            mock.patch.object(mod, "section", section),
            mock.patch.object(mod, "log_only", lambda msg, *a, **k: events.append(["log", msg.splitlines()[0]])),
            mock.patch.object(mod, "reboot_hrrs", lambda r, lab=None: events.append(["reboot_hrrs"])),
            mock.patch.object(mod, "wait_for_ping", lambda label, ips, *a, **k: (events.append(["wait_for_ping", list(ips)]), True)[1]),
            mock.patch.object(mod, "ping_step", ping_step),
            mock.patch.object(mod, "confirm", lambda *a, **k: True),
            mock.patch.object(mod, "hrr_update_failed", lambda out, rc: rc != 0 or "failed" in out),
        ]
    if m is not None:
        patches.append(mock.patch.object(m, "fping_alive", fping, create=True))   # absent on baseline
    res = FakeResults()
    stopped = False
    with contextlib.ExitStack() as st:
        for p in patches:
            st.enter_context(p)
        if which == "itl":
            class A: pass
            a = A(); a.dry_run = dry; a.skip_conf = skip_conf; a.build_tag = "s4tc-v3-b278"; a.vft_tag = "vft-5.4.3"; a.load_by_build_name = False
            m.run_hrr_phase(a, res)
        else:
            for name, val in (("setup_logging", lambda *a, **k: "/tmp/f.log"), ("Results", FakeResults),
                              ("act_update", lambda *a, **k: None),
                              ("load_hardware_config", lambda *a, **k: {}),
                              ("get_software_version_numbers", lambda *a, **k: ([3], [3, 1])),
                              ("lab_is_powered", lambda: True),
                              ("podl_launcher_client", lambda d, **k: {"energised_unexpectedly": False}),
                              ("check_podl_energise_result", lambda *a, **k: None),
                              ("print_podl_numbers", lambda *a, **k: None),
                              ("lru_ping_check", lambda *a, **k: None),
                              ("switch_network_mode", lambda *a, **k: None)):
                st.enter_context(mock.patch.object(se, name, val))
            if hasattr(se, "podl_settle_delay"):
                st.enter_context(mock.patch.object(se, "podl_settle_delay", lambda *a, **k: None))
            argv = ["software_update.py", "-t", "s4tc-v3-b278", "-v", "vft-5.4.3", "-p", "inhabited"]
            argv += ["-d"] if dry else []
            argv += ["-y"] if skip_conf else []
            st.enter_context(mock.patch.object(sys, "argv", argv))
            # capture the engine's own Results so steps/failures are visible
            captured = []
            orig = FakeResults
            class Rec(orig):
                def __init__(self, *a, **k):
                    super().__init__(*a, **k); captured.append(self)
            st.enter_context(mock.patch.object(se, "Results", Rec))
            try:
                se.main()
            except Stop:
                stopped = True
            res = captured[0]
    # engine-only noise before the HRR block is irrelevant: keep from the HRR banner on
    if "section: HRR: FSDR + VFT Bridge" in lines:
        lines = lines[lines.index("section: HRR: FSDR + VFT Bridge"):]
    print("@@RESULT@@" + json.dumps({"events": events, "lines": lines, "data": res.data, "stopped": stopped}))


def run_scn(tree, up=ALL_HRR + ALL_FSDR, dry=False, update_rc=0, fping_missing=False, skip_conf=True,
            which="itl", lab="itl1"):
    r = subprocess.run([PY, "-I", __file__, "--driver", tree, which, lab, json.dumps(sorted(up)), json.dumps(dry),
                        json.dumps(update_rc), json.dumps(fping_missing), json.dumps(skip_conf)],
                       capture_output=True, text=True, timeout=120)
    marker = [l for l in r.stdout.splitlines() if l.startswith("@@RESULT@@")]
    assert marker, "driver failed:\nSTDOUT:\n%s\nSTDERR:\n%s" % (r.stdout[-2000:], r.stderr[-3000:])
    return json.loads(marker[-1][len("@@RESULT@@"):])


def updates(res):
    """hrr-app-update argv lists, in order."""
    return [e[1] for e in res["events"] if e[0] == "run"]


def hosts_updated(res):
    return [c[c.index("--host") + 1] for c in updates(res)]


def step(res, name):
    return [s for s in res["data"]["steps"] if s[0] == name]


class PathMixin:
    WHICH, LAB = "itl", "itl1"
    def go(self, **kw):
        return run_scn(TREE, which=self.WHICH, lab=self.LAB, **kw)


class RealUpdateBase:
    def test_all_hrrs_up_updates_hrrs_directly(self):
        r = self.go(up=ALL_HRR)                  # FSDRs irrelevant
        self.assertEqual(hosts_updated(r), ALL_HRR)
        self.assertEqual(r["data"]["failures"], [])
        for h in ALL_HRR:
            self.assertEqual(step(r, "hrr:" + h), [["hrr:" + h, "OK", ""]])

    def test_hrr_down_fsdr_up_updates_over_the_fsdr(self):
        r = self.go(up=[H2, H3, F1, F2, F3])     # H1 down, F1 up
        self.assertEqual(hosts_updated(r), [F1, H2, H3])
        self.assertIn("info: HRR %s unreachable; updating over FSDR %s" % (H1, F1), r["lines"])
        self.assertEqual(r["data"]["failures"], [])
        st = step(r, "hrr:" + H1)
        self.assertEqual(st[0][1], "OK")
        self.assertIn("FSDR " + F1, st[0][2])          # recorded as via-FSDR
        self.assertEqual(step(r, "hrr:" + H2), [["hrr:" + H2, "OK", ""]])

    def test_mapping_is_exactly_as_specified(self):
        for down, fsdr in ((H1, F1), (H2, F2), (H3, F3)):
            up = [h for h in ALL_HRR if h != down] + [fsdr]
            r = self.go(up=up)
            self.assertIn(fsdr, hosts_updated(r))
            self.assertNotIn(down, hosts_updated(r))

    def test_both_down_fails_that_host_only_with_clear_message(self):
        r = self.go(up=[H2, H3, F2, F3])         # H1 and F1 down
        self.assertEqual(hosts_updated(r), [H2, H3])    # nothing run for H1
        msg = "HRR %s and FSDR %s both unreachable" % (H1, F1)
        self.assertIn(msg, r["data"]["failures"])
        self.assertEqual(step(r, "hrr:" + H1), [["hrr:" + H1, "FAIL", msg]])
        self.assertIn("status: HRR %s [FAIL]" % H1, r["lines"])
        self.assertEqual(len(r["data"]["failures"]), 1)  # others unaffected

    def test_all_down_fails_all_three_and_still_reboots_and_waits(self):
        r = self.go(up=[])
        self.assertEqual(hosts_updated(r), [])
        self.assertEqual(len(r["data"]["failures"]), 3)
        kinds = [e[0] for e in r["events"]]
        self.assertIn("reboot_hrrs", kinds)             # behaviour kept as-is
        self.assertIn("wait_for_ping", kinds)

    def test_only_the_host_ip_differs_on_fallback(self):
        up_all = self.go(up=ALL_HRR)
        fb = self.go(up=[H2, H3, F1])
        a, b = updates(up_all)[0], updates(fb)[0]
        self.assertEqual(a[a.index("--host") + 1], H1)
        self.assertEqual(b[b.index("--host") + 1], F1)
        a2 = [x for x in a]; a2[a2.index("--host") + 1] = F1
        self.assertEqual(a2, b)                          # identical command otherwise (incl. --verbose)
        self.assertIn("--verbose", b)

    def test_update_failure_over_fsdr_is_reported_with_via(self):
        r = self.go(up=[H2, H3, F1], update_rc={F1: 99})
        self.assertEqual(step(r, "hrr:" + H1)[0][1], "FAIL")
        self.assertIn("via FSDR " + F1, r["data"]["failures"][0])

    def test_one_dropped_packet_does_not_divert_to_fsdr(self):
        # HRR answers on the 2nd try -> still updated directly
        out = subprocess.run([PY, "-I", "-c", r'''
import sys, os, json
sys.path.insert(0, %r); sys.dont_write_bytecode = True; os.chdir(%r)
from unittest import mock
import software_update as m
seq = iter([set(), {"%s"}])
with mock.patch.object(m, "fping_alive", lambda ips: next(seq)), mock.patch.object(m.time, "sleep", lambda s: None):
    print("@@" + json.dumps(m.resolve_hrr_target("%s")))
''' % (TREE, TREE, H1, H1)], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(out.stdout.split("@@")[1])[2], "hrr", out.stderr[-1500:])

    def test_hrr_reachability_is_checked_before_each_update(self):
        r = self.go(up=ALL_HRR)
        ev = [e for e in r["events"] if e[0] in ("fping", "run")]
        # each run is preceded by a ping of that HRR
        for i, e in enumerate(ev):
            if e[0] == "run":
                host = e[1][e[1].index("--host") + 1]
                self.assertEqual(ev[i - 1], ["fping", [host]])

    def test_fping_missing_behaves_as_before_no_fallback(self):
        r = self.go(up=[], fping_missing=True)
        self.assertEqual(hosts_updated(r), ALL_HRR)      # no check possible -> run directly, like main

    def test_kept_as_is_reboot_and_wait_use_the_hrr_addresses(self):
        r = self.go(up=[H2, H3, F1])
        w = [e for e in r["events"] if e[0] == "wait_for_ping"][-1]   # last one = the HRR wait (engine also pings VSCs earlier)
        self.assertEqual(w[1], ALL_HRR)
        self.assertIn(["reboot_hrrs"], r["events"])

    def test_declined_confirm_unchanged(self):
        r = self.go(up=ALL_HRR, skip_conf=True)
        self.assertEqual(len(updates(r)), 3)


class DryRunBase:
    def test_dry_all_up_is_unchanged(self):
        r = self.go(up=ALL_HRR, dry=True)
        ps = [e for e in r["events"] if e[0] == "ping_step"]
        self.assertEqual(ps, [["ping_step", ALL_HRR]])
        self.assertEqual(updates(r), [])

    def test_dry_reports_fsdr_when_hrr_down_and_fsdr_up(self):
        r = self.go(up=[H2, H3, F1], dry=True)
        ps = [e for e in r["events"] if e[0] == "ping_step"]
        self.assertEqual(ps, [["ping_step", [F1, H2, H3]]])
        self.assertTrue(any("FSDR %s answers" % F1 in l for l in r["lines"]))
        self.assertEqual(updates(r), [])

    def test_dry_both_down_still_reports_the_hrr_as_down(self):
        r = self.go(up=[H2, H3], dry=True)
        self.assertEqual([e for e in r["events"] if e[0] == "ping_step"], [["ping_step", ALL_HRR]])



class ItlRealUpdate(PathMixin, RealUpdateBase, unittest.TestCase): WHICH, LAB = "itl", "itl1"
class EngineScitl2RealUpdate(PathMixin, RealUpdateBase, unittest.TestCase): WHICH, LAB = "engine", "scitl2"
class EngineScitl1RealUpdate(PathMixin, RealUpdateBase, unittest.TestCase): WHICH, LAB = "engine", "scitl1"
class EngineCritlRealUpdate(PathMixin, RealUpdateBase, unittest.TestCase): WHICH, LAB = "engine", "critl"
class ItlDryRun(PathMixin, DryRunBase, unittest.TestCase): WHICH, LAB = "itl", "itl1"
class EngineDryRun(PathMixin, DryRunBase, unittest.TestCase): WHICH, LAB = "engine", "scitl2"


class Mcl(unittest.TestCase):
    """mcl's HRRs (.146.x) have no FSDR mapping: no fallback, nothing pinged, as before."""
    M1, M2 = "192.168.146.160", "192.168.146.162"

    def test_mcl_updates_directly_and_never_pings(self):
        r = run_scn(TREE, up=[], which="engine", lab="mcl")
        self.assertEqual(hosts_updated(r), [self.M1, self.M2])
        self.assertEqual([e for e in r["events"] if e[0] == "fping"], [])
        self.assertEqual(r["data"]["failures"], [])

    def test_mcl_dry_run_readout_unchanged(self):
        r = run_scn(TREE, up=[], dry=True, which="engine", lab="mcl")
        self.assertEqual([e for e in r["events"] if e[0] == "ping_step"], [["ping_step", [self.M1, self.M2]]])
        self.assertEqual([e for e in r["events"] if e[0] == "fping"], [])

    def test_mcl_identical_to_main(self):
        with tempfile.TemporaryDirectory() as base:
            p = subprocess.run("git -C %s archive main | tar -x -C %s" % (TREE, base),
                               shell=True, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            for kw in (dict(up=[]), dict(up=[], update_rc=1), dict(up=[], dry=True)):
                new = run_scn(TREE, which="engine", lab="mcl", **kw)
                old = run_scn(base, which="engine", lab="mcl", **kw)
                self.assertEqual(new, old, kw)


class SharedHelper(unittest.TestCase):
    def test_itl_and_engine_share_one_helper_and_one_mapping(self):
        r = subprocess.run([PY, "-I", "-c",
                            "import sys; sys.path.insert(0, %r); sys.dont_write_bytecode=True\n"
                            "import itl_software_update as i, software_update as s\n"
                            "print(i.update_hrr_host is s.update_hrr_host, i.dry_run_hrr_hosts is s.dry_run_hrr_hosts,"
                            " hasattr(i, 'HRR_FSDR_BY_HRR'), sorted(s.HRR_FSDR_BY_HRR.items()))" % TREE],
                           capture_output=True, text=True, timeout=60)
        self.assertTrue(r.stdout.startswith("True True False"), r.stdout + r.stderr[-1500:])
        self.assertIn("('192.168.144.162', '192.168.144.227')", r.stdout)

    def test_mapping_covers_exactly_the_shared_hrr_hosts(self):
        r = subprocess.run([PY, "-I", "-c",
                            "import sys; sys.path.insert(0, %r); sys.dont_write_bytecode=True\n"
                            "import software_update as s\n"
                            "print(sorted(s.HRR_FSDR_BY_HRR) == sorted(s.HRR_HOSTS), "
                            "any(h in s.HRR_FSDR_BY_HRR for h in s.HRR_HOSTS_BY_LAB['mcl']))" % TREE],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.split(), ["True", "False"], r.stderr[-1500:])


class Unchanged(unittest.TestCase):
    def test_hrrs_reachable_identical_to_main_itl_and_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = os.environ.get("BASE") or tmp
            if not os.environ.get("BASE"):
                p = subprocess.run("git -C %s archive main | tar -x -C %s" % (TREE, base),
                                   shell=True, capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
            def norm(res, dry):
                n = {"cmds": updates(res), "lines": res["lines"], "data": res["data"], "stopped": res["stopped"]}
                if not dry:   # the new code pings before each update; drop only those fping events
                    n["tail"] = [e for e in res["events"] if e[0] not in ("fping", "run")]
                return n
            for which, lab in (("itl", "itl1"), ("engine", "scitl2"), ("engine", "critl")):
                for kw in (dict(up=ALL_HRR), dict(up=ALL_HRR + ALL_FSDR), dict(up=ALL_HRR, update_rc=1),
                           dict(up=ALL_HRR, update_rc={H2: 99}), dict(up=ALL_HRR, skip_conf=False),
                           dict(up=ALL_HRR, dry=True)):
                    new = run_scn(TREE, which=which, lab=lab, **kw)
                    old = run_scn(base, which=which, lab=lab, **kw)
                    dry = bool(kw.get("dry"))
                    self.assertEqual(norm(new, dry), norm(old, dry), (which, lab, kw))
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--driver":
        driver(sys.argv[2], sys.argv[3], sys.argv[4], set(json.loads(sys.argv[5])), json.loads(sys.argv[6]),
               json.loads(sys.argv[7]), json.loads(sys.argv[8]), json.loads(sys.argv[9]))
    else:
        unittest.main(verbosity=2)
