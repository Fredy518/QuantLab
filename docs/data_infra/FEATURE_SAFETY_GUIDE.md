# data_infra 特征安全规范说明

> 目标：确保所有进入模型的特征在时间上「可实现」、避免未来信息泄露，并为后续机器学习和回测提供可审计的元信息。

---

## ✳️ 基本原则

- **不使用未来信息**：任何在决策时刻之后才可观测的数据，一律不能进入特征。
- **时间戳可追溯**：每个特征都能说明「原始事件时间」与「可用时间」。
- **预处理不可穿越时间边界**：标准化/去极值等都必须只用「过去」拟合，对「未来」仅做 transform。
- **结构化元信息**：用 `FeatureMeta` / `FetcherMeta` 显式记录特征安全相关字段，支持自动审计。

---

## 1️⃣ 时间戳与可用时刻

每个特征都必须明确：

- `raw_timestamp_field`：原始数据时间含义  
  - 行情类：`trade_date`  
  - 财报类：`announce_date` / `report_date`  
  - 公告类：`announce_date`
- `available_lag_in_trading_days`：从事件发生到市场「可用」的交易日滞后  
  - 日行情：通常为 `0`（当日收盘后即可使用）  
  - 财报/公告：通常为 `+1`（次一交易日可用）

在构造 `t 日` 特征时：

- 只能使用 `raw_timestamp + lag <= t` 的记录；
- 不允许使用任何 `> t` 的记录（包括插值、平滑等间接方式）。

---

## 2️⃣ 禁止直接或间接使用未来价格/收益

以下信息只能用于标签 `y`，**绝不能**作为特征：

- `t+1` 及以后的价格/成交量：收盘价、高低价、成交额、换手等；
- 任何包含未来区间的衍生量：  
  - 未来 N 日收益、最大回撤、波动率、收益分位点等；
  - 中心对称窗口（如 `t±k`）计算出来的平滑/滤波指标。

允许的技术指标范式：

- 仅使用「纯过去窗口」：如 `rolling(window=20, closed='left')`；
- 严禁使用 `center=True` 或等价的「前后对称窗口」。

---

## 3️⃣ 财报 / 公告类特征的可用性规则

财报类：

- 以 **披露日 `announce_date`** 为时间轴，不以报告期末 `report_date` 为准；
- 对于任意交易日 `t`：  
  - 只能看到「最新一份 `announce_date + lag <= t` 的财报」；  
  - 禁止用「未来披露的财报」回填过去时间点。

公告类（股东变动、回购、停复牌等）：

- 用公告日 `announce_date`，根据业务设定 `lag`（通常为 0 或 1）；
- 不提前使用生效日 / 登记日才出现的信息。

---

## 4️⃣ 指数 / 成分股 / 行业相关特征

指数/板块聚合特征：

- 使用 **历史成分和权重** 构造特征；  
  - 禁止用「当前成分/当前权重」回溯计算历史指标（会产生 survivorship bias）。

示例：

- ✅ 在 2020-01-15 使用当日的 HS300 成分和权重构造「指数估值、动量、波动」；  
- ❌ 在 2020-01-15 使用 2025 年的 HS300 成分回溯构造 2020 年的指数指标。

如果暂时只具备「当前成分」：

- 文档中必须标注：存在存活偏差，仅用于探索 / 不进生产模型；
- 建议在 `FeatureMeta` 中添加 `has_survivorship_bias=True`。

---

## 5️⃣ 预处理 / 标准化的时间一致性

任何会用到「全样本统计量」的预处理步骤，都必须遵守：

- `fit` 只在训练区间或「过去数据」上执行；
- `transform` 可以应用到验证 / 测试区间。

典型例子：

- 均值方差标准化（z-score）；
- 分位数裁剪 / 去极值；
- 分位数分箱、bucket 标签；
- PCA 等降维方法。

横截面同日标准化是安全的：

- 在同一个交易日 `t`，对所有指数 / 股票做横截面 z-score / 排序，属于同一时点信息，不产生未来泄露。

---

## 6️⃣ 缺失值与插值策略

时间方向规则：

- ✅ 允许 **向前填充**（forward-fill）：在新信息出现前沿用旧值；
- ❌ 禁止向后填充（backward-fill）：会把未来信息泄露到过去。

类型区分：

- 财报/公告型：只 forward-fill，不做前后插值；
- 行情型：尽量使用原始数据或滚动统计，少用高阶插值。

