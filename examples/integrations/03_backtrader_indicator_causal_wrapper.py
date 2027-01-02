# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Zero-dependency Backtrader-style line-buffer indicator wrapper for `bars[:k+1]` causal replay.

Allows wrapping any Backtrader-style incremental (`next()`) or hybrid vector (`once()`) indicator
using lightweight `0` / `-offset` relative line buffers (`self.data.high[0]`, `self.data.low[-1]`,
`self.lines.fractal[-1] = ...`) WITHOUT installing C-extension or `backtrader` wheels, while also
remaining duck-type compatible with real `bt.Indicator` classes.

Runs `sub[:K+1]` (`bars[:k+1]`) prefix-truncation replay via `chanlun_bench.evaluate_fixture` AND
`T1 (K=40)` vs `T2 (K=80)` CSV snapshot auditing to contrast:
  1. `RetroactiveSwingBacktraderIndicator`: overwrites earlier `lines.pivot[-offset]` slots when a
     new swing extreme arrives -> caught immediately by `bars[:k+1]` replay.
  2. `CausalRightBarBacktraderIndicator`: writes exclusively to confirmed current slot `lines` after
     the right bar closes (`birth_k = k`) -> `0.00%` retroactive repaint across all prefixes.

100% Python standard library. Compatible with Python 3.10-3.13 under both normal and `-O` modes.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import sys
import tempfile
from typing import Callable

_REPO_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))

from chanlun_bench import Bar, EdgeCaseFixture, Signal, evaluate_fixture  # noqa: E402
from chanlun_bench.csv_audit import CsvAuditSummary, audit_csv_snapshots  # noqa: E402


class RelativeLineBuffer:
    """Lightweight Backtrader-compatible relative index buffer (`buf[0]` is current bar, `buf[-1]` prior)."""

    def __init__(self) -> None:
        self._values: list[float] = []
        self._cursor: int = -1

    def advance(self, default_val: float = float("nan")) -> None:
        self._values.append(default_val)
        self._cursor = len(self._values) - 1

    def __len__(self) -> int:
        return self._cursor + 1

    def __getitem__(self, rel_idx: int) -> float:
        pos = self._cursor + int(rel_idx)
        if pos < 0 or pos > self._cursor:
            raise IndexError(f"Line buffer out-of-bounds access at rel_idx={rel_idx} (cursor={self._cursor})")
        return self._values[pos]

    def __setitem__(self, rel_idx: int, value: float) -> None:
        pos = self._cursor + int(rel_idx)
        if pos < 0 or pos > self._cursor:
            raise IndexError(f"Line buffer out-of-bounds write at rel_idx={rel_idx} (cursor={self._cursor})")
        self._values[pos] = float(value)

    def raw_history(self) -> list[float]:
        return list(self._values)


class DataFeedNamespace:
    """Backtrader-style `self.data` feed exposing `open`, `high`, `low`, `close`, `volume` lines."""

    def __init__(self) -> None:
        self.open = RelativeLineBuffer()
        self.high = RelativeLineBuffer()
        self.low = RelativeLineBuffer()
        self.close = RelativeLineBuffer()
        self.volume = RelativeLineBuffer()

    def push_bar(self, bar: Bar) -> None:
        self.open.advance(bar.open)
        self.high.advance(bar.high)
        self.low.advance(bar.low)
        self.close.advance(bar.close)
        self.volume.advance(bar.volume)

    def __len__(self) -> int:
        return len(self.close)


class OutputLinesNamespace:
    """Backtrader-style `self.lines` output container tracking structural kind & price buffers."""

    def __init__(self) -> None:
        # +1.0 = FRACTAL_TOP, -1.0 = FRACTAL_BOTTOM, NaN = none
        self.pivot_dir = RelativeLineBuffer()
        self.pivot_price = RelativeLineBuffer()
        self.anchor_offset = RelativeLineBuffer()

    def advance_all(self) -> None:
        self.pivot_dir.advance(float("nan"))
        self.pivot_price.advance(float("nan"))
        self.anchor_offset.advance(0.0)


