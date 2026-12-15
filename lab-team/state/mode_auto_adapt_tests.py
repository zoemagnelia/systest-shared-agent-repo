#!/usr/bin/env python3
"""feature/mode-auto-adapt: two-axis auto-adapt (mode 4c/2e x flight inhabited/remote). Mocked; NO lab.
Run: TREE=<worktree> ~/venvs/itl_venv/bin/python3 ~/lab-team/state/mode_auto_adapt_tests.py"""
import contextlib, io, json, os, sys, unittest, yaml
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox"))
sys.path.insert(0, TREE); sys.dont_write_bytecode = True; os.chdir(TREE)
import software_update as se
import itl_software_update as itl
import lab_power_up as lpu

STATUS = "│ ├── Preset                        %s │\n"
ENV = {"SIM_PC_USER": "joby", "SIM_PC_IP": "10.1.187.64", "SIM_PC_PASS": "p"}
MDC = ("mission_display_aircraft_2p1_1", "mission_display_aircraft_2p1_2")
RADIOS = ("dual_radio_air_2p1_1", "dual_radio_ground_2p1_1", "dual_radio_air_2p1_2", "dual_radio_ground_2p1_2")
with open("lab_configs/scitl2/podl_fi_config.yaml") as f: CFG = yaml.safe_load(f)["podl_fi"]
NUM = {"4c-inh": se.build_default_jewell_data(CFG, "inhabited"), "4c-rem": se.build_default_jewell_data(CFG, "remote"),
       "2e": se.build_2e_jewell_data(CFG), "all-on": {f"esc{i}_podl_fi": CFG["jewell_data_config_all_on"] for i in range(1, 7)}}


def tag(d):
    for k, v in NUM.items():
        if v == d: return k
    return "?"


class Res:
    def __init__(s): s.steps, s.warn, s.fail, s.data = [], [], [], {"steps": []}
    def step(s, n, st, d="", fields=None, **kw): s.steps.append((n, st, d)); s.kw = getattr(s, "kw", {}); s.kw[n] = kw
    def add_warning(s, l): s.warn.append(l)
    def add_failure(s, l): s.fail.append(l)
    def names(s): return [x[0] for x in s.steps]
    def status(s, n): return [x[1] for x in s.steps if x[0] == n]


def detect(text=None, exc=None, env=ENV, lab="scitl2"):
    r = Res()
    cp = mock.Mock(stdout=text or "", stderr="", returncode=0 if text else 1)
    kw = {"side_effect": exc} if exc else {"return_value": cp}
    with mock.patch.object(se.subprocess, "run", **kw), mock.patch.dict(os.environ, dict({k: "" for k in ENV}, **env)), \
         mock.patch.object(se, "info"), mock.patch.object(se, "status_line"):
        return se.detect_lab_mode(r, lab), r


class Detect(unittest.TestCase):
    def test_both_axes_from_one_preset(self):
        for preset, want in (("mode_2e_inhabited_multihost_staticARP", ("2e", "inhabited")),
                             ("mode_4c_inhabited_sim_v2_multihost_staticARP", ("4c", "inhabited")),
                             ("mode_4c_remote_sim_v2_staticARP", ("4c", "remote")), ("mode4c_x", ("4c", None))):
            self.assertEqual(detect(STATUS % preset)[0], want, preset)

    def test_conflicting_nodes_flight_none_and_undetectable_none(self):
        (m, f), _ = detect((STATUS % "mode_4c_inhabited_a") + (STATUS % "mode_4c_remote_b")); self.assertEqual((m, f), ("4c", None))
        for kw in (dict(text=None), dict(exc=OSError("x")), dict(text=STATUS % "weird"), dict(text="x", env={})):
            (m, f), r = detect(**kw); self.assertIsNone(m, kw); self.assertEqual(r.status("mode_check"), ["FAIL"])

    def test_hardstop_machinery_is_gone(self):
        for n in ("check_lab_mode", "MODE_4C_BRINGUP_CMD", "load_other_mode_devices", "run_act_reset"): self.assertFalse(hasattr(se, n), n)
        for f in ("software_update.py", "itl_software_update.py"):
            with open(f) as fh: t = fh.read()
            self.assertNotIn("skip-mode-check", t); self.assertNotIn("allow-2e", t)


class RemoteGate(unittest.TestCase):
    """Remote borrow is gated on the lab's software_update_config_remote.yaml CONTAINING vscg_lru_zynq
    (real VSCG / full remote). Files are NOT deleted (radio_lru_zynq is defined only in the remote configs)."""
    def hw(self, lab):
        with open(f"lab_configs/{lab}/software_update_config_remote.yaml") as f: return set(yaml.safe_load(f)["hardware"])

    def test_real_labs(self):
        for lab, want in (("scitl2", True), ("scitl1", False), ("critl", False), ("itl1", False), ("mcl", False)):
            self.assertEqual(se.lab_has_remote_config(lab), want, lab)

    def test_the_remote_yamls_are_all_still_there_and_the_marker_is_what_distinguishes_them(self):
        for lab in ("scitl2", "critl"):
            self.assertTrue(os.path.exists(f"lab_configs/{lab}/software_update_config_remote.yaml"), lab)   # no deletions
        self.assertFalse(os.path.exists("lab_configs/scitl1/software_update_config_remote.yaml"))      # removed (not remote-capable)
        self.assertIn("vscg_lru_zynq", self.hw("scitl2"))
        self.assertIn("radio_lru_zynq", self.hw("critl")); self.assertNotIn("vscg_lru_zynq", self.hw("critl"))

    def test_gate_reads_content_not_presence_and_never_queries_the_sim(self):
        def fake(txt):
            return mock.patch("builtins.open", mock.mock_open(read_data=txt))
        with fake("hardware:\n  vscg_lru_zynq:\n    lru_list: []\n"), mock.patch.object(se, "_sim_ssh") as ssh:
            self.assertTrue(se.lab_has_remote_config("anylab")); ssh.assert_not_called()
        with fake("hardware:\n  radio_lru_zynq:\n    lru_list: []\n"): self.assertFalse(se.lab_has_remote_config("anylab"))
        with fake("hardware: {}\n"): self.assertFalse(se.lab_has_remote_config("anylab"))
        with fake(": : not yaml ["): self.assertFalse(se.lab_has_remote_config("anylab"))
        with mock.patch("builtins.open", side_effect=FileNotFoundError): self.assertFalse(se.lab_has_remote_config("anylab"))

    def test_no_file_deletions_and_no_flight_config_loader_change_on_this_branch(self):
        import subprocess as sp
        out = sp.run(["git", "diff", "--name-status", "99996de", "HEAD"], capture_output=True, text=True).stdout
        self.assertNotIn("critl/software_update_config_remote.yaml", out); self.assertNotIn("scitl2/software_update_config_remote.yaml", out)
        self.assertNotIn("flight_config_loader.py", out); self.assertNotIn("software_load_gui.py", out)


