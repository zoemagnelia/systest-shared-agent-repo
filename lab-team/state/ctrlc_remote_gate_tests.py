#!/usr/bin/env python3
"""fix/confirm-ctrlc-and-remote-gate: Ctrl-C escapes single-key prompts; -p remote rejected on labs without a real VSCG.
Mocked; NO lab.  Run: TREE=<worktree> ~/venvs/itl_venv/bin/python3 ~/lab-team/state/ctrlc_remote_gate_tests.py"""
import os, sys, unittest
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/lab-team/worktrees/ctrlc-wt"))
os.environ["TREE"] = TREE
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mode_auto_adapt_tests as M          # reuses its whole-main() harness (chdirs to TREE, imports software_update)
se = M.se


class FakeStdin:
    def __init__(self, ch): self.ch = ch
    def fileno(self): return 0
    def read(self, n): return self.ch


class GetSingleKey(unittest.TestCase):
    def key(self, ch):
        with mock.patch.object(se.sys, "stdin", FakeStdin(ch)), mock.patch.object(se.sys, "platform", "linux"), \
             mock.patch.object(se.termios, "tcgetattr", return_value="OLD"), mock.patch.object(se.termios, "tcsetattr") as ts, \
             mock.patch.object(se.tty, "setraw"):
            try: r = se.get_single_key()
            except KeyboardInterrupt: r = KeyboardInterrupt
            ts.assert_called_once_with(0, se.termios.TCSADRAIN, "OLD")        # terminal restored in every case
            return r

    def test_ctrl_c_raises_and_terminal_is_restored(self):
        self.assertIs(self.key("\x03"), KeyboardInterrupt)

    def test_other_keys_returned(self):
        for k in ("y", "n", "\r", "\x1b", "x"): self.assertEqual(self.key(k), k)

    def test_win32_ctrl_c(self):
        mc = mock.Mock(); mc.getch.return_value = b"\x03"
        with mock.patch.object(se.sys, "platform", "win32"), mock.patch.object(se, "msvcrt", mc, create=True):
            with self.assertRaises(KeyboardInterrupt): se.get_single_key()
        mc.getch.return_value = b"y"
        with mock.patch.object(se.sys, "platform", "win32"), mock.patch.object(se, "msvcrt", mc, create=True):
            self.assertEqual(se.get_single_key(), "y")


class ConfirmAndTopLevel(unittest.TestCase):
    def test_confirm_aborts_on_ctrl_c_instead_of_looping(self):
        with mock.patch.object(se, "info"), mock.patch.object(se, "get_single_key", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt): se.confirm("x? (Y/n)", False)

    def test_confirm_keys_unchanged(self):
        for keys, want in ((["y"], True), (["\r"], True), (["\n"], True), (["n"], False), (["\x1b"], False), (["q", "y"], True)):
            with mock.patch.object(se, "info"), mock.patch.object(se, "get_single_key", side_effect=keys):
                self.assertEqual(se.confirm("x", False), want, keys)

    def test_main_guard_exits_130_with_clean_line(self):
        src = open(os.path.join(TREE, "software_update.py")).read()
        tail = src[src.index('if __name__ == "__main__":'):]
        out = []
        g = {"__name__": "__main__", "main": mock.Mock(side_effect=KeyboardInterrupt), "sys": sys, "print": lambda *a: out.append(" ".join(map(str, a)))}
        with self.assertRaises(SystemExit) as c: exec(tail, g)
        self.assertEqual(c.exception.code, 130); self.assertEqual(out, ["\nAborted by user (Ctrl-C)"])

    def test_ctrl_c_mid_borrow_still_reverts_before_propagating(self):
        ev = []
        r = M.Res()
        with mock.patch.object(se, "snapshot_running", side_effect=lambda a: list(a)), mock.patch.object(se, "stop_sim_apps", return_value=(True, "")), \
             mock.patch.object(se, "start_sim_apps", side_effect=lambda a: ev.append("restart") or (True, "")), \
             mock.patch.object(se, "info"), mock.patch.object(se, "section"), mock.patch.object(se, "status_line"):
            def load(): raise KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                se.borrow_config(r, "4c", "G", ["p"], False, M.MDC, lambda: ev.append("enter") or True, lambda: ev.append("exit") or True, load)
        self.assertEqual(ev, ["enter", "exit", "restart"])     # lab restored + sim apps restarted, THEN the interrupt reached the caller

    def test_ctrl_c_at_a_confirm_inside_the_borrow_reverts_then_propagates(self):
        # 2e start; Ctrl-C at the first load confirm AFTER the sim apps were stopped (i.e. inside the 4c borrow).
        def cf(msg, sk):
            if "load environment" in msg and se._SIM_APPS_DOWN: raise KeyboardInterrupt
            return True
        with self.assertRaises(KeyboardInterrupt):
            M.run_main(M.P2E_INH, pilot="inhabited", confirm_fn=cf)
        self.assertEqual(set(se._SIM_APPS_DOWN), set())        # the harness's start() clears it: sim apps were restarted by the revert


