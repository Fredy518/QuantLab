# data_infra 数据基础设施

> QuantLab 统一数据获取、清洗、验证和访问模块

## 📁 目录结构

```
data_infra/
├── __init__.py         # 包入口，导出所有公共 API
├── connection.py       # 数据库连接池管理
├── registry.py         # DataRegistry 统一数据访问层
├── pipeline.py         # 数据流水线编排
├── cleaners/           # 数据清洗工具
│   ├── transforms.py   # 转换函数 (zscore, winsorize 等)
│   ├── validators.py   # 数据验证器
│   └── alignment.py    # 日期对齐工具
├── fetchers/           # 模块化数据获取器
│   ├── base.py         # BaseFetcher 抽象基类
│   ├── valuation.py    # 估值指标
│   ├── margin.py       # 融资融券指标
│   ├── breadth.py      # 市场宽度指标
│   ├── flow.py         # 资金流向指标
│   ├── futures.py      # 期货指标
│   ├── options.py      # 期权指标 (PCR)
│   └── index.py        # 指数相关指标
└── tests/              # 单元测试
```

## 🚀 快速开始

### 1. 运行完整数据流水线

```python
from data_infra import run_pipeline

# 获取所有指标数据
results = run_pipeline(
    start_date="2020-01-01",
    end_date="2024-01-01",
    output_dir="data",
    parallel=True,  # 并行执行
)

# 查看结果
for r in results:
    status = "✓" if r.success else "✗"
    print(f"{status} {r.name}: {r.rows} rows")
```

### 2. 获取单个数据集

```python
from data_infra import DataRegistry

registry = DataRegistry(data_dir="data")

# 获取 valuation 数据
df = registry.get("valuation")

# 带过滤条件
df = registry.get(
    "valuation",
    start_date="2023-01-01",
    end_date="2024-01-01",
    columns=["HS300_PE", "HS300_PB"],
)
```

### 3. 获取单个指标

```python
# 直接按指标名获取
indicator = registry.get_indicator("HS300_PE_Percentile_10Y")

# 带时间过滤
indicator = registry.get_indicator(
    "HS300_PE_Percentile_10Y",
    start_date="2023-01-01",
)
```

### 4. 使用数据转换工具

```python
from data_infra.cleaners import (
    zscore,
    winsorize,
    rolling_percentile,
    quantile_bins,
)

# Z-Score 标准化
df["PE_zscore"] = zscore(df["PE"])

# 滚动去极值
df["PE_winsorized"] = winsorize(df["PE"], window=252, n_std=3)

# 滚动百分位
df["PE_percentile"] = rolling_percentile(df["PE"], window=252)

# 分位数分箱
df["PE_bucket"] = quantile_bins(df["PE"], quantiles=[0.25, 0.5, 0.75])
```

### 5. 验证数据

```python
from data_infra.cleaners import validate_dataframe

result = validate_dataframe(
    df,
    required_cols=["PE", "PB"],
    max_missing_ratio=0.1,
)

if not result.passed:
    print("验证失败:")
    for err in result.errors:
        print(f"  - {err}")
```

## 📊 已注册的数据获取器

| 名称 | 描述 | 频率 | 输出目录 |
|------|------|------|----------|
| `valuation` | PE/PB 分位数、ERP | daily | monthly |
| `margin` | 融资余额占比 | daily | monthly |
| `margin_turnover_ratio` | 两融交易占比 | daily | weekly |
| `market_breadth` | MA 占比、涨跌停比 | daily | weekly |
| `new_high_new_low_diff` | 52 周新高新低 | daily | weekly |
| `money_flow` | 主力净流入 | daily | weekly |
| `futures_basis` | 股指期货基差 | daily | weekly |
| `member_position` | 会员持仓 | daily | weekly |
| `pcr` | 看跌/看涨比 | daily | weekly |
| `index_boll_signals` | 布林带突破 | daily | weekly |
| `index_ma120_distance` | MA120 偏离度 | daily | weekly |

## 🔧 高级用法

### 自定义数据加载器

```python
from data_infra import DataRegistry

registry = DataRegistry(data_dir="data")

# 注册自定义加载器
def load_my_data():
    import pandas as pd
    return pd.read_csv("my_custom_data.csv", index_col=0, parse_dates=True)

registry.register_loader("my_data", load_my_data)

# 使用
df = registry.get("my_data")
```

### 自定义 Fetcher

```python
from data_infra.fetchers import BaseFetcher, FetcherRegistry
import pandas as pd

@FetcherRegistry.register
class MyCustomFetcher(BaseFetcher):
    name = "my_custom_indicator"
    frequency = "daily"
    output_subdir = "weekly"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        # 实现你的数据获取逻辑
        query = f"""
        SELECT trade_date, value
        FROM my_table
        WHERE trade_date BETWEEN '{start_date}' AND '{end_date}'
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        # 可选：自定义清洗逻辑
        df = super().clean(df)
        df["value_zscore"] = (df["value"] - df["value"].mean()) / df["value"].std()
        return df
```

### 流水线配置

```python
from data_infra import DataPipeline, PipelineConfig
from pathlib import Path

config = PipelineConfig(
    start_date="2020-01-01",
    end_date="2024-01-01",
    output_dir=Path("output"),
    save_format="parquet",  # 或 "csv"
    parallel=True,
    max_workers=4,
    validate=True,
    continue_on_error=True,
)

pipeline = DataPipeline(config)

# 只运行特定 fetcher
results = pipeline.run(["valuation", "margin"])
```

### 日期对齐

```python
from data_infra.cleaners import (
    align_to_trading_days,
    resample_to_frequency,
    merge_multi_frequency,
)

# 将月度数据对齐到交易日
trading_days = pd.bdate_range("2023-01-01", "2023-12-31")
aligned = align_to_trading_days(monthly_df, trading_days, method="ffill")

# 将日度数据重采样到周度
weekly = resample_to_frequency(daily_df, "W", agg_method="last")

# 合并多频率数据
merged = merge_multi_frequency(
    [daily_df, weekly_df, monthly_df],
    target_index=trading_days,
)
```

## 🧪 运行测试

```bash
cd QuantLab
python -m pytest data_infra/tests/ -v
```

## 📝 迁移指南

从旧的 `data_fetcher.py` 迁移到新的 `data_infra`：

### 之前

```python
from data_fetcher import DataFetcher

fetcher = DataFetcher()
fetcher.fetch_valuation()
fetcher.fetch_margin()
# ...
```

### 之后

```python
from data_infra import run_pipeline

# 运行所有
results = run_pipeline()

# 或运行特定指标
results = run_pipeline(names=["valuation", "margin"])
```

### 数据访问

```python
# 之前
import pandas as pd
df = pd.read_csv("data/monthly/valuation.csv", index_col=0, parse_dates=True)

# 之后
from data_infra import DataRegistry
registry = DataRegistry("data")
df = registry.get("valuation")
```

## 🔗 依赖关系

- `pandas >= 1.5.0`
- `numpy >= 1.20.0`
- `psycopg2-binary` (数据库连接)
- `PyYAML` (schema 验证)

## 📄 License

Internal use only.
