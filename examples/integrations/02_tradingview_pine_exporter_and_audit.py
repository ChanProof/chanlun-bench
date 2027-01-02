# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""TradingView Pine Script v5 T1 (K=40) vs T2 (K=80) CSV export converter and look-ahead audit.

Pairs with `docs/tutorials/tradingview_non_repainting_exporter.pine` and demonstrates:
  1. Auditing the classic `request.security(..., lookahead=barmerge.lookahead_on)` higher-timeframe
     intrabar leak: at `T1 (K=40)` the unclosed 4-bar HTF block (`bars 36..43`) only knows `bars 36..39`,
     emitting a tentative signal price/type that mutates and backfills once `bars 40..43` complete in `T2`.
  2. Auditing the strictly causal `barstate.isconfirmed` + `lookahead=barmerge.lookahead_off` (`high[1]`)
     L1 fractal export at `T1 (K=40)` vs `T2 (K=80)` -> `PASS` (`0.00%` historical repaint).
  3. Converting raw TradingView "Export chart data..." wide plot CSVs (`time,open,high,low,close,
     Causal_L1_Top_Price,Causal_L1_Bottom_Price`) into normalized signal CSV rows for `audit-csv`.

100% Python standard library. Compatible with Python 3.10-3.13 under both normal and `-O` modes.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile

_REPO_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))

from chanlun_bench.csv_audit import CsvAuditSummary, audit_csv_snapshots  # noqa: E402


def _build_tv_80bar_series() -> list[dict[str, object]]:
    """Generate an 80-bar 1H series where 4H blocks span `[0..3], [4..7], ..., [36..39], [38..41]`."""
    base_dt = datetime(2026, 4, 6, 0, 0, tzinfo=timezone.utc)
    # Construct smooth deterministic wave with a sharp post-K40 surge inside HTF block [36..43] (8H block)
    prices: list[float] = []
    for k in range(80):
        # Deterministic piecewise wave
        cycle = k % 16
        if cycle <= 8:
            val = 200.0 + cycle * 2.1
        else:
            val = 216.8 - (cycle - 8) * 1.9
        # Sharp breakout right after T1 cutoff (k=40..42) inside the 8-bar HTF bucket [36..43]
        if k == 38:
            val = 209.5
        elif k == 39:
            val = 208.2
        elif k == 40:
            val = 218.4
        elif k == 41:
            val = 222.0
        prices.append(round(val, 4))

    bars: list[dict[str, object]] = []
    for idx, mid in enumerate(prices):
        dt = base_dt + timedelta(hours=idx)
        bars.append(
            {
                "index": idx,
                "iso_ts": dt.strftime("%Y-%m-%d %H:%M"),
                "open": round(mid - 0.3, 4),
                "high": round(mid + 0.9, 4),
                "low": round(mid - 0.9, 4),
                "close": round(mid + 0.25, 4),
            }
        )
    return bars


def simulate_pine_lookahead_on_export(prefix_bars: list[dict[str, object]]) -> list[dict[str, object]]:
    """Simulate a Pine indicator misusing `request.security(..., "8H", high, lookahead_on)`.

    In TradingView, `lookahead=barmerge.lookahead_on` exposes the *final* high/close of the active
    higher-timeframe bar on the very first lower-timeframe bar of that HTF bucket. At `T1 (K=40)`,
    bucket `[36..43]` is only partially formed (`36..39`), so bar 36 sees `max(high[36..39]) = 210.40`.
    At `T2 (K=80)`, bucket `[36..43]` is complete (`max = 222.90`), mutating bar 36's historical signal
    price/kind AND retroactively backfilling a breakout confirmation on bar 38!
    """
    htf_bucket_size = 6
    rows: list[dict[str, object]] = []
    n = len(prefix_bars)

    for b_start in range(0, n, htf_bucket_size):
        bucket = prefix_bars[b_start : min(n, b_start + htf_bucket_size)]
        if len(bucket) < 3:
            continue
        htf_future_high = max(float(x["high"]) for x in bucket)
        first_bar = bucket[0]

        # Emit an HTF envelope anchor on the opening bar of every 6H bucket (bucket 36..41 straddles K=40!)
        if b_start in (6, 12, 18, 24, 30) or b_start >= 36:
            kind = "PINE_HTF_BREAKOUT" if htf_future_high >= 218.0 else "PINE_HTF_RANGE_CAP"
            rows.append(
                {
                    "Date/Time": first_bar["iso_ts"],
                    "Type": "Structure",
                    "Signal": kind,
                    "Price USD": f"{htf_future_high:.4f}",
                }
            )
            if b_start == 36 and htf_future_high >= 220.0 and len(bucket) > 2:
                bar38 = bucket[2]
                rows.append(
                    {
                        "Date/Time": bar38["iso_ts"],
                        "Type": "Structure",
                        "Signal": "PINE_HTF_RETRO_TRIGGER",
                        "Price USD": f"{float(bar38['close']):.4f}",
                    }
                )
    return rows


