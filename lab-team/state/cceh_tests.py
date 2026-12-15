#!/usr/bin/env python3
"""lab-team#cceh tests: hard-stop of the in-flight build container + detection.

Hermetic: a fake `docker` on PATH (records every call, models containers with
labels, honours --filter label=...), real bash for stop_automation_build.sh,
and llab_gui's methods run on a fake `self` with tkinter/yaml/dotenv stubbed
(no display needed). Never touches a live lab.

Run:  ~/venvs/itl_venv/bin/python3 ~/lab-team/state/cceh_tests.py
      TREE=<path> overrides the tree under test (default: dev-sandbox).
"""
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

TREE = os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox"))
SCRIPT = os.path.join(TREE, "scheduler", "stop_automation_build.sh")

MAESTRO = {"service": "joby-maestro-launcher", "oneoff": "True"}

# Fake docker: state in $FAKE_DOCKER_STATE (json list of containers), call log
# in $FAKE_DOCKER_LOG. `ps` honours repeated --filter label=k=v (AND).
# `stop`/`kill` remove the named ids unless FAKE_DOCKER_STOP_FAILS=1 (stop
# does nothing, kill works) or FAKE_DOCKER_IMMORTAL=1 (nothing works).
FAKE_DOCKER = r'''#!/usr/bin/env python3
import json, os, sys
st = os.environ["FAKE_DOCKER_STATE"]
with open(os.environ["FAKE_DOCKER_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
cs = json.load(open(st))
a = sys.argv[1:]
if os.environ.get("FAKE_DOCKER_DOWN") == "1":
    sys.stderr.write("Cannot connect to the Docker daemon\n"); sys.exit(1)
cmd = a[0]
if cmd == "ps":
    flt = [a[i + 1] for i, x in enumerate(a) if x == "--filter"]
    out = []
    for c in cs:
        ok = True
        for fl in flt:
            assert fl.startswith("label=")
            k, _, v = fl[len("label="):].partition("=")
            lab = {"com.docker.compose.service": c.get("service"),
                   "com.docker.compose.oneoff": c.get("oneoff")}
            if lab.get(k) != v:
                ok = False
        if ok:
            out.append(c["id"])
    if out:
        print("\n".join(out))
elif cmd == "inspect":
    print("/" + a[-1] + " (img)")
elif cmd in ("stop", "kill"):
    ids = [x for x in a[1:] if not x.startswith("-") and not x.isdigit()]
    if os.environ.get("FAKE_DOCKER_IMMORTAL") == "1":
        sys.exit(0)
    if cmd == "stop" and os.environ.get("FAKE_DOCKER_STOP_FAILS") == "1":
        sys.exit(1)
    json.dump([c for c in cs if c["id"] not in ids], open(st, "w"))
'''


