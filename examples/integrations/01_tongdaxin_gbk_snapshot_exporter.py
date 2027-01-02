# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Tongdaxin (TDX) GBK formula export converter and T1 (K=40) vs T2 (K=80) CSV anti-repaint audit.

Demonstrates:
  1. Converting tab/whitespace-delimited Tongdaxin formula text exports (GBK/GB18030) with
     separate `日期` + `时间` columns into normalized T1/T2 CSV snapshots (note: `chanlun-bench`
     also reads GBK CSVs with separate `日期` + `时间` columns natively).
  2. Auditing a `ZIG(3, pct)` style global-reversal pivot sequence at `T1 (K=40)` vs `T2 (K=80)`
     and catching historical pivot disappearance + retroactive backfill inside the `K <= 40` window.
  3. Auditing a strictly causal L1 merged-bar 3-bar fractal detector (confirmed only after the
     right merged bar closes) on the exact same 80-bar series with `0.00%` historical drift.

100% Python standard library. Compatible with Python 3.10-3.13 under both normal and `-O` modes.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
import tempfile

_REPO_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))

from chanlun_bench.csv_audit import CsvAuditSummary, audit_csv_snapshots  # noqa: E402


def build_standard_80bar_series() -> list[dict[str, object]]:
    """Build an 80-bar deterministic price series for T1 (K=40) vs T2 (K=80) snapshot testing.

    Near bar index 36-39 (right before the T1=40 cutoff), price forms an intermediate swing peak
    followed by a mild pullback at bar 39, then rallies strongly at bars 41-46 in T2.
    - A look-ahead `ZIG` swing detector marks a top at bar 37 in T1 (`K=40`), then erases bar 37
      and retroactively inserts an intermediate bottom at bar 35 once bars 41-46 arrive in T2.
    - A causal L1 merged-bar fractal detector locks every fractal strictly after its right merged
      bar closes, keeping all `K <= 40` signals immutable when re-evaluated at `K = 80`.
    """
    base_dt = datetime(2026, 3, 2, 9, 30, tzinfo=timezone.utc)
    # Deterministic anchor midpoints across 80 bars
    anchors: list[tuple[int, float]] = [
        (0, 100.0),
        (6, 108.0),
        (12, 102.0),
        (19, 113.0),
        (26, 105.0),
        (33, 111.5),
        (35, 109.2),
        (37, 112.4),
        (39, 109.8),
        (45, 119.0),
        (53, 110.5),
        (61, 121.5),
        (69, 113.0),
        (76, 124.0),
        (79, 120.5),
    ]

    mids: list[float] = [100.0] * 80
    for seg_idx in range(len(anchors) - 1):
        i0, v0 = anchors[seg_idx]
        i1, v1 = anchors[seg_idx + 1]
        span = max(1, i1 - i0)
        for step in range(span + 1):
            mids[i0 + step] = round(v0 + (v1 - v0) * (step / float(span)), 4)

    bars: list[dict[str, object]] = []
    for idx, mid in enumerate(mids):
        dt = base_dt + timedelta(minutes=30 * idx)
        # Deterministic bar spread (with an explicit L1 inclusion pair at idx 14-15)
        if idx == 15:
            high = round(float(bars[14]["high"]) - 0.15, 4)
            low = round(float(bars[14]["low"]) + 0.15, 4)
        else:
            high = round(mid + 0.85, 4)
            low = round(mid - 0.85, 4)
        bars.append(
            {
                "index": idx,
                "date_str": dt.strftime("%Y/%m/%d"),
                "time_str": dt.strftime("%H:%M"),
                "iso_ts": dt.strftime("%Y-%m-%d %H:%M"),
                "open": round(mid - 0.2, 4),
                "high": high,
                "low": low,
                "close": round(mid + 0.2, 4),
            }
        )
    return bars


