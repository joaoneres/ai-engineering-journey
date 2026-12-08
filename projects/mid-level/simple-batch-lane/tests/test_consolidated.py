import csv
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from application.use_cases.attach_file import attach_file
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.run_job import run_job
from infrastructure.databases.sqlite import ConnectionManager

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
START = datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)


class ConsolidatedTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = str(Path(self.directory.name) / "lane.sqlite")
        self.output = Path(self.directory.name) / "consolidated"

    def tearDown(self):
        self.directory.cleanup()

    def test_no_valid_rows_writes_a_zero_log_and_no_date_folder(self):
        result = build_consolidated(self.database, str(self.output), clock=lambda: START)
        self.assertEqual(result["rows_read"], 0)
        self.assertEqual(result["rows_written"], 0)
        self.assertEqual(result["rows_rejected"], 0)
        self.assertEqual(result["dates"], [])
        self.assertFalse(self.output.exists())
        self.assertEqual(self._rows("SELECT id FROM daily_operations"), [])
        log = self._rows("SELECT rows_read, rows_written, rows_rejected FROM run_log")
        self.assertEqual(log, [{"rows_read": 0, "rows_written": 0, "rows_rejected": 0}])

    def test_detail_keeps_every_valid_row_and_uses_the_collection_date(self):
        self._load_fixture()
        result = build_consolidated(self.database, str(self.output), clock=lambda: START)
        self.assertEqual(result["rows_read"], 6)
        self.assertEqual(result["rows_written"], 4)
        self.assertEqual(result["dates"], ["2026-12-01"])
        detail = self._csv(self.output / "2026-12-01" / "daily_operations.csv")
        self.assertEqual(
            [row["record_type"] + " " + row["code"] for row in detail],
            ["collection COL-1", "collection COL-2", "delivery DEL-1", "occurrence OCC-1"],
        )
        delivery = detail[2]
        self.assertEqual(delivery["unit_code"], "Manaus Hub")
        self.assertEqual(delivery["region"], "North")
        self.assertEqual(detail[0]["unit_code"], "")
        self.assertEqual(delivery["client_code"], "CL-1")
        self.assertEqual(delivery["client_name"], "North Market")
        self.assertEqual(delivery["collection_code"], "COL-1")
        self.assertEqual(delivery["status"], "delivered")
        self.assertEqual(delivery["operation_date"], "2026-12-01")
        self.assertEqual(delivery["execution_version"], result["execution_version"])
        totals = self._csv(self.output / "2026-12-01" / "daily_totals.csv")
        self.assertEqual(len(totals), 1)
        self.assertEqual(totals[0]["collections"], "2")
        self.assertEqual(totals[0]["late_deliveries"], "1")
        self.assertEqual(totals[0]["completed_deliveries"], "1")
        self.assertEqual(totals[0]["occurrences"], "1")
        status = self._csv(self.output / "2026-12-01" / "daily_status.csv")
        self.assertEqual(
            [(row["record_type"], row["status"], row["total"]) for row in status],
            [
                ("collection", "collected", "1"),
                ("collection", "pending", "1"),
                ("delivery", "delivered", "1"),
                ("occurrence", "open", "1"),
            ],
        )
        self.assertTrue(all(row["region"] == "North" and row["client_code"] == "CL-1" for row in status))
        performance = self._csv(self.output / "2026-12-01" / "daily_performance.csv")
        self.assertEqual(len(performance), 1)
        self.assertEqual(performance[0]["deliveries"], "1")
        self.assertEqual(performance[0]["late_rate"], "1.0000")
        self.assertEqual(performance[0]["completion_rate"], "1.0000")
        stored = self._rows(
            "SELECT record_type, code, unit_code, execution_version FROM daily_operations ORDER BY id"
        )
        self.assertEqual(
            [(row["record_type"], row["code"], row["unit_code"]) for row in stored],
            [
                ("collection", "COL-1", ""),
                ("collection", "COL-2", ""),
                ("delivery", "DEL-1", "Manaus Hub"),
                ("occurrence", "OCC-1", ""),
            ],
        )
        self.assertTrue(all(row["execution_version"] == result["execution_version"] for row in stored))

    def test_running_again_replaces_the_date_files(self):
        self._load_fixture()
        build_consolidated(self.database, str(self.output), clock=lambda: START)
        later = build_consolidated(
            self.database,
            str(self.output),
            clock=lambda: START + timedelta(minutes=5),
        )
        detail = self._csv(self.output / "2026-12-01" / "daily_operations.csv")
        status = self._csv(self.output / "2026-12-01" / "daily_status.csv")
        performance = self._csv(self.output / "2026-12-01" / "daily_performance.csv")
        self.assertTrue(all(row["execution_version"] == later["execution_version"] for row in detail))
        self.assertTrue(all(row["execution_version"] == later["execution_version"] for row in status))
        self.assertTrue(all(row["execution_version"] == later["execution_version"] for row in performance))
        self._rows_write(
            "INSERT INTO daily_operations (record_type, code, collection_code, client_code, client_name, unit_code, region, status, operation_date, execution_version) VALUES ('collection', 'OLD', 'OLD', 'CL-9', 'Old', '', 'South', 'pending', '2026-11-01', 'kept')"
        )
        kept = build_consolidated(
            self.database,
            str(self.output),
            clock=lambda: START + timedelta(minutes=10),
        )
        stored = self._rows(
            "SELECT operation_date, execution_version FROM daily_operations ORDER BY operation_date, id"
        )
        november = [row for row in stored if row["operation_date"] == "2026-11-01"]
        december = [row for row in stored if row["operation_date"] == "2026-12-01"]
        self.assertEqual(november, [{"operation_date": "2026-11-01", "execution_version": "kept"}])
        self.assertEqual(len(december), 4)
        self.assertTrue(all(row["execution_version"] == kept["execution_version"] for row in december))
        self.assertEqual(kept["rows_written"], 4)

    def test_sample_files_file_a_delivery_under_the_collection_date(self):
        for name, table in (
            ("clients.csv", "clients"),
            ("units.csv", "units"),
            ("collections.csv", "collections"),
            ("deliveries.parquet", "deliveries"),
            ("occurrences.json", "occurrences"),
        ):
            attach_file(self.database, str(RAW / name), table, clock=lambda: START)
        run_job(self.database, clock=lambda: START)
        result = build_consolidated(self.database, str(self.output), clock=lambda: START)
        self.assertEqual(result["rows_read"], 35)
        self.assertEqual(result["rows_written"], 22)
        with (RAW / "collections.csv").open(newline="") as handle:
            collections = list(csv.DictReader(handle))
        collection = next(row for row in collections if row["collection_code"] == "COL-2401")
        detail = self._csv(self.output / collection["operation_date"] / "daily_operations.csv")
        delivery = next(row for row in detail if row["code"] == "DEL-9001")
        self.assertEqual(delivery["unit_code"], "Manaus Hub")
        self.assertEqual(delivery["operation_date"], collection["operation_date"])
        self.assertEqual(len(self._rows("SELECT id FROM daily_operations")), 22)
        self.assertNotEqual(collection["operation_date"], "2026-12-02")
        self.assertEqual(delivery["region"], collection["region"])

    def test_a_group_without_deliveries_leaves_the_rates_empty(self):
        folder = Path(self.directory.name)
        (folder / "clients.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
        )
        (folder / "collections.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        )
        attach_file(self.database, str(folder / "clients.csv"), "clients", clock=lambda: START)
        attach_file(self.database, str(folder / "collections.csv"), "collections", clock=lambda: START)
        run_job(self.database, clock=lambda: START)
        build_consolidated(self.database, str(self.output), clock=lambda: START)
        performance = self._csv(self.output / "2026-12-01" / "daily_performance.csv")
        self.assertEqual(performance[0]["deliveries"], "0")
        self.assertEqual(performance[0]["late_rate"], "")
        self.assertEqual(performance[0]["completion_rate"], "")

    def _load_fixture(self):
        folder = Path(self.directory.name)
        (folder / "units.csv").write_text(
            "unit_code,region\n"
            "Manaus Hub,North\n"
        )
        (folder / "clients.csv").write_text(
            "client_code,name,segment,city,state,region,active\n"
            "CL-1,North Market,retail,Manaus,AM,North,true\n"
        )
        (folder / "collections.csv").write_text(
            "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
            "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
            "COL-2,CL-1,North,Marina Costa,pending,2026-12-01,,2026-12-01\n"
        )
        (folder / "deliveries.csv").write_text(
            "delivery_id,collection_code,client_code,region,unit,channel,delivered_at,original_deadline,final_status,late,success\n"
            "DEL-1,COL-1,CL-1,South,Manaus Hub,road,2026-12-02,2026-12-01,delivered,true,true\n"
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
        for name, table in (
            ("clients.csv", "clients"),
            ("units.csv", "units"),
            ("collections.csv", "collections"),
            ("deliveries.csv", "deliveries"),
            ("occurrences.json", "occurrences"),
        ):
            attach_file(self.database, str(folder / name), table, clock=lambda: START)
        run_job(self.database, clock=lambda: START)

    def _csv(self, path):
        with path.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))

    def _rows(self, statement):
        manager = ConnectionManager(self.database)
        try:
            return manager.query(statement)
        finally:
            manager.close()

    def _rows_write(self, statement):
        manager = ConnectionManager(self.database)
        try:
            manager.execute(statement)
            manager.commit()
        finally:
            manager.close()


if __name__ == "__main__":
    unittest.main()
