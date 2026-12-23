"""The public shape of a request: used by GET /requests/{id} and by the webhook body."""

from typing import Any

from domain.request import Request


def request_view(request: Request) -> dict[str, Any]:
    classification = request.classification
    answer = request.answer
    return {
        "id": str(request.id),
        "status": request.status.value,
        "request_type": classification.request_type.value if classification else None,
        "extracted": {
            "order_id": classification.order_id if classification else None,
            "city": classification.city if classification else None,
            "date": classification.date.isoformat() if classification and classification.date else None,
            "urgency": classification.urgency.value if classification and classification.urgency else None,
        },
        "answer": (
            {
                "summary": answer.summary,
                "suggested_action": answer.suggested_action,
                "needs_human": answer.needs_human,
            }
            if answer
            else None
        ),
        "error": request.error_code,
        "created_at": request.created_at.isoformat().replace("+00:00", "Z"),
    }
