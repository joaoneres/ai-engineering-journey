import json


class RedisCache:
    """Generation key plus TTL. invalidate() bumps the generation so old keys miss."""

    def __init__(self, client, ttl: int = 60) -> None:
        self.client = client
        self.ttl = ttl

    def _generation(self) -> int:
        return int(self.client.get("filafacil:gen") or 0)

    def invalidate(self) -> None:
        self.client.incr("filafacil:gen")

    def get(self, name: str):
        raw = self.client.get(f"filafacil:{self._generation()}:{name}")
        if raw is None:
            return None
        return json.loads(raw)

    def set(self, name: str, value) -> None:
        self.client.set(
            f"filafacil:{self._generation()}:{name}",
            json.dumps(value),
            ex=self.ttl,
        )
