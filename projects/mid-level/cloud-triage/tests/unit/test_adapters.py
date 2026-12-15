import hashlib
import hmac
import json
from uuid import uuid4

import httpx
import pytest
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, RetryPromptPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from domain.errors import ModelCallError
from domain.events import Prompt
from domain.values import RequestType, SenderType
from infrastructure.deepseek.fake import fake_classify, fake_language_model
from infrastructure.deepseek.language_model import PydanticAILanguageModel
from infrastructure.openai.embedding_model import PydanticAIEmbeddingModel
from infrastructure.openai.fake import FakeEmbeddingModel, hashed_vector
from infrastructure.webhook.sender import HttpWebhookSender, parse_retry_after
from interfaces.serverless.handler import handler

PROMPT = Prompt("classify", 1, "classifique")


def _llm(model) -> PydanticAILanguageModel:  # type: ignore[no-untyped-def]
    return PydanticAILanguageModel(
        model,
        "deepseek-flash",
        limits=None,
        max_concurrency=1,
        timeout_seconds=60,
        classify_max_tokens=300,
        answer_max_tokens=700,
        output_retries=2,
    )


# --- language model ---------------------------------------------------------


async def test_classify_returns_validated_output_and_usage() -> None:
    llm = _llm(TestModel(custom_output_args={"request_type": "pickup", "order_id": " 1234 ", "city": "Campinas"}))
    result = await llm.classify(PROMPT, SenderType.CUSTOMER, "pedido 1234")
    assert result.output.request_type == RequestType.PICKUP
    assert result.output.order_id == "1234"
    assert result.record.input_tokens > 0
    assert result.record.input_messages[0]["prompt"] == "classify_v1"


async def test_invalid_output_is_corrected_then_counted() -> None:
    calls = {"n": 0}

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        calls["n"] += 1
        args = {"request_type": "banana"} if calls["n"] == 1 else {"request_type": "incident"}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    result = await _llm(FunctionModel(respond)).classify(PROMPT, SenderType.CUSTOMER, "x")
    assert result.output.request_type == RequestType.INCIDENT
    assert result.record.output_validation_retries == 1


async def test_output_still_invalid_becomes_permanent_error() -> None:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"request_type": "banana"})])

    with pytest.raises(ModelCallError) as info:
        await _llm(FunctionModel(respond)).classify(PROMPT, SenderType.CUSTOMER, "x")
    assert info.value.code == "invalid_model_output" and info.value.temporary is False


@pytest.mark.parametrize(("status", "temporary"), [(503, True), (429, True), (400, False), (401, False)])
async def test_http_errors_are_mapped(status: int, temporary: bool) -> None:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ModelHTTPError(status_code=status, model_name="deepseek-flash", body="x")

    with pytest.raises(ModelCallError) as info:
        await _llm(FunctionModel(respond)).classify(PROMPT, SenderType.CUSTOMER, "x")
    assert info.value.temporary is temporary
    assert info.value.record is not None


async def test_timeout_is_temporary() -> None:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise TimeoutError()

    with pytest.raises(ModelCallError) as info:
        await _llm(FunctionModel(respond)).classify(PROMPT, SenderType.CUSTOMER, "x")
    assert info.value.code == "model_timeout" and info.value.temporary


async def test_fake_language_model_goes_through_pydantic_ai() -> None:
    llm = _llm(fake_language_model())
    result = await llm.classify(PROMPT, SenderType.CUSTOMER, "Recebi o pedido 7710 quebrado em Santos")
    assert result.output.request_type == RequestType.INCIDENT
    answer = await llm.answer(Prompt("answer", 1, "r"), "Classificação: {}\nNenhum trecho das regras internas foi encontrado.")
    assert answer.output.needs_human is True and answer.output.summary.startswith("[simulado]")


def test_fake_classifier_rules() -> None:
    got = fake_classify("Pedido 8870 deveria ter chegado em 02/12/2026 em Curitiba, urgente")
    assert got == {
        "request_type": "delivery",
        "order_id": "8870",
        "city": "Curitiba",
        "date": "2026-12-02",
        "urgency": "high",
    }


# --- embeddings -------------------------------------------------------------


async def test_embedding_adapter_with_fake_model() -> None:
    embedder = PydanticAIEmbeddingModel(
        FakeEmbeddingModel(1536), "fake-embedding", limits=None, max_rpm=1, max_tpm=1, dimensions=1536
    )
    query = await embedder.embed_query("coleta não realizada")
    docs = await embedder.embed_documents(["a coleta", "b entrega"])
    assert len(query.output) == 1536 and len(docs.output) == 2
    assert query.record.input_tokens > 0


def test_hashed_vectors_bring_shared_words_closer() -> None:
    def cos(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b, strict=True))

    q = hashed_vector("coleta não realizada no pedido", 1536)
    near = hashed_vector("Regras de coleta: coleta não realizada", 1536)
    far = hashed_vector("Política de entrega e prazos", 1536)
    assert cos(q, near) > cos(q, far)


# --- webhook sender ---------------------------------------------------------


async def test_sender_signs_body_and_reads_retry_after() -> None:
    seen = {}

    def handle(request: httpx.Request) -> httpx.Response:
        seen["headers"] = request.headers
        seen["body"] = request.content
        return httpx.Response(503, headers={"Retry-After": "120"})

    sender = HttpWebhookSender("segredo", httpx.AsyncClient(transport=httpx.MockTransport(handle)))
    delivery_id = uuid4()
    result = await sender.send("https://x/webhook", delivery_id=delivery_id, attempt=2, payload={"a": 1})
    assert result.http_status == 503 and result.retry_after_seconds == 120
    headers = seen["headers"]
    assert headers["x-cloud-triage-delivery-id"] == str(delivery_id)
    assert headers["x-cloud-triage-attempt"] == "2"
    expected = hmac.new(b"segredo", headers["x-cloud-triage-timestamp"].encode() + b"." + seen["body"], hashlib.sha256)
    assert headers["x-cloud-triage-signature"] == "sha256=" + expected.hexdigest()
    assert json.loads(seen["body"]) == {"a": 1}


async def test_sender_reports_timeout_and_connection_errors() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    for handle, error in ((timeout, "timeout"), (refused, "connection")):
        sender = HttpWebhookSender("s", httpx.AsyncClient(transport=httpx.MockTransport(handle)))
        result = await sender.send("https://x", delivery_id=uuid4(), attempt=1, payload={})
        assert result.http_status is None and result.error.startswith(error)


def test_parse_retry_after() -> None:
    assert parse_retry_after("30") == 30
    assert parse_retry_after(None) is None
    assert parse_retry_after("garbage") is None
    assert parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0


# --- serverless function ----------------------------------------------------


def test_serverless_sanitizes_and_refuses() -> None:
    ok = handler({"operation": "sanitize_input", "sender_type": "customer", "message": "cpf 123.456.789-09"})
    assert ok == {"ok": True, "sender_type": "customer", "message": "cpf [CPF]"}
    bad = handler({"operation": "sanitize_input", "sender_type": "x", "message": ""})
    assert bad["ok"] is False and len(bad["errors"]) == 2


def test_serverless_postprocesses_answer() -> None:
    out = handler(
        {
            "operation": "postprocess_answer",
            "has_sources": False,
            "answer": {"summary": "s", "suggested_action": "a", "needs_human": False},
        }
    )
    assert out["answer"]["needs_human"] is True
    assert handler({"operation": "nope"})["ok"] is False
