# delivery-audit

FilaFácil Logística, database module. A terminal panel that lists deliveries, approves a refund in one transaction, and stores the audit trail apart from the live tables.

There is no web UI, no HTTP API, and no login. FastAPI is imported only for `Depends`. Nothing calls `uvicorn`.

## Layout

```
projects/mid-level/delivery-audit/
├── docker-compose.yml          # PostgreSQL, Redis, Cassandra
├── alembic/                    # schema migration
└── src/app/
    ├── cli.py                  # Typer commands
    ├── deps.py                 # resolves Depends, no server
    ├── seeds/seed.py           # fixed rows for joins, filters, and page 2
    ├── delivery/               # customers, drivers, deliveries, incidents, queries
    ├── refund/                 # entity rule, factory, repository, approval service
    ├── audit/                  # observer and Cassandra store
    └── shared/                 # engine, unit of work, Redis cache
```

Code is grouped by domain. `delivery` does not import the approval rule. `refund` does not import Cassandra. The observer runs only after commit.

## Model and indexes

`customers`, `drivers`, `deliveries`, `incidents`, `refunds`. A delivery points at one customer and one driver. An incident and a refund point at one delivery. Names are not copied onto the delivery.

Indexes, and why:

| Index | Columns | Why |
| --- | --- | --- |
| `ix_deliveries_status_occurred_at` | `status`, `occurred_at` | The list filters by status and period together |
| `ix_deliveries_customer_id` | `customer_id` | Filter by customer |
| `ix_deliveries_driver_id` | `driver_id` | Filter by driver, and the driver side of the right join |

## Joins and pagination

`filafacil joins inner` is `INNER JOIN` from deliveries to customers and drivers. A delivery without either side does not appear.

`filafacil joins left` is `LEFT JOIN` from deliveries to incidents. A delivery with no incident stays, and `incident` is empty.

`filafacil joins right` is `RIGHT JOIN` from deliveries to drivers. Driver Helo has no delivery in the seed, so that row stays and `delivery_id` is empty. PostgreSQL supports `RIGHT JOIN`, so there is no substitute query.

`filafacil list` takes `--page` and `--size` (default 1 and 10) and returns `total`. The same filters apply to the page and to the count: `--status`, `--customer`, `--driver`, `--start`, `--end`, and `--refund yes|no`. `--start` is inclusive and `--end` is exclusive, as dates `YYYY-MM-DD`.

## Transaction

`filafacil approve` loads the refund and the delivery inside `UnitOfWork`. `Refund.approve` accepts only `pending`. The delivery then gets `refunded_at`. Commit writes both. Any exception rolls both back. `--fail` raises after the in-memory change and leaves the row `pending`.

Approving an approved refund raises `RefundInvalid`. The command prints it and exits 1.

## Redis

The list and the summary use a key that includes the filters, the page, and a generation counter. The value expires in 60 seconds. `invalidate()` increments `filafacil:gen`, so the next read misses. Old keys die by TTL. Approval itself is not cached. The summary is a count by status, not the refund row.

## Cassandra

After a successful commit the observer inserts one audit event: kind, actor, entity id, `before`, and `after`. The table key is `(entity_id, occurred_at)`. Cassandra does not replace PostgreSQL. If the write fails, the refund stays approved and the command reports `audit write failed`.

## Run

```bash
cd projects/mid-level/delivery-audit
docker compose up -d
python3.13 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/filafacil seed
.venv/bin/filafacil list --page 1 --size 10
.venv/bin/filafacil joins right
.venv/bin/filafacil approve <pending-id> --actor finance
.venv/bin/filafacil summary
.venv/bin/filafacil audit <pending-id>
```

`seed` prints the pending refund ids. Cassandra can take a minute before port 9043 accepts connections.

### Tests

Unit tests use an in-memory SQLite file stand-in and a fake Redis. They do not start the containers.

```bash
.venv/bin/pytest
```

## Restrictions

No web UI, no HTTP API, no authentication, no dashboard, no queue, no microservice. Data is the seed, not real customers.
