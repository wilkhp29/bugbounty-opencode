"""Offline regression checks using only temporary SQLite data."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import dany_health as health


class HealthTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sample.db"
        self.conn = sqlite3.connect(self.path)
        self.addCleanup(self.conn.close)
        self.conn.executescript("""
            CREATE TABLE session_v2(id,agent,parent_id,time_archived,time_updated,directory);
            INSERT INTO session_v2 VALUES ('private-id','Dany',NULL,NULL,1,'/tmp/project'),
              ('child','Dany',1,NULL,2,'/tmp/project'), ('old','Dany',NULL,3,4,'/tmp/project');
            CREATE TABLE session_message(session_id,seq,type,data);
        """)

    def sample(self, value):
        data = dict(text="private-text", tokens=dict(input=value, cache=dict(read=2, write=3)))
        self.conn.execute("INSERT INTO session_message VALUES ('private-id',?, 'assistant',?)",
                          (self.conn.total_changes, json.dumps(data)))
        self.conn.commit()

    def snapshot(self):
        return health.read(self.path, lambda db: health.profile(db, 100, True,
                                                                  directory="/tmp/project"))

    def test_context_only(self):
        self.sample(75)
        result = self.snapshot()
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["context"]["level"], "warning")
        self.assertEqual(result["context"]["remaining_tokens"], 20)

    def test_limit(self):
        self.sample(95)
        self.assertEqual(self.snapshot()["context"]["level"], "limit")

    def test_history(self):
        self.sample(105)
        self.sample(1)
        context = self.snapshot()["context"]
        self.assertEqual((context["peak"], context["over_budget"], context["latest"]), (110, 1, 6))

    def test_boolean_is_not_a_token_count(self):
        self.sample(True)
        self.assertEqual(self.snapshot()["context"]["level"], "unknown")

    def test_incomplete(self):
        self.sample(40)
        self.sample(None)
        self.assertIsNone(self.snapshot()["context"]["latest"])

    def test_malformed_history(self):
        self.conn.execute("INSERT INTO session_message VALUES ('private-id',0,'assistant','{')")
        self.sample(10)
        result = self.snapshot()
        self.assertTrue(result["available"])
        self.assertEqual(result["context"]["missing"], 1)
        self.assertEqual(result["context"]["latest"], 15)

    def test_read_only(self):
        result = health.read(self.path, lambda db: db.execute("DROP TABLE session_message"))
        self.assertEqual(result, {"available": False})

    def test_output_filter(self):
        script = Path(__file__).with_name("opencode_integrity.py")
        for raw, code in [(b"texto", 0), (b"senha=synthetic", 1),
                          ("to\u200bken: synthetic".encode(), 1), (b"\x00", 2)]:
            with self.subTest(code=code):
                run = subprocess.run([sys.executable, script, "--guard-stdin"],
                                     input=raw, capture_output=True)
                self.assertEqual(run.returncode, code)
                self.assertEqual(run.stdout, raw if not code else b"")

    def cli(self, *args):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        output = StringIO()
        with patch.object(health, "db", self.path), patch.object(
            Path, "home", return_value=self.path.parent
        ), patch.object(sys, "argv", ["health", "--budget", "100", "--directory", "/tmp/project", *args]), redirect_stdout(output):
            code = health.main()
        self.assertNotIn("private-", output.getvalue())
        return code, json.loads(output.getvalue())

    def test_context_cli_recovery(self):
        self.sample(None)
        self.assertEqual(self.cli("--context-only")[0], 2)
        self.sample(10)
        self.assertEqual(self.cli("--context-only")[0], 0)
        self.sample(99)
        self.assertEqual(self.cli("--context-only")[0], 1)
        self.sample(5)
        self.assertIn("context_budget_history", self.cli("--context-only")[1]["alerts"])

    def test_partial_failure(self):
        self.sample(105)
        code, report = self.cli()
        self.assertEqual(code, 2)
        self.assertEqual(report["opencode"]["context"]["excess_tokens"], 10)
        self.assertCountEqual(report["alerts"], ["session_metrics_unavailable",
                                                 "privacy_unavailable", "router_unavailable",
                                                 "context_budget"])

    def test_missing_session(self):
        self.conn.execute("DELETE FROM session_v2")
        self.conn.commit()
        code, report = self.cli("--context-only")
        self.assertEqual(code, 2)
        self.assertEqual(report["alerts"], ["session_unavailable"])

    def full_schema(self):
        self.sample(10)
        self.conn.executescript("""
            ALTER TABLE session_v2 ADD COLUMN idle_outcome DEFAULT 'succeeded';
            ALTER TABLE session_message ADD COLUMN id;
            UPDATE session_message SET id=1;
            CREATE TABLE session_part(message_id,session_id,type,call_id,data,ordinal);
        """)
        path = self.path.parent / ".9router/db/data.sqlite"
        path.parent.mkdir(parents=True)
        router = sqlite3.connect(path)
        self.addCleanup(router.close)
        router.executescript("""
            CREATE TABLE usageHistory(provider,model,status,timestamp,id);
            INSERT INTO usageHistory VALUES ('private-provider','private-model','ok',1,1);
        """)

    def test_fragmented_private_text_before_user(self):
        self.full_schema()
        self.conn.executescript("""
            INSERT INTO session_part VALUES
            (1,'private-id','text',NULL,'{"text":"sen"}',1),
            (1,'private-id','text',NULL,'{"text":"ha=private-value"}',2);
        """)
        code, report = self.cli()
        self.assertEqual(code, 1)
        self.assertEqual(report["alerts"], ["possible_private_data"])

    def test_mixed_transcript(self):
        self.full_schema()
        self.conn.executescript("""
            INSERT INTO session_part VALUES
            (1,'private-id','text',NULL,'{"text":"[tool result]"}',1),
            (1,'private-id','tool','private-call','{"state":{"status":"completed"}}',2);
        """)
        code, report = self.cli()
        self.assertEqual(code, 1)
        self.assertEqual(report["alerts"], ["transcript_in_text"])
