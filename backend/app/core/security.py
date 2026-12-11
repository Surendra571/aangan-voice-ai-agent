"""Security and PII handling utilities."""

import re


def normalize_phone_number(phone: str) -> str:
    """Strip formatting characters and validate basic E.164-like phone structure."""
    cleaned = re.sub(r"[\s\-()]", "", phone.strip())
    if not re.fullmatch(r"\+?\d{10,15}", cleaned):
        raise ValueError("Phone number must contain 10 to 15 digits with optional leading '+'.")
    return cleaned if cleaned.startswith("+") else f"+{cleaned}"


def mask_phone_number(phone: str) -> str:
    """Mask all but the last 4 digits of a phone number for safe display and logging."""
    if len(phone) <= 4:
        return "*" * len(phone)
    prefix = "+" if phone.startswith("+") else ""
    digits = phone[len(prefix):]
    if len(digits) <= 4:
        return f"{prefix}{'*' * len(digits)}"
    return f"{prefix}{'*' * (len(digits) - 4)}{digits[-4:]}"
