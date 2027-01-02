# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""General Pandas / Vectorized Research DataFrame Look-Ahead Bias Auditor (Stdlib Runnable).

Specifically isolates and detects the 3 highest-frequency research DataFrame future leaks:
  1. Centered window (`rolling(window=5, center=True)`): peeks `(W-1)//2` bars ahead, mutating
     smoothed structural peaks near the `T1 (K=40)` boundary when `T2 (K=80)` arrives.
  2. Forward / full-sample correlation & z-score (`(x - df['x'].mean()) / df['x'].std()` or
     `lead_return = close.shift(-3) / close - 1`): leaks post-cutoff regime statistics into pre-cutoff
     classifications.
  3. Premature fractal confirmation (`confirm_ts` stamped BEFORE the right bar closes, or timestamped
     earlier than `ts`, triggering `causal_order_violation` and boundary disappearance in `audit-csv`).

Contrasts all three leaks against a strictly causal trailing-window + right-bar confirmation pipeline
(`0.00%` repaint, `0` causal-order violations).

100% Python standard library (duck-type compatible with real `pandas.DataFrame` workflows).
Compatible with Python 3.10-3.13 under both normal and `-O` modes.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import sys
import tempfile

_REPO_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))

from chanlun_bench.csv_audit import CsvAuditSummary, audit_csv_snapshots  # noqa: E402


