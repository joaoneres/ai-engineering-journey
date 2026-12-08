import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from application.use_cases.attach_file import attach_file
from application.use_cases.run_job import run_job
from application.use_cases.run_job import run_sync
from domain.exceptions import FileRefusal
from infrastructure.databases.sqlite import ConnectionManager

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
START = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)


class CycleTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = str(Path(self.directory.name) / "lane.sqlite")

    def tearDown(self):
        self.directory.cleanup()

    def test_sample_files_load_in_one_pass(self):
        attach_file(self.database, str(RAW / "occurrences.json"), "occurrences", clock=lambda: START)
        attach_file(self.database, str(RAW / "deliveries.parquet"), "deliveries", clock=lambda: START)
        attach_file(self.database, str(RAW / "collections.csv"), "collections", clock=lambda: START)
        attach_file(self.database, str(RAW / "clients.csv"), "clients", clock=lambda: START)
        attach_file(self.database, str(RAW / "units.csv"), "units", clock=lambda: START)
        result = run_job(self.database, clock=lambda: START + timedelta(minutes=1))
        self.assertEqual(result["rows_read"], result["rows_written"] + result["rows_rejected"])
        self.assertEqual(result["execution_version"], result["started_at"])
        self.assertEqual(result["rows_rejected"], 0)
        counts = self._counts()
        self.assertEqual(counts["clients"], 8)
        self.assertEqual(counts["units"], 5)
        self.assertEqual(counts["collections"], 10)
        self.assertEqual(counts["deliveries"], 6)
        self.assertEqual(counts["occurrences"], 6)
        client = self._rows("SELECT active FROM clients WHERE client_code = 'CL-1001'")[0]
        self.assertEqual(client["active"], 1)
        delivery = self._rows("SELECT late, success, unit_id FROM deliveries WHERE delivery_id = 'DEL-9001'")[0]
        self.assertIsNotNone(delivery["unit_id"])
        self.assertEqual(delivery["late"], 0)
        self.assertEqual(delivery["success"], 1)
        intake = self._rows("SELECT status, rejection_reason, next_eligible_at FROM raw_intake")
        self.assertTrue(all(row["status"] == "valid" for row in intake))
        self.assertTrue(all(row["rejection_reason"] is None for row in intake))
        self.assertTrue(all(row["next_eligible_at"] is None for row in intake))
        log = self._rows("SELECT * FROM run_log")
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["rows_read"], result["rows_read"])

    def test_missing_parent_waits_and_then_loads(self):
        attach_file(self.database, str(RAW / "collections.csv"), "collections", clock=lambda: START)
        first = run_job(self.database, clock=lambda: START)
        self.assertEqual(first["rows_read"], 10)
        self.assertEqual(first["rows_written"], 0)
        self.assertEqual(first["rows_rejected"], 0)
        waiting = self._rows("SELECT attempt_count, next_eligible_at, rejection_reason, status FROM raw_intake")
        self.assertTrue(all(row["status"] == "pending" for row in waiting))
        self.assertTrue(all(row["attempt_count"] == 1 for row in waiting))
        self.assertTrue(all(row["rejection_reason"].startswith("parent not found:") for row in waiting))
        second = run_job(self.database, clock=lambda: START + timedelta(minutes=4))
        self.assertEqual(second["rows_read"], 0)
        attach_file(self.database, str(RAW / "clients.csv"), "clients", clock=lambda: START)
        third = run_job(self.database, clock=lambda: START + timedelta(minutes=5))
        self.assertEqual(third["rows_written"], 18)
        self.assertEqual(self._counts()["collections"], 10)
        loaded = self._rows("SELECT rejection_reason, status FROM raw_intake WHERE target_table = 'collections'")
        self.assertTrue(all(row["status"] == "valid" and row["rejection_reason"] is None for row in loaded))

    def test_a_new_parent_pulls_waiting_children_to_the_front(self):
        folder = Path(self.directory.name)
        (folder / "clients-ready.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-2,South Market,retail,Porto Alegre,RS,South,true\n"
        )
        (folder / "clients-late.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
        )
        (folder / "waiting.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-WAIT,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
            "COL-OTHER,CL-9,South,Marina Costa,pending,2026-12-01,,2026-12-01\n"
        )
        (folder / "ready.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-READY,CL-2,South,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        )
        attach_file(self.database, str(folder / "clients-ready.csv"), "clients", clock=lambda: START)
        run_job(self.database, clock=lambda: START)
        attach_file(self.database, str(folder / "waiting.csv"), "collections", clock=lambda: START)
        run_job(self.database, clock=lambda: START + timedelta(seconds=1))
        attach_file(self.database, str(folder / "ready.csv"), "collections", clock=lambda: START + timedelta(seconds=2))
        attach_file(self.database, str(folder / "clients-late.csv"), "clients", clock=lambda: START + timedelta(seconds=3))
        result = run_job(self.database, clock=lambda: START + timedelta(minutes=1))
        self.assertEqual(result["rows_written"], 3)
        self.assertEqual(result["rows_rejected"], 0)
        order = self._rows("SELECT collection_code FROM collections ORDER BY id")
        self.assertEqual([row["collection_code"] for row in order], ["COL-WAIT", "COL-READY"])
        other = self._rows("SELECT status, next_eligible_at FROM raw_intake WHERE raw_payload LIKE '%COL-OTHER%'")[0]
        self.assertEqual(other["status"], "pending")
        self.assertIsNotNone(other["next_eligible_at"])

    def test_duplicate_and_bad_value_are_rejected_without_retry(self):
        folder = Path(self.directory.name)
        bad = folder / "bad.csv"
        bad.write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,maybe\n"
            "CL-2,,retail,Recife,PE,Northeast,true\n"
        )
        attach_file(self.database, str(bad), "clients", clock=lambda: START)
        result = run_job(self.database, clock=lambda: START)
        self.assertEqual(result["rows_written"], 0)
        self.assertEqual(result["rows_rejected"], 2)
        reasons = self._rows("SELECT rejection_reason, attempt_count FROM raw_intake ORDER BY id")
        self.assertEqual(reasons[0]["rejection_reason"], "invalid type: active")
        self.assertEqual(reasons[1]["rejection_reason"], "missing field: name")
        self.assertTrue(all(row["attempt_count"] == 0 for row in reasons))
        good = folder / "good.csv"
        good.write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
        )
        attach_file(self.database, str(good), "clients", clock=lambda: START + timedelta(seconds=1))
        again = run_job(self.database, clock=lambda: START + timedelta(seconds=2))
        self.assertEqual(again["rows_written"], 1)
        attach_file(self.database, str(good), "clients", clock=lambda: START + timedelta(seconds=3))
        duplicate = run_job(self.database, clock=lambda: START + timedelta(seconds=4))
        self.assertEqual(duplicate["rows_written"], 0)
        self.assertEqual(duplicate["rows_rejected"], 1)
        self.assertEqual(self._counts()["clients"], 1)

    def test_missing_unit_stays_pending(self):
        folder = Path(self.directory.name)
        (folder / "clients.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
        )
        (folder / "collections.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        )
        (folder / "deliveries.csv").write_text(
            "delivery_id,collection_code,client_code,region,unit,channel,delivered_at,original_deadline,final_status,late,success\n"
            "DEL-1,COL-1,CL-1,North,Unknown Hub,road,2026-12-01,2026-12-01,delivered,false,true\n"
        )
        attach_file(self.database, str(folder / "clients.csv"), "clients", clock=lambda: START)
        attach_file(self.database, str(folder / "collections.csv"), "collections", clock=lambda: START)
        attach_file(self.database, str(folder / "deliveries.csv"), "deliveries", clock=lambda: START)
        result = run_job(self.database, clock=lambda: START)
        self.assertEqual(result["rows_written"], 2)
        self.assertEqual(result["rows_rejected"], 0)
        waiting = self._rows("SELECT status, attempt_count, rejection_reason FROM raw_intake WHERE target_table = 'deliveries'")[0]
        self.assertEqual(waiting["status"], "pending")
        self.assertEqual(waiting["attempt_count"], 1)
        self.assertEqual(waiting["rejection_reason"], "parent not found: unit Unknown Hub")
        self.assertEqual(self._counts()["deliveries"], 0)

    def test_value_outside_an_enum_is_rejected(self):
        folder = Path(self.directory.name)
        bad = folder / "collections.csv"
        bad.write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-1,CL-1,Norte,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        )
        attach_file(self.database, str(bad), "collections", clock=lambda: START)
        result = run_job(self.database, clock=lambda: START)
        self.assertEqual(result["rows_written"], 0)
        self.assertEqual(result["rows_rejected"], 1)
        row = self._rows("SELECT rejection_reason, attempt_count, status FROM raw_intake")[0]
        self.assertEqual(row["status"], "rejected")
        self.assertEqual(row["rejection_reason"], "invalid type: region")
        self.assertEqual(row["attempt_count"], 0)
        self.assertEqual(self._counts()["collections"], 0)

    def test_occurrence_without_delivery_can_be_valid(self):
        folder = Path(self.directory.name)
        (folder / "clients.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,false\n"
        )
        (folder / "collections.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        )
        (folder / "occurrences.json").write_text(json.dumps([
            {
                "occurrence_id": "OCC-1",
                "collection_code": "COL-1",
                "type": "delay",
                "description": "Held at the gate.",
                "timestamp": "2026-12-03T14:10:00",
                "owner": "Bruno Alves",
                "severity": "high",
                "resolution_status": "open",
            }
        ]))
        attach_file(self.database, str(folder / "clients.csv"), "clients", clock=lambda: START)
        attach_file(self.database, str(folder / "collections.csv"), "collections", clock=lambda: START)
        attach_file(self.database, str(folder / "occurrences.json"), "occurrences", clock=lambda: START)
        result = run_job(self.database, clock=lambda: START)
        self.assertEqual(result["rows_rejected"], 0)
        self.assertEqual(result["rows_written"], 3)
        row = self._rows("SELECT delivery_id FROM occurrences")[0]
        self.assertIsNone(row["delivery_id"])

    def test_bad_extension_inserts_nothing(self):
        folder = Path(self.directory.name)
        refused = folder / "notes.txt"
        refused.write_text("hello")
        with self.assertRaises(FileRefusal):
            attach_file(self.database, str(refused), "clients")
        self.assertFalse(Path(self.database).exists())

    def test_sync_runs_every_pending_row_before_its_wait_elapses(self):
        folder = Path(self.directory.name)
        (folder / "collections.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        )
        (folder / "clients.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
        )
        attach_file(self.database, str(folder / "collections.csv"), "collections", clock=lambda: START)
        run_job(self.database, clock=lambda: START)
        waiting = run_job(self.database, clock=lambda: START + timedelta(minutes=1))
        self.assertEqual(waiting["rows_read"], 0)
        attach_file(self.database, str(folder / "clients.csv"), "clients", clock=lambda: START)
        result = run_sync(self.database, clock=lambda: START + timedelta(minutes=1))
        self.assertEqual(result["rows_read"], 2)
        self.assertEqual(result["rows_written"], 2)
        self.assertEqual(result["rows_rejected"], 0)
        log = self._rows("SELECT stage FROM run_log ORDER BY id DESC")[0]
        self.assertEqual(log["stage"], "sync")
        self.assertEqual(self._counts()["collections"], 1)

    def test_empty_queue_still_writes_a_log(self):
        result = run_job(self.database, clock=lambda: START)
        self.assertEqual(result["rows_read"], 0)
        self.assertEqual(result["rows_written"], 0)
        self.assertEqual(result["rows_rejected"], 0)
        self.assertEqual(len(self._rows("SELECT id FROM run_log")), 1)

    def _counts(self):
        return {
            name: self._rows("SELECT COUNT(*) AS count FROM {0}".format(name))[0]["count"]
            for name in ("clients", "units", "collections", "deliveries", "occurrences")
        }

    def _rows(self, statement):
        manager = ConnectionManager(self.database)
        try:
            return manager.query(statement)
        finally:
            manager.close()


if __name__ == "__main__":
    unittest.main()
