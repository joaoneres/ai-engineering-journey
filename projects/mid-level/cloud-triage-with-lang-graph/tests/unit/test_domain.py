from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from domain.document import MAX_EMBEDDING_BATCH, batches, chunk_markdown
from domain.errors import InvalidInput, InvalidTransition
from domain.inference import estimate_cost
from domain.masking import mask_sensitive
from domain.request import Classification, OperatorAnswer, Request, validate_input
from domain.sanitizing import postprocess_answer, sanitize_input
from domain.values import DeliveryStatus, RequestStatus, RequestType, RetryFilter, SenderType
from domain.webhook import (
    MAX_DELAY_SECONDS,
    Outcome,
    WebhookDelivery,
    classify_outcome,
    retry_delay_seconds,
)

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)


# --- masking ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("me liga no (11) 98765-4321", "me liga no [TELEFONE]"),
        ("tel 11987654321 ok", "tel [TELEFONE] ok"),
        ("+55 11 98765-4321", "[TELEFONE]"),
        ("fixo 3232-1010", "fixo [TELEFONE]"),
        ("cpf 123.456.789-09", "cpf [CPF]"),
        ("cpf 12345678909", "cpf [CPF]"),
        ("email maria.silva@example.com.br", "email [EMAIL]"),
        ("cartao 4111 1111 1111 1111", "cartao [CARTAO]"),
        ("cartao 4111-1111-1111-1111", "cartao [CARTAO]"),
    ],
)
def test_masks_sensitive_data(text: str, expected: str) -> None:
    assert mask_sensitive(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "pedido 1234 em Campinas",
        "pedido 8870 deveria chegar em 02/12/2026",
        "volume 10, 300 kg",
        "pedido 12345678",  # 8 digits without separator: an order, not a phone
    ],
)
def test_keeps_order_city_and_date(text: str) -> None:
    assert mask_sensitive(text) == text


def test_card_like_number_failing_luhn_is_kept() -> None:
    assert mask_sensitive("lote 1234 5678 9012 3456") != "lote [CARTAO]"


# --- input validation and sanitizing ---------------------------------------


def test_validate_input_accepts_and_strips() -> None:
    assert validate_input("customer", "  oi  ") == (SenderType.CUSTOMER, "oi")


@pytest.mark.parametrize(
    ("sender", "message"),
    [("robot", "oi"), ("customer", ""), ("customer", "   "), ("customer", "x" * 2001)],
)
def test_validate_input_refuses(sender: str, message: str) -> None:
    with pytest.raises(InvalidInput):
        validate_input(sender, message)


def test_sanitize_masks_and_cleans_control_chars() -> None:
    sender, text = sanitize_input("partner", "pedido 1\x00  liga (11) 98765-4321")
    assert sender == SenderType.PARTNER
    assert text == "pedido 1 liga [TELEFONE]"


def test_postprocess_forces_human_without_sources_and_masks_echo() -> None:
    answer = postprocess_answer(OperatorAnswer("cliente maria@x.com", "ligar", False), has_sources=False)
    assert answer.needs_human is True
    assert "[EMAIL]" in answer.summary


# --- request lifecycle ------------------------------------------------------


def _request() -> Request:
    return Request.receive(SenderType.CUSTOMER, "pedido 1", NOW)


def test_request_happy_path() -> None:
    r = _request()
    assert r.status == RequestStatus.RECEIVED
    r.start_processing(NOW)
    assert r.status == RequestStatus.PROCESSING and r.processing_attempts == 1
    r.complete(Classification(RequestType.PICKUP), OperatorAnswer("a", "b", False), NOW)
    assert r.status == RequestStatus.DONE and r.is_final


def test_final_request_cannot_restart() -> None:
    r = _request()
    r.start_processing(NOW)
    r.fail("model_timeout", NOW)
    with pytest.raises(InvalidTransition):
        r.start_processing(NOW)


def test_processing_attempts_and_backoff_grow() -> None:
    r = _request()
    r.start_processing(NOW)
    first = r.next_processing_delay()
    r.start_processing(NOW)
    second = r.next_processing_delay()
    assert second > first
    assert r.can_retry_processing
    r.start_processing(NOW)
    assert not r.can_retry_processing  # 3 attempts


def test_request_is_stale_after_ten_minutes() -> None:
    r = _request()
    assert not r.is_stale(NOW + timedelta(minutes=9))
    assert r.is_stale(NOW + timedelta(minutes=11))


# --- webhook policy ---------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "outcome"),
    [
        (200, Outcome.SUCCESS),
        (204, Outcome.SUCCESS),
        (None, Outcome.RETRY),
        (500, Outcome.RETRY),
        (503, Outcome.RETRY),
        (408, Outcome.RETRY),
        (429, Outcome.RETRY),
        (400, Outcome.FAIL),
        (404, Outcome.FAIL),
        (410, Outcome.FAIL),
    ],
)
def test_classify_outcome(status: int | None, outcome: Outcome) -> None:
    assert classify_outcome(status) == outcome


