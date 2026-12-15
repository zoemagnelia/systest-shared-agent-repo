"""Tests for lab-team#6jc8 (mcl --lab-sw-status). Run:
  ~/venvs/itl_venv/bin/python3 ~/lab-team/state/6jc8_unit_tests.py"""
import os, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox")))
import all_labs_functions as alf

SAMPLE_USID = ("0000000000000000:\n  confirmation_datetime: '2026-01-01T00:00:00'\n"
               "9bfcc81bed027628:\n  confirmation_datetime: '2026-09-01T12:00:00'\n")

class Select(unittest.TestCase):
    def setUp(self):
        self.sel = alf._select_lab_hosts([h for h in alf.HOSTS if h.get("type") == "host"])

    def test_mcl_uses_its_one_host_for_both_roles(self):
        m = self.sel["mcl"]
        self.assertEqual(m["sim"]["ip"], "10.14.45.13")
        self.assertIs(m["sim"], m["maint"])
        self.assertEqual(m["sim"]["user"], "joby.testgeneral")

    def test_normal_labs_unchanged(self):
        want = {"scitl1": "10.1.186", "scitl2": "10.1.187", "critl": "10.29.96", "itl1": "10.21.132"}
        for lab, prefix in want.items():
            s = self.sel[lab]
            self.assertTrue(s["sim"]["label"].startswith("sim-"), lab)
            self.assertEqual(s["sim"]["user"], "joby")
            self.assertEqual(s["maint"]["user"], "itl.service")
            self.assertIsNot(s["sim"], s["maint"])
            self.assertTrue(s["sim"]["ip"].startswith(prefix) and s["maint"]["ip"].startswith(prefix))

    def test_switches_in_input_dont_break_single_host_rule(self):
        hs = [h for h in alf.HOSTS if h["lab"] == "mcl"]   # includes mcl-switch + vft_server entries
        self.assertGreater(len(hs), 1)
        m = alf._select_lab_hosts(hs)["mcl"]
        self.assertEqual(m["sim"]["label"], "mcl"); self.assertIs(m["sim"], m["maint"])

    def test_multi_host_lab_missing_a_role_is_not_papered_over(self):
        mk = lambda l, u: {"lab": "x", "label": l, "user": u, "ip": "1.1.1.1", "type": "host"}
        r = alf._select_lab_hosts([mk("a", "someone"), mk("b", "other")])["x"]
        self.assertEqual((r["sim"], r["maint"]), (None, None))
        only_maint = alf._select_lab_hosts([mk("m", "itl.service"), mk("z", "other")])["x"]
        self.assertIsNone(only_maint["sim"]); self.assertEqual(only_maint["maint"]["label"], "m")

    def test_single_host_lab_that_already_matches_a_role_keeps_old_behaviour(self):
        mk = lambda l, u: {"lab": "x", "label": l, "user": u, "ip": "1.1.1.1", "type": "host"}
        r = alf._select_lab_hosts([mk("sim-x", "joby")])["x"]   # sim found -> no maint invented
        self.assertEqual(r["sim"]["label"], "sim-x"); self.assertIsNone(r["maint"])

class UsidCommand(unittest.TestCase):
    def test_no_hardcoded_home(self):
        self.assertNotIn("/home/itl.service", alf.CMD_GET_USID)
        self.assertIn("~/Documents/lab_config_reports/usid_log.yaml", alf.CMD_GET_USID)

    def test_expands_per_user_home_through_a_real_shell(self):
        # same file layout under two different "users"; the one command works for both
        for user in ("itl.service", "joby.testgeneral"):
            with tempfile.TemporaryDirectory() as home:
                d = os.path.join(home, "Documents", "lab_config_reports"); os.makedirs(d)
                with open(os.path.join(d, "usid_log.yaml"), "w") as fh: fh.write(SAMPLE_USID)
                r = subprocess.run(alf.CMD_GET_USID, shell=True, capture_output=True, text=True,
                                   env={"HOME": home, "PATH": os.environ["PATH"]})
                self.assertEqual(r.returncode, 0, user)
                self.assertEqual(alf._parse_usid(r.stdout), "9bfcc81bed027628", user)

if __name__ == "__main__":
    unittest.main(verbosity=2)
