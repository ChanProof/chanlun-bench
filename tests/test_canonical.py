"""Tests for canonical JSON serialization and CHANPROOF_BLIND_COMMIT_V1."""

from __future__ import annotations

import hashlib
import math

import pytest

from chanlun_bench.canonical import (
    BLIND_COMMIT_DOMAIN,
    canonical_json_bytes,
    canonical_json_dumps,
    compute_blind_commit,
    parse_salt_hex,
    sha256_hex,
    verify_blind_commit,
)


def test_canonical_json_sorts_keys_and_compacts() -> None:
    payload = {"z": 1, "a": {"d": 4, "b": 2}, "m": [3, 2, 1]}
    assert canonical_json_dumps(payload) == '{"a":{"b":2,"d":4},"m":[3,2,1],"z":1}'


def test_canonical_json_normalizes_numbers_js_style() -> None:
    payload = {"zero": 0.0, "neg_zero": -0.0, "whole": 5.0, "frac": 0.125}
    assert canonical_json_dumps(payload) == '{"frac":0.125,"neg_zero":0,"whole":5,"zero":0}'


def test_canonical_json_preserves_unicode() -> None:
    payload = {"title": "缠论包含关系"}
    rendered = canonical_json_dumps(payload)
    assert rendered == '{"title":"缠论包含关系"}'
    assert rendered.encode("utf-8").decode("utf-8") == rendered


@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf])
def test_canonical_json_rejects_non_finite_floats(bad_val: float) -> None:
    with pytest.raises(ValueError, match="Non-finite"):
        canonical_json_dumps({"x": bad_val})


def test_canonical_json_rejects_non_string_keys() -> None:
    with pytest.raises(TypeError, match="must be strings"):
        canonical_json_dumps({1: "one"})


def test_blind_commit_matches_protocol_formula() -> None:
    salt_hex = "ab" * 32
    payload = {"metric": 0.0, "name": "strict_causal_fractal", "passed": 40}
    manifest = compute_blind_commit(payload, salt_hex=salt_hex)

    expected_input = (
        BLIND_COMMIT_DOMAIN.encode("utf-8")
        + bytes.fromhex(salt_hex)
        + canonical_json_bytes(payload)
    )
    expected_digest = hashlib.sha256(expected_input).hexdigest()

    assert manifest["schema"] == "CHANPROOF_BLIND_COMMIT_V1"
    assert manifest["commitment_sha256"] == expected_digest
    assert manifest["payload_sha256"] == sha256_hex(canonical_json_bytes(payload))
    assert verify_blind_commit(payload, salt_hex, expected_digest) is True


def test_blind_commit_detects_tampering() -> None:
    salt_hex = "12" * 32
    payload = {"passed": 40, "repaint": 0.0}
    manifest = compute_blind_commit(payload, salt_hex=salt_hex)

    tampered = {"passed": 39, "repaint": 0.0}
    assert verify_blind_commit(tampered, salt_hex, manifest["commitment_sha256"]) is False
    assert verify_blind_commit(payload, "34" * 32, manifest["commitment_sha256"]) is False


def test_parse_salt_hex_validation() -> None:
    with pytest.raises(ValueError, match="exactly 64 hex chars"):
        parse_salt_hex("abcd")
    with pytest.raises(ValueError, match="Invalid hexadecimal"):
        parse_salt_hex("zz" * 32)
