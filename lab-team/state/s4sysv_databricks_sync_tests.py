import importlib.util, os, re, sqlite3, tempfile, unittest, urllib.request
from unittest import mock

H = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("d", os.path.join(H, "..", "s4sysv_databricks_sync.py"))
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)

ENV = {"DATABRICKS_CATALOG": "main", "DATABRICKS_SCHEMA": "system_test"}
BCOLS = "build_id,ts,lab,source,config,branch,number,status,flight_script,ntests,ingested_at,vcs_number,maestro_tag,preset,usid,build_tag,mdc_tag,saas_client,meta_at"


def make_store(path):
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE builds (build_id INTEGER PRIMARY KEY, ts TEXT, lab TEXT, source TEXT, config TEXT, branch TEXT, number TEXT, status TEXT,
      flight_script TEXT, ntests INTEGER, ingested_at TEXT, vcs_number TEXT, maestro_tag TEXT, preset TEXT, usid TEXT, build_tag TEXT,
      mdc_tag TEXT, saas_client TEXT, meta_at TEXT);
    CREATE TABLE results (build_id INTEGER, run_idx INTEGER, test_name TEXT, ts TEXT, lab TEXT, source TEXT, branch TEXT, scenario_id TEXT,
      variant_key TEXT, feature_basename TEXT, candidates TEXT, multi INTEGER, subsystem TEXT, facet TEXT, speed INTEGER, status TEXT,
      duration_ms INTEGER, attr_src TEXT, PRIMARY KEY (build_id, run_idx, test_name));
    CREATE TABLE test_classes (scenario_id TEXT, test_name TEXT, cls TEXT, PRIMARY KEY (scenario_id, test_name));""")
    for bid, tag in ((1, "s4tc-v3-b1"), (2, "s4tc-v4-b2"), (3, "s4tc-v5-b3"), (4, None)):
        db.execute("INSERT INTO builds (build_id,ts,lab,build_tag,ntests,ingested_at) VALUES (?,?,?,?,?,?)",
                   (bid, "2026-10-01T00:00:00Z", "CRITL", tag, 2, "2026-10-01 08:20:20"))
        for i in range(3 if bid == 2 else 2):
            db.execute("INSERT INTO results (build_id,run_idx,test_name,ts,scenario_id,multi,speed,status) VALUES (?,?,?,?,?,?,?,?)",
                       (bid, i, "it's \\ a 'name' %d" % i, "2026-10-01T00:00:00Z", "11", 0, None if i else 60, "SUCCESS"))
    db.execute("INSERT INTO test_classes VALUES ('11','n1','critical'), ('12','n2','normal')")
    db.commit(); db.close()


LIT = re.compile(r"'((?:[^'\\]|\\.)*)'", re.S)
_UN = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "'": "'", '"': '"'}


def spark_unescape(body):
    """Independent reference for Spark SQL string-literal unescaping (\\n \\r \\t \\0 \\\\ \\' \\uXXXX)."""
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c != "\\":
            out.append(c); i += 1
        elif body[i + 1] in "01234567":      # Spark reads \ followed by up to 3 octal digits as ONE octal char
            j = i + 1
            while j < len(body) and j < i + 4 and body[j] in "01234567":
                j += 1
            out.append(chr(int(body[i + 1:j], 8))); i = j
        elif body[i + 1] == "u":
            out.append(chr(int(body[i + 2:i + 6], 16))); i += 6
        else:
            out.append(_UN[body[i + 1]]); i += 2
    return "".join(out)


class FakeRemote:
    """In-memory sqlite standing in for Databricks: runs the exact SQL the script emits (after dialect translation)."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:"); self.log = []

    def run(self, st):
        self.log.append(st)
        s = re.sub(r"main\.system_test\.", "", st)
        s = LIT.sub(lambda m: "'" + spark_unescape(m.group(1)).replace("'", "''") + "'", s.replace("TIMESTAMP'", "'"))
        m = re.match(r"CREATE OR REPLACE TABLE (\S+)", s)
        if m:
            self.db.execute("DROP TABLE IF EXISTS " + m.group(1)); s = s.replace("CREATE OR REPLACE", "CREATE", 1)
        if s.startswith("INSERT OVERWRITE"):
            t = s.split()[2]; self.db.execute("DELETE FROM " + t); s = "INSERT INTO " + t + " " + s.split(" ", 3)[3]
        cur = self.db.execute(s)
        return [list(map(str, r)) for r in cur.fetchall()] if s.startswith("SELECT") else []

    def count(self, t):
        return self.db.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]

    def inserts(self):
        return [x for x in self.log if x.startswith("INSERT INTO")]


class Sync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.p = os.path.join(self.tmp, "s.db"); make_store(self.p)
        self.store = d.read_store(self.p)

    def go(self, client, execute=True):
        return d.sync(self.store, client, execute, out=lambda *_: None, env=ENV)

    def test_v5_excluded_and_aliases(self):
        self.assertEqual(len(self.store["builds"]), 3)
        self.assertEqual(self.store["excluded_builds"], 1)
        self.assertEqual(len(self.store["results"]), 2 + 3 + 2)       # builds 1,2,4; v5 build 3 gone
        self.assertEqual({r[0] for r in self.store["results"]}, {1, 2, 4})
        self.assertEqual(self.store["classes"][0], ("11", "n1", "critical"))
        self.assertEqual([c for c, _ in d.RESULTS_COLS][2], "scenario_name")
        self.assertEqual(self.store["results"][0][7], "11")           # test_id <- scenario_id
        self.assertIn("scenario_id AS test_id", d.select_sql(d.RESULTS_COLS, d.RESULTS_SRC, "results"))

    def test_backfill_then_second_run_is_noop(self):
        r = FakeRemote()
        s1 = self.go(r)
        self.assertEqual((r.count("s4sysv_builds"), r.count("s4sysv_results"), r.count("s4sysv_scenario_classes")), (3, 7, 2))
        self.assertEqual(s1["s4sysv_builds"]["rows"], 3)
        n = len(r.inserts()); r.log.clear()
        s2 = self.go(r)
        self.assertEqual((s2["s4sysv_builds"]["rows"], s2["s4sysv_results"]["rows"]), (3, 0))   # builds reload each run
        self.assertEqual([x for x in r.inserts() if "INTO main.system_test.s4sysv_results " in x], [])   # results: nothing re-sent
        self.assertEqual((r.count("s4sysv_builds"), r.count("s4sysv_results"), r.count("s4sysv_scenario_classes")), (3, 7, 2))
        self.assertGreater(n, 0)

    def test_incremental_adds_only_new_build(self):
        r = FakeRemote(); self.go(r)
        db = sqlite3.connect(self.p)
        db.execute("INSERT INTO builds (build_id,ts,lab,build_tag) VALUES (9,'2026-10-02T00:00:00Z','CRITL','s4tc-v4-b9')")
        db.execute("INSERT INTO results (build_id,run_idx,test_name,scenario_id,multi) VALUES (9,0,'x','11',1)")
        db.execute("INSERT INTO test_classes VALUES ('13','n3','normal')"); db.commit(); db.close()
        self.store = d.read_store(self.p)
        s = self.go(r)
        self.assertEqual((s["s4sysv_builds"]["rows"], s["s4sysv_results"]["rows"]), (4, 1))
        self.assertEqual((r.count("s4sysv_builds"), r.count("s4sysv_results"), r.count("s4sysv_scenario_classes")), (4, 8, 3))
        self.assertEqual(r.db.execute("SELECT multi FROM s4sysv_results WHERE build_id=9").fetchone()[0], 1)

    def test_partial_build_is_deleted_and_resent(self):
        r = FakeRemote(); self.go(r)
        r.db.execute("DELETE FROM s4sysv_results WHERE build_id=2 AND run_idx=2")
        s = self.go(r)
        self.assertEqual((s["s4sysv_results"]["partial"], s["s4sysv_results"]["rows"]), (1, 3))
        self.assertEqual(r.count("s4sysv_results"), 7)

    def test_escaping_round_trips(self):
        r = FakeRemote(); self.go(r)
        names = {x[0] for x in r.db.execute("SELECT scenario_name FROM s4sysv_results")}
        self.assertIn("it's \\ a 'name' 0", names)

    def test_classes_full_reload_replaces(self):
        r = FakeRemote(); self.go(r)
        db = sqlite3.connect(self.p); db.execute("DELETE FROM test_classes WHERE scenario_id='12'")
        db.execute("UPDATE test_classes SET cls='flaky'"); db.commit(); db.close()
        self.store = d.read_store(self.p); self.go(r)
        self.assertEqual(r.db.execute("SELECT CAST(test_id AS TEXT), scenario_name, scenario_class FROM s4sysv_scenario_classes").fetchall(), [("11", "n1", "flaky")])
        self.assertFalse([x[0] for x in r.db.execute("select name from sqlite_master") if x[0].endswith("_stage")])

    def test_builds_late_enrichment_propagates(self):
        r = FakeRemote(); self.go(r)
        self.assertIsNone(r.db.execute("SELECT usid FROM s4sysv_builds WHERE build_id=1").fetchone()[0])
        db = sqlite3.connect(self.p)
        db.execute("UPDATE builds SET usid='abc', preset='p', meta_at='2026-10-02 08:20:20' WHERE build_id=1"); db.commit(); db.close()
        self.store = d.read_store(self.p); self.go(r)
        self.assertEqual(r.db.execute("SELECT usid, preset, meta_at FROM s4sysv_builds WHERE build_id=1").fetchone(), ("abc", "p", "2026-10-02 08:20:20"))
        self.assertEqual(r.count("s4sysv_builds"), 3)                  # replaced, not duplicated

    def test_empty_source_aborts_before_any_write(self):
        for key in ("builds", "classes"):
            r = FakeRemote(); self.go(r); r.log.clear()
            st = dict(self.store); st[key] = []
            with self.assertRaises(RuntimeError):
                d.sync(st, r, True, out=lambda *_: None, env=ENV)
            self.assertEqual(r.log, [])                                # nothing sent, target intact
            self.assertEqual((r.count("s4sysv_builds"), r.count("s4sysv_scenario_classes")), (3, 2))
        with self.assertRaises(RuntimeError):
            d.sync(dict(self.store, builds=[]), d.DryRun(), False, out=lambda *_: None, env=ENV)

    def test_resync_build_picks_up_reattribution(self):
        r = FakeRemote(); self.go(r)
        db = sqlite3.connect(self.p)
        db.execute("UPDATE results SET subsystem='Powered Network', attr_src='override' WHERE build_id=1"); db.commit(); db.close()
        self.store = d.read_store(self.p)
        self.assertEqual(self.go(r)["s4sysv_results"]["rows"], 0)      # same row count: not seen (documented limitation)
        s = d.sync(self.store, r, True, out=lambda *_: None, env=ENV, resync=[1])
        self.assertEqual((s["s4sysv_results"]["rows"], s["s4sysv_results"]["partial"]), (2, 1))
        self.assertEqual({x[0] for x in r.db.execute("SELECT subsystem FROM s4sysv_results WHERE build_id=1")}, {"Powered Network"})
        self.assertEqual(r.count("s4sysv_results"), 7)
        s = d.sync(self.store, r, True, out=lambda *_: None, env=ENV, resync_all=True)
        self.assertEqual((s["s4sysv_results"]["rows"], s["s4sysv_results"]["partial"]), (7, 3))
        self.assertEqual(r.count("s4sysv_results"), 7)

    def test_unsupported_object_fails_loud(self):
        for v in ({"a": 1}, [1], object(), ("x",)):
            with self.assertRaises(TypeError): d.literal(v, "STRING")

    def test_nul_never_followed_by_octal_ambiguity(self):
        self.assertEqual(d.literal("\x0012", "STRING"), "'\\u000012'")
        self.assertNotRegex(d.literal("a\x00" + "12", "STRING"), r"\\[0-7]")

    def test_http_error_body_surfaced_without_token(self):
        import io, urllib.error
        err = urllib.error.HTTPError("u", 400, "Bad", {}, io.BytesIO(b'{"message":"PARSE_SYNTAX_ERROR near x"}'))
        c = d.Databricks({"DATABRICKS_HOST": "h", "DATABRICKS_TOKEN": "SECRETTOKEN", "DATABRICKS_WAREHOUSE_ID": "w"})
        with mock.patch.object(urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as e:
                c.run("SELECT 1")
        self.assertIn("PARSE_SYNTAX_ERROR", str(e.exception)); self.assertNotIn("SECRETTOKEN", str(e.exception))

    def test_http_error_redacts_planted_tokens(self):
        import io, urllib.error
        tok = "s3cr3t-Tok_value.XYZ"
        body = ('{"message":"bad auth for %s","hdr":"Bearer abc123.def","t":"dapi0123456789abcdef","token": "%s","authorization":"Basic zzz"}' % (tok, tok)).encode()
        err = urllib.error.HTTPError("u", 401, "Unauthorized", {}, io.BytesIO(body))
        c = d.Databricks({"DATABRICKS_HOST": "h", "DATABRICKS_TOKEN": tok, "DATABRICKS_WAREHOUSE_ID": "w"})
        with mock.patch.object(urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as e:
                c.run("SELECT 1")
        m = str(e.exception)
        for leak in (tok, "abc123.def", "dapi0123456789abcdef", "Basic zzz"):
            self.assertNotIn(leak, m)
        self.assertIn("HTTP 401", m); self.assertIn("***", m)

    def test_redact_failed_statement_status(self):
        c = d.Databricks({"DATABRICKS_HOST": "h", "DATABRICKS_TOKEN": "TOK123456", "DATABRICKS_WAREHOUSE_ID": "w"})
        class R:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s): return b'{"status": {"state": "FAILED", "error": {"message": "x TOK123456 y"}}}'
        with mock.patch.object(urllib.request, "urlopen", return_value=R()):
            with self.assertRaises(RuntimeError) as e:
                c.run("SELECT 1")
        self.assertNotIn("TOK123456", str(e.exception))

    def test_empty_source_cli_clean_exit(self):
        import io, contextlib
        db = sqlite3.connect(self.p); db.execute("DELETE FROM test_classes"); db.commit(); db.close()
        err = io.StringIO()
        with contextlib.redirect_stderr(err), mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("network!")):
            rc = d.main(["incremental", "--store", self.p])
        self.assertEqual(rc, 2)
        self.assertIn("refusing to run", err.getvalue()); self.assertNotIn("Traceback", err.getvalue())

    def test_resync_unknown_build_warns(self):
        warns = []
        d.sync(self.store, d.DryRun(), False, out=lambda *_: None, env=ENV, resync=[1, 999, 3], err=warns.append)
        self.assertEqual(len(warns), 2)                                # 999 unknown, 3 is an excluded v5 build
        self.assertTrue(any("999" in w for w in warns) and any(" 3 " in w for w in warns))
        self.assertFalse(any(" 1 " in w for w in warns))

    def test_dry_run_summary_not_misleading(self):
        out = []
        d.sync(self.store, d.DryRun(), False, out=out.append, env=ENV)
        line = [x for x in out if x.startswith("s4sysv_results:")][0]
        self.assertNotIn("0 partial", line); self.assertNotIn("skip 0", line); self.assertIn("dry-run", line)
        out.clear(); d.sync(self.store, FakeRemote(), True, out=out.append, env=ENV)
        self.assertIn("partial/resync builds", [x for x in out if x.startswith("s4sysv_results:")][0])

    def test_chunking_200(self):
        rows = [(i, "a", "b") for i in range(450)]
        sizes = [n for n, _ in d.insert_batches("s4sysv_scenario_classes", d.CLASSES_COLS, rows, env=ENV)]
        self.assertEqual(sizes, [200, 200, 50])

    NASTY = ["it's", "a\\b", "line1\nline2", "tab\there", "cr\rlf", "back\\'quote", "\\\\'; DROP TABLE x; --", "'; DROP TABLE x; --",
             "\\n is not a newline", "\\u0041 stays literal", "uni\u00e9\u4e2d\U0001f600", "nul\x00byte", "bell\x07\x1b[0m", "\x7f",
             "", " ", "None", "NULL", "${x} $1 %s :p0 ?", "\"dq\"", "trailing\\", "\u2028\u2029",
             "nul\x0012", "\x00777", "\x0089", "\x00\x001", "\\012", "\\0", "\x01\x0212", "\n12", "\t7"]

    SYNC_VALS = [v for v in NASTY if "\x00" not in v and not v.strip().isdigit()] + [None]   # the sqlite fake cannot take NUL and coerces digit strings (NUMERIC affinity); both covered by the parser tests

    def lit_roundtrip(self, v):
        lit = d.literal(v, "STRING")
        m = LIT.fullmatch(lit)
        self.assertIsNotNone(m, lit)                       # exactly one well-formed literal, nothing escapes it
        self.assertEqual(spark_unescape(m.group(1)), v)
        self.assertNotRegex(lit[1:-1], r"(?<!\\)(?:\\\\)*'")   # no unescaped quote inside
        self.assertFalse(any(ord(c) < 0x20 for c in lit))  # no raw control chars in the statement

    def test_nasty_strings_round_trip_reference_parser(self):
        for v in self.NASTY:
            with self.subTest(v=v):
                self.lit_roundtrip(v)

    def test_fuzz_round_trip(self):
        import random
        rnd = random.Random(7); alpha = "'\\\n\t\r\x00\x1f01234567ab ;-\u00e9\u4e2d\U0001f600$:?\""
        for _ in range(3000):
            self.lit_roundtrip("".join(rnd.choice(alpha) for _ in range(rnd.randint(0, 12))))

    def test_null_vs_empty_vs_none_text(self):
        self.assertEqual(d.literal(None, "STRING"), "NULL")
        self.assertEqual(d.literal("", "STRING"), "''")
        self.assertEqual(d.literal("None", "STRING"), "'None'")
        self.assertEqual(d.literal(None, "BIGINT"), "NULL")
        self.assertEqual(d.literal(None, "TIMESTAMP"), "NULL")

    def test_bad_values_fail_loud(self):
        with self.assertRaises(TypeError): d.literal(b"x", "STRING")
        with self.assertRaises(ValueError): d.literal(1.5, "BIGINT")
        with self.assertRaises(UnicodeEncodeError): d.literal("\ud800", "STRING")

    def test_multi_is_raw_int(self):
        self.assertEqual(dict(d.RESULTS_COLS)["multi"], "BIGINT")
        self.assertEqual(d.literal(1, "BIGINT"), "1")
        self.assertEqual(d.literal(0, "BIGINT"), "0")
        r = FakeRemote(); self.go(r)
        self.assertEqual(sorted({x[0] for x in r.db.execute("SELECT multi FROM s4sysv_results")}), [0])
        self.assertNotIn("TRUE", " ".join(r.inserts()))

    def test_nasty_values_through_full_sync(self):
        db = sqlite3.connect(self.p)
        for i, v in enumerate(self.SYNC_VALS):
            db.execute("INSERT INTO results (build_id,run_idx,test_name,scenario_id,variant_key,feature_basename,candidates,multi) VALUES (2,?,?,?,?,?,?,1)",
                       (100 + i, "n%d" % i, v, v, v, v))
            db.execute("INSERT INTO test_classes VALUES (?,?,?)", ("x%d" % i, "nasty%d" % i, v))
        db.execute("UPDATE builds SET flight_script=?, config=? WHERE build_id=1", ("a\nb'\\", None)); db.commit(); db.close()
        self.store = d.read_store(self.p)
        r = FakeRemote(); self.go(r)
        for i, v in enumerate(self.SYNC_VALS):
            row = r.db.execute("SELECT test_id, variant_key, feature_basename, candidates FROM s4sysv_results WHERE run_idx=?", (100 + i,)).fetchone()
            self.assertEqual(row, (v,) * 4, (i, v, row))
            self.assertEqual(r.db.execute("SELECT scenario_class FROM s4sysv_scenario_classes WHERE scenario_name=?", ("nasty%d" % i,)).fetchone()[0], v)
        self.assertEqual(r.db.execute("SELECT flight_script, config FROM s4sysv_builds WHERE build_id=1").fetchone(), ("a\nb'\\", None))

    def test_literals(self):
        self.assertEqual(d.literal(None, "STRING"), "NULL")
        self.assertEqual(d.literal("a'b\\c", "STRING"), "'a\\'b\\\\c'")
        self.assertEqual(d.literal(1, "BOOLEAN"), "TRUE")
        self.assertEqual(d.literal("2026-01-01T00:00:00Z", "TIMESTAMP"), "TIMESTAMP'2026-01-01T00:00:00Z'")
        self.assertEqual(d.literal(7, "BIGINT"), "7")

    def test_dry_run_zero_network_and_no_token_needed(self):
        out = []
        with mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("network!")), \
             mock.patch.dict(os.environ, {}, clear=True):
            d.main(["incremental", "--store", self.p])
            d.main(["ddl"])
            s = d.sync(self.store, d.DryRun(), False, out=out.append, env=ENV)
        self.assertEqual((s["s4sysv_builds"]["rows"], s["s4sysv_results"]["rows"], s["s4sysv_scenario_classes"]["rows"]), (3, 7, 2))
        self.assertTrue(any("DRY RUN" in x for x in out))

    def test_execute_without_env_fails_loud_and_never_prints_token(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError) as c:
                d.Databricks()
        self.assertNotIn("dapi", str(c.exception))

    def test_ddl_types(self):
        self.assertIn("build_id BIGINT, ts TIMESTAMP", d.ddl("s4sysv_builds", d.BUILDS_COLS, ENV))
        self.assertIn("multi BIGINT", d.ddl("s4sysv_results", d.RESULTS_COLS, ENV))
        with self.assertRaises(ValueError):
            d.fq("x; DROP", ENV)


if __name__ == "__main__":
    unittest.main()
