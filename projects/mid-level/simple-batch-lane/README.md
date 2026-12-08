# simple-batch-lane

FilaFácil Logística, batch pipeline. Local Python project that turns daily pickup files into SQLite tables and a consolidated day.

From the project root:

```bash
cd projects/mid-level/simple-batch-lane
python3 -m pip install -r requirements.txt
PYTHONPATH=source python3 source/main.py
```

The database file is `data/sqlite/lane.sqlite`.

Attach the sample files in queue order. The person chooses the destination table:

1. `data/raw/clients.csv` as clients
2. `data/raw/units.csv` as units
3. `data/raw/collections.csv` as collections
4. `data/raw/deliveries.parquet` as deliveries
5. `data/raw/occurrences.json` as occurrences

Then run the pipeline. One pass reads the queue and, when that pass finishes, writes the consolidated output. The one-minute clock stays outside this process. The menu command is one pass, not a scheduler.

The date folders are `data/consolidated/YYYY-MM-DD/`. Each folder has `daily_operations.csv`, `daily_totals.csv`, `daily_status.csv`, and `daily_performance.csv`. The same detail lines land in the `daily_operations` table inside `data/sqlite/lane.sqlite`.

Sync runs in the calling process until the pass finishes. It reads every pending queue row, including rows still inside their wait. A rejected row stays rejected. The menu also runs one eligible pass on its own and lists or opens clients, units, collections, deliveries, occurrences, intake rows, daily operations, and the run log. A rejected row stays rejected. Attaching a file only stores rows.

Run the tests from the project root:

```bash
PYTHONPATH=source python3 -m unittest discover -s tests
```
