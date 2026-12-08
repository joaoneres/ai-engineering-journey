import csv
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from domain.enums import SourceFormat
from domain.exceptions import FileRefusal


def read_records(path, source_format):
    if source_format == SourceFormat.CSV:
        return _read_csv(path)
    if source_format == SourceFormat.JSON:
        return _read_json(path)
    if source_format == SourceFormat.PARQUET:
        return _read_parquet(path)
    raise FileRefusal(
        "extension '{0}' is not {1}".format(source_format, SourceFormat.accepted_label())
    )


def _read_csv(path):
    try:
        with open(path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise FileRefusal("csv file has no header")
            return [dict(row) for row in reader]
    except FileRefusal:
        raise
    except (OSError, UnicodeError, csv.Error) as error:
        raise FileRefusal(str(error))


def _read_json(path):
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise FileRefusal(str(error))
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list) and all(isinstance(item, dict) for item in payload):
        return payload
    raise FileRefusal("json must be an object or a list of objects")


def _read_parquet(path):
    try:
        rows = pq.read_table(path).to_pylist()
    except (OSError, UnicodeError, pa.ArrowException) as error:
        raise FileRefusal(str(error))
    records = []
    for row in rows:
        if not isinstance(row, dict):
            raise FileRefusal("parquet row is not an object")
        records.append({key: _json_value(value) for key, value in row.items()})
    return records


def _json_value(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.isoformat()
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        return value.item()
    return value
