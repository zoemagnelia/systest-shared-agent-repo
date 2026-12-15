#!/usr/bin/env python3
"""feature/itl-manual-podl: act-load "Device not found" no longer a false OK. Uses REAL act_sdk protobuf
messages + the REAL SystemLoadPrinter; nothing touches a lab.
Run: ~/venvs/itl_venv/bin/python3 ~/lab-team/state/not_found_tests.py"""
import contextlib, io, os, sys, unittest
from unittest import mock
TREE = os.environ.get("TREE", os.path.expanduser("~/repos/git.na.joby.aero/lab-automation"))
sys.path.insert(0, TREE); sys.dont_write_bytecode = True; os.chdir(TREE)
from act_sdk import act_pb2
from act_sdk.system_loader import SystemLoader
import software_update as se
import itl_software_update as itl

M = act_pb2.LoadStatusMessage
WARN = M.LoadStatusMessageLevels.LOAD_STATUS_LEVEL_WARN
OKL = M.LoadStatusMessageLevels.LOAD_STATUS_LEVEL_SUCCESS


def ignore(tok, pos, reason="Device not found"):
    ds = M.DeviceStatusMessage(session_token=tok)
    ds.ignore_zynq_target.location.category = "EmulatorZynq"; ds.ignore_zynq_target.location.position = pos
    ds.ignore_zynq_target.reason = reason
    return M(level=WARN, text=reason, device_status=ds)


def target(tok, pos):
    ds = M.DeviceStatusMessage(session_token=tok)
    ds.zynq_device_load_target.location.category = "EmulatorZynq"; ds.zynq_device_load_target.location.position = pos
    ds.zynq_device_load_target.target_ip = "10.0.0.1"
    return M(level=OKL, text="loading", device_status=ds)


def done(tok):
    ds = M.DeviceStatusMessage(session_token=tok)
    ds.device_load_complete.message = "done"
    return M(level=OKL, text="done", device_status=ds)


def sysmsg(text):
    return M(level=WARN, text=text, system_status=M.SystemStatusMessage(system_status=text))


class _H(SystemLoader):
    def __init__(self): pass


class FakeLoader:
    """Stands in for act_client.get_system_loader(): chainable setters, real is_* predicates."""
    def __init__(self, msgs): self.msgs = msgs; self.h = _H()
    def __getattr__(self, n):
        if n.startswith("is_") and n != "is_dry_run" and hasattr(self.h, n):
            return getattr(self.h, n)
        return lambda *a, **k: self
    def execute(self): yield from self.msgs


def run_load_zynq(msgs):
    fl = FakeLoader(msgs)
    with mock.patch.object(se.act_client, "get_system_loader", lambda: fl), contextlib.redirect_stdout(io.StringIO()):
        return se.load_zynq("env", "bn", "tag", None, ["X"], False, 0)


class FR:
    def __init__(s): s.steps = []; s.failures = []; s.warnings = []
    def step(s, n, st, d="", fields=None): s.steps.append((n, st, d))
    def add_failure(s, l): s.failures.append(l)
    def add_warning(s, l): s.warnings.append(l)
    def scan(s, *a, **k): return []


class Tally(unittest.TestCase):
    def test_all_not_found(self):
        r = run_load_zynq([ignore(str(i), str(i)) for i in range(13)] + [sysmsg("Load completed with warnings")])
        self.assertEqual(r, {"total": 13, "not_found": 13})

    def test_some_not_found(self):
        msgs = [ignore("a", "1"), ignore("b", "2"), target("c", "3"), done("c"), target("d", "4"), done("d")]
        self.assertEqual(run_load_zynq(msgs), {"total": 4, "not_found": 2})

    def test_none_not_found(self):
        self.assertEqual(run_load_zynq([target("c", "3"), done("c")]), {"total": 1, "not_found": 0})

    def test_other_ignore_reason_not_counted(self):
        r = run_load_zynq([ignore("a", "1", "Device not found in snapshot"), ignore("b", "2", "SCRN mismatch"),
                           ignore("c", "3")])
        self.assertEqual(r, {"total": 3, "not_found": 1})

    def test_empty_load(self):
        self.assertEqual(run_load_zynq([]), {"total": 0, "not_found": 0})

    def test_tally_error_never_breaks_load(self):
        fl = FakeLoader([ignore("a", "1")])
        t = se._LoadTally(fl)
        with mock.patch.object(t, "_tally", side_effect=RuntimeError("x")):
            self.assertEqual(len(list(t.execute())), 1)