---

## 7️⃣ 存活偏差与样本宇宙

- 股票/指数成分应来自各期的真实成分列表；
- 禁止用「当前仍在交易的股票」作为过去的样本宇宙；
- 对退市股票：保留其历史特征与标签，在策略层按交易约束处理，而不是在数据层悄然剔除。

在 `FeatureMeta` 中建议增加：

- `universe`：如 `"AShare_All"`, `"CSI300"`, `"CSI500"`；
- `has_survivorship_bias: bool`：标记是否存在存活偏差风险。

---

## 8️⃣ FeatureMeta / FetcherMeta 数据结构示意

为支持自动审计与文档化，建议在 `data_infra` 中引入两层元信息：

### 8.1 FeatureMeta

用于描述「单个特征列」的元信息，可按字段定义：

```python
from dataclasses import dataclass
from typing import Literal, Optional, Sequence


@dataclass
class FeatureMeta:
    # 基本信息
    name: str                         # 特征名（用于列名/文档）
    description: str                  # 中文描述
    group: str                        # 分组：valuation / flow / sentiment / macro / ...

    # 时间相关
    raw_timestamp_field: str          # 原始时间字段，如 "trade_date" / "announce_date"
    available_lag_in_trading_days: int  # 信息从事件到可用的交易日滞后

    # 安全相关
    uses_future_price_or_label: bool  # 是否使用未来价格/标签（应为 False）
    has_survivorship_bias: bool       # 是否存在存活偏差风险

    # 预处理相关（可选）
    default_imputation: Optional[str] = None   # 缺失值处理策略，如 "ffill" / "zero"
    default_winsorize: Optional[str] = None    # 去极值方案，如 "3sigma_rolling_252d"
    tags: Sequence[str] = ()                   # 其他标签，如 ["index_level", "daily"]
```

### 8.2 FetcherMeta

用于描述「整个 fetcher 输出的数据集」的元信息：

```python
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class FetcherMeta:
    # 与 BaseFetcher 保持一致
    name: str                 # 数据集名称，需与 BaseFetcher.name 对齐
    frequency: str            # "daily" / "weekly" / "monthly"
    output_subdir: str        # 输出子目录

    # 数据源信息
    source_tables: List[str]  # 使用到的数据库表列表
    description: str          # 数据集整体说明

    # 特征级元信息
    features: Dict[str, FeatureMeta] = field(default_factory=dict)
```

在具体 fetcher 中可以这样绑定：

```python
from data_infra.fetchers.base import BaseFetcher
from .meta import FeatureMeta, FetcherMeta


class ValuationFetcher(BaseFetcher):
    name = "valuation"
    frequency = "daily"
    output_subdir = "daily"

    meta = FetcherMeta(
        name=name,
        frequency=frequency,
        output_subdir=output_subdir,
        source_tables=["tushare.index_valuation"],
        description="宽基指数估值指标（PE/PB/ROE、分位数等）",
        features={
            "HS300_PE": FeatureMeta(
                name="HS300_PE",
                description="沪深300市盈率（TTM，整体法）",
                group="valuation",
                raw_timestamp_field="trade_date",
                available_lag_in_trading_days=0,
                uses_future_price_or_label=False,
                has_survivorship_bias=False,
                default_imputation="ffill",
                default_winsorize="3sigma_rolling_252d",
                tags=("index_level", "Ashare", "daily"),
            ),
            # ... 其他特征
        },
    )
```

---

## 9️⃣ 在 data_infra 中如何工程化执行 Checklist

建议的落地路径：

- 在 `data_infra/fetchers/meta.py` 定义 `FeatureMeta` / `FetcherMeta`；
- 在各个 fetcher 中增加 `meta` 属性，至少填充：  
  - `source_tables`  
  - 关键特征的 `FeatureMeta`（可逐步覆盖）；
- 编写一个审计脚本（示例：`docs/audits/fetcher_audit_report.md` 中的规则可复用）：  
  - 自动遍历所有 `FetcherMeta`；  
  - 检查 `uses_future_price_or_label` 是否为 False；  
  - 检查是否缺失 `raw_timestamp_field` / `available_lag_in_trading_days`；  
  - 输出一份「特征安全检查报告」到 `docs/audits/`。

随着 fetcher / 特征数量增加，这套元信息与规范可以作为所有新指标的「准入门槛」，从数据层面尽量把未来函数和存活偏差挡在门外。

