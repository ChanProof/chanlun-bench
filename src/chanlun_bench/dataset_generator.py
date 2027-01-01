# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Deterministic synthetic OHLCV dataset generator for 108-lesson edge cases.

Generates 40 pure-mathematics OHLCV fixtures (CLB-001 through CLB-040) across
8 canonical geometric categories derived from the public 《缠中说禅108课》 rules.
Zero external or real brokerage data is used.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from chanlun_bench.canonical import canonical_json_bytes, sha256_hex
from chanlun_bench.models import Bar, EdgeCaseFixture

DATASET_SCHEMA_VERSION = "chanlun_bench_canon_edge_cases_v1"
BASE_EPOCH = datetime(2026, 1, 5, 1, 30, 0, tzinfo=timezone.utc)


def _r(value: float) -> float:
    return round(float(value), 4)


def _make_bars(
    specs: list[tuple[float, float, float, float, float]],
    step_minutes: int = 30,
    start_offset_days: int = 0,
) -> list[Bar]:
    """Build validated OHLCV bars from `(open, high, low, close, volume)` tuples."""
    bars: list[Bar] = []
    origin = BASE_EPOCH + timedelta(days=start_offset_days)
    for idx, (op, hi, lo, cl, vol) in enumerate(specs):
        hi_v = max(op, hi, lo, cl)
        lo_v = min(op, hi, lo, cl)
        ts = (origin + timedelta(minutes=step_minutes * idx)).strftime("%Y-%m-%dT%H:%M:%SZ")
        bars.append(
            Bar(
                index=idx,
                ts=ts,
                open=_r(op),
                high=_r(hi_v),
                low=_r(lo_v),
                close=_r(cl),
                volume=_r(max(1.0, vol)),
            )
        )
    return bars


def _bars_from_path(
    lows: list[float],
    highs: list[float],
    volumes: list[float] | None = None,
    step_minutes: int = 30,
    start_offset_days: int = 0,
) -> list[Bar]:
    """Construct clean OHLCV bars from exact high/low envelopes."""
    if len(lows) != len(highs):
        raise ValueError("lows and highs must have identical lengths")
    specs: list[tuple[float, float, float, float, float]] = []
    for i, (lo, hi) in enumerate(zip(lows, highs)):
        mid_prev = (lows[i - 1] + highs[i - 1]) / 2.0 if i > 0 else (lo + hi) / 2.0
        mid_curr = (lo + hi) / 2.0
        span = max(0.05, hi - lo)
        if mid_curr >= mid_prev:
            op = lo + 0.25 * span
            cl = hi - 0.20 * span
        else:
            op = hi - 0.25 * span
            cl = lo + 0.20 * span
        vol = volumes[i] if volumes is not None else 1000.0 + 120.0 * abs(hi - lo) + (i % 4) * 35.0
        specs.append((op, hi, lo, cl, vol))
    return _make_bars(specs, step_minutes=step_minutes, start_offset_days=start_offset_days)


def _zigzag_bars(
    anchors: list[tuple[int, float]],
    half_width: float = 0.35,
    start_offset_days: int = 0,
    volume_scale: float = 1000.0,
) -> list[Bar]:
    """Interpolate deterministic OHLCV bars smoothly through pivot anchors."""
    lows: list[float] = []
    highs: list[float] = []
    volumes: list[float] = []
    for seg_idx in range(len(anchors) - 1):
        i0, p0 = anchors[seg_idx]
        i1, p1 = anchors[seg_idx + 1]
        steps = i1 - i0
        if steps <= 0:
            raise ValueError(f"Anchor indices must strictly increase: {i0} -> {i1}")
        start_step = 0 if seg_idx == 0 else 1
        for s in range(start_step, steps + 1):
            t = s / steps
            center = p0 + (p1 - p0) * t
            bar_hw = half_width * (0.9 + 0.1 * ((i0 + s) % 3))
            lows.append(center - bar_hw)
            highs.append(center + bar_hw)
            slope = abs(p1 - p0) / steps
            volumes.append(volume_scale + 180.0 * slope + 25.0 * ((i0 + s) % 5))
    return _bars_from_path(lows, highs, volumes=volumes, start_offset_days=start_offset_days)


def _make_fixture(
    num: int,
    category: str,
    title_en: str,
    title_zh: str,
    lesson_ref: str,
    expected_invariant: str,
    causal_property: str,
    bars: list[Bar],
    parameters: dict[str, Any],
    min_prefix_k: int = 3,
) -> EdgeCaseFixture:
    return EdgeCaseFixture(
        case_id=f"CLB-{num:03d}",
        category=category,
        title_en=title_en,
        title_zh=title_zh,
        lesson_ref=lesson_ref,
        expected_invariant=expected_invariant,
        causal_property=causal_property,
        min_prefix_k=min(min_prefix_k, max(0, len(bars) - 2)),
        parameters=parameters,
        bars=bars,
    )


