# simple-batch-lane

FilaFácil Logística, batch pipeline. Local Python project that turns daily pickup files into SQLite tables.

Run the menu from the project root with `PYTHONPATH=source`. The database file is `data/sqlite/lane.sqlite`.

```bash
cd projects/mid-level/simple-batch-lane
PYTHONPATH=source python3 source/main.py
```

The menu runs the pipeline in order: one queue pass, then the consolidated files. It also attaches a file, runs one pass on its own, and lists or opens clients, units, collections, deliveries, occurrences, intake rows, and the run log. A rejected row stays rejected. Attaching a file only stores rows.
