# Ingestion flow

Planned path from `data/raw/` into SQLite. Readers live under `source/`. The loader calls `source/infrastructure/databases/sqlite.py`. The first pass inserts rows and leaves missing child references null. Inserting a file does not start processing. Every 1 minute a job places pending raw-intake rows on a queue, newest first, and the queue feeds validation. A failed row waits out a retry delay before it can be queued again: 5 minutes multiplied by the failure attempt number.

```mermaid
flowchart TD
    collectionsCsv["collections.csv"]
    clientsCsv["clients.csv"]
    occurrencesJson["occurrences.json"]
    deliveriesCsv["deliveries.csv"]
    deliveriesParquet["deliveries.parquet"]

    reader["Read: parse CSV, JSON, and Parquet into one record shape"]
    pending["raw_intake: row waits as pending"]
    validate["Validate: required fields, types, and referential integrity"]
    load["Load phase 1: sqlite.py inserts rows; missing child references stay null"]
    clients["clients"]
    collections["collections"]
    deliveries["deliveries"]
    occurrences["occurrences"]
    schedule["Every 1 minute: process the queue, newest rows first"]
    queue["Queue: age priority, newly inserted rows first"]
    backoff["Backoff: 5 minutes times the attempt number"]
    rejected["rejected: row and the failure reason"]
    log["Log: counts of processed, failed, and skipped records"]

    collectionsCsv --> reader
    clientsCsv --> reader
    occurrencesJson --> reader
    deliveriesCsv --> reader
    deliveriesParquet --> reader
    reader --> pending
    pending -.-> schedule
    schedule --> queue
    queue --> validate
    validate --> load
    validate --> rejected
    rejected --> backoff
    backoff -.-> pending
    load --> clients
    clients --> collections
    collections --> deliveries
    deliveries --> occurrences
    occurrences --> log
    rejected --> log
```

Raw files are `data/raw/collections.csv`, `data/raw/clients.csv`, `data/raw/occurrences.json`, `data/raw/deliveries.csv`, and `data/raw/deliveries.parquet`. Deliveries arrive as both CSV and Parquet. Validation checks that a collection's `client_code` exists on a client, then the same kind of check for deliveries and occurrences. A row that fails goes to `rejected` with the reason, and the batch continues. Pending rows are processed only on the 1-minute schedule, through the queue, newest first. There is no trigger when a file is inserted. A failed row is not retried at once. The wait is 5 minutes times the attempt number: 5, then 10, and the tenth failure waits 50 minutes. Then the one-minute job may queue it again. The log counts processed, failed, and skipped records.
