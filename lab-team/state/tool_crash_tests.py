"""Unit tests for the build-log decoder-SIGSEGV tool-crash classifier. Run: ~/venvs/itl_venv/bin/python3 state/tool_crash_tests.py"""
import os, sqlite3, sys, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "analytics"))
import ingest as ING

LOG = """[run_001 - s4sysv_2893_dark_vsc] step ok
[run_001 - s4sysv_2893_dark_vsc] Caught signal 11
/lib/libcmessage_decoder.so.2.1.10(uiSerializeBuiltInTestReportMessageToStruct+0x1a4) [0x7f]
[run_002 - s4sysv_8650_noise_vsc1] Caught signal 11
frame: libcmessage_decoder.so.2.1.10(uiSerializeEthernetHardwareStatusMessageToStruct+0x9) [0x1]
[run_003 - s4sysv_6256_x] Caught signal 11 but no decoder frame
[run_004 - s4sysv_6272_y] timeout waiting
"""


class Detect(unittest.TestCase):
    def test_attribution_and_function(self):
        got = ING.detect_decoder_crashes(LOG)
        self.assertEqual(sorted(got), [1, 2])
        self.assertEqual(got[1], {"scenario": "s4sysv_2893_dark_vsc", "function": "uiSerializeBuiltInTestReportMessageToStruct"})
        self.assertEqual(got[2]["function"], "uiSerializeEthernetHardwareStatusMessageToStruct")
    def test_signal_without_frame_or_empty(self):
        self.assertEqual(ING.detect_decoder_crashes("[run_003 - s4sysv_1_x] Caught signal 11\n"), {})
        self.assertEqual(ING.detect_decoder_crashes(""), {})
        self.assertEqual(ING.detect_decoder_crashes(None), {})

    def test_apply_only_to_failing(self):
        crash = {"scenario": "s4sysv_1_x", "function": "uiSerializeAMessageToStruct"}
        fail = {"category": "INFRA_SETUP", "root_cause": "timeout", "root_cause_source": "x"}
        r = ING.apply_tool_crash(fail, crash)
        self.assertEqual((r["category"], r["root_cause"]), ("TOOL_CRASH", ING.TOOL_CRASH_CAUSE))
        self.assertEqual(r["root_cause_source"], "buildlog:uiSerializeAMessageToStruct")
        self.assertEqual(ING.apply_tool_crash({"category": "PASS", "root_cause": ""}, crash)["category"], "PASS")
        self.assertIs(ING.apply_tool_crash(fail, None), fail)

    def test_distinct_signature(self):
        sig = ING.normalize_signature("TOOL_CRASH", ING.TOOL_CRASH_CAUSE)
        self.assertTrue(sig.startswith("TOOL_CRASH:cmessage-decoder sigsegv"))
        self.assertNotEqual(sig, ING.normalize_signature("INFRA_SETUP", "timeout"))


class FakeTC:
    def __init__(self, text): self.text, self.calls = text, 0
    def get_bytes(self, path):
        self.calls += 1; assert "downloadBuildLog.html?buildId=7" in path; return self.text.encode()


class Cache(unittest.TestCase):
    def test_only_failed_and_cached(self):
        c = sqlite3.connect(":memory:"); ING.init_db(c)
        tc = FakeTC(LOG)
        self.assertEqual(ING.decoder_crashes_for_build(tc, c, {"id": 7, "status": "SUCCESS"}), {})
        self.assertEqual(tc.calls, 0)
        b = {"id": 7, "status": "FAILURE"}
        first = ING.decoder_crashes_for_build(tc, c, b)
        second = ING.decoder_crashes_for_build(tc, c, b)
        self.assertEqual(first, second); self.assertEqual(sorted(second), [1, 2]); self.assertEqual(tc.calls, 1)
    def test_fetch_failure_not_cached(self):
        class Bad:
            def get_bytes(self, p): raise OSError("boom")
        c = sqlite3.connect(":memory:"); ING.init_db(c)
        self.assertEqual(ING.decoder_crashes_for_build(Bad(), c, {"id": 7, "status": "FAILURE"}), {})
        self.assertEqual(c.execute("SELECT COUNT(*) FROM build_log_scan").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
