# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Canonical JSON serialization and CHANPROOF_BLIND_COMMIT_V1 hashing utilities.

Canonical JSON rules:
- UTF-8 encoded, non-ASCII characters preserved unescaped (`ensure_ascii=False`).
- Object keys sorted lexicographically.
- Compact separators (`,` and `:`) with no extra whitespace.
- Finite numbers only (`NaN`, `Infinity`, `-Infinity` rejected).
- Whole-number floats (e.g., `0.0`, `1.0`) serialize as integers (`0`, `1`)
  and `-0.0` normalizes to `0`, matching JavaScript `JSON.stringify` behavior.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import secrets
from typing import Any

BLIND_COMMIT_DOMAIN = "CHANPROOF_BLIND_COMMIT_V1"
SALT_BYTE_LENGTH = 32


def _normalize_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float is forbidden in canonical JSON: {value!r}")
        if value == 0.0:
            return 0
        if value.is_integer():
            return int(value)
        return value
    if isinstance(value, list):
        return [_normalize_value(item) for item in value]
    if isinstance(value, tuple):
        return [_normalize_value(item) for item in value]
    if isinstance(value, dict):
        normalized: dict[str, Any] = {}
        for key in sorted(value.keys(), key=lambda k: str(k)):
            if not isinstance(key, str):
                raise TypeError(f"Canonical JSON object keys must be strings, got {type(key).__name__}")
            normalized[key] = _normalize_value(value[key])
        return normalized
    raise TypeError(f"Unsupported type for canonical JSON serialization: {type(value).__name__}")


def canonical_json_dumps(data: Any) -> str:
    """Serialize `data` into deterministic, compact, sorted-key canonical JSON."""
    normalized = _normalize_value(data)
    return json.dumps(
        normalized,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


def canonical_json_bytes(data: Any) -> bytes:
    """Return UTF-8 bytes of `canonical_json_dumps(data)`."""
    return canonical_json_dumps(data).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def parse_salt_hex(salt_hex: str) -> bytes:
    """Validate and decode a 32-byte hexadecimal salt string."""
    cleaned = salt_hex.strip().lower()
    if len(cleaned) != SALT_BYTE_LENGTH * 2:
        raise ValueError(
            f"Salt hex must be exactly {SALT_BYTE_LENGTH * 2} hex chars ({SALT_BYTE_LENGTH} bytes), "
            f"got {len(cleaned)} chars"
        )
    try:
        salt_bytes = bytes.fromhex(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid hexadecimal salt: {salt_hex!r}") from exc
    return salt_bytes


def generate_salt_hex() -> str:
    """Generate a cryptographically secure random 32-byte salt as lowercase hex."""
    return secrets.token_bytes(SALT_BYTE_LENGTH).hex()


def compute_blind_commit(payload: dict[str, Any], salt_hex: str | None = None) -> dict[str, Any]:
    """Compute a CHANPROOF_BLIND_COMMIT_V1 commitment manifest for `payload`.

    Formula:
        SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))
    """
    actual_salt_hex = parse_salt_hex(salt_hex).hex() if salt_hex is not None else generate_salt_hex()
    salt_bytes = bytes.fromhex(actual_salt_hex)
    payload_bytes = canonical_json_bytes(payload)
    payload_sha256 = sha256_hex(payload_bytes)
    commitment_input = BLIND_COMMIT_DOMAIN.encode("utf-8") + salt_bytes + payload_bytes
    commitment_sha256 = sha256_hex(commitment_input)
    return {
        "schema": BLIND_COMMIT_DOMAIN,
        "hash_algorithm": "SHA-256",
        "formula": 'SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))',
        "salt_hex": actual_salt_hex,
        "payload_sha256": payload_sha256,
        "commitment_sha256": commitment_sha256,
        "canonical_payload_bytes": len(payload_bytes),
    }


def verify_blind_commit(
    payload: dict[str, Any],
    salt_hex: str,
    expected_commitment_sha256: str,
) -> bool:
    """Verify a CHANPROOF_BLIND_COMMIT_V1 commitment in constant time."""
    salt_bytes = parse_salt_hex(salt_hex)
    payload_bytes = canonical_json_bytes(payload)
    commitment_input = BLIND_COMMIT_DOMAIN.encode("utf-8") + salt_bytes + payload_bytes
    computed = sha256_hex(commitment_input)
    return hmac.compare_digest(computed, expected_commitment_sha256.strip().lower())
