"""Tests for the bar-by-bar prefix truncation causal replay harness."""

from __future__ import annotations

from chanlun_bench.adapters.reference_baselines import (
    NaiveGlobalSwingBaseline,
    StrictCausalFractalBaseline,
)
from chanlun_bench.causal_harness import evaluate_adapter, evaluate_fixture
from chanlun_bench.dataset_generator import build_canon_edge_cases
from chanlun_bench.models import Bar, Signal


def test_strict_causal_baseline_achieves_zero_repaint() -> None:
    fixtures = build_canon_edge_cases()
    summary = evaluate_adapter(StrictCausalFractalBaseline(), fixtures)

    assert summary.cases_evaluated == 40
    assert summary.cases_passed == 40
    assert summary.signal_emitting_cases > 0
    assert summary.total_emitted_signals > 0
    assert summary.repainted_signals == 0
    assert summary.disappeared_signals == 0
    assert summary.timestamp_shifted_signals == 0
    assert summary.future_index_leak_count == 0
    assert summary.retroactive_repaint_rate == 0.0
    assert summary.disappeared_signal_rate == 0.0
    assert summary.timestamp_shift_rate == 0.0
    assert summary.prefix_vs_full_divergence == 0.0


def test_naive_global_swing_baseline_triggers_all_repaint_metrics() -> None:
    fixtures = build_canon_edge_cases()
    summary = evaluate_adapter(NaiveGlobalSwingBaseline(), fixtures)

    assert summary.cases_evaluated == 40
    assert summary.total_emitted_signals > 0
    assert summary.retroactive_repaint_rate > 0.0
    assert summary.disappeared_signal_rate > 0.0
    assert summary.timestamp_shift_rate > 0.0
    assert summary.prefix_vs_full_divergence > 0.0
    assert summary.cases_passed < summary.cases_evaluated


class _FutureLeakAdapter:
    name = "future_leak_probe"
    version = "0.0.1"
    role = "test_probe"
    description = "Emits an illegal bar_index exceeding cutoff k."

    def run(self, bars: list[Bar]) -> list[Signal]:
        if not bars:
            return []
        last = bars[-1]
        return [
            Signal(
                signal_id="ILLEGAL:1",
                kind="ILLEGAL",
                bar_index=last.index + 1,
                birth_k=last.index + 1,
                price=last.close,
                ts=last.ts,
            )
        ]


def test_harness_catches_future_index_leak() -> None:
    fixture = build_canon_edge_cases()[0]
    res = evaluate_fixture(_FutureLeakAdapter(), fixture)
    assert res.future_index_leak_count > 0
    assert res.passed_causal_check is False


class _MutatingAdapter:
    name = "mutating_probe"
    version = "0.0.1"
    role = "test_probe"
    description = "Attempts to mutate input Bar objects in place."

    def run(self, bars: list[Bar]) -> list[Signal]:
        bars.clear()
        return []


def test_harness_isolates_prefix_slices() -> None:
    fixture = build_canon_edge_cases()[0]
    original_len = len(fixture.bars)
    evaluate_fixture(_MutatingAdapter(), fixture)
    assert len(fixture.bars) == original_len