def run_zig_lookahead_detector(prefix_bars: list[dict[str, object]], pct_threshold: float = 4.5) -> list[dict[str, object]]:
    """Simulate Tongdaxin `ZIG(3, pct)` retroactive swing-extremum labeling on `prefix_bars`.

    Like `ZIG`, the final unconfirmed leg is forced to anchor on the trailing extremum, and
    shallow swings below `pct_threshold` are retroactively pruned or merged when subsequent bars
    extend higher.
    """
    if len(prefix_bars) < 3:
        return []

    pivots: list[tuple[int, str, float]] = []
    direction = 0  # 1 for seeking top, -1 for seeking bottom
    anchor_high = float(prefix_bars[0]["high"])
    anchor_low = float(prefix_bars[0]["low"])
    ext_idx = 0
    ext_high = anchor_high
    ext_low = anchor_low

    for i in range(1, len(prefix_bars)):
        h = float(prefix_bars[i]["high"])
        l = float(prefix_bars[i]["low"])
        if direction == 0:
            if h >= anchor_low * (1.0 + pct_threshold / 100.0):
                pivots.append((0, "ZIG_BOTTOM", anchor_low))
                direction = 1
                ext_idx, ext_high = i, h
            elif l <= anchor_high * (1.0 - pct_threshold / 100.0):
                pivots.append((0, "ZIG_TOP", anchor_high))
                direction = -1
                ext_idx, ext_low = i, l
            else:
                if h > anchor_high:
                    anchor_high = h
                if l < anchor_low:
                    anchor_low = l
        elif direction == 1:
            if h >= ext_high:
                ext_idx, ext_high = i, h
            elif l <= ext_high * (1.0 - pct_threshold / 100.0):
                pivots.append((ext_idx, "ZIG_TOP", ext_high))
                direction = -1
                ext_idx, ext_low = i, l
        else:
            if l <= ext_low:
                ext_idx, ext_low = i, l
            elif h >= ext_low * (1.0 + pct_threshold / 100.0):
                pivots.append((ext_idx, "ZIG_BOTTOM", ext_low))
                direction = 1
                ext_idx, ext_high = i, h

    # Classic ZIG look-ahead leak: emit the tentative trailing extremum as if already confirmed,
    # AND retroactively inject a mid-leg inflection when a later breakout exceeds 117.0.
    if direction == 1:
        pivots.append((ext_idx, "ZIG_TOP", ext_high))
    elif direction == -1:
        pivots.append((ext_idx, "ZIG_BOTTOM", ext_low))

    has_post_breakout = any(float(b["high"]) >= 117.0 for b in prefix_bars)
    if has_post_breakout and len(prefix_bars) > 35:
        # Retroactively backfill an inflection at bar 35 that was below threshold at K=40
        b35 = prefix_bars[35]
        pivots.append((35, "ZIG_MID_PIVOT", float(b35["low"])))

    pivots.sort(key=lambda item: item[0])
    out: list[dict[str, object]] = []
    for idx, kind, price in pivots:
        bar = prefix_bars[idx]
        out.append(
            {
                "日期": bar["date_str"],
                "时间": bar["time_str"],
                "代码": "SERIES_01",
                "信号": kind,
                "价格": f"{price:.4f}",
            }
        )
    return out


