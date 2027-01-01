# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Bar-by-bar prefix truncation causal replay harness (`bars[:k+1]`)."""

from __future__ import annotations

import copy
from collections import defaultdict
from typing import Any

from chanlun_bench.adapters.base import ChanEngineAdapter
from chanlun_bench.models import AdapterSummary, Bar, CaseResult, EdgeCaseFixture, Signal

PRICE_TOLERANCE = 1e-9
MAX_EVENT_SAMPLES = 8


def _signals_by_id(signals: list[Signal]) -> dict[str, Signal]:
    mapped: dict[str, Signal] = {}
    for sig in signals:
        mapped[sig.signal_id] = sig
    return mapped


def _is_close(a: float, b: float, tol: float = PRICE_TOLERANCE) -> bool:
    return abs(float(a) - float(b)) <= tol


def evaluate_fixture(adapter: ChanEngineAdapter, fixture: EdgeCaseFixture) -> CaseResult:
    """Run strict prefix-truncation replay `bars[:k+1]` on a single fixture."""
    bars: list[Bar] = fixture.bars
    n = len(bars)
    start_k = max(0, min(fixture.min_prefix_k, max(0, n - 1)))

    full_signals = adapter.run(copy.deepcopy(bars))
    full_signatures = {sig.to_signature() for sig in full_signals}

    # Track the first causal observation for every emitted signal_id.
    first_seen: dict[str, tuple[int, Signal]] = {}
    repainted_ids: set[str] = set()
    disappeared_ids: set[str] = set()
    shifted_ids: set[str] = set()
    future_index_leak_count = 0
    events_sample: list[dict[str, Any]] = []
    prefix_steps = 0

    for k in range(start_k, n):
        prefix_steps += 1
        prefix_slice = copy.deepcopy(bars[: k + 1])
        emitted = adapter.run(prefix_slice)
        current_map = _signals_by_id(emitted)

        for sig in emitted:
            if sig.bar_index < 0 or sig.bar_index > k or sig.birth_k < 0 or sig.birth_k > k:
                future_index_leak_count += 1
                if len(events_sample) < MAX_EVENT_SAMPLES:
                    events_sample.append(
                        {
                            "type": "future_index_leak",
                            "k": k,
                            "signal_id": sig.signal_id,
                            "bar_index": sig.bar_index,
                            "birth_k": sig.birth_k,
                        }
                    )

        # Check all previously observed signals against current prefix output.
        for sid, (first_k, original) in first_seen.items():
            if first_k >= k:
                continue
            current = current_map.get(sid)
            if current is None:
                disappeared_ids.add(sid)
                repainted_ids.add(sid)
                if len(events_sample) < MAX_EVENT_SAMPLES:
                    events_sample.append(
                        {
                            "type": "disappeared_signal",
                            "k": k,
                            "first_k": first_k,
                            "signal_id": sid,
                            "original_bar_index": original.bar_index,
                        }
                    )
                continue

            ts_or_idx_changed = (current.bar_index != original.bar_index) or (current.ts != original.ts)
            kind_or_price_changed = (current.kind != original.kind) or (
                not _is_close(current.price, original.price)
            )
            if ts_or_idx_changed:
                shifted_ids.add(sid)
                repainted_ids.add(sid)
                if len(events_sample) < MAX_EVENT_SAMPLES:
                    events_sample.append(
                        {
                            "type": "timestamp_shift",
                            "k": k,
                            "first_k": first_k,
                            "signal_id": sid,
                            "original_bar_index": original.bar_index,
                            "new_bar_index": current.bar_index,
                        }
                    )
            elif kind_or_price_changed:
                repainted_ids.add(sid)
                if len(events_sample) < MAX_EVENT_SAMPLES:
                    events_sample.append(
                        {
                            "type": "value_repaint",
                            "k": k,
                            "first_k": first_k,
                            "signal_id": sid,
                            "original_price": round(original.price, 6),
                            "new_price": round(current.price, 6),
                        }
                    )

        # Register any newly emitted signal_ids.
        for sid, sig in current_map.items():
            if sid not in first_seen:
                first_seen[sid] = (k, sig)

    first_signatures = {orig.to_signature() for _, orig in first_seen.values()}
    union_count = len(first_signatures | full_signatures)
    sym_diff_count = len(first_signatures ^ full_signatures)
    divergence = sym_diff_count / union_count if union_count > 0 else 0.0

    total_emitted = len(first_seen)
    denom = max(1, total_emitted)
    repaint_rate = len(repainted_ids) / denom
    disappeared_rate = len(disappeared_ids) / denom
    shift_rate = len(shifted_ids) / denom

    passed = (
        len(repainted_ids) == 0
        and len(disappeared_ids) == 0
        and len(shifted_ids) == 0
        and future_index_leak_count == 0
        and sym_diff_count == 0
    )

    return CaseResult(
        case_id=fixture.case_id,
        category=fixture.category,
        lesson_ref=fixture.lesson_ref,
        bar_count=n,
        prefix_steps=prefix_steps,
        total_emitted_signals=total_emitted,
        full_signal_count=len(full_signals),
        repainted_signals=len(repainted_ids),
        disappeared_signals=len(disappeared_ids),
        timestamp_shifted_signals=len(shifted_ids),
        future_index_leak_count=future_index_leak_count,
        retroactive_repaint_rate=repaint_rate,
        disappeared_signal_rate=disappeared_rate,
        timestamp_shift_rate=shift_rate,
        prefix_vs_full_divergence=divergence,
        passed_causal_check=passed,
        events_sample=events_sample,
    )


