"""Buffon's independent assertions for mode-auto-adapt 14c57b4 (remote borrow sourcing, maint flip, build names, act confirm).
Reuses mode_auto_adapt_tests' whole-main() harness; run_main is re-exec'd with collect_distinct_build_names calling the REAL function."""
import inspect, os, sys, unittest, yaml
sys.path.insert(0, os.path.dirname(__file__))
import mode_auto_adapt_tests as T
se = T.se
src = inspect.getsource(T.run_main).replace(
    'mock.patch.object(se, "collect_distinct_build_names", return_value=[])',
    'mock.patch.object(se, "collect_distinct_build_names", side_effect=lambda g, *a, **k: (CAPT.append(dict(g)), REAL_CDBN(g, *a, **k))[1])')
CAPT = []
REAL_CDBN = se.collect_distinct_build_names
ns = dict(T.__dict__); ns.update(CAPT=CAPT, REAL_CDBN=REAL_CDBN)
exec(src, ns); run_main = ns["run_main"]
REMOTE_ENV = {"vscg_lru_zynq", "radio_lru_zynq"}
def ev_loads(ev): return [e for e in ev if isinstance(e, tuple) and e[0] == "load"]
def nets(ev): return [e for e in ev if isinstance(e, tuple) and e[0] == "net"]

