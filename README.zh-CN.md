<p align="center">
  <a href="https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=hero_banner">
    <img src="docs/assets/banner.png" alt="chanlun-bench — 缠论逐根截断防未来函数评测基准" width="100%" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/ChanProof"><b>ChanProof 开源组织</b></a> ·
  <a href="https://github.com/ChanProof/awesome-chanlun">awesome-chanlun (资源导航)</a> ·
  <b>chanlun-bench</b> ·
  <a href="https://github.com/ChanProof/chanproof-verify">chanproof-verify (离线验真)</a> ·
  <a href="https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=top_nav">官网评测专题</a>
</p>

<p align="center">
  <a href="https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml"><img src="https://github.com/ChanProof/chanlun-bench/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://pypi.org/project/chanlun-bench/"><img src="https://img.shields.io/pypi/v/chanlun-bench.svg?color=00D8FF" alt="PyPI Version" /></a>
  <a href="https://pypi.org/project/chanlun-bench/"><img src="https://img.shields.io/pypi/dm/chanlun-bench.svg?color=00E699" alt="PyPI Downloads" /></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.10+-38BDF8.svg" alt="Python 3.10+" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT" /></a>
  <a href="DISCLAIMER.md"><img src="https://img.shields.io/badge/LIVE__TRADING__APPROVED-NO-64748B.svg" alt="仅限研究" /></a>
</p>

# chanlun-bench

