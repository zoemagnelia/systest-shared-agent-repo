#!/usr/bin/env python3
"""feature/itl-manual-podl: itl_software_update.py --load-by-build-name (parity with software_update.py).
Run: ~/venvs/itl_venv/bin/python3 ~/lab-team/state/load_by_build_name_tests.py   (TREE=<path> to override)
All lab calls mocked; nothing touches a lab."""
import builtins, contextlib, io, os, sys, unittest
from unittest import mock

TREE = os.environ.get("TREE", os.path.expanduser("~/repos/git.na.joby.aero/lab-automation"))
sys.path.insert(0, TREE); sys.dont_write_bytecode = True; os.chdir(TREE)
import itl_software_update as m
import software_update as se

ID = lambda v: {"kind": "id", "value": v}
TAG = lambda v: {"kind": "tag", "value": v}


class FR:
    def __init__(self, *a, **k): self.steps = []; self.failures = []
    def step(self, n, s, d="", fields=None): self.steps.append((n, s, d))
    def add_failure(self, l): self.failures.append(l)
    def add_warning(self, l): pass
    def scan(self, *a, **k): return []


def args(**kw):
    class A: pass
    a = A(); a.dry_run = False; a.skip_conf = True; a.build_tag = None; a.vft_tag = "vft-5.4.3"
    a.rtos = "safe"; a.load_by_build_name = True; a.__dict__.update(kw); return a


HW = {
    "emulator_zynq": {"lru_list": ["X"], "environments": [
        {"name": "env_emu", "build_name": "emu_build", "pdif_tag": None}]},
    "aircraft_lru_zynq": {"lru_list": ["Y"], "environments": [
        {"name": "env_ac", "build_name": "all_zynq_2p1", "build_name_safe": "all_zynq_safe", "pdif_tag": "p1"}]},
}


def run_group(name, a, refs, hw=HW, major=None):
    res, calls = FR(), []
    with mock.patch.object(m, "load_zynq", lambda *x, **k: calls.append((x, k))), \
         mock.patch.object(m, "group_header", lambda *x: None), \
         mock.patch.object(m, "print_group_details", lambda *x: None), \
         mock.patch.object(m, "info", lambda *x, **k: None), \
         mock.patch.object(m, "status_line", lambda *x, **k: None):
        m.load_group(hw, name, 1, 1, a, res, major, build_refs_by_name=refs)
    return res, calls


class Parse(unittest.TestCase):
    def test_flag(self):
        with mock.patch.object(sys, "argv", ["x", "--load-by-build-name"]):
            a = m.parse_arguments()
        self.assertTrue(a.load_by_build_name); self.assertIsNone(a.build_tag)

    def test_tag_still_required_otherwise(self):
        with mock.patch.object(sys, "argv", ["x"]), self.assertRaises(SystemExit) as c, \
             contextlib.redirect_stderr(io.StringIO()):
            m.parse_arguments()
        self.assertEqual(c.exception.code, 2)

    def test_tag_with_flag_ok(self):
        with mock.patch.object(sys, "argv", ["x", "-t", "s4tc-v3-b1", "--load-by-build-name"]):
            a = m.parse_arguments()
        self.assertEqual(a.build_tag, "s4tc-v3-b1")

    def test_normal(self):
        with mock.patch.object(sys, "argv", ["x", "-t", "s4tc-v3-b1"]):
            a = m.parse_arguments()
        self.assertFalse(a.load_by_build_name)


class Group(unittest.TestCase):
    def test_id_passed_as_build_ref(self):
        res, calls = run_group("emulator_zynq", args(), {"emu_build": ID("123")})
        (x, k), = calls
        self.assertEqual(k["build_ref"], ID("123")); self.assertIsNone(x[2])
        self.assertEqual(res.steps[-1][1], "OK")

    def test_tag_passed(self):
        _, calls = run_group("emulator_zynq", args(), {"emu_build": TAG("s4tc-v4-b147")})
        self.assertEqual(calls[0][1]["build_ref"], TAG("s4tc-v4-b147"))

    def test_blank_skips_without_loading(self):
        res, calls = run_group("emulator_zynq", args(), {"emu_build": None})
        self.assertEqual(calls, [])
        self.assertEqual(res.steps[0][:2], ("emulator_zynq:env_emu", "SKIP"))
        self.assertIn("emu_build", res.steps[0][2])

    def test_safe_rtos_build_name_used_for_lookup_without_tag(self):
        _, calls = run_group("aircraft_lru_zynq", args(), {"all_zynq_safe": ID("9")})
        self.assertEqual(calls[0][0][1], "all_zynq_safe"); self.assertEqual(calls[0][1]["build_ref"], ID("9"))

    def test_free_rtos_uses_plain_name(self):
        res, calls = run_group("aircraft_lru_zynq", args(rtos="free"), {"all_zynq_2p1": TAG("t")})
        self.assertEqual(calls[0][0][1], "all_zynq_2p1")

    def test_esc_verify_gets_refs(self):
        hw = {"ethernet_switch_computer": {"lru_list": ["E"], "environments": [
            {"name": "env_esc", "build_name": "esc_build", "pdif_tag": None}]}}
        refs = {"esc_build": ID("5")}
        with mock.patch.object(m, "verify_and_repair_escs") as v:
            run_group("ethernet_switch_computer", args(), refs, hw=hw)
        self.assertEqual(v.call_args.kwargs["build_refs_by_name"], refs)

    def test_normal_mode_unchanged(self):
        _, calls = run_group("emulator_zynq", args(load_by_build_name=False, build_tag="s4tc-v3-b1"),
                             None, major="3")
        (x, k), = calls
        self.assertEqual(x[2], "s4tc-v3-b1"); self.assertIsNone(k["build_ref"])

    def test_normal_mode_esc_verify_no_refs(self):
        hw = {"ethernet_switch_computer": {"lru_list": ["E"], "environments": [
            {"name": "env_esc", "build_name": "esc_build", "pdif_tag": None}]}}
        with mock.patch.object(m, "verify_and_repair_escs") as v:
            run_group("ethernet_switch_computer", args(load_by_build_name=False, build_tag="t"), None,
                      hw=hw, major="3")
        self.assertIsNone(v.call_args.kwargs["build_refs_by_name"])


