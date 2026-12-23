"""Builds the concrete pieces from the settings. Used only by the entry points
(API, worker, CLI)."""

from dataclasses import dataclass
from datetime import UTC, datetime

from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis

from domain.ports import (
    AnswerCache,
    EmbeddingModel,
    LanguageModel,
    Queue,
    Sanitizer,
    UnitOfWorkFactory,
)
from infrastructure.deepseek.fake import FAKE_MODEL_NAME, fake_language_model
from infrastructure.deepseek.language_model import LangChainLanguageModel, deepseek_model
from infrastructure.openai.embedding_model import LangChainEmbeddingModel, openai_embedding_model
from infrastructure.openai.fake import FAKE_EMBEDDING_MODEL_NAME, FakeEmbeddingModel
from infrastructure.postgres.pool import create_pool
from infrastructure.postgres.unit_of_work import pg_uow_factory
from infrastructure.redis.cache import RedisAnswerCache
from infrastructure.redis.limits import RedisLimits
from infrastructure.sanitizer.sanitizers import InProcessSanitizer, LambdaSanitizer
from infrastructure.settings import Settings
from infrastructure.sqs.queue import SqsQueue
from infrastructure.webhook.sender import HttpWebhookSender


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Container:
    settings: Settings
    pool: AsyncConnectionPool
    redis: Redis
    uow: UnitOfWorkFactory
    queue: Queue
    cache: AnswerCache
    limits: RedisLimits
    sanitizer: Sanitizer
    _llm: LanguageModel | None = None
    _embedder: EmbeddingModel | None = None
    _sender: HttpWebhookSender | None = None

    @property
    def llm(self) -> LanguageModel:
        if self._llm is None:
            s = self.settings
            if s.model_mode == "fake":
                model, name = fake_language_model(), FAKE_MODEL_NAME
            else:
                assert s.deepseek_api_key is not None
                model = deepseek_model(
                    s.deepseek_api_key.get_secret_value(), s.deepseek_base_url, s.deepseek_model, s.model_timeout_seconds
                )
                name = s.deepseek_model
            self._llm = LangChainLanguageModel(
                model,
                name,
                limits=self.limits,
                max_concurrency=s.deepseek_max_concurrency,
                timeout_seconds=s.model_timeout_seconds,
                classify_max_tokens=s.classify_max_tokens,
                answer_max_tokens=s.answer_max_tokens,
                output_retries=s.output_retries,
            )
        return self._llm

    @property
    def embedder(self) -> EmbeddingModel:
        if self._embedder is None:
            s = self.settings
            if s.model_mode == "fake":
                model, name = FakeEmbeddingModel(s.embedding_dimensions), FAKE_EMBEDDING_MODEL_NAME
            else:
                assert s.openai_api_key is not None
                model = openai_embedding_model(
                    s.openai_api_key.get_secret_value(),
                    s.embedding_model,
                    s.model_timeout_seconds,
                    s.embedding_dimensions,
                )
                name = s.embedding_model
            self._embedder = LangChainEmbeddingModel(
                model,
                name,
                limits=self.limits,
                max_rpm=s.openai_max_rpm,
                max_tpm=s.openai_max_tpm,
                dimensions=s.embedding_dimensions,
            )
        return self._embedder

    @property
    def webhook_sender(self) -> HttpWebhookSender:
        if self._sender is None:
            self._sender = HttpWebhookSender(self.settings.webhook_hmac_secret.get_secret_value())
        return self._sender

    async def open(self) -> None:
        await self.pool.open(wait=False)

    async def close(self) -> None:
        if self._sender is not None:
            await self._sender.close()
        await self.pool.close()
        await self.redis.aclose()


def build_container(settings: Settings) -> Container:
    pool = create_pool(settings.database_conninfo, settings.db_pool_max)
    redis = Redis.from_url(settings.redis_url, socket_timeout=2, socket_connect_timeout=2)
    sanitizer: Sanitizer
    if settings.sanitizer == "lambda":
        assert settings.sanitizer_function_name is not None
        sanitizer = LambdaSanitizer(settings.sanitizer_function_name, settings.aws_region)
    else:
        sanitizer = InProcessSanitizer()
    return Container(
        settings=settings,
        pool=pool,
        redis=redis,
        uow=pg_uow_factory(pool),
        queue=SqsQueue(
            settings.sqs_queue_url,
            settings.sqs_dlq_url,
            settings.aws_region,
            settings.sqs_endpoint_url,
            settings.sqs_visibility_seconds,
        ),
        cache=RedisAnswerCache(redis, settings.environment, settings.cache_ttl_seconds),
        limits=RedisLimits(redis, settings.environment),
        sanitizer=sanitizer,
    )