def build_canon_edge_cases() -> list[EdgeCaseFixture]:
    """Build the 40 deterministic synthetic edge-case fixtures."""
    fixtures: list[EdgeCaseFixture] = []

    # Category 1: kline_inclusion (CLB-001 to CLB-005)
    fixtures.append(
        _make_fixture(
            1,
            "kline_inclusion",
            "Upward inclusion merge takes (max H, max L)",
            "向上趋势包含合并取高高",
            "Lesson 62",
            "In rising direction, merging an inside bar preserves max(high) and max(low) without altering prior sealed bars.",
            "zero_retroactive_repaint",
            _bars_from_path(
                [99.0, 100.0, 101.0, 101.5, 102.4, 101.2, 100.1, 99.3, 100.4, 101.6, 103.0],
                [100.2, 101.3, 103.2, 102.6, 104.0, 103.1, 101.8, 100.9, 102.0, 103.4, 104.8],
                start_offset_days=1,
            ),
            {"polarity": "upward", "inclusion_at_indices": [2, 3]},
        )
    )
    fixtures.append(
        _make_fixture(
            2,
            "kline_inclusion",
            "Downward inclusion merge takes (min H, min L)",
            "向下趋势包含合并取低低",
            "Lesson 62",
            "In falling direction, merging an inside bar preserves min(high) and min(low) causally.",
            "zero_retroactive_repaint",
            _bars_from_path(
                [108.0, 106.8, 105.0, 105.4, 103.8, 104.9, 106.2, 107.5, 106.0, 104.4, 103.1],
                [109.5, 108.2, 107.6, 106.9, 105.5, 106.4, 107.8, 109.0, 107.2, 105.8, 104.5],
                start_offset_days=2,
            ),
            {"polarity": "downward", "inclusion_at_indices": [2, 3]},
        )
    )
    fixtures.append(
        _make_fixture(
            3,
            "kline_inclusion",
            "Consecutive four-bar inclusion cascade",
            "连续四根K线级联包含",
            "Lesson 62",
            "Sequential containment collapses strictly left-to-right; fractals emit only after the merged bar seals.",
            "birth_k_immutable",
            _bars_from_path(
                [100.0, 101.0, 102.0, 102.3, 102.5, 102.8, 103.6, 102.1, 100.8, 99.9, 101.2, 102.6],
                [101.2, 102.4, 105.5, 104.9, 104.4, 103.9, 106.2, 104.0, 102.5, 101.4, 103.0, 104.5],
                start_offset_days=3,
            ),
            {"cascade_length": 4, "polarity": "upward"},
        )
    )
    fixtures.append(
        _make_fixture(
            4,
            "kline_inclusion",
            "Inclusion direction switch on breakdown",
            "包含关系方向由向上切换为向下",
            "Lesson 65",
            "A polarity flip after a sealed top fractal must never rewrite the preceding upward merge result.",
            "birth_k_immutable",
            _bars_from_path(
                [98.0, 99.2, 101.0, 101.3, 102.8, 101.5, 101.9, 99.8, 98.4, 97.5, 98.9, 100.6, 102.0],
                [99.4, 100.8, 103.4, 102.7, 104.5, 103.6, 103.1, 101.4, 99.9, 99.0, 100.3, 102.1, 103.6],
                start_offset_days=4,
            ),
            {"switch_from": "upward", "switch_to": "downward"},
        )
    )
    fixtures.append(
        _make_fixture(
            5,
            "kline_inclusion",
            "Identical high/low flat-bar containment",
            "等高等低平盘K线包含边界",
            "Lesson 62",
            "Exact high/low equality counts as mutual inclusion and resolves deterministically without NaN or oscillation.",
            "prefix_full_equivalence",
            _bars_from_path(
                [100.0, 101.0, 102.0, 102.0, 102.0, 103.2, 101.8, 100.5, 101.4, 102.9, 104.1],
                [101.0, 102.2, 103.6, 103.6, 103.6, 104.8, 103.0, 101.9, 102.8, 104.4, 105.6],
                start_offset_days=5,
            ),
            {"flat_indices": [2, 3, 4]},
        )
    )

    # Category 2: fractal_boundary (CLB-006 to CLB-010)
    fixtures.append(
        _make_fixture(
            6,
            "fractal_boundary",
            "Clean top fractal with post-shoulder seal",
            "标准顶分型及右侧确认K线",
            "Lesson 62",
            "A top fractal locks only after the right-shoulder merged bar is sealed by a subsequent non-included bar.",
            "birth_k_immutable",
            _bars_from_path(
                [100.0, 101.5, 103.0, 101.8, 100.2, 99.0, 100.1, 101.3, 102.7, 101.2],
                [101.2, 102.8, 104.9, 103.3, 101.7, 100.4, 101.5, 102.9, 104.2, 102.6],
                start_offset_days=6,
            ),
            {"expected_peak_index": 2},
        )
    )
    fixtures.append(
        _make_fixture(
            7,
            "fractal_boundary",
            "Clean bottom fractal with post-shoulder seal",
            "标准底分型及右侧确认K线",
            "Lesson 62",
            "A bottom fractal locks causally at its confirmation cutoff and remains immutable thereafter.",
            "birth_k_immutable",
            _bars_from_path(
                [105.0, 103.4, 101.2, 102.8, 104.3, 105.6, 104.1, 102.6, 101.5, 103.0],
                [106.4, 104.8, 102.9, 104.4, 105.9, 107.1, 105.6, 104.0, 103.0, 104.6],
                start_offset_days=7,
            ),
            {"expected_trough_index": 2},
        )
    )
    fixtures.append(
        _make_fixture(
            8,
            "fractal_boundary",
            "Shared-bar boundary between candidate top and bottom",
            "顶底分型共用K线边界",
            "Lesson 65",
            "Tightly alternating swings must not cause an earlier locked fractal to disappear when an adjacent opposite peak forms.",
            "no_disappeared_confirmed_signal",
            _bars_from_path(
                [100.0, 102.0, 100.2, 102.6, 100.4, 103.2, 101.0, 104.0, 101.6, 104.8, 102.1],
                [101.4, 103.8, 101.8, 104.5, 102.1, 105.1, 102.8, 105.9, 103.4, 106.6, 103.9],
                start_offset_days=8,
            ),
            {"alternation_period": 2},
        )
    )
    fixtures.append(
        _make_fixture(
            9,
            "fractal_boundary",
            "Equal-high double peak resolving after merge",
            "等高双顶经包含处理后分型判定",
            "Lesson 62",
            "Equal peaks resolve deterministically without shifting previously locked fractal anchor timestamps.",
            "zero_retroactive_repaint",
            _bars_from_path(
                [100.0, 101.4, 102.8, 102.9, 101.6, 100.2, 99.1, 100.5, 102.1, 103.5, 102.0],
                [101.2, 102.7, 104.5, 104.5, 103.2, 101.8, 100.5, 101.9, 103.6, 105.0, 103.3],
                start_offset_days=9,
            ),
            {"equal_high_indices": [2, 3], "equal_high_value": 104.5},
        )
    )
    fixtures.append(
        _make_fixture(
            10,
            "fractal_boundary",
            "Sharp V-reversal birth_k lock stability",
            "急跌急涨V形反转birth_k锁定",
            "Lesson 67",
            "Extreme volatility reversal must never retroactively displace prior fractals under full-window range scaling.",
            "prefix_full_equivalence",
            _zigzag_bars([(0, 108.0), (5, 96.0), (10, 114.0), (14, 106.0)], half_width=0.6, start_offset_days=10),
            {"anchors": [[0, 108.0], [5, 96.0], [10, 114.0], [14, 106.0]]},
        )
    )

    # Category 3: stroke_bar_count (CLB-011 to CLB-015)
    fixtures.append(
        _make_fixture(
            11,
            "stroke_bar_count",
            "Exact five-merged-bar minimum upward stroke (old-bi)",
            "老笔最小五根合并K线向上笔边界",
            "Lesson 65",
            "A valid old-bi stroke requires at least 5 independent merged bars; signals emitted before completion stay immutable.",
            "zero_retroactive_repaint",
            _zigzag_bars([(0, 102.0), (2, 99.0), (7, 107.0), (11, 101.5), (15, 108.5)], half_width=0.45, start_offset_days=11),
            {"rule": "old_bi", "merged_span": 5},
        )
    )
    fixtures.append(
        _make_fixture(
            12,
            "stroke_bar_count",
            "Four-bar near-miss pullback failing old-bi rule",
            "四根K线近似回调（不满足老笔最小间距）",
            "Lesson 65",
            "Short 4-bar moves stress stroke-filter stability; naive global prominence filters must not erase earlier fractals.",
            "no_disappeared_confirmed_signal",
            _zigzag_bars([(0, 100.0), (4, 106.0), (7, 103.5), (12, 110.0), (16, 104.0)], half_width=0.4, start_offset_days=12),
            {"rule": "old_bi_near_miss", "pullback_bars": 3},
        )
    )
    fixtures.append(
        _make_fixture(
            13,
            "stroke_bar_count",
            "New-bi four-merged-bar displacement threshold",
            "新笔四根合并K线价差边界",
            "Lesson 77",
            "Rapid displacement over four bars tests new-bi vs old-bi invariance without timestamp shifting.",
            "birth_k_immutable",
            _zigzag_bars([(0, 104.0), (3, 98.0), (7, 109.0), (11, 102.0), (16, 112.0)], half_width=0.5, start_offset_days=13),
            {"rule": "new_bi", "merged_span": 4},
        )
    )
    fixtures.append(
        _make_fixture(
            14,
            "stroke_bar_count",
            "Stroke extension creating higher high before opposite fractal",
            "反向分型未成立前创新高延伸",
            "Lesson 67",
            "Making a higher high before reversal confirms must not retroactively mutate an already-locked prior anchor.",
            "zero_retroactive_repaint",
            _zigzag_bars([(0, 100.0), (4, 105.0), (6, 103.8), (10, 109.5), (14, 102.0), (18, 106.5)], half_width=0.4, start_offset_days=14),
            {"extension_high": 109.5},
        )
    )
    fixtures.append(
        _make_fixture(
            15,
            "stroke_bar_count",
            "Alternating long and short stroke sequence",
            "长短笔交替非重叠端点序列",
            "Lesson 65",
            "Heterogeneous stroke durations must keep every sealed event identical between prefix replay and full run.",
            "prefix_full_equivalence",
            _zigzag_bars(
                [(0, 100.0), (5, 108.0), (9, 103.0), (17, 115.0), (21, 109.0), (26, 116.5)],
                half_width=0.4,
                start_offset_days=15,
            ),
            {"stroke_lengths": [5, 4, 8, 4, 5]},
        )
    )

    # Category 4: gap_jump (CLB-016 to CLB-020)
    fixtures.append(
        _make_fixture(
            16,
            "gap_jump",
            "Upward breakaway gap inside rising impulse",
            "上涨脉冲中的向上突破缺口",
            "Lesson 65",
            "An upward price jump creates non-overlapping bars without causing past fractals to shift or vanish.",
            "zero_retroactive_repaint",
            _bars_from_path(
                [99.0, 100.2, 101.4, 100.3, 99.6, 104.5, 106.0, 107.2, 105.6, 104.2, 105.8, 107.5],
                [100.4, 101.6, 102.9, 101.8, 100.9, 106.1, 107.6, 108.9, 107.0, 105.5, 107.4, 109.0],
                start_offset_days=16,
            ),
            {"gap_between": [4, 5], "gap_direction": "up"},
        )
    )
    fixtures.append(
        _make_fixture(
            17,
            "gap_jump",
            "Downward exhaustion gap prior to bottom fractal",
            "底分型前的向下衰竭缺口",
            "Lesson 65",
            "A sharp downward gap expands total range; confirmed prior tops must not be pruned retroactively.",
            "no_disappeared_confirmed_signal",
            _bars_from_path(
                [112.0, 113.5, 115.0, 113.2, 111.5, 105.2, 103.8, 105.4, 107.0, 108.4, 106.8, 105.1],
                [113.4, 115.0, 116.5, 114.8, 112.9, 106.8, 105.2, 106.9, 108.6, 110.0, 108.2, 106.6],
                start_offset_days=17,
            ),
            {"gap_between": [4, 5], "gap_direction": "down"},
        )
    )
    fixtures.append(
        _make_fixture(
            18,
            "gap_jump",
            "Unfilled gap separating consecutive swings",
            "未回补缺口分隔相邻摆动",
            "Lesson 67",
            "Unfilled jumps must not trigger future-index leaks or alter previously committed bar indices.",
            "birth_k_immutable",
            _bars_from_path(
                [100.0, 101.8, 100.2, 106.0, 108.2, 106.4, 109.0, 110.6, 108.8, 107.2, 108.9, 110.5],
                [101.5, 103.2, 101.7, 107.5, 109.8, 108.0, 110.5, 112.2, 110.2, 108.7, 110.4, 112.0],
                start_offset_days=18,
            ),
            {"unfilled_gap": [2, 3]},
        )
    )
    fixtures.append(
        _make_fixture(
            19,
            "gap_jump",
            "Island reversal with opposing up and down gaps",
            "双向跳空缺口形成的岛型反转",
            "Lesson 65",
            "Opposing breakaway gaps isolate an island peak; causal replay must lock both pre-island and post-island events cleanly.",
            "prefix_full_equivalence",
            _bars_from_path(
                [100.0, 101.0, 102.0, 107.0, 108.4, 109.6, 108.1, 102.5, 100.8, 99.6, 101.2, 102.9],
                [101.2, 102.2, 103.3, 108.5, 110.0, 111.2, 109.5, 103.9, 102.1, 101.0, 102.8, 104.3],
                start_offset_days=19,
            ),
            {"up_gap_at": 3, "down_gap_at": 7},
        )
    )
    fixtures.append(
        _make_fixture(
            20,
            "gap_jump",
            "Partial gap fill testing inclusion boundary",
            "缺口部分回补下的包含边界",
            "Lesson 62",
            "Partial retracement into a gap zone preserves causal monotonicity across every prefix length.",
            "zero_retroactive_repaint",
            _bars_from_path(
                [100.0, 101.0, 104.5, 103.0, 103.4, 105.2, 106.8, 105.1, 103.6, 104.8, 106.2],
                [101.2, 102.2, 106.2, 105.6, 105.0, 106.9, 108.3, 106.7, 105.1, 106.3, 107.8],
                start_offset_days=20,
            ),
            {"gap_at": 2, "partial_fill_at": 3},
        )
    )

    # Category 5: feature_sequence (CLB-021 to CLB-025)
    fixtures.append(
        _make_fixture(
            21,
            "feature_sequence",
            "Upward segment feature sequence case 1 (no gap)",
            "向上线段特征序列无缺口第一种情况",
            "Lesson 67",
            "Non-gapping downward feature strokes forming a top fractal remain causally invariant under prefix truncation.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [(0, 100.0), (4, 106.0), (8, 102.5), (12, 110.0), (16, 105.0), (20, 108.0), (24, 101.0)],
                half_width=0.45,
                start_offset_days=21,
            ),
            {"feature_case": 1, "direction": "up"},
        )
    )
    fixtures.append(
        _make_fixture(
            22,
            "feature_sequence",
            "Feature-sequence inclusion inside rising segment",
            "向上线段内部特征序列包含关系",
            "Lesson 71",
            "Containment between successive counter-trend strokes must not repaint previously emitted fractals.",
            "birth_k_immutable",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 108.0),
                    (8, 103.0),
                    (12, 111.0),
                    (16, 104.5),
                    (20, 110.0),
                    (24, 106.0),
                    (28, 109.5),
                    (32, 101.5),
                ],
                half_width=0.4,
                start_offset_days=22,
            ),
            {"feature_inclusion": True, "direction": "up"},
        )
    )
    fixtures.append(
        _make_fixture(
            23,
            "feature_sequence",
            "Feature sequence with gap (case 2 confirmation)",
            "特征序列存在缺口的第二种情况",
            "Lesson 67",
            "When feature elements leave an unfilled gap, confirmation arrives later without rewriting earlier observations.",
            "no_disappeared_confirmed_signal",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 105.0),
                    (8, 102.0),
                    (12, 112.0),
                    (16, 108.0),
                    (20, 111.0),
                    (24, 105.5),
                    (28, 107.8),
                    (32, 101.0),
                ],
                half_width=0.4,
                start_offset_days=23,
            ),
            {"feature_case": 2, "has_gap": True},
        )
    )
    fixtures.append(
        _make_fixture(
            24,
            "feature_sequence",
            "Downward segment feature-sequence bottom with containment",
            "向下线段特征序列包含与底分型",
            "Lesson 71",
            "Symmetric downward feature-sequence merging maintains exact prefix-vs-full equivalence.",
            "prefix_full_equivalence",
            _zigzag_bars(
                [
                    (0, 115.0),
                    (4, 107.0),
                    (8, 111.5),
                    (12, 104.0),
                    (16, 109.8),
                    (20, 105.5),
                    (24, 108.6),
                    (28, 106.2),
                    (32, 112.8),
                ],
                half_width=0.4,
                start_offset_days=24,
            ),
            {"feature_inclusion": True, "direction": "down"},
        )
    )
    fixtures.append(
        _make_fixture(
            25,
            "feature_sequence",
            "Multi-step nested feature-sequence merge boundary",
            "多步嵌套特征序列合并边界",
            "Lesson 79",
            "Cascaded feature elements test causal locking across extended 36-bar streams.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 106.5),
                    (8, 102.0),
                    (12, 109.5),
                    (16, 103.5),
                    (20, 108.5),
                    (24, 104.5),
                    (28, 107.8),
                    (32, 105.0),
                    (36, 100.5),
                ],
                half_width=0.35,
                start_offset_days=25,
            ),
            {"nested_merges": 3},
        )
    )

    # Category 6: segment_destruction (CLB-026 to CLB-030)
    fixtures.append(
        _make_fixture(
            26,
            "segment_destruction",
            "Direct stroke-based segment break without gap",
            "无缺口一笔破坏后特征序列确认",
            "Lesson 67",
            "A sharp reversal breaking the prior low locks causally without shifting earlier segment peaks.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [(0, 100.0), (4, 106.0), (8, 103.0), (12, 110.5), (16, 102.0), (20, 106.5), (24, 99.0)],
                half_width=0.45,
                start_offset_days=26,
            ),
            {"break_type": "direct_no_gap"},
        )
    )
    fixtures.append(
        _make_fixture(
            27,
            "segment_destruction",
            "Pseudo-break recovering to new segment high",
            "线段假破坏后恢复并创新高",
            "Lesson 71",
            "A temporary dip followed by a higher high must not erase confirmed intermediate fractals.",
            "no_disappeared_confirmed_signal",
            _zigzag_bars(
                [(0, 100.0), (4, 107.0), (8, 103.0), (12, 111.0), (16, 104.0), (20, 108.0), (24, 106.0), (28, 115.0)],
                half_width=0.4,
                start_offset_days=27,
            ),
            {"break_type": "pseudo_break", "recovery_high": 115.0},
        )
    )
    fixtures.append(
        _make_fixture(
            28,
            "segment_destruction",
            "Case-2 gap break failing opposite feature fractal",
            "缺口第二种情况未形成反向特征分型",
            "Lesson 67",
            "Incomplete opposite confirmation keeps earlier emitted events untouched and deterministic.",
            "birth_k_immutable",
            _zigzag_bars(
                [(0, 100.0), (4, 106.0), (8, 102.0), (12, 113.0), (16, 108.5), (20, 111.5), (24, 109.0), (28, 114.5)],
                half_width=0.4,
                start_offset_days=28,
            ),
            {"break_type": "case2_unconfirmed"},
        )
    )
    fixtures.append(
        _make_fixture(
            29,
            "segment_destruction",
            "Case-2 gap break confirmed by opposite segment",
            "缺口第二种情况经反向线段确认破坏",
            "Lesson 71",
            "Once reversal follows through below the gap reference, prefix and full outputs stay identical.",
            "prefix_full_equivalence",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 105.0),
                    (8, 101.5),
                    (12, 113.0),
                    (16, 108.5),
                    (20, 111.0),
                    (24, 104.5),
                    (28, 107.0),
                    (32, 99.5),
                ],
                half_width=0.4,
                start_offset_days=29,
            ),
            {"break_type": "case2_confirmed"},
        )
    )
    fixtures.append(
        _make_fixture(
            30,
            "segment_destruction",
            "Rapid alternating whipsaw testing segment stability",
            "高频双向扫损检验信号出生时刻稳定性",
            "Lesson 79",
            "Whipsaw swings with gradually widening range expose look-ahead prominence filters immediately.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (3, 103.0),
                    (6, 99.0),
                    (9, 105.5),
                    (12, 97.5),
                    (15, 107.5),
                    (18, 96.0),
                    (21, 109.0),
                    (24, 95.0),
                ],
                half_width=0.4,
                start_offset_days=30,
            ),
            {"pattern": "expanding_whipsaw"},
        )
    )

    # Category 7: pivot_extension_expansion (CLB-031 to CLB-035)
    fixtures.append(
        _make_fixture(
            31,
            "pivot_extension_expansion",
            "Minimum three-stroke overlapping pivot formation",
            "三笔重叠构成最小中枢区间[ZD, ZG]",
            "Lesson 17",
            "Three overlapping strokes yield non-empty [ZD, ZG]; locked peaks/troughs remain immutable during overlap.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [(0, 96.0), (4, 106.0), (8, 100.0), (12, 105.0), (16, 101.0), (20, 109.0)],
                half_width=0.35,
                start_offset_days=31,
            ),
            {"ZD": 101.0, "ZG": 105.0, "stroke_count": 3},
        )
    )
    fixtures.append(
        _make_fixture(
            32,
            "pivot_extension_expansion",
            "Five-stroke pivot oscillation (extension)",
            "五笔中枢震荡延伸边界",
            "Lesson 18",
            "Repeated oscillations inside [ZD, ZG] must not cause earlier swing markers to shift or vanish.",
            "no_disappeared_confirmed_signal",
            _zigzag_bars(
                [
                    (0, 97.0),
                    (4, 106.0),
                    (8, 100.5),
                    (12, 105.5),
                    (16, 101.0),
                    (20, 105.2),
                    (24, 101.4),
                    (28, 108.5),
                ],
                half_width=0.35,
                start_offset_days=32,
            ),
            {"ZD": 101.0, "ZG": 105.2, "oscillation_strokes": 5},
        )
    )
    fixtures.append(
        _make_fixture(
            33,
            "pivot_extension_expansion",
            "Nine-stroke pivot expansion threshold",
            "九段/九笔中枢升级扩展阈值",
            "Lesson 20",
            "Extended nine-leg consolidation tests long-horizon causal memory without retroactive edits.",
            "birth_k_immutable",
            _zigzag_bars(
                [
                    (0, 98.0),
                    (3, 105.0),
                    (6, 100.0),
                    (9, 104.8),
                    (12, 100.4),
                    (15, 104.6),
                    (18, 100.8),
                    (21, 104.4),
                    (24, 101.0),
                    (27, 104.2),
                    (30, 101.2),
                    (33, 109.5),
                ],
                half_width=0.3,
                start_offset_days=33,
            ),
            {"expansion_legs": 9},
        )
    )
    fixtures.append(
        _make_fixture(
            34,
            "pivot_extension_expansion",
            "Third-type buy setup pulling back strictly above ZG",
            "第三类买点回踩严格高于ZG边界",
            "Lesson 20",
            "Breakout above ZG and pullback low staying above ZG preserves all prior pivot boundary locks.",
            "prefix_full_equivalence",
            _zigzag_bars(
                [
                    (0, 96.0),
                    (4, 105.0),
                    (8, 100.0),
                    (12, 104.5),
                    (16, 100.5),
                    (20, 111.0),
                    (24, 106.2),
                    (28, 114.0),
                ],
                half_width=0.35,
                start_offset_days=34,
            ),
            {"ZG": 104.5, "pullback_low": 106.2},
        )
    )
    fixtures.append(
        _make_fixture(
            35,
            "pivot_extension_expansion",
            "Failed third-type buy pulling back inside pivot",
            "伪三买回踩跌回中枢区间延续震荡",
            "Lesson 21",
            "A pullback re-entering [ZD, ZG] invalidates 3B continuation but must never erase prior breakout signals.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [
                    (0, 96.0),
                    (4, 105.0),
                    (8, 100.0),
                    (12, 104.5),
                    (16, 100.5),
                    (20, 110.5),
                    (24, 103.0),
                    (28, 106.0),
                    (32, 99.2),
                ],
                half_width=0.35,
                start_offset_days=35,
            ),
            {"ZG": 104.5, "pullback_low": 103.0},
        )
    )

    # Category 8: divergence_setup (CLB-036 to CLB-040)
    fixtures.append(
        _make_fixture(
            36,
            "divergence_setup",
            "Classic trend divergence (a+A+b+B+c weakening leg c)",
            "标准趋势背驰（a+A+b+B+c中c段衰竭）",
            "Lesson 24",
            "Decelerating final leg c after two pivots tests causal preservation when overall amplitude widens.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 106.0),
                    (8, 103.0),
                    (12, 105.5),
                    (16, 103.5),
                    (20, 113.0),
                    (24, 109.5),
                    (28, 112.2),
                    (32, 110.0),
                    (37, 114.2),
                    (41, 108.5),
                ],
                half_width=0.35,
                start_offset_days=36,
                volume_scale=1200.0,
            ),
            {"structure": "a+A+b+B+c", "leg_b_gain": 9.5, "leg_c_gain": 4.2},
        )
    )
    fixtures.append(
        _make_fixture(
            37,
            "divergence_setup",
            "Consolidation divergence (leg c weaker than leg a)",
            "盘整背驰（离开段c弱于进入段a）",
            "Lesson 25",
            "Single-pivot consolidation followed by a weaker exit leg keeps every prior structural lock immutable.",
            "no_disappeared_confirmed_signal",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 110.0),
                    (8, 105.5),
                    (12, 109.0),
                    (16, 106.0),
                    (21, 112.4),
                    (25, 105.0),
                ],
                half_width=0.35,
                start_offset_days=37,
            ),
            {"structure": "a+A+c", "leg_a_gain": 10.0, "leg_c_gain": 6.4},
        )
    )
    fixtures.append(
        _make_fixture(
            38,
            "divergence_setup",
            "Non-divergence acceleration trap (leg c stronger than b)",
            "非背驰加速段（c段强于b段）",
            "Lesson 24",
            "Accelerating leg c rapidly expands the series range; causal parsers must never erase earlier pivot markers.",
            "birth_k_immutable",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 105.0),
                    (8, 102.5),
                    (12, 104.8),
                    (16, 102.8),
                    (20, 108.5),
                    (24, 106.0),
                    (28, 108.0),
                    (32, 106.2),
                    (36, 120.0),
                ],
                half_width=0.4,
                start_offset_days=38,
            ),
            {"structure": "a+A+b+B+c_accel", "leg_b_gain": 5.7, "leg_c_gain": 13.8},
        )
    )
    fixtures.append(
        _make_fixture(
            39,
            "divergence_setup",
            "Small-to-large transfer sharp reversal boundary",
            "小转大无经典背驰急转边界",
            "Lesson 29",
            "Sudden steep selloff from a rising peak checks immediate lock integrity with zero look-ahead.",
            "prefix_full_equivalence",
            _zigzag_bars(
                [
                    (0, 100.0),
                    (4, 106.0),
                    (8, 103.5),
                    (12, 111.0),
                    (16, 108.0),
                    (20, 118.0),
                    (23, 104.0),
                    (27, 107.5),
                    (31, 98.0),
                ],
                half_width=0.45,
                start_offset_days=39,
            ),
            {"pattern": "small_to_large_reversal"},
        )
    )
    fixtures.append(
        _make_fixture(
            40,
            "divergence_setup",
            "Double-pivot descending exhaustion with volume decay",
            "双中枢下跌衰竭与递减量能边界",
            "Lesson 27",
            "Downward double-pivot exhaustion followed by rebound validates causal stability across declining swings.",
            "zero_retroactive_repaint",
            _zigzag_bars(
                [
                    (0, 120.0),
                    (4, 112.0),
                    (8, 115.5),
                    (12, 112.5),
                    (16, 115.0),
                    (20, 106.0),
                    (24, 109.2),
                    (28, 106.5),
                    (32, 108.8),
                    (37, 104.2),
                    (41, 110.5),
                ],
                half_width=0.35,
                start_offset_days=40,
                volume_scale=900.0,
            ),
            {"direction": "down", "structure": "a+A+b+B+c_exhaustion"},
        )
    )

    return fixtures


