# Entity-relationship diagram

Foreign keys come from `support/migrations/versions/`. Each table has an integer `id`. A child row stores that `id`, not the parent's business code. A parent may have no children.

```mermaid
erDiagram
    clients ||--o{ collections : "client_id"
    clients ||--o{ deliveries : "client_id"
    clients ||--o{ tickets : "client_id"
    units ||--o{ deliveries : "unit_id"
    units ||--o{ routes : "unit_id"
    drivers |o--o{ routes : "driver_id"
    collections ||--o{ deliveries : "collection_id"
    collections ||--o{ occurrences : "collection_id"
    deliveries |o--o{ occurrences : "delivery_id"
    raw_intake ||--o| clients : "feeds"
    raw_intake ||--o| units : "feeds"
    raw_intake ||--o| collections : "feeds"
    raw_intake ||--o| deliveries : "feeds"
    raw_intake ||--o| drivers : "feeds"
    raw_intake ||--o| tickets : "feeds"
    raw_intake ||--o| routes : "feeds"
    raw_intake ||--o| occurrences : "feeds"

    raw_intake {
        INTEGER id PK
        TEXT source_file
        TEXT source_format
        TEXT raw_payload
        TEXT ingested_at
        TEXT status
        TEXT rejection_reason
        TEXT processed_at
        TEXT target_table
        INTEGER attempt_count
        TEXT next_eligible_at
    }

    clients {
        INTEGER id PK
        TEXT client_code UK
        TEXT name
        TEXT segment
        TEXT city
        TEXT state
        TEXT region
        INTEGER active
    }

    units {
        INTEGER id PK
        TEXT unit_code UK
        TEXT region
    }

    collections {
        INTEGER id PK
        TEXT collection_code UK
        INTEGER client_id FK
        TEXT region
        TEXT owner
        TEXT status
        TEXT expected_deadline
        TEXT actual_deadline
        TEXT operation_date
    }

    deliveries {
        INTEGER id PK
        TEXT delivery_id UK
        INTEGER collection_id FK
        INTEGER client_id FK
        TEXT region
        TEXT unit
        INTEGER unit_id FK
        TEXT channel
        TEXT delivered_at
        TEXT original_deadline
        TEXT final_status
        INTEGER late
        INTEGER success
    }

    occurrences {
        INTEGER id PK
        TEXT occurrence_id UK
        INTEGER collection_id FK
        INTEGER delivery_id FK
        TEXT type
        TEXT description
        TEXT timestamp
        TEXT owner
        TEXT severity
        TEXT resolution_status
    }
```

## Legend

`||` means exactly one. `o{` means zero or more. `||--o{` is one parent and zero or more children.

`|o` is the optional marker. `deliveries |o--o{ occurrences` uses it because `occurrences.delivery_id` may be empty.

`||--o|` means one intake row becomes zero or one relational row. `raw_intake` feeds the operational tables. Those lines are the pipeline. They are not foreign keys. `target_table` says which table receives the row. A missing parent keeps the row pending. A rejected row keeps `rejection_reason`.

`run_log` is one row per job pass. It stores `rows_read`, `rows_written`, `rows_rejected`, `started_at`, `finished_at`, and `execution_version`. It has no foreign key.

`daily_operations` stores the same detail lines as `daily_operations.csv`. It has no foreign key. A later run replaces the rows of the dates it writes and leaves the other dates in place.