def evaluate_adapter(adapter: ChanEngineAdapter, fixtures: list[EdgeCaseFixture]) -> AdapterSummary:
    """Evaluate an adapter across all fixtures and aggregate causal metrics."""
    case_results = [evaluate_fixture(adapter, fixture) for fixture in fixtures]

    total_emitted = sum(item.total_emitted_signals for item in case_results)
    total_full = sum(item.full_signal_count for item in case_results)
    repainted = sum(item.repainted_signals for item in case_results)
    disappeared = sum(item.disappeared_signals for item in case_results)
    shifted = sum(item.timestamp_shifted_signals for item in case_results)
    future_leaks = sum(item.future_index_leak_count for item in case_results)
    emitting_cases = sum(1 for item in case_results if item.total_emitted_signals > 0)
    cases_passed = sum(1 for item in case_results if item.passed_causal_check)

    denom = max(1, total_emitted)
    mean_divergence = (
        sum(item.prefix_vs_full_divergence for item in case_results) / len(case_results)
        if case_results
        else 0.0
    )

    grouped: dict[str, list[CaseResult]] = defaultdict(list)
    for item in case_results:
        grouped[item.category].append(item)

    category_breakdown: dict[str, dict[str, Any]] = {}
    for category in sorted(grouped.keys()):
        items = grouped[category]
        c_emitted = sum(x.total_emitted_signals for x in items)
        c_denom = max(1, c_emitted)
        category_breakdown[category] = {
            "cases": len(items),
            "cases_passed": sum(1 for x in items if x.passed_causal_check),
            "total_emitted_signals": c_emitted,
            "repainted_signals": sum(x.repainted_signals for x in items),
            "disappeared_signals": sum(x.disappeared_signals for x in items),
            "timestamp_shifted_signals": sum(x.timestamp_shifted_signals for x in items),
            "retroactive_repaint_rate": round(sum(x.repainted_signals for x in items) / c_denom, 6),
            "disappeared_signal_rate": round(sum(x.disappeared_signals for x in items) / c_denom, 6),
            "timestamp_shift_rate": round(sum(x.timestamp_shifted_signals for x in items) / c_denom, 6),
            "prefix_vs_full_divergence": round(
                sum(x.prefix_vs_full_divergence for x in items) / len(items), 6
            ),
        }

    return AdapterSummary(
        adapter_name=adapter.name,
        adapter_version=adapter.version,
        adapter_role=adapter.role,
        description=adapter.description,
        cases_evaluated=len(case_results),
        cases_passed=cases_passed,
        signal_emitting_cases=emitting_cases,
        total_emitted_signals=total_emitted,
        total_full_signals=total_full,
        repainted_signals=repainted,
        disappeared_signals=disappeared,
        timestamp_shifted_signals=shifted,
        future_index_leak_count=future_leaks,
        retroactive_repaint_rate=repainted / denom,
        disappeared_signal_rate=disappeared / denom,
        timestamp_shift_rate=shifted / denom,
        prefix_vs_full_divergence=mean_divergence,
        category_breakdown=category_breakdown,
        case_results=case_results,
    )
