# Ingestion flow

The execution has five stages. Attach is ingestion. The queue pass is validation, transformation, and load. Consolidation is a second load. Audit writes the report and does not change business data.

`attach` reads one file into `raw_intake` and stops. The person passes the destination table. The extension sets `source_format`. `ingest source` reads a named origin through the factory: collections API, clients database, deliveries file, or drivers JSON. One origin may fill more than one table: the database yields clients and tickets, the deliveries folder yields deliveries and routes, the drivers JSON yields drivers and occurrences. The first load of that origin is batch. A later load is incremental and enqueues a row when the payload for that business code changed, including `change` insert, update, or delete. Unchanged payloads stay out. A second origin may still enqueue the same business code. Each origin writes its own row in `source_checkpoint` with last point, interval, batch, status, and quantity. Both paths stop at `raw_intake`. `ingest all sources` reads up to four origins at once and writes them one at a time. Extra origins wait. Two RQ workers drain the lane queue. The queue pass and consolidation stay serial. `run` is one queue pass over eligible pending rows. The one-minute clock stays outside this process. `reprocess` repeats one `operation_date` or one named origin. A date rewrite leaves the other days. An origin load skips unchanged payloads, applies CDC, and consolidates only the dates that load touched. `lineage` stores origin, stages, destination, and `execution_version` for each business key. `change_audit` appends one row per field that moved on an update or delete, with the previous value, the new value, origin, and `execution_version`. An insert does not write history.

```mermaid
flowchart TD
    attach["ingestion: file or named origin"]
    pending["raw_intake: pending, attempt 0"]
    validate["validation: accept, reject, or wait"]
    transform["transformation: build the operational record"]
    load["load: store the record"]
    consolidate["load: consolidated CSV and partitioned Parquet"]
    audit["audit: run_log for every stage"]
    clients["clients, newest ingested_at first"]
    units["units"]
    collections["collections"]
    deliveries["deliveries"]
    occurrences["occurrences"]
    valid["valid: parent id stored, reason cleared"]
    waiting["pending: parent missing, wait 5 minutes times the attempt"]
    rejected["rejected: bad field or bad type"]
    duped["deduplicated: same business code lost"]

    attach --> pending
    pending --> validate
    validate --> clients
    clients --> units
    units --> collections
    collections --> deliveries
    deliveries --> occurrences
    occurrences --> valid
    occurrences --> waiting
    occurrences --> rejected
    occurrences --> duped
    valid --> transform
    transform --> load
    load --> consolidate
    attach --> audit
    validate --> audit
    transform --> audit
    load --> audit
    consolidate --> audit
```

A payload may carry `change`: insert, update, or delete. Blank `change` is insert when the code is new and update when it already exists. Delete marks `deleted` and does not remove the row. Two pending or stored rows with the same business code keep one: the later item timestamp, or the later `ingested_at` when those match. The loser is `deduplicated`. An older change does not overwrite a newer row. Consolidation upserts the live facts into `daily_operations`, the date folders, and the processed Parquet. A date with no live fact is removed. A fact whose `operation_date` already exists in `daily_operations` is accepted and marked `late_arrival` on the intake row, the operational row, and the consolidated output. Clients and units are never late.

Eligible means `status` is `pending` and `next_eligible_at` is empty or already past. Inside a pass the groups run in this order: clients, units, drivers, collections, tickets, deliveries, routes, occurrences. Inside a group, the newest `ingested_at` goes first. When a new parent id is written, pending children that cite that id have `next_eligible_at` cleared and move to the front of their group in the same pass. Sync is one synchronous pass over every `pending` row, including rows whose wait has not elapsed. Rejected rows stay out. A row that stays pending is counted in `rows_read` and left out of `rows_written` and `rows_rejected`.

`run_log` is the audit report. Ingestion stores how many rows the file added. Validation, transformation, and load each store their own counts. Consolidation stores the daily load as `load`. Audit stores the totals for the execution and the failure detail when a stage stops.
