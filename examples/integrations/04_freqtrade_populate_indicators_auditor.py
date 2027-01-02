# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Freqtrade `populate_indicators(dataframe, metadata)` one-line T1 vs T2 truncation auditor.

Why Freqtrade strategies silently leak future bars:
  In Freqtrade backtesting (`freqtrade backtesting`), `populate_indicators(dataframe, metadata)` is
  called ONCE on the entire historical DataFrame! Any vectorized whole-table operation inside
  `populate_indicators`—such as `.shift(-1)`, whole-column `min()/max()` scaling, or unaligned pivot
  windows—silently peeks at future bars during backtesting, then fails or drifts in live `dry_run`.

This script provides:
  1. A one-line reusable auditor `audit_freqtrade_populate_indicators(populate_fn, candles, ...)`
     that runs `populate_fn` on `candles[:t1_k]` (`T1`) vs `candles[:t2_k]` (`T2`), exports both
     structural signal snapshots, and runs `chanlun_bench.csv_audit.audit_csv_snapshots`.
     Works with both real `pandas.DataFrame` strategies and zero-dependency stdlib candle tables!
  2. A runnable demonstration catching `.shift(-1)` + whole-table normalization leaks (`K=40` vs `K=80`)
     alongside a strictly causal right-aligned `populate_indicators` reference (`0.00%` repaint).

100% Python standard library. Compatible with Python 3.10-3.13 under both normal and `-O` modes.
"""

from __future__ import annotations

import copy
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile
from typing import Any, Callable

_REPO_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))

from chanlun_bench.csv_audit import CsvAuditSummary, audit_csv_snapshots  # noqa: E402


class StdlibFreqtradeFrame:
    """Zero-dependency columnar table mimicking Freqtrade's `dataframe` (`date`, `open`, `high`, `low`, `close`)."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows: list[dict[str, Any]] = [dict(r) for r in rows]

    def __len__(self) -> int:
        return len(self._rows)

    def slice_prefix(self, k: int) -> "StdlibFreqtradeFrame":
        return StdlibFreqtradeFrame(copy.deepcopy(self._rows[:k]))

    def column(self, name: str) -> list[Any]:
        return [r.get(name) for r in self._rows]

    def set_column(self, name: str, values: list[Any]) -> None:
        if len(values) != len(self._rows):
            raise ValueError(f"Column {name!r} length {len(values)} != frame length {len(self._rows)}")
        for row, val in zip(self._rows, values):
            row[name] = val

    def to_records(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._rows]


