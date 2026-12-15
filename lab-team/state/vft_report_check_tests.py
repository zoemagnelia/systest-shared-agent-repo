#!/usr/bin/env python3
"""feature/vft-report-check: read-only VFT drift check + pre-ams guard. Mocked; no lab, no network.
Run: TREE=<worktree> ~/venvs/itl_venv/bin/python3 ~/lab-team/state/vft_report_check_tests.py"""
import contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox"))
sys.path.insert(0, TREE); sys.dont_write_bytecode = True; os.chdir(TREE)
import vft_report_check as v
import vft_sync_check as fleet
import software_update as se


def sim(resolved="vft-6.1.3", config="vft-6-0", server_host="http://vft-scitl1.joby.aero", local=""):
    return {"config": config, "server_host": server_host, "legacy_url": "", "local_20002": local,
            "resolved": resolved}


def check(lab="scitl1", server=("6.1.3", ""), resolver=None, **kw):
    with mock.patch.object(v, "fetch_server_version", return_value=server), \
         mock.patch.object(v, "run_resolver_on_sim", return_value=resolver if resolver else (sim(), "")) as r:
        return v.vft_report_check(lab, **kw), r


class Helper(unittest.TestCase):
    def test_ok_match_prefix_and_quotes_normalised(self):
        r, _ = check(server=("6.1.3", ""), resolver=(sim("vft-6.1.3"), ""))
        self.assertEqual((r["status"], r["ams_reports"], r["server_actual"]), ("OK", "6.1.3", "6.1.3"))

    def test_warn_5x_shadowing(self):
        r, _ = check(resolver=(sim("vft-5.4.6", "vft-5-4", local="5.4.6"), ""))
        self.assertEqual(r["status"], "WARN"); self.assertIn("local bridge :20002 reports 5.4.6, lab server reports 6.1.3 (config vft-5-4)", r["reason"]); self.assertIn("major-version skew", r["reason"])

    def test_warn_6x_patch_skew_wording_not_5x(self):
        r, _ = check(resolver=(sim("vft-6.1.4", "vft-6-1", local="6.1.4"), ""))
        self.assertEqual(r["status"], "WARN")
        self.assertIn("local bridge :20002 reports 6.1.4, lab server reports 6.1.3 (config vft-6-1)", r["reason"])
        self.assertIn("patch/minor skew", r["reason"]); self.assertNotIn("5.x", r["reason"])

    def test_warn_wrong_server_host(self):
        r, _ = check(resolver=(sim("vft-6.0.9", server_host="vft-scitl2.joby.aero"), ""))
        self.assertEqual(r["status"], "WARN"); self.assertIn("not this lab's VFT server", r["reason"])

    def test_server_host_by_ip_is_this_lab(self):
        r, _ = check(resolver=(sim("vft-6.0.9", server_host="10.1.186.27"), ""))
        self.assertEqual(r["status"], "WARN"); self.assertNotIn("not this lab", r["reason"])

    def test_error_resolver_empty(self):
        r, _ = check(resolver=(sim(""), ""))
        self.assertEqual(r["status"], "ERROR"); self.assertIn("contract", r["reason"])

    def test_error_server_unreachable_skips_ssh(self):
        r, ssh = check(server=("", "timeout"))
        self.assertEqual(r["status"], "ERROR"); ssh.assert_not_called()

    def test_error_ssh_failure_and_remote_exception(self):
        r, _ = check(resolver=(None, "ssh failed"))
        self.assertEqual((r["status"], r["reason"]), ("ERROR", "ssh failed"))
        r, _ = check(resolver=({"error": "ImportError: x"}, ""))
        self.assertEqual(r["status"], "ERROR")

    def test_unknown_lab(self):
        self.assertEqual(v.vft_report_check("nope")["status"], "ERROR")

    def test_sim_target_defaults_and_override(self):
        _, r = check("itl1", resolver=(sim(server_host="itl-vft01.lab01.joby.aero"), ""))
        r.assert_called_once_with("joby", "10.21.132.64", None)
        _, r = check("itl1", sim_user="u", sim_ip="1.2.3.4", sim_pass="pw")
        r.assert_called_once_with("u", "1.2.3.4", "pw")

    def test_lab_table_matches_spec(self):
        self.assertEqual({k: (x["server_url"], x["sim_user"], x["sim_ip"]) for k, x in v.LABS.items()}, {
            "scitl1": ("http://vft-scitl1.joby.aero", "joby", "10.1.186.64"),
            "scitl2": ("http://vft-scitl2.joby.aero", "joby", "10.1.187.64"),
            "critl": ("http://vft-critl1.joby.aero", "joby", "10.29.96.64"),
            "itl1": ("http://itl-vft01.lab01.joby.aero", "joby", "10.21.132.64")})


