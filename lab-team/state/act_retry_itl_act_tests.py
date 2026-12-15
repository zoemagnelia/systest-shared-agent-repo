#!/usr/bin/env python3
"""feature/act-retry-and-itl-act-update. Mocked; no lab.
Run: TREE=<worktree> ~/venvs/itl_venv/bin/python3 ~/lab-team/state/act_retry_itl_act_tests.py"""
import contextlib, io, os, re, sys, unittest
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox"))
sys.path.insert(0, TREE); sys.dont_write_bytecode = True; os.chdir(TREE)
import software_update as se
import itl_software_update as itl

CMD = ("act load --env hardware_emulation_inhabited --build-tag s4tc-v3.12 "
       "--build-name all_zynq_safe_rtos --include VehicleSensorComputer --ignore-scrns")


class R:
    def __init__(self): self.f = []
    def add_failure(self, l): self.f.append(l)


class Fix1(unittest.TestCase):
    def go(self, reason="load reported failures"):
        r, lines = R(), []
        with mock.patch.object(se, "info", side_effect=lines.append):
            se.report_load_failure(r, "vehicle_sensor_lru:hw", reason, CMD)
        return r, lines

    def test_command_on_own_line_unchanged_and_labelled(self):
        r, lines = self.go()
        self.assertIn("retry this group manually", lines[0])
        self.assertEqual(lines[1], "        " + CMD)

    def test_summary_entry_command_on_own_indented_line(self):
        r, _ = self.go()
        self.assertEqual(r.f, ["vehicle_sensor_lru:hw: load reported failures — retry manually:\n      " + CMD])

    def test_exception_reason_text_kept(self):
        r, _ = self.go("boom")
        self.assertTrue(r.f[0].startswith("vehicle_sensor_lru:hw: boom — retry manually:\n"))

    def test_summary_rendering_is_clean(self):
        r, _ = self.go()
        out = "\n".join(f"  • {x}" for x in r.f).splitlines()
        self.assertEqual(out[1].strip(), CMD)   # command alone on its own line

    def test_both_engines_print_hint_right_after_fail_status_line(self):
        for f in ("software_update.py", "itl_software_update.py"):
            with open(f) as fh: t = fh.read()
            self.assertNotIn("add_failure(f\"{step_name}: load reported failures", t)
            self.assertEqual(len(re.findall(r'status_line\(step_name, "FAIL"\)\n\s+report_load_failure\(', t)), 2, f)


class Fix2(unittest.TestCase):
    def test_itl_uses_shared_act_update(self):
        self.assertIs(itl.act_update, se.act_update)

    def test_call_placement_and_args(self):
        with open("itl_software_update.py") as f: t = f.read()
        m = t.index("act_update(results, LAB_NAME, args.dry_run)")
        self.assertTrue(t.index('info(f"Log file:') < m < t.index("hardware = load_hardware_config(LAB_NAME"))
        self.assertTrue(m < t.index('section("Lab Power Check")') < t.index('section("Phase 1'))

    def test_act_update_itl1_updates_maint_and_sim(self):
        calls = []
        def run(cmd, **kw):
            calls.append(cmd); return mock.Mock(returncode=0, stdout="Client Version: 1.2.3", stderr="")
        class Res:
            data = {}
            steps = []
            def step(s, n, st, d="", fields=None): s.steps.append((n, st))
            def add_failure(s, l): raise AssertionError(l)
        r = Res()
        env = {"SIM_PC_USER": "joby", "SIM_PC_IP": "10.21.132.64", "SIM_PC_PASS": "p"}
        with mock.patch.object(se.subprocess, "run", side_effect=run), mock.patch.dict(os.environ, env), \
             mock.patch.object(se, "log_only"), mock.patch.object(se, "info"), mock.patch.object(se, "section"), \
             mock.patch.object(se, "status_line"):
            se.act_update(r, "itl1", False)
        self.assertEqual(r.steps, [("act_update", "OK")])
        self.assertIn("./setup.sh && act start", calls[0][-1])                      # maint PC
        self.assertEqual(calls[1][:3], ["sshpass", "-p", "p"]); self.assertIn("joby@10.21.132.64", calls[1])
        self.assertIn("./setup.sh && act start", calls[1][-1])                      # sim PC

    def test_dry_skips_setup_sh(self):
        calls = []
        def run(cmd, **kw): calls.append(cmd); return mock.Mock(returncode=0, stdout="x: 1", stderr="")
        class Res:
            data = {}
            def step(s, *a, **k): pass
            def add_failure(s, l): pass
        with mock.patch.object(se.subprocess, "run", side_effect=run), \
             mock.patch.dict(os.environ, {"SIM_PC_USER": "u", "SIM_PC_IP": "i", "SIM_PC_PASS": "p"}), \
             mock.patch.object(se, "log_only"), mock.patch.object(se, "info"), mock.patch.object(se, "section"), \
             mock.patch.object(se, "status_line"):
            se.act_update(Res(), "itl1", True)
        self.assertNotIn("setup.sh", calls[0][-1])


