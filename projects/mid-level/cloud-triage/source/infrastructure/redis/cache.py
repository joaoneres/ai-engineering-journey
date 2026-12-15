import json
from datetime import date

from redis.asyncio import Redis

from domain.ports import CachedAnswer
from domain.request import Classification, OperatorAnswer
from domain.values import RequestType, Urgency


class RedisAnswerCache:
    """Answers expire after 1 hour. A change in a prompt, model or document
    changes the key, so the old answer is never read again."""

    def __init__(self, redis: Redis, environment: str, ttl_seconds: int = 3600) -> None:
        self._redis = redis
        self._prefix = f"cloud-triage:{environment}:answer:"
        self._ttl = ttl_seconds

    async def get(self, key: str) -> CachedAnswer | None:
        raw = await self._redis.get(self._prefix + key)
        if raw is None:
            return None
        data = json.loads(raw)
        c = data["classification"]
        a = data["answer"]
        return CachedAnswer(
            Classification(
                request_type=RequestType(c["request_type"]),
                order_id=c["order_id"],
                city=c["city"],
                date=date.fromisoformat(c["date"]) if c["date"] else None,
                urgency=Urgency(c["urgency"]) if c["urgency"] else None,
            ),
            OperatorAnswer(a["summary"], a["suggested_action"], a["needs_human"]),
        )

    async def set(self, key: str, value: CachedAnswer) -> None:
        c = value.classification
        data = {
            "classification": {
                "request_type": c.request_type.value,
                "order_id": c.order_id,
                "city": c.city,
                "date": c.date.isoformat() if c.date else None,
                "urgency": c.urgency.value if c.urgency else None,
            },
            "answer": {
                "summary": value.answer.summary,
                "suggested_action": value.answer.suggested_action,
                "needs_human": value.answer.needs_human,
            },
        }
        await self._redis.set(self._prefix + key, json.dumps(data, ensure_ascii=False), ex=self._ttl)