[ChanProof · chanlun-bench](https://github.com/ChanProof/chanlun-bench) · [Provenance / 来源](PROVENANCE.md) · MIT · Copyright (c) 2026 ChanProof Open Source Contributors

> **ChanProof 开源实验室出品：面向通达信、TradingView 与 Python 策略的独立防重绘 / 未来函数体检工具。**  
> **结合 `bars[:k+1]` 逐根截断回放与跨平台导出 CSV 快照比对，客观量化信号消失、历史回填、时间戳偏移、字段改写与因果倒序。**

[English Documentation (README.md)](README.md) · [评测方法论](METHODOLOGY.md) · [免责声明](DISCLAIMER.md) · [官网评测页](https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=subnav_benchmarks) · [主流引擎客观横评](https://chanproof.com/compare/chanlun-engines?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=subnav_compare)

> **合规状态：** `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`。本仓库仅提供纯数学合成 OHLCV 数据上的软件工程验证基准，不构成任何投资建议或实盘许可。

---

## 10 秒快速开始

需要 Python `3.10+`，**核心功能零第三方运行依赖**：

```bash
pip install chanlun-bench
chanlun-bench run --demo --output artifacts/demo_report
```

不安装直接从源码运行：

```bash
git clone https://github.com/ChanProof/chanlun-bench.git && cd chanlun-bench
PYTHONPATH=src python -B -m chanlun_bench run --demo --output artifacts/demo_report
```

---

## 真实运行效果（`chanlun-bench run --demo`）

<p align="center">
  <img src="docs/assets/demo-terminal.png" alt="chanlun-bench run --demo 真实终端输出：strict_causal_fractal 0.00% vs naive_global_swing 55.86%" width="100%" />
</p>

在内置 40 组确定性合成考卷（`datasets/canon_edge_cases_v1.json`）上的实测结果：

| 适配器 | 状态 | 通过数 | 发射信号数 | 事后重绘率 | 信号消失率 | 时间戳偏移率 | 前缀/全量差异 | 未来索引泄漏 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`strict_causal_fractal`** | 内置已执行 | **`40/40`** | `197` | **`0.00%`** | **`0.00%`** | **`0.00%`** | **`0.00%`** | **`0`** |
| **`naive_global_swing`** | 内置已执行 | `10/40` | `111` | `55.86%` | `41.44%` | `32.43%` | `66.89%` | `0` |
| `czsc`（`waditu/czsc`） | 可选适配器 | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |
| `chan.py`（`Vespa314/chan.py`） | 可选适配器 | `N/A` | `N/A` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A (run locally)` | `N/A` |

确定性哈希摘要（`--demo` 演示盐值）：
- `dataset_sha256`: `714d89e0eb42b50baef20227494aa7bd8d320db78e17b724a9752f4a32f997ff`
- `scorecard_sha256`: `a632ce142a61bb693eeb823167c76de507c30f854ef7d3df50dd6a3b8c00634b`
- `commitment_sha256`: `02ed9343953ee12cbfee0dcc5578bff4333f298d224d95578989e3542159974d`

---

## 跨平台 CSV 防重绘 / 未来函数体检（`chanlun-bench audit-csv`）

自 `v0.2.0` 起，`chanlun-bench` 内置零第三方依赖的 CSV 快照差分体检模块，用于对比“早先导出快照”与“后续导出快照”在截止窗口内的一致性。支持：
- **通达信（TDX）**：自动兼容 `utf-8-sig` / `utf-8` / `gb18030` / `gbk` 编码与 `日期` + `时间` 双列合并；
- **TradingView**：自动识别 `Date/Time`、`Type`、`Signal`、`Price USD`、`Trade #` 等表头；
- **Python 策略**：支持 `signal_id` 追踪跨时间戳偏移及 `confirm_ts` / `birth_ts` 因果顺序校验。

```bash
# 运行内置 3 组纯合成教学样本（通达信、TradingView、Python）
chanlun-bench audit-csv --demo --output artifacts/csv_audit_demo

# 体检你自己导出的前后两份 CSV（CI 场景可加 --strict-exit）
chanlun-bench audit-csv \
  --early path/to/early_snapshot.csv \
  --late path/to/late_snapshot.csv \
  --platform auto \
  --output artifacts/csv_audit \
  --strict-exit
```

可选参数：`--cutoff <ts>`、`--price-tol <float>`、`--ts-col`、`--kind-col`、`--price-col`、`--id-col`、`--confirm-ts-col`、`--salt-hex <64-hex>`。

`chanlun-bench audit-csv --demo` 实测输出（纯合成教学 CSV）：

| 样本名称 | 平台 | 状态 | 窗口内早/晚 | 未变 | 消失 | 回填 | 偏移 | 改写 | 因果倒序 | 窗外新增 | 综合重绘率 |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `tdx_zig_repaint_demo` | `tdx` | `REPAINT_DETECTED` | `4/4` | `3` | `1` | `1` | `0` | `0` | `0` | `1` | `40.00%` |
| `tradingview_pine_lookahead_demo` | `tradingview` | `REPAINT_DETECTED` | `4/5` | `3` | `0` | `1` | `0` | `1` | `0` | `1` | `40.00%` |
| `python_causal_clean_demo` | `python` | `PASS` | `4/4` | `4` | `0` | `0` | `0` | `0` | `0` | `2` | `0.00%` |

确定性哈希摘要（`--demo` 演示盐值）：
- `scorecard_sha256`: `4fd4120cea790b2ab44ee03de623a33df75029d0ee6593aea25175377bd9e97d`
- `commitment_sha256`: `7578f857d3f8263e0f15b45ecda73080e7b4814e55f21b10650b23a9042d3ed7`

Python API 调用示例见 [`examples/csv_audit_quickstart.py`](examples/csv_audit_quickstart.py)。

> **不想装 Python？零安装离线网页版：** 直接用浏览器双击打开 [`docs/web/csv-inspector.html`](docs/web/csv-inspector.html)，或访问 [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check)，即可拖拽体检本地 CSV（100% 离线计算、零外部 CDN、零字节上传，支持 UTF-8 / GBK / GB18030 及中英双语切换）。

### 五大平台双快照导出与 `sub[:K+1]` 因果体检接入套件（`T1` vs `T2`）

不知道如何把自己平台上的指标导出成 `T1 / T2` 双快照做防重绘体检？[`examples/integrations/`](examples/integrations/) 提供了 **5 个 100% Python 标准库零依赖可运行脚本**（常规与 `python -O` 模式均一键跑通）：

- **双语完整实操教程：** [中文五平台导出与防未来函数指南](docs/tutorials/02_五平台导出CSV与防未来函数实战指南_ZH.md) · [English 5-Platform Guide](docs/tutorials/01_Five_Platform_Anti_Repaint_Guide_EN.md)
- **1. 通达信（GBK 导出转换 + `ZIG` 漂移 vs L1 因果分型）：** [`examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py`](examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py)
- **2. TradingView（Pine v5 导出模板 + `lookahead_on` 排查）：** [`examples/integrations/02_tradingview_pine_exporter_and_audit.py`](examples/integrations/02_tradingview_pine_exporter_and_audit.py) + [`docs/tutorials/tradingview_non_repainting_exporter.pine`](docs/tutorials/tradingview_non_repainting_exporter.pine)
- **3. Backtrader（免装 C 依赖 `self.lines` 逐根回放包装器）：** [`examples/integrations/03_backtrader_indicator_causal_wrapper.py`](examples/integrations/03_backtrader_indicator_causal_wrapper.py)
- **4. Freqtrade（`populate_indicators` 整表未来函数一行截断体检）：** [`examples/integrations/04_freqtrade_populate_indicators_auditor.py`](examples/integrations/04_freqtrade_populate_indicators_auditor.py)
- **5. Pandas 向量化研究（`center=True` / 前向关联 / 分型抢跑三合一检测）：** [`examples/integrations/05_pandas_vector_research_leak_auditor.py`](examples/integrations/05_pandas_vector_research_leak_auditor.py)

---

## 原理：为什么逐根截断能揪出隐蔽未来函数

很多缠论程序在历史全量图上画得非常漂亮，但随着新 K 线一根根到来，早期已经发出的分型、笔、线段或买卖点会被悄悄改写、漂移甚至抹掉。

<p align="center">
  <img src="docs/assets/causal-replay-flow.png" alt="逐根截断 bars[:k+1] 检测未来函数与重绘的工作流程" width="100%" />
</p>

`chanlun-bench` 以独立、MIT 开源的**“裁判机（Referee）”**角色，聚焦三个正交工程维度：

1. **逐根因果不可重绘（`bars[:k+1]` 回放与 `birth_k` 锁定）**：量化事后重绘率、信号消失率、时间戳偏移率与前缀/全量偏差。
2. **108 课原著几何边界一致性**：内置 40 组确定性合成 OHLCV 边界考卷（`CLB-001`–`CLB-040`），覆盖 8 大核心几何场景。
3. **密码学事前承诺可验证性**：输出规范化 JSON 评分卡、SHA-256 摘要及兼容 [`chanproof-verify`](https://github.com/ChanProof/chanproof-verify) 的 `CHANPROOF_BLIND_COMMIT_V1` 盲提交清单。

---

## 评测你自己的引擎（25 行示例 + 第三方可选适配器）

### 1. 用 25 行 Python 接入你自己的缠论解析器

完整可运行示例见 [`examples/custom_adapter_quickstart.py`](examples/custom_adapter_quickstart.py)：

```bash
PYTHONPATH=src python -B examples/custom_adapter_quickstart.py
```

### 2. 本地复现评测 `czsc` / `chan.py`

> **零虚构第三方成绩。** 我们由衷尊重 [`waditu/czsc`](https://github.com/waditu/czsc) 与 [`Vespa314/chan.py`](https://github.com/Vespa314/chan.py) 对缠论开源社区的贡献。本仓库绝不预置未经你本人复现的第三方得分，你可以随时在本地环境自行实跑：

```bash
# 查看已注册适配器与本地可用状态
chanlun-bench list-adapters

# 本地评测 waditu/czsc
pip install "chanlun-bench[czsc]"
chanlun-bench run --adapter czsc --output artifacts/czsc_report

# 本地评测 Vespa314/chan.py
pip install git+https://github.com/Vespa314/chan.py.git
chanlun-bench run --adapter chanpy --output artifacts/chanpy_report
```

---

## 联动 `chanproof-verify` 做离线密码学核验

每次运行都会生成 `leaderboard.md`、`scorecard.json` 与 `blind_commit_manifest.json`（`SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))`）：

```bash
pip install chanproof-verify
chanproof-verify blind-reveal artifacts/demo_report/blind_commit_manifest.json --allow-demo-keys
```

也可以前往官网阅读完整中英双语评测规范与客观对比：[`chanproof.com/benchmarks`](https://chanproof.com/benchmarks?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=verify_hub) · [`chanproof.com/compare/chanlun-engines`](https://chanproof.com/compare/chanlun-engines?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=verify_compare)。

---

## 40 组确定性合成边界用例

| 分类 | 编号 | 对应《108 课》公开边界 |
| :--- | :--- | :--- |
| `kline_inclusion` | `CLB-001`–`CLB-005` | 第 62、65 课包含关系方向、连续合并与方向切换 |
| `fractal_boundary` | `CLB-006`–`CLB-010` | 第 62、65、67 课顶底分型、共用 K 线与 V 形反转 |
| `stroke_bar_count` | `CLB-011`–`CLB-015` | 第 65、67、77 课老笔 5K 边界、新笔规则与破坏失效 |
| `gap_jump` | `CLB-016`–`CLB-020` | 第 62、65、67 课突破缺口、衰竭缺口与岛型反转 |
| `feature_sequence` | `CLB-021`–`CLB-025` | 第 67、71、79 课特征序列无缺口/有缺口及嵌套合并 |
| `segment_destruction` | `CLB-026`–`CLB-030` | 第 67、71、79 课直接破坏、假破坏恢复与缺口确认 |
| `pivot_extension_expansion` | `CLB-031`–`CLB-035` | 第 17、18、20、21 课中枢形成、延伸、扩展与三买边界 |
| `divergence_setup` | `CLB-036`–`CLB-040` | 第 15、24、25、27、29 课趋势背驰、盘整背驰与加速陷阱 |

---

## 运行测试与开源许可

```bash
PYTHONPATH=src python -B -m pytest -q
```

MIT License，详见 [LICENSE](LICENSE) 与 [DISCLAIMER.md](DISCLAIMER.md)。欢迎通过 [适配器提交模板](https://github.com/ChanProof/chanlun-bench/issues/new?template=submit_adapter.yml) 贡献新的缠论引擎适配器。

---

<p align="center">
  <b>ChanProof 开源研究实验室</b> ·
  <a href="https://chanproof.com/?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=footer_home">官网</a> ·
  <a href="https://github.com/ChanProof/awesome-chanlun">awesome-chanlun</a> ·
  <a href="https://github.com/ChanProof/chanproof-verify">chanproof-verify</a> ·
  <a href="https://chanproof.com/academy?utm_source=github&utm_medium=readme_zh&utm_campaign=chanlun_bench&utm_content=footer_academy">免费 108 课学院</a> ·
  <a href="https://www.youtube.com/@chanproof-chanlun-lianghua">YouTube</a> ·
  <a href="https://x.com/Vincent14877">X</a> ·
  <a href="https://discord.gg/HkUTArYXQy">Discord</a>
</p>
