# Changelog

All notable changes to `chanlun-bench` are documented in this file.

## [0.2.1] - 2027-01-01

### Fixed
- Added explicit `YYYYMMDD HH:MM[:SS]` and `YYYYMMDD HHMM[SS]` timestamp formats to `csv_audit._DATETIME_FORMATS` so Tongdaxin-style separated `日期,时间` exports parse identically on Python 3.10.

## [0.2.0] - 2027-01-01

### Added
- **Cross-platform CSV Anti-Repaint / Look-Ahead Bias Audit module (`chanlun_bench.csv_audit`)** using Python standard library modules only (zero extra dependencies):
  - Dataclasses `CsvSignalRow`, `CsvAuditDefect`, and `CsvAuditSummary` with `.to_dict()`.
  - Robust CSV loader supporting `utf-8-sig`, `utf-8`, `gb18030`, and `gbk` encodings, automatic delimiter detection (`,`, tab, `;`), column alias normalization for Tongdaxin (TDX), TradingView, and Python exports, automatic `Date`+`Time` / `日期`+`时间` pairing, explicit column overrides, and ISO-8601 / slash-date / `YYYYMMDD` / UNIX epoch timestamp parsing.
  - Deterministic snapshot diff engine (`audit_csv_snapshots`, `audit_csv_rows`) detecting `disappeared_signal`, `backfilled_signal`, `timestamp_shift`, `mutated_signal`, and `causal_order_violation`, with strict fail-closed `EMPTY_WINDOW` handling.
  - Report and blind-commit bundle writer (`write_csv_audit_bundle`) generating `csv_audit_report.md`, `csv_audit_scorecard.json` (`chanlun_bench_csv_audit_v1`), and `blind_commit_manifest.json` (`CHANPROOF_BLIND_COMMIT_V1`).
- New CLI subcommand `chanlun-bench audit-csv` supporting `--demo`, `--early`/`--late`, `--platform`, `--cutoff`, `--price-tol`, explicit column overrides, `--salt-hex`, and `--strict-exit`.
- Three pure synthetic teaching CSV sample pairs bundled under `src/chanlun_bench/data/csv_samples/` (TDX repaint demo, TradingView look-ahead demo, Python causal clean demo) plus `examples/csv_audit_quickstart.py`.
- Public API exports for CSV audit helpers in `chanlun_bench.__init__`.

### Compatibility
- `datasets/canon_edge_cases_v1.json`, `src/chanlun_bench/data/canon_edge_cases_v1.json`, `causal_harness.py`, `dataset_generator.py`, and `reference_baselines.py` remain unchanged.
- `chanlun-bench run --demo` preserves exact v0.1.0 SHA-256 digests (`dataset_sha256` and `scorecard_sha256`).

## [0.1.0] - 2026-12-28

### Added
- Initial MIT open-source release of `chanlun-bench`.
- Deterministic `bars[:k+1]` causal replay harness with `birth_k` locking checks.
- 40 synthetic 《缠中说禅 108 课》 geometric edge-case fixtures (`CLB-001`–`CLB-040`) across 8 categories.
- Built-in reference baselines (`strict_causal_fractal`, `naive_global_swing`) and optional local adapters (`czsc`, `chanpy`).
- Canonical JSON serialization, SHA-256 scorecards, and `CHANPROOF_BLIND_COMMIT_V1` blind-commit manifests.
- CLI commands `run`, `generate-dataset`, and `list-adapters`.