class SimApps(unittest.TestCase):
    def setUp(self): se._SIM_APPS_DOWN.clear()

    def test_argv_uses_regex_not_positional_names(self):
        cp = mock.Mock(stdout="ok", stderr="", returncode=0)
        with mock.patch.object(se.subprocess, "run", return_value=cp) as run, mock.patch.dict(os.environ, ENV):
            self.assertEqual(se.run_sim_apps("stop", MDC), (True, "ok"))
        inner = run.call_args[0][0][-1]
        self.assertIn("sim-daemon application stop -y -r", inner)
        self.assertIn("^(mission_display_aircraft_2p1_1|mission_display_aircraft_2p1_2)$", inner)
        self.assertNotIn("application stop mission_display", inner)

    def test_states_parse_and_missing_component_unknown(self):
        out = ("== a\n{'application_status': {'state': 'SimApplicationState.RUNNING'},\n 'state': 'SimComponentState.RUNNING'}\n"
               "== b\n{'application_status': {'state': 'SimApplicationState.STOPPED'}}\n== c\nError: no such component\n")
        with mock.patch.dict(os.environ, ENV), mock.patch.object(se, "_sim_ssh", return_value=(True, out)):
            self.assertEqual(se.sim_apps_states(["a", "b", "c"]), {"a": "RUNNING", "b": "STOPPED", "c": "UNKNOWN"})
            self.assertEqual(se.snapshot_running(["a", "b", "c"]), ["a"])      # only RUNNING ones

    def test_states_raise_when_status_cannot_be_read(self):
        with mock.patch.dict(os.environ, ENV), mock.patch.object(se, "_sim_ssh", return_value=(False, "ssh died")):
            with self.assertRaises(RuntimeError): se.sim_apps_states(["a"])
        with mock.patch.dict(os.environ, {k: "" for k in ENV}):
            with self.assertRaises(RuntimeError): se.sim_apps_states(["a"])

    def test_successful_stop_is_not_judged_failed_for_any_non_running_state(self):
        for state in ("STOPPED", "EXITED", "UNKNOWN"):
            se._SIM_APPS_DOWN.clear()
            with mock.patch.dict(os.environ, ENV), mock.patch.object(se, "run_sim_apps", return_value=(True, "")), \
                 mock.patch.object(se, "sim_apps_states", return_value={a: state for a in MDC}):
                ok, d = se.stop_sim_apps(MDC)
            self.assertTrue(ok, state)

    def test_stop_marks_down_before_attempt_even_when_it_fails_and_partial_stays_down(self):
        with mock.patch.object(se, "run_sim_apps", return_value=(False, "boom")):
            self.assertFalse(se.stop_sim_apps(MDC)[0])
        self.assertEqual(se._SIM_APPS_DOWN, set(MDC)); se._SIM_APPS_DOWN.clear()
        with mock.patch.object(se, "run_sim_apps", return_value=(True, "")), \
             mock.patch.object(se, "wait_sim_apps", return_value=(False, {MDC[0]: "RUNNING"})):
            self.assertFalse(se.stop_sim_apps(MDC)[0])
        self.assertEqual(se._SIM_APPS_DOWN, set(MDC))

    def test_start_clears_down_only_when_confirmed(self):
        se._SIM_APPS_DOWN.update(MDC)
        with mock.patch.object(se, "run_sim_apps", return_value=(True, "")), mock.patch.object(se, "wait_sim_apps", return_value=(False, {})):
            self.assertFalse(se.start_sim_apps(MDC)[0])
        self.assertEqual(se._SIM_APPS_DOWN, set(MDC))
        with mock.patch.object(se, "run_sim_apps", return_value=(True, "")), mock.patch.object(se, "wait_sim_apps", return_value=(True, {})):
            self.assertTrue(se.start_sim_apps(MDC)[0])
        self.assertEqual(se._SIM_APPS_DOWN, set())

    def test_ensure_up_noop_when_nothing_down_and_retries_when_down(self):
        r = Res()
        with mock.patch.object(se, "start_sim_apps") as st: se.ensure_sim_apps_up(r); st.assert_not_called()
        se._SIM_APPS_DOWN.update(MDC)
        with mock.patch.object(se, "start_sim_apps", return_value=(False, "still down")) as st, mock.patch.object(se, "info"):
            se.ensure_sim_apps_up(r)
        st.assert_called_once(); self.assertTrue(r.fail); self.assertEqual(r.status("sim_apps_up"), ["WARN"])


class Podl(unittest.TestCase):
    def switch(self, mode, flight="inhabited", result=None):
        order = []
        res = result or {"posted": True, "energised_unexpectedly": False}
        with mock.patch.object(se, "podl_launcher_client", side_effect=lambda d, **k: order.append(("podl", tag(d))) or res), \
             mock.patch.object(se.poe_control, "enable_group", side_effect=lambda g: order.append(("enable", g))), \
             mock.patch.object(se.poe_control, "disable_group", side_effect=lambda g: order.append(("disable", g))), \
             mock.patch.object(se, "podl_settle_delay", side_effect=lambda *a: order.append(("settle",))), \
             mock.patch.object(se, "wait_for_ping", side_effect=lambda *a, **k: order.append(("ping",)) or True), \
             mock.patch.object(se, "print_podl_numbers"), mock.patch.object(se, "info"), mock.patch.object(se, "log_only"):
            r = Res(); ok = se.set_lab_power_mode(r, "scitl2", mode, flight, ["1.1.1.1"], "t")
        return ok, order, r

    def test_4c_and_2e_numbers_and_poe_in_order(self):
        ok, o, _ = self.switch("4c", "inhabited")
        self.assertTrue(ok); self.assertEqual(o, [("podl", "4c-inh"), ("disable", "vsc_boards"), ("enable", "adm_boards"), ("settle",), ("ping",)])
        ok, o, _ = self.switch("2e"); self.assertEqual(o[:3], [("podl", "2e"), ("enable", "vsc_boards"), ("disable", "adm_boards")])
        ok, o, _ = self.switch("4c", "remote"); self.assertEqual(o[0], ("podl", "4c-rem"))

    def test_push_not_posted_blocks_poe_and_returns_false(self):
        ok, o, r = self.switch("4c", result={"posted": False, "reason": "pre-read failed"})
        self.assertFalse(ok); self.assertEqual(o, [("podl", "4c-inh")]); self.assertTrue(r.fail)

    def test_qs33_energise_failure_is_not_swallowed(self):
        ok, o, r = self.switch("4c", result={"posted": True, "energised_unexpectedly": True, "volts_after": 650})
        self.assertFalse(ok); self.assertEqual(len(o), 1); self.assertTrue(any("qs33" in f for f in r.fail))
        # the real check_podl_energise_result is what records it (not a stub)
        self.assertIs(se.check_podl_energise_result.__module__, "software_update")