class Outcome(unittest.TestCase):
    def test_all_fails_and_flips_success(self):
        r = FR()
        self.assertEqual(se.apply_not_found_outcome(r, "g:env", {"total": 13, "not_found": 13}), "FAIL")
        self.assertEqual(r.steps, [("g:env", "FAIL", "13/13 devices not found — nothing loaded")])
        self.assertEqual(r.failures, ["g:env: 13/13 devices not found — nothing loaded"]); self.assertEqual(r.warnings, [])
        real = se.Results("l", "t", "p", False)
        real.step("g:env", "FAIL", "x"); real.add_failure("f"); real.finalize("/tmp/x")
        self.assertFalse(real.data["success"])

    def test_some_warns_without_failing(self):
        r = FR()
        self.assertEqual(se.apply_not_found_outcome(r, "g:env", {"total": 4, "not_found": 1}), "WARN")
        self.assertEqual(r.steps, [("g:env", "WARN", "1/4 devices not found")])
        self.assertEqual(r.warnings, ["g:env: 1/4 devices not found"]); self.assertEqual(r.failures, [])

    def test_none_or_no_tally_records_nothing(self):
        for s in (None, {}, {"total": 3, "not_found": 0}):
            r = FR(); self.assertIsNone(se.apply_not_found_outcome(r, "g", s)); self.assertEqual(r.steps, [])


class Integration(unittest.TestCase):
    HW = {"emulator_zynq": {"lru_list": ["X"], "environments": [{"name": "e", "build_name": "b", "pdif_tag": None}]}}

    def run_itl(self, tally, captured=""):
        class A: dry_run = False; skip_conf = True; build_tag = "s4tc-v3-b1"; rtos = "safe"; load_by_build_name = False
        res, st = FR(), []
        class Buf:
            def __enter__(s): return io.StringIO(captured)
            def __exit__(s, *a): return False
        with mock.patch.object(itl, "load_zynq", lambda *a, **k: tally), mock.patch.object(itl, "capture", lambda **k: Buf()), \
             mock.patch.object(itl, "group_header", lambda *x: None), mock.patch.object(itl, "print_group_details", lambda *x: None), \
             mock.patch.object(itl, "info", lambda *x, **k: None), mock.patch.object(itl, "log_only", lambda *x: None), \
             mock.patch.object(itl, "status_line", lambda t, s="", *x, **k: st.append(s)):
            itl.load_group(self.HW, "emulator_zynq", 1, 1, A(), res, "3")
        return res, st

    def test_itl_all_not_found_fails(self):
        res, st = self.run_itl({"total": 13, "not_found": 13}, "Load completed with warnings")
        self.assertEqual(st, ["FAIL"]); self.assertEqual(res.steps[-1][1], "FAIL"); self.assertTrue(res.failures)

    def test_itl_some_not_found_warns(self):
        res, st = self.run_itl({"total": 13, "not_found": 2})
        self.assertEqual(st, ["WARN"]); self.assertEqual(res.steps[-1][:2], ("emulator_zynq:e", "WARN"))
        self.assertEqual(res.failures, []); self.assertEqual(len(res.warnings), 1)

    def test_itl_clean_load_still_ok(self):
        res, st = self.run_itl({"total": 13, "not_found": 0})
        self.assertEqual(st, ["OK"]); self.assertEqual(res.steps, [("emulator_zynq:e", "OK", "")])

    def test_itl_none_tally_still_ok(self):
        res, st = self.run_itl(None)
        self.assertEqual(st, ["OK"])

    def test_itl_load_completed_with_failures_still_fails(self):
        res, st = self.run_itl({"total": 3, "not_found": 0}, "Load completed with failures")
        self.assertEqual(st, ["FAIL"]); self.assertEqual(res.steps[-1][2], "load reported failures")

    def test_itl_failures_text_wins_over_not_found(self):
        res, st = self.run_itl({"total": 3, "not_found": 1}, "Load completed with failures")
        self.assertEqual(res.steps[-1][2], "load reported failures"); self.assertEqual(res.warnings, [])


if __name__ == "__main__":
    unittest.main()
