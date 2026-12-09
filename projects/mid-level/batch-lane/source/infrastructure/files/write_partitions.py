"""Write the processed layer as Hive-style Parquet partitions."""

import shutil
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

_PART_FILE = "part.parquet"


def processed_directory(output_directory):
    """Processed Parquet lives beside the consolidated CSV folder."""
    return Path(output_directory).resolve().parent / "processed"


def write_partitioned_parquet(output_directory, detail, columns, drop_dates=None):
    """Replace the date partitions covered by this load and remove empty dates."""
    root = processed_directory(output_directory)
    dates = {row["operation_date"] for row in detail}
    dates.update(drop_dates or ())
    for day in dates:
        folder = root / "date={0}".format(_part(day))
        if folder.exists():
            shutil.rmtree(folder)
    if not detail:
        return
    groups = {}
    for row in detail:
        key = (
            row["operation_date"],
            row["region"],
            row["status"],
            row["record_type"],
        )
        groups.setdefault(key, []).append({column: row[column] for column in columns})
    for key, rows in groups.items():
        day, region, status, domain = key
        folder = (
            root
            / "date={0}".format(_part(day))
            / "region={0}".format(_part(region))
            / "status={0}".format(_part(status))
            / "domain={0}".format(_part(domain))
        )
        folder.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows), str(folder / _PART_FILE))


def _part(value):
    text = "" if value is None else str(value).strip()
    if not text:
        return "_"
    return text.replace("/", "_").replace("\\", "_")
