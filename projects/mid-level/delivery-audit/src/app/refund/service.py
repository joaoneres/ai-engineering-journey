import json
from uuid import UUID

from app.audit.observer import AuditEvent
from app.shared.cache import RedisCache
from app.shared.uow import UnitOfWork


def approve_refund(
    refund_id: UUID,
    actor: str,
    fail: bool,
    uow: UnitOfWork,
    cache: RedisCache,
) -> str:
    with uow:
        refund = uow.refunds.get(refund_id)
        before = refund.status
        refund.approve()
        delivery = uow.deliveries.get(refund.delivery_id)
        delivery.mark_refunded()
        if fail:
            raise RuntimeError("forced failure")
        event = AuditEvent(
            entity_id=str(refund.id),
            kind="refund_approved",
            actor=actor,
            before=json.dumps({"status": before, "delivery_id": str(delivery.id)}),
            after=json.dumps({"status": refund.status, "delivery_id": str(delivery.id)}),
        )
        uow.stage(event, cache.invalidate)
        return refund.status