class Transport(unittest.TestCase):
    def test_fetch_server_version_get_only(self):
        resp = mock.Mock(text='"6.1.3"\n', raise_for_status=lambda: None)
        with mock.patch.object(v.requests, "get", return_value=resp) as g:
            self.assertEqual(v.fetch_server_version("http://x.joby.aero/"), ("6.1.3", ""))
        self.assertEqual(g.call_args[0][0], "http://x.joby.aero/api/Admin/application/version")

    def test_fetch_server_version_unreachable(self):
        with mock.patch.object(v.requests, "get", side_effect=v.requests.ConnectionError("x")):
            ver, err = v.fetch_server_version("http://x")
        self.assertEqual(ver, ""); self.assertTrue(err)

    def _run(self, stdout, pw=None, rc=0):
        cp = mock.Mock(stdout=stdout, stderr="", returncode=rc)
        with mock.patch.object(v.subprocess, "run", return_value=cp) as run:
            return v.run_resolver_on_sim("joby", "10.1.186.64", pw), run

    def test_parses_marker_amid_noise_and_ssh_argv_is_readonly(self):
        out = "WARNING upgrade\n" + v.MARKER + json.dumps(sim()) + "\n2026 - INFO - VFT version\n"
        (info, err), run = self._run(out)
        self.assertEqual((info["resolved"], err), ("vft-6.1.3", ""))
        argv = run.call_args[0][0]
        self.assertEqual(argv[0], "ssh"); self.assertIn("BatchMode=yes", argv)
        remote = argv[-1]
        self.assertIn("itl_venv", remote)
        for bad in ("vft stop", "vft start", "vft config set", "vft upgrade", "docker", "rm ", "sed -i", " > "):
            self.assertNotIn(bad, remote)
        self.assertNotIn("write", v._REMOTE_CODE); self.assertNotIn("open(", v._REMOTE_CODE)

    def test_password_uses_sshpass(self):
        (_, _), run = self._run(v.MARKER + "{}", pw="pw")
        self.assertEqual(run.call_args[0][0][:3], ["sshpass", "-p", "pw"])

    def test_no_marker_is_error(self):
        (info, err), _ = self._run("garbage", rc=255)
        self.assertIsNone(info); self.assertIn("rc=255", err)

    def test_timeout_is_error(self):
        with mock.patch.object(v.subprocess, "run", side_effect=v.subprocess.TimeoutExpired("ssh", 1)):
            info, err = v.run_resolver_on_sim("joby", "1.2.3.4")
        self.assertIsNone(info); self.assertIn("failed", err)


class Fleet(unittest.TestCase):
    def rows(self):
        def fake(lab):
            if lab == "critl": raise RuntimeError("boom")
            return {"lab": lab, "status": "OK", "ams_reports": "6.1.3", "server_actual": "6.1.3",
                    "reason": "a|b", "config": "c"}
        return fake

    def test_runs_all_four_and_survives_a_crash(self):
        rep = fleet.run_fleet(check=self.rows())
        self.assertEqual([r["lab"] for r in rep["labs"]], ["scitl1", "scitl2", "critl", "itl1"])
        self.assertEqual({r["lab"]: r["status"] for r in rep["labs"]}["critl"], "ERROR")

    def test_main_writes_json_and_markdown(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(fleet, "vft_report_check", side_effect=lambda lab: self.rows()(lab) if lab != "critl" else
                               {"lab": lab, "status": "WARN", "ams_reports": "5.4.6", "server_actual": "6.1.3", "reason": "shadow", "config": ""}), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fleet.main(["--out-dir", d]), 0)
            self.assertEqual(fleet.main(["--out-dir", d, "--strict"]), 1)
        js = json.load(open(os.path.join(d, "vft_sync.json")))
        self.assertEqual(len(js["labs"]), 4)
        md = open(os.path.join(d, "vft_sync.md")).read()
        self.assertIn("| lab | server_actual | ams_reports | status | reason |", md)
        self.assertIn("| critl | 6.1.3 | 5.4.6 | WARN | shadow |", md)
        self.assertIn("a\\|b", md)


