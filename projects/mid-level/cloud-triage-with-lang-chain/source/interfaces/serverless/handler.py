"""Serverless function cloud-triage-<env>-sanitizer (AWS Lambda).

Runs validation, masking and answer post-processing apart from the main
compute. Short, stateless work, so it fits a function; the API and worker
stay as continuous services because they hold connections and poll the queue.
"""

from typing import Any

from domain import sanitizing
from domain.errors import InvalidInput
from domain.request import OperatorAnswer


def handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    operation = event.get("operation")
    if operation == "sanitize_input":
        try:
            sender, message = sanitizing.sanitize_input(str(event.get("sender_type", "")), str(event.get("message", "")))
        except InvalidInput as exc:
            return {"ok": False, "errors": exc.errors}
        return {"ok": True, "sender_type": sender.value, "message": message}
    if operation == "postprocess_answer":
        data = event["answer"]
        answer = sanitizing.postprocess_answer(
            OperatorAnswer(str(data["summary"]), str(data["suggested_action"]), bool(data["needs_human"])),
            has_sources=bool(event.get("has_sources")),
        )
        return {
            "ok": True,
            "answer": {
                "summary": answer.summary,
                "suggested_action": answer.suggested_action,
                "needs_human": answer.needs_human,
            },
        }
    return {"ok": False, "errors": [f"unknown operation {operation!r}"]}
