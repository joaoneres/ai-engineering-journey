"""Quality check with the fictitious sample messages.

Runs the `classify` prompt on each sample and compares it with what the
sample expects. The report is saved as a file by the caller.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from domain.errors import ModelCallError
from domain.masking import mask_sensitive
from domain.ports import LanguageModel, UnitOfWorkFactory
from domain.values import SenderType


@dataclass(frozen=True)
class Sample:
    id: str
    sender_type: SenderType
    message: str
    expected_request_type: str
    expected: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationReport:
    environment: str
    model: str
    prompt: str
    started_at: str
    total: int = 0
    type_correct: int = 0
    fields_checked: int = 0
    fields_correct: int = 0
    errors: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    results: list[dict[str, Any]] = field(default_factory=list)

    @property
    def type_accuracy(self) -> float:
        return self.type_correct / self.total if self.total else 0.0

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["type_accuracy"] = round(self.type_accuracy, 3)
        data["field_accuracy"] = round(self.fields_correct / self.fields_checked, 3) if self.fields_checked else None
        return data


def _same(expected: Any, actual: Any) -> bool:
    if expected is None:
        return actual is None
    return str(expected).strip().lower() == str(actual or "").strip().lower()


class Evaluate:
    def __init__(self, uow: UnitOfWorkFactory, llm: LanguageModel, environment: str) -> None:
        self._uow = uow
        self._llm = llm
        self._environment = environment

    async def execute(self, samples: list[Sample], now: datetime) -> EvaluationReport:
        async with self._uow() as uow:
            prompt = await uow.prompts.latest("classify")
        if prompt is None:
            raise RuntimeError("prompt classify not found: run the prompt sync first")
        report = EvaluationReport(self._environment, self._llm.model_name, prompt.label, now.isoformat())
        for sample in samples:
            report.total += 1
            try:
                result = await self._llm.classify(prompt, sample.sender_type, mask_sensitive(sample.message))
            except ModelCallError as exc:
                report.errors += 1
                report.results.append({"id": sample.id, "error": exc.code})
                continue
            got = result.output
            report.input_tokens += result.record.input_tokens
            report.output_tokens += result.record.output_tokens
            type_ok = got.request_type.value == sample.expected_request_type
            report.type_correct += int(type_ok)
            actual = {
                "order_id": got.order_id,
                "city": got.city,
                "date": got.date.isoformat() if got.date else None,
                "urgency": got.urgency.value if got.urgency else None,
            }
            field_results = {}
            for name, expected in sample.expected.items():
                ok = _same(expected, actual.get(name))
                report.fields_checked += 1
                report.fields_correct += int(ok)
                field_results[name] = {"expected": expected, "got": actual.get(name), "ok": ok}
            report.results.append(
                {
                    "id": sample.id,
                    "expected_request_type": sample.expected_request_type,
                    "got_request_type": got.request_type.value,
                    "type_ok": type_ok,
                    "fields": field_results,
                }
            )
        return report