class BacktraderStyleIndicatorProtocol:
    """Base protocol matching Backtrader `next()` / `once()` indicator lifecycle."""

    def __init__(self, data: DataFeedNamespace) -> None:
        self.data = data
        self.lines = OutputLinesNamespace()

    def next(self) -> None:
        raise NotImplementedError


class RetroactiveSwingBacktraderIndicator(BacktraderStyleIndicatorProtocol):
    """Anti-pattern indicator: retroactively clears and shifts historical `lines.pivot_dir[-k]`."""

    def __init__(self, data: DataFeedNamespace) -> None:
        super().__init__(data)
        self._last_top_bar: int | None = None
        self._last_top_val: float = -math.inf

    def next(self) -> None:
        n = len(self.data)
        curr_idx = n - 1
        if n < 3:
            return
        h_prev2, h_prev1, h_curr = self.data.high[-2], self.data.high[-1], self.data.high[0]
        l_prev2, l_prev1, l_curr = self.data.low[-2], self.data.low[-1], self.data.low[0]

        # Candidate peak at bar curr_idx - 1
        if h_prev1 > h_prev2 and h_prev1 > h_curr:
            # BUG / REPAINT TRAP: if a higher peak forms within 8 bars of previous top,
            # retroactively erase the earlier confirmed top buffer slot in `self.lines`!
            if self._last_top_bar is not None and (curr_idx - 1 - self._last_top_bar) <= 8:
                if h_prev1 > self._last_top_val:
                    old_rel = self._last_top_bar - curr_idx
                    self.lines.pivot_dir[old_rel] = float("nan")
                    self.lines.pivot_price[old_rel] = float("nan")
            self.lines.pivot_dir[-1] = 1.0
            self.lines.pivot_price[-1] = h_prev1
            self._last_top_bar = curr_idx - 1
            self._last_top_val = h_prev1
        elif l_prev1 < l_prev2 and l_prev1 < l_curr:
            self.lines.pivot_dir[-1] = -1.0
            self.lines.pivot_price[-1] = l_prev1


class CausalRightBarBacktraderIndicator(BacktraderStyleIndicatorProtocol):
    """Causal indicator: records immutable L1 fractal confirmation at `self.lines` slot `[0]` (`birth_k`)."""

    def next(self) -> None:
        n = len(self.data)
        if n < 3:
            return
        h_prev2, h_prev1, h_curr = self.data.high[-2], self.data.high[-1], self.data.high[0]
        l_prev2, l_prev1, l_curr = self.data.low[-2], self.data.low[-1], self.data.low[0]

        if h_prev1 > h_prev2 and h_prev1 > h_curr and l_prev1 > l_prev2 and l_prev1 > l_curr:
            # Emit at [0] (confirmation bar k) with anchor_offset = -1 pointing to extreme bar k-1.
            # Never touches any negative index `self.lines.*[-m]`!
            self.lines.pivot_dir[0] = 1.0
            self.lines.pivot_price[0] = h_prev1
            self.lines.anchor_offset[0] = -1.0
        elif l_prev1 < l_prev2 and l_prev1 < l_curr and h_prev1 < h_prev2 and h_prev1 < h_curr:
            self.lines.pivot_dir[0] = -1.0
            self.lines.pivot_price[0] = l_prev1
            self.lines.anchor_offset[0] = -1.0