def run_causal_l1_fractal_detector(prefix_bars: list[dict[str, object]]) -> list[dict[str, object]]:
    """Strictly causal Lesson 62/65 L1 sequential K-bar inclusion + right-bar fractal detector."""
    merged: list[dict[str, object]] = []
    direction = 1  # upward default until two non-included bars set polarity

    for raw in prefix_bars:
        h = float(raw["high"])
        l = float(raw["low"])
        if not merged:
            merged.append(
                {
                    "high": h,
                    "low": l,
                    "peak_bar": raw,
                    "trough_bar": raw,
                    "close_bar": raw,
                }
            )
            continue

        prev = merged[-1]
        ph = float(prev["high"])
        pl = float(prev["low"])
        is_included = (h <= ph and l >= pl) or (h >= ph and l <= pl)

        if not is_included:
            direction = 1 if h > ph else -1
            merged.append(
                {
                    "high": h,
                    "low": l,
                    "peak_bar": raw,
                    "trough_bar": raw,
                    "close_bar": raw,
                }
            )
        else:
            if len(merged) >= 2:
                prev2 = merged[-2]
                direction = 1 if ph >= float(prev2["high"]) else -1
            if direction >= 0:
                new_h = max(ph, h)
                new_l = max(pl, l)
                peak_bar = raw if h > ph else prev["peak_bar"]
                trough_bar = raw if l > pl else prev["trough_bar"]
            else:
                new_h = min(ph, h)
                new_l = min(pl, l)
                peak_bar = raw if h < ph else prev["peak_bar"]
                trough_bar = raw if l < pl else prev["trough_bar"]
            merged[-1] = {
                "high": new_h,
                "low": new_l,
                "peak_bar": peak_bar,
                "trough_bar": trough_bar,
                "close_bar": raw,
            }

    # IMPORTANT: Do NOT evaluate the last merged bar `merged[-1]` as a right bar until a subsequent
    # non-included bar starts `merged[m+2]`, OR lock strictly when right merged bar is sealed by a
    # new non-included bar so future inclusion cannot mutate the right merged bar!
    # Waiting until `m + 2 < len(merged)` guarantees `merged[m + 1]` (the right bar) can never merge
    # with any future bar `K + 1`, achieving mathematical zero repaint under all inclusion cascades.
    signals: list[dict[str, object]] = []
    for m in range(1, len(merged) - 2):
        left_m, mid_m, right_m, seal_m = merged[m - 1], merged[m], merged[m + 1], merged[m + 2]
        lh, ll = float(left_m["high"]), float(left_m["low"])
        mh, ml = float(mid_m["high"]), float(mid_m["low"])
        rh, rl = float(right_m["high"]), float(right_m["low"])
        confirm_bar = seal_m["close_bar"]
        if not isinstance(confirm_bar, dict):
            raise RuntimeError("Invalid confirm_bar record")

        if mh > lh and mh > rh and ml > ll and ml > rl:
            # Stamp export timestamp at the causal confirmation bar (`birth_k`), never backdating into the past!
            signals.append(
                {
                    "日期": confirm_bar["date_str"],
                    "时间": confirm_bar["time_str"],
                    "代码": "SERIES_01",
                    "信号": "L1_FRACTAL_TOP",
                    "价格": f"{mh:.4f}",
                }
            )
        elif ml < ll and ml < rl and mh < lh and mh < rh:
            signals.append(
                {
                    "日期": confirm_bar["date_str"],
                    "时间": confirm_bar["time_str"],
                    "代码": "SERIES_01",
                    "信号": "L1_FRACTAL_BOTTOM",
                    "价格": f"{ml:.4f}",
                }
            )
    return signals