class Res:
    def __init__(self): self.steps, self.warnings, self.failures = [], [], []
    def step(self, n, s, d="", fields=None): self.steps.append((n, s, d))
    def add_warning(self, l): self.warnings.append(l)
    def add_failure(self, l): self.failures.append(l)


class Guard(unittest.TestCase):
    def run_guard(self, rv=None, exc=None, lab="scitl1", dry=False, env=None):
        res = Res()
        kw = {"side_effect": exc} if exc else {"return_value": rv}
        with mock.patch.object(v, "vft_report_check", **kw) as m, \
             mock.patch.dict(os.environ, env or {}, clear=False), \
             mock.patch.object(se, "status_line"), contextlib.redirect_stdout(io.StringIO()):
            se.run_vft_report_check_step(res, lab, dry)
        return res, m

    def r(self, status, **k):
        return dict({"status": status, "ams_reports": "5.4.6", "server_actual": "6.1.3", "reason": "why"}, **k)

    def test_ok(self):
        res, _ = self.run_guard(self.r("OK", ams_reports="6.1.3"))
        self.assertEqual(res.steps[0][:2], ("vft_report_check", "OK")); self.assertFalse(res.warnings)

    def test_warn_and_error_are_warn_never_failure(self):
        for st in ("WARN", "ERROR"):
            res, _ = self.run_guard(self.r(st))
            self.assertEqual(res.steps[0][:2], ("vft_report_check", "WARN"))
            self.assertIn(st, res.steps[0][2]); self.assertTrue(res.warnings); self.assertFalse(res.failures)

    def test_exception_never_propagates(self):
        res, _ = self.run_guard(exc=RuntimeError("x"))
        self.assertEqual(res.steps[0][1], "WARN"); self.assertFalse(res.failures)

    def test_dry_run_skips_without_checking(self):
        res, m = self.run_guard(dry=True)
        self.assertEqual(res.steps[0][1], "SKIP"); m.assert_not_called()

    def test_unmapped_lab_skips(self):
        res, m = self.run_guard(lab="mcl")
        self.assertEqual(res.steps[0][1], "SKIP"); m.assert_not_called()

    def test_uses_env_sim_creds_only_if_all_present(self):
        _, m = self.run_guard(self.r("OK"), env={"SIM_PC_USER": "u", "SIM_PC_IP": "1.1.1.1", "SIM_PC_PASS": "p"})
        m.assert_called_once_with("scitl1", sim_user="u", sim_ip="1.1.1.1", sim_pass="p")
        env = {k: "" for k in ("SIM_PC_USER", "SIM_PC_IP", "SIM_PC_PASS")}
        _, m = self.run_guard(self.r("OK"), env=env)
        m.assert_called_once_with("scitl1", sim_user=None, sim_ip=None, sim_pass=None)


class Placement(unittest.TestCase):
    def test_guard_sits_between_sim_and_ams_in_both_engines(self):
        with open("software_update.py") as f: s = f.read()
        i, j, k = s.index("results.step(\"sim_update\", \"SKIP\")"), s.index("run_vft_report_check_step(results, lab_name, args.dry_run)"), s.index('section("AMS Update (sim PC)")')
        self.assertTrue(i < j < k)
        with open("itl_software_update.py") as f: t = f.read()
        a = t.index("def run_ams_and_git_status_phase")
        self.assertTrue(a < t.index("run_vft_report_check_step(results, LAB_NAME, args.dry_run)") < t.index('section("AMS Update (sim PC)")', a))

    def test_itl_imports_it(self):
        import itl_software_update as itl
        self.assertIs(itl.run_vft_report_check_step, se.run_vft_report_check_step)


if __name__ == "__main__":
    unittest.main(verbosity=1)
