# chanlun-bench

[ChanProof · chanlun-bench](https://github.com/ChanProof/chanlun-bench) · [Provenance / 来源](PROVENANCE.md) · MIT · Copyright (c) 2026 ChanProof Open Source Contributors

**Open-source causal replay (`bars[:k+1]`) look-ahead bias benchmark & 108-lesson canon edge-case suite for ChanLun (Chan Theory) engines.**

[![CI](https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/python-3.10+-green.svg)](pyproject.toml)
[![Governance: Research Only](https://img.shields.io/badge/LIVE__TRADING__APPROVED-NO-lightgrey.svg)](DISCLAIMER.md)

[中文文档 (README.zh-CN.md)](README.zh-CN.md) · [Methodology](METHODOLOGY.md) · [Disclaimer](DISCLAIMER.md)

> **Governance Status:** `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`. Pure engineering verification benchmark using 100% deterministic synthetic OHLCV fixtures. Not financial advice.

---

## Why `chanlun-bench` Exists

Quantitative libraries for **ChanLun (缠论 / Chan Theory)** vary widely in how they handle K-bar inclusion merging, fractal confirmation, stroke rules, feature-sequence gaps, and segment breaks. One subtle failure mode is **look-ahead bias (repainting)**: a parser appears accurate on a completed historical chart, yet silently moves, overwrites, or deletes earlier signals as new bars arrive.

`chanlun-bench` acts as an independent, MIT-licensed **"referee"** benchmark built around three orthogonal engineering dimensions:

1. **Bar-by-bar causal non-repainting (`bars[:k+1]` replay & `birth_k` lock)** — detects retroactive edits, disappeared signals, timestamp shifts, and prefix-vs-full divergence.
2. **108-lesson canon geometric edge-case fidelity** — 40 deterministic synthetic OHLCV fixtures (`CLB-001` through `CLB-040`) spanning 8 canonical geometric categories from the public 《缠中说禅108课》 literature.
3. **Cryptographic pre-commit verifiability** — outputs canonical JSON scorecards, SHA-256 digests, and `CHANPROOF_BLIND_COMMIT_V1` blind-commit manifests compatible with offline verification tools such as `chanproof-verify`.

## Respectful Ecosystem Comparison

This project builds with deep respect for existing open-source ChanLun ecosystems:

| Ecosystem | Primary Strength | Scope Focus in This Comparison |
| --- | --- | --- |
| **`czsc` (`waditu/czsc`)** | Mature Rust-accelerated backtesting ecosystem, rich Tushare integration, and active production community | Evaluated via optional local adapter (`--adapter czsc`) for bar-by-bar causal stability and edge-case behavior |
| **`chan.py` (`Vespa314/chan.py`)** | Comprehensive morphology modeling, multi-timeframe alignment, and rich geometric/visual analysis framework | Evaluated via optional local adapter (`--adapter chanpy`) for bar-by-bar causal stability and edge-case behavior |
| **`chanlun-bench` (this repo)** | Zero-dependency referee harness measuring `bars[:k+1]` repaint rates, 108-lesson edge cases, and SHA-256 / `CHANPROOF_BLIND_COMMIT_V1` digests | Verification benchmark only — not a trading strategy or replacement for backtest/visualization frameworks |

> **No fabricated third-party scores.** This repository publishes **only** real executed measurements for its two built-in reference baselines. Third-party adapter rows remain `N/A (run locally)` until you execute them yourself in your own environment.

---

## Quick Start

Requires Python `3.10+` with zero mandatory runtime dependencies.

```bash
git clone https://github.com/ChanProof/chanlun-bench.git
cd chanlun-bench
pip install -e .
```

Run the built-in reproducible demo benchmark:

```bash
chanlun-bench run --demo --output artifacts/demo_report
```

Or run directly from source without installing:

```bash
PYTHONPATH=src python -B -m chanlun_bench run --demo --output artifacts/demo_report
```

Run tests:

```bash
PYTHONPATH=src python -B -m pytest -q
```

---

## Built-in Reference Baseline Results (Executed Demo)

Running `chanlun-bench run --demo` on `datasets/canon_edge_cases_v1.json` (40 synthetic fixtures) compares two built-in reference baselines:

| Adapter | Status | Cases Passed | Emitted Signals | Retroactive Repaint | Disappeared Signal | Timestamp Shift | Prefix vs Full Divergence | Future Index Leaks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `strict_causal_fractal` | Executed (built-in) | `40/40` | `197` | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `0` |
| `naive_global_swing` | Executed (built-in) | `10/40` | `111` | `55.86%` | `41.44%` | `32.43%` | `66.89%` | `0` |
| `czsc` (`waditu/czsc`) | Optional adapter | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |
| `chan.py` (`Vespa314/chan.py`) | Optional adapter | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |

Exact deterministic digests from `chanlun-bench run --demo` (using bundled dataset `datasets/canon_edge_cases_v1.json`):

- `dataset_sha256`: `714d89e0eb42b50baef20227494aa7bd8d320db78e17b724a9752f4a32f997ff`
- `scorecard_sha256`: `a632ce142a61bb693eeb823167c76de507c30f854ef7d3df50dd6a3b8c00634b`
- `commitment_sha256` (`CHANPROOF_BLIND_COMMIT_V1`, demo salt): `02ed9343953ee12cbfee0dcc5578bff4333f298d224d95578989e3542159974d`

Full per-category breakdowns are written to `artifacts/demo_report/leaderboard.md`, `artifacts/demo_report/scorecard.json`, and `artifacts/demo_report/blind_commit_manifest.json`.

---

## Reproducible Commands for Optional Third-Party Adapters

Install the optional package in an isolated virtual environment, then invoke the adapter:

```bash
# Inspect registered adapters and installation status
chanlun-bench list-adapters

# Run optional waditu/czsc adapter
pip install czsc
chanlun-bench run --adapter czsc --output artifacts/czsc_report

# Run optional Vespa314/chan.py adapter
pip install chan.py
chanlun-bench run --adapter chanpy --output artifacts/chanpy_report
```

If an optional package is not installed, the adapter raises a clean `ImportError` (via `AdapterUnavailableError`) with exact installation guidance rather than failing obscurely.

---

## Output Artifacts & Cryptographic Digest

Every run produces:

- `leaderboard.md` — human-readable summary table, category rollup, and reproducible adapter commands.
- `scorecard.json` — canonical JSON scorecard with embedded `scorecard_sha256` and dataset SHA-256 hash.
- `blind_commit_manifest.json` — `CHANPROOF_BLIND_COMMIT_V1` commitment manifest computed as:

```text
SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))
```

Regenerate and verify the synthetic dataset at any time:

```bash
chanlun-bench generate-dataset --output datasets/canon_edge_cases_v1.json
```

---

## Dataset Coverage (40 Deterministic Fixtures)

- `kline_inclusion` (`CLB-001`–`CLB-005`): Lesson 62, 65 K-bar inclusion polarity, cascades, direction flips, flat bars
- `fractal_boundary` (`CLB-006`–`CLB-010`): Lesson 62, 65, 67 top/bottom fractals, shared-bar edges, V-reversals
- `stroke_bar_count` (`CLB-011`–`CLB-015`): Lesson 65, 67, 77 old-bi 5-bar vs new-bi rules & invalidation
- `gap_jump` (`CLB-016`–`CLB-020`): Lesson 62, 65, 67 breakaway/exhaustion gaps & island reversals
- `feature_sequence` (`CLB-021`–`CLB-025`): Lesson 67, 71, 79 feature-sequence inclusion & gap cases
- `segment_destruction` (`CLB-026`–`CLB-030`): Lesson 67, 71, 79 direct breaks, pseudo-breaks, confirmed gap breaks
- `pivot_extension_expansion` (`CLB-031`–`CLB-035`): Lesson 17, 18, 20, 21 pivot formation, oscillation, 9-stroke expansion, 3B setups
- `divergence_setup` (`CLB-036`–`CLB-040`): Lesson 15, 24, 25, 27, 29 trend/consolidation divergence & non-divergence traps

---

## License

MIT License — see [LICENSE](LICENSE). See [DISCLAIMER.md](DISCLAIMER.md) for research-only status.