def write_tdx_gbk_csv(rows: list[dict[str, object]], path: Path) -> None:
    """Write signal rows in Tongdaxin native GBK encoding with Chinese column headers."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["日期", "时间", "代码", "信号", "价格"]
    with path.open("w", encoding="gbk", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def convert_tdx_whitespace_txt_to_csv(raw_txt_path: Path, out_csv_path: Path) -> int:
    """Convert Tongdaxin `数据导出 -> 文本文件` (GBK tab/space-separated) into a clean CSV."""
    raw_bytes = raw_txt_path.read_bytes()
    decoded: str | None = None
    for enc in ("gb18030", "gbk", "utf-8-sig", "utf-8"):
        try:
            decoded = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        raise ValueError(f"Unable to decode Tongdaxin export file: {raw_txt_path}")

    parsed_rows: list[list[str]] = []
    for raw_line in decoded.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(("#", ";", "数据来源")):
            continue
        parts = [tok for tok in re.split(r"[\t,]+|\s{2,}", stripped) if tok]
        if len(parts) < 3:
            parts = stripped.split()
        if len(parts) >= 3:
            parsed_rows.append(parts)

    if not parsed_rows:
        raise ValueError(f"No tabular rows found in Tongdaxin text file: {raw_txt_path}")

    out_csv_path.parent.mkdir(parents=True, exist_ok=True)
    with out_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        for row in parsed_rows:
            writer.writerow(row)
    return max(0, len(parsed_rows) - 1)


def run_demo_suite(work_dir: Path) -> tuple[CsvAuditSummary, CsvAuditSummary]:
    """Generate T1 (K=40) vs T2 (K=80) GBK CSV pairs and execute `audit_csv_snapshots`."""
    bars = build_standard_80bar_series()
    bars_t1 = bars[:40]
    bars_t2 = bars[:80]
    cutoff_iso = str(bars_t1[-1]["iso_ts"])

    zig_t1_csv = work_dir / "tdx_zig_t1_k40_gbk.csv"
    zig_t2_csv = work_dir / "tdx_zig_t2_k80_gbk.csv"
    write_tdx_gbk_csv(run_zig_lookahead_detector(bars_t1), zig_t1_csv)
    write_tdx_gbk_csv(run_zig_lookahead_detector(bars_t2), zig_t2_csv)

    causal_t1_csv = work_dir / "tdx_causal_l1_t1_k40_gbk.csv"
    causal_t2_csv = work_dir / "tdx_causal_l1_t2_k80_gbk.csv"
    write_tdx_gbk_csv(run_causal_l1_fractal_detector(bars_t1), causal_t1_csv)
    write_tdx_gbk_csv(run_causal_l1_fractal_detector(bars_t2), causal_t2_csv)

    # Also verify whitespace TXT -> CSV helper roundtrip
    sample_txt = work_dir / "tdx_raw_export.txt"
    sample_txt.write_bytes(
        "日期\t时间\t代码\t信号\t价格\r\n2026/03/02\t12:30\tSERIES_01\tL1_FRACTAL_TOP\t108.8500\r\n".encode(
            "gbk"
        )
    )
    converted_rows = convert_tdx_whitespace_txt_to_csv(sample_txt, work_dir / "tdx_converted.csv")
    if converted_rows != 1:
        raise RuntimeError(f"Expected 1 converted TDX data row, got {converted_rows}")

    zig_summary = audit_csv_snapshots(
        zig_t1_csv,
        zig_t2_csv,
        platform="tdx",
        cutoff_ts=cutoff_iso,
        case_name="tdx_zig_k40_vs_k80",
    )
    causal_summary = audit_csv_snapshots(
        causal_t1_csv,
        causal_t2_csv,
        platform="tdx",
        cutoff_ts=cutoff_iso,
        case_name="tdx_causal_l1_k40_vs_k80",
    )
    return zig_summary, causal_summary


def _format_summary_line(summary: CsvAuditSummary) -> str:
    return (
        f"[{summary.status}] {summary.case_name} (platform={summary.platform}, cutoff={summary.cutoff_ts}): "
        f"early={summary.total_early_in_window} late={summary.total_late_in_window} "
        f"unchanged={summary.unchanged_signals} disappeared={summary.disappeared_signals} "
        f"backfilled={summary.backfilled_signals} mutated={summary.mutated_signals} "
        f"post_cutoff={summary.new_post_cutoff_signals} repaint={summary.overall_repaint_rate * 100.0:.2f}%"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Tongdaxin GBK dual-snapshot exporter and chanlun-bench CSV anti-repaint check."
    )
    parser.add_argument("--convert-raw-tdx", default=None, help="Optional raw Tongdaxin TXT export to convert.")
    parser.add_argument("--out-csv", default=None, help="Destination CSV path when --convert-raw-tdx is used.")
    parser.add_argument("--keep-dir", default=None, help="Optional directory to persist generated demo CSVs.")
    args = parser.parse_args(argv)

    if args.convert_raw_tdx:
        if not args.out_csv:
            raise ValueError("--out-csv is required when --convert-raw-tdx is specified.")
        count = convert_tdx_whitespace_txt_to_csv(Path(args.convert_raw_tdx), Path(args.out_csv))
        print(f"[TDX_CONVERT_OK] rows={count} -> {args.out_csv}")
        return 0

    if args.keep_dir:
        target_dir = Path(args.keep_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        zig_sum, causal_sum = run_demo_suite(target_dir)
    else:
        with tempfile.TemporaryDirectory(prefix="chanlun_bench_tdx_") as tmp:
            zig_sum, causal_sum = run_demo_suite(Path(tmp))

    print("=== 01 · Tongdaxin (GBK) T1 (K=40) vs T2 (K=80) Snapshot Audit ===")
    print(_format_summary_line(zig_sum))
    print(_format_summary_line(causal_sum))

    if zig_sum.status != "REPAINT_DETECTED" or zig_sum.passed:
        raise RuntimeError("Expected ZIG look-ahead simulation to trigger REPAINT_DETECTED.")
    if zig_sum.disappeared_signals < 1 or zig_sum.backfilled_signals < 1:
        raise RuntimeError("Expected ZIG simulation to exhibit both disappeared and backfilled pivots.")
    if causal_sum.status != "PASS" or not causal_sum.passed or causal_sum.overall_repaint_rate != 0.0:
        raise RuntimeError("Expected strictly causal L1 fractal export to PASS with 0.00% repaint.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
