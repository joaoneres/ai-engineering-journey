import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from application.use_cases.attach_file import attach_file
from application.use_cases.run_pipeline import run_pipeline
from infrastructure.databases.sqlite import ConnectionManager

START = datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc)


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = str(Path(self.directory.name) / "lane.sqlite")
        self.output = str(Path(self.directory.name) / "consolidated")

    def tearDown(self):
        self.directory.cleanup()

    def test_pipeline_runs_the_queue_pass_and_then_consolidates(self):
        folder = Path(self.directory.name)
        source = folder / "clients.csv"
        source.write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
            "CL-2,South Market,retail,Recife,PE,South,maybe\n"
        )
        attach_file(self.database, str(source), "clients", clock=lambda: START)
        result = run_pipeline(self.database, self.output, clock=lambda: START)
        self.assertFalse(result["stopped"])
        self.assertEqual([stage["stage"] for stage in result["stages"]], ["queue_pass", "consolidated"])
        self.assertEqual(result["stages"][0]["rows_written"], 1)
        self.assertEqual(result["stages"][0]["rows_rejected"], 1)
        self.assertEqual(result["stages"][1]["rows_read"], 1)
        self.assertEqual(result["stages"][1]["rows_written"], 0)
        logs = self._rows(
            "SELECT stage, status, execution_version, rows_rejected, duration_ms FROM run_log ORDER BY id"
        )
        self.assertEqual([row["stage"] for row in logs], ["queue_pass", "consolidated"])
        self.assertTrue(all(row["status"] == "succeeded" for row in logs))
        self.assertTrue(all(row["execution_version"] == result["execution_version"] for row in logs))
        self.assertTrue(all(row["duration_ms"] >= 0 for row in logs))
        rejected = self._rows("SELECT status, rejection_reason FROM raw_intake WHERE status = 'rejected'")
        self.assertEqual(len(rejected), 1)
        self.assertFalse(Path(self.output).exists())

    def test_a_failed_queue_pass_does_not_consolidate(self):
        calls = []

        def fail_queue(*args, **kwargs):
            raise RuntimeError("disk full")

        def consolidate(*args, **kwargs):
            calls.append("consolidated")

        result = run_pipeline(
            self.database,
            self.output,
            clock=lambda: START,
            queue_pass=fail_queue,
            consolidate=consolidate,
        )
        self.assertTrue(result["stopped"])
        self.assertEqual(calls, [])
        self.assertEqual(len(result["stages"]), 1)
        self.assertEqual(result["stages"][0]["status"], "failed")
        self.assertEqual(result["stages"][0]["detail"], "disk full")
        log = self._rows("SELECT stage, status, detail FROM run_log")
        self.assertEqual(log, [{
            "stage": "queue_pass",
            "status": "failed",
            "detail": "disk full",
        }])

    def _rows(self, statement):
        manager = ConnectionManager(self.database)
        try:
            return manager.query(statement)
        finally:
            manager.close()


if __name__ == "__main__":
    unittest.main()
