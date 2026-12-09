from infrastructure.databases.sqlite import ConnectionManager
from infrastructure.repositories.change_audit_repository import ChangeAuditRepository
from infrastructure.repositories.daily_operations_repository import DailyOperationsRepository
from infrastructure.repositories.lineage_repository import LineageRepository
from infrastructure.repositories.operational_record_repository import OperationalRecordRepository
from infrastructure.repositories.raw_intake_repository import RawIntakeRepository
from infrastructure.repositories.run_log_repository import RunLogRepository
from infrastructure.repositories.source_checkpoint_repository import SourceCheckpointRepository


class SqliteUnitOfWork:
    def __init__(self, database_path):
        self._manager = ConnectionManager(database_path)
        self.raw_intake = RawIntakeRepository(self._manager)
        self.records = OperationalRecordRepository(self._manager)
        self.daily_operations = DailyOperationsRepository(self._manager)
        self.run_log = RunLogRepository(self._manager)
        self.checkpoints = SourceCheckpointRepository(self._manager)
        self.lineage = LineageRepository(self._manager)
        self.change_audit = ChangeAuditRepository(self._manager)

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
