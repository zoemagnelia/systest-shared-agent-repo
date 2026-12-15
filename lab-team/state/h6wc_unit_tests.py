"""Hermetic tests for lab-team#h6wc (pdif_snapshot venv/repo resolution).
Run: ~/venvs/itl_venv/bin/python3 ~/lab-team/state/h6wc_unit_tests.py
Layouts mirror the 2026-10-06 fleet scan; HOME is a temp dir per test."""
import os, stat, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.environ.get("H6WC_TREE", os.path.expanduser("~/lab-team/worktrees/dev-sandbox")))
import software_update as su

_BASE = tempfile.TemporaryDirectory(prefix="h6wc-")   # one self-cleaning root for every fixture


def mkvenv(home, rel):
    b = os.path.join(home, rel, "bin"); os.makedirs(b)
    # like a real activate: prepend this venv's bin (and, for the e2e test, a
    # fake-git dir, since a login shell may reorder PATH ahead of ours)
    with open(os.path.join(b, "activate"), "w") as fh:
        fh.write(f'export ACT_VENV_MARK="{rel}"\nexport PATH="{b}:${{H6WC_FAKEBIN:+$H6WC_FAKEBIN:}}$PATH"\n')
    act = os.path.join(b, "act")
    with open(act, "w") as fh:
        fh.write('#!/bin/sh\necho "act-from:$ACT_VENV_MARK cwd:$(pwd) args:$*"\n')
    os.chmod(act, 0o755)


def mkhome(svops_venv=False, itl_venv=True, repos=()):
    h = tempfile.mkdtemp(dir=_BASE.name)
    if svops_venv: mkvenv(h, "svops")
    if itl_venv: mkvenv(h, "venvs/itl_venv")
    for r in repos: os.makedirs(os.path.join(h, r))
    return h

LAYOUTS = {   # fleet scan 2026-10-06
    "scitl1": dict(svops_venv=False, repos=("Joby/SVOps",)),
    "scitl2": dict(svops_venv=True,  repos=("SVOps", "Joby/SVOps")),
    "critl":  dict(svops_venv=False, repos=()),
    "itl1":   dict(svops_venv=True,  repos=("SVOps",)),
    "mcl":    dict(svops_venv=False, repos=("SVOps",)),
}

class FakeResults:
    def __init__(self): self.steps, self.warnings, self.url = [], [], None
    def step(self, name, status, detail="", fields=None): self.steps.append((name, status, detail))
    def add_warning(self, w): self.warnings.append(w)
    def set_snapshot_url(self, u): self.url = u

HG = {"g": {"environments": [{"pdif_tag": "lab1"}]}}

def run_snapshot(home, rc=0, out="ok"):
    r = FakeResults()
    proc = mock.Mock(returncode=rc, stdout=out, stderr="")
    with mock.patch.dict(os.environ, {"HOME": home}), \
         mock.patch.object(su.subprocess, "run", return_value=proc) as m, \
         mock.patch.object(su, "status_line"), mock.patch.object(su, "section"), \
         mock.patch.object(su, "info"), mock.patch.object(su, "log_only"), \
         mock.patch.object(su, "_post_snapshot_to_slack"):
        su.pdif_snapshot(r, HG, "lab1", "s4tc-v3-b284", False)
    return r, m

class Resolve(unittest.TestCase):
    def test_each_fleet_layout(self):
        expect = {  # lab -> (venv rel, repo rel) ; None repo => not captured
            "scitl1": ("venvs/itl_venv", "Joby/SVOps"), "scitl2": ("svops", "SVOps"),
            "critl": None, "itl1": ("svops", "SVOps"), "mcl": ("venvs/itl_venv", "SVOps")}
        for lab, exp in expect.items():
            h = mkhome(**LAYOUTS[lab])
            with mock.patch.dict(os.environ, {"HOME": h}):
                v, d = su._resolve_act_venv(), su._resolve_svops_dir()
            self.assertEqual(v, os.path.join(h, "venvs/itl_venv" if exp is None else exp[0]) , lab)
            self.assertEqual(d, None if exp is None else os.path.join(h, exp[1]), lab)

    def test_partial_svops_venv_falls_back(self):
        h = mkhome(svops_venv=False, repos=("SVOps",))
        os.makedirs(os.path.join(h, "svops/bin"))           # dir exists, no act/activate
        with open(os.path.join(h, "svops/bin/activate"), "w"):
            pass
        with mock.patch.dict(os.environ, {"HOME": h}):
            self.assertEqual(su._resolve_act_venv(), os.path.join(h, "venvs/itl_venv"))

    def test_no_venv_at_all(self):
        h = mkhome(itl_venv=False, repos=("SVOps",))
        with mock.patch.dict(os.environ, {"HOME": h}):
            self.assertIsNone(su._resolve_act_venv())

