# 五平台导出双快照 CSV 与 `sub[:K+1]` 防未来函数实战指南

[English Guide (01_Five_Platform_Anti_Repaint_Guide_EN.md)](./01_Five_Platform_Anti_Repaint_Guide_EN.md) · [返回 `chanlun-bench` 中文首页](../../README.zh-CN.md) · [零安装网页版 CSV 防重绘体检](https://chanproof.com/benchmarks/csv-check) · [108 课几何结构学习中心](https://chanproof.com/learn)

> **治理与合规声明：** `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`。本文档仅讨论纯软件工程层面的防重绘检测、未来函数排查与《缠中说禅 108 课》L1–L6 几何结构边界，不输出任何买卖点指令，不构成任何投资建议。

---

## 一、 为什么“盘中神准、盘后漂移”必须靠 `T1` vs `T2` 双快照截断来验真？

很多交易员与量化开发者在排查**防重绘**、**未来函数检测**、**通达信不重绘验真**、**TradingView 指标偷看未来排查**或**缠论笔线段重绘测试**时，最常卡在最后一步：“我看懂了逐根截断因果回放的原理，但我平时用的是通达信公式、TradingView Pine Script、Backtrader、Freqtrade 或 Pandas 研究脚本，怎么把我自己平台的指标导出成前后两份 CSV 做零门槛体检？”

`ChanProof` 开源体系之所以坚持**双支柱架构**，正是为了同时堵住“几何定义含糊”与“未来数据偷看”两道漏洞：

1. **支柱一 ·《108 课》L1–L6 原著客观几何边界（[`chanlun-108-canon-notes`](https://github.com/ChanProof/chanlun-108-canon-notes) 与 [`https://chanproof.com/learn`](https://chanproof.com/learn)）**：严格锁定官方六层几何结构——**L1 包含与分型**（按时间顺序逐根合并，顶底分型必须等右侧合并 K 线走完封口才确认）、**L2 成笔**（原著第 62、77 课老笔/严格笔要求顶底分型之间必须存在 `>= 1` 根独立过渡合并 K 线，等价于极值跨度 `>= 5` 根合并柱、双分型加中间独立柱 `3 + 1 + 3 >= 7` 根全成员合并柱；而行业放宽的新笔取消了独立过渡合并柱，允许极值跨度 `4` 根合并柱）、**L3 线段与特征序列**（区分无缺口第一类破坏与有缺口须待反向特征序列分型确认的第二类破坏）、**L4 中枢**（连续三段首尾连通的次级别结构重叠区间 `[ZD = max(低点), ZG = min(高点)]`，`ZD <= ZG`）、**L5 走势类型与同级别分解**、**L6 MACD 客观动能对比**。
2. **支柱二 · `sub[:K]` vs `sub[:K+1]` 逐根截断因果回放与密码学锁证（[`chanlun-bench`](https://github.com/ChanProof/chanlun-bench) 与 [`chanproof-verify`](https://github.com/ChanProof/chanproof-verify)）**：将同一算法在早期截断时刻 `T1 (K=40)` 导出的快照与后续时刻 `T2 (K=80)` 导出的快照放在 `t <= cutoff_ts` 共同历史窗口内逐行比对——凡存在信号凭空消失、历史回填、时间戳漂移、价格/类型篡改或 `confirm_ts < ts` 因果倒序，既可在命令行用 `chanlun-bench audit-csv` 一键揪出，也可直接拖入 [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check)（纯浏览器本地比对，零字节上传服务器）。

---

## 二、 跨平台因果导出第一铁律：极值坐标 vs 因果确认时刻（`birth_k`）

导出任何分型、笔或线段结构事件 CSV 时，必须严格区分**“几何极值落在哪根 K 线”**与**“这处结构在哪根 K 线收盘时才真正可知（`birth_k`）”**：

- 导出事件的 `timestamp`（或 `日期`+`时间`）应记录在**右侧确认柱封口时刻（`birth_k`）**，而把极值锚点索引写入 `signal_id`（例如 `TV-TOP@37` 或 `CAUSAL_TOP@37`）。
- 如果在 `K=41` 右侧柱收盘后，把新确认的分型时间戳倒填回 `K=37`，那么 `T1 (K=40)` 快照中原本不存在的 `K=37` 记录就会在 `T2 (K=80)` 快照中突然“穿越”进 `K <= 40` 的历史窗口，本质上就是事后回写历史账本！

---

## 三、 五平台 100% Python 标准库零依赖接入套件（`examples/integrations/`）

[`examples/integrations/`](../../examples/integrations/) 目录下的 5 个实战脚本**仅依赖 Python 标准库**（无需编译任何 C 扩展），兼容 Python `3.10–3.13`，在常规 `python -B` 与 `python -O` 优化模式下输出逐字一致：

| 平台场景 | 可直接运行脚本 | 精准抓出的高频未来函数 / 重绘陷阱 | 零漂移因果对照写法（`0.00%` 重绘） |
| :--- | :--- | :--- | :--- |
| **1. 通达信（Tongdaxin）** | [`01_tongdaxin_gbk_snapshot_exporter.py`](../../examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py) | `ZIG(3, N)` 转向函数抹除尾部拐点与事后回填中间折点（原生 `GBK` 双列 `日期`+`时间`） | L1 从左到右顺序包含合并 + 右侧合并柱封口确认导出 |
| **2. TradingView（Pine v5）** | [`02_tradingview_pine_exporter_and_audit.py`](../../examples/integrations/02_tradingview_pine_exporter_and_audit.py) + [`tradingview_non_repainting_exporter.pine`](./tradingview_non_repainting_exporter.pine) | `request.security(..., lookahead=barmerge.lookahead_on)` 偷看未收盘大周期高点 | `barstate.isconfirmed` + `high[1]` 配合 `lookahead=barmerge.lookahead_off` |
| **3. Backtrader** | [`03_backtrader_indicator_causal_wrapper.py`](../../examples/integrations/03_backtrader_indicator_causal_wrapper.py) | 阶梯创新高时通过 `self.lines.pivot[-offset] = nan` 擦除历史缓冲槽位 | 仅在确认当根写入当前槽位 `self.lines.pivot[0]` |
| **4. Freqtrade** | [`04_freqtrade_populate_indicators_auditor.py`](../../examples/integrations/04_freqtrade_populate_indicators_auditor.py) | `populate_indicators` 整表计算中的 `.shift(-1)` 与全表 `max()` 归一化 | 右对齐滚动窗口 `highs[i-W:i+1]` + 右柱滞后确认 |
| **5. Pandas 向量化研究** | [`05_pandas_vector_research_leak_auditor.py`](../../examples/integrations/05_pandas_vector_research_leak_auditor.py) | `rolling(center=True)` 居中窗口、前向收益相关性与 `confirm_ts < ts` 分型抢跑 | `center=False` 尾随窗口、滞后自相关与 `confirm_ts >= ts` |

---

## 四、 五平台分步实操命令与真实核验输出

### 1. 通达信（Tongdaxin）GBK 公式导出与 `ZIG` 漂移体检

`chanlun-bench` 原生支持 `GBK` / `GB18030` / `UTF-8` 编码及通达信 `日期` + `时间` 分列格式。若从通达信“数据导出 → 文本文件”得到空格或制表符分隔的 `.txt`，可直接用脚本一键转为标准 CSV 并对比 `T1 (K=40)` 与 `T2 (K=80)`：

```bash
# 将通达信导出的 GBK 原始 TXT 转为标准 CSV（若已是 CSV 可直接审计）
PYTHONPATH=src python -B examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py \
  --convert-raw-tdx tdx_k40.txt --out-csv tdx_t1.csv

# 实跑内置 T1 (K=40) vs T2 (K=80) 通达信 ZIG 漂移 vs L1 因果分型对照体检
PYTHONPATH=src python -B examples/integrations/01_tongdaxin_gbk_snapshot_exporter.py
```

真实运行输出：

```text
=== 01 · Tongdaxin (GBK) T1 (K=40) vs T2 (K=80) Snapshot Audit ===
[REPAINT_DETECTED] tdx_zig_k40_vs_k80 (platform=tdx, cutoff=2026-03-03T05:00:00Z): early=6 late=6 unchanged=5 disappeared=1 backfilled=1 mutated=0 post_cutoff=5 repaint=28.57%
[PASS] tdx_causal_l1_k40_vs_k80 (platform=tdx, cutoff=2026-03-03T05:00:00Z): early=7 late=7 unchanged=7 disappeared=0 backfilled=0 mutated=0 post_cutoff=6 repaint=0.00%
```

### 2. TradingView Pine Script v5 回放导出与 `lookahead_on` 排查

将配套模板 [`docs/tutorials/tradingview_non_repainting_exporter.pine`](./tradingview_non_repainting_exporter.pine) 加载到图表中，在 **K 线回放（Bar Replay）** 模式下分别于 `T1` 截断位置和推进 40 根后的 `T2` 位置点击 `Export chart data...`（或复制 Pine Logs 输出的 CSV 行），随后拖入 [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check) 或本地运行：

```bash
PYTHONPATH=src python -B examples/integrations/02_tradingview_pine_exporter_and_audit.py
```

真实运行输出：

```text
=== 02 · TradingView Pine v5 T1 (K=40) vs T2 (K=80) Snapshot Audit ===
[REPAINT_DETECTED] tv_pine_lookahead_on_k40_vs_k80 (platform=tradingview): unchanged=5/6 mutated=1 backfilled=1 causal_violations=0 post_cutoff=6 repaint=28.57%
[PASS] tv_pine_causal_confirmed_k40_vs_k80 (platform=tradingview): unchanged=5/5 mutated=0 backfilled=0 causal_violations=0 post_cutoff=6 repaint=0.00%
```

### 3. Backtrader 指标轻量协议包装器（免装重型 C 依赖）

无需在 CI 环境编译重型 C 依赖，用 `BacktraderCausalWrapperAdapter` 包装任意 `self.data` / `self.lines` 风格指标，即可执行 `bars[:k+1]` 逐根前缀回放：

```bash
PYTHONPATH=src python -B examples/integrations/03_backtrader_indicator_causal_wrapper.py
```

真实运行输出：

```text
=== 03 · Backtrader Line-Buffer `sub[:K+1]` Replay & CSV Snapshot Audit ===
[REPLAY] bt_retroactive_swing_rewriter: passed=False disappeared=1 repaint=5.26%
[REPLAY] bt_causal_right_bar_fractal:   passed=True disappeared=0 repaint=0.00%
[REPAINT_DETECTED] bt_rewriter_k40_vs_k80: disappeared=1 repaint=20.00%
[PASS] bt_causal_k40_vs_k80: unchanged=9/9 repaint=0.00%
```

### 4. Freqtrade `populate_indicators(dataframe)` 一行函数截断审计

Freqtrade 回测默认把整张历史 K 线表一次性喂给 `populate_indicators`。调用 `audit_freqtrade_populate_indicators(populate_fn, candles, t1_k=40, t2_k=80)` 即可用一行函数完成前后截断差分体检：

```bash
PYTHONPATH=src python -B examples/integrations/04_freqtrade_populate_indicators_auditor.py
```

真实运行输出：

```text
=== 04 · Freqtrade `populate_indicators` T1 (K=40) vs T2 (K=80) Truncation Audit ===
[REPAINT_DETECTED] freqtrade_leaky_shift_and_global_max: unchanged=3/7 disappeared=1 backfilled=0 mutated=3 post_cutoff=6 repaint=57.14%
[PASS] freqtrade_causal_trailing_window: unchanged=6/6 disappeared=0 backfilled=0 mutated=0 post_cutoff=9 repaint=0.00%
```

### 5. 通用 Pandas / 向量化研究 DataFrame 三大未来函数检测

专门针对量化研究脚本中最隐蔽的居中窗口 `center=True`、未来前向收益关联与分型提前确认（`confirm_ts < ts`）执行三合一排查：

```bash
PYTHONPATH=src python -B examples/integrations/05_pandas_vector_research_leak_auditor.py
```

真实运行输出：

```text
=== 05 · Vectorized Research DataFrame Three-Class Future-Leak Audit ===
[REPAINT_DETECTED] vector_center_true_fwd_corr_premature: unchanged=3/5 disappeared=2 mutated=0 causal_order_violations=1 post_cutoff=6 repaint=60.00%
[PASS] vector_causal_trailing_right_bar_lock: unchanged=4/4 disappeared=0 mutated=0 causal_order_violations=0 post_cutoff=5 repaint=0.00%
```

---

## 五、 延伸校验与开源学习闭环

- **在线零上传拖拽体检：** 打开 [`https://chanproof.com/benchmarks/csv-check`](https://chanproof.com/benchmarks/csv-check)（或离线打开仓库内 [`docs/web/csv-inspector.html`](../web/csv-inspector.html)）。
- **《108 课》L1–L6 几何定义核查：** 对照 [`chanlun-108-canon-notes`](https://github.com/ChanProof/chanlun-108-canon-notes) 与 [`https://chanproof.com/learn`](https://chanproof.com/learn) 逐课核对包含方向、老笔 `3+1+3`、线段特征序列缺口与中枢连通区间。
- **事前密码学封签验真：** 使用 [`chanproof-verify`](https://github.com/ChanProof/chanproof-verify) 离线校验 `CHANPROOF_BLIND_COMMIT_V1` SHA-256 评分卡承诺。
