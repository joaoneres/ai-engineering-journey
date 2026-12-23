"""Masks sensitive data before anything is stored or sent to a model.

Only data with a fixed format is detected: e-mail, CPF, card number and phone.
Order numbers, cities and dates stay. Names and street addresses written freely
are NOT detected (accepted limitation).
"""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
# 13 to 19 digits, optionally grouped by spaces or dashes. Checked with Luhn.
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
# Brazilian phones: optional +55, optional area code, 8 or 9 digits.
PHONE = re.compile(
    r"(?<![\w])(?:\+?55[\s-]?)?(?:\(?\d{2}\)?[\s-]?)?9?\d{4}[\s-]?\d{4}(?!\d)"
)

EMAIL_MASK = "[EMAIL]"
CPF_MASK = "[CPF]"
CARD_MASK = "[CARTAO]"
PHONE_MASK = "[TELEFONE]"


def _luhn_ok(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _mask_card(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    if 13 <= len(digits) <= 19 and _luhn_ok(digits):
        return CARD_MASK
    return match.group(0)


def _cpf_ok(digits: str) -> bool:
    if len(digits) != 11 or digits == digits[0] * 11:
        return False
    for size in (9, 10):
        total = sum(int(d) * (size + 1 - i) for i, d in enumerate(digits[:size]))
        check = (total * 10) % 11 % 10
        if check != int(digits[size]):
            return False
    return True


def _mask_cpf(match: re.Match[str]) -> str:
    text = match.group(0)
    # Written as 000.000.000-00 it is a CPF. Eleven digits in a row could be a
    # mobile phone, so they count as CPF only when the check digits match.
    if re.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", text) or _cpf_ok(re.sub(r"\D", "", text)):
        return CPF_MASK
    return text


def _mask_phone(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    # A phone has at least 10 digits with area code, or 8/9 without it but
    # written with a separator. Plain short numbers are order ids.
    if len(digits) >= 10:
        return PHONE_MASK
    if len(digits) in (8, 9) and re.search(r"[\s-]", match.group(0)):
        return PHONE_MASK
    return match.group(0)


def mask_sensitive(text: str) -> str:
    text = EMAIL.sub(EMAIL_MASK, text)
    text = CPF.sub(_mask_cpf, text)
    text = CARD.sub(_mask_card, text)
    text = PHONE.sub(_mask_phone, text)
    return text
