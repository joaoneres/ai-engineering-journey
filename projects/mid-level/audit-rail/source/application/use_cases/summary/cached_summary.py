import json

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.enums.payment_status import PaymentStatus
from domain.unit_of_work import UnitOfWork

SUMMARY_KEY = "audit_rail_summary"
SUMMARY_TTL_SECONDS = 30 * 60
_PAYMENT_STATUSES = (
    PaymentStatus.PAID,
    PaymentStatus.PENDING,
    PaymentStatus.REFUNDED,
)


class CachedSummaryUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self):
        with self._unit_of_work as unit_of_work:
            cached = unit_of_work.redis.get(SUMMARY_KEY)
            from_cache = cached is not None
            summary = json.loads(cached) if from_cache else _summary(unit_of_work)
            if not from_cache:
                unit_of_work.redis.set(
                    SUMMARY_KEY, json.dumps(summary), ex=SUMMARY_TTL_SECONDS
                )
            record_audit_event(
                unit_of_work,
                "cached_summary",
                "summary",
                None,
                {"from_cache": from_cache, "summary": summary},
            )
            return summary, from_cache


def invalidate_cached_summary(unit_of_work):
    unit_of_work.redis.delete(SUMMARY_KEY)


def _summary(unit_of_work):
    payments_by_status = {
        status.value: unit_of_work.payments.count(status) for status in _PAYMENT_STATUSES
    }
    return {
        "deliveries": unit_of_work.deliveries.count(),
        "payments": unit_of_work.payments.count(),
        "paid_amount_cents": unit_of_work.payments.sum_amount(PaymentStatus.PAID),
        "refunds": payments_by_status["refunded"],
        "payments_by_status": payments_by_status,
    }
