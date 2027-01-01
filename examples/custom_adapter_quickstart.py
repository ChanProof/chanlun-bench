# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Minimal example: test your own ChanLun/quant parser with bars[:k+1] causal replay."""

from __future__ import annotations

from chanlun_bench import Bar, Signal, build_canon_edge_cases, evaluate_adapter


class SimpleCausalPivotAdapter:
    """Example strictly causal 3-bar pivot detector (zero look-ahead)."""

    name = "example_causal_3bar"
    version = "0.1.0"
    role = "custom_example"
    description = "Emits locked 3-bar local peaks/troughs only after bar i+1 closes."

    def run(self, bars: list[Bar]) -> list[Signal]:
        signals: list[Signal] = []
        # At prefix length len(bars), index i is strictly causal only once i + 1 exists.
        for i in range(1, len(bars) - 1):
            prev_b, curr_b, next_b = bars[i - 1], bars[i], bars[i + 1]
            if curr_b.high > prev_b.high and curr_b.high > next_b.high:
                signals.append(
                    Signal(
                        signal_id=f"TOP@{curr_b.index}",
                        kind="FRACTAL_TOP",
                        bar_index=curr_b.index,
                        birth_k=i + 1,
                        price=curr_b.high,
                        ts=curr_b.ts,
                    )
                )
            elif curr_b.low < prev_b.low and curr_b.low < next_b.low:
                signals.append(
                    Signal(
                        signal_id=f"BOT@{curr_b.index}",
                        kind="FRACTAL_BOTTOM",
                        bar_index=curr_b.index,
                        birth_k=i + 1,
                        price=curr_b.low,
                        ts=curr_b.ts,
                    )
                )
        return signals


def main() -> None:
    fixtures = build_canon_edge_cases()
    summary = evaluate_adapter(SimpleCausalPivotAdapter(), fixtures)
    print(f"Adapter:            {summary.adapter_name}")
    print(f"Cases passed:       {summary.cases_passed}/{summary.cases_evaluated}")
    print(f"Emitted signals:    {summary.total_emitted_signals}")
    print(f"Retroactive repaint:{summary.retroactive_repaint_rate * 100:.2f}%")
    print(f"Disappeared rate:   {summary.disappeared_signal_rate * 100:.2f}%")
    print(f"Timestamp shift:    {summary.timestamp_shift_rate * 100:.2f}%")
    print(f"Future index leaks: {summary.future_index_leak_count}")
    assert summary.cases_passed == summary.cases_evaluated
    assert summary.retroactive_repaint_rate == 0.0
    assert summary.future_index_leak_count == 0


if __name__ == "__main__":
    main()
