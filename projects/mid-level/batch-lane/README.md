# batch-lane

FilaFácil Logística, intermediate batch pipeline. Local Python project that starts from the simple-batch-lane code and records five stages: ingestion, validation, transformation, load, and audit.

From the project root:

```bash
cd projects/mid-level/batch-lane
python3 -m pip install -r requirements.txt
PYTHONPATH=source python3 source/main.py
```

The database file is `data/sqlite/lane.sqlite`.

Attach a file, or ingest one of the four named origins. The factory picks the connector. The destination table is fixed per origin:

1. `clients_db` reads `data/sources/sqlite/clients.sqlite` into clients and tickets
2. `collections_api` reads `data/sources/api/collections-api.json` into collections
3. `deliveries_file` reads `data/sources/raw/deliveries.parquet` into deliveries and `routes.csv` beside it
4. `drivers_json` reads `data/sources/json/drivers.json` into drivers and occurrences

Units still come from **Attach file** (`data/sources/raw/units.csv`). Attach also stays as the path that lets the person pick the table. **Ingest all sources** reads at most four origins at the same time. Further origins wait. Writes to `lane.sqlite` stay one at a time. Docker Compose runs two RQ workers on the `lane` queue. There is no cloud cluster.

Ingestion stores pending rows in `raw_intake` and writes one `ingestion` row in `run_log`. The first load of a named origin is the full batch. The next load of the same origin enqueues a row when its payload changed, including an explicit `change` of insert, update, or delete. Unchanged payloads stay out. Each origin stores its own checkpoint: last point, interval, batch, status, and quantity.

Then run the pipeline. One pass validates, transforms, and loads eligible queue rows. Two rows with the same business code keep the newer item timestamp, or the later `ingested_at` when the timestamps match. The loser is `deduplicated`, not rejected. An older change does not replace a newer stored row. A `delete` change marks `deleted` and keeps the row. Consolidation skips deleted facts. A collection, delivery, or occurrence whose operation date is already in `daily_operations` still loads and is marked `late_arrival`. Consolidation is the second load: it writes the daily output and drops a date that no longer has a live fact. Audit closes the execution, even when a stage fails. The one-minute clock stays outside this process. The menu command is one pass, not a scheduler.

The date folders are `data/consolidated/YYYY-MM-DD/`. Each folder has `daily_operations.csv`, `daily_totals.csv`, `daily_status.csv`, and `daily_performance.csv`. The same detail lines land in the `daily_operations` table inside `data/sqlite/lane.sqlite`. The processed layer is `data/processed/`, partitioned as `date=/region=/status=/domain=` Parquet files.

The run log is the audit report. Each stage stores duration, status, rows read, written, inserted, updated, rejected, deduplicated, and delayed. Open it from the menu as **Run log**. The same fields go to stderr as one JSON line per stage, including a failed stage. Updated counts a stored row replaced by a newer copy of the same code. Deduplicated counts the copy that lost. Delayed counts rows that waited for a parent. A stage that raises is retried up to three times. A failed stage, or a stage that rejects or delays more than half of what it read, also writes a JSON alert line to stderr.

Sync runs in the calling process until the pass finishes. It reads every pending queue row, including rows still inside their wait. A rejected row stays rejected. The menu also runs one eligible pass on its own and lists or opens clients, units, drivers, collections, tickets, deliveries, routes, occurrences, intake rows, daily operations, and the run log. **Reprocess** repeats one date or one named origin. Unchanged payloads stay out. Other dates keep their execution version. **List lineage** and **Get lineage** show origin, stages, destination, and execution for each business key. **List change audit** and **Get change audit** show the field history of an update or delete: previous value, new value, origin, and execution.

The flow is in `ingestion.md`. The delivery index is `index.html`.

Run the tests from the project root:

```bash
PYTHONPATH=source python3 -m pytest -q
```
