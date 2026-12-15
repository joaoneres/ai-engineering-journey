"""Integration tests against the docker compose services.

They use their own database (cloud_triage_test) and queues
(cloud-triage-test-queue / -dlq), so a worker running locally is not affected.
Start the services first: docker compose up -d postgres redis elasticmq
"""

import socket
from collections.abc import AsyncIterator
from typing import Any

import boto3
import httpx
import psycopg
import pytest
import pytest_asyncio

from infrastructure.container import Container, build_container
from infrastructure.postgres.pool import migrate
from infrastructure.settings import Settings
from infrastructure.webhook.sender import HttpWebhookSender

PG = ("localhost", 5440)
REDIS = ("localhost", 6390)
SQS = ("localhost", 9324)
SQS_ENDPOINT = "http://localhost:9324"
QUEUE = "cloud-triage-test-queue"
DLQ = "cloud-triage-test-dlq"
TEST_DB = "cloud_triage_test"


def _up(host_port: tuple[str, int]) -> bool:
    try:
        with socket.create_connection(host_port, timeout=1):
            return True
    except OSError:
        return False


def pytest_collection_modifyitems(config: Any, items: list[Any]) -> None:
    services_up = all(_up(hp) for hp in (PG, REDIS, SQS))
    for item in items:
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
            if not services_up:
                item.add_marker(pytest.mark.skip(reason="docker compose services are not running"))


def _sqs() -> Any:
    return boto3.client(
        "sqs", region_name="sa-east-1", endpoint_url=SQS_ENDPOINT, aws_access_key_id="x", aws_secret_access_key="x"
    )


def _create_queues() -> tuple[str, str]:
    client = _sqs()
    dlq_url = client.create_queue(QueueName=DLQ)["QueueUrl"]
    dlq_arn = client.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    queue_url = client.create_queue(
        QueueName=QUEUE,
        Attributes={
            "VisibilityTimeout": "120",
            "RedrivePolicy": f'{{"deadLetterTargetArn":"{dlq_arn}","maxReceiveCount":"5"}}',
        },
    )["QueueUrl"]
    client.purge_queue(QueueUrl=queue_url)
    client.purge_queue(QueueUrl=dlq_url)
    return queue_url, dlq_url


@pytest.fixture(scope="session")
def settings() -> Settings:
    queue_url, dlq_url = _create_queues()
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="local",
        api_key="i" * 40,
        db_host=PG[0],
        db_port=PG[1],
        db_name=TEST_DB,
        redis_url="redis://localhost:6390/1",
        sqs_endpoint_url=SQS_ENDPOINT,
        sqs_queue_url=queue_url,
        sqs_dlq_url=dlq_url,
        model_mode="fake",
        webhook_url="http://receiver.test/webhook",
        webhook_hmac_secret="h" * 32,
        worker_concurrency=2,
    )


@pytest.fixture(scope="session", autouse=True)
def _aws_env(monkeypatch_session: Any) -> None:
    monkeypatch_session.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch_session.setenv("AWS_SECRET_ACCESS_KEY", "x")


@pytest.fixture(scope="session")
def monkeypatch_session() -> Any:
    with pytest.MonkeyPatch.context() as mp:
        yield mp


@pytest_asyncio.fixture(scope="session")
async def database(settings: Settings) -> str:
    admin = f"host={PG[0]} port={PG[1]} dbname=cloud_triage user=cloud_triage password=cloud_triage"
    async with await psycopg.AsyncConnection.connect(admin, autocommit=True) as connection:
        await connection.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        await connection.execute(f"CREATE DATABASE {TEST_DB}")
    await migrate(settings.database_conninfo)
    return settings.database_conninfo


class Receiver:
    """In-process webhook receiver (httpx MockTransport)."""

    def __init__(self) -> None:
        self.statuses: list[int] = []
        self.received: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.received.append(request)
        status = self.statuses.pop(0) if self.statuses else 200
        return httpx.Response(status)


@pytest_asyncio.fixture(scope="session")
async def container(settings: Settings, database: str) -> AsyncIterator[tuple[Container, Receiver]]:
    built = build_container(settings)
    receiver = Receiver()
    built._sender = HttpWebhookSender(  # noqa: SLF001
        settings.webhook_hmac_secret.get_secret_value(),
        httpx.AsyncClient(transport=httpx.MockTransport(receiver.handle)),
    )
    await built.open()
    await built.redis.flushdb()
    yield built, receiver
    await built.close()