class Fix3(unittest.TestCase):
    """act_update must not crash when SIM_PC_* is unset: sim step skipped with WARN, maint still runs."""
    def run_it(self, env, lab="itl1", maint_rc=0):
        calls = []
        def run(cmd, **kw):
            calls.append(cmd); return mock.Mock(returncode=maint_rc if len(calls) == 1 else 0,
                                                stdout="Client Version: 1.2.3", stderr="")
        class Res:
            def __init__(s): s.data, s.steps, s.warn, s.fail = {}, [], [], []
            def step(s, n, st, d="", fields=None): s.steps.append((n, st, d))
            def add_warning(s, l): s.warn.append(l)
            def add_failure(s, l): s.fail.append(l)
        r = Res()
        clean = {k: "" for k in ("SIM_PC_USER", "SIM_PC_IP", "SIM_PC_PASS")}; clean.update(env)
        with mock.patch.object(se.subprocess, "run", side_effect=run), mock.patch.dict(os.environ, clean), \
             mock.patch.object(se, "log_only"), mock.patch.object(se, "info"), mock.patch.object(se, "section"), \
             mock.patch.object(se, "status_line"):
            se.act_update(r, lab, False)
        return r, calls

    def test_all_unset_warns_and_maint_runs(self):
        r, calls = self.run_it({})
        self.assertEqual(r.steps[0][:2], ("act_update", "WARN"))
        self.assertIn("SIM_PC_* not set — sim-PC ACT update skipped", r.steps[0][2])
        self.assertTrue(r.warn); self.assertFalse(r.fail)
        self.assertFalse(any(c[0] == "sshpass" for c in calls))
        self.assertIn("./setup.sh && act start", calls[0][-1])   # maint ran
        self.assertEqual(len(calls), 2)                          # maint + act --version only

    def test_each_single_missing_var_skips(self):
        full = {"SIM_PC_USER": "u", "SIM_PC_IP": "i", "SIM_PC_PASS": "p"}
        for k in full:
            r, calls = self.run_it({x: v for x, v in full.items() if x != k})
            self.assertEqual(r.steps[0][1], "WARN", k)
            self.assertFalse(any(c[0] == "sshpass" for c in calls))

    def test_all_set_unchanged(self):
        r, calls = self.run_it({"SIM_PC_USER": "u", "SIM_PC_IP": "i", "SIM_PC_PASS": "p"})
        self.assertEqual(r.steps[0][:2], ("act_update", "OK")); self.assertFalse(r.warn)
        self.assertEqual(calls[1][:3], ["sshpass", "-p", "p"])

    def test_maint_failure_still_fails_when_sim_skipped(self):
        r, _ = self.run_it({}, maint_rc=2)
        self.assertEqual(r.steps[0][1], "FAIL"); self.assertTrue(r.fail)

    def test_mcl_unchanged(self):
        r, calls = self.run_it({}, lab="mcl")
        self.assertEqual(r.steps[0][:2], ("act_update", "OK")); self.assertFalse(r.warn)


if __name__ == "__main__":
    unittest.main(verbosity=1)
