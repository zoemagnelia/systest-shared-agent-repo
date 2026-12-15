#!/usr/bin/env python3
"""feature/itl-manual-podl: shared podl_settle_delay + scitl engine settles.

Each scenario drives the REAL software_update.main() (scitl2) of a given tree in
a subprocess (this file re-execs as the driver) with every lab-touching call
mocked, and aborts right after the "Restore VSC PoDL Numbers" block. The driver
returns the ordered event list. Never touches a lab.

Run:  ~/venvs/itl_venv/bin/python3 ~/lab-team/state/settle_tests.py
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


def driver(tree, groups, lab_powered):
    import contextlib
    import io
    from unittest import mock
    sys.path.insert(0, tree)
    sys.dont_write_bytecode = True
    os.chdir(tree)
    os.environ["LAB_NAME"] = "scitl2"
    events = []
    import software_update as m

    class Stop(Exception):
        pass

    class FakeResults:
        def __init__(self, *a, **k):
            self.data = {"steps": [], "warnings": [], "failures": [], "success": True, "load_reports": []}
        def step(self, name, status, detail="", fields=None): events.append(["step", name, status])
        def add_failure(self, line): events.append(["failure"])
        def add_warning(self, line): events.append(["warning"])
        def scan(self, *a, **k): return []
        def finalize(self, *a, **k): pass
        def write(self, *a, **k): return "/tmp/x.json"

    def env(name):
        return {"name": name, "build_name": "all_zynq_2p1", "pdif_tag": "t"}

    hw = {}
    for g in groups:
        hw[g] = {"lru_list": ["lru1"], "environments": [env(g + "_env")]}

    def ev(name, *keep):
        def f(*a, **k):
            events.append([name] + [a[i] for i in keep])
        return f

    def podl(data, **k):
        events.append(["podl_push"]); return {"energised_unexpectedly": False}

    def stop(*a, **k):
        raise Stop()

    patches = [
        mock.patch.object(m, "info", lambda *a, **k: None),
        mock.patch.object(m, "section", lambda t, *a, **k: events.append(["section", t])),
        mock.patch.object(m, "status_line", lambda *a, **k: None),
        mock.patch.object(m, "setup_logging", lambda *a, **k: "/tmp/f.log"),
        mock.patch.object(m, "Results", FakeResults),
        mock.patch.object(m, "act_update", lambda *a, **k: None),
        mock.patch.object(m, "load_hardware_config", lambda *a, **k: hw),
        mock.patch.object(m, "get_software_version_numbers", lambda *a, **k: ([3], [3, 1])),
        mock.patch.object(m, "lab_is_powered", lambda: lab_powered),
        mock.patch.object(m, "podl_launcher_client", podl),
        mock.patch.object(m, "check_podl_energise_result",
                          lambda r, res, label: events.append(["check", label])),
        mock.patch.object(m, "print_podl_numbers", lambda *a, **k: None),
        mock.patch.object(m, "wait_for_ping", lambda label, ips, *a, **k: (events.append(["ping", label]), True)[1]),
        mock.patch.object(m, "lru_ping_check", lambda *a, **k: events.append(["lru_ping_check"])),
        mock.patch.object(m, "confirm", lambda *a, **k: True),
        mock.patch.object(m, "print_group_details", lambda *a, **k: None),
        mock.patch.object(m, "load_zynq", lambda *a, **k: events.append(["load_zynq", a[0]])),
        mock.patch.object(m, "switch_network_mode", lambda *a, **k: None),
        mock.patch.object(m, "get_radio_force_overrides", lambda *a, **k: []),
        mock.patch.object(m, "verify_and_repair_escs", lambda *a, **k: None),
        mock.patch.object(m, "resolve_build_ref_tag", stop),     # first call AFTER the restore block
        mock.patch.object(m.poe_control, "enable_group", lambda g: events.append(["poe_enable", g])),
        mock.patch.object(m.poe_control, "disable_group", lambda g: events.append(["poe_disable", g])),
        mock.patch.object(sys, "argv", ["software_update.py", "-t", "s4tc-v3-b278", "-v", "vft-5.4.3",
                                        "-p", "inhabited", "-y"]),
    ]
    # settle: record instead of sleeping (absent on the baseline tree -> unpatched there)
    if hasattr(m, "podl_settle_delay"):
        patches.append(mock.patch.object(m, "podl_settle_delay",
                                         lambda s=30, reason="": events.append(["settle", s, reason])))
    code, stopped = None, False
    with contextlib.ExitStack() as st:
        for p in patches:
            st.enter_context(p)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                m.main()
            except Stop:
                stopped = True
            except SystemExit as e:
                code = e.code
    print("@@RESULT@@" + json.dumps({"events": events, "stopped": stopped, "code": code}))


def run_scn(tree, groups, lab_powered=True):
    r = subprocess.run([PY, "-I", __file__, "--driver", tree, json.dumps(groups), json.dumps(lab_powered)],
                       capture_output=True, text=True, timeout=120)
    marker = [l for l in r.stdout.splitlines() if l.startswith("@@RESULT@@")]
    assert marker, "driver failed:\nSTDOUT:\n%s\nSTDERR:\n%s" % (r.stdout[-2000:], r.stderr[-3000:])
    return json.loads(marker[-1][len("@@RESULT@@"):])


def seq(res):
    """Compact ordered view of the interesting events."""
    out = []
    for e in res["events"]:
        k = e[0]
        if k == "step":
            continue
        out.append(":".join(str(x) for x in e[:3] if x != "") if k == "settle" else ":".join(str(x) for x in e[:2]))
    return out


VSC2 = ["vehicle_sensor_lru", "vehicle_sensor_emu"]


class EngineSettle(unittest.TestCase):
    def test_baseline_settles_after_check_before_ping(self):
        s = seq(run_scn(TREE, ["fcc_lru_zynq"]))
        i = s.index("podl_push")
        self.assertEqual(s[i:i + 4], ["podl_push", "check:baseline_podl", "settle:30:baseline PoDL", "ping:VSCs"])

    def test_vsc_power_on_settles_exactly_once_after_poe_switch_before_ping(self):
        r = run_scn(TREE, VSC2)
        s = seq(r)
        self.assertTrue(r["stopped"], "driver did not reach the end of the restore block")
        self.assertEqual(s.count("settle:30:VSC power-on PoDL + PoE switch"), 1)   # NOT once per VSC group
        j = s.index("check:vsc_podl_power_on")
        # push -> check -> PoE switch -> settle -> VSC ping (settle NOT before the PoE switch)
        self.assertEqual(s[j:j + 5], ["check:vsc_podl_power_on", "poe_enable:vsc_boards", "poe_disable:adm_boards",
                                      "settle:30:VSC power-on PoDL + PoE switch", "ping:VSCs"])
        self.assertEqual(s.count("podl_push"), 3)       # baseline + power-on + restore (unchanged count)

    def test_second_vsc_group_ping_has_no_extra_settle(self):
        s = seq(run_scn(TREE, VSC2))
        j = s.index("settle:30:VSC power-on PoDL + PoE switch")
        nxt = s[j + 2:]      # after the first group's ping
        self.assertNotIn("settle:30:VSC power-on PoDL + PoE switch", nxt)

    def test_vsc_power_on_push_itself_runs_once_even_with_two_vsc_groups(self):
        s = seq(run_scn(TREE, VSC2))
        self.assertEqual(s.count("check:vsc_podl_power_on"), 1)

    def test_restore_settles_after_check_before_ping(self):
        s = seq(run_scn(TREE, VSC2))
        j = s.index("check:vsc_podl_restore")
        self.assertEqual(s[j:j + 3], ["check:vsc_podl_restore", "settle:30:VSC PoDL restore", "ping:VSCs"])

    def test_exactly_three_settles_for_a_vsc_run_one_without(self):
        self.assertEqual([x for x in seq(run_scn(TREE, VSC2)) if x.startswith("settle")],
                         ["settle:30:baseline PoDL", "settle:30:VSC power-on PoDL + PoE switch", "settle:30:VSC PoDL restore"])
        self.assertEqual([x for x in seq(run_scn(TREE, ["fcc_lru_zynq"])) if x.startswith("settle")],
                         ["settle:30:baseline PoDL"])    # no VSC groups -> no power-on/restore, as before

    def test_settle_runs_even_when_lab_unpowered(self):
        s = seq(run_scn(TREE, VSC2, lab_powered=False))
        self.assertEqual(len([x for x in s if x.startswith("settle")]), 3)

    def test_flow_identical_to_main_apart_from_the_settles(self):
        base = os.environ.get("BASE")
        if not base:
            tmp = tempfile.TemporaryDirectory(); base = tmp.name; self.addCleanup(tmp.cleanup)
            p = subprocess.run("git -C %s archive main | tar -x -C %s" % (TREE, base),
                               shell=True, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
        for groups in (VSC2, ["fcc_lru_zynq"], ["fcc_lru_zynq"] + VSC2, []):
            for powered in (True, False):
                new, old = run_scn(TREE, groups, powered), run_scn(base, groups, powered)
                self.assertTrue(new["stopped"] == old["stopped"] and new["code"] == old["code"])
                self.assertEqual([e for e in new["events"] if e[0] != "settle"], old["events"], (groups, powered))
                self.assertFalse([e for e in old["events"] if e[0] == "settle"])


def load_func_outputs(tree):
    """Run each tree's podl_settle_delay with time.sleep/info recorded."""
    code = r'''
import sys, json, os
sys.path.insert(0, %r); sys.dont_write_bytecode = True; os.chdir(%r)
from unittest import mock
sleeps, lines = [], []
%s
with mock.patch("time.sleep", lambda s: sleeps.append(s)), mock.patch.object(mod, "info", lambda m="", *a, **k: lines.append(m)):
    mod.podl_settle_delay(30, "why"); mod.podl_settle_delay(7); mod.podl_settle_delay(4, "x")
print("@@" + json.dumps([sleeps, lines, getattr(mod.podl_settle_delay, "__module__", "")]))
'''
    return code


