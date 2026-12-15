#!/usr/bin/env python3
"""feature/itl-manual-podl: tests for itl_software_update.py --manual-podl.

Each scenario runs main() of a given tree in a SUBPROCESS (this file re-execs
itself as the driver) with every lab-touching call mocked: podl_launcher_client,
check_podl_energise_result, load_group, wait_for_ping, run_hrr_phase, ams, pdif,
Results (fake that records steps/failures), input(). The driver prints one JSON
record of what happened (events in order, steps, prompts, stdout, exit code).
Never touches a lab.

Run:  ~/venvs/itl_venv/bin/python3 ~/lab-team/state/manual_podl_tests.py
      TREE=<path>  tree under test (default ~/repos/git.na.joby.aero/lab-automation)
      BASE=<path>  baseline tree for the "normal mode unchanged" comparison
                   (default: `git archive main` of TREE into a temp dir)
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

TREE = os.environ.get("TREE", os.path.expanduser("~/repos/git.na.joby.aero/lab-automation"))
PY = sys.executable


# ───────────────────────────── driver (child process) ─────────────────────────
def driver(tree, argv, replies):
    """Run itl_software_update.main() from `tree`. `replies` is a list of
    strings (returned by successive input() calls) or "EOF" (raise EOFError)."""
    import builtins
    import io
    import contextlib
    from unittest import mock
    sys.path.insert(0, tree)
    sys.dont_write_bytecode = True
    os.chdir(tree)
    events, prompts, steps, fails = [], [], [], []
    import itl_software_update as m

    class FakeResults:
        def __init__(self, *a, **k):
            self.data = {"steps": [], "warnings": [], "failures": [], "success": True,
                         "load_reports": []}
        def step(self, name, status, detail="", fields=None):
            self.data["steps"].append([name, status, detail]); steps.append([name, status, detail]); events.append(["step", name, status])
        def add_failure(self, line):
            self.data["failures"].append(line); fails.append(line); self.data["success"] = False; events.append(["failure"])
        def add_warning(self, line):
            self.data["warnings"].append(line)
        def finalize(self, *a, **k): events.append(["finalize"])
        def write(self, *a, **k): events.append(["write"]); return "/tmp/fake_results.json"
        def scan(self, *a, **k): return []

    replies = list(replies)

    def fake_input(prompt=""):
        prompts.append(prompt); events.append(["input"])
        r = replies.pop(0) if replies else "EOF"
        if r == "EOF":
            raise EOFError
        return r

    def rec(name, ret=None):
        def f(*a, **k):
            events.append([name]); return ret
        return f

    def podl(data, **k):
        events.append(["podl_push", sorted(data.items())[0][0]]); return {"energised_unexpectedly": False}

    def load_group(hw, name, *a, **k):
        events.append(["load_group", name])

    lines = []
    patches = [
        mock.patch.object(m, "info", lambda msg="", *a, **k: lines.append("info: " + str(msg))),
        mock.patch.object(m, "section", lambda t, *a, **k: lines.append("section: " + str(t))),
        mock.patch.object(m, "status_line", lambda t, st="", *a, **k: lines.append("status: %s [%s]" % (t, st))),
        mock.patch.object(m, "setup_logging", lambda *a, **k: "/tmp/fake.log"),
        mock.patch.object(m, "Results", FakeResults),
        mock.patch.object(m, "load_hardware_config", lambda *a, **k: {}),
        mock.patch.object(m, "get_software_version_numbers", lambda *a, **k: ([3], [3])),
        mock.patch.object(m, "lab_is_powered", lambda: True),
        mock.patch.object(m, "podl_launcher_client", podl),
        mock.patch.object(m, "check_podl_energise_result",
                          lambda r, res, label: events.append(["check", label])),
        mock.patch.object(m, "print_podl_numbers", lambda title, d: events.append(["numbers", title])),
        mock.patch.object(m, "podl_settle_delay", lambda *a, **k: events.append(["settle"])),
        mock.patch.object(m, "wait_for_ping", lambda *a, **k: True),
        mock.patch.object(m, "load_group", load_group),
        mock.patch.object(m, "run_hrr_phase", rec("hrr")),
        mock.patch.object(m, "run_sim_phase", rec("sim"), create=True),   # absent on baseline
        mock.patch.object(m, "run_ams_and_git_status_phase", rec("ams", None)),
        mock.patch.object(m, "pdif_snapshot", rec("pdif")),
        mock.patch.object(m, "print_summary", rec("summary")),
        mock.patch.object(builtins, "input", fake_input),
        mock.patch.object(sys, "argv", ["itl_software_update.py"] + argv),
    ]
    buf = io.StringIO()
    code = None
    with contextlib.ExitStack() as st:
        for p in patches:
            st.enter_context(p)
        with contextlib.redirect_stdout(buf):
            try:
                m.main()
            except SystemExit as e:
                code = e.code
    out = [l for l in lines + buf.getvalue().splitlines()
           if "Started:" not in l and "Log file:" not in l]
    print("@@RESULT@@" + json.dumps({"events": events, "prompts": prompts, "stdout": out,
                                     "code": code, "steps": steps, "failures": fails, "remaining_replies": replies,
                                     "phase1": list(m.PHASE1), "phase2": list(m.PHASE2)}))


def run_scn(tree, argv, replies):
    r = subprocess.run([PY, "-I", __file__, "--driver", tree, json.dumps(argv), json.dumps(replies)],
                       capture_output=True, text=True, timeout=120)
    marker = [l for l in r.stdout.splitlines() if l.startswith("@@RESULT@@")]
    assert marker, "driver failed:\nSTDOUT:\n%s\nSTDERR:\n%s" % (r.stdout[-2000:], r.stderr[-3000:])
    return json.loads(marker[-1][len("@@RESULT@@"):])


# ───────────────────────────────── tests ──────────────────────────────────────
BASE_ARGS = ["-t", "s4tc-v3-b278", "-v", "vft-5.4.3"]


def names(res, kind):
    return [e for e in res["events"] if e[0] == kind]


class Manual(unittest.TestCase):
    def test_manual_skips_both_automated_pushes_and_checks(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], ["", ""])
        self.assertEqual(r["code"], 0)
        self.assertEqual(names(r, "podl_push"), [])
        self.assertEqual(names(r, "check"), [])

    def test_manual_pauses_twice_with_by_hand_prompts(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], ["", ""])
        self.assertEqual(len(r["prompts"]), 2)
        self.assertIn("BY HAND", r["prompts"][0])
        self.assertIn("LOCAL", r["prompts"][0])
        self.assertNotIn("REMOTE", r["prompts"][0])
        self.assertIn("BY HAND", r["prompts"][1])
        self.assertIn("Phase 2", r["prompts"][1])
        self.assertEqual(r["remaining_replies"], [])

    def test_manual_prints_numbers_for_both_phases_before_each_pause(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], ["", ""])
        seq = [e[0] if e[0] != "numbers" else e[1] for e in r["events"]
               if e[0] in ("numbers", "input")]
        self.assertEqual(seq, ["Applying All-Emulated PoDL numbers:", "input",
                               "Applying mode4c (Real) PoDL numbers:", "input"])

    def test_manual_pauses_are_unskippable_with_yes_and_dry(self):
        for extra in (["-s"], ["-y"], ["--yes"], ["--skip-confirmation"], ["--dry"], ["-y", "--dry"]):
            r = run_scn(TREE, BASE_ARGS + ["--manual-podl"] + extra, ["", ""])
            self.assertEqual(len(r["prompts"]), 2, extra)
            self.assertEqual(r["code"], 0, extra)

    def test_manual_phase1_eof_aborts_before_anything_else(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl", "-y"], [])   # stdin closed immediately
        self.assertEqual(r["code"], 1)
        self.assertEqual(names(r, "podl_push"), [])
        self.assertEqual(names(r, "load_group"), [])
        self.assertEqual(names(r, "hrr"), [])
        self.assertIn(["step", "podl_fi_box_remote", "FAIL"], r["events"])
        self.assertIn(["failure"], r["events"])
        self.assertIn(["write"], r["events"])

    def test_manual_phase2_eof_aborts_with_fail_step_and_results(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl", "-y"], [""])   # phase 1 ok, phase 2 EOF
        self.assertEqual(r["code"], 1)
        self.assertEqual(len(r["prompts"]), 2)
        self.assertIn(["step", "podl_phase2", "FAIL"], r["events"])
        self.assertNotIn(["step", "podl_phase2", "OK"], r["events"])
        self.assertIn(["failure"], r["events"])
        ev = [e[0] for e in r["events"]]
        self.assertLess(ev.index("failure"), ev.index("finalize"))
        self.assertLess(ev.index("finalize"), ev.index("write"))
        # phase-1 loads happened, phase-2 loads / hrr / ams / pdif never did
        loads = [e[1] for e in names(r, "load_group")]
        self.assertTrue(loads)
        self.assertEqual(names(r, "hrr"), [])
        self.assertEqual(names(r, "ams"), [])
        self.assertEqual(names(r, "pdif"), [])
        self.assertEqual(names(r, "podl_push"), [])

    def test_manual_phase2_pause_comes_after_phase1_loads_before_phase2_loads(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], ["", ""])
        ev = r["events"]
        second_input = [i for i, e in enumerate(ev) if e[0] == "input"][1]
        first_input = [i for i, e in enumerate(ev) if e[0] == "input"][0]
        loads = [(i, e[1]) for i, e in enumerate(ev) if e[0] == "load_group"]
        p1 = [i for i, n in loads if n in r["phase1"]]
        p2 = [i for i, n in loads if n in r["phase2"]]
        self.assertTrue(p1 and p2)
        self.assertTrue(all(first_input < i < second_input for i in p1))
        self.assertTrue(all(i > second_input for i in p2))

    def test_manual_run_records_operator_set_in_results(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], ["", ""])
        self.assertIn("Manual PoDL", "\n".join(r["stdout"]))
        self.assertIn(["step", "podl_phase1", "OK"], r["events"])
        self.assertIn(["step", "podl_phase2", "OK"], r["events"])
        self.assertIn(["settle"], r["events"])      # settle still runs after the operator confirms

    def test_manual_mode_never_mentions_remote(self):
        # box stays in LOCAL control under --manual-podl: no REMOTE in prompts, output or step text
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], ["", ""])
        blob = "\n".join(r["stdout"] + r["prompts"] + [" ".join(map(str, st)) for st in r["steps"]])
        self.assertNotIn("REMOTE", blob)
        self.assertIn("LOCAL control", blob)
        step = [st for st in r["steps"] if st[0] == "podl_fi_box_remote"]   # key kept stable
        self.assertEqual(step[0][1], "OK")

    def test_manual_eof_on_phase1_gate_aborts_with_manual_text(self):
        r = run_scn(TREE, BASE_ARGS + ["--manual-podl"], [])
        self.assertEqual(r["code"], 1)
        blob = "\n".join(r["stdout"] + r["failures"] + [" ".join(map(str, st)) for st in r["steps"]])
        self.assertNotIn("REMOTE", blob)

    def test_help_documents_flag(self):
        r = subprocess.run([PY, "-I", "-c",
                            "import sys; sys.path.insert(0, %r); sys.dont_write_bytecode=True; "
                            "sys.argv=['x','--help']; import itl_software_update as m; m.parse_arguments()" % TREE],
                           capture_output=True, text=True, timeout=60)
        self.assertIn("--manual-podl", r.stdout)
        self.assertIn("unskippable", r.stdout)


class Normal(unittest.TestCase):
    def test_normal_mode_still_pushes_and_checks_twice_and_gates_once(self):
        r = run_scn(TREE, BASE_ARGS + ["-y"], [""])
        self.assertEqual(r["code"], 0)
        self.assertEqual(len(names(r, "podl_push")), 2)
        self.assertEqual([e[1] for e in names(r, "check")], ["podl_phase1", "podl_phase2"])
        self.assertEqual(len(r["prompts"]), 1)                       # only the Phase-1 gate
        self.assertNotIn("BY HAND", r["prompts"][0])
        self.assertEqual(r["prompts"][0], ">> Press Enter ONLY once the PoDL FI Box is set to REMOTE... ")
        self.assertNotIn("Manual PoDL", "\n".join(r["stdout"]))

    def test_normal_mode_identical_to_baseline(self):
        base = os.environ.get("BASE")
        tmp = None
        if not base:
            tmp = tempfile.TemporaryDirectory()
            base = tmp.name
            p = subprocess.run("git -C %s archive main | tar -x -C %s" % (TREE, base),
                               shell=True, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.addCleanup(tmp.cleanup)
        for argv, replies in ((BASE_ARGS + ["-y"], [""]),
                              (BASE_ARGS, [""]),
                              (BASE_ARGS + ["--dry", "-y"], [""]),
                              (BASE_ARGS + ["-y"], [])):             # EOF abort path too
            new, old = run_scn(TREE, argv, replies), run_scn(base, argv, replies)
            # the ITL gained a sim step (run_sim_phase, mocked here as event ['sim']) after this
            # baseline; everything else must be identical.
            new["events"] = [e for e in new["events"] if e != ["sim"]]
            self.assertEqual(new, old, argv)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--driver":
        driver(sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4]))
    else:
        unittest.main(verbosity=2)
