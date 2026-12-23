"""Two ways to run validation, masking and answer post-processing.

- InProcessSanitizer: calls the domain functions directly (local, tests).
- LambdaSanitizer: invokes the serverless function cloud-triage-<env>-sanitizer
  on AWS, which runs the same domain functions.
"""

import asyncio
import json
from typing import Any

import boto3

from domain import sanitizing
from domain.errors import InvalidInput, ServiceUnavailable
from domain.request import OperatorAnswer
from domain.values import SenderType


class InProcessSanitizer:
    async def sanitize_input(self, sender_type: str, message: str) -> tuple[SenderType, str]:
        return sanitizing.sanitize_input(sender_type, message)

    async def postprocess_answer(self, answer: OperatorAnswer, *, has_sources: bool) -> OperatorAnswer:
        return sanitizing.postprocess_answer(answer, has_sources=has_sources)


class LambdaSanitizer:
    def __init__(self, function_name: str, region: str) -> None:
        self._function_name = function_name
        self._client = boto3.client("lambda", region_name=region)

    async def _invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await asyncio.to_thread(
                self._client.invoke,
                FunctionName=self._function_name,
                Payload=json.dumps(payload).encode("utf-8"),
            )
        except Exception as exc:
            raise ServiceUnavailable("sanitizer") from exc
        if response.get("FunctionError"):
            raise ServiceUnavailable("sanitizer")
        return json.loads(response["Payload"].read())

    async def sanitize_input(self, sender_type: str, message: str) -> tuple[SenderType, str]:
        result = await self._invoke({"operation": "sanitize_input", "sender_type": sender_type, "message": message})
        if not result.get("ok"):
            raise InvalidInput(result.get("errors", ["invalid input"]))
        return SenderType(result["sender_type"]), result["message"]

    async def postprocess_answer(self, answer: OperatorAnswer, *, has_sources: bool) -> OperatorAnswer:
        result = await self._invoke(
            {
                "operation": "postprocess_answer",
                "has_sources": has_sources,
                "answer": {
                    "summary": answer.summary,
                    "suggested_action": answer.suggested_action,
                    "needs_human": answer.needs_human,
                },
            }
        )
        data = result["answer"]
        return OperatorAnswer(data["summary"], data["suggested_action"], data["needs_human"])
