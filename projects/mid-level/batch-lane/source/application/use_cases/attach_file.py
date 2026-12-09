import json
from datetime import timedelta
from pathlib import Path

from domain.services.catalog import DESTINATIONS
from domain.services.catalog import destinations_label
from domain.services.clock import format_utc, utc_now
from domain.services.source_delta import changed_records
from domain.enums import SourceFormat
from domain.enums import Stage
from domain.exceptions import FileRefusal
from infrastructure.files.read_records import read_records
from application.runtime import open_unit_of_work
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage


def attach_file(database_path, file_path, target_table, clock=None, execution_version=None):
    if target_table not in DESTINATIONS:
        raise FileRefusal(
            "target table must be {0}".format(destinations_label())
        )
    path = Path(file_path)
    source_format = SourceFormat.from_suffix(path.suffix)
    if source_format is None:
        suffix = path.suffix.lower().lstrip(".") or "(none)"
        raise FileRefusal(
            "extension '{0}' is not {1}".format(suffix, SourceFormat.accepted_label())
        )
    if not path.is_file():
        raise FileRefusal("file not found: {0}".format(file_path))

    loaded = read_records(str(path), source_format)
    moment = (clock or utc_now)()
    started_at = format_utc(moment)
    with open_unit_of_work(database_path) as unit_of_work:
        known = unit_of_work.raw_intake.list_payloads(target_table, source_file=str(file_path))
        records = changed_records(loaded, target_table, known)
        pending = []
        for index, record in enumerate(records):
            pending.append({
                "source_file": str(file_path),
                "source_name": "",
                "source_format": source_format.value,
                "raw_payload": json.dumps(record, ensure_ascii=False, sort_keys=True),
                "ingested_at": format_utc(moment + timedelta(microseconds=index)),
                "target_table": target_table,
            })
        unit_of_work.raw_intake.add_pending(pending)
        finished_at = format_utc(moment)
        insert_stage(
            unit_of_work.run_log,
            Stage.INGESTION,
            SUCCEEDED,
            execution_version or started_at,
            started_at,
            finished_at,
            len(loaded),
            len(pending),
            0,
        )
        unit_of_work.commit()
    return len(pending)