class Borrow(unittest.TestCase):
    """The generic helper."""
    def go(self, dry=False, stop_ok=True, start_ok=True, load_exc=None, enter=True, exit_=True, enter_exc=None,
           apps=MDC, running=MDC, snap_exc=None, load_ret=None):
        ev, r = [], Res()
        def snap(a):
            ev.append("snapshot")
            if snap_exc: raise snap_exc
            return [x for x in a if x in running]
        def stop(a): ev.append(("stop", tuple(a))); return (stop_ok, "d")
        def start(a): ev.append(("start", tuple(a))); return (start_ok, "d")
        def ent():
            ev.append("enter")
            if enter_exc: raise enter_exc
            return enter
        def ex(): ev.append("exit"); return exit_
        def load():
            ev.append("load")
            if load_exc: raise load_exc
            return load_ret
        with mock.patch.object(se, "snapshot_running", side_effect=snap), mock.patch.object(se, "stop_sim_apps", side_effect=stop), \
             mock.patch.object(se, "start_sim_apps", side_effect=start), mock.patch.object(se, "info"), \
             mock.patch.object(se, "section"), mock.patch.object(se, "status_line"):
            exc = None
            try: ok = se.borrow_config(r, "x", "things", ["a", "b"], dry, apps, ent, ex, load)
            except BaseException as e: ok, exc = None, e
        return ok, ev, r, exc

    def test_order(self):
        ok, ev, r, _ = self.go(); self.assertTrue(ok)
        self.assertEqual(ev, ["snapshot", ("stop", MDC), "enter", "load", "exit", ("start", MDC)])
        self.assertEqual((r.status("adapt_x"), r.status("restore_x")), (["OK"], ["OK"]))

    def test_only_apps_that_were_running_are_stopped_and_restarted(self):
        ok, ev, r, _ = self.go(running=(MDC[0],))
        self.assertEqual(ev, ["snapshot", ("stop", (MDC[0],)), "enter", "load", "exit", ("start", (MDC[0],))])

    def test_nothing_running_means_no_stop_and_no_restart(self):
        ok, ev, r, _ = self.go(running=())
        self.assertEqual(ev, ["snapshot", "enter", "load", "exit"]); self.assertTrue(ok)

    def test_unreadable_sim_state_changes_nothing(self):
        ok, ev, r, _ = self.go(snap_exc=RuntimeError("no ssh"))
        self.assertFalse(ok); self.assertEqual(ev, ["snapshot"]); self.assertEqual(r.status("adapt_x"), ["FAIL"]); self.assertTrue(r.fail)

    def test_no_apps_means_no_sim_handling(self):
        ok, ev, _, _ = self.go(apps=()); self.assertEqual(ev, ["enter", "load", "exit"])

    def test_dry_is_inert_but_still_dry_loads(self):
        ok, ev, r, _ = self.go(dry=True)
        self.assertTrue(ok); self.assertEqual(ev, ["load"])               # the planned load runs; nothing real
        self.assertEqual(r.status("adapt_x"), ["SKIP"]); self.assertNotIn("restore_x", r.names())

    def test_failure_paths_always_restore(self):
        _, ev, r, exc = self.go(load_exc=RuntimeError("b")); self.assertIsInstance(exc, RuntimeError)
        self.assertEqual(ev[-2:], ["exit", ("start", MDC)]); self.assertEqual(r.status("adapt_x"), ["FAIL"])
        _, ev, _, exc = self.go(load_exc=KeyboardInterrupt()); self.assertEqual(ev[-2:], ["exit", ("start", MDC)])
        _, ev, _, exc = self.go(enter_exc=RuntimeError("podl")); self.assertEqual(ev[-2:], ["exit", ("start", MDC)]); self.assertNotIn("load", ev)

    def test_qs33_style_enter_failure_stops_the_borrow_and_fails_it(self):
        ok, ev, r, _ = self.go(enter=False)
        self.assertFalse(ok); self.assertNotIn("load", ev)                  # NO loads against an unsafe power state
        self.assertEqual(ev[-2:], ["exit", ("start", MDC)])                 # but still reverted + sims restarted
        self.assertEqual(r.status("adapt_x"), ["FAIL"]); self.assertNotIn("OK", r.status("adapt_x")); self.assertTrue(r.fail)

    def test_nested_load_returning_false_fails_the_outer_borrow(self):
        ok, ev, r, _ = self.go(load_ret=False)
        self.assertFalse(ok); self.assertEqual(r.status("adapt_x"), ["FAIL"]); self.assertEqual(ev[-2:], ["exit", ("start", MDC)])

    def test_stop_failure_changes_nothing_but_restarts_what_may_have_stopped(self):
        ok, ev, r, _ = self.go(stop_ok=False)
        self.assertFalse(ok); self.assertEqual(ev, ["snapshot", ("stop", MDC), ("start", MDC)]); self.assertNotIn("enter", ev)
        self.assertEqual(r.status("adapt_x"), ["FAIL"])

    def test_exit_failure_and_restart_failure_are_FAIL_not_ok(self):
        _, ev, r, _ = self.go(exit_=False); self.assertEqual(ev[-2:], ["exit", ("start", MDC)]); self.assertEqual(r.status("restore_x"), ["FAIL"])
        _, ev, r, _ = self.go(start_ok=False)
        self.assertEqual(r.status("restore_x"), ["FAIL"]); self.assertTrue(any("run on the sim PC" in f for f in r.fail))


class PowerUpFidelity(unittest.TestCase):
    """lab_power_up.power_up_lrus must be run_itl's original block, step for step. The expected
    sequences below are hand-transcribed from the ORIGINAL inline block (git show HEAD~:run_itl.py)."""
    def run_seq(self, automation, flight, lab):
        ev = []
        poe = mock.Mock(); poe.enable_group = lambda g: ev.append(("on", g)); poe.disable_group = lambda g: ev.append(("off", g))
        lpu.power_up_lrus(automation, flight, lab, lambda t: ev.append(("reset", t)), poe=poe, sleep=lambda s: ev.append(("sleep", s)), log=lambda *a: None)
        return ev

    def test_4c_inhabited_scitl(self):
        self.assertEqual(self.run_seq(False, "inhabited", "scitl2"), [
            ("on", "erg"), ("off", "vsc_boards"), ("sleep", 30), ("on", "inv_boards"), ("sleep", 45),
            ("reset", "adme"), ("sleep", 10), ("reset", "vsc"), ("sleep", 20), ("reset", "qi"), ("sleep", 35),
            ("on", "vnc_boards"), ("reset", "fcc")])

    def test_4c_remote_scitl(self):
        self.assertEqual(self.run_seq(False, "remote", "scitl2"), [
            ("on", "erg"), ("off", "vsc_boards"), ("sleep", 30), ("on", "inv_boards"), ("on", "edrg"),
            ("reset", "adme"), ("sleep", 10), ("on", "vscg"), ("sleep", 10),
            ("reset", "vsc"), ("sleep", 20), ("reset", "qi"), ("sleep", 35), ("on", "vnc_boards"), ("reset", "fcc")])

    def test_2e_has_no_resets(self):
        self.assertEqual(self.run_seq(True, "inhabited", "scitl2"), [
            ("on", "erg"), ("on", "vsc_boards"), ("off", "adm_boards"), ("sleep", 30), ("on", "inv_boards"), ("sleep", 45), ("on", "vnc_boards")])

    def test_itl1_piloted_inhabited_adds_dual_radio_and_no_resets(self):
        self.assertEqual(self.run_seq(False, "inhabited", "itl1"), [
            ("on", "erg"), ("off", "vsc_boards"), ("sleep", 30), ("on", "inv_boards"), ("sleep", 45), ("on", "dual-radio"), ("on", "vnc_boards")])

    def test_run_itl_piloted_matches_the_original_definition_for_every_mode_a_lab_combo(self):
        import re, itertools
        with open("run_itl.py") as f: t = f.read()
        m = re.search(r"piloted=(\(os\.getenv\('LAB_NAME'\) in .*? and \(args\.mode == '4c'\)\))\)", t)
        self.assertIsNotNone(m, "run_itl must pass piloted= explicitly")
        expr = m.group(1)
        n = 0
        for lab, mode, a in itertools.product(("scitl1", "scitl2", "critl", "itl1", "mcl", None), ("4c", "2e", "5b", None), (0, 1)):
            args = type("A", (), {"mode": mode, "automated_test": a})()
            with mock.patch.dict(os.environ, {"LAB_NAME": lab or ""}):
                got = eval(expr, {"os": os, "args": args})
            want = (lab in ("scitl1", "scitl2", "critl")) and (mode == "4c")     # ORIGINAL is_scitl_critl_and_piloted
            self.assertEqual(got, want, (lab, mode, a)); n += 1
        self.assertEqual(n, 48)

    def test_piloted_arg_overrides_the_default(self):
        ev = []
        poe = mock.Mock(); poe.enable_group = lambda g: None; poe.disable_group = lambda g: None
        lpu.power_up_lrus(False, "inhabited", "scitl2", lambda t: ev.append(t), poe=poe, sleep=lambda s: None, log=lambda *a: None, piloted=False)
        self.assertEqual(ev, [])          # -a style combo: automation False but explicitly not piloted
        lpu.power_up_lrus(True, "inhabited", "scitl2", lambda t: ev.append(t), poe=poe, sleep=lambda s: None, log=lambda *a: None, piloted=True)
        self.assertEqual(ev, ["adme", "vsc", "qi", "fcc"])

    def test_run_itl_calls_the_shared_function_and_still_compiles(self):
        with open("run_itl.py") as f: t = f.read()
        self.assertIn("lab_power_up.power_up_lrus(", t); self.assertNotIn("poe_control.enable_group('vscg')", t)
        self.assertIn("lab_power_up.launch_shell(", t)
        compile(t, "run_itl.py", "exec")

    def test_launch_act_reset_local_is_nonblocking_and_runs_act_reset_locally(self):
        with mock.patch.object(se.lab_power_up, "launch_shell") as ls, mock.patch.object(se, "info"):
            se.launch_act_reset_local("adme")
        cmd = ls.call_args[0][0]
        self.assertIn("act_reset.py adme", cmd); self.assertNotIn("ssh", cmd)
        self.assertNotIn("wait", ls.call_args[1]); self.assertFalse(ls.call_args[1].get("wait", False))

    def test_launch_shell_nonblocking_headless_uses_popen_not_run(self):
        with mock.patch.dict(os.environ, {"DISPLAY": ""}), mock.patch.object(lpu.subprocess, "Popen") as po, mock.patch.object(lpu.subprocess, "run") as run:
            lpu.launch_shell("echo x", label="t")
        po.assert_called_once(); run.assert_not_called()