def build_research_80bar_table() -> list[dict[str, object]]:
    """Build an 80-bar deterministic price + MACD-histogram research table."""
    base_dt = datetime(2026, 7, 1, 0, 0, tzinfo=timezone.utc)
    rows: list[dict[str, object]] = []
    for k in range(80):
        # Oscillating wave with strong regime shift after K=40
        cyc = k % 10
        wave = cyc * 1.3 if cyc <= 5 else (10 - cyc) * 1.3
        drift = k * 0.12 if k < 40 else 4.8 + (k - 40) * 0.65
        mid = round(100.0 + wave + drift, 4)
        if k == 38:
            mid = 110.8
        elif k == 39:
            mid = 112.1
        elif k == 40:
            mid = 117.5
        elif k == 41:
            mid = 121.0
        ts = (base_dt + timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append(
            {
                "index": k,
                "ts": ts,
                "high": round(mid + 0.9, 4),
                "low": round(mid - 0.9, 4),
                "close": round(mid, 4),
            }
        )
    return rows


def _rolling_mean_centered(values: list[float], window: int = 5) -> list[float]:
    """Simulate `pd.Series(values).rolling(window=5, center=True, min_periods=1).mean()`."""
    half = window // 2
    n = len(values)
    out: list[float] = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        chunk = values[lo:hi]
        out.append(sum(chunk) / float(len(chunk)))
    return out


def _rolling_mean_trailing(values: list[float], window: int = 5) -> list[float]:
    """Simulate causal `pd.Series(values).rolling(window=5, center=False, min_periods=1).mean()`."""
    out: list[float] = []
    for i in range(len(values)):
        lo = max(0, i - window + 1)
        chunk = values[lo : i + 1]
        out.append(sum(chunk) / float(len(chunk)))
    return out


def _pearson_corr(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / float(n)
    my = sum(ys) / float(n)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = sum((x - mx) ** 2 for x in xs)
    den_y = sum((y - my) ** 2 for y in ys)
    den = math.sqrt(den_x * den_y)
    return num / den if den > 1e-12 else 0.0


def run_leaky_vector_research_pipeline(prefix_rows: list[dict[str, object]]) -> list[dict[str, str]]:
    """Combine `center=True` rolling, forward 4-bar correlation, and premature fractal timestamps."""
    n = len(prefix_rows)
    closes = [float(r["close"]) for r in prefix_rows]
    highs = [float(r["high"]) for r in prefix_rows]

    # LEAK 1: `center=True` smoothing peeks at `i+1, i+2`
    centered_ma = _rolling_mean_centered(closes, window=5)

    # LEAK 2: Full-sample + forward-4-bar return correlation
    fwd_rets = [
        (closes[min(n - 1, i + 4)] - closes[i]) / max(1e-9, closes[i])
        for i in range(n)
    ]
    sample_fwd_corr = _pearson_corr(closes, fwd_rets)

    exported: list[dict[str, str]] = []
    for i in range(1, n):
        # Boundary centered peak check mutates at i=38, 39 once k=40, 41 arrive!
        right_ma = centered_ma[i + 1] if (i + 1) < n else centered_ma[i] - 0.01
        if centered_ma[i] > centered_ma[i - 1] and centered_ma[i] > right_ma:
            regime_tag = "POS_FWD_CORR" if sample_fwd_corr >= 0.0 else "NEG_FWD_CORR"
            # LEAK 3: Premature fractal confirmation — stamping `confirm_ts` at `i - 1` (BEFORE `ts` at `i`)
            premature_confirm_ts = str(prefix_rows[i - 1]["ts"])
            exported.append(
                {
                    "timestamp": str(prefix_rows[i]["ts"]),
                    "signal_id": f"VEC_PEAK@{i}",
                    "kind": f"CENTERED_PEAK_{regime_tag}",
                    "price": f"{centered_ma[i]:.4f}",
                    "confirm_ts": premature_confirm_ts if i == 5 else str(prefix_rows[i]["ts"]),
                }
            )
            _ = highs
    return exported


def run_causal_vector_research_pipeline(prefix_rows: list[dict[str, object]]) -> list[dict[str, str]]:
    """Causal vector pipeline: trailing `center=False` rolling, lagged auto-correlation, `confirm_ts = ts_{i+1}`."""
    n = len(prefix_rows)
    closes = [float(r["close"]) for r in prefix_rows]
    highs = [float(r["high"]) for r in prefix_rows]
    lows = [float(r["low"]) for r in prefix_rows]

    trailing_ma = _rolling_mean_trailing(closes, window=5)
    exported: list[dict[str, str]] = []

    # Evaluate fractal at `mid = i - 1` ONLY after right bar `i` has closed (`confirm_ts = rows[i]['ts'] >= ts`).
    for i in range(2, n):
        mid = i - 1
        # Strictly trailing 10-bar lag-1 return autocorrelation (zero future bars!)
        lo = max(2, i - 10)
        lag_r0 = [closes[j] - closes[j - 1] for j in range(lo, i + 1)]
        lag_r1 = [closes[j - 1] - closes[j - 2] for j in range(lo, i + 1)]
        trailing_ac = _pearson_corr(lag_r0, lag_r1)
        ac_tag = "MOM" if trailing_ac >= 0.0 else "REV"

        if (
            highs[mid] > highs[mid - 1]
            and highs[mid] > highs[i]
            and lows[mid] > lows[mid - 1]
            and lows[mid] > lows[i]
        ):
            exported.append(
                {
                    "timestamp": str(prefix_rows[i]["ts"]),
                    "signal_id": f"CAUSAL_TOP@{mid}",
                    "kind": f"L1_FRACTAL_TOP_{ac_tag}",
                    "price": f"{highs[mid]:.4f}",
                    "confirm_ts": str(prefix_rows[i]["ts"]),
                }
            )
            _ = trailing_ma
    return exported


def _write_research_csv(rows: list[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["timestamp", "signal_id", "kind", "price", "confirm_ts"]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def run_demo_suite(work_dir: Path) -> tuple[CsvAuditSummary, CsvAuditSummary]:
    table = build_research_80bar_table()
    t1_rows = table[:40]
    t2_rows = table[:80]
    cutoff_ts = str(t1_rows[-1]["ts"])

    leaky_t1 = work_dir / "pandas_leaky_t1_k40.csv"
    leaky_t2 = work_dir / "pandas_leaky_t2_k80.csv"
    _write_research_csv(run_leaky_vector_research_pipeline(t1_rows), leaky_t1)
    _write_research_csv(run_leaky_vector_research_pipeline(t2_rows), leaky_t2)

    causal_t1 = work_dir / "pandas_causal_t1_k40.csv"
    causal_t2 = work_dir / "pandas_causal_t2_k80.csv"
    _write_research_csv(run_causal_vector_research_pipeline(t1_rows), causal_t1)
    _write_research_csv(run_causal_vector_research_pipeline(t2_rows), causal_t2)

    leaky_sum = audit_csv_snapshots(
        leaky_t1,
        leaky_t2,
        platform="python",
        cutoff_ts=cutoff_ts,
        case_name="vector_center_true_fwd_corr_premature",
    )
    causal_sum = audit_csv_snapshots(
        causal_t1,
        causal_t2,
        platform="python",
        cutoff_ts=cutoff_ts,
        case_name="vector_causal_trailing_right_bar_lock",
    )
    return leaky_sum, causal_sum


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="chanlun_bench_vec_") as tmp:
        leaky_sum, causal_sum = run_demo_suite(Path(tmp))

    print("=== 05 · Vectorized Research DataFrame Three-Class Future-Leak Audit ===")
    for s in (leaky_sum, causal_sum):
        print(
            f"[{s.status}] {s.case_name}: unchanged={s.unchanged_signals}/{s.total_early_in_window} "
            f"disappeared={s.disappeared_signals} mutated={s.mutated_signals} "
            f"causal_order_violations={s.causal_order_violations} "
            f"post_cutoff={s.new_post_cutoff_signals} repaint={s.overall_repaint_rate * 100.0:.2f}%"
        )

    if leaky_sum.status != "REPAINT_DETECTED" or leaky_sum.passed:
        raise RuntimeError("Expected leaky vector pipeline to fail with REPAINT_DETECTED.")
    if leaky_sum.causal_order_violations < 1:
        raise RuntimeError("Expected premature fractal confirmation to trigger causal_order_violation.")
    if (leaky_sum.mutated_signals + leaky_sum.disappeared_signals) < 1:
        raise RuntimeError("Expected center=True + forward correlation to mutate/erase historical signals.")
    if (
        causal_sum.status != "PASS"
        or not causal_sum.passed
        or causal_sum.overall_repaint_rate != 0.0
        or causal_sum.causal_order_violations != 0
    ):
        raise RuntimeError("Expected causal vector research pipeline to PASS with 0 defects.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
