# Ingestion flow

`attach` reads one file into `raw_intake` and stops. The person passes the destination table. The extension sets `source_format`. `run` is one queue pass. The one-minute clock stays outside this process.

```mermaid
flowchart TD
    attach["attach: file plus destination table"]
    pending["raw_intake: pending, attempt 0"]
    run["run: one pass over eligible pending rows"]
    clients["clients, newest ingested_at first"]
    units["units"]
    collections["collections"]
    deliveries["deliveries"]
    occurrences["occurrences"]
    valid["valid: parent id stored, reason cleared"]
    waiting["pending: parent missing, wait 5 minutes times the attempt"]
    rejected["rejected: bad field, bad type, or duplicate code"]
    log["run_log: read, written, rejected"]

    attach --> pending
    pending --> run
    run --> clients
    clients --> units
    units --> collections
    collections --> deliveries
    deliveries --> occurrences
    occurrences --> valid
    occurrences --> waiting
    occurrences --> rejected
    valid --> log
    waiting --> log
    rejected --> log
```

Eligible means `status` is `pending` and `next_eligible_at` is empty or already past. Inside a pass the groups run in this order: clients, units, collections, deliveries, occurrences. Inside a group, the newest `ingested_at` goes first. When a new parent id is written, pending children that cite that id have `next_eligible_at` cleared and move to the front of their group in the same pass. Sync is one synchronous pass over every `pending` row, including rows whose wait has not elapsed. Rejected rows stay out. A row that stays pending is counted in `rows_read` and left out of `rows_written` and `rows_rejected`. `execution_version` is that pass's `started_at`.