def test_delays_follow_schedule_without_jitter() -> None:
    assert [retry_delay_seconds(n) for n in (1, 2, 3, 4)] == [30, 120, 300, 900]


def test_jitter_is_about_twenty_percent() -> None:
    assert retry_delay_seconds(1, jitter=1.0) == 36
    assert retry_delay_seconds(1, jitter=-1.0) == 24


def test_retry_after_wins_when_longer_and_is_capped() -> None:
    assert retry_delay_seconds(1, retry_after=100) == 100
    assert retry_delay_seconds(1, retry_after=5) == 30
    assert retry_delay_seconds(4, jitter=1.0) == MAX_DELAY_SECONDS
    assert retry_delay_seconds(2, retry_after=5000) == MAX_DELAY_SECONDS


def test_delivery_exhausts_after_five_attempts() -> None:
    d = WebhookDelivery.create(uuid4(), "https://x", NOW)
    for expected_more in (True, True, True, True, False):
        d.begin_attempt(NOW)
        assert d.fail_temporarily(503, "http 503", NOW, 30) is expected_more
    assert d.status == DeliveryStatus.EXHAUSTED and d.attempt_count == 5


def test_manual_retry_resets_and_marks_trigger() -> None:
    d = WebhookDelivery.create(uuid4(), "https://x", NOW)
    d.begin_attempt(NOW)
    d.fail_permanently(404, "http 404")
    assert d.selected_by(RetryFilter.FAILED) and not d.selected_by(RetryFilter.PENDING)
    d.reset_for_manual_retry(NOW)
    assert d.status == DeliveryStatus.PENDING and d.attempt_count == 0 and d.manual_retry_count == 1
    _, trigger = d.begin_attempt(NOW)
    assert trigger.value == "manual"


def test_succeeded_delivery_is_never_resent() -> None:
    d = WebhookDelivery.create(uuid4(), "https://x", NOW)
    d.begin_attempt(NOW)
    d.succeed(200, NOW)
    assert not d.selected_by(RetryFilter.FAILED) and not d.selected_by(RetryFilter.PENDING)
    with pytest.raises(InvalidTransition):
        d.reset_for_manual_retry(NOW)


# --- cost -------------------------------------------------------------------


def test_cost_off_peak_with_cache() -> None:
    monday_off_peak = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)
    cost = estimate_cost(
        "deepseek-flash", input_tokens=1_000_000, cached_input_tokens=0, output_tokens=1_000_000, at=monday_off_peak
    )
    assert cost == Decimal("0.75")
    cached = estimate_cost(
        "deepseek-flash", input_tokens=1_000_000, cached_input_tokens=1_000_000, output_tokens=0, at=monday_off_peak
    )
    assert cached == Decimal("0.003")


def test_cost_doubles_in_deepseek_peak_on_weekdays_only() -> None:
    peak = datetime(2026, 12, 14, 7, 0, tzinfo=UTC)
    saturday = datetime(2026, 12, 19, 7, 0, tzinfo=UTC)
    kwargs = dict(input_tokens=1_000_000, cached_input_tokens=0, output_tokens=0)
    assert estimate_cost("deepseek-flash", at=peak, **kwargs) == Decimal("0.30")
    assert estimate_cost("deepseek-flash", at=saturday, **kwargs) == Decimal("0.15")


def test_embedding_cost_and_unknown_model() -> None:
    assert estimate_cost(
        "text-embedding-3-small", input_tokens=1_000_000, cached_input_tokens=0, output_tokens=0, at=NOW
    ) == Decimal("0.02")
    assert estimate_cost("fake", input_tokens=1, cached_input_tokens=0, output_tokens=0, at=NOW) is None


# --- chunking ---------------------------------------------------------------


def test_chunks_by_section_and_skips_intro() -> None:
    body = "# Regras\n\nNota.\n\n## A\nregra a\n\n## B\nregra b"
    chunks = chunk_markdown("Regras de coleta", body)
    assert chunks == ["Regras de coleta\n## A\nregra a", "Regras de coleta\n## B\nregra b"]


def test_long_section_is_split_by_paragraph() -> None:
    body = "## Longa\n" + "\n\n".join("p" * 600 for _ in range(4))
    assert len(chunk_markdown("T", body)) > 1


def test_batches_respect_embedding_limit() -> None:
    items = [str(n) for n in range(MAX_EMBEDDING_BATCH * 2 + 1)]
    assert [len(b) for b in batches(items)] == [2048, 2048, 1]
