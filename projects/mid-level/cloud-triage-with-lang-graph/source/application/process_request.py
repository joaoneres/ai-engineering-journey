"""The worker's main flow: classify, search the documents, answer.

Two independent calls to the language model and one embedding call, in the
order of page 3 of the case PDF. Each call is a row in `inferences`.
The order and the cache branch are a LangGraph (application/triage_graph.py).
"""

import hashlib
import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any, TypeVar
from uuid import UUID

from application.finish_request import FinishRequest
from application.logs import log_event
from application.triage_graph import TriageState, compile_triage_graph
from domain.document import MIN_SIMILARITY, SEARCH_LIMIT, FoundChunk
from domain.errors import ModelCallError
from domain.events import Prompt, RequestEvent
from domain.inference import Inference
from domain.ports import (
    AnswerCache,
    CachedAnswer,
    Clock,
    EmbeddingModel,
    LanguageModel,
    ModelCallRecord,
    ModelResult,
    Sanitizer,
    UnitOfWorkFactory,
)
from domain.request import Classification, OperatorAnswer, Request
from domain.values import (
    DOC_TYPES_BY_REQUEST_TYPE,
    Actor,
    EventType,
    InferenceStatus,
    InferenceStep,
)

T = TypeVar("T")

CLASSIFY_PROMPT = "classify"
ANSWER_PROMPT = "answer"


class Outcome(StrEnum):
    DONE = "done"
    FAILED = "failed"
    RETRY = "retry"
    IGNORED = "ignored"
    # The API publishes inside its transaction, so the worker can get the
    # message a moment before the row is committed.
    NOT_FOUND = "not_found"


@dataclass(frozen=True)
class ProcessResult:
    outcome: Outcome
    delay_seconds: int = 0
    error_code: str | None = None


def cache_key(
    request: Request,
    classify_prompt: Prompt,
    answer_prompt: Prompt,
    llm_model: str,
    embedding_model: str,
    documents_fingerprint: str,
) -> str:
    """Same masked message, same prompts, same models and same documents.

    Any change in a prompt, a model or a document produces another key, so an
    outdated answer is never served.
    """
    parts = [
        request.sender_type.value,
        " ".join(request.message.lower().split()),
        classify_prompt.label,
        answer_prompt.label,
        llm_model,
        embedding_model,
        documents_fingerprint,
    ]
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def build_answer_input(
    request: Request, classification: Classification, chunks: Sequence[FoundChunk]
) -> str:
    extracted = {
        "request_type": classification.request_type.value,
        "order_id": classification.order_id,
        "city": classification.city,
        "date": classification.date.isoformat() if classification.date else None,
        "urgency": classification.urgency.value if classification.urgency else None,
    }
    lines = [
        f"Remetente: {request.sender_type.value}",
        f"Mensagem: {request.message}",
        f"Classificação: {json.dumps(extracted, ensure_ascii=False)}",
        "",
        "Trechos das regras internas:",
    ]
    if chunks:
        for index, chunk in enumerate(chunks, start=1):
            lines.append(f"[{index}] ({chunk.doc_type.value}) {chunk.content}")
    else:
        lines.append("Nenhum trecho das regras internas foi encontrado.")
    return "\n".join(lines)


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


