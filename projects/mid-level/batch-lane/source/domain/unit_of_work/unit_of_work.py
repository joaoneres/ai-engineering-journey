from typing import Protocol

from domain.repositories.daily_operations_repository import DailyOperationsRepository
from domain.repositories.operational_record_repository import OperationalRecordRepository
from domain.repositories.raw_intake_repository import RawIntakeRepository
from domain.repositories.run_log_repository import RunLogRepository
from domain.repositories.source_checkpoint_repository import SourceCheckpointRepository


class UnitOfWork(Protocol):
    raw_intake: RawIntakeRepository
    records: OperationalRecordRepository
    daily_operations: DailyOperationsRepository
    run_log: RunLogRepository
    checkpoints: SourceCheckpointRepository

    def commit(self):
        ...

    def rollback(self):
        ...

    def __enter__(self):
        ...

    def __exit__(self, exc_type, exc, tb):
        ...
