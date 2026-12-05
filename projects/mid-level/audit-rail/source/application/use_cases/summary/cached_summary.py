from domain.unit_of_work import UnitOfWork

_SUMMARY_KEY = "audit_rail_summary"
_SUMMARY_TTL_SECONDS = 30 * 60


class CachedSummaryUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self):
        with self._unit_of_work as unit_of_work:
            unit_of_work.redis.set(
                _SUMMARY_KEY, "{}", ex=_SUMMARY_TTL_SECONDS
            )
            return _SUMMARY_KEY
