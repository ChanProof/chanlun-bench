# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Built-in reference baselines for validating the causal replay harness.

Two deliberately contrasting baselines are provided:
1. `NaiveGlobalSwingBaseline`: intentionally exhibits look-ahead repainting
   via mutable slot assignment and global full-window range pruning.
2. `StrictCausalFractalBaseline`: minimal Lesson-62/65 K-bar inclusion merger
   and post-seal fractal detector achieving 0.00% retroactive repainting.
   (Note: a reference causal baseline, not a full multi-level ChanLun engine.)
"""

from __future__ import annotations

from dataclasses import dataclass

from chanlun_bench.models import Bar, Signal


class NaiveGlobalSwingBaseline:
    """Reference negative baseline exhibiting look-ahead repainting defects."""

    name = "naive_global_swing"
    version = "0.1.0"
    role = "built_in_negative_baseline"
    description = (
        "Intentionally non-causal swing baseline using mutable slot IDs and global "
        "prefix-range prominence pruning to verify the harness catches repainting."
    )

    def __init__(self, prominence_ratio: float = 0.24) -> None:
        self.prominence_ratio = prominence_ratio

    def run(self, bars: list[Bar]) -> list[Signal]:
        if len(bars) < 3:
            return []

        global_high = max(bar.high for bar in bars)
        global_low = min(bar.low for bar in bars)
        global_range = max(1e-9, global_high - global_low)
        min_prominence = self.prominence_ratio * global_range

        candidates: list[tuple[str, int, float]] = []
        for idx in range(1, len(bars) - 1):
            prev_bar = bars[idx - 1]
            curr_bar = bars[idx]
            next_bar = bars[idx + 1]
            if curr_bar.high >= prev_bar.high and curr_bar.high >= next_bar.high:
                local_min = min(prev_bar.low, curr_bar.low, next_bar.low)
                if (curr_bar.high - local_min) >= min_prominence:
                    candidates.append(("SWING_TOP", idx, curr_bar.high))
            elif curr_bar.low <= prev_bar.low and curr_bar.low <= next_bar.low:
                local_max = max(prev_bar.high, curr_bar.high, next_bar.high)
                if (local_max - curr_bar.low) >= min_prominence:
                    candidates.append(("SWING_BOTTOM", idx, curr_bar.low))

        # Compress consecutive same-kind extrema by keeping the most extreme point.
        merged_swings: list[tuple[str, int, float]] = []
        for kind, idx, price in candidates:
            if not merged_swings or merged_swings[-1][0] != kind:
                merged_swings.append((kind, idx, price))
            else:
                prev_kind, prev_idx, prev_price = merged_swings[-1]
                if (kind == "SWING_TOP" and price >= prev_price) or (
                    kind == "SWING_BOTTOM" and price <= prev_price
                ):
                    merged_swings[-1] = (prev_kind, idx, price)

        cutoff_k = len(bars) - 1
        signals: list[Signal] = []
        for slot_idx, (kind, bar_idx, price) in enumerate(merged_swings):
            signals.append(
                Signal(
                    signal_id=f"swing_slot_{slot_idx}",
                    kind=kind,
                    bar_index=bar_idx,
                    birth_k=cutoff_k,
                    price=price,
                    ts=bars[bar_idx].ts,
                    meta={"slot": slot_idx, "prominence_threshold": round(min_prominence, 6)},
                )
            )
        return signals


@dataclass
class _MergedBar:
    high: float
    low: float
    anchor_high_idx: int
    anchor_low_idx: int


class StrictCausalFractalBaseline:
    """Minimal causal Lesson-62/65 inclusion merger and post-seal fractal detector."""

    name = "strict_causal_fractal"
    version = "0.1.0"
    role = "built_in_causal_baseline"
    description = (
        "Reference causal fractal baseline: merges K-bar inclusion left-to-right and "
        "emits a fractal only after its right-shoulder merged bar is permanently sealed."
    )

    def run(self, bars: list[Bar]) -> list[Signal]:
        merged: list[_MergedBar] = []
        direction = 1
        signals: list[Signal] = []

        for bar in bars:
            if not merged:
                merged.append(
                    _MergedBar(
                        high=bar.high,
                        low=bar.low,
                        anchor_high_idx=bar.index,
                        anchor_low_idx=bar.index,
                    )
                )
                continue

            prev = merged[-1]
            is_included = (bar.high <= prev.high and bar.low >= prev.low) or (
                prev.high <= bar.high and prev.low >= bar.low
            )
            if is_included:
                if direction >= 0:
                    new_high = max(prev.high, bar.high)
                    new_low = max(prev.low, bar.low)
                    high_idx = bar.index if bar.high > prev.high else prev.anchor_high_idx
                    low_idx = bar.index if bar.low > prev.low else prev.anchor_low_idx
                else:
                    new_high = min(prev.high, bar.high)
                    new_low = min(prev.low, bar.low)
                    high_idx = bar.index if bar.high < prev.high else prev.anchor_high_idx
                    low_idx = bar.index if bar.low < prev.low else prev.anchor_low_idx
                merged[-1] = _MergedBar(
                    high=new_high,
                    low=new_low,
                    anchor_high_idx=high_idx,
                    anchor_low_idx=low_idx,
                )
                continue

            if bar.high > prev.high and bar.low >= prev.low:
                direction = 1
            elif bar.low < prev.low and bar.high <= prev.high:
                direction = -1
            else:
                direction = 1 if bar.high > prev.high else -1

            merged.append(
                _MergedBar(
                    high=bar.high,
                    low=bar.low,
                    anchor_high_idx=bar.index,
                    anchor_low_idx=bar.index,
                )
            )

            # Once a new non-included bar appends, merged[-4], merged[-3], and merged[-2]
            # are permanently sealed against all future inclusion merges.
            if len(merged) >= 4:
                left = merged[-4]
                mid = merged[-3]
                right = merged[-2]
                if mid.high > left.high and mid.high > right.high and mid.low > left.low and mid.low > right.low:
                    anchor_idx = mid.anchor_high_idx
                    signals.append(
                        Signal(
                            signal_id=f"FRACTAL_TOP:{anchor_idx}",
                            kind="FRACTAL_TOP",
                            bar_index=anchor_idx,
                            birth_k=bar.index,
                            price=mid.high,
                            ts=bars[anchor_idx].ts,
                            meta={"sealed_at_merged_len": len(merged)},
                        )
                    )
                elif (
                    mid.low < left.low
                    and mid.low < right.low
                    and mid.high < left.high
                    and mid.high < right.high
                ):
                    anchor_idx = mid.anchor_low_idx
                    signals.append(
                        Signal(
                            signal_id=f"FRACTAL_BOTTOM:{anchor_idx}",
                            kind="FRACTAL_BOTTOM",
                            bar_index=anchor_idx,
                            birth_k=bar.index,
                            price=mid.low,
                            ts=bars[anchor_idx].ts,
                            meta={"sealed_at_merged_len": len(merged)},
                        )
                    )

        return signals
