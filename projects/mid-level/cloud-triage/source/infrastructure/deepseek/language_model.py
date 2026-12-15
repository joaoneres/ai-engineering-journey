"""Language model calls with PydanticAI (DeepSeek, deepseek-flash).

Each call is an independent agent run: no conversation is carried over.
The output is validated by Pydantic; if it is invalid, PydanticAI asks the
model again up to `output_retries` times, then the call fails.
"""

import datetime as dt
import time
from typing import Literal

from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import RetryPromptPart
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.deepseek import DeepSeekProvider

from domain.events import Prompt
from domain.ports import ModelCallRecord, ModelResult
from domain.request import Classification, OperatorAnswer
from domain.values import RequestType, SenderType, Urgency
from infrastructure.model_errors import to_model_call_error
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


def deepseek_model(api_key: str, base_url: str, model_name: str, timeout_seconds: float) -> Model:
    # SDK retries are off: retries are decided by the worker, and each one is
    # recorded as a row in `inferences`.
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, max_retries=0, timeout=timeout_seconds)
    return OpenAIChatModel(model_name, provider=DeepSeekProvider(openai_client=client))


class PydanticAILanguageModel:
    def __init__(
        self,
        model: Model,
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
        agent = Agent(
            self._model,
            output_type=output_type,
            instructions=prompt.content,
            retries=self._output_retries,
            name=prompt.name,
        )
        started = time.perf_counter()
        try:
            if self._limits is not None:
                async with self._limits.concurrency("deepseek", self._max_concurrency):
                    result = await self._call(agent, user, max_tokens)
            else:
                result = await self._call(agent, user, max_tokens)
        except Exception as exc:
            record.latency_ms = int((time.perf_counter() - started) * 1000)
            error = to_model_call_error(exc, record)
            if error is None:
                raise
            raise error from exc
        record.latency_ms = int((time.perf_counter() - started) * 1000)
        usage = result.usage
        record.input_tokens = usage.input_tokens
        record.cached_input_tokens = usage.cache_read_tokens
        record.output_tokens = usage.output_tokens
        # Each time the output failed validation, PydanticAI sent a retry back
        # to the model (a RetryPromptPart, or a tool return marked "retried").
        record.output_validation_retries = sum(
            1
            for message in result.all_messages()
            for part in message.parts
            if isinstance(part, RetryPromptPart) or getattr(part, "outcome", None) == "retried"
        )
        record.response = result.output.model_dump(mode="json")
        return result.output, record

    async def _call(self, agent: Agent, user: str, max_tokens: int):  # type: ignore[no-untyped-def]
        return await agent.run(
            user,
            model_settings={
                "max_tokens": max_tokens,
                "timeout": self._timeout,
                "temperature": 0,
                "max_retries": 0,
            },
        )
