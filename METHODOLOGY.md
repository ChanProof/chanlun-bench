# Methodology

`chanlun-bench` evaluates ChanLun (Chan Theory) analysis engines as deterministic state machines over ordered OHLCV bar streams. It focuses strictly on three verifiable engineering properties:

1. **Causal Non-Repainting (`bars[:k+1]` Prefix Replay)**
2. **108-Lesson Canon Geometric Edge-Case Coverage**
3. **Cryptographic Pre-Commit Reproducibility (`CHANPROOF_BLIND_COMMIT_V1`)**

> Governance status: `LIVE_TRADING_APPROVED = NO`, `real_capital_trades = 0`.

---

## 1. Bar-by-Bar Causal Replay (`sub[:K+1]` Harness)

Many quantitative backtest bugs occur when an indicator or structural parser silently uses bars after index `k` when emitting a signal supposedly known at bar `k`. Visual chart reviews often hide this defect because completed charts display only the final rewritten structure.

### Execution Protocol

For each synthetic fixture `bars = [b_0, b_1, ..., b_{N-1}]` and starting cutoff `min_prefix_k`:

1. **Full Reference Run**: Execute `full_signals = adapter.run(deep_copy(bars))`.
2. **Strict Prefix Loop**: For every `k` in `range(min_prefix_k, N)`:
   - Construct an isolated prefix slice `prefix = deep_copy(bars[:k+1])` so in-place mutations cannot leak across iterations or observe future bars.
   - Execute `current_signals = adapter.run(prefix)`.
   - Verify **Index Bound**: every emitted signal must satisfy `0 <= signal.bar_index <= k` and `0 <= signal.birth_k <= k`. Any violation increments `future_index_leak_count`.
   - Maintain a persistent registry `first_seen[signal_id] = (first_k, snapshot)` recording the first cutoff `k` at which each `signal_id` appeared.
   - For every previously emitted signal `sid` in `first_seen` (where `first_k < k`):
     - If `sid` is absent from `current_signals`: mark `sid` as **disappeared** and **retroactively repainted**.
     - If `sid` is present with a different `bar_index` or `ts`: mark `sid` as **timestamp-shifted** and **retroactively repainted**.
     - If `sid` is present with a different `kind` or `price` (beyond `1e-9` float tolerance): mark `sid` as **retroactively repainted**.
3. **Final Divergence Check**: Compare the immutable first-emitted signature set `E = {(sid, kind, bar_index, round(price, 6))}` against the full-run signature set `F = {(sid, kind, bar_index, round(price, 6))}`.

### Formal Metric Definitions

Let `U = len(first_seen)` be the total number of unique `signal_id` values emitted across all prefix steps for a fixture or aggregated across the benchmark suite:

| Metric | Formula | Causal Ideal |
| --- | --- | --- |
| `retroactive_repaint_rate` | `repainted_signals / max(1, total_emitted_signals)` | `0.0` (0.00%) |
| `disappeared_signal_rate` | `disappeared_signals / max(1, total_emitted_signals)` | `0.0` (0.00%) |
| `timestamp_shift_rate` | `timestamp_shifted_signals / max(1, total_emitted_signals)` | `0.0` (0.00%) |
| `prefix_vs_full_divergence` | `\|E Δ F\| / max(1, \|E ∪ F\|)` | `0.0` (0.00%) |
| `future_index_leak_count` | Count of emissions with `bar_index > k` or `birth_k > k` | `0` |

Note on zero-emission adapters: if an adapter emits zero signals across the entire suite, `signal_emitting_cases == 0` is reported prominently alongside `total_emitted_signals == 0` so trivial no-op engines cannot masquerade as strong causal parsers.

### Signal Identity Contract

Adapters must emit `Signal` records containing:

- `signal_id`: deterministic string identifier (for append-only causal engines, typically `"{kind}:{bar_index}"`; for slot-based engines, a persistent slot identifier).
- `kind`: normalized uppercase event label (for example `FRACTAL_TOP`, `FRACTAL_BOTTOM`, `STROKE_HIGH`, `STROKE_LOW`).
- `bar_index`: zero-based integer index of the structural anchor bar (e.g. fractal center bar).
- `birth_k`: zero-based integer index of the bar at which the signal became observable and locked.
- `price`: floating-point reference price at the anchor bar.
- `ts`: ISO-8601 UTC timestamp of `bars[bar_index]`.

Under a causal engine, `birth_k` is the lock bar: once a signal is emitted at `k = birth_k`, its `(signal_id, kind, bar_index, ts, price)` tuple must stay unchanged for all `k' >= birth_k`.

---

## 2. Synthetic 108-Lesson Canon Edge-Case Suite

`datasets/canon_edge_cases_v1.json` contains **40 deterministic synthetic OHLCV fixtures** (`CLB-001` through `CLB-040`), five per geometric category:

| Category | Fixtures | Public Lesson Refs | Geometric Stress Focus |
| --- | --- | --- | --- |
| `kline_inclusion` | `CLB-001` to `CLB-005` | Lessons 62, 65 | Up/down merge polarity, multi-bar chains, direction switches, flat bars |
| `fractal_boundary` | `CLB-006` to `CLB-010` | Lessons 62, 65, 67 | Clean top/bottom fractals, shared-bar overlap, equal peaks, V-reversals |
| `stroke_bar_count` | `CLB-011` to `CLB-015` | Lessons 65, 67, 77 | Old-bi 5-bar rule, 4-bar near-miss, new-bi threshold, stroke extension |
| `gap_jump` | `CLB-016` to `CLB-020` | Lessons 62, 65, 67 | Breakaway/exhaustion gaps, unfilled gap independence, island reversal |
| `feature_sequence` | `CLB-021` to `CLB-025` | Lessons 67, 71, 79 | Case-1 no-gap, inclusion merges, case-2 gaps, nested sequence merging |
| `segment_destruction` | `CLB-026` to `CLB-030` | Lessons 67, 71, 79 | Direct break, false break recovery, confirmed gap break, whipsaw |
| `pivot_extension_expansion` | `CLB-031` to `CLB-035` | Lessons 17, 18, 20, 21 | 3-stroke pivot, 5-stroke oscillation, 9-stroke expansion, 3B/failed 3B |
| `divergence_setup` | `CLB-036` to `CLB-040` | Lessons 15, 24, 25, 27, 29 | Trend divergence, consolidation divergence, non-divergence trap, small-to-large |

Every bar satisfies strict OHLCV invariants:

- `low <= min(open, close) <= max(open, close) <= high`
- `high >= low`
- `volume > 0`
- Strictly increasing ISO-8601 UTC timestamps
- Deterministic regeneration: re-running `chanlun-bench generate-dataset` produces byte-identical JSON and identical SHA-256 digest.

---

## 3. Built-in Reference Baselines vs. Optional Third-Party Adapters

### Built-in Reference Baselines (Executed by `--demo`)

- **`NaiveGlobalSwingBaseline`**: Intentionally models two common look-ahead pitfalls:
  1. Mutable swing slots (`swing_top_0`, `swing_bot_0`) whose `bar_index` and `price` are overwritten whenever a higher high or lower low appears later in the prefix (causes `timestamp_shift_rate > 0` and `retroactive_repaint_rate > 0`).
  2. Global full-window prominence pruning relative to the entire prefix range (causes previously emitted swings to disappear as volatility expands, triggering `disappeared_signal_rate > 0` and `prefix_vs_full_divergence > 0`).
- **`StrictCausalFractalBaseline`**: Implements strictly causal Lesson-62/65 K-bar inclusion merging and seals each fractal only **after** a new non-included merged bar appends past the fractal's right shoulder (`m[-4], m[-3], m[-2]` checked when `m[-1]` is newly created). Because already-sealed merged bars are mathematically immutable for all future inputs, every emitted signal is locked at `birth_k = k` with zero retroactive edits.

`StrictCausalFractalBaseline` is a minimal causal reference detector used to validate the benchmark harness itself; it is **not** a full multi-level ChanLun segment/pivot engine.

### Optional Third-Party Adapters (Not Executed in Demo)

Adapters for `czsc` (`waditu/czsc`) and `chan.py` (`Vespa314/chan.py`) are shipped in `src/chanlun_bench/adapters/` with clean `ImportError` handling. This repository publishes **no fabricated or hardcoded scores** for third-party packages. Researchers can install each package in an isolated environment and run:

```bash
pip install chanlun-bench czsc
chanlun-bench run --adapter czsc --output artifacts/czsc_report
```

```bash
pip install chanlun-bench chan.py
chanlun-bench run --adapter chanpy --output artifacts/chanpy_report
```

Because both libraries evolve rapidly and expose configurable options (for example old-bi vs new-bi flags or minimum bar counts), every generated scorecard records adapter configuration, runtime version, and environment metadata alongside the cryptographic digest.

---

## 4. Cryptographic Pre-Commit Manifest (`CHANPROOF_BLIND_COMMIT_V1`)

Every benchmark run emits three deterministic artifacts in the chosen output directory:

1. `leaderboard.md`: Human-readable Markdown summary table and per-category breakdown.
2. `scorecard.json`: Canonical JSON scorecard (UTF-8, lexicographically sorted keys, compact `,` and `:` separators, JS-compatible numeric formatting, non-finite floats rejected) plus `scorecard_sha256`.
3. `blind_commit_manifest.json`: Pre-commit manifest implementing the `CHANPROOF_BLIND_COMMIT_V1` commitment formula:

```text
commitment_sha256 = SHA256(
    UTF8("CHANPROOF_BLIND_COMMIT_V1")
    || salt_bytes (32 bytes)
    || UTF8(canonical_json(payload))
)
```

In `--demo` mode a fixed, clearly labeled non-production demo salt is used so anyone can reproduce byte-identical output. In standard runs, omitting `--salt-hex` generates a fresh 32-byte cryptographically secure random salt (`secrets.token_bytes(32)`).