class Snapshot(unittest.TestCase):
    def test_command_well_formed_on_scitl1_layout(self):
        h = mkhome(**LAYOUTS["scitl1"])
        r, m = run_snapshot(h)
        cmd = m.call_args[0][0]
        self.assertEqual(cmd[:2], ["bash", "-lc"])
        self.assertIn(f"source {h}/venvs/itl_venv/bin/activate && cd {h}/Joby/SVOps && "
                      "git checkout develop && git pull && act start && act snapshot -t lab1 -d ", cmd[2])
        self.assertEqual(r.steps[-1][:2], ("pdif_snapshot", "OK")); self.assertEqual(r.warnings, [])

    def test_svops_venv_still_preferred_where_present(self):
        h = mkhome(**LAYOUTS["scitl2"])
        _, m = run_snapshot(h)
        self.assertIn(f"source {h}/svops/bin/activate && cd {h}/SVOps &&", m.call_args[0][0][2])

    def test_critl_no_repo_is_loud_warn_and_runs_nothing(self):
        h = mkhome(**LAYOUTS["critl"])
        r, m = run_snapshot(h)
        m.assert_not_called()
        name, status, detail = r.steps[-1]
        self.assertEqual(status, "WARN"); self.assertIn("NOT captured", detail)
        self.assertIn("no SVOps repo", detail); self.assertNotIn("no venv", detail)
        self.assertIn("NOT captured", r.warnings[0])

    def test_nothing_available_names_both_problems(self):
        h = mkhome(itl_venv=False)
        r, m = run_snapshot(h)
        m.assert_not_called()
        self.assertIn("no SVOps repo", r.steps[-1][2]); self.assertIn("no venv with act", r.steps[-1][2])

    def test_command_failure_is_still_warn_not_fail(self):
        h = mkhome(**LAYOUTS["scitl2"])
        r, _ = run_snapshot(h, rc=1, out="boom")
        self.assertEqual(r.steps[-1][1], "WARN"); self.assertNotIn("FAIL", [s[1] for s in r.steps])

    def test_path_with_space_is_quoted(self):
        base = tempfile.mkdtemp(dir=_BASE.name)
        h = os.path.join(base, "my home"); os.makedirs(h)
        mkvenv(h, "venvs/itl_venv"); os.makedirs(os.path.join(h, "SVOps"))
        _, m = run_snapshot(h)
        self.assertIn(f"source '{h}/venvs/itl_venv/bin/activate' && cd '{h}/SVOps'", m.call_args[0][0][2])

class RealBash(unittest.TestCase):
    """Run the REAL command through a real `bash -lc` against a fake act/git."""
    def test_end_to_end_subshell_leaves_parent_untouched(self):
        h = mkhome(**LAYOUTS["scitl1"])
        fb = os.path.join(h, "fakebin"); os.makedirs(fb)
        with open(os.path.join(fb, "git"), "w") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(fb, "git"), 0o755)
        env_before = dict(os.environ)
        r = FakeResults()
        with mock.patch.dict(os.environ, {"HOME": h, "H6WC_FAKEBIN": fb}), \
             mock.patch.object(su, "status_line"), mock.patch.object(su, "section"), \
             mock.patch.object(su, "info"), mock.patch.object(su, "log_only") as lg, \
             mock.patch.object(su, "_post_snapshot_to_slack"):
            su.pdif_snapshot(r, HG, "lab1", "s4tc-v3-b284", False)
            self.assertNotIn("ACT_VENV_MARK", os.environ)             # parent env not touched
        self.assertEqual(r.steps[-1][:2], ("pdif_snapshot", "OK"), r.steps)
        logged = lg.call_args[0][0]
        self.assertIn("act-from:venvs/itl_venv", logged)               # ran under the fallback venv
        self.assertIn(f"cwd:{h}/Joby/SVOps", logged)
        self.assertIn("args:snapshot -t lab1 -d lab1 snapshot for s4tc-v3-b284", logged)
        self.assertEqual(dict(os.environ), env_before)                 # incl. PATH/VIRTUAL_ENV

def tearDownModule():
    _BASE.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