class Hrr(unittest.TestCase):
    def go(self, a, refs, up=True):
        res, calls = FR(), []
        with mock.patch.object(m, "section", lambda *x: None), \
             mock.patch.object(m, "status_line", lambda *x, **k: None), \
             mock.patch.object(m, "get_hrr_hosts", lambda lab: ["192.168.144.160"]), \
             mock.patch.object(m, "update_hrr_host", lambda *x, **k: calls.append(x)), \
             mock.patch.object(m, "reboot_hrrs", lambda *x: None), \
             mock.patch.object(m.time, "sleep", lambda s: None), \
             mock.patch.object(m, "wait_for_ping", lambda *x: True):
            m.run_hrr_phase(a, res, build_refs_by_name=refs)
        return res, calls

    def test_id_becomes_tc_buildid_no_dash(self):
        _, calls = self.go(args(), {m.HRR_BUILD_NAME: ID("777")})
        self.assertEqual(calls[0][1], "tc-buildid-777")

    def test_tag_passthrough(self):
        _, calls = self.go(args(), {m.HRR_BUILD_NAME: TAG("s4tc-v4-b1")})
        self.assertEqual(calls[0][1], "s4tc-v4-b1")

    def test_blank_skips(self):
        res, calls = self.go(args(), {m.HRR_BUILD_NAME: None})
        self.assertEqual(calls, []); self.assertEqual(res.steps[0][:2], ("hrr", "SKIP"))

    def test_normal_uses_build_tag(self):
        _, calls = self.go(args(load_by_build_name=False, build_tag="s4tc-v3-b1"), None)
        self.assertEqual(calls[0][1], "s4tc-v3-b1")

    def test_fsdr_fallback_still_used_with_ref(self):
        # real shared helper: HRR down, FSDR up -> hrr-app-update --host <FSDR> with the resolved tag
        cmds = []
        res = FR()
        with mock.patch.object(se, "_ping_ok", lambda ip, *a, **k: ip == "192.168.144.226"), \
             mock.patch.object(se, "capture") as cap, \
             mock.patch.object(se, "info", lambda *x, **k: None), mock.patch.object(se, "status_line", lambda *x, **k: None), \
             mock.patch.object(se, "hrr_update_failed", lambda o, rc: False), \
             mock.patch.object(se.subprocess, "run", lambda c, *a, **k: (cmds.append(c), mock.Mock(returncode=0, stdout="", stderr=""))[1]):
            cap.return_value.__enter__.return_value = io.StringIO()
            se.update_hrr_host("192.168.144.160", "tc-buildid-777", "vft-5.4.3", "/x/hrr-app-update", res)
        flat = " ".join(" ".join(c) if isinstance(c, list) else str(c) for c in cmds)
        self.assertIn("tc-buildid-777", flat); self.assertIn("192.168.144.226", flat)
        self.assertNotIn("--fsdr -tc", flat)


