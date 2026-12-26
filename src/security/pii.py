"""PII detection, masking, pseudonymization, and formula-safe CSV export helpers."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import os
import re
from typing import Any, Iterable, Literal

import pandas as pd

# Direct PII attributes — always dropped or strongly masked in API/CSV outputs
DIRECT_PII_FIELDS: frozenset[str] = frozenset(
    {
        "email",
        "email_address",
        "phone",
        "phone_number",
        "mobile",
        "mobile_number",
        "contact_number",
        "full_name",
        "first_name",
        "last_name",
        "customer_name",
        "rider_name",
        "address",
        "home_address",
        "delivery_address",
        "street",
        "postal_code",
        "zip_code",
        "pincode",
        "ssn",
        "aadhaar",
        "aadhaar_number",
        "pan",
        "pan_number",
        "passport",
        "dob",
        "date_of_birth",
        "ip_address",
        "credit_card",
        "card_number",
        "bank_account",
        "password",
        "password_hash",
    }
)

# Pseudonymous individual identifiers — dropped/pseudonymized in exports & dashboards
PSEUDONYMOUS_ID_FIELDS: frozenset[str] = frozenset(
    {
        "customer_id",
        "rider_id",
        "user_id",
        "device_id",
        "account_id",
    }
)

_ALL_SENSITIVE_FIELDS = DIRECT_PII_FIELDS | PSEUDONYMOUS_ID_FIELDS
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-])([A-Za-z0-9._%+-]*)(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")

PIIMode = Literal["drop", "mask", "pseudonymize"]


def find_pii_columns(columns: Iterable[str], *, include_pseudonymous: bool = True) -> list[str]:
    """Identify column/key names that represent direct or pseudonymous PII."""
    targets = _ALL_SENSITIVE_FIELDS if include_pseudonymous else DIRECT_PII_FIELDS
    return [col for col in columns if col.strip().lower() in targets]


def mask_email(value: str | None) -> str | None:
    """Mask email local part while retaining domain (e.g., `r***@example.com`)."""
    if value is None:
        return None
    s = str(value).strip()
    if "@" not in s:
        return mask_generic(s)
    local, domain = s.split("@", 1)
    if not local:
        return f"***@{domain}"
    return f"{local[0]}***@{domain}"


def mask_phone(value: str | None) -> str | None:
    """Mask phone number keeping only last 4 digits (e.g., `******3210`)."""
    if value is None:
        return None
    digits = re.sub(r"\D", "", str(value))
    if len(digits) <= 4:
        return "****"
    return "*" * (len(digits) - 4) + digits[-4:]


def mask_identifier(value: str | None, *, visible_prefix: int = 2, visible_suffix: int = 2) -> str | None:
    """Mask an identifier such as `customer_id` or `rider_id` (e.g., `CU***42`)."""
    if value is None:
        return None
    s = str(value).strip()
    if len(s) <= visible_prefix + visible_suffix:
        return "***"
    return f"{s[:visible_prefix]}***{s[-visible_suffix:]}"


def mask_generic(value: Any) -> str | None:
    """Generic masking fallback for arbitrary PII values."""
    if value is None:
        return None
    s = str(value).strip()
    if len(s) <= 2:
        return "***"
    return f"{s[0]}{'*' * min(len(s) - 1, 6)}"


def mask_pii_text(text: str) -> str:
    """Redact inline email addresses inside free-text strings."""
    return _EMAIL_RE.sub(lambda m: f"{m.group(1)}***{m.group(3)}", text)


def pseudonymize_id(value: str | None, *, salt: str | None = None, length: int = 12) -> str | None:
    """Deterministically pseudonymize an ID using HMAC-SHA256.

    Loads `PII_HASH_SALT` from environment when `salt` is omitted.
    """
    if value is None:
        return None
    effective_salt = salt if salt is not None else os.getenv("PII_HASH_SALT")
    if not effective_salt:
        raise ValueError(
            "PII_HASH_SALT environment variable is required for keyed HMAC pseudonymization."
        )
    digest = hmac.new(
        effective_salt.encode("utf-8"),
        str(value).strip().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"ps_{digest[:length]}"


def _mask_by_field(field_name: str, value: Any) -> Any:
    key = field_name.strip().lower()
    if value is None:
        return None
    if "email" in key:
        return mask_email(str(value))
    if any(tok in key for tok in ("phone", "mobile", "contact")):
        return mask_phone(str(value))
    if key in PSEUDONYMOUS_ID_FIELDS:
        return mask_identifier(str(value))
    return mask_generic(value)


def sanitize_record(
    record: dict[str, Any],
    *,
    mode: PIIMode = "drop",
    salt: str | None = None,
) -> dict[str, Any]:
    """Remove, mask, or pseudonymize PII fields inside a single JSON/dict record."""
    cleaned: dict[str, Any] = {}
    for key, val in record.items():
        lk = key.strip().lower()
        if lk in _ALL_SENSITIVE_FIELDS:
            if mode == "drop":
                continue
            if mode == "pseudonymize" and lk in PSEUDONYMOUS_ID_FIELDS:
                cleaned[key] = pseudonymize_id(None if val is None else str(val), salt=salt)
            else:
                cleaned[key] = _mask_by_field(key, val)
        else:
            cleaned[key] = val
    return cleaned


def sanitize_records(
    records: list[dict[str, Any]],
    *,
    mode: PIIMode = "drop",
    salt: str | None = None,
) -> list[dict[str, Any]]:
    """Sanitize a list of dictionaries for safe API response or CSV export."""
    return [sanitize_record(r, mode=mode, salt=salt) for r in records]


def sanitize_dataframe(
    df: pd.DataFrame,
    *,
    mode: PIIMode = "drop",
    salt: str | None = None,
) -> pd.DataFrame:
    """Drop, mask, or pseudonymize PII columns on a copy of a DataFrame."""
    out = df.copy()
    pii_cols = find_pii_columns(out.columns, include_pseudonymous=True)
    for col in pii_cols:
        lk = col.strip().lower()
        if mode == "drop":
            out = out.drop(columns=[col])
        elif mode == "pseudonymize" and lk in PSEUDONYMOUS_ID_FIELDS:
            out[col] = out[col].map(
                lambda v: None if pd.isna(v) else pseudonymize_id(str(v), salt=salt)
            )
        else:
            out[col] = out[col].map(lambda v, c=col: None if pd.isna(v) else _mask_by_field(c, v))
    return out


def neutralize_csv_cell(value: Any) -> Any:
    """Neutralize CSV/spreadsheet formula injection on string values.

    Preserves native numeric values (e.g. negative KPIs like `-21.52`) while
    prefixing dangerous string payloads starting with `=`, `+`, `-`, `@`, `\\t`, `\\r`.
    """
    if value is None or isinstance(value, (bool, int, float)):
        return value
    text = str(value)
    if text and text.startswith(_CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def dataframe_to_safe_csv(
    df: pd.DataFrame,
    *,
    pii_mode: PIIMode = "drop",
    salt: str | None = None,
) -> str:
    """Serialize a DataFrame to PII-sanitized, formula-safe CSV text."""
    sanitized = sanitize_dataframe(df, mode=pii_mode, salt=salt)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([neutralize_csv_cell(str(c)) for c in sanitized.columns])
    for row in sanitized.itertuples(index=False, name=None):
        cleaned_row = [
            "" if pd.isna(v) else neutralize_csv_cell(v)
            for v in row
        ]
        writer.writerow(cleaned_row)
    return buffer.getvalue()


def rows_to_safe_csv(
    rows: list[dict[str, Any]],
    *,
    pii_mode: PIIMode = "drop",
    salt: str | None = None,
) -> str:
    """Serialize dict rows to PII-sanitized, formula-safe CSV text."""
    if not rows:
        return ""
    return dataframe_to_safe_csv(pd.DataFrame(rows), pii_mode=pii_mode, salt=salt)
