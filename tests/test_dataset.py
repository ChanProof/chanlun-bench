"""Tests for the synthetic 108-lesson canon edge-case dataset generator."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from chanlun_bench.dataset_generator import (
    build_canon_edge_cases,
    build_dataset_document,
    default_dataset_path,
    load_dataset,
    write_dataset,
)

EXPECTED_CATEGORIES = {
    "kline_inclusion",
    "fractal_boundary",
    "stroke_bar_count",
    "gap_jump",
    "feature_sequence",
    "segment_destruction",
    "pivot_extension_expansion",
    "divergence_setup",
}


def test_dataset_has_at_least_36_fixtures_and_all_categories() -> None:
    fixtures = build_canon_edge_cases()
    assert len(fixtures) == 40
    assert len(fixtures) >= 36
    assert {f.category for f in fixtures} == EXPECTED_CATEGORIES
    assert len({f.case_id for f in fixtures}) == len(fixtures)
    for fix in fixtures:
        assert fix.case_id.startswith("CLB-")
        assert fix.lesson_ref.startswith("Lesson ")
        assert fix.expected_invariant.strip()
        assert fix.title_en.strip()
        assert fix.title_zh.strip()


def test_all_bars_satisfy_strict_ohlcv_invariants() -> None:
    for fix in build_canon_edge_cases():
        assert len(fix.bars) >= 10, f"{fix.case_id} has too few bars"
        prev_ts: datetime | None = None
        for idx, bar in enumerate(fix.bars):
            assert bar.index == idx
            assert bar.high >= bar.low
            assert bar.low <= min(bar.open, bar.close)
            assert bar.high >= max(bar.open, bar.close)
            assert bar.volume > 0
            ts = datetime.strptime(bar.ts, "%Y-%m-%dT%H:%M:%SZ")
            if prev_ts is not None:
                assert ts > prev_ts, f"Non-increasing ts in {fix.case_id} at {idx}"
            prev_ts = ts


def test_dataset_generation_is_deterministic(tmp_path: Path) -> None:
    p1 = tmp_path / "run1.json"
    p2 = tmp_path / "run2.json"
    doc1 = write_dataset(p1)
    doc2 = write_dataset(p2)

    assert p1.read_bytes() == p2.read_bytes()
    assert doc1["dataset_sha256"] == doc2["dataset_sha256"]

    bundled = default_dataset_path()
    assert bundled.exists(), "datasets/canon_edge_cases_v1.json must be generated and bundled"
    bundled_fixtures, bundled_sha = load_dataset(bundled)
    assert len(bundled_fixtures) == 40
    assert bundled_sha == build_dataset_document()["dataset_sha256"]


def test_dataset_loader_detects_tampered_file(tmp_path: Path) -> None:
    target = tmp_path / "tampered.json"
    write_dataset(target)
    data = json.loads(target.read_text(encoding="utf-8"))
    data["fixtures"][0]["bars"][0]["high"] += 99.0
    target.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="integrity mismatch"):
        load_dataset(target)
