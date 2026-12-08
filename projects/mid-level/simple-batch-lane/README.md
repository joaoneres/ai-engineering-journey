# simple-batch-lane

FilaFácil Logística, batch pipeline. Local Python project that turns daily pickup files into SQLite tables.

Run the menu from the project root with `PYTHONPATH=source`. The database file is `data/sqlite/lane.sqlite`.

```bash
cd projects/mid-level/simple-batch-lane
PYTHONPATH=source python3 source/main.py
```

The menu attaches a file, runs one pass, and lists or opens clients, collections, deliveries, occurrences, intake rows, and the run log. Attaching a file only stores rows. Running one pass validates and loads. Run it again for rows that are still waiting on a parent.