class BacktraderCausalWrapperAdapter:
    """`chanlun-bench` adapter wrapping any `BacktraderStyleIndicatorProtocol` factory."""

    version = "0.2.1"
    role = "backtrader_wrapper"

    def __init__(
        self,
        name: str,
        indicator_factory: Callable[[DataFeedNamespace], BacktraderStyleIndicatorProtocol],
        *,
        writes_retroactive_slots: bool = False,
    ) -> None:
        self.name = name
        self.description = f"Lightweight Backtrader line-buffer wrapper ({name})"
        self._factory = indicator_factory
        self._writes_retroactive_slots = writes_retroactive_slots

    def run(self, bars: list[Bar]) -> list[Signal]:
        feed = DataFeedNamespace()
        ind = self._factory(feed)
        for bar in bars:
            feed.push_bar(bar)
            ind.lines.advance_all()
            ind.next()

        dirs = ind.lines.pivot_dir.raw_history()
        prices = ind.lines.pivot_price.raw_history()
        offsets = ind.lines.anchor_offset.raw_history()

        signals: list[Signal] = []
        for idx, d_val in enumerate(dirs):
            if math.isnan(d_val):
                continue
            kind = "L1_FRACTAL_TOP" if d_val > 0 else "L1_FRACTAL_BOTTOM"
            if self._writes_retroactive_slots:
                anchor_idx = idx
                birth_k = min(len(bars) - 1, idx + 1)
            else:
                anchor_idx = max(0, idx + int(round(offsets[idx])))
                birth_k = idx
            anchor_bar = bars[anchor_idx]
            signals.append(
                Signal(
                    signal_id=f"{kind}@{anchor_bar.index}",
                    kind=kind,
                    bar_index=anchor_bar.index,
                    birth_k=birth_k,
                    price=prices[idx],
                    ts=anchor_bar.ts,
                )
            )
        return signals


def build_80bar_fixture() -> EdgeCaseFixture:
    """Create an 80-bar fixture with stepped higher highs (bars 31..39..43) exposing retroactive erasure."""
    base_dt = datetime(2026, 5, 4, 0, 0, tzinfo=timezone.utc)
    # Wave with closely spaced stepped peaks around T1=40 (bar 34 peak=109, bar 38 peak=111, bar 41 peak=114)
    profile: list[float] = []
    for k in range(80):
        mod = k % 10
        base = 100.0 + (k * 0.18)
        wave = (mod * 1.1) if mod <= 5 else ((10 - mod) * 1.1)
        val = base + wave
        if k == 37:
            val = 108.5
        elif k == 38:
            val = 111.2
        elif k == 39:
            val = 109.4
        elif k == 40:
            val = 110.1
        elif k == 41:
            val = 114.6
        elif k == 42:
            val = 111.0
        profile.append(round(val, 4))

    bars: list[Bar] = []
    for idx, mid in enumerate(profile):
        ts = (base_dt + timedelta(hours=idx)).strftime("%Y-%m-%dT%H:%M:%SZ")
        bars.append(
            Bar(
                index=idx,
                ts=ts,
                open=round(mid - 0.25, 4),
                high=round(mid + 0.80, 4),
                low=round(mid - 0.80, 4),
                close=round(mid + 0.20, 4),
                volume=1000.0 + idx * 5.0,
            )
        )
    return EdgeCaseFixture(
        case_id="BT-80BAR-REPLAY",
        category="fractal_boundary",
        title_en="80-Bar Stepped Peak Backtrader Line-Buffer Causal Test",
        title_zh="80 根 K 线阶梯冲高 Backtrader 线缓冲因果回放测试",
        lesson_ref="Lesson 62 & 65 right-bar confirmation vs retroactive buffer overwrite",
        expected_invariant="Strictly causal line buffer emits 0 disappeared and 0 mutated signals.",
        causal_property="Signals written at current slot [0] remain immutable across all prefixes.",
        min_prefix_k=5,
        parameters={"total_bars": 80, "t1_cutoff": 40},
        bars=bars,
    )


def _export_signals_csv(
    signals: list[Signal],
    bars: list[Bar],
    out_path: Path,
    *,
    stamp_at_birth_k: bool,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["timestamp", "signal_id", "kind", "price", "confirm_ts"]
        )
        writer.writeheader()
        for sig in signals:
            confirm_ts = bars[sig.birth_k].ts if 0 <= sig.birth_k < len(bars) else sig.ts
            event_ts = confirm_ts if stamp_at_birth_k else sig.ts
            writer.writerow(
                {
                    "timestamp": event_ts,
                    "signal_id": sig.signal_id,
                    "kind": sig.kind,
                    "price": f"{sig.price:.4f}",
                    "confirm_ts": confirm_ts,
                }
            )


