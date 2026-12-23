"""Language model calls with LangChain (DeepSeek, deepseek-flash).

Each call is independent: no conversation is carried over.
LangChain asks the model for a tool call matching the Pydantic schema. If the
JSON is invalid, the validation error is sent back to the model up to
`output_retries` times, then the call fails.
"""

import datetime as dt
import time
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from domain.events import Prompt
from domain.ports import ModelCallRecord, ModelResult
from domain.request import Classification, OperatorAnswer
from domain.values import RequestType, SenderType, Urgency
from infrastructure.model_errors import InvalidStructuredOutput, to_model_call_error
from infrastructure.redis.limits import RedisLimits


class ClassificationOutput(BaseModel):
    request_type: Literal["pickup", "delivery", "incident", "other"]
    order_id: str | None = Field(default=None, description="Número do pedido, se aparecer na mensagem")
    city: str | None = Field(default=None, description="Cidade, se aparecer na mensagem")
    date: dt.date | None = Field(default=None, description="Data citada na mensagem, se houver (AAAA-MM-DD)")
    urgency: Literal["low", "medium", "high"] | None = None


class AnswerOutput(BaseModel):
    summary: str = Field(description="O que o remetente quer, em uma frase")
    suggested_action: str = Field(description="O que o operador deve fazer")
    needs_human: bool = Field(description="true se faltar informação ou nenhuma regra servir")


def deepseek_model(api_key: str, base_url: str, model_name: str, timeout_seconds: float) -> ChatOpenAI:
    # HTTP retries are off: those retries are decided by the worker, and each one is
    # recorded as a row in `inferences`. Schema retries are separate (output_retries).
    return ChatOpenAI(
        model=model_name,
        api_key=api_key,
        base_url=base_url,
        timeout=timeout_seconds,
        max_retries=0,
        temperature=0,
        use_responses_api=False,
    )


class LangChainLanguageModel:
    def __init__(
        self,
        model: BaseChatModel,
        model_name: str,
        *,
        limits: RedisLimits | None,
        max_concurrency: int,
        timeout_seconds: float,
        classify_max_tokens: int,
        answer_max_tokens: int,
        output_retries: int,
    ) -> None:
        self._model = model
        self.model_name = model_name
        self._limits = limits
        self._max_concurrency = max_concurrency
        self._timeout = timeout_seconds
        self._classify_max_tokens = classify_max_tokens
        self._answer_max_tokens = answer_max_tokens
        self._output_retries = output_retries

    async def classify(
        self, prompt: Prompt, sender_type: SenderType, message: str
    ) -> ModelResult[Classification]:
        user = f"Remetente: {sender_type.value}\nMensagem: {message}"
        output, record = await self._run(prompt, user, ClassificationOutput, self._classify_max_tokens)
        assert isinstance(output, ClassificationOutput)
        return ModelResult(
            Classification(
                request_type=RequestType(output.request_type),
                order_id=(output.order_id or "").strip() or None,
                city=(output.city or "").strip() or None,
                date=output.date,
                urgency=Urgency(output.urgency) if output.urgency else None,
            ),
            record,
        )

    async def answer(self, prompt: Prompt, user_content: str) -> ModelResult[OperatorAnswer]:
        output, record = await self._run(prompt, user_content, AnswerOutput, self._answer_max_tokens)
        assert isinstance(output, AnswerOutput)
        return ModelResult(OperatorAnswer(output.summary, output.suggested_action, output.needs_human), record)

    async def _run(
        self, prompt: Prompt, user: str, output_type: type[BaseModel], max_tokens: int
    ) -> tuple[BaseModel, ModelCallRecord]:
        record = ModelCallRecord(
            model=self.model_name,
            input_messages=[
                {"role": "system", "content": prompt.content, "prompt": prompt.label},
                {"role": "user", "content": user},
            ],
        )
        model = self._model
        if "max_tokens" in type(model).model_fields:
            model = model.model_copy(update={"max_tokens": max_tokens, "timeout": self._timeout})
        structured = model.with_structured_output(output_type, include_raw=True)
        messages: list = [SystemMessage(content=prompt.content), HumanMessage(content=user)]
        started = time.perf_counter()
        try:
            if self._limits is not None:
                async with self._limits.concurrency("deepseek", self._max_concurrency):
                    output, raw, retries = await self._call(structured, messages)
            else:
                output, raw, retries = await self._call(structured, messages)
        except Exception as exc:
            record.latency_ms = int((time.perf_counter() - started) * 1000)
            error = to_model_call_error(exc, record)
            if error is None:
                raise
            raise error from exc
        record.latency_ms = int((time.perf_counter() - started) * 1000)
        usage = raw.usage_metadata or {}
        details = usage.get("input_token_details") or {}
        record.input_tokens = int(usage.get("input_tokens") or 0)
        record.cached_input_tokens = int(details.get("cache_read") or 0)
        record.output_tokens = int(usage.get("output_tokens") or 0)
        record.output_validation_retries = retries
        record.response = output.model_dump(mode="json")
        return output, record

    async def _call(self, structured, messages: list) -> tuple[BaseModel, AIMessage, int]:  # type: ignore[no-untyped-def]
        retries = 0
        while True:
            result = await structured.ainvoke(messages)
            parsed = result["parsed"]
            if result["parsing_error"] is None and isinstance(parsed, BaseModel):
                raw = result["raw"]
                assert isinstance(raw, AIMessage)
                return parsed, raw, retries
            retries += 1
            if retries > self._output_retries:
                raise InvalidStructuredOutput(str(result["parsing_error"]))
            messages = [
                *messages,
                result["raw"],
                HumanMessage(content=f"A saída não passou na validação: {result['parsing_error']}"),
            ]
