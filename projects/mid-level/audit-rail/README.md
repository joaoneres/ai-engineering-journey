# Audit Rail

Terminal panel for FilaFácil delivery and refund audit. Postgres keeps the relational data, Redis caches the operational summary, and MongoDB stores audit events. There is no web UI, API, or authentication.

Run commands from the project root with `PYTHONPATH=source`.

## Relational model

| Table | Role |
| --- | --- |
| addresses | Street address of a delivery. Unique on zip, country, and number |
| customers | Person who receives the delivery |
| drivers | Person who carries the delivery |
| deliveries | One delivery. Foreign keys to address, customer, and driver. Price is integer cents. `payment_status` is pending, paid, or cancelled |
| payments | One or more payments of a delivery. A refund is stored here (`status` refunded and `refunded` true), not in a separate table |
| occurrences | A problem recorded for a delivery and a driver |

Primary keys are Postgres identity columns. Foreign keys point at the parent row. Customer, driver, and address data are not copied onto the delivery.

## Pagination and filters

List deliveries asks for page and page size and returns the page plus the total number of rows. The same query accepts status, period (`deliveries.date`), customer, driver, and refunded or not. The refund filter is an `EXISTS` on `payments.refunded`.

## Joins

The delivery list runs one query with three joins:

- `INNER JOIN` customers and `INNER JOIN` drivers, because every delivery requires both.
- `LEFT OUTER JOIN` occurrences, so a delivery with no occurrence stays in the list.

Listing drivers runs `deliveries RIGHT JOIN drivers`. That keeps every driver, including a driver who has no delivery yet. SQLAlchemy's `Select.join` renders the preserved table on the left, so this query is written in SQL.

## Transaction

Approving a refund runs inside the unit of work. It marks every counted payment of that delivery as refunded and sets the delivery to cancelled. If a rule fails, `__exit__` calls `rollback()` and the exception reaches the terminal. The commit is not applied.

## Indexes

| Index | Why |
| --- | --- |
| `ix_deliveries_payment_status` | Status filter on the delivery list |
| `ix_deliveries_date` | Period filter |
| `ix_deliveries_customer_id` | Customer filter and the customer join |
| `ix_deliveries_driver_id` | Driver filter, the driver join, and the driver right join |
| `ix_payments_delivery_id` | Payments of one delivery, and the refund `EXISTS` |
| `ix_payments_status` | Summary counts by payment status |
| `ix_payments_refunded` | Refunded / not refunded filter |
| `ix_occurrences_delivery_id` | Left join from delivery to occurrences |

## Cache

Redis key `audit_rail_summary`, TTL 30 minutes. The value is the delivery count, the payment count, the paid amount in cents, the refund count, and the paid, pending, and refunded counts. Creating a delivery, creating a payment, marking a payment paid, or approving a refund deletes the key after the commit. The reset action deletes it too. The next summary is calculated again instead of being served stale.

## NoSQL audit

MongoDB database `audit_rail`, collection `audit_events`. Each event is a document with `type`, `user`, `entity`, `old`, and `new`. The shape of `old` and `new` follows the action. The collection is not a copy of the relational tables.

## Run

Apply migrations:

```bash
alembic -c support/alembic.ini upgrade head
```

Load the sample rows:

```bash
PYTHONPATH=source python3 source/infrastructure/database/seed.py
```

Open the terminal:

```bash
PYTHONPATH=source python3 source/main.py
```

Postgres listens on host port 5434, Redis on 6380, and MongoDB on 27017. Create a migration from model changes with:

```bash
alembic -c support/alembic.ini revision --autogenerate -m "describe the change"
```
