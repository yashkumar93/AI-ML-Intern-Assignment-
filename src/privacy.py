import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any


def _salt() -> str:
    return os.getenv("DATA_SALT", "change-me-in-production")


def hash_value(value: str) -> str:
    digest = hashlib.sha256(f"{_salt()}::{value}".encode("utf-8")).hexdigest()
    return digest


def mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    local, domain = email.split("@", maxsplit=1)
    if len(local) <= 2:
        local_masked = "*" * len(local)
    else:
        local_masked = local[0] + ("*" * (len(local) - 2)) + local[-1]
    return f"{local_masked}@{domain}"


def mask_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) <= 4:
        return "*" * len(digits)
    return ("*" * (len(digits) - 4)) + digits[-4:]


def anonymized_candidate_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "full_name": raw.get("full_name", ""),
        "email_masked": mask_email(raw.get("email", "")),
        "email_hash": hash_value(raw.get("email", "")),
        "phone_masked": mask_phone(raw.get("phone", "")),
        "phone_hash": hash_value(raw.get("phone", "")),
        "years_experience": raw.get("years_experience", ""),
        "desired_positions": raw.get("desired_positions", ""),
        "current_location": raw.get("current_location", ""),
        "tech_stack": raw.get("tech_stack", []),
        "technical_questions": raw.get("technical_questions", {}),
        "preferred_language": raw.get("preferred_language", "English"),
        "sentiment_summary": raw.get("sentiment_summary", {}),
    }


def append_jsonl(path: str, record: Dict[str, Any]) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
