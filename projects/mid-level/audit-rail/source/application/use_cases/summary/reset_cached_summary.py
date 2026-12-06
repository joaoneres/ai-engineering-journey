from application.use_cases.audit.record_audit_event import record_audit_event
from domain.unit_of_work import UnitOfWork

from application.use_cases.summary.cached_summary import SUMMARY_KEY


class ResetCachedSummaryUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self):
        with self._unit_of_work as unit_of_work:
            present = bool(unit_of_work.redis.exists(SUMMARY_KEY))
            removed = unit_of_work.redis.delete(SUMMARY_KEY)
            record_audit_event(
                unit_of_work,
                "reset_cached_summary",
                "summary",
                {"key": SUMMARY_KEY, "present": present},
                {"key": SUMMARY_KEY, "present": False},
            )
            return removed