class SharedFunction(unittest.TestCase):
    def run_func(self, tree, modname):
        code = load_func_outputs(tree) % (tree, tree, "import %s as mod" % modname)
        r = subprocess.run([PY, "-I", "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return json.loads([l for l in r.stdout.splitlines() if l.startswith("@@")][-1][2:])

    def test_itl_uses_the_engines_function_object(self):
        r = subprocess.run([PY, "-I", "-c",
                            "import sys; sys.path.insert(0, %r); sys.dont_write_bytecode=True\n"
                            "import itl_software_update as i, software_update as s\n"
                            "print(i.podl_settle_delay is s.podl_settle_delay, s.podl_settle_delay.__module__)" % TREE],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.split()[0], "True", r.stderr[-1500:])
        self.assertEqual(r.stdout.split()[1], "software_update")

    def test_itl_has_no_local_definition_any_more(self):
        with open(os.path.join(TREE, "itl_software_update.py")) as f:
            self.assertNotIn("def podl_settle_delay", f.read())

    def test_behaviour_identical_to_the_old_itl_implementation(self):
        base = tempfile.TemporaryDirectory(); self.addCleanup(base.cleanup)
        p = subprocess.run("git -C %s archive main | tar -x -C %s" % (TREE, base.name),
                           shell=True, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        old = self.run_func(base.name, "itl_software_update")      # main's ITL-local version
        new = self.run_func(TREE, "software_update")                # the moved shared version
        self.assertEqual(new[0], old[0])   # same sleep pattern
        self.assertEqual(new[1], old[1])   # same announced text
        self.assertEqual(sum(new[0][:6]), 30)

    def test_itl_phase_settles_unchanged(self):
        with open(os.path.join(TREE, "itl_software_update.py")) as f:
            src = f.read()
        self.assertIn('"Phase 1 emulated PoDL, post-REMOTE")', src)   # automated label unchanged
        self.assertIn('podl_settle_delay(30, "Phase 1 emulated PoDL, post-manual-set" if args.manual_podl', src)
        self.assertIn('podl_settle_delay(30, "Phase 2 mode4c PoDL")', src)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--driver":
        driver(sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4]))
    else:
        unittest.main(verbosity=2)