class RemoteGate(unittest.TestCase):
    def go(self, lab, pilot, preset=M.P4C_INH):
        return M.run_main(preset, pilot=pilot, lab=lab, remote_cap=se.lab_has_remote_config(lab) if pilot != "mcl" else False)

    def test_scitl1_and_critl_remote_rejected_before_any_action(self):
        for lab in ("scitl1", "critl"):
            ev, code, r = self.go(lab, "remote")
            self.assertEqual(code, 1, lab)
            self.assertTrue(any("cannot run -p remote" in m and lab in m and "Use -p inhabited" in m for m in M.infos(ev)), lab)
            self.assertEqual([e for e in ev if not (isinstance(e, tuple) and e[0] in ("info", "section"))], [], lab)    # no act_update/podl/poe/loads/sim

    def test_scitl2_remote_still_proceeds(self):
        for preset in (M.P4C_REM, M.P2E_INH, M.P4C_INH):
            ev, code, _ = self.go("scitl2", "remote", preset)
            self.assertEqual(code, "stopped-at-sim-update", preset)
            self.assertFalse(any("cannot run -p remote" in m for m in M.infos(ev)))

    def test_inhabited_unaffected_everywhere(self):
        for lab in ("scitl1", "scitl2", "critl"):
            ev, code, _ = self.go(lab, "inhabited")
            self.assertEqual(code, "stopped-at-sim-update", lab)
            self.assertFalse(any("cannot run -p remote" in m for m in M.infos(ev)), lab)

    def test_gate_is_before_any_lab_interaction_in_source(self):
        t = open(os.path.join(TREE, "software_update.py")).read()
        g = t.index("cannot run -p remote")
        for later in ("section(\"Lab Mode Check\")", "act_update(results"):
            if later in t[t.index("def main():"):]: self.assertLess(g, t.index(later, t.index("def main():")), later)

    def test_scitl1_remote_yaml_is_gone_and_gate_handles_the_missing_file(self):
        self.assertFalse(os.path.exists(os.path.join(TREE, "lab_configs/scitl1/software_update_config_remote.yaml")))
        self.assertEqual({l: se.lab_has_remote_config(l) for l in ("scitl1", "critl", "scitl2", "itl1", "mcl")},
                         {"scitl1": False, "critl": False, "scitl2": True, "itl1": False, "mcl": False})
        self.assertTrue(os.path.exists(os.path.join(TREE, "lab_configs/critl/software_update_config_remote.yaml")))   # critl kept for now
        ev, code, r = M.run_main(M.P4C_INH, pilot="remote", lab="scitl1", remote_cap=se.lab_has_remote_config("scitl1"))
        self.assertEqual(code, 1)                                   # clean exit via the gate, not a SystemExit("No config ...")
        self.assertTrue(any("scitl1 cannot run -p remote" in m for m in M.infos(ev)))

    def test_no_code_hard_requires_the_scitl1_remote_yaml(self):
        import subprocess
        out = subprocess.run(["git", "grep", "-n", "scitl1.*software_update_config_remote\\|config_remote.*scitl1"], cwd=TREE, capture_output=True, text=True).stdout
        self.assertEqual([l for l in out.splitlines() if not l.startswith("software_load_gui.py")], [])    # GUI mention is a comment

    def test_mcl_unaffected(self):
        def cf(msg, sk):
            raise M.Stop()          # stop at the first confirm (act_update): past the gate, before any real launcher/docker step
        ev, code, _ = M.run_main(M.P4C_INH, pilot="mcl", lab="mcl", remote_cap=False, confirm_fn=cf)
        self.assertFalse(any("cannot run -p remote" in m for m in M.infos(ev)))

    def test_auto_adapt_borrow_not_blocked(self):
        ev, code, _ = M.run_main(M.P2E_INH, pilot="inhabited", lab="scitl2", remote_cap=True)
        self.assertIn(("powerup", "remote"), ev)


if __name__ == "__main__":
    unittest.main(verbosity=1)
