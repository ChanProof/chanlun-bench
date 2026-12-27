# Research & Verification Disclaimer

`chanlun-bench` is an open-source software engineering and statistical verification benchmark designed solely to measure **look-ahead bias (repainting)** and **geometric edge-case consistency** in rule-based market structure parsers derived from the public 108 ChanLun (Chan Theory) lessons.

## Status Declaration

- `LIVE_TRADING_APPROVED = NO`
- `real_capital_trades = 0`

## Scope Limitations

1. **Not financial or investment advice.** Nothing in this repository, its synthetic datasets, its scorecards, or its documentation constitutes investment advice, trading recommendations, solicitation, or a promise of future performance.
2. **Synthetic mathematical data only.** All built-in OHLCV fixtures in `datasets/canon_edge_cases_v1.json` are deterministically synthesized from geometric price patterns representing public ChanLun lesson rules. They contain no real brokerage data, no proprietary market feeds, and no live execution records.
3. **Engineering benchmark, not strategy profitability ranking.** A `0.00%` retroactive repaint rate proves causal stability under prefix truncation (`bars[:k+1]`); it does not guarantee profitability or market edge in live markets.
4. **No fabricated third-party scores.** Built-in demo runs execute only the repository's own reference baselines (`NaiveGlobalSwingBaseline` and `StrictCausalFractalBaseline`). Optional adapters for `czsc` (`waditu/czsc`) and `chan.py` (`Vespa314/chan.py`) are provided so researchers can reproduce measurements locally with their own installed versions.
5. **No warranty.** Provided under the MIT License without warranty of any kind. Users assume full responsibility for any research or engineering use.

## 中文声明

- `LIVE_TRADING_APPROVED = NO`
- `real_capital_trades = 0`

`chanlun-bench` 是面向缠论（Chan Theory）量化工程的开源软件测试基准，仅用于评测程序在逐根截断回放（`bars[:k+1]`）下的**未来函数/重绘率**及《缠中说禅108课》公开几何边界一致性。本仓库不构成任何投资建议、交易指导或收益承诺。内置数据集全部由确定性数学几何规则合成，不包含任何真实券商数据或实盘记录。因果零重绘证明的是代码在时间维度上的严谨性，不代表实盘盈利能力。