class Dances(unittest.TestCase):
    def run_remote(self, start_mode="4c", flight="inhabited"):
        ev, r = [], Res()
        with mock.patch.object(se, "snapshot_running", side_effect=lambda a: list(a)), \
             mock.patch.object(se, "stop_sim_apps", side_effect=lambda a: ev.append(("stop", tuple(a))) or (True, "")), \
             mock.patch.object(se, "start_sim_apps", side_effect=lambda a: ev.append(("start", tuple(a))) or (True, "")), \
             mock.patch.object(se, "podl_launcher_client", side_effect=lambda d, **k: ev.append(("podl", tag(d))) or {"posted": True, "energised_unexpectedly": False}), \
             mock.patch.object(se.poe_control, "enable_group", side_effect=lambda g: ev.append(("on", g))), \
             mock.patch.object(se.poe_control, "disable_group", side_effect=lambda g: ev.append(("off", g))), \
             mock.patch.object(se.lab_power_up, "power_up_lrus", side_effect=lambda *a, **k: ev.append(("run_itl_powerup", a[0], a[1], a[2]))), \
             mock.patch.object(se, "podl_settle_delay"), mock.patch.object(se, "wait_for_ping", return_value=True), \
             mock.patch.object(se, "print_podl_numbers"), mock.patch.object(se, "info"), mock.patch.object(se, "log_only"), \
             mock.patch.object(se, "section"), mock.patch.object(se, "status_line"):
            se.borrow_remote(r, "scitl2", start_mode, flight, ["ip"], False, lambda: ev.append("load"), "vscg_lru_zynq, radio_lru_zynq")
        return ev, r

    def test_remote_dance_order_uses_run_itl_powerup_and_no_vscg_sim_handling(self):
        ev, r = self.run_remote("4c", "inhabited")
        self.assertEqual(ev, [("stop", RADIOS), ("podl", "4c-rem"), ("run_itl_powerup", False, "remote", "scitl2"), "load",
                              ("off", "vscg"), ("off", "edrg"), ("podl", "4c-inh"), ("start", RADIOS)])
        for e in ev:
            if isinstance(e, tuple) and e[0] in ("stop", "start"): self.assertEqual(e[1], RADIOS)      # radios only, never a vscg app
        self.assertEqual((r.status("adapt_remote"), r.status("restore_remote")), (["OK"], ["OK"]))

    def test_depower_matrix(self):
        for mode, flight, depowers in (("4c", "remote", False), ("2e", "remote", True), ("4c", "inhabited", True), ("2e", "inhabited", True)):
            ev, _ = self.run_remote(mode, flight)
            self.assertEqual(("off", "vscg") in ev and ("off", "edrg") in ev, depowers, (mode, flight))
            if not depowers: self.assertNotIn(("off", "vscg"), ev); self.assertNotIn(("off", "edrg"), ev)

    def test_4c_dance_runs_the_piloted_powerup_and_uses_mdc_apps(self):
        ev, r = [], Res()
        with mock.patch.object(se, "snapshot_running", side_effect=lambda a: list(a)), \
             mock.patch.object(se, "stop_sim_apps", side_effect=lambda a: ev.append(("stop", tuple(a))) or (True, "")), \
             mock.patch.object(se, "start_sim_apps", side_effect=lambda a: ev.append(("start", tuple(a))) or (True, "")), \
             mock.patch.object(se, "set_lab_power_mode", side_effect=lambda r_, lab, mode, fl, ips, lb: ev.append((mode, fl)) or True), \
             mock.patch.object(se.lab_power_up, "power_up_lrus", side_effect=lambda *a, **k: ev.append(("run_itl_powerup", a[0], a[1]))), \
             mock.patch.object(se, "info"), mock.patch.object(se, "section"), mock.patch.object(se, "status_line"):
            se.borrow_4c(r, "scitl2", "inhabited", ["ip"], False, lambda: ev.append("load"), "x")
        self.assertEqual(ev, [("stop", MDC), ("4c", "inhabited"), ("run_itl_powerup", False, "inhabited"), "load", ("2e", "inhabited"), ("start", MDC)])

    def test_4c_enter_failure_skips_powerup_and_loads(self):
        ev, r = [], Res()
        with mock.patch.object(se, "snapshot_running", side_effect=lambda a: list(a)), mock.patch.object(se, "stop_sim_apps", return_value=(True, "")), \
             mock.patch.object(se, "start_sim_apps", return_value=(True, "")), \
             mock.patch.object(se, "set_lab_power_mode", side_effect=lambda r_, lab, mode, fl, ips, lb: ev.append(mode) or (mode != "4c")), \
             mock.patch.object(se.lab_power_up, "power_up_lrus", side_effect=lambda *a, **k: ev.append("powerup")), \
             mock.patch.object(se, "info"), mock.patch.object(se, "section"), mock.patch.object(se, "status_line"):
            ok = se.borrow_4c(r, "scitl2", "inhabited", ["ip"], False, lambda: ev.append("load"), "x")
        self.assertFalse(ok); self.assertEqual(ev, ["4c", "2e"]); self.assertEqual(r.status("adapt_4c"), ["FAIL"])


# ---- whole-main harness: drive software_update.main() on scitl2 up to the sim_update call ----
class Stop(BaseException): pass   # BaseException: the engine's per-step `except Exception` must not swallow it


def run_main(preset, pilot="inhabited", dry=False, lbn=False, stop_fail=False, start_fail=False, remote_cap=True,
             running=MDC + RADIOS, qs33_on_remote=False, lab="scitl2", confirm_fn=None):
    ev = []
    def loadz(env, bn, bt, pt, lru, dry_run=False, *a, **k):
        ev.append(("load", env, tuple(lru), bool(dry_run))); return {"total": 1, "not_found": 0}
    def podl(d, **k):
        ev.append(("podl", tag(d)))
        bad = qs33_on_remote and tag(d) == "4c-rem"
        return {"posted": True, "energised_unexpectedly": bad}
    def stop(a):
        se._SIM_APPS_DOWN.update(a)       # the real stop_sim_apps records this before attempting
        ev.append(("sim-stop", "mdc" if a[0] in MDC else "radios")); return (not stop_fail, "d")
    def start(a):
        ev.append(("sim-start", "mdc" if a[0] in MDC else "radios"))
        if not start_fail: se._SIM_APPS_DOWN.difference_update(a)
        return (not start_fail, "d")
    def sim_update(tag_):
        ev.append("sim_update"); raise Stop()
    class Refs(dict):
        def get(self, k, d=None): return {"kind": "tag", "value": "s4tc-v3.12"}
    cp = mock.Mock(stdout=STATUS % preset, stderr="", returncode=0)
    argv = ["software_update.py", "-s", "-p", pilot, "-v", "vft-5.4"] + (["-d"] if dry else []) + \
           (["--load-by-build-name"] if lbn else ["-t", "s4tc-v3.12"])
    holder, banners = {}, []
    orig = se.Results
    def mk(*a, **k):
        holder["r"] = orig(*a, **k); return holder["r"]
    se._SIM_APPS_DOWN.clear()
    def sec(t): ev.append(("section", t))
    patches = [
        mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, dict(ENV, LAB_NAME=lab, AMS_ASSET_ID="")),
        mock.patch.object(se, "setup_logging", return_value="/tmp/x.log"),
        mock.patch.object(se, "act_update", side_effect=lambda *a, **k: ev.append("act_update")),
        mock.patch.object(se, "lab_is_powered", return_value=True),
        mock.patch.object(se, "lab_has_remote_config", return_value=bool(remote_cap)),
        mock.patch.object(se, "lru_ping_check", side_effect=lambda *a, **k: ev.append("lru_ping")),
        mock.patch.object(se, "wait_for_ping", return_value=True), mock.patch.object(se, "podl_settle_delay"),
        mock.patch.object(se, "podl_launcher_client", side_effect=podl),
        mock.patch.object(se.poe_control, "enable_group", side_effect=lambda g: ev.append(("on", g))),
        mock.patch.object(se.poe_control, "disable_group", side_effect=lambda g: ev.append(("off", g))),
        mock.patch.object(se.lab_power_up, "power_up_lrus", side_effect=lambda *a, **k: ev.append(("powerup", a[1]))),
        mock.patch.object(se, "snapshot_running", side_effect=lambda a: [x for x in a if x in running]),
        mock.patch.object(se, "stop_sim_apps", side_effect=stop), mock.patch.object(se, "start_sim_apps", side_effect=start),
        mock.patch.object(se, "load_zynq", side_effect=loadz), mock.patch.object(se, "switch_network_mode", side_effect=lambda r_, lab, mode, tg: ev.append(("net", mode, tg))),
        mock.patch.object(se, "verify_and_repair_escs"), mock.patch.object(se, "ping_step"),
        mock.patch.object(se, "get_hrr_hosts", return_value=[]), mock.patch.object(se, "reboot_hrrs"),
        mock.patch.object(se.time, "sleep"),
        mock.patch.object(se, "run_remote_sim_update", side_effect=lambda t: sim_update(t)),
        mock.patch.object(se, "prompt_build_refs", return_value=Refs()), mock.patch.object(se, "collect_distinct_build_names", return_value=[]),
        mock.patch.object(se, "resolve_build_ref_tag", return_value="sim-tag"),
        mock.patch.object(se.subprocess, "run", return_value=cp), mock.patch.object(se, "Results", side_effect=mk),
        mock.patch.object(se, "print_podl_numbers"), mock.patch.object(se, "print_group_details"),
        mock.patch.object(se, "confirm", side_effect=confirm_fn or (lambda *a, **k: True)), mock.patch.object(se, "log_only"),
        mock.patch.object(se, "info", side_effect=lambda m: ev.append(("info", str(m)))),
        mock.patch.object(se, "section", side_effect=sec),
        mock.patch.object(se, "status_line"), mock.patch.object(se, "group_header"), mock.patch.object(se, "field"),
    ]
    with contextlib.ExitStack() as st:
        for p in patches: st.enter_context(p)
        code = None
        try: se.main()
        except Stop: code = "stopped-at-sim-update"
        except SystemExit as e: code = e.code
    return ev, code, holder.get("r")


