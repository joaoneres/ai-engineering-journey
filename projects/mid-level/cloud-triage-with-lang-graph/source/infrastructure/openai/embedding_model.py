"""Embeddings with LangChain's OpenAIEmbeddings (OpenAI, text-embedding-3-small)."""

import time
from typing import Protocol

from langchain_openai import OpenAIEmbeddings

from domain.document import MAX_EMBEDDING_BATCH
from domain.ports import ModelCallRecord, ModelResult
from infrastructure.model_errors import to_model_call_error
from infrastructure.redis.limits import RedisLimits


class EmbeddingsClient(Protocol):
    async def aembed_query(self, text: str) -> list[float]: ...

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]: ...


def openai_embedding_model(api_key: str, model_name: str, timeout_seconds: float, dimensions: int) -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=model_name,
        api_key=api_key,
        timeout=timeout_seconds,
        max_retries=0,
        dimensions=dimensions,
    )


def _estimate_tokens(texts: list[str]) -> int:
    # Rough upper bound. LangChain's embed methods return vectors only, so the
    # same estimate is what we record as input tokens.
    return sum(len(text) // 3 + 1 for text in texts)


class LangChainEmbeddingModel:
    def __init__(
        self,
        model: EmbeddingsClient,
        model_name: str,
        *,
        limits: RedisLimits | None,
        max_rpm: int,
        max_tpm: int,
        dimensions: int,
    ) -> None:
        self._model = model
        self.model_name = model_name
        self._limits = limits
        self._max_rpm = max_rpm
        self._max_tpm = max_tpm
        self._dimensions = dimensions

    async def embed_query(self, text: str) -> ModelResult[list[float]]:
        result = await self._embed([text], "query")
        return ModelResult(result.output[0], result.record)

    async def embed_documents(self, texts: list[str]) -> ModelResult[list[list[float]]]:
        if len(texts) > MAX_EMBEDDING_BATCH:
            raise ValueError(f"at most {MAX_EMBEDDING_BATCH} inputs per call")
        return await self._embed(texts, "document")

    async def _embed(self, texts: list[str], input_type: str) -> ModelResult[list[list[float]]]:
        record = ModelCallRecord(model=self.model_name)
        started = time.perf_counter()
        try:
            if self._limits is not None:
                await self._limits.per_minute("openai-requests", self._max_rpm)
                await self._limits.per_minute("openai-tokens", self._max_tpm, amount=_estimate_tokens(texts))
            if input_type == "query":
                vectors = [await self._model.aembed_query(texts[0])]
            else:
                vectors = await self._model.aembed_documents(texts)
        except Exception as exc:
            record.latency_ms = int((time.perf_counter() - started) * 1000)
            error = to_model_call_error(exc, record)
            if error is None:
                raise
            raise error from exc
        record.latency_ms = int((time.perf_counter() - started) * 1000)
        record.input_tokens = _estimate_tokens(texts)
        if any(len(vector) != self._dimensions for vector in vectors):
            raise ValueError(f"expected {self._dimensions} dimensions")
        return ModelResult(vectors, record)
