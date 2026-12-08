from infrastructure.databases.sqlite import ConnectionManager
from infrastructure.repositories.sqlite_daily_operations_repository import SqliteDailyOperationsRepository
from infrastructure.repositories.sqlite_operational_record_repository import SqliteOperationalRecordRepository
from infrastructure.repositories.sqlite_raw_intake_repository import SqliteRawIntakeRepository
from infrastructure.repositories.sqlite_run_log_repository import SqliteRunLogRepository


class SqliteUnitOfWork:
    def __init__(self, database_path):
        self._manager = ConnectionManager(database_path)
        self.raw_intake = SqliteRawIntakeRepository(self._manager)
        self.records = SqliteOperationalRecordRepository(self._manager)
        self.daily_operations = SqliteDailyOperationsRepository(self._manager)
        self.run_log = SqliteRunLogRepository(self._manager)

    def __enter__(self):
        self._manager.initialize()
        self._manager.connect()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            self._manager.close()

    def commit(self):
        self._manager.commit()

    def rollback(self):
        self._manager.rollback()