def build_dataset_document(fixtures: list[EdgeCaseFixture] | None = None) -> dict[str, Any]:
    """Wrap fixtures in a self-describing versioned JSON envelope with SHA-256."""
    items = fixtures if fixtures is not None else build_canon_edge_cases()
    payload = {
        "schema": DATASET_SCHEMA_VERSION,
        "governance": {
            "LIVE_TRADING_APPROVED": "NO",
            "real_capital_trades": 0,
            "synthetic_only": True,
        },
        "source_note": (
            "100% deterministically synthesized OHLCV patterns modeled on public "
            "ChanLun (108 lessons) geometric rules. Zero real market or brokerage data."
        ),
        "fixture_count": len(items),
        "categories": sorted({item.category for item in items}),
        "fixtures": [item.to_dict() for item in items],
    }
    digest = sha256_hex(canonical_json_bytes(payload))
    return {**payload, "dataset_sha256": digest}


def write_dataset(output_path: Path) -> dict[str, Any]:
    """Generate and write `canon_edge_cases_v1.json` deterministically."""
    doc = build_dataset_document()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return doc


def default_dataset_path() -> Path:
    """Resolve the bundled `canon_edge_cases_v1.json` dataset path."""
    bundled = Path(__file__).resolve().parent / "data" / "canon_edge_cases_v1.json"
    if bundled.is_file():
        return bundled
    return Path(__file__).resolve().parents[2] / "datasets" / "canon_edge_cases_v1.json"


def load_dataset(path: Path | None = None) -> tuple[list[EdgeCaseFixture], str]:
    """Load fixtures and verify dataset SHA-256 integrity."""
    target = path if path is not None else default_dataset_path()
    raw = json.loads(target.read_text(encoding="utf-8"))
    recorded_sha = str(raw.get("dataset_sha256", ""))
    unsigned_payload = {k: v for k, v in raw.items() if k != "dataset_sha256"}
    computed_sha = sha256_hex(canonical_json_bytes(unsigned_payload))
    if recorded_sha and recorded_sha != computed_sha:
        raise ValueError(
            f"Dataset integrity mismatch in {target}: recorded={recorded_sha}, computed={computed_sha}"
        )
    fixtures = [EdgeCaseFixture.from_dict(item) for item in raw["fixtures"]]
    return fixtures, computed_sha
