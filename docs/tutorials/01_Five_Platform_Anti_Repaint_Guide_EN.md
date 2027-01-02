# Five-Platform Dual-Snapshot CSV Export & Causal Anti-Repaint Guide

[中文实战指南 (02_五平台导出CSV与防未来函数实战指南_ZH.md)](./02_五平台导出CSV与防未来函数实战指南_ZH.md) · [Back to `chanlun-bench` README](../../README.md) · [Zero-Install Web CSV Inspector](https://chanproof.com/benchmarks/csv-check) · [108-Lesson Canon Learning Hub](https://chanproof.com/learn)

> **Governance Status:** `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`. Pure software-engineering causal verification and L1–L6 structural geometry audit. Not financial advice.

---

## Why Dual-Snapshot (`T1` vs `T2`) Truncation Catches Hidden Look-Ahead Bias

When traders search for a **non-repainting indicator test**, **look-ahead bias audit**, or **causal bar-by-bar prefix replay**, the biggest practical blocker is simple: *"My indicator runs inside Tongdaxin, TradingView Pine Script, Backtrader, Freqtrade, or a Pandas research notebook—how do I export my own structural signals to prove whether earlier fractals, strokes, or pivots silently drift?"*

`ChanProof` pairs **two complementary open-source pillars**:
1. **Pillar 1 — Original 108-Lesson L1–L6 Structural Geometry ([`chanlun-108-canon-notes`](https://github.com/ChanProof/chanlun-108-canon-notes) & [`https://chanproof.com/learn`](https://chanproof.com/learn))**: Explicitly locks official structural boundaries—**L1** K-bar inclusion & 3-merged-bar fractals (confirmed strictly after the right merged bar closes), **L2** strokes (Lesson 62/77 strict old stroke requiring `>= 1` independent transition merged bar = `>= 5` extreme merged-bar span = `3 + 1 + 3 >= 7` full-member merged bars, vs relaxed 4-merged-bar new stroke), **L3** line segments & feature-sequence Case 1 (no gap) vs Case 2 (gap requiring reverse fractal confirmation), **L4** central pivot `[ZD = max(lows), ZG = min(highs)]` (`ZD <= ZG` across three endpoint-connected sub-level legs), **L5** trend types & same-level decomposition, and **L6** objective MACD momentum comparison.
2. **Pillar 2 — `sub[:K]` vs `sub[:K+1]` Causal Prefix Replay & Cryptographic Pre-Commit ([`chanlun-bench`](https://github.com/ChanProof/chanlun-bench) & [`chanproof-verify`](https://github.com/ChanProof/chanproof-verify))**: Compares an early cutoff snapshot `T1` (`sub[:40]`) against a later snapshot `T2` (`sub[:80]`) across the shared historical window `t <= cutoff_ts`. Any disappeared signal, retroactive backfill, timestamp shift, field mutation, or `confirm_ts < ts` causal inversion is caught deterministically—online in your browser via [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check) (100% local client-side execution, zero bytes uploaded) or offline via `chanlun-bench audit-csv`.

---

## Universal Golden Rule of Causal CSV Exporting (`birth_k` Emission Timestamp)

In any causal market-structure log, distinguish **where the geometric extreme sits** (`anchor_bar`, e.g., middle bar `m1` of a 3-bar fractal) from **when that structure becomes knowable without peeking into the future** (`confirm_ts` / `birth_k`, after the right merged bar is sealed):

- Always stamp the event `timestamp` (or `confirm_ts`) at the **causal confirmation bar close** (`birth_k`), and record the geometric extreme index inside `signal_id` (e.g., `TV-TOP@37` or `CAUSAL_TOP@37`).
- If an exporter backdates `timestamp` onto an earlier bar `37` when confirmation did not occur until bar `41`, then truncating at `T1 (K=40)` has no row at `37` while `T2 (K=80)` retroactively inserts a row at `37` inside the `K <= 40` window—exposing retroactive history editing!

---

## Five Zero-Dependency Runnable Platform Adapters (`examples/integrations/`)

All five scripts in [`examples/integrations/`](../../examples/integrations/) use **100% Python standard library modules**, require zero C extensions, and produce identical deterministic outputs under normal `python -B` and optimized `python -O`.

| Platform | Runnable Script | High-Frequency Repaint Trap Caught | Causal Reference Pattern (`0.00%` Repaint) |
| :--- | :--- | :--- | :--- |
| **1. Tongdaxin (通达信)** | [`01_tongdaxin_gbk_snapshot_exporter.py`](../../examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py) | `ZIG(3, pct)` trailing swing deletion & mid-leg backfill in `GBK` `日期`+`时间` exports | Sequential L1 left-to-right inclusion + sealed right-bar fractal export |
| **2. TradingView (Pine v5)** | [`02_tradingview_pine_exporter_and_audit.py`](../../examples/integrations/02_tradingview_pine_exporter_and_audit.py) + [`tradingview_non_repainting_exporter.pine`](./tradingview_non_repainting_exporter.pine) | `request.security(..., lookahead=barmerge.lookahead_on)` leaking unclosed HTF highs | `barstate.isconfirmed` + `high[1]` with `lookahead=barmerge.lookahead_off` |
| **3. Backtrader** | [`03_backtrader_indicator_causal_wrapper.py`](../../examples/integrations/03_backtrader_indicator_causal_wrapper.py) | Overwriting historical `self.lines.pivot[-offset]` slots on stepped highs | Writing exclusively to current slot `self.lines.pivot[0]` at `birth_k` |
| **4. Freqtrade** | [`04_freqtrade_populate_indicators_auditor.py`](../../examples/integrations/04_freqtrade_populate_indicators_auditor.py) | Whole-table `dataframe['high'].max()` scaling + `.shift(-1)` in `populate_indicators` | Trailing `max(highs[i-W:i+1])` + right-bar confirmation (`shift(+1)`) |
| **5. Pandas / Vector Research** | [`05_pandas_vector_research_leak_auditor.py`](../../examples/integrations/05_pandas_vector_research_leak_auditor.py) | `rolling(..., center=True)`, forward-return correlation, and `confirm_ts < ts` | Trailing `center=False` window, lagged autocorrelation, `confirm_ts >= ts` |

---

## Step-by-Step Platform Export & Audit Recipes

### 1. Tongdaxin (通达信) GBK Formula Exports

`chanlun-bench` natively decodes `gbk` / `gb18030` / `utf-8-sig` / `utf-8` and automatically merges separate `日期` + `时间` columns. If your Tongdaxin export is whitespace/tab-delimited `.txt`, convert and audit in two commands:

```bash
# Convert raw Tongdaxin TXT exports (optional if already comma/tab CSV)
PYTHONPATH=src python -B examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py \
  --convert-raw-tdx tdx_k40.txt --out-csv tdx_t1.csv

# Run the bundled T1 (K=40) vs T2 (K=80) ZIG vs Causal L1 GBK comparison
PYTHONPATH=src python -B examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py
```

Verified stdout:

```text
=== 01 · Tongdaxin (GBK) T1 (K=40) vs T2 (K=80) Snapshot Audit ===
[REPAINT_DETECTED] tdx_zig_k40_vs_k80 (platform=tdx, cutoff=2026-03-03T05:00:00Z): early=6 late=6 unchanged=5 disappeared=1 backfilled=1 mutated=0 post_cutoff=5 repaint=28.57%
[PASS] tdx_causal_l1_k40_vs_k80 (platform=tdx, cutoff=2026-03-03T05:00:00Z): early=7 late=7 unchanged=7 disappeared=0 backfilled=0 mutated=0 post_cutoff=6 repaint=0.00%
```

### 2. TradingView Pine Script v5 (`Bar Replay` + Companion `.pine` Exporter)

1. Load [`docs/tutorials/tradingview_non_repainting_exporter.pine`](./tradingview_non_repainting_exporter.pine) onto your TradingView chart.
2. Rewind **Bar Replay** to cutoff `T1`, export chart data (or copy Pine Logs CSV rows) as `tv_t1.csv`, advance 40+ bars to `T2`, and export `tv_t2.csv`.
3. Upload both CSVs locally in your browser at [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check) or run:

```bash
PYTHONPATH=src python -B examples/integrations/02_tradingview_pine_exporter_and_audit.py
```

Verified stdout:

```text
=== 02 · TradingView Pine v5 T1 (K=40) vs T2 (K=80) Snapshot Audit ===
[REPAINT_DETECTED] tv_pine_lookahead_on_k40_vs_k80 (platform=tradingview): unchanged=5/6 mutated=1 backfilled=1 causal_violations=0 post_cutoff=6 repaint=28.57%
[PASS] tv_pine_causal_confirmed_k40_vs_k80 (platform=tradingview): unchanged=5/5 mutated=0 backfilled=0 causal_violations=0 post_cutoff=6 repaint=0.00%
```

### 3. Backtrader Line-Buffer Indicators (Zero Heavy Dependencies)

Wrap any Backtrader-style `self.data.high[0]` / `self.lines` indicator class with `BacktraderCausalWrapperAdapter` to run full bar-by-bar `bars[:k+1]` prefix replay:

```bash
PYTHONPATH=src python -B examples/integrations/03_backtrader_indicator_causal_wrapper.py
```

Verified stdout:

```text
=== 03 · Backtrader Line-Buffer `sub[:K+1]` Replay & CSV Snapshot Audit ===
[REPLAY] bt_retroactive_swing_rewriter: passed=False disappeared=1 repaint=5.26%
[REPLAY] bt_causal_right_bar_fractal:   passed=True disappeared=0 repaint=0.00%
[REPAINT_DETECTED] bt_rewriter_k40_vs_k80: disappeared=1 repaint=20.00%
[PASS] bt_causal_k40_vs_k80: unchanged=9/9 repaint=0.00%
```

### 4. Freqtrade `populate_indicators(dataframe, metadata)` One-Line Auditor

In Freqtrade backtests, `populate_indicators` receives the entire historical candle table at once. Import `audit_freqtrade_populate_indicators` to slice `dataframe[:40]` vs `dataframe[:80]` and verify zero whole-table leakage:

```bash
PYTHONPATH=src python -B examples/integrations/04_freqtrade_populate_indicators_auditor.py
```

Verified stdout:

```text
=== 04 · Freqtrade `populate_indicators` T1 (K=40) vs T2 (K=80) Truncation Audit ===
[REPAINT_DETECTED] freqtrade_leaky_shift_and_global_max: unchanged=3/7 disappeared=1 backfilled=0 mutated=3 post_cutoff=6 repaint=57.14%
[PASS] freqtrade_causal_trailing_window: unchanged=6/6 disappeared=0 backfilled=0 mutated=0 post_cutoff=9 repaint=0.00%
```

### 5. General Pandas / Vectorized Research DataFrames

Audit research notebooks for `rolling(..., center=True)`, full-sample/forward correlation, and `confirm_ts < ts` premature fractal confirmation:

```bash
PYTHONPATH=src python -B examples/integrations/05_pandas_vector_research_leak_auditor.py
```

Verified stdout:

```text
=== 05 · Vectorized Research DataFrame Three-Class Future-Leak Audit ===
[REPAINT_DETECTED] vector_center_true_fwd_corr_premature: unchanged=3/5 disappeared=2 mutated=0 causal_order_violations=1 post_cutoff=6 repaint=60.00%
[PASS] vector_causal_trailing_right_bar_lock: unchanged=4/4 disappeared=0 mutated=0 causal_order_violations=0 post_cutoff=5 repaint=0.00%
```

---

## Next Steps in the ChanProof Verification Ecosystem

- **Zero-Install Browser CSV Check:** Drag your `T1` and `T2` CSV exports into [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check) (or [`docs/web/csv-inspector.html`](../web/csv-inspector.html) offline).
- **108-Lesson L1–L6 Geometric Rules:** Cross-check right-bar confirmation, Lesson 62/77 old vs new strokes, feature-sequence gaps, and `[ZD, ZG]` overlap axioms in [`chanlun-108-canon-notes`](https://github.com/ChanProof/chanlun-108-canon-notes) and [`https://chanproof.com/learn`](https://chanproof.com/learn).
- **Cryptographic Pre-Commit Manifests:** Seal and verify `CHANPROOF_BLIND_COMMIT_V1` SHA-256 scorecards offline with [`chanproof-verify`](https://github.com/ChanProof/chanproof-verify).
