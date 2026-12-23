"""Simulated language model for local runs without a DeepSeek key.

Only allowed with ENVIRONMENT=local and MODEL_MODE=fake. It goes through the
same LangChain structured-output call as the real model, but answers with
simple keyword rules. Every answer starts with "[simulado]".
"""

import re
import unicodedata
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

FAKE_MODEL_NAME = "fake-deepseek"

CITIES = (
    "São Paulo", "Campinas", "Rio de Janeiro", "Belo Horizonte", "Curitiba", "Porto Alegre",
    "Recife", "Salvador", "Fortaleza", "Brasília", "Santos", "Sorocaba", "Ribeirão Preto",
    "Jundiaí", "Goiânia", "Florianópolis",
)
KEYWORDS = (
    ("incident", ("avaria", "quebrad", "danificad", "extravi", "roubad", "perdid", "recus", "violad", "molhad", "amassad")),
    ("pickup", ("colet", "retirada", "retirar", "buscar o pacote", "buscar a carga")),
    ("delivery", ("entreg", "prazo", "atras", "rastre", "endereco", "chegou", "chegad", "chegar")),
)


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def _first_user_text(messages: list[BaseMessage]) -> str:
    for message in messages:
        if isinstance(message, HumanMessage) and isinstance(message.content, str):
            return message.content
    return ""


def fake_classify(text: str) -> dict[str, Any]:
    plain = _plain(text)
    request_type = "other"
    for name, words in KEYWORDS:
        if any(word in plain for word in words):
            request_type = name
            break
    order = re.search(r"pedido\s*(?:n[ºo°.]*\s*)?#?\s*(\d{3,})", plain)
    city = next((c for c in CITIES if _plain(c) in plain), None)
    found_date = re.search(r"\b(\d{2})/(\d{2})/(\d{4})\b", text)
    if any(word in plain for word in ("urgente", "urgencia", "imediat", "hoje")):
        urgency = "high"
    elif any(word in plain for word in ("atras", "ainda nao", "aguardando")):
        urgency = "medium"
    else:
        urgency = "low"
    return {
        "request_type": request_type,
        "order_id": order.group(1) if order else None,
        "city": city,
        "date": f"{found_date.group(3)}-{found_date.group(2)}-{found_date.group(1)}" if found_date else None,
        "urgency": urgency,
    }


def fake_answer(text: str) -> dict[str, Any]:
    kind = re.search(r'"request_type": "(\w+)"', text)
    order = re.search(r'"order_id": "([^"]+)"', text)
    first_rule = re.search(r"^\[1\] \(\w+\) (.+?)$\n(.+?)$", text, re.MULTILINE)
    no_rules = "Nenhum trecho das regras internas foi encontrado." in text
    subject = f"pedido {order.group(1)}" if order else "pedido não informado"
    if first_rule and not no_rules:
        action = f"[simulado] Seguir a regra interna: {first_rule.group(2).lstrip('# ').strip()}"
    else:
        action = "[simulado] Nenhuma regra interna se aplica: encaminhar para um operador."
    return {
        "summary": f"[simulado] Solicitação do tipo {kind.group(1) if kind else 'other'} sobre o {subject}.",
        "suggested_action": action,
        "needs_human": no_rules,
    }


class KeywordChatModel(BaseChatModel):
    """Chat model that answers the structured-output tool call from keyword rules."""

    @property
    def _llm_type(self) -> str:
        return "fake-deepseek"

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):  # type: ignore[no-untyped-def]
        formatted = [convert_to_openai_tool(tool) for tool in tools]
        return self.bind(tools=formatted, tool_choice=tool_choice, **kwargs)

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:  # type: ignore[no-untyped-def]
        tool = kwargs["tools"][0]["function"]
        text = _first_user_text(messages)
        properties = tool["parameters"].get("properties", {})
        args = fake_classify(text) if "request_type" in properties else fake_answer(text)
        message = AIMessage(
            content="",
            tool_calls=[{"name": tool["name"], "args": args, "id": "fake-call", "type": "tool_call"}],
            usage_metadata={"input_tokens": max(len(text) // 4, 1), "output_tokens": 20, "total_tokens": 21},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


def fake_language_model() -> KeywordChatModel:
    return KeywordChatModel()
