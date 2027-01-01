# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Typed data models for bars, causal signals, fixtures, and benchmark scorecards."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Bar:
    """Single OHLCV bar in a deterministic fixture stream."""

    index: int
    ts: str
    open: float
    high: float
    low: float
    close: float
    volume: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Bar:
        return cls(
            index=int(data["index"]),
            ts=str(data["ts"]),
            open=float(data["open"]),
            high=float(data["high"]),
            low=float(data["low"]),
            close=float(data["close"]),
            volume=float(data["volume"]),
        )


@dataclass(frozen=True)
class Signal:
    """Normalized structural signal emitted by a ChanEngineAdapter.

    Attributes:
        signal_id: Stable identifier for tracking persistence across prefix steps.
        kind: Event type label (e.g. FRACTAL_TOP, FRACTAL_BOTTOM, SWING_TOP, SWING_BOTTOM).
        bar_index: Zero-based anchor bar index referenced by the signal.
        birth_k: Zero-based prefix index at which the signal became observable and locked.
        price: Reference price at the anchor bar.
        ts: ISO-8601 UTC timestamp corresponding to `bars[bar_index]`.
        meta: Optional JSON-serializable metadata for diagnostic inspection.
    """

    signal_id: str
    kind: str
    bar_index: int
    birth_k: int
    price: float
    ts: str
    meta: dict[str, Any] = field(default_factory=dict)

    def to_signature(self) -> tuple[str, str, int, float]:
        """Immutable comparison tuple excluding volatile metadata."""
        return (self.signal_id, self.kind, self.bar_index, round(float(self.price), 6))

    def to_dict(self) -> dict[str, Any]:
        return {
            "signal_id": self.signal_id,
            "kind": self.kind,
            "bar_index": self.bar_index,
            "birth_k": self.birth_k,
            "price": round(float(self.price), 6),
            "ts": self.ts,
            "meta": dict(self.meta),
        }


@dataclass(frozen=True)
class EdgeCaseFixture:
    """One synthetic 《缠中说禅108课》 geometric edge-case test fixture."""

    case_id: str
    category: str
    title_en: str
    title_zh: str
    lesson_ref: str
    expected_invariant: str
    causal_property: str
    min_prefix_k: int
    parameters: dict[str, Any]
    bars: list[Bar]

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "category": self.category,
            "title_en": self.title_en,
            "title_zh": self.title_zh,
            "lesson_ref": self.lesson_ref,
            "expected_invariant": self.expected_invariant,
            "causal_property": self.causal_property,
            "min_prefix_k": self.min_prefix_k,
            "parameters": dict(self.parameters),
            "bars": [bar.to_dict() for bar in self.bars],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EdgeCaseFixture:
        return cls(
            case_id=str(data["case_id"]),
            category=str(data["category"]),
            title_en=str(data["title_en"]),
            title_zh=str(data["title_zh"]),
            lesson_ref=str(data["lesson_ref"]),
            expected_invariant=str(data["expected_invariant"]),
            causal_property=str(data["causal_property"]),
            min_prefix_k=int(data["min_prefix_k"]),
            parameters=dict(data.get("parameters", {})),
            bars=[Bar.from_dict(item) for item in data["bars"]],
        )


@dataclass(frozen=True)
class CaseResult:
    """Causal replay evaluation metrics for a single fixture."""

    case_id: str
    category: str
    lesson_ref: str
    bar_count: int
    prefix_steps: int
    total_emitted_signals: int
    full_signal_count: int
    repainted_signals: int
    disappeared_signals: int
    timestamp_shifted_signals: int
    future_index_leak_count: int
    retroactive_repaint_rate: float
    disappeared_signal_rate: float
    timestamp_shift_rate: float
    prefix_vs_full_divergence: float
    passed_causal_check: bool
    events_sample: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "category": self.category,
            "lesson_ref": self.lesson_ref,
            "bar_count": self.bar_count,
            "prefix_steps": self.prefix_steps,
            "total_emitted_signals": self.total_emitted_signals,
            "full_signal_count": self.full_signal_count,
            "repainted_signals": self.repainted_signals,
            "disappeared_signals": self.disappeared_signals,
            "timestamp_shifted_signals": self.timestamp_shifted_signals,
            "future_index_leak_count": self.future_index_leak_count,
            "retroactive_repaint_rate": round(self.retroactive_repaint_rate, 6),
            "disappeared_signal_rate": round(self.disappeared_signal_rate, 6),
            "timestamp_shift_rate": round(self.timestamp_shift_rate, 6),
            "prefix_vs_full_divergence": round(self.prefix_vs_full_divergence, 6),
            "passed_causal_check": self.passed_causal_check,
            "events_sample": list(self.events_sample),
        }


@dataclass(frozen=True)
class AdapterSummary:
    """Aggregated benchmark scorecard across all fixtures for one adapter."""

    adapter_name: str
    adapter_version: str
    adapter_role: str
    description: str
    cases_evaluated: int
    cases_passed: int
    signal_emitting_cases: int
    total_emitted_signals: int
    total_full_signals: int
    repainted_signals: int
    disappeared_signals: int
    timestamp_shifted_signals: int
    future_index_leak_count: int
    retroactive_repaint_rate: float
    disappeared_signal_rate: float
    timestamp_shift_rate: float
    prefix_vs_full_divergence: float
    category_breakdown: dict[str, dict[str, Any]]
    case_results: list[CaseResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "adapter_name": self.adapter_name,
            "adapter_version": self.adapter_version,
            "adapter_role": self.adapter_role,
            "description": self.description,
            "cases_evaluated": self.cases_evaluated,
            "cases_passed": self.cases_passed,
            "signal_emitting_cases": self.signal_emitting_cases,
            "total_emitted_signals": self.total_emitted_signals,
            "total_full_signals": self.total_full_signals,
            "repainted_signals": self.repainted_signals,
            "disappeared_signals": self.disappeared_signals,
            "timestamp_shifted_signals": self.timestamp_shifted_signals,
            "future_index_leak_count": self.future_index_leak_count,
            "retroactive_repaint_rate": round(self.retroactive_repaint_rate, 6),
            "disappeared_signal_rate": round(self.disappeared_signal_rate, 6),
            "timestamp_shift_rate": round(self.timestamp_shift_rate, 6),
            "prefix_vs_full_divergence": round(self.prefix_vs_full_divergence, 6),
            "category_breakdown": self.category_breakdown,
            "case_results": [item.to_dict() for item in self.case_results],
        }