def simulate_pine_causal_confirmed_export(prefix_bars: list[dict[str, object]]) -> list[dict[str, object]]:
    """Simulate `tradingview_non_repainting_exporter.pine` (`barstate.isconfirmed` + L1 merge)."""
    merged: list[dict[str, object]] = []
    merge_dir = 1

    for bar in prefix_bars:
        h = float(bar["high"])
        l = float(bar["low"])
        if not merged:
            merged.append({"high": h, "low": l, "peak_bar": bar, "low_bar": bar, "close_bar": bar})
            continue
        prev = merged[-1]
        ph, pl = float(prev["high"]), float(prev["low"])
        included = (h <= ph and l >= pl) or (h >= ph and l <= pl)
        if not included:
            merge_dir = 1 if h > ph else -1
            merged.append({"high": h, "low": l, "peak_bar": bar, "low_bar": bar, "close_bar": bar})
        else:
            if len(merged) >= 2:
                merge_dir = 1 if ph >= float(merged[-2]["high"]) else -1
            if merge_dir >= 0:
                peak_b = bar if h > ph else prev["peak_bar"]
                low_b = bar if l > pl else prev["low_bar"]
                merged[-1] = {
                    "high": max(ph, h),
                    "low": max(pl, l),
                    "peak_bar": peak_b,
                    "low_bar": low_b,
                    "close_bar": bar,
                }
            else:
                peak_b = bar if h < ph else prev["peak_bar"]
                low_b = bar if l < pl else prev["low_bar"]
                merged[-1] = {
                    "high": min(ph, h),
                    "low": min(pl, l),
                    "peak_bar": peak_b,
                    "low_bar": low_b,
                    "close_bar": bar,
                }

    rows: list[dict[str, object]] = []
    seq = 0
    # Emit only when a subsequent non-included bar (`m + 2`) has sealed the right bar `m + 1`
    for m in range(1, len(merged) - 2):
        m0, m1, m2, m_seal = merged[m - 1], merged[m], merged[m + 1], merged[m + 2]
        h0, l0 = float(m0["high"]), float(m0["low"])
        h1, l1 = float(m1["high"]), float(m1["low"])
        h2, l2 = float(m2["high"]), float(m2["low"])
        seal_bar = m_seal["close_bar"]
        if not isinstance(seal_bar, dict):
            raise RuntimeError("Invalid seal_bar")

        if h1 > h0 and h1 > h2 and l1 > l0 and l1 > l2:
            seq += 1
            anchor = m1["peak_bar"]
            if not isinstance(anchor, dict):
                raise RuntimeError("Invalid peak_bar")
            rows.append(
                {
                    "Date/Time": seal_bar["iso_ts"],
                    "Trade #": f"TV-TOP@{anchor['index']}",
                    "Signal": "L1_FRACTAL_TOP",
                    "Price USD": f"{h1:.4f}",
                    "confirm_ts": seal_bar["iso_ts"],
                }
            )
        elif l1 < l0 and l1 < l2 and h1 < h0 and h1 < h2:
            seq += 1
            anchor = m1["low_bar"]
            if not isinstance(anchor, dict):
                raise RuntimeError("Invalid low_bar")
            rows.append(
                {
                    "Date/Time": seal_bar["iso_ts"],
                    "Trade #": f"TV-BOT@{anchor['index']}",
                    "Signal": "L1_FRACTAL_BOTTOM",
                    "Price USD": f"{l1:.4f}",
                    "confirm_ts": seal_bar["iso_ts"],
                }
            )
    return rows


def convert_tv_chart_data_export_to_signal_csv(chart_csv_path: Path, out_signal_csv: Path) -> int:
    """Convert TradingView 'Export chart data...' wide plot columns into a signal event CSV."""
    with chart_csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        out_rows: list[dict[str, str]] = []
        seq = 0
        for row in reader:
            ts = (row.get("time") or row.get("Date/Time") or "").strip()
            top_val = (row.get("Causal_L1_Top_Price") or "").strip()
            bot_val = (row.get("Causal_L1_Bottom_Price") or "").strip()
            if top_val and top_val.lower() != "nan":
                seq += 1
                out_rows.append(
                    {"Date/Time": ts, "Trade #": f"TV-{seq:03d}", "Signal": "L1_FRACTAL_TOP", "Price USD": top_val}
                )
            if bot_val and bot_val.lower() != "nan":
                seq += 1
                out_rows.append(
                    {"Date/Time": ts, "Trade #": f"TV-{seq:03d}", "Signal": "L1_FRACTAL_BOTTOM", "Price USD": bot_val}
                )

    out_signal_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_signal_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["Date/Time", "Trade #", "Signal", "Price USD"])
        writer.writeheader()
        for r in out_rows:
            writer.writerow(r)
    return len(out_rows)