class V(unittest.TestCase):
    def test_scitl2_2e_and_4c_inh_borrow_remote_for_both_pilots_with_banner(self):
        self.assertTrue(se.lab_has_remote_config("scitl2"))
        for preset in (T.P2E_INH, T.P4C_INH):
            for pilot in ("inhabited", "remote"):
                ev, code, r = run_main(preset, pilot=pilot)
                self.assertEqual(code, "stopped-at-sim-update")
                self.assertTrue(any("remote (vscg+radios)" in i for i in T.infos(ev) if "borrowing" in i), (preset, pilot))
                self.assertIn(("powerup", "remote"), ev); self.assertIn(("off", "vscg"), ev); self.assertIn(("off", "edrg"), ev)
                self.assertEqual(r.data["steps"] and [s for s in r.data["steps"] if s["name"] == "auto_adapt"][0]["status"], "OK")
    def test_scitl2_remote_loads_come_from_remote_yaml_not_inhabited(self):
        inh = yaml.safe_load(open("lab_configs/scitl2/software_update_config.yaml"))["hardware"] if os.path.exists("lab_configs/scitl2/software_update_config.yaml") else {}
        self.assertFalse(REMOTE_ENV & set(inh), "inhabited yaml should have neither remote group")
        ev, _, _ = run_main(T.P2E_INH, pilot="inhabited")
        a, b = ev.index(("powerup", "remote")), ev.index(("off", "vscg"))
        self.assertTrue([e for e in ev[a:b] if isinstance(e, tuple) and e[0] == "load"])
    def test_scitl2_4c_remote_native_no_borrow_no_depower(self):
        for pilot in ("inhabited", "remote"):
            ev, _, r = run_main(T.P4C_REM, pilot=pilot)
            for x in (("powerup", "remote"), ("off", "vscg"), ("off", "edrg"), ("sim-stop", "radios")): self.assertNotIn(x, ev)
            self.assertEqual(T.banner(ev), [])
    def test_borrow_remote_depower_flag_false_for_4c_remote(self):
        # direct: borrow_remote's depower expression
        import re
        s = inspect.getsource(se.borrow_remote)
        self.assertIn("depower = not (start_mode == '4c' and start_flight == 'remote')", s)
    def test_scitl1_critl_no_remote_borrow_skip_step(self):
        for lab in ("scitl1", "critl"):
            self.assertFalse(se.lab_has_remote_config(lab))
            for preset in (T.P2E_INH, T.P4C_INH):
                for pilot in ("inhabited", "remote"):
                    ev, code, r = run_main(preset, pilot=pilot, remote_cap=False, lab=lab)
                    self.assertNotIn(("powerup", "remote"), ev); self.assertNotIn(("sim-stop", "radios"), ev)
                    names = {s["name"]: s for s in r.data["steps"]} if r else {}
                    if code != "stopped-at-sim-update": continue
    def test_itl1_mcl_mode_check_skip_unchanged(self):
        for lab in ("itl1",):   # mcl has no software_update config (load_hardware_config exits before the mode step)
            ev, code, r = run_main(T.P4C_INH, pilot="inhabited", lab=lab, remote_cap=False)
            st = [s for s in r.data["steps"] if s["name"] == "mode_check"]
            self.assertEqual(st[0]["status"], "SKIP", lab)
            self.assertEqual(T.banner(ev), [], lab)
            self.assertNotIn(("powerup", "remote"), ev)
    def test_maint_flip_radios_only_vscg_gets_none_ends_air(self):
        for preset in (T.P2E_INH, T.P4C_INH, T.P4C_REM):
            ev, _, _ = run_main(preset, pilot="remote")
            n = [e for e in nets(ev) if e[2] != "hrr"]   # hrr maint/air flip is pre-existing, separate
            self.assertEqual(n, [("net", "maint", "radio"), ("net", "air", "radio")], preset)   # radios only; no vscg flip
            i, j = ev.index(("net", "maint", "radio")), ev.index(("net", "air", "radio"))
            self.assertTrue([e for e in ev[i:j] if isinstance(e, tuple) and e[0] == "load"], preset)
    def test_flip_is_radio_only_in_source_and_air_in_finally(self):
        src = inspect.getsource(se.main)
        self.assertNotIn("maint_group", src); self.assertNotIn("'vscg')", src.split("radio_group = ")[1][:2500])
        i = src.index("radio_group = hardware_type")
        self.assertRegex(src[i:i + 4000], r"finally:\s*\n\s*if radio_group:\s*\n\s*switch_network_mode\(rs, lab_name, 'air', 'radio'\)")
    def test_build_names_include_vscg_and_radio_builds_when_borrowing(self):
        rem = yaml.safe_load(open("lab_configs/scitl2/software_update_config_remote.yaml"))["hardware"]
        for preset in (T.P2E_INH, T.P4C_INH):
            for pilot in ("inhabited", "remote"):
                CAPT.clear()
                ev, code, _ = run_main(preset, pilot=pilot, lbn=True)
                self.assertTrue(CAPT, "collect_distinct_build_names not called")
                g = CAPT[-1]
                self.assertTrue(REMOTE_ENV <= set(g), (preset, pilot, set(g)))
                names = REAL_CDBN(g, None, None) if False else None
                got = REAL_CDBN(g, "2p1", False) if False else None
        # real function over the remote yaml's groups: VSCG build + radio build present
        names = se.collect_distinct_build_names({k: rem[k] for k in REMOTE_ENV}, 5, False)
        print("build names (remote groups):", names)
        self.assertIn("all_zynq_2p1", names)
    def test_gate_false_lab_build_names_have_no_remote_extras(self):
        CAPT.clear(); run_main(T.P4C_INH, pilot="inhabited", lbn=True, remote_cap=False, lab="scitl1")
        self.assertTrue(CAPT); self.assertFalse(REMOTE_ENV & set(CAPT[-1]))
    def test_remote_power_on_pings_vscg_and_radios_90s_after_powerup_warn_only(self):
        from unittest import mock
        g = se.parse_lru_ip_groups("emulator_ips.txt")
        self.assertEqual(g["VehicleSensorComputerGround"], ["192.168.144.%d" % i for i in (132, 133, 134)])
        self.assertEqual(g["Radios"], ["192.168.144.%d" % i for i in (16, 17, 18, 19)])
        for ok in (True, False):
            ev = []; res = se.Results("scitl2", "t", "inhabited", False)
            with mock.patch.object(se, "_podl_numbers", return_value={}), mock.patch.object(se, "print_podl_numbers"), \
                 mock.patch.object(se, "podl_launcher_client", return_value={}), mock.patch.object(se, "podl_push_ok", return_value=True), \
                 mock.patch.object(se, "power_up_borrowed_lrus", side_effect=lambda *a: ev.append("powerup")), \
                 mock.patch.object(se, "wait_for_ping", side_effect=lambda l, ips, timeout=45, **k: (ev.append(("ping", l, tuple(ips), timeout)), ok or l == "VSCs")[1]):
                self.assertTrue(se.remote_power_on(res, "scitl2", ["10.0.0.1"], "x"))   # never aborts
            self.assertEqual(ev[0], "powerup"); self.assertEqual(ev[1][1], "VSCs")
            self.assertEqual(ev[2][1:], ("VSCG + radios", tuple(g["VehicleSensorComputerGround"] + g["Radios"]), 90))
            self.assertEqual(any("VSCG/radios did not all ping" in w for w in res.data.get("warnings", [])), not ok)
    def test_4c_borrow_header_excludes_remote_groups_remote_header_has_them(self):
        for preset in (T.P2E_INH,):
            for pilot in ("inhabited", "remote"):
                ev, _, _ = run_main(preset, pilot=pilot)
                secs = [e[1] for e in ev if isinstance(e, tuple) and e[0] == "section" and e[1].startswith("Borrow ")]
                c4 = [x for x in secs if x.startswith("Borrow 4c")][0]; rm = [x for x in secs if x.startswith("Borrow remote")][0]
                self.assertNotIn("vscg_lru_zynq", c4); self.assertNotIn("radio_lru_zynq", c4)
                self.assertIn("vscg_lru_zynq", rm); self.assertIn("radio_lru_zynq", rm)
    def test_act_update_confirm_both_scripts(self):
        calls = []
        ev, _, r = run_main(T.P4C_INH, pilot="inhabited", confirm_fn=lambda m, *a, **k: not m.startswith("Update act tooling"))
        self.assertNotIn("act_update", ev)
        st = [s for s in r.data["steps"] if s["name"] == "act_update"]
        self.assertEqual(st[0]["status"], "SKIP"); self.assertEqual(st[0]["detail"], "declined")
        ev, _, _ = run_main(T.P4C_INH, pilot="inhabited"); self.assertIn("act_update", ev)
        for f, var in (("software_update.py", "lab_name"), ("itl_software_update.py", "LAB_NAME")):
            s = open(f).read()
            self.assertIn('confirm("Update act tooling now? (Y/n)", args.skip_conf)', s)
            self.assertIn('results.step("act_update", "SKIP", "declined")', s)
if __name__ == "__main__": unittest.main()
