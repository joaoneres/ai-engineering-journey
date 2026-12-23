import logging
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infrastructure.redis.limits import LimitExceeded
from infrastructure.sanitizer.sanitizers import InProcessSanitizer
from infrastructure.settings import Settings
from interfaces.api.app import create_app
from tests.unit.conftest import World

KEY = "k" * 40
OLD_KEY = "o" * 40


def settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = dict(
        _env_file=None,
        environment="local",
        api_key=KEY,
        sqs_queue_url="http://q",
        sqs_dlq_url="http://dlq",
        webhook_url="http://localhost:8090/webhook",
        webhook_hmac_secret="s" * 32,
        model_mode="fake",
    )
    values.update(overrides)
    return Settings(**values)


class FakeLimits:
    def __init__(self) -> None:
        self.block = False
        self.broken = False

    async def per_minute(self, name: str, limit: int, amount: int = 1, client: str = "") -> None:
        if self.broken:
            raise ConnectionError("redis down")
        if self.block:
            raise LimitExceeded(name, 42)


@dataclass
class FakeContainer:
    settings: Settings
    uow: Any
    queue: Any
    sanitizer: Any
    limits: Any

    async def open(self) -> None: ...

    async def close(self) -> None: ...


@pytest.fixture
def api(world: World):  # type: ignore[no-untyped-def]
    container = FakeContainer(settings(api_key_previous=OLD_KEY), world.uow, world.queue, InProcessSanitizer(), FakeLimits())
    app = create_app(container.settings, container, prepare=False)  # type: ignore[arg-type]
    with TestClient(app) as client:
        client.container = container  # type: ignore[attr-defined]
        client.world = world  # type: ignore[attr-defined]
        yield client


H = {"X-API-Key": KEY}


def test_health_needs_no_key(api: TestClient) -> None:
    response = api.get("/health")
    assert response.status_code == 200 and response.json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "errada"}, {"X-API-Key": ""}])
def test_missing_or_wrong_key_gets_the_same_401(api: TestClient, headers: dict[str, str], caplog) -> None:  # type: ignore[no-untyped-def]
    with caplog.at_level(logging.WARNING, logger="cloud_triage"):
        response = api.post("/requests", json={"sender_type": "customer", "message": "oi"}, headers=headers)
    assert response.status_code == 401
    assert response.json() == {"detail": "Não autorizado"}
    assert api.world.store.requests == {}  # type: ignore[attr-defined]
    record = next(r for r in caplog.records if getattr(r, "event", "") == "auth_rejected")
    assert record.fields["endpoint"] == "POST /requests"
    assert KEY not in str(record.__dict__) and "errada" not in str(record.__dict__)


def test_previous_key_is_accepted_during_rotation(api: TestClient) -> None:
    response = api.post("/requests", json={"sender_type": "customer", "message": "oi"}, headers={"X-API-Key": OLD_KEY})
    assert response.status_code == 202


def test_submit_and_get(api: TestClient) -> None:
    response = api.post("/requests", json={"sender_type": "customer", "message": "pedido 1234 em Campinas"}, headers=H)
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "received"
    got = api.get(f"/requests/{body['id']}", headers=H).json()
    assert got == {
        "id": body["id"],
        "status": "received",
        "request_type": None,
        "extracted": {"order_id": None, "city": None, "date": None, "urgency": None},
        "answer": None,
        "error": None,
        "created_at": got["created_at"],
    }
    assert got["created_at"].endswith("Z")


@pytest.mark.parametrize(
    "body",
    [
        {"sender_type": "customer"},
        {"sender_type": "robot", "message": "oi"},
        {"sender_type": "customer", "message": ""},
        {"sender_type": "customer", "message": "x" * 2001},
        {"sender_type": "customer", "message": "   "},
    ],
)
def test_invalid_payload_is_422_without_echo(api: TestClient, body: dict[str, str]) -> None:
    response = api.post("/requests", json=body, headers=H)
    assert response.status_code == 422
    assert "input" not in response.text


def test_unknown_or_malformed_id_is_404(api: TestClient) -> None:
    assert api.get("/requests/7f3c9a2e-5b1d-4c8e-9a6f-2d4e8b1c0a35", headers=H).status_code == 404
    assert api.get("/requests/nao-e-uuid", headers=H).status_code == 404


async def test_retry_conflict_then_cooldown(api: TestClient) -> None:
    world: World = api.world  # type: ignore[attr-defined]
    created = api.post("/requests", json={"sender_type": "customer", "message": "pedido 1"}, headers=H).json()
    assert api.post(f"/requests/{created['id']}/webhook-retries", headers=H).status_code == 409
    from uuid import UUID

    await world.process.execute(UUID(created["id"]))
    first = api.post(f"/requests/{created['id']}/webhook-retries?only=pending", headers=H)
    assert first.status_code == 202 and len(first.json()["retried"]) == 1
    second = api.post(f"/requests/{created['id']}/webhook-retries", headers=H)
    assert second.status_code == 429 and int(second.headers["Retry-After"]) > 0
    assert api.post(f"/requests/{created['id']}/webhook-retries?only=all", headers=H).status_code == 422


def test_rate_limit_answers_429_and_fails_open(api: TestClient) -> None:
    limits: FakeLimits = api.container.limits  # type: ignore[attr-defined]
    limits.block = True
    response = api.post("/requests", json={"sender_type": "customer", "message": "oi"}, headers=H)
    assert response.status_code == 429 and response.headers["Retry-After"] == "42"
    limits.block = False
    limits.broken = True
    assert api.post("/requests", json={"sender_type": "customer", "message": "oi"}, headers=H).status_code == 202


def test_queue_down_is_503(api: TestClient) -> None:
    api.world.queue.fail = True  # type: ignore[attr-defined]
    response = api.post("/requests", json={"sender_type": "customer", "message": "oi"}, headers=H)
    assert response.status_code == 503


# --- settings guards --------------------------------------------------------


def test_fake_models_only_locally() -> None:
    with pytest.raises(ValueError, match="only allowed"):
        settings(environment="prod", webhook_url="https://x")


def test_real_mode_needs_both_keys() -> None:
    with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
        settings(model_mode="real")


def test_webhook_must_be_https_outside_local() -> None:
    with pytest.raises(ValueError, match="https"):
        settings(environment="dev", model_mode="real", deepseek_api_key="d", openai_api_key="o")


def test_short_api_key_is_refused() -> None:
    with pytest.raises(ValueError, match="32"):
        settings(api_key="curta")
