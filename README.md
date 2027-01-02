<p align="center">
  <a href="https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=hero_banner">
    <img src="https://raw.githubusercontent.com/ChanProof/chanlun-bench/main/docs/assets/banner.png" alt="chanlun-bench — Bar-by-Bar Causal Replay Look-Ahead Bias Referee" width="100%" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/ChanProof"><b>ChanProof Org</b></a> ·
  <a href="https://github.com/ChanProof/awesome-chanlun">awesome-chanlun (资源导航)</a> ·
  <b>chanlun-bench</b> ·
  <a href="https://github.com/ChanProof/chanproof-verify">chanproof-verify (离线验真)</a> ·
  <a href="https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=top_nav">Web Benchmarks Hub</a>
</p>

<p align="center">
  <a href="https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml"><img src="https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://pypi.org/project/chanlun-bench/"><img src="https://img.shields.io/pypi/v/chanlun-bench.svg?color=00D8FF" alt="PyPI Version" /></a>
  <a href="https://pypi.org/project/chanlun-bench/"><img src="https://img.shields.io/pypi/dm/chanlun-bench.svg?color=00E699" alt="PyPI Downloads" /></a>
  <a href="https://github.com/ChanProof/chanlun-bench/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.10+-38BDF8.svg" alt="Python 3.10+" /></a>
  <a href="https://github.com/ChanProof/chanlun-bench/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT" /></a>
  <a href="https://github.com/ChanProof/chanlun-bench/blob/main/DISCLAIMER.md"><img src="https://img.shields.io/badge/LIVE__TRADING__APPROVED-NO-64748B.svg" alt="Governance: Research Only" /></a>
</p>

# chanlun-bench