class Sim(unittest.TestCase):
    def go(self, a, refs, rc=0, exc=None, confirm=True):
        res, calls, st = FR(), [], []
        def rsu(tag):
            calls.append(tag)
            if exc: raise exc
            return rc, ""
        with mock.patch.object(m, "section", lambda *x: None), mock.patch.object(m, "info", lambda *x, **k: None), \
             mock.patch.object(m, "status_line", lambda t, s="", *x, **k: st.append(s)), \
             mock.patch.object(m, "confirm", lambda *x, **k: confirm), \
             mock.patch.object(m, "run_remote_sim_update", rsu):
            m.run_sim_phase(a, res, build_refs_by_name=refs)
        return res, calls, st

    def test_id_ref_becomes_tc_buildid(self):
        res, calls, st = self.go(args(), {m.SIM_BUILD_NAME: ID("42")})
        self.assertEqual(calls, ["tc-buildid-42"]); self.assertEqual(res.steps, [("sim_update", "OK", "")])

    def test_tag_ref(self):
        _, calls, _ = self.go(args(), {m.SIM_BUILD_NAME: TAG("s4tc-v4-b1")})
        self.assertEqual(calls, ["s4tc-v4-b1"])

    def test_blank_skips(self):
        res, calls, st = self.go(args(), {m.SIM_BUILD_NAME: None})
        self.assertEqual(calls, []); self.assertEqual(res.steps, [("sim_update", "SKIP", "no build id entered for Sim")])

    def test_dry_skips_even_with_ref(self):
        res, calls, st = self.go(args(dry_run=True), {m.SIM_BUILD_NAME: ID("1")})
        self.assertEqual(calls, []); self.assertEqual(res.steps, [("sim_update", "SKIP", "dry-run")])

    def test_declined_confirm_skips(self):
        res, calls, _ = self.go(args(), {m.SIM_BUILD_NAME: ID("1")}, confirm=False)
        self.assertEqual(calls, []); self.assertEqual(res.steps, [("sim_update", "SKIP", "")])

    def test_nonzero_rc_fails(self):
        res, _, st = self.go(args(), {m.SIM_BUILD_NAME: ID("1")}, rc=3)
        self.assertEqual(res.steps[0], ("sim_update", "FAIL", "exit 3"))
        self.assertEqual(res.failures, ["sim update exited 3"]); self.assertEqual(st, ["FAIL"])

    def test_exception_fails(self):
        res, _, _ = self.go(args(), {m.SIM_BUILD_NAME: ID("1")}, exc=RuntimeError("ssh"))
        self.assertEqual(res.steps[0][:2], ("sim_update", "FAIL")); self.assertEqual(res.failures, ["sim update: ssh"])

    def test_normal_mode_uses_build_tag(self):
        _, calls, _ = self.go(args(load_by_build_name=False, build_tag="s4tc-v3-b1"), None)
        self.assertEqual(calls, ["s4tc-v3-b1"])

    def test_shared_function_is_engine_object(self):
        self.assertIs(m.run_remote_sim_update, se.run_remote_sim_update)

    def test_main_calls_hrr_then_sim_then_ams(self):
        src = open(os.path.join(TREE, "itl_software_update.py")).read()
        i, j, k = (src.index(x) for x in ("    run_hrr_phase(args, results,", "    run_sim_phase(args, results,", "    git_status_thread_ts = run_ams"))
        self.assertTrue(i < j < k)


class MainPrompts(unittest.TestCase):
    def test_main_collects_itl_names_including_sim_and_threads_refs(self):
        seen = {}
        hw = dict(HW); hw["ethernet_switch_computer"] = {"lru_list": ["E"], "environments": [
            {"name": "e", "build_name": "esc_build", "pdif_tag": None}]}
        hw["not_itl_group"] = {"lru_list": [], "environments": [{"name": "z", "build_name": "zzz", "pdif_tag": None}]}
        refs = {"emu_build": ID("1")}
        lg, hrr = [], []
        def fake_prompt(names): seen["names"] = list(names); return refs
        class Stop(Exception): pass
        def boom(*a, **k): raise Stop
        patches = [mock.patch.object(m, n, lambda *a, **k: None) for n in ("info", "section", "status_line")]
        patches += [
            mock.patch.object(m, "setup_logging", lambda *a, **k: "/tmp/f.log"),
            mock.patch.object(m, "Results", FR),
            mock.patch.object(m, "load_hardware_config", lambda *a, **k: hw),
            mock.patch.object(m, "get_software_version_numbers", boom),
            mock.patch.object(m, "prompt_build_refs", fake_prompt),
            mock.patch.object(m, "lab_is_powered", boom),   # stop right after prompts
            mock.patch.object(m, "resolve_vft_tag", lambda lab: "vft-5.4.3"),
            mock.patch.object(sys, "argv", ["x", "--load-by-build-name", "-y"]),
        ]
        with contextlib.ExitStack() as st:
            for p in patches: st.enter_context(p)
            with self.assertRaises(Stop):
                m.main()   # raises at lab_is_powered, i.e. AFTER prompts, with no -t and no version parse
        self.assertIn(se.SIM_BUILD_NAME, seen["names"])
        self.assertIn(se.HRR_BUILD_NAME, seen["names"])
        self.assertIn("emu_build", seen["names"]); self.assertIn("all_zynq_safe", seen["names"])
        self.assertIn("esc_build", seen["names"]); self.assertNotIn("zzz", seen["names"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