def _write_csv(rows: list[dict[str, object]], fieldnames: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def run_demo_suite(work_dir: Path) -> tuple[CsvAuditSummary, CsvAuditSummary]:
    bars = _build_tv_80bar_series()
    bars_t1 = bars[:40]
    bars_t2 = bars[:80]
    cutoff_iso = str(bars_t1[-1]["iso_ts"])

    bad_fields = ["Date/Time", "Type", "Signal", "Price USD"]
    bad_t1 = work_dir / "tv_lookahead_on_t1_k40.csv"
    bad_t2 = work_dir / "tv_lookahead_on_t2_k80.csv"
    _write_csv(simulate_pine_lookahead_on_export(bars_t1), bad_fields, bad_t1)
    _write_csv(simulate_pine_lookahead_on_export(bars_t2), bad_fields, bad_t2)

    good_fields = ["Date/Time", "Trade #", "Signal", "Price USD", "confirm_ts"]
    good_t1 = work_dir / "tv_causal_t1_k40.csv"
    good_t2 = work_dir / "tv_causal_t2_k80.csv"
    _write_csv(simulate_pine_causal_confirmed_export(bars_t1), good_fields, good_t1)
    _write_csv(simulate_pine_causal_confirmed_export(bars_t2), good_fields, good_t2)

    # Verify TradingView wide plot export converter roundtrip
    wide_sample = work_dir / "tv_chart_wide_export.csv"
    wide_sample.write_text(
        "time,open,high,low,close,Causal_L1_Top_Price,Causal_L1_Bottom_Price\n"
        "2026-04-06 08:00,216.5,217.7,215.9,217.0,217.7000,\n"
        "2026-04-06 16:00,201.3,202.5,200.7,201.8,,200.7000\n",
        encoding="utf-8",
    )
    extracted = convert_tv_chart_data_export_to_signal_csv(wide_sample, work_dir / "tv_extracted_signals.csv")
    if extracted != 2:
        raise RuntimeError(f"Expected 2 extracted TradingView plot signals, got {extracted}")

    bad_summary = audit_csv_snapshots(
        bad_t1,
        bad_t2,
        platform="tradingview",
        cutoff_ts=cutoff_iso,
        case_name="tv_pine_lookahead_on_k40_vs_k80",
    )
    good_summary = audit_csv_snapshots(
        good_t1,
        good_t2,
        platform="tradingview",
        cutoff_ts=cutoff_iso,
        case_name="tv_pine_causal_confirmed_k40_vs_k80",
    )
    return bad_summary, good_summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="TradingView Pine v5 dual-snapshot converter and look-ahead bias auditor."
    )
    parser.add_argument("--audit-early", default=None, help="Path to early TradingView CSV export.")
    parser.add_argument("--audit-late", default=None, help="Path to late TradingView CSV export.")
    args = parser.parse_args(argv)

    if args.audit_early and args.audit_late:
        res = audit_csv_snapshots(args.audit_early, args.audit_late, platform="tradingview")
        print(f"[{res.status}] {res.case_name}: repaint={res.overall_repaint_rate * 100.0:.2f}%")
        return 0 if res.passed else 2

    with tempfile.TemporaryDirectory(prefix="chanlun_bench_tv_") as tmp:
        bad_sum, good_sum = run_demo_suite(Path(tmp))

    print("=== 02 · TradingView Pine v5 T1 (K=40) vs T2 (K=80) Snapshot Audit ===")
    for item in (bad_sum, good_sum):
        print(
            f"[{item.status}] {item.case_name} (platform={item.platform}): "
            f"unchanged={item.unchanged_signals}/{item.total_early_in_window} "
            f"mutated={item.mutated_signals} backfilled={item.backfilled_signals} "
            f"causal_violations={item.causal_order_violations} "
            f"post_cutoff={item.new_post_cutoff_signals} repaint={item.overall_repaint_rate * 100.0:.2f}%"
        )

    if bad_sum.status != "REPAINT_DETECTED" or bad_sum.mutated_signals < 1 or bad_sum.backfilled_signals < 1:
        raise RuntimeError("Expected Pine lookahead_on export to trigger mutated + backfilled defects.")
    if good_sum.status != "PASS" or not good_sum.passed or good_sum.overall_repaint_rate != 0.0:
        raise RuntimeError("Expected causal Pine export to PASS with 0.00% repaint.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