class ProcessRequest:
    def __init__(
        self,
        uow: UnitOfWorkFactory,
        llm: LanguageModel,
        embedder: EmbeddingModel,
        cache: AnswerCache,
        sanitizer: Sanitizer,
        finish: FinishRequest,
        clock: Clock,
    ) -> None:
        self._uow = uow
        self._llm = llm
        self._embedder = embedder
        self._cache = cache
        self._sanitizer = sanitizer
        self._finish = finish
        self._clock = clock
        self._graph = compile_triage_graph(self._node_cache, self._node_classify, self._node_search, self._node_answer)

    async def execute(self, request_id: UUID) -> ProcessResult:
        request, skipped = await self._start(request_id)
        if request is None:
            return ProcessResult(skipped)
        try:
            classification, answer, from_cache = await self._run(request)
        except ModelCallError as exc:
            if exc.temporary and request.can_retry_processing:
                delay = request.next_processing_delay()
                log_event(
                    "processing_retry_scheduled",
                    request_id=request.id,
                    attempt=request.processing_attempts,
                    error=exc.code,
                    delay_seconds=delay,
                )
                return ProcessResult(Outcome.RETRY, delay_seconds=delay, error_code=exc.code)
            await self._finish.error(request.id, exc.code)
            return ProcessResult(Outcome.FAILED, error_code=exc.code)
        await self._finish.done(request.id, classification, answer, from_cache=from_cache)
        return ProcessResult(Outcome.DONE)

    async def _start(self, request_id: UUID) -> tuple[Request | None, Outcome]:
        now = self._clock()
        async with self._uow() as uow:
            request = await uow.requests.get(request_id, for_update=True)
            if request is None:
                log_event("request_not_found", request_id=request_id)
                return None, Outcome.NOT_FOUND
            if request.is_final:
                # Already finished: do not pay for tokens twice.
                log_event("request_already_final", request_id=request_id, status=request.status)
                return None, Outcome.IGNORED
            request.start_processing(now)
            await uow.requests.save(request)
            await uow.events.add(
                RequestEvent(
                    request.id,
                    EventType.PROCESSING_STARTED,
                    Actor.WORKER,
                    now,
                    {"attempt": request.processing_attempts},
                )
            )
        log_event("processing_started", request_id=request.id, attempt=request.processing_attempts)
        return request, Outcome.DONE

    async def _run(self, request: Request) -> tuple[Classification, OperatorAnswer, bool]:
        state: TriageState = await self._graph.ainvoke({"request": request})
        return state["classification"], state["answer"], state["from_cache"]

    async def _prepare(self, request: Request) -> tuple[Prompt, Prompt, str]:
        async with self._uow() as uow:
            classify_prompt = await uow.prompts.latest(CLASSIFY_PROMPT)
            answer_prompt = await uow.prompts.latest(ANSWER_PROMPT)
            fingerprint = await uow.documents.fingerprint()
        if classify_prompt is None or answer_prompt is None:
            raise ModelCallError("prompt_missing", temporary=False, detail="run the prompt sync")
        key = cache_key(
            request,
            classify_prompt,
            answer_prompt,
            self._llm.model_name,
            self._embedder.model_name,
            fingerprint,
        )
        return classify_prompt, answer_prompt, key

    async def _node_cache(self, state: TriageState) -> TriageState:
        request = state["request"]
        classify_prompt, answer_prompt, key = await self._prepare(request)
        cached = await self._cache_get(request, key)
        prepared: TriageState = {"classify_prompt": classify_prompt, "answer_prompt": answer_prompt, "cache_key": key}
        if cached is None:
            return {**prepared, "from_cache": False}
        return {
            **prepared,
            "from_cache": True,
            "classification": cached.classification,
            "answer": cached.answer,
        }

    async def _node_classify(self, state: TriageState) -> TriageState:
        request = state["request"]
        classify_prompt = state["classify_prompt"]
        classification, _ = await self._call(
            request,
            InferenceStep.CLASSIFY,
            classify_prompt,
            lambda: self._llm.classify(classify_prompt, request.sender_type, request.message),
            response=lambda output: asdict(output),
        )
        return {"classification": classification}

    async def _node_search(self, state: TriageState) -> TriageState:
        request = state["request"]
        classification = state["classification"]
        query, _ = await self._call(
            request,
            InferenceStep.EMBED_QUERY,
            None,
            lambda: self._embedder.embed_query(request.message),
            response=lambda output: {"dimensions": len(output)},
        )
        async with self._uow() as uow:
            found = await uow.documents.search(
                query, DOC_TYPES_BY_REQUEST_TYPE[classification.request_type], SEARCH_LIMIT
            )
        chunks = [chunk for chunk in found if chunk.similarity >= MIN_SIMILARITY]
        return {"chunks": chunks}

    async def _node_answer(self, state: TriageState) -> TriageState:
        request = state["request"]
        classification = state["classification"]
        answer_prompt = state["answer_prompt"]
        key = state["cache_key"]
        chunks = state["chunks"]
        raw_answer, _ = await self._call(
            request,
            InferenceStep.ANSWER,
            answer_prompt,
            lambda: self._llm.answer(answer_prompt, build_answer_input(request, classification, chunks)),
            response=lambda output: asdict(output),
            sources=chunks,
        )
        answer = await self._sanitizer.postprocess_answer(raw_answer, has_sources=bool(chunks))
        await self._cache_set(request, key, CachedAnswer(classification, answer))
        return {"answer": answer, "from_cache": False}

    async def _call(
        self,
        request: Request,
        step: InferenceStep,
        prompt: Prompt | None,
        call: Callable[[], Awaitable[ModelResult[T]]],
        *,
        response: Callable[[T], dict[str, Any]],
        sources: Sequence[FoundChunk] = (),
    ) -> tuple[T, UUID]:
        try:
            result = await call()
        except ModelCallError as exc:
            record = exc.record if isinstance(exc.record, ModelCallRecord) else ModelCallRecord(model="unknown")
            inference = self._inference(request, step, prompt, record, InferenceStatus.FAILED)
            inference.error = exc.code if not exc.detail else f"{exc.code}: {exc.detail}"[:500]
            await self._record(inference, sources=())
            raise
        inference = self._inference(request, step, prompt, result.record, InferenceStatus.SUCCEEDED)
        inference.response = _jsonable(response(result.output))
        await self._record(inference, sources=sources)
        return result.output, inference.id

    def _inference(
        self,
        request: Request,
        step: InferenceStep,
        prompt: Prompt | None,
        record: ModelCallRecord,
        status: InferenceStatus,
    ) -> Inference:
        return Inference(
            request_id=request.id,
            step=step,
            attempt=request.processing_attempts,
            model=record.model,
            status=status,
            created_at=self._clock(),
            prompt_id=prompt.id if prompt else None,
            input_messages=record.input_messages,
            response=record.response,
            output_validation_retries=record.output_validation_retries,
            input_tokens=record.input_tokens,
            cached_input_tokens=record.cached_input_tokens,
            output_tokens=record.output_tokens,
            latency_ms=record.latency_ms,
        )

    async def _record(self, inference: Inference, *, sources: Sequence[FoundChunk]) -> None:
        async with self._uow() as uow:
            await uow.inferences.add(inference)
            if sources:
                await uow.inferences.add_sources(inference.id, sources)
            assert inference.request_id is not None
            await uow.events.add(
                RequestEvent(
                    inference.request_id,
                    EventType.INFERENCE_COMPLETED,
                    Actor.WORKER,
                    inference.created_at,
                    {
                        "step": inference.step.value,
                        "inference_id": str(inference.id),
                        "status": inference.status.value,
                        "model": inference.model,
                    },
                )
            )
        log_event(
            "inference_completed",
            request_id=inference.request_id,
            inference_id=inference.id,
            step=inference.step,
            status=inference.status,
            model=inference.model,
            attempt=inference.attempt,
            input_tokens=inference.input_tokens,
            cached_input_tokens=inference.cached_input_tokens,
            output_tokens=inference.output_tokens,
            latency_ms=inference.latency_ms,
            estimated_cost=inference.estimated_cost or 0,
            output_validation_retries=inference.output_validation_retries,
            error=inference.error,
        )

    async def _cache_get(self, request: Request, key: str) -> CachedAnswer | None:
        try:
            return await self._cache.get(key)
        except Exception as exc:  # the cache is an optimization, never a reason to fail
            log_event("cache_unavailable", request_id=request.id, error=type(exc).__name__)
            return None

    async def _cache_set(self, request: Request, key: str, value: CachedAnswer) -> None:
        try:
            await self._cache.set(key, value)
        except Exception as exc:
            log_event("cache_unavailable", request_id=request.id, error=type(exc).__name__)