def loads(ev): return [(e[1], e[2]) for e in ev if isinstance(e, tuple) and e[0] == "load"]
def at(ev, x): return ev.index(x)
BANNER = "Auto Adapt Software Loading ENABLED — because someone turned the lab on in the wrong mode (again)"
def banner(ev): return [e[1] for e in ev if isinstance(e, tuple) and e[0] == "section" and e[1].startswith("Auto Adapt")]
def infos(ev): return [e[1] for e in ev if isinstance(e, tuple) and e[0] == "info"]
P4C_INH = "mode_4c_inhabited_sim_v2_multihost_staticARP"
P4C_REM = "mode_4c_remote_sim_v2_staticARP"
P2E_INH = "mode_2e_inhabited_multihost_staticARP"


def remote_load_idx(ev):
    a, b = ev.index(("powerup", "remote")), ev.index(("off", "vscg"))
    return [i for i in range(a, b) if isinstance(ev[i], tuple) and ev[i][0] == "load"]


class Matrix(unittest.TestCase):
    def test_2e_start_borrows_4c_and_remote_nested_in_order(self):
        ev, code, r = run_main(P2E_INH, pilot="remote")
        self.assertEqual(code, "stopped-at-sim-update")
        keys = (("sim-stop", "mdc"), ("sim-start", "mdc"), ("sim-stop", "radios"), ("sim-start", "radios"), ("podl", "4c-inh"),
                ("podl", "4c-rem"), ("podl", "2e"), ("powerup", "inhabited"), ("powerup", "remote"))
        self.assertEqual([e for e in ev if e in keys],
                         [("sim-stop", "mdc"), ("podl", "4c-inh"), ("powerup", "inhabited"),
                          ("sim-stop", "radios"), ("podl", "4c-rem"), ("powerup", "remote"),
                          ("podl", "4c-inh"), ("sim-start", "radios"), ("podl", "2e"), ("sim-start", "mdc")])
        rl = remote_load_idx(ev); self.assertEqual(len(rl), 2)
        self.assertTrue(at(ev, ("podl", "4c-rem")) < min(rl) and max(rl) < at(ev, ("sim-start", "radios")))
        self.assertEqual(r.data["failures"], [])
        self.assertEqual([x for x in ev if isinstance(x, tuple) and x[0] == "podl"][-1], ("podl", "2e"))
        self.assertNotIn("lru_ping", ev)

    def test_2e_start_loads_esc_first_then_native_then_borrowed(self):
        ev, _, _ = run_main(P2E_INH, pilot="remote")
        ls = loads(ev)
        self.assertTrue(ls[0][0].startswith("esc_"))                       # ESC first, like a 4c-start
        self.assertEqual(ls[1][0], "hardware_emulation_inhabited")          # then the 2e-native VSC groups
        self.assertLess(at(ev, ("load",) + tuple(next(e for e in ev if isinstance(e, tuple) and e[0] == "load" and e[1] == "hardware_emulation_inhabited")[1:])), at(ev, ("sim-stop", "mdc")))

    def test_4c_inhabited_start_borrows_remote_only(self):
        ev, code, r = run_main(P4C_INH, pilot="remote")
        self.assertEqual(code, "stopped-at-sim-update")
        self.assertNotIn(("sim-stop", "mdc"), ev); self.assertIn(("sim-stop", "radios"), ev)
        podls = [e[1] for e in ev if isinstance(e, tuple) and e[0] == "podl"]
        self.assertEqual((podls[0], podls[-1]), ("4c-inh", "4c-inh")); self.assertIn("4c-rem", podls)
        rl = remote_load_idx(ev); self.assertEqual(len(rl), 2)
        self.assertTrue(at(ev, ("podl", "4c-rem")) < min(rl) < max(rl) < at(ev, ("sim-start", "radios")))
        self.assertEqual(r.data["failures"], [])

    def test_4c_remote_start_needs_neither(self):
        ev, code, r = run_main(P4C_REM, pilot="remote")
        self.assertFalse([e for e in ev if isinstance(e, tuple) and e[0] in ("sim-stop", "sim-start", "powerup")])
        self.assertEqual(banner(ev), [])

    def test_2e_with_inhabited_set_borrows_4c_and_remote(self):
        ev, _, _ = run_main(P2E_INH, pilot="inhabited")      # FIX 2: -p inhabited used to skip the remote borrow
        self.assertIn(("sim-stop", "mdc"), ev); self.assertIn(("sim-stop", "radios"), ev); self.assertIn(("powerup", "remote"), ev)
        ev, _, _ = run_main(P2E_INH, pilot="inhabited", remote_cap=False)
        self.assertIn(("sim-stop", "mdc"), ev); self.assertNotIn(("sim-stop", "radios"), ev)

    def test_4c_inhabited_inhabited_borrows_remote_only(self):
        ev, _, _ = run_main(P4C_INH, pilot="inhabited")
        self.assertIn(("sim-stop", "radios"), ev); self.assertIn(("powerup", "remote"), ev); self.assertNotIn(("sim-stop", "mdc"), ev)
        ev, _, _ = run_main(P4C_INH, pilot="inhabited", remote_cap=False)      # no real VSCG on this lab: plain flow
        self.assertFalse([e for e in ev if isinstance(e, tuple) and e[0] in ("sim-stop", "sim-start", "powerup")])

    def test_complete_set_identical_across_start_states(self):
        base = sorted(loads(run_main(P4C_REM, pilot="remote")[0]))
        for preset in (P2E_INH, P4C_INH): self.assertEqual(sorted(loads(run_main(preset, pilot="remote")[0])), base, preset)
        self.assertEqual(sorted(loads(run_main(P2E_INH, pilot="inhabited")[0])), sorted(loads(run_main(P4C_INH, pilot="inhabited")[0])))

    def test_sim_apps_already_stopped_are_not_started(self):
        ev, _, _ = run_main(P2E_INH, pilot="inhabited", running=(MDC[0],))
        self.assertIn(("sim-stop", "mdc"), ev)
        ev, _, _ = run_main(P2E_INH, pilot="inhabited", running=())
        self.assertFalse([e for e in ev if isinstance(e, tuple) and e[0] in ("sim-stop", "sim-start")])