def build_80bar_freqtrade_candles() -> StdlibFreqtradeFrame:
    """Generate 80 deterministic 15m candles with a post-K40 volatility expansion."""
    base_dt = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)
    rows: list[dict[str, Any]] = []
    for k in range(80):
        # First 40 bars trade in [98..112]; bars 41..80 expand up to 132 (exposing whole-table max() leaks!)
        phase = k % 12
        swing = phase * 1.15 if phase <= 6 else (12 - phase) * 1.15
        regime_lift = 0.0 if k < 40 else (k - 39) * 0.55
        mid = round(100.0 + swing + regime_lift, 4)
        if k == 39:
            mid = 109.2
        elif k == 40:
            mid = 113.8
        dt_iso = (base_dt + timedelta(minutes=15 * k)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append(
            {
                "date": dt_iso,
                "open": round(mid - 0.25, 4),
                "high": round(mid + 0.75, 4),
                "low": round(mid - 0.75, 4),
                "close": round(mid + 0.15, 4),
                "volume": 500.0 + (k % 9) * 40.0,
            }
        )
    return StdlibFreqtradeFrame(rows)


def leaky_populate_indicators(
    dataframe: StdlibFreqtradeFrame, metadata: dict[str, Any]
) -> StdlibFreqtradeFrame:
    """Anti-pattern Freqtrade `populate_indicators` combining `.shift(-1)` and whole-table `max()`."""
    _ = metadata
    highs = [float(x) for x in dataframe.column("high")]
    lows = [float(x) for x in dataframe.column("low")]
    closes = [float(x) for x in dataframe.column("close")]
    n = len(dataframe)

    # TRAP 1: Whole-table global max/min normalization (`dataframe['high'].max()`)
    # When `T2 (K=80)` reaches 132.0 instead of `T1 (K=40)` max 110.0, normalized historical values shift!
    global_high = max(highs) if highs else 1.0
    global_low = min(lows) if lows else 0.0
    span = max(1e-9, global_high - global_low)

    # TRAP 2: `.shift(-1)` peeking one bar into the future (`high[i] > high[i + 1]`)
    sig_kinds: list[str] = [""] * n
    sig_prices: list[float] = [0.0] * n

    for i in range(1, n):
        next_high = highs[i + 1] if (i + 1) < n else highs[i] - 0.01  # shift(-1) fill boundary bug!
        norm_pos = (closes[i] - global_low) / span
        if highs[i] > highs[i - 1] and highs[i] > next_high:
            # Because `norm_pos` depends on whole-table `global_high`, historical classification mutates!
            sig_kinds[i] = "FT_UPPER_ZONE_FRACTAL" if norm_pos >= 0.55 else "FT_MID_ZONE_FRACTAL"
            sig_prices[i] = round(highs[i], 4)
        elif (i + 1) < n and lows[i] < lows[i - 1] and lows[i] < lows[i + 1] and norm_pos < 0.25:
            sig_kinds[i] = "FT_LOWER_ZONE_FRACTAL"
            sig_prices[i] = round(lows[i], 4)

    dataframe.set_column("structure_signal", sig_kinds)
    dataframe.set_column("structure_price", sig_prices)
    return dataframe


def causal_populate_indicators(
    dataframe: StdlibFreqtradeFrame, metadata: dict[str, Any]
) -> StdlibFreqtradeFrame:
    """Causal Freqtrade `populate_indicators`: strictly trailing window + right-bar confirmation (`shift(+1)`)."""
    _ = metadata
    highs = [float(x) for x in dataframe.column("high")]
    lows = [float(x) for x in dataframe.column("low")]
    n = len(dataframe)

    sig_kinds: list[str] = [""] * n
    sig_prices: list[float] = [0.0] * n

    # At bar `i` (confirmation bar), evaluate whether bar `i - 1` completed a 3-bar L1 fractal
    # using ONLY trailing history `[max(0, i - 20) .. i]` (strictly right-aligned, zero future peek).
    for i in range(2, n):
        trail_high = max(highs[max(0, i - 20) : i + 1])
        trail_low = min(lows[max(0, i - 20) : i + 1])
        trail_span = max(1e-9, trail_high - trail_low)

        h0, h1, h2 = highs[i - 2], highs[i - 1], highs[i]
        l0, l1, l2 = lows[i - 2], lows[i - 1], lows[i]

        if h1 > h0 and h1 > h2 and l1 > l0 and l1 > l2:
            rel_level = (h1 - trail_low) / trail_span
            sig_kinds[i] = "FT_CAUSAL_TOP_HIGH" if rel_level >= 0.55 else "FT_CAUSAL_TOP_MID"
            sig_prices[i] = round(h1, 4)
        elif l1 < l0 and l1 < l2 and h1 < h0 and h1 < h2:
            sig_kinds[i] = "FT_CAUSAL_BOTTOM"
            sig_prices[i] = round(l1, 4)

    dataframe.set_column("structure_signal", sig_kinds)
    dataframe.set_column("structure_price", sig_prices)
    return dataframe


def _slice_any_frame(frame: Any, k: int) -> Any:
    """Slice either a `StdlibFreqtradeFrame` or a real `pandas.DataFrame` cleanly up to `k` rows."""
    if isinstance(frame, StdlibFreqtradeFrame):
        return frame.slice_prefix(k)
    if hasattr(frame, "iloc"):
        return frame.iloc[:k].copy(deep=True)
    raise TypeError(f"Unsupported dataframe type: {type(frame).__name__}")


def _extract_records_from_any_frame(frame: Any) -> list[dict[str, Any]]:
    if isinstance(frame, StdlibFreqtradeFrame):
        return frame.to_records()
    if hasattr(frame, "to_dict"):
        return list(frame.to_dict(orient="records"))
    raise TypeError(f"Unsupported dataframe type: {type(frame).__name__}")


def audit_freqtrade_populate_indicators(
    populate_fn: Callable[[Any, dict[str, Any]], Any],
    candles: Any,
    *,
    t1_k: int = 40,
    t2_k: int = 80,
    signal_col: str = "structure_signal",
    price_col: str = "structure_price",
    pair: str = "SERIES_01",
    case_name: str = "freqtrade_populate_audit",
    work_dir: Path | None = None,
) -> CsvAuditSummary:
    """One-line truncation auditor for Freqtrade `populate_indicators(dataframe, metadata)`."""
    meta = {"pair": pair}
    df_t1 = populate_fn(_slice_any_frame(candles, t1_k), dict(meta))
    df_t2 = populate_fn(_slice_any_frame(candles, t2_k), dict(meta))

    recs_t1 = _extract_records_from_any_frame(df_t1)
    recs_t2 = _extract_records_from_any_frame(df_t2)
    if not recs_t1:
        raise ValueError("T1 dataframe slice is empty.")
    cutoff_ts = str(recs_t1[-1]["date"])

    def write_snapshot(records: list[dict[str, Any]], csv_path: Path) -> None:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["timestamp", "symbol", "kind", "price"])
            writer.writeheader()
            for r in records:
                kind = str(r.get(signal_col) or "").strip()
                if not kind:
                    continue
                price_val = float(r.get(price_col) if r.get(price_col) else r["close"])
                writer.writerow(
                    {
                        "timestamp": str(r["date"]),
                        "symbol": pair,
                        "kind": kind,
                        "price": f"{price_val:.4f}",
                    }
                )

    if work_dir is not None:
        early_csv = work_dir / f"{case_name}_t1.csv"
        late_csv = work_dir / f"{case_name}_t2.csv"
        write_snapshot(recs_t1, early_csv)
        write_snapshot(recs_t2, late_csv)
        return audit_csv_snapshots(
            early_csv, late_csv, platform="python", cutoff_ts=cutoff_ts, case_name=case_name
        )

    with tempfile.TemporaryDirectory(prefix="chanlun_bench_ft_") as tmp:
        tmp_path = Path(tmp)
        early_csv = tmp_path / f"{case_name}_t1.csv"
        late_csv = tmp_path / f"{case_name}_t2.csv"
        write_snapshot(recs_t1, early_csv)
        write_snapshot(recs_t2, late_csv)
        return audit_csv_snapshots(
            early_csv, late_csv, platform="python", cutoff_ts=cutoff_ts, case_name=case_name
        )


