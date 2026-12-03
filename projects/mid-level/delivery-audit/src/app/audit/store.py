import os
from datetime import datetime, timezone


class CassandraAuditStore:
    def __init__(self, host: str | None = None, port: int | None = None) -> None:
        self.host = host or os.environ.get("CASSANDRA_HOST", "127.0.0.1")
        self.port = port or int(os.environ.get("CASSANDRA_PORT", "9043"))
        self.session = None

    def connect(self) -> None:
        from cassandra.cluster import Cluster

        cluster = Cluster([self.host], port=self.port)
        session = cluster.connect()
        session.execute(
            """
            CREATE KEYSPACE IF NOT EXISTS filafacil
            WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1}
            """
        )
        session.set_keyspace("filafacil")
        session.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_events (
                entity_id text,
                occurred_at timestamp,
                kind text,
                actor text,
                before text,
                after text,
                PRIMARY KEY (entity_id, occurred_at)
            ) WITH CLUSTERING ORDER BY (occurred_at DESC)
            """
        )
        self.session = session

    def append(self, event) -> None:
        if self.session is None:
            self.connect()
        self.session.execute(
            """
            INSERT INTO audit_events (entity_id, occurred_at, kind, actor, before, after)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                event.entity_id,
                datetime.now(timezone.utc),
                event.kind,
                event.actor,
                event.before,
                event.after,
            ),
        )

    def list_for(self, entity_id: str) -> list:
        if self.session is None:
            self.connect()
        rows = self.session.execute(
            """
            SELECT occurred_at, kind, actor, before, after
            FROM audit_events
            WHERE entity_id = %s
            """,
            (entity_id,),
        )
        return list(rows)