class RemoteGating(unittest.TestCase):
    def test_lab_without_remote_config_cannot_run_p_remote(self):
        # was: -p remote on a no-VSCG lab skipped the borrow and loaded the radios; now rejected up front (fix/confirm-ctrlc-and-remote-gate)
        for preset in (P4C_INH, P2E_INH, P4C_REM, "mode4c_x"):
            ev, code, r = run_main(preset, pilot="remote", remote_cap=False)
            self.assertEqual(code, 1, preset)
            self.assertEqual([e for e in ev if not (isinstance(e, tuple) and e[0] in ("info", "section"))], [], preset)
            self.assertTrue(any("cannot run -p remote" in m for m in infos(ev)), preset)

    def test_gate_false_inhabited_skips_remote_borrow_entirely(self):
        for preset in (P4C_INH, P2E_INH):
            ev, code, r = run_main(preset, pilot="inhabited", remote_cap=False)
            self.assertEqual(code, "stopped-at-sim-update")
            self.assertNotIn(("sim-stop", "radios"), ev); self.assertNotIn(("powerup", "remote"), ev)
            self.assertNotIn(("on", "vscg"), ev); self.assertNotIn(("off", "vscg"), ev)

    def test_unknown_flight_does_not_abort_when_lab_has_no_remote_config(self):
        ev, code, r = run_main("mode4c_x", pilot="inhabited", remote_cap=False)
        self.assertEqual(code, "stopped-at-sim-update")


class Banner(unittest.TestCase):
    def test_banner_iff_a_borrow_engages(self):
        for preset, pilot, cap, engaged in ((P2E_INH, "inhabited", True, True), (P2E_INH, "remote", True, True),
                                            (P4C_INH, "remote", True, True), (P4C_INH, "inhabited", True, True),
                                            (P4C_REM, "remote", True, False), (P4C_INH, "remote", False, False)):
            ev, _, _ = run_main(preset, pilot=pilot, remote_cap=cap)
            self.assertEqual(bool(banner(ev)), engaged, (preset, pilot, cap))

    def test_banner_text_and_start_line(self):
        ev, _, _ = run_main(P2E_INH, pilot="remote")
        self.assertEqual(banner(ev), [BANNER])
        self.assertIn("   start: 2e / inhabited — borrowing: 4c (real), remote (vscg+radios)", infos(ev))
        ev, _, _ = run_main(P4C_INH, pilot="remote")
        self.assertIn("   start: 4c / inhabited — borrowing: remote (vscg+radios)", infos(ev))
        ev, _, _ = run_main(P2E_INH, pilot="inhabited")      # remote groups come from the remote yaml, not the inhabited one
        self.assertIn("   start: 2e / inhabited — borrowing: 4c (real), remote (vscg+radios)", infos(ev))
        ev, _, _ = run_main(P2E_INH, pilot="inhabited", remote_cap=False)
        self.assertIn("   start: 2e / inhabited — borrowing: 4c (real)", infos(ev))

    def test_banner_comes_before_act_update_and_any_load(self):
        ev, _, _ = run_main(P2E_INH, pilot="remote")
        b = at(ev, ("section", BANNER)); self.assertTrue(b < at(ev, "act_update") < ev.index(next(e for e in ev if isinstance(e, tuple) and e[0] == "load")))


class Ordering(unittest.TestCase):
    def test_all_aborts_happen_before_act_update(self):
        ev, code, r = run_main("unknown_preset")
        self.assertEqual(code, 1); self.assertNotIn("act_update", ev); self.assertEqual(loads(ev), [])
        ev, code, r = run_main("mode4c_x", pilot="remote", remote_cap=True)       # flight undetectable + remote groups + remote lab
        self.assertEqual(code, 1); self.assertNotIn("act_update", ev); self.assertEqual(loads(ev), [])
        self.assertTrue(any("flight config" in f for f in r.data["failures"]))

    def test_unknown_flight_ok_without_remote_groups(self):
        ev, code, _ = run_main("mode4c_x", pilot="inhabited", remote_cap=False)
        self.assertEqual(code, "stopped-at-sim-update")


class Dry(unittest.TestCase):
    def test_2e_dry_dry_loads_everything_and_does_nothing_real(self):
        ev, code, r = run_main(P2E_INH, pilot="remote", dry=True)
        real = [e for e in ev if isinstance(e, tuple) and e[0] in ("sim-stop", "sim-start", "podl", "on", "off", "powerup")]
        self.assertEqual(real, [])
        dl = [e for e in ev if isinstance(e, tuple) and e[0] == "load"]
        self.assertTrue(all(e[3] for e in dl))                                 # every load is an act DRY load
        wet = sorted(l for l in loads(run_main(P4C_REM, pilot="remote")[0]) if not l[0].startswith("esc_"))   # dry never act-loads the ESC group (existing: ping_step instead)
        self.assertEqual(sorted((e[1], e[2]) for e in dl), wet)                # full planned set incl. real-only AND remote-only
        st = {s["name"]: s for s in r.data["steps"]}
        self.assertEqual((st["adapt_4c"]["status"], st["adapt_remote"]["status"]), ("SKIP", "SKIP"))
        self.assertIn("sim-daemon application stop", st["adapt_remote"]["detail"])

    def test_dry_planned_failures_are_warnings_not_failures(self):
        def bad(env, *a, **k): raise RuntimeError("Device not found")
        with mock.patch.object(se, "load_zynq", side_effect=bad):
            pass
        res = Res(); p = se._PlannedResults(res)
        p.step("g", "FAIL", "boom"); p.add_failure("x"); p.scan("Load completed with failures")
        self.assertEqual(res.status("g"), ["WARN"]); self.assertFalse(res.fail); self.assertEqual(len(res.warn), 2)


class SimAppsUpBeforeSimUpdate(unittest.TestCase):
    def check(self, lbn):
        ev, code, r = run_main(P2E_INH, pilot="remote", lbn=lbn)
        self.assertEqual(code, "stopped-at-sim-update"); su = at(ev, "sim_update")
        for e in (("sim-start", "mdc"), ("sim-start", "radios")): self.assertLess(at(ev, e), su)
        self.assertEqual(se._SIM_APPS_DOWN, set())
        self.assertTrue(all(i < at(ev, ("sim-start", "mdc")) for i, e in enumerate(ev) if isinstance(e, tuple) and e[0] == "load"))

    def test_normal_path(self): self.check(False)
    def test_load_by_build_name_path(self): self.check(True)

    def test_failed_restart_is_retried_right_before_sim_update(self):
        ev, code, r = run_main(P2E_INH, pilot="remote", start_fail=True)
        starts = [i for i, e in enumerate(ev) if isinstance(e, tuple) and e[0] == "sim-start"]
        self.assertEqual(len(starts), 3); self.assertLess(starts[-1], at(ev, "sim_update")); self.assertTrue(r.data["failures"])

    def test_failure_mid_borrow_restores_state(self):
        def boom(env, *a, **k):
            if env == "hw_2p1_inhabited": raise RuntimeError("load boom")
            return {"total": 1, "not_found": 0}
        with mock.patch.object(se, "load_zynq", side_effect=boom):
            ev2, code2, r2 = run_main(P2E_INH, pilot="remote")
        self.assertEqual([x for x in ev2 if isinstance(x, tuple) and x[0] == "podl"][-1], ("podl", "2e"))
        self.assertLess(at(ev2, ("sim-start", "mdc")), at(ev2, "sim_update"))

    def test_qs33_failure_on_remote_push_stops_the_remote_loads_and_fails_the_run(self):
        ev, code, r = run_main(P4C_INH, pilot="remote", qs33_on_remote=True)
        self.assertEqual(code, "stopped-at-sim-update")
        self.assertEqual(sum(1 for i, e in enumerate(ev) if isinstance(e, tuple) and e[0] == "load" and e[1] in ("hw_2p1_test",)), 0)   # VSCG never loaded
        self.assertNotIn(("powerup", "remote"), ev)                                                                                    # never powered
        self.assertIn(("sim-start", "radios"), ev)                                                                                      # radios still restarted
        st = {s["name"]: s["status"] for s in r.data["steps"]}
        self.assertEqual(st["adapt_remote"], "FAIL"); self.assertTrue(any("qs33" in f for f in r.data["failures"]))

    def test_qs33_failure_on_remote_nested_in_2e_fails_the_outer_borrow_too(self):
        ev, code, r = run_main(P2E_INH, pilot="remote", qs33_on_remote=True)
        st = {s["name"]: s["status"] for s in r.data["steps"]}
        self.assertEqual(st["adapt_remote"], "FAIL"); self.assertEqual(st["adapt_4c"], "FAIL")
        self.assertEqual([x for x in ev if isinstance(x, tuple) and x[0] == "podl"][-1], ("podl", "2e"))   # still ends in 2e
        self.assertIn(("sim-start", "mdc"), ev)

