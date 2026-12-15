#!/usr/bin/env python3
"""feature/itl-manual-podl: run_stage_3.py self-contained init scripts + failure reporting. No lab.
Run: ~/venvs/itl_venv/bin/python3 ~/lab-team/state/stage3_tests.py"""
import contextlib, hashlib, importlib.util, io, os, subprocess, sys, tempfile, unittest
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/repos/git.na.joby.aero/lab-automation"))
STAGING = os.path.expanduser("~/lab-team/staging/stage3_scripts")


def load():
    spec = importlib.util.spec_from_file_location("run_stage_3", os.path.join(TREE, "run_stage_3.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


class Layout(unittest.TestCase):
    def test_scripts_in_repo_identical_to_staging(self):
        m = load()
        for n in ("itl_prop_gain_half.py", "parameter_initializer_qie_neried.py", "parameter_initializer_csie_neried.py"):
            a = open(os.path.join(m.INIT_SCRIPT_DIR, n), "rb").read()
            self.assertEqual(hashlib.sha256(a).hexdigest(), hashlib.sha256(open(os.path.join(STAGING, n), "rb").read()).hexdigest())

    def test_script_dir_relative_to_file_and_no_inverterguis_script_paths(self):
        m = load(); src = open(os.path.join(TREE, "run_stage_3.py")).read()
        self.assertEqual(m.INIT_SCRIPT_DIR, os.path.join(TREE, "lab_configs", "itl1", "inverter_init"))
        self.assertNotIn('~/InverterGUIs/itl', src); self.assertNotIn('~/InverterGUIs/param', src)
        self.assertEqual(m.INVERTER_TOOLS_DIR, os.path.expanduser("~/InverterGUIs"))


class Run(unittest.TestCase):
    def setUp(self):
        self.m = load(); self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.scripts = os.path.join(self.tmp.name, "scripts"); self.tools = os.path.join(self.tmp.name, "tools")
        os.makedirs(self.scripts); os.makedirs(self.tools)
        open(os.path.join(self.tools, "InverterTools.py"), "w").write("MARK = 'tools-ok'\n")
        self.m.INIT_SCRIPT_DIR = self.scripts; self.m.INVERTER_TOOLS_DIR = self.tools

    def script(self, name, body): open(os.path.join(self.scripts, name), "w").write(body)

    def run_it(self, name, station="1"):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = self.m.run_init_script(name, station)
        return ok, buf.getvalue()

    def test_inverter_tools_resolves_via_pythonpath(self):
        self.script("ok.py", "import sys, InverterTools as IT\nsys.exit(0 if IT.MARK == 'tools-ok' else 9)\n")
        ok, _ = self.run_it("ok.py"); self.assertTrue(ok); self.assertEqual(self.m.INIT_FAILURES, [])

    def test_existing_pythonpath_preserved(self):
        self.script("p.py", "import os, sys\nsys.exit(0 if os.environ['PYTHONPATH'].endswith(os.pathsep + 'KEEP') else 9)\n")
        with mock.patch.dict(os.environ, {"PYTHONPATH": "KEEP"}):
            ok, _ = self.run_it("p.py")
        self.assertTrue(ok)

    def test_args_passed(self):
        self.script("a.py", "import sys\nsys.exit(0 if sys.argv[1:] == ['--fast', 'A2'] else 9)\n")
        self.assertTrue(self.run_it("a.py", "A2")[0])

    def test_nonzero_exit_recorded_with_error(self):
        self.script("bad.py", "import sys\nsys.exit(3)\n")
        ok, out = self.run_it("bad.py", "6")
        self.assertFalse(ok); self.assertIn("ERROR", out); self.assertIn("exited 3", out)
        self.assertEqual(self.m.INIT_FAILURES, [("bad.py", "6", "bad.py exited 3")])

    def test_import_error_in_script_fails(self):
        self.script("imp.py", "import InverterToolsMissing\n")
        self.assertFalse(self.run_it("imp.py")[0]); self.assertEqual(len(self.m.INIT_FAILURES), 1)

    def test_missing_script_fails_clearly(self):
        ok, out = self.run_it("nope.py")
        self.assertFalse(ok); self.assertIn("script not found", out)

    def test_launch_exception_recorded(self):
        self.script("ok.py", "")
        with mock.patch.object(self.m.subprocess, "run", side_effect=OSError("no python3")):
            ok, out = self.run_it("ok.py")
        self.assertFalse(ok); self.assertIn("could not launch", out)


class Main(unittest.TestCase):
    def drive(self, rc_by_script, argv):
        m = load(); calls = []
        def fake_run(cmd, **k):
            if cmd[0] == "ping": return mock.Mock(returncode=0)
            calls.append(os.path.basename(cmd[1])); return mock.Mock(returncode=rc_by_script.get(os.path.basename(cmd[1]), 0))
        buf = io.StringIO(); code = None
        with mock.patch.object(m.subprocess, "run", fake_run), mock.patch.object(m.time, "sleep", lambda s: None), \
             mock.patch.object(m.os.path, "isfile", lambda p: True), mock.patch.object(sys, "argv", ["run_stage_3.py"] + argv), \
             contextlib.redirect_stdout(buf):
            try: m.main()
            except SystemExit as e: code = e.code
        return calls, buf.getvalue(), code

    def test_success_prints_complete_exit_zero(self):
        calls, out, code = self.drive({}, ["-s", "1", "A2"])
        self.assertIn("Stage 3 Complete", out); self.assertNotIn("INCOMPLETE", out); self.assertIsNone(code)
        self.assertIn("itl_prop_gain_half.py", calls); self.assertIn("parameter_initializer_qie_neried.py", calls)
        self.assertNotIn("parameter_initializer_csie_neried.py", calls)       # still gated off

    def test_failure_never_says_complete_and_exits_1(self):
        calls, out, code = self.drive({"itl_prop_gain_half.py": 1}, ["-s", "1", "A2"])
        self.assertNotIn("Stage 3 Complete", out); self.assertIn("INCOMPLETE", out); self.assertEqual(code, 1)
        self.assertIn("parameter_initializer_qie_neried.py", calls)           # later stations still attempted

    def test_all_emulated_failure(self):
        _, out, code = self.drive({"parameter_initializer_qie_neried.py": 2}, [])
        self.assertEqual(code, 1); self.assertNotIn("Stage 3 Complete", out)


if __name__ == "__main__":
    unittest.main()