def run_demo_suite(work_dir: Path) -> tuple[object, object, CsvAuditSummary, CsvAuditSummary]:
    fixture = build_80bar_fixture()
    bad_adapter = BacktraderCausalWrapperAdapter(
        "bt_retroactive_swing_rewriter",
        RetroactiveSwingBacktraderIndicator,
        writes_retroactive_slots=True,
    )
    good_adapter = BacktraderCausalWrapperAdapter(
        "bt_causal_right_bar_fractal",
        CausalRightBarBacktraderIndicator,
        writes_retroactive_slots=False,
    )

    bad_replay = evaluate_fixture(bad_adapter, fixture)
    good_replay = evaluate_fixture(good_adapter, fixture)

    bars_t1 = fixture.bars[:40]
    bars_t2 = fixture.bars[:80]
    cutoff_ts = bars_t1[-1].ts

    bad_t1 = work_dir / "bt_bad_t1_k40.csv"
    bad_t2 = work_dir / "bt_bad_t2_k80.csv"
    _export_signals_csv(bad_adapter.run(bars_t1), bars_t1, bad_t1, stamp_at_birth_k=False)
    _export_signals_csv(bad_adapter.run(bars_t2), bars_t2, bad_t2, stamp_at_birth_k=False)

    good_t1 = work_dir / "bt_good_t1_k40.csv"
    good_t2 = work_dir / "bt_good_t2_k80.csv"
    _export_signals_csv(good_adapter.run(bars_t1), bars_t1, good_t1, stamp_at_birth_k=True)
    _export_signals_csv(good_adapter.run(bars_t2), bars_t2, good_t2, stamp_at_birth_k=True)

    bad_csv = audit_csv_snapshots(
        bad_t1, bad_t2, platform="python", cutoff_ts=cutoff_ts, case_name="bt_rewriter_k40_vs_k80"
    )
    good_csv = audit_csv_snapshots(
        good_t1, good_t2, platform="python", cutoff_ts=cutoff_ts, case_name="bt_causal_k40_vs_k80"
    )
    return bad_replay, good_replay, bad_csv, good_csv


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="chanlun_bench_bt_") as tmp:
        bad_rep, good_rep, bad_csv, good_csv = run_demo_suite(Path(tmp))

    print("=== 03 · Backtrader Line-Buffer `sub[:K+1]` Replay & CSV Snapshot Audit ===")
    print(
        f"[REPLAY] bt_retroactive_swing_rewriter: passed={bad_rep.passed_causal_check} "
        f"disappeared={bad_rep.disappeared_signals} repaint={bad_rep.retroactive_repaint_rate * 100.0:.2f}%"
    )
    print(
        f"[REPLAY] bt_causal_right_bar_fractal:   passed={good_rep.passed_causal_check} "
        f"disappeared={good_rep.disappeared_signals} repaint={good_rep.retroactive_repaint_rate * 100.0:.2f}%"
    )
    print(
        f"[{bad_csv.status}] {bad_csv.case_name}: disappeared={bad_csv.disappeared_signals} "
        f"repaint={bad_csv.overall_repaint_rate * 100.0:.2f}%"
    )
    print(
        f"[{good_csv.status}] {good_csv.case_name}: unchanged={good_csv.unchanged_signals}/{good_csv.total_early_in_window} "
        f"repaint={good_csv.overall_repaint_rate * 100.0:.2f}%"
    )

    if bad_rep.passed_causal_check or bad_rep.disappeared_signals < 1:
        raise RuntimeError("Expected retroactive Backtrader indicator to fail `bars[:k+1]` causal replay.")
    if not good_rep.passed_causal_check or good_rep.retroactive_repaint_rate != 0.0:
        raise RuntimeError("Expected causal Backtrader indicator to pass `bars[:k+1]` with 0.00% repaint.")
    if bad_csv.status != "REPAINT_DETECTED":
        raise RuntimeError("Expected T1 vs T2 CSV snapshot audit to catch Backtrader buffer rewrite.")
    if good_csv.status != "PASS" or not good_csv.passed:
        raise RuntimeError("Expected causal Backtrader CSV snapshot audit to PASS.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