[ChanProof · chanlun-bench](https://github.com/ChanProof/chanlun-bench) · [Provenance / 来源](https://github.com/ChanProof/chanlun-bench/blob/main/PROVENANCE.md) · MIT · Copyright (c) 2026 ChanProof Open Source Contributors

> **Independent non-repainting and look-ahead bias audit for ChanLun (缠论 / Chan Theory) engines and exported signal CSVs across Tongdaxin (通达信), TradingView, and Python strategies — built by ChanProof.**  
> **面向通达信、TradingView 与 Python 策略的独立防重绘 / 未来函数体检工具（`bars[:k+1]` 逐根回放 + 跨平台 CSV 快照比对）。**

[中文文档 (README.zh-CN.md)](https://github.com/ChanProof/chanlun-bench/blob/main/README.zh-CN.md) · [Methodology](https://github.com/ChanProof/chanlun-bench/blob/main/METHODOLOGY.md) · [Disclaimer](https://github.com/ChanProof/chanlun-bench/blob/main/DISCLAIMER.md) · [Web Benchmarks Hub](https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=subnav_benchmarks) · [Engine Comparison](https://chanproof.com/compare/chanlun-engines?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=subnav_compare)

> **Governance Status:** `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`. Pure software-engineering verification benchmark using 100% deterministic synthetic OHLCV fixtures. Not financial advice.

---

## 10-Second Quick Start

Requires Python `3.10+` with **zero mandatory runtime dependencies**:

```bash
pip install chanlun-bench
chanlun-bench run --demo --output artifacts/demo_report
```

Or run from source without installing:

```bash
git clone https://github.com/ChanProof/chanlun-bench.git && cd chanlun-bench
PYTHONPATH=src python -B -m chanlun_bench run --demo --output artifacts/demo_report
```

---

## Real Executed Output (`chanlun-bench run --demo`)

<p align="center">
  <img src="https://raw.githubusercontent.com/ChanProof/chanlun-bench/main/docs/assets/demo-terminal.png" alt="Real executed output of chanlun-bench run --demo comparing strict_causal_fractal vs naive_global_swing" width="100%" />
</p>

On `datasets/canon_edge_cases_v1.json` (40 deterministic synthetic fixtures across 8 canon geometric categories):

| Adapter | Status | Cases Passed | Emitted Signals | Retroactive Repaint | Disappeared Signal | Timestamp Shift | Prefix vs Full Divergence | Future Leaks |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`strict_causal_fractal`** | Executed (built-in) | **`40/40`** | `197` | **`0.00%`** | **`0.00%`** | **`0.00%`** | **`0.00%`** | **`0`** |
| **`naive_global_swing`** | Executed (built-in) | `10/40` | `111` | `55.86%` | `41.44%` | `32.43%` | `66.89%` | `0` |
| `czsc` (`waditu/czsc`) | Optional adapter | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |
| `chan.py` (`Vespa314/chan.py`) | Optional adapter | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |

Exact deterministic digests from `chanlun-bench run --demo`:
- `dataset_sha256`: `714d89e0eb42b50baef20227494aa7bd8d320db78e17b724a9752f4a32f997ff`
- `scorecard_sha256`: `a632ce142a61bb693eeb823167c76de507c30f854ef7d3df50dd6a3b8c00634b`
- `commitment_sha256` (`CHANPROOF_BLIND_COMMIT_V1`, demo salt): `02ed9343953ee12cbfee0dcc5578bff4333f298d224d95578989e3542159974d`

---

## Cross-Platform CSV Anti-Repaint Audit (`chanlun-bench audit-csv`)

In `v0.2.0`, `chanlun-bench` adds a zero-dependency CSV snapshot diff engine for checking exported signals from **Tongdaxin (通达信)** (`utf-8` / `gb18030` / `gbk`, separate `日期`+`时间` columns), **TradingView** (`Date/Time`, `Type`, `Signal`, `Price USD`), and **Python** strategies (`timestamp`, `signal_id`, `kind`, `price`, `confirm_ts`).

```bash
# Run the three bundled synthetic teaching pairs (TDX, TradingView, Python)
chanlun-bench audit-csv --demo --output artifacts/csv_audit_demo

# Audit your own early vs. late CSV exports (use --strict-exit in CI)
chanlun-bench audit-csv \
  --early path/to/early_snapshot.csv \
  --late path/to/late_snapshot.csv \
  --platform auto \
  --output artifacts/csv_audit \
  --strict-exit
```

Optional overrides: `--cutoff <ts>`, `--price-tol <float>`, `--ts-col`, `--kind-col`, `--price-col`, `--id-col`, `--confirm-ts-col`, and `--salt-hex <64-hex>`.

Real executed output from `chanlun-bench audit-csv --demo` (pure synthetic teaching CSVs):

| Case | Platform | Status | Early/Late (Window) | Unchanged | Disappeared | Backfilled | Shifted | Mutated | Causal Violations | Post-Cutoff | Overall Repaint |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `tdx_zig_repaint_demo` | `tdx` | `REPAINT_DETECTED` | `4/4` | `3` | `1` | `1` | `0` | `0` | `0` | `1` | `40.00%` |
| `tradingview_pine_lookahead_demo` | `tradingview` | `REPAINT_DETECTED` | `4/5` | `3` | `0` | `1` | `0` | `1` | `0` | `1` | `40.00%` |
| `python_causal_clean_demo` | `python` | `PASS` | `4/4` | `4` | `0` | `0` | `0` | `0` | `0` | `2` | `0.00%` |

Exact deterministic digests from `chanlun-bench audit-csv --demo`:
- `scorecard_sha256`: `4fd4120cea790b2ab44ee03de623a33df75029d0ee6593aea25175377bd9e97d`
- `commitment_sha256` (`CHANPROOF_BLIND_COMMIT_V1`, demo salt): `7578f857d3f8263e0f15b45ecda73080e7b4814e55f21b10650b23a9042d3ed7`

See [`examples/csv_audit_quickstart.py`](https://github.com/ChanProof/chanlun-bench/blob/main/examples/csv_audit_quickstart.py) for programmatic usage.

> **No Python? Zero-Install Offline Browser Tool:** Open [`docs/web/csv-inspector.html`](docs/web/csv-inspector.html) directly in any modern browser—or visit [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check)—for 100% local drag-and-drop CSV anti-repaint inspection (zero external CDN, zero bytes uploaded, GBK/GB18030 + UTF-8, bilingual EN/ZH).

### Five-Platform Dual-Snapshot Export & Integration Tutorials (`T1` vs `T2`)

Need a ready-to-run exporter or causal audit harness for your own trading/research stack? Every script in [`examples/integrations/`](examples/integrations/) runs on **100% Python standard library** (normal and `python -O` modes):

- **Full Bilingual Step-by-Step Guides:** [English 5-Platform Guide](docs/tutorials/01_Five_Platform_Anti_Repaint_Guide_EN.md) · [中文五平台实战指南](docs/tutorials/02_五平台导出CSV与防未来函数实战指南_ZH.md)
- **Tongdaxin (通达信 GBK + `ZIG` vs Causal L1):** [`examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py`](examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py)
- **TradingView (Pine Script v5 + `lookahead_on` Audit):** [`examples/integrations/02_tradingview_pine_exporter_and_audit.py`](examples/integrations/02_tradingview_pine_exporter_and_audit.py) + [`docs/tutorials/tradingview_non_repainting_exporter.pine`](docs/tutorials/tradingview_non_repainting_exporter.pine)
- **Backtrader (`self.lines` Zero-Dependency Wrapper):** [`examples/integrations/03_backtrader_indicator_causal_wrapper.py`](examples/integrations/03_backtrader_indicator_causal_wrapper.py)
- **Freqtrade (`populate_indicators` Truncation Auditor):** [`examples/integrations/04_freqtrade_populate_indicators_auditor.py`](examples/integrations/04_freqtrade_populate_indicators_auditor.py)
- **Pandas / Vectorized Research (3-Class Leak Detector):** [`examples/integrations/05_pandas_vector_research_leak_auditor.py`](examples/integrations/05_pandas_vector_research_leak_auditor.py)

---

## Why `chanlun-bench` Exists & How It Works

A ChanLun parser can look impressively accurate on a finished historical chart while quietly modifying, shifting, or deleting earlier fractals, strokes, or buy/sell points as new bars arrive.

<p align="center">
  <img src="https://raw.githubusercontent.com/ChanProof/chanlun-bench/main/docs/assets/causal-replay-flow.png" alt="How bars[:k+1] prefix truncation catches look-ahead bias and outputs verifiable scorecards" width="100%" />
</p>

`chanlun-bench` acts as an independent, MIT-licensed **referee** across three orthogonal dimensions:

1. **Bar-by-bar causal non-repainting (`bars[:k+1]` replay & `birth_k` lock)** — detects retroactive edits, disappeared signals, timestamp shifts, and prefix-vs-full divergence.
2. **108-lesson canon geometric edge-case fidelity** — 40 deterministic synthetic OHLCV fixtures (`CLB-001` through `CLB-040`) spanning 8 canonical geometric categories from the public 《缠中说禅 108 课》 literature.
3. **Cryptographic pre-commit verifiability** — outputs canonical JSON scorecards, SHA-256 digests, and `CHANPROOF_BLIND_COMMIT_V1` blind-commit manifests verifiable offline with [`chanproof-verify`](https://github.com/ChanProof/chanproof-verify).

---

## Test Your Own Engine (25-Line Example & Optional Adapters)

### 1. Wrap any custom parser in Python

See the complete runnable example in [`examples/custom_adapter_quickstart.py`](https://github.com/ChanProof/chanlun-bench/blob/main/examples/custom_adapter_quickstart.py):

```bash
PYTHONPATH=src python -B examples/custom_adapter_quickstart.py
```

### 2. Run optional third-party adapters locally

> **Zero fabricated third-party scores.** We deeply respect [`waditu/czsc`](https://github.com/waditu/czsc) and [`Vespa314/chan.py`](https://github.com/Vespa314/chan.py). No third-party scores are hardcoded in this repo; run optional adapters in your own environment to inspect exact local behavior:

```bash
# Inspect registered adapters and installation status
chanlun-bench list-adapters

# Run optional waditu/czsc adapter locally
pip install "chanlun-bench[czsc]"
chanlun-bench run --adapter czsc --output artifacts/czsc_report

# Run optional Vespa314/chan.py adapter locally
pip install git+https://github.com/Vespa314/chan.py.git
chanlun-bench run --adapter chanpy --output artifacts/chanpy_report
```

| Ecosystem | Primary Strength | Role in `chanlun-bench` |
| :--- | :--- | :--- |
| **`czsc` (`waditu/czsc`)** | Mature Rust-accelerated backtesting ecosystem & Tushare integration | Optional local adapter (`--adapter czsc`) |
| **`chan.py` (`Vespa314/chan.py`)** | Comprehensive morphology modeling, multi-level interval nesting & plotting | Optional local adapter (`--adapter chanpy`) |
| **`chanlun-bench` (this repo)** | Zero-dependency causal replay referee (`bars[:k+1]`), 40 canon fixtures & SHA-256 scorecards | Verification benchmark only — not a strategy or backtest replacement |

---

## Verify Scorecard Commitments with `chanproof-verify`

Every benchmark run writes `leaderboard.md`, `scorecard.json`, and `blind_commit_manifest.json` (`SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))`):

```bash
pip install chanproof-verify
chanproof-verify blind-reveal artifacts/demo_report/blind_commit_manifest.json --allow-demo-keys
```

Or inspect the interactive web benchmark hub & engine comparison at [`chanproof.com/benchmarks`](https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=verify_hub) and [`chanproof.com/compare/chanlun-engines`](https://chanproof.com/compare/chanlun-engines?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=verify_compare).

---

## Dataset Coverage (40 Deterministic Fixtures)

| Category | IDs | Public 108-Lesson Scope |
| :--- | :--- | :--- |
| `kline_inclusion` | `CLB-001`–`CLB-005` | Lesson 62, 65 K-bar inclusion polarity, cascades, direction flips, flat bars |
| `fractal_boundary` | `CLB-006`–`CLB-010` | Lesson 62, 65, 67 top/bottom fractals, shared-bar edges, V-reversals |
| `stroke_bar_count` | `CLB-011`–`CLB-015` | Lesson 65, 67, 77 old-bi 5-bar vs new-bi rules & invalidation |
| `gap_jump` | `CLB-016`–`CLB-020` | Lesson 62, 65, 67 breakaway/exhaustion gaps & island reversals |
| `feature_sequence` | `CLB-021`–`CLB-025` | Lesson 67, 71, 79 feature-sequence inclusion & gap cases |
| `segment_destruction` | `CLB-026`–`CLB-030` | Lesson 67, 71, 79 direct breaks, pseudo-breaks, confirmed gap breaks |
| `pivot_extension_expansion` | `CLB-031`–`CLB-035` | Lesson 17, 18, 20, 21 pivot formation, oscillation, 9-stroke expansion, 3B setups |
| `divergence_setup` | `CLB-036`–`CLB-040` | Lesson 15, 24, 25, 27, 29 trend/consolidation divergence & non-divergence traps |

Regenerate and verify the synthetic dataset at any time:

```bash
chanlun-bench generate-dataset --output datasets/canon_edge_cases_v1.json
PYTHONPATH=src python -B -m pytest -q
```

---

## Contributing & License

Have a ChanLun engine adapter or edge-case fixture proposal? Open an issue via our [Adapter Submission Template](https://github.com/ChanProof/chanlun-bench/issues/new?template=submit_adapter.yml).

MIT License — see [LICENSE](https://github.com/ChanProof/chanlun-bench/blob/main/LICENSE) and [DISCLAIMER.md](https://github.com/ChanProof/chanlun-bench/blob/main/DISCLAIMER.md).

---

<p align="center">
  <b>ChanProof Open Research Lab</b> ·
  <a href="https://chanproof.com/?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=footer_home">Website</a> ·
  <a href="https://github.com/ChanProof/awesome-chanlun">awesome-chanlun</a> ·
  <a href="https://github.com/ChanProof/chanproof-verify">chanproof-verify</a> ·
  <a href="https://chanproof.com/academy?utm_source=github&utm_medium=readme&utm_campaign=chanlun_bench&utm_content=footer_academy">108-Lesson Academy</a> ·
  <a href="https://www.youtube.com/@chanproof-chanlun-lianghua">YouTube</a> ·
  <a href="https://x.com/Vincent14877">X</a> ·
  <a href="https://discord.gg/HkUTArYXQy">Discord</a>
</p>
