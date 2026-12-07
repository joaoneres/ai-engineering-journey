# simple-batch-lane

FilaFácil Logística, batch pipeline. Local Python project that will turn daily pickup files into one consolidated model.

The first source is a CSV of collections, expected at `data/raw/collections.csv`. No pipeline step is implemented yet.

Run commands from the project root with `PYTHONPATH=source`.

```bash
cd projects/mid-level/simple-batch-lane
PYTHONPATH=source python3 source/main.py
```
