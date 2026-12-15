#!/usr/bin/env python3
"""feature/itl-manual-podl: sim_update() starts the simulation after the launcher is up. Mocked; no lab.
Run: ~/venvs/itl_venv/bin/python3 ~/lab-team/state/sim_start_tests.py"""
import contextlib, io, os, sys, unittest
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/repos/git.na.joby.aero/lab-automation"))
sys.path.insert(0, TREE); sys.dont_write_bytecode = True; os.chdir(TREE)
import software_update as se


class St:
    def __init__(self, ok=True, running=True): self.action_succeeded = ok; self.running = running
    def __repr__(self): return "St(ok=%s)" % self.action_succeeded


class Sim:
    """fail = (method_name, "status"|"raise") to make one call fail."""
    def __init__(self, calls, fail=None, running=True):
        self.c, self.fail, self._running = calls, fail, running
    def _do(self, name):
        self.c.append(name)
        # failures only apply to the post-launcher sequence (the pre-checkout stop/clean is unchanged, existing code)
        if self.fail and self.fail[0] == name and "start_launcher" in self.c:
            if self.fail[1] == "raise": raise RuntimeError("boom")
            return St(ok=False)
        return St()
    def launcher_status(self): self.c.append("launcher_status"); return St(running=self._running)
    def stop_simulations(self): return self._do("stop_simulations")
    def clean_simulations(self): return self._do("clean_simulations")
    def configure_simulations(self, start_after_configuring=False): return self._do("configure_simulations")
    def start_simulations(self): return self._do("start_simulations")
    def simulation_status(self): self.c.append("simulation_status"); return "SS"
    def stop_sim_lab_launcher(self, is_forced_stop=False): self.c.append("stop_launcher")
    def checkout(self, tag): self.c.append("checkout:" + tag); return "ok"
    def start_sim_lab_launcher(self): self.c.append("start_launcher"); return "ok"


def run(fail=None, running=True):
    calls = []
    buf = io.StringIO()
    with mock.patch.object(se, "SimController", lambda: Sim(calls, fail, running)), contextlib.redirect_stdout(buf):
        se.sim_update("tag1")
    return calls, buf.getvalue()


class T(unittest.TestCase):
    TAIL = ["start_launcher", "launcher_status", "stop_simulations", "clean_simulations",
            "configure_simulations", "start_simulations", "simulation_status"]

    def test_four_commands_in_order_after_launcher_up_then_status(self):
        calls, out = run()
        self.assertEqual(calls[-7:], self.TAIL)
        self.assertNotIn(se.SIM_START_WARNING_MARKER, out)

    def test_order_full_launcher_running(self):
        calls, _ = run()
        self.assertEqual(calls, ["launcher_status", "stop_simulations", "clean_simulations", "stop_launcher",
                                 "checkout:tag1"] + self.TAIL)

    def test_launcher_not_running_path_still_runs_sequence(self):
        calls, _ = run(running=False)
        self.assertEqual(calls, ["launcher_status", "checkout:tag1"] + self.TAIL)

    def test_each_step_failure_warns_and_stops_sequence(self):
        order = ["stop_simulations", "clean_simulations", "configure_simulations", "start_simulations"]
        for how in ("status", "raise"):
            for k, name in enumerate(order):
                calls, out = run(fail=(name, how))
                seq = calls[calls.index("start_launcher") + 2:]
                self.assertEqual(seq, order[:k + 1])        # stops at the failing step, no status call
                self.assertIn(se.SIM_START_WARNING_MARKER, out)
                self.assertIn("simulation " + name.split("_")[0], out)

    def test_warn_helper(self):
        class R:
            w = []
            def add_warning(self, l): self.w.append(l)
        r = R()
        se.warn_if_sim_start_failed(r, "x\n" + se.SIM_START_WARNING_MARKER + " simulation start errored: boom\n")
        self.assertEqual(r.w, ["sim update: simulation start errored: boom"])
        r.w.clear(); se.warn_if_sim_start_failed(r, "all good"); se.warn_if_sim_start_failed(r, None)
        self.assertEqual(r.w, [])

    def test_itl_sim_phase_adds_warning_but_step_ok(self):
        import itl_software_update as m
        class FR:
            def __init__(s): s.steps = []; s.w = []; s.f = []
            def step(s, n, st, d="", fields=None): s.steps.append((n, st, d))
            def add_warning(s, l): s.w.append(l)
            def add_failure(s, l): s.f.append(l)
        class A: dry_run = False; skip_conf = True; build_tag = "t"; load_by_build_name = False
        res = FR()
        out = se.SIM_START_WARNING_MARKER + " simulation start errored: boom"
        with mock.patch.object(m, "run_remote_sim_update", lambda t: (0, out)), \
             mock.patch.object(m, "section", lambda *a: None), mock.patch.object(m, "info", lambda *a: None), \
             mock.patch.object(m, "status_line", lambda *a, **k: None):
            m.run_sim_phase(A(), res, {})
        self.assertEqual(res.steps, [("sim_update", "OK", "")]); self.assertEqual(res.f, [])
        self.assertEqual(res.w, ["sim update: simulation start errored: boom"])


if __name__ == "__main__":
    unittest.main()
