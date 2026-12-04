# Audit Rail

## Migrations

Run these commands from the project root. The config lives in `support/alembic.ini`. Alembic reads the Postgres engine from `source/infrastructure/database/connection.py` and the model metadata from `source/infrastructure/models`.

Apply migrations:

```bash
alembic -c support/alembic.ini upgrade head
```

Create a migration from model changes:

```bash
alembic -c support/alembic.ini revision --autogenerate -m "describe the change"
```
