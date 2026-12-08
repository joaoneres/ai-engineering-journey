import json
from datetime import timedelta

from domain.enums import Stage
from domain.services.clock import format_utc, utc_now
from application.runtime import open_unit_of_work
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage
from infrastructure.factories import source_connector


def ingest_source(database_path, source_name, path=None, clock=None, execution_version=None):
    """Read one named origin into raw_intake. Validation stays in the queue pass."""
    connector = source_connector(source_name, path)
    records = connector.read()
    moment = (clock or utc_now)()
    started_at = format_utc(moment)
    source_file = getattr(connector, "path", connector.name)
    pending = []
    for index, record in enumerate(records):
        pending.append({
            "source_file": source_file,
            "source_format": connector.source_format,
            "raw_payload": json.dumps(record, ensure_ascii=False, sort_keys=True),
            "ingested_at": format_utc(moment + timedelta(microseconds=index)),
            "target_table": connector.target_table,
        })
    with open_unit_of_work(database_path) as unit_of_work:
        unit_of_work.raw_intake.add_pending(pending)
        finished_at = format_utc(moment)
        insert_stage(
            unit_of_work.run_log,
            Stage.INGESTION,
            SUCCEEDED,
            execution_version or started_at,
            started_at,
            finished_at,
            len(records),
            len(records),
            0,
        )
        unit_of_work.commit()
    return len(records)