class SkipResetsTests(unittest.TestCase):
    def run_seq(self, flight, lab="scitl2", **kw):
        ev = []
        poe = mock.Mock(); poe.enable_group = lambda g: ev.append(("on", g)); poe.disable_group = lambda g: ev.append(("off", g))
        lpu.power_up_lrus(False, flight, lab, lambda t: ev.append(("reset", t)), poe=poe, sleep=lambda s: ev.append(("sleep", s)), log=lambda *a: None, **kw)
        return ev

    def test_skip_resets_keeps_power_on_and_makes_no_resets(self):
        inh = self.run_seq("inhabited", skip_resets=True)
        self.assertEqual(inh, [("on", "erg"), ("off", "vsc_boards"), ("sleep", 30), ("on", "inv_boards"), ("sleep", 45), ("on", "vnc_boards")])
        rem = self.run_seq("remote", skip_resets=True)
        self.assertEqual(rem, [("on", "erg"), ("off", "vsc_boards"), ("sleep", 30), ("on", "inv_boards"), ("on", "edrg"),
                               ("on", "vscg"), ("sleep", 10), ("on", "vnc_boards")])
        for ev in (inh, rem): self.assertFalse([e for e in ev if e[0] == "reset"])

    def test_default_is_unchanged(self):
        self.assertEqual(self.run_seq("inhabited"), self.run_seq("inhabited", skip_resets=False))
        self.assertIn(("reset", "fcc"), self.run_seq("remote"))

    def test_borrow_callers_pass_skip_resets(self):
        with mock.patch.object(se.lab_power_up, "power_up_lrus") as m, mock.patch.object(se, "info"):
            se.power_up_borrowed_lrus("remote", "scitl2")
        self.assertTrue(m.call_args.kwargs["skip_resets"])
        with mock.patch.object(se, "power_up_borrowed_lrus") as m, mock.patch.object(se, "wait_for_ping", return_value=True), \
             mock.patch.object(se, "podl_push_ok", return_value=True), mock.patch.object(se, "_podl_numbers"), \
             mock.patch.object(se, "print_podl_numbers"), mock.patch.object(se, "podl_launcher_client"), mock.patch.object(se, "info"):
            se.remote_power_on(Res(), "scitl2", ["ip"], "borrow")
        m.assert_called_once_with("remote", "scitl2")

    def test_run_itl_does_not_pass_skip_resets(self):
        self.assertNotIn("skip_resets", open("run_itl.py").read())

    def test_pdif_snapshot_gated_by_confirm(self):
        import re
        t = open("software_update.py").read()
        m = re.search(r'if not args\.dry_run and not confirm\("Take PDIF snapshot\? \(Y/n\)", args\.skip_conf\):.*?else:\n\s+pdif_snapshot\(', t, re.S)
        self.assertTrue(m)
        self.assertIn('"SKIP", "declined"', m.group(0))
        # behaviour of confirm: -s auto-yes, 'n' declines
        with mock.patch.object(se, "info"): self.assertTrue(se.confirm("Take PDIF snapshot? (Y/n)", True))
        with mock.patch.object(se, "info"), mock.patch.object(se, "get_single_key", return_value="n"):
            self.assertFalse(se.confirm("Take PDIF snapshot? (Y/n)", False))


class SimComponentMessagesTests(unittest.TestCase):
    def run_borrow(self, start_ok=True):
        out = []
        with mock.patch.object(se, "snapshot_running", side_effect=lambda a: list(a)), \
             mock.patch.object(se, "stop_sim_apps", return_value=(True, "")), \
             mock.patch.object(se, "start_sim_apps", return_value=(start_ok, "d")), \
             mock.patch.object(se, "set_lab_power_mode", return_value=True), \
             mock.patch.object(se.lab_power_up, "power_up_lrus"), \
             mock.patch.object(se, "info", side_effect=lambda m: out.append(("info", str(m)))), \
             mock.patch.object(se, "section"), \
             mock.patch.object(se, "status_line", side_effect=lambda l, st: out.append(("status", l, st))):
            se.borrow_4c(Res(), "scitl2", "inhabited", ["ip"], False, lambda: out.append("load"), "x")
        return out

    def test_symmetric_stop_and_restart_messages(self):
        out = self.run_borrow()
        txt = [o[1] for o in out if isinstance(o, tuple) and o[0] == "info"]
        stop = [i for i, t in enumerate(txt) if "Stopping sim components so the real ones can load: " + ", ".join(MDC) in t]
        rest = [i for i, t in enumerate(txt) if "Restarting sim components: " + ", ".join(MDC) in t]
        self.assertEqual((len(stop), len(rest)), (1, 1))
        self.assertLess(out.index(("status", "sim components stopped", "OK")), out.index("load"))
        self.assertLess(out.index("load"), out.index(("status", "sim components restarted", "OK")))

    def test_no_restarted_ok_when_restart_fails(self):
        out = self.run_borrow(start_ok=False)
        self.assertNotIn(("status", "sim components restarted", "OK"), out)


