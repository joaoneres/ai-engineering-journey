"""SQS adapter (ElasticMQ locally). boto3 is synchronous, so calls run in a thread.

The code only publishes, receives, acknowledges, delays and dead-letters.
"""

import asyncio
import json
from typing import Any
from uuid import UUID

import boto3
from botocore.config import Config

from domain.ports import MessageKind, QueueMessage

MAX_DELAY_SECONDS = 900


class SqsQueue:
    def __init__(
        self,
        queue_url: str,
        dlq_url: str,
        region: str,
        endpoint_url: str | None = None,
        visibility_seconds: int = 120,
    ) -> None:
        self._queue_url = queue_url
        self._dlq_url = dlq_url
        self._visibility = visibility_seconds
        self._client = boto3.client(
            "sqs",
            region_name=region,
            endpoint_url=endpoint_url,
            config=Config(connect_timeout=3, read_timeout=25, retries={"max_attempts": 2}),
        )

    async def _call(self, method: str, **kwargs: Any) -> Any:
        return await asyncio.to_thread(getattr(self._client, method), **kwargs)

    async def publish(self, kind: MessageKind, entity_id: UUID, delay_seconds: int = 0) -> None:
        await self._call(
            "send_message",
            QueueUrl=self._queue_url,
            MessageBody=json.dumps({"kind": kind.value, "id": str(entity_id)}),
            DelaySeconds=max(0, min(MAX_DELAY_SECONDS, int(delay_seconds))),
        )

    async def receive(self, max_messages: int, wait_seconds: int) -> list[QueueMessage]:
        response = await self._call(
            "receive_message",
            QueueUrl=self._queue_url,
            MaxNumberOfMessages=max(1, min(10, max_messages)),
            WaitTimeSeconds=wait_seconds,
            VisibilityTimeout=self._visibility,
            MessageSystemAttributeNames=["ApproximateReceiveCount"],
        )
        messages: list[QueueMessage] = []
        for raw in response.get("Messages", []):
            receive_count = int(raw.get("Attributes", {}).get("ApproximateReceiveCount", "1"))
            try:
                body = json.loads(raw["Body"])
                kind = MessageKind(body["kind"])
                entity_id = UUID(body["id"])
            except (ValueError, KeyError, TypeError):
                # Not one of ours: send it aside instead of looping on it.
                await self._call("send_message", QueueUrl=self._dlq_url, MessageBody=raw["Body"])
                await self._call("delete_message", QueueUrl=self._queue_url, ReceiptHandle=raw["ReceiptHandle"])
                continue
            messages.append(QueueMessage(kind, entity_id, raw["ReceiptHandle"], receive_count, raw["Body"]))
        return messages

    async def ack(self, message: QueueMessage) -> None:
        await self._call("delete_message", QueueUrl=self._queue_url, ReceiptHandle=message.receipt_handle)

    async def retry_later(self, message: QueueMessage, delay_seconds: int) -> None:
        await self.extend(message, delay_seconds)

    async def extend(self, message: QueueMessage, seconds: int) -> None:
        await self._call(
            "change_message_visibility",
            QueueUrl=self._queue_url,
            ReceiptHandle=message.receipt_handle,
            VisibilityTimeout=max(0, min(43_200, int(seconds))),
        )

    async def dead_letter(self, message: QueueMessage) -> None:
        await self._call("send_message", QueueUrl=self._dlq_url, MessageBody=message.body)
        await self.ack(message)

    async def ping(self) -> None:
        await self._call("get_queue_attributes", QueueUrl=self._queue_url, AttributeNames=["QueueArn"])