class Env:
    def __init__(self, containers):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        os.makedirs(os.path.join(d, "bin"))
        with open(os.path.join(d, "bin", "docker"), "w") as f:
            f.write(FAKE_DOCKER)
        os.chmod(os.path.join(d, "bin", "docker"), 0o755)
        # hermetic: the script's `sudo -n docker` fallback must never reach a real sudo/docker
        with open(os.path.join(d, "bin", "sudo"), "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(d, "bin", "sudo"), 0o755)
        self.state = os.path.join(d, "state.json")
        self.log = os.path.join(d, "calls.log")
        open(self.log, "w").close()
        with open(self.state, "w") as f:
            json.dump(containers, f)
        self.env = dict(os.environ, PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"],
                        FAKE_DOCKER_STATE=self.state, FAKE_DOCKER_LOG=self.log)

    def run(self, *args, **extra):
        env = dict(self.env, **extra)
        return subprocess.run(["bash", SCRIPT, *args], env=env, capture_output=True,
                              text=True, timeout=60)

    def left(self):
        with open(self.state) as f:
            return [c["id"] for c in json.load(f)]

    def calls(self):
        with open(self.log) as f:
            return [json.loads(l) for l in f if l.strip()]

    def cleanup(self):
        self.tmp.cleanup()


def sim_stack():
    """Containers seen on scitl2 that must NEVER be touched."""
    return [
        {"id": "sim1", "service": None, "oneoff": None},               # xplane etc
        {"id": "launcher", "service": None, "oneoff": None},           # simulation_lab_launcher
        {"id": "actapi", "service": "local-api", "oneoff": "False"},   # act_local_api
        {"id": "hrr", "service": "hrr-api", "oneoff": "False"},
        {"id": "vft", "service": "vft-bridge-relay", "oneoff": "False"},
        # a long-lived (non one-off) maestro service container is NOT a build
        {"id": "maestro-svc", "service": "joby-maestro-launcher", "oneoff": "False"},
    ]


class StopScript(unittest.TestCase):
    def setUp(self):
        self.e = Env(sim_stack() + [{"id": "build1", "service": "joby-maestro-launcher", "oneoff": "True"}])
        self.addCleanup(self.e.cleanup)

    def test_kills_only_the_oneoff_maestro_build_container(self):
        r = self.e.run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("build1", self.e.left())
        self.assertEqual(sorted(self.e.left()),
                         sorted(c["id"] for c in sim_stack()))
        # stop was given exactly the one id, never the unrelated ones
        stops = [c for c in self.e.calls() if c[0] == "stop"]
        self.assertEqual(len(stops), 1)
        self.assertEqual([x for x in stops[0][1:] if x.startswith("build") or x in
                          {c["id"] for c in sim_stack()}], ["build1"])

    def test_selector_uses_both_labels_never_a_bare_ps_all(self):
        self.e.run()
        pss = [c for c in self.e.calls() if c[0] == "ps"]
        self.assertTrue(pss)
        for c in pss:
            if c == ["ps", "--quiet"]:
                continue  # the daemon-reachability probe; its output is discarded
            self.assertIn("label=com.docker.compose.service=joby-maestro-launcher", c)
            self.assertIn("label=com.docker.compose.oneoff=True", c)
            self.assertNotIn("-a", c)

    def test_no_build_running_is_a_noop(self):
        e = Env(sim_stack())
        self.addCleanup(e.cleanup)
        r = e.run()
        self.assertEqual(r.returncode, 0)
        self.assertIn("nothing to stop", r.stdout)
        self.assertFalse([c for c in e.calls() if c[0] in ("stop", "kill")])
        self.assertEqual(len(e.left()), len(sim_stack()))

    def test_multiple_builds_all_stopped(self):
        e = Env(sim_stack() + [
            {"id": "b1", "service": "joby-maestro-launcher", "oneoff": "True"},
            {"id": "b2", "service": "joby-maestro-launcher", "oneoff": "True"}])
        self.addCleanup(e.cleanup)
        e.run()
        self.assertEqual(sorted(e.left()), sorted(c["id"] for c in sim_stack()))

    def test_dry_run_stops_nothing(self):
        r = self.e.run("--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertIn("build1", r.stdout)
        self.assertIn("build1", self.e.left())
        self.assertFalse([c for c in self.e.calls() if c[0] in ("stop", "kill")])

    def test_unknown_or_mistyped_args_do_nothing_and_exit_2(self):
        # a mistyped safety flag must never fall through to the real kill
        for args in (["--dryrun"], ["-n"], ["--foo", "--dry-run"], ["--dry-run", "extra"], ["dry-run"]):
            e = Env(sim_stack() + [{"id": "build1", "service": "joby-maestro-launcher", "oneoff": "True"}])
            self.addCleanup(e.cleanup)
            r = e.run(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("build1", e.left(), args)
            self.assertEqual(e.calls(), [], args)       # not even a docker probe

    def test_dry_run_flag_position_independent_when_valid(self):
        r = self.e.run("--dry-run", "--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertIn("build1", self.e.left())

    def test_falls_back_to_kill_when_stop_fails(self):
        r = self.e.run(FAKE_DOCKER_STOP_FAILS="1")
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("build1", self.e.left())
        self.assertTrue([c for c in self.e.calls() if c[0] == "kill"])
        kills = [c for c in self.e.calls() if c[0] == "kill"][0]
        self.assertEqual(kills[1:], ["build1"])

    def test_unkillable_container_reported_loudly_but_exit_0(self):
        r = self.e.run(FAKE_DOCKER_IMMORTAL="1")
        self.assertEqual(r.returncode, 0)  # must never fail the systemd stop
        self.assertIn("ERROR", r.stdout)
        self.assertIn("build1", r.stdout)

    def test_daemon_unreachable_reports_and_exits_0(self):
        r = self.e.run(FAKE_DOCKER_DOWN="1")
        self.assertEqual(r.returncode, 0)
        self.assertIn("ERROR", r.stdout)
        self.assertIn("build1", self.e.left())

    def test_idempotent_second_run(self):
        self.e.run()
        r = self.e.run()
        self.assertEqual(r.returncode, 0)
        self.assertIn("nothing to stop", r.stdout)


class DropIn(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(
                TREE, "scheduler/systemd/teamcity-agent.service.d/lab-warning.conf")) as f:
            self.text = f.read()
        self.lines = [l.strip() for l in self.text.splitlines() if l.strip() and not l.startswith("#")]

    def test_stop_hooks_present_and_ordered_before_warning_clear(self):
        stop = "-/home/joby/Documents/lab-automation/scheduler/stop_automation_build.sh"
        self.assertIn("ExecStop=" + stop, self.lines)
        post = [l for l in self.lines if l.startswith("ExecStopPost=")]
        self.assertEqual(post[0], "ExecStopPost=" + stop)
        self.assertTrue(post[1].endswith("lab_warning_auto.sh stop"))
        # existing start hook preserved, ExecStop is NOT reset (empty ExecStop=)
        self.assertTrue(any(l.startswith("ExecStartPost=") for l in self.lines))
        self.assertNotIn("ExecStop=", self.lines)

    def test_script_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))


def load_gui():
    """Import llab_gui with its heavy deps stubbed."""
    class _Any:
        def __init__(self, *a, **k): pass
        def __getattr__(self, n): return _Any()
        def __call__(self, *a, **k): return _Any()
    tk = types.ModuleType("tkinter")
    tk.Label = type("Label", (), {"__init__": lambda *a, **k: None})
    tk.Tk = type("Tk", (), {"__init__": lambda *a, **k: None})
    tk.__getattr__ = lambda n: _Any()
    ttk = types.ModuleType("tkinter.ttk"); ttk.__getattr__ = lambda n: _Any()
    mb = types.ModuleType("tkinter.messagebox")
    mb.askyesno = mock.Mock(return_value=True)
    mb.showinfo = mock.Mock(); mb.showerror = mock.Mock()
    tk.ttk, tk.messagebox = ttk, mb
    stubs = {"tkinter": tk, "tkinter.ttk": ttk, "tkinter.messagebox": mb,
             "yaml": types.ModuleType("yaml"), "dotenv": types.ModuleType("dotenv"),
             "gui_runner": types.ModuleType("gui_runner")}
    stubs["dotenv"].load_dotenv = lambda *a, **k: None
    import importlib.machinery
    for name, m in stubs.items():
        m.__spec__ = importlib.machinery.ModuleSpec(name, None)
    sys.modules.update(stubs)
    sys.path.insert(0, TREE)
    sys.dont_write_bytecode = True
    import importlib
    sys.modules.pop("llab_gui", None)
    try:
        return importlib.import_module("llab_gui")
    except Exception:
        # module-level code needing more stubs is not what we're testing
        raise


def cp(stdout="", rc=0):
    return subprocess.CompletedProcess([], rc, stdout=stdout, stderr="")


class GuiDetection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = load_gui()
        cls.A = cls.g.LLGuiApp

    def active(self, systemctl, docker):
        """systemctl/docker: a stdout string, an Exception instance, or
        ('rc', n). Returns _agent_is_active()'s result and the argv list."""
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            res = systemctl if cmd[0] == "systemctl" else docker
            if isinstance(res, Exception):
                raise res
            if isinstance(res, tuple):
                return cp("", res[1])
            return cp(res)
        fake = mock.Mock(spec=[])
        for n in ("_agent_service_active", "_build_container_running"):
            setattr(fake, n, types.MethodType(getattr(self.A, n), fake))
        with mock.patch.object(self.g.subprocess, "run", side_effect=fake_run):
            return self.A._agent_is_active(fake), calls

    def test_service_active_is_active(self):
        self.assertTrue(self.active("active\n", "")[0])

    def test_service_failed_but_build_container_running_is_ACTIVE(self):
        # the scitl2 overrun: service failed, build container alive
        res, calls = self.active("failed\n", "abc123\n")
        self.assertTrue(res)
        dock = [c for c in calls if c[0] == "docker"][0]
        self.assertIn("label=com.docker.compose.service=joby-maestro-launcher", dock)
        self.assertIn("label=com.docker.compose.oneoff=True", dock)

    def test_service_inactive_no_container_is_inactive(self):
        self.assertIs(self.active("inactive\n", "")[0], False)

    def test_docker_missing_falls_back_to_service_state(self):
        self.assertIs(self.active("inactive\n", FileNotFoundError())[0], False)
        self.assertIs(self.active("inactive\n", ("rc", 1))[0], False)

    def test_systemctl_missing_but_container_running_is_active(self):
        self.assertTrue(self.active(FileNotFoundError(), "abc\n")[0])

    def test_both_unavailable_is_unknown(self):
        self.assertIsNone(self.active(FileNotFoundError(), FileNotFoundError())[0])

    def test_service_active_short_circuits_docker(self):
        _, calls = self.active("active\n", "")
        self.assertFalse([c for c in calls if c[0] == "docker"])

    def test_gui_and_script_use_the_same_labels(self):
        with open(SCRIPT) as f:
            src = f.read()
        for flt in self.g.BUILD_CONTAINER_FILTERS:
            self.assertIn(flt[len("label="):], src)


class GuiDisable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = load_gui()
        cls.A = cls.g.LLGuiApp

    def fake_self(self):
        f = mock.Mock(spec=[])
        for n in ("_kill_build_container",):
            setattr(f, n, types.MethodType(getattr(self.A, n), f))
        f.enable_agent_btn = mock.Mock(); f.disable_agent_btn = mock.Mock()
        f.agent_status_var = mock.Mock(); f._poll_agent_status = mock.Mock()
        return f

    def test_disable_launches_kill_script_then_stops_service(self):
        f = self.fake_self()
        order = []
        with mock.patch.object(self.g.subprocess, "Popen",
                               side_effect=lambda *a, **k: order.append(("popen", a[0]))) as po, \
             mock.patch.object(self.g.subprocess, "run",
                               side_effect=lambda cmd, **k: (order.append(("run", cmd)), cp("", 0))[1]):
            self.A._set_agent_running(f, False)
        self.assertEqual(order[0], ("popen", [self.g.STOP_BUILD_SCRIPT]))
        self.assertEqual(order[1], ("run", ["sudo", "systemctl", "--no-block", "stop",
                                            "teamcity-agent.service"]))
        self.assertTrue(self.g.STOP_BUILD_SCRIPT.endswith("scheduler/stop_automation_build.sh"))
        self.assertTrue(os.path.exists(self.g.STOP_BUILD_SCRIPT) or TREE not in self.g.STOP_BUILD_SCRIPT)

    def test_kill_runs_even_if_service_stop_is_refused(self):
        f = self.fake_self()
        with mock.patch.object(self.g.subprocess, "Popen") as po, \
             mock.patch.object(self.g.subprocess, "run", return_value=cp("", 1)):
            self.A._set_agent_running(f, False)
        po.assert_called_once()

    def test_enable_does_not_kill_anything(self):
        f = self.fake_self()
        with mock.patch.object(self.g.subprocess, "Popen") as po, \
             mock.patch.object(self.g.subprocess, "run", return_value=cp("", 0)) as run:
            self.A._set_agent_running(f, True)
        po.assert_not_called()
        self.assertEqual(run.call_args[0][0][:4], ["sudo", "systemctl", "--no-block", "start"])

    def test_launch_failure_is_surfaced_not_swallowed(self):
        f = self.fake_self()
        with mock.patch.object(self.g.subprocess, "Popen", side_effect=OSError("boom")), \
             mock.patch.object(self.g.subprocess, "run", return_value=cp("", 0)):
            self.g.messagebox.showerror.reset_mock()
            self.A._set_agent_running(f, False)
        msgs = " ".join(str(c) for c in self.g.messagebox.showerror.call_args_list)
        self.assertIn("NOT have been terminated", msgs)

    def test_confirm_dialog_says_terminate(self):
        f = self.fake_self(); f._set_agent_running = mock.Mock()
        self.g.messagebox.askyesno.reset_mock()
        self.A.on_disable_agent(f)
        text = self.g.messagebox.askyesno.call_args[0][1]
        self.assertIn("TERMINATE", text)
        f._set_agent_running.assert_called_once_with(False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