class SummaryWordingTests(unittest.TestCase):
    def test_software_loaded_text(self):
        self.assertEqual(se.software_loaded_text("s4tc-v3.12"), "Software loaded: s4tc-v3.12")
        t = se.software_loaded_text(None, {"all_zynq_safe_rtos": {"kind": "id", "value": "1796"}, "hercules": {"kind": "tag", "value": "t1"}, "skipped": None})
        self.assertEqual(t, "Software loaded by build name:\n    all_zynq_safe_rtos: #1796\n    hercules          : tag t1")
        self.assertEqual(se.software_loaded_text(None, {"x": None}), "Software loaded by build name:\n    (none entered)")

    def test_build_names_padded_so_colons_align(self):
        t = se.software_loaded_text(None, {"all_zynq_safe_rtos": {"kind": "id", "value": "1796"},
                                           "tttech_hercules_v2_12_6switch": {"kind": "tag", "value": "s4tc-v3.12"},
                                           "safe_rtos_e3950": {"kind": "id", "value": "2445"}, "skipped": None})
        self.assertEqual(t, "Software loaded by build name:\n"
                            "    all_zynq_safe_rtos           : #1796\n"
                            "    tttech_hercules_v2_12_6switch: tag s4tc-v3.12\n"
                            "    safe_rtos_e3950              : #2445")

    def test_display_labels_never_reach_the_json(self):
        r = se.Results("scitl2", "t", "inhabited", False)
        r.step("adapt_4c", "OK", "loaded g in borrowed 4c", display="Loaded the real LRUs", title="Loading")
        r.step("restore_4c", "OK", "restored")
        self.assertEqual(r.data["steps"][0], {"name": "adapt_4c", "status": "OK", "detail": "loaded g in borrowed 4c"})
        self.assertEqual(r.human, {0: ("Loaded the real LRUs", "Loading")})
        self.assertNotIn("Loaded the real LRUs", json.dumps(r.data))

    def borrow_steps(self, label, apps):
        r = se.Results("scitl2", "t", "inhabited", False); se._ADAPT_START["mode"] = "2e"
        with mock.patch.object(se, "snapshot_running", side_effect=lambda a: list(a)), mock.patch.object(se, "stop_sim_apps", return_value=(True, "")), \
             mock.patch.object(se, "start_sim_apps", return_value=(True, "")), mock.patch.object(se, "info"), mock.patch.object(se, "section"), \
             mock.patch.object(se, "status_line"):
            se.borrow_config(r, label, "G1, G2", ["p"], False, apps, lambda: True, lambda: True, lambda: True)
        return [(s["name"], s["status"], r.human.get(i)) for i, s in enumerate(r.data["steps"])]

    def test_4c_and_remote_friendly_text(self):
        b, a = self.borrow_steps("4c", MDC)
        self.assertEqual((a[0], a[1], a[2][0]), ("adapt_4c", "OK", "Loaded the real LRUs (in borrowed 4c): G1, G2"))
        self.assertEqual(b[2][0], "Returned to 2e (your starting mode) — PoDL back to 2e, sim components restarted")
        b, a = self.borrow_steps("remote", RADIOS)
        self.assertEqual(a[2][0], "Loaded G1, G2 (borrowed remote)")
        self.assertEqual(b[2][0], "Returned to 2e — remote devices depowered, sim radios restarted")
        b, a = self.borrow_steps("remote", ())
        self.assertEqual(b[2][0], "Returned to 2e — remote devices depowered")

    def test_main_summary_has_loaded_line_and_friendly_steps(self):
        for lbn, want in ((False, "Software loaded: s4tc-v3.12"), (True, "Software loaded by build name")):
            ev, code, r = run_main(P2E_INH, lbn=lbn)
            self.assertEqual(code, "stopped-at-sim-update")
        step = {s["name"]: s for s in r.data["steps"]}
        self.assertEqual(r.human[r.data["steps"].index(step["mode_check"])][0], "Lab power mode detected — 2e / inhabited (preset mode_2e_inhabited_multihost_staticARP)")
        self.assertEqual(r.human[r.data["steps"].index(step["auto_adapt"])][0], "Auto-adapt engaged — lab started in 2e; borrowed 4c to load the real hardware and borrowed remote to load VSCG + radios")


class RemoteSourceFromRemoteYaml(unittest.TestCase):
    REAL = staticmethod(se.lab_has_remote_config)      # the unmocked function, evaluated against the real yamls

    def test_a_scitl2_2e_and_4c_inhabited_borrow_vscg_and_radios_from_the_remote_yaml(self):
        self.assertTrue(self.REAL("scitl2"))
        for preset in (P2E_INH, P4C_INH):
            for pilot in ("inhabited", "remote"):
                ev, code, r = run_main(preset, pilot=pilot, remote_cap=self.REAL("scitl2"))
                self.assertEqual(code, "stopped-at-sim-update", (preset, pilot))
                self.assertIn("   start: %s / inhabited — borrowing: %sremote (vscg+radios)" % (
                    "2e" if preset == P2E_INH else "4c", "4c (real), " if preset == P2E_INH else ""), infos(ev))
                self.assertIn(("sim-stop", "radios"), ev); self.assertIn(("powerup", "remote"), ev)
                self.assertIn(("off", "vscg"), ev); self.assertIn(("sim-start", "radios"), ev)
                self.assertLess(at(ev, ("sim-stop", "radios")), at(ev, ("powerup", "remote")))
                self.assertLess(at(ev, ("powerup", "remote")), at(ev, ("off", "vscg")))
                self.assertLess(at(ev, ("off", "vscg")), at(ev, ("sim-start", "radios")))

    def test_a_loads_the_remote_yamls_groups(self):
        with open("lab_configs/scitl2/software_update_config_remote.yaml") as f: rem = yaml.safe_load(f)["hardware"]
        ev, _, _ = run_main(P2E_INH, pilot="inhabited")
        got = [e for e in ev if isinstance(e, tuple) and e[0] == "load"]
        for g in ("vscg_lru_zynq", "radio_lru_zynq"):
            want = rem[g]
            hits = [e for e in got if e[1] in [x["name"] for x in want["environments"]] and (set(e[2]) == set(want["lru_list"]) or (g == "radio_lru_zynq" and not e[2]))]   # radios: --force overrides replace --include
            self.assertTrue(hits, g)

    def test_b_scitl1_and_critl_have_no_remote_borrow(self):
        for lab in ("scitl1", "critl"):
            self.assertFalse(self.REAL(lab), lab)
            for preset, pilot in ((P2E_INH, "inhabited"), (P4C_INH, "inhabited"), (P4C_INH, "remote")):
                ev, code, _ = run_main(preset, pilot=pilot, remote_cap=self.REAL(lab), lab=lab)
                self.assertNotIn(("powerup", "remote"), ev, (lab, preset, pilot))
                self.assertNotIn(("sim-stop", "radios"), ev, (lab, preset, pilot))
                self.assertFalse([b for b in infos(ev) if "remote (" in b], (lab, preset, pilot))

    def test_c_4c_remote_start_no_borrow_no_depower(self):
        ev, _, _ = run_main(P4C_REM, pilot="inhabited")
        self.assertNotIn(("powerup", "remote"), ev); self.assertNotIn(("off", "vscg"), ev); self.assertNotIn(("off", "edrg"), ev)
        self.assertEqual(banner(ev), [])

    def test_d_only_radios_flip_maint_then_air_vscg_loads_in_air_and_lab_ends_in_air(self):
        # 7b48343 (VSCG maint flip) was reverted in 215b9f9: Rashad confirmed live the VSCGs load fine in AIR.
        for preset in (P2E_INH, P4C_INH, P4C_REM):
            ev, code, _ = run_main(preset, pilot="remote")
            nets = [e for e in ev if isinstance(e, tuple) and e[0] == "net"]
            self.assertEqual([e[1] for e in nets if e[2] == "radio"], ["maint", "air"], preset)
            self.assertEqual([e for e in nets if e[2] == "vscg"], [], preset)         # vscg_lru_zynq gets NO maint/air flip
            for i, e in enumerate(nets):                      # (the HRR step flips its own pair) every maint is followed by its air
                if e[1] == "maint": self.assertEqual(nets[i + 1][1:], ("air", e[2]), preset)
            self.assertEqual(nets[-1][1], "air", preset)

    def test_d_powerups_do_not_flip_the_network(self):
        self.assertNotIn("switch_network_mode", open("lab_power_up.py").read())


class ActUpdateConfirm(unittest.TestCase):
    def test_software_update_act_update_is_confirm_gated(self):
        asked = []
        ev, _, r = run_main(P4C_REM, pilot="remote", confirm_fn=lambda m, sk: asked.append(m) or True)
        self.assertIn("act_update", ev); self.assertIn("Update act tooling now? (Y/n)", asked)
        ev, _, r = run_main(P4C_REM, pilot="remote", confirm_fn=lambda m, sk: "act tooling" not in m)
        self.assertNotIn("act_update", ev)
        self.assertIn(("act_update", "SKIP", "declined"), [(s["name"], s["status"], s["detail"]) for s in r.data["steps"]])
        self.assertTrue(any(isinstance(e, tuple) and e[0] == "load" for e in ev))     # the run carries on

    def test_the_gate_honours_skip_confirmation(self):
        flags = []
        run_main(P4C_REM, pilot="remote", confirm_fn=lambda m, sk: flags.append((m, sk)) or True)    # run_main passes -s
        self.assertIn(("Update act tooling now? (Y/n)", True), flags)

    def test_itl_act_update_is_confirm_gated(self):
        with open("itl_software_update.py") as f: t = f.read()
        i = t.index('confirm("Update act tooling now? (Y/n)", args.skip_conf)')
        self.assertLess(i, t.index("act_update(results, LAB_NAME, args.dry_run)"))
        self.assertIn('results.step("act_update", "SKIP", "declined")', t[i:i + 400])
        self.assertTrue(t.index('info(f"Log file:') < i < t.index("hardware = load_hardware_config(LAB_NAME"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