def main() -> int:
    candles = build_80bar_freqtrade_candles()

    leaky_sum = audit_freqtrade_populate_indicators(
        leaky_populate_indicators,
        candles,
        t1_k=40,
        t2_k=80,
        case_name="freqtrade_leaky_shift_and_global_max",
    )
    causal_sum = audit_freqtrade_populate_indicators(
        causal_populate_indicators,
        candles,
        t1_k=40,
        t2_k=80,
        case_name="freqtrade_causal_trailing_window",
    )

    print("=== 04 · Freqtrade `populate_indicators` T1 (K=40) vs T2 (K=80) Truncation Audit ===")
    for s in (leaky_sum, causal_sum):
        print(
            f"[{s.status}] {s.case_name}: unchanged={s.unchanged_signals}/{s.total_early_in_window} "
            f"disappeared={s.disappeared_signals} backfilled={s.backfilled_signals} "
            f"mutated={s.mutated_signals} post_cutoff={s.new_post_cutoff_signals} "
            f"repaint={s.overall_repaint_rate * 100.0:.2f}%"
        )

    if leaky_sum.status != "REPAINT_DETECTED" or leaky_sum.passed:
        raise RuntimeError("Expected leaky Freqtrade populate_indicators to trigger REPAINT_DETECTED.")
    if (leaky_sum.mutated_signals + leaky_sum.disappeared_signals + leaky_sum.backfilled_signals) < 2:
        raise RuntimeError("Expected leaky Freqtrade populate_indicators to expose >= 2 historical defects.")
    if causal_sum.status != "PASS" or not causal_sum.passed or causal_sum.overall_repaint_rate != 0.0:
        raise RuntimeError("Expected causal Freqtrade populate_indicators to PASS with 0.00% repaint.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
