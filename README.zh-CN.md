# chanlun-bench

[ChanProof · chanlun-bench](https://github.com/ChanProof/chanlun-bench) · [Provenance / 来源](PROVENANCE.md) · MIT · Copyright (c) 2026 ChanProof Open Source Contributors

**面向缠论（Chan Theory）量化引擎的开源逐根截断回放（`bars[:k+1]`）未来函数基准测试与《缠中说禅108课》边界用例套件。**

[![CI](https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/python-3.10+-green.svg)](pyproject.toml)
[![Governance: Research Only](https://img.shields.io/badge/LIVE__TRADING__APPROVED-NO-lightgrey.svg)](DISCLAIMER.md)

[English Documentation (README.md)](README.md) · [评测方法论](METHODOLOGY.md) · [免责声明](DISCLAIMER.md)

> **合规状态：** `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`。本仓库仅提供纯数学合成 OHLCV 数据上的软件工程验证基准，不构成任何投资建议或实盘许可。

---

## 项目定位

缠论量化框架在包含关系合并、分型确认、老笔/新笔规则、特征序列缺口和线段破坏等细节上差异显著。最隐蔽的工程风险是**未来函数（重绘 / Look-Ahead Bias）**：在完整历史图上看似准确的信号，在逐根 K 线推进时可能被悄然修改、漂移甚至删除。

`chanlun-bench` 以独立、MIT 开源的“裁判（Referee）”角色，聚焦三个正交工程维度：

1. **逐根因果不可重绘（`bars[:k+1]` 回放与 `birth_k` 锁定）**：量化 `retroactive_repaint_rate`、`disappeared_signal_rate`、`timestamp_shift_rate` 与 `prefix_vs_full_divergence`。
2. **108 课原著几何边界一致性**：内置 40 组确定性合成 OHLCV 边界用例（`CLB-001` 至 `CLB-040`），覆盖 8 大核心几何场景。
3. **密码学事前承诺可验证性**：输出规范化 JSON（Canonical JSON）评分卡、SHA-256 摘要及兼容 `chanproof-verify` 的 `CHANPROOF_BLIND_COMMIT_V1` 盲提交清单。

## 对主流开源生态的客观定位

我们由衷尊重现有缠论开源生态的长期工程贡献：

| 开源生态 | 核心优势 | 本基准的比较维度 |
| --- | --- | --- |
| **`czsc`（`waditu/czsc`）** | 成熟的 Rust 加速回测体系、丰富的 Tushare 数据生态与活跃社区 | 通过可选本地适配器（`--adapter czsc`）评测逐根因果稳定性与边界行为 |
| **`chan.py`（`Vespa314/chan.py`）** | 完备的几何形态建模、多级别联立与丰富的可视化研究框架 | 通过可选本地适配器（`--adapter chanpy`）评测逐根因果稳定性与边界行为 |
| **`chanlun-bench`（本仓库）** | 零强制依赖的因果回放裁判器，专注 `bars[:k+1]` 重绘检测、108 课边界用例与 SHA-256 / `CHANPROOF_BLIND_COMMIT_V1` 摘要 | 仅作工程验证基准，不替代回测或可视化框架 |

> **零虚构第三方成绩。** 本仓库仅展示内置参考基线（`NaiveGlobalSwingBaseline` 与 `StrictCausalFractalBaseline`）的真实执行结果；第三方适配器在用户于本地环境自行运行前一律标注 `N/A (run locally)`。

---

## 快速开始

需要 Python `3.10+`，核心功能零第三方运行依赖：

```bash
git clone https://github.com/ChanProof/chanlun-bench.git
cd chanlun-bench
pip install -e .
```

运行内置可复现演示基准：

```bash
chanlun-bench run --demo --output artifacts/demo_report
```

不安装直接运行：

```bash
PYTHONPATH=src python -B -m chanlun_bench run --demo --output artifacts/demo_report
```

运行完整测试套件：

```bash
PYTHONPATH=src python -B -m pytest -q
```

---

## 内置参考基线实测结果（`--demo`）

在内置 40 组确定性合成用例（`datasets/canon_edge_cases_v1.json`）上的真实执行结果：

| 适配器 | 状态 | 通过数 | 发射信号数 | 事后重绘率 | 信号消失率 | 时间戳偏移率 | 前缀/全量差异 | 未来索引泄漏 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `strict_causal_fractal` | 内置已执行 | `40/40` | `197` | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `0` |
| `naive_global_swing` | 内置已执行 | `10/40` | `111` | `55.86%` | `41.44%` | `32.43%` | `66.89%` | `0` |
| `czsc`（`waditu/czsc`） | 可选适配器 | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |
| `chan.py`（`Vespa314/chan.py`） | 可选适配器 | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |

确定性摘要（`--demo` 演示盐值）：
- `dataset_sha256`: `714d89e0eb42b50baef20227494aa7bd8d320db78e17b724a9752f4a32f997ff`
- `scorecard_sha256`: `a632ce142a61bb693eeb823167c76de507c30f854ef7d3df50dd6a3b8c00634b`
- `commitment_sha256`: `02ed9343953ee12cbfee0dcc5578bff4333f298d224d95578989e3542159974d`

---

## 可选第三方适配器复现命令

```bash
# 查看已注册适配器与本地可用状态
chanlun-bench list-adapters

# 在独立环境中测试 waditu/czsc
pip install czsc
chanlun-bench run --adapter czsc --output artifacts/czsc_report

# 在独立环境中测试 Vespa314/chan.py
pip install chan.py
chanlun-bench run --adapter chanpy --output artifacts/chanpy_report
```

若未安装对应依赖，适配器会抛出包含清晰安装指引的 `AdapterUnavailableError`（`ImportError` 子类）。

---

## 输出产物与密码学摘要

每次运行生成三份文件：

- `leaderboard.md`：Markdown 对比排行榜、分类汇总与复现命令。
- `scorecard.json`：规范化 JSON 评分卡（含 `scorecard_sha256` 与数据集 SHA-256 哈希）。
- `blind_commit_manifest.json`：符合 `CHANPROOF_BLIND_COMMIT_V1` 规范的承诺清单：

```text
SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))
```

## 40 组确定性合成边界用例

- `kline_inclusion`（`CLB-001`–`CLB-005`）：第 62、65 课包含关系方向、连续合并与方向切换
- `fractal_boundary`（`CLB-006`–`CLB-010`）：第 62、65、67 课顶底分型、共用 K 线与 V 形反转
- `stroke_bar_count`（`CLB-011`–`CLB-015`）：第 65、67、77 课老笔 5K 边界、新笔规则与破坏失效
- `gap_jump`（`CLB-016`–`CLB-020`）：第 62、65、67 课突破缺口、衰竭缺口与岛型反转
- `feature_sequence`（`CLB-021`–`CLB-025`）：第 67、71、79 课特征序列无缺口/有缺口及嵌套合并
- `segment_destruction`（`CLB-026`–`CLB-030`）：第 67、71、79 课直接破坏、假破坏恢复与缺口确认
- `pivot_extension_expansion`（`CLB-031`–`CLB-035`）：第 17、18、20、21 课中枢形成、延伸、扩展与三买边界
- `divergence_setup`（`CLB-036`–`CLB-040`）：第 15、24、25、27、29 课趋势背驰、盘整背驰与加速陷阱

## 开源许可

MIT License，详见 [LICENSE](LICENSE)。免责与合规边界见 [DISCLAIMER.md](DISCLAIMER.md)。
