from typing import Protocol


class RawIntakeRepository(Protocol):
    def add_pending(self, records):
        ...

    def count_valid(self):
        ...

    def list_queue(self, as_of):
        ...

    def list_all(self, status=None):
        ...

    def list_pending_for(self, target_table):
        ...

    def clear_wait(self, row_id):
        ...

    def mark_valid(self, row_id, processed_at):
        ...

    def mark_rejected(self, row_id, reason):
        ...

    def mark_waiting(self, row_id, reason, attempt_count, next_eligible_at):
        ...
