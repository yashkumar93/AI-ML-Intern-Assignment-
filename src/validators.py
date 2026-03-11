"""Validation and parsing helpers for candidate profile fields."""

import re
from typing import List


EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_PATTERN = re.compile(r"^\+?[0-9\-()\s]{7,20}$")


def valid_email(value: str) -> bool:
    """Validate email format with a conservative regex."""
    return bool(EMAIL_PATTERN.match(value.strip()))


def valid_phone(value: str) -> bool:
    """Validate phone-like values with optional country code and separators."""
    return bool(PHONE_PATTERN.match(value.strip()))


def valid_years_experience(value: str) -> bool:
    """Validate years of experience as a numeric value in expected bounds."""
    text = value.strip()
    try:
        years = float(text)
    except ValueError:
        return False
    return 0 <= years <= 60


def parse_tech_stack(value: str) -> List[str]:
    """Parse comma-separated technologies into a case-insensitive deduplicated list."""
    items = [chunk.strip() for chunk in value.split(",")]
    deduplicated: List[str] = []
    seen = set()
    for item in items:
        key = item.lower()
        if item and key not in seen:
            deduplicated.append(item)
            seen.add(key)
    return deduplicated
