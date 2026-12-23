"""Validation, prompt cleanup and answer post-processing.

Pure functions, so the same code runs in-process or inside the serverless
function (interfaces/serverless).
"""

import re

from domain.masking import mask_sensitive
from domain.request import OperatorAnswer, validate_input
from domain.values import SenderType

MAX_SUMMARY_CHARS = 300
MAX_ACTION_CHARS = 600
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(text: str) -> str:
    text = CONTROL_CHARS.sub("", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def sanitize_input(sender_type: str, message: str) -> tuple[SenderType, str]:
    sender, text = validate_input(sender_type, message)
    return sender, mask_sensitive(clean_text(text))


def _cap(text: str, limit: int) -> str:
    text = clean_text(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def postprocess_answer(answer: OperatorAnswer, *, has_sources: bool) -> OperatorAnswer:
    """Caps lengths, masks anything sensitive the model echoed, and forces
    `needs_human` when no internal rule was found."""
    return OperatorAnswer(
        summary=mask_sensitive(_cap(answer.summary, MAX_SUMMARY_CHARS)),
        suggested_action=mask_sensitive(_cap(answer.suggested_action, MAX_ACTION_CHARS)),
        needs_human=answer.needs_human or not has_sources,
    )
