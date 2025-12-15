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
│   ├── analyst.py      # 分析师盈利预测指标
│   ├── breadth.py      # 市场宽度指标
│   ├── etf.py          # ETF资金流指标
│   ├── flow.py         # 资金流向指标（含大单/特大单）
│   ├── futures.py      # 期货指标（含持仓深化特征）
│   ├── index.py        # 指数相关指标
│   ├── index_factor_pro.py # 指数因子（含加速度特征）
│   ├── index_fundamental.py # 指数层面基本面指标
│   ├── industry.py     # 申万行业指数指标
│   ├── margin.py       # 融资融券指标
│   ├── market_technical.py # 横截面技术特征
│   ├── option_iv.py    # 期权隐含波动率
│   ├── options.py      # 期权指标 (PCR)
│   ├── style.py        # 风格指数指标（含加速度）
│   ├── valuation.py    # 估值指标
│   └── volatility.py   # 波动率指标（含加速度）
└── tests/              # 单元测试
```

## 📚 相关文档

- [FEATURE_SAFETY_GUIDE.md](./FEATURE_SAFETY_GUIDE.md) - 特征安全规范与元信息设计

## 🚀 快速开始

### 1. 运行完整数据流水线

```python
from data_infra import run_pipeline

# 获取所有指标数据
results = run_pipeline(
    start_date="2020-01-01",
    end_date="2024-01-01",
    output_dir="data/feature_store",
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

registry = DataRegistry(data_dir="data/feature_store")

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

# 获取风格指数
hs300_grow = registry.get_indicator("HS300_成长收益")
div_index = registry.get_indicator("中证红利收益")

# 获取行业指数
bank_return = registry.get_indicator("银行行业收益")
tech_return = registry.get_indicator("计算机行业收益")

# 获取波动率指标
hs300_vol_20d = registry.get_indicator("HS300_波动率_20日")
hs300_vol_60d = registry.get_indicator("HS300_波动率_60日")
```

### 4. 使用数据转换工具

```python
from data_infra.cleaners import (
    zscore,
    winsorize,
    rolling_percentile,
    quantile_bins,
    rolling_zscore,
    rolling_sum,
    align_to_trading_days,
)

# Z-Score 标准化
df["PE_zscore"] = zscore(df["PE"])

# 滚动去极值
df["PE_winsorized"] = winsorize(df["PE"], window=252, n_std=3)

# 滚动百分位
df["PE_percentile"] = rolling_percentile(df["PE"], window=252)

# 滚动 Z-Score（用于波动率指标）
df["PE_rolling_zscore"] = rolling_zscore(df["PE"], window=252)

# 滚动求和（用于累计指标）
df["signal_sum_20d"] = rolling_sum(df["signal"], window=20)

# 分位数分箱
df["PE_bucket"] = quantile_bins(df["PE"], quantiles=[0.25, 0.5, 0.75])

# 日期对齐
trading_days = pd.bdate_range("2023-01-01", "2023-12-31")
aligned_df = align_to_trading_days(monthly_df, trading_days, method="ffill")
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

### 6. 分析指标

```python
from data_infra.registry import DataRegistry

registry = DataRegistry(data_dir="data/feature_store")

# 计算风格轮动信号
style_data = registry.get("style")
hs300_val = style_data["HS300_价值收益"]
hs300_gro = style_data["HS300_成长收益"]
style_rotation = (hs300_val - hs300_gro).rolling(20).mean()

# 计算行业集中度
industry_data = registry.get("industry_return")
industry_concentration = (industry_data.std(axis=1) / industry_data.mean(axis=1)).rolling(20).mean()

# 计算波动率风险溢价
vol_data = registry.get("volatility")
hs300_vol = vol_data["HS300_波动率_20日"]
erp_data = registry.get("valuation")["HS300_ERP"]
vol_risk_premium = hs300_vol - (1 / hs300_vol)  # VRP 近似计算
```

## 📊 已注册的数据获取器

| 名称 | 描述 | 频率 | 输出目录 |
|------|------|------|----------|
| `valuation` | PE/PB 分位数、ERP | daily | monthly |
| `index_fundamental` | 指数层面 PE/PB/ROE/PEG | daily | monthly |
| `margin` | 融资余额占比 | daily | monthly |
| `margin_turnover_ratio` | 两融交易占比 | daily | daily |
| `market_breadth` | MA 占比、涨跌停比 | daily | daily |
| `new_high_new_low_diff` | 52 周新高新低 | daily | daily |
| `money_flow` | 主力净流入（含大单/特大单） | daily | daily |
| `futures_basis` | 股指期货基差 | daily | daily |
| `futures_basis_acceleration` | 基差加速度特征 | daily | daily |
| `futures_position_advanced` | 期货持仓深化特征 | daily | daily |
| `member_position` | 会员持仓 | daily | daily |
| `futures_top20_position` | 前20席位持仓 | daily | daily |
| `pcr` | 看跌/看涨比 | daily | daily |
| `index_boll_signals` | 布林带突破 | daily | daily |
| `index_ma120_distance` | MA120 偏离度 | daily | daily |
| `index_volatility` | 指数实现波动率 | daily | daily |
| `volatility_acceleration` | 波动率加速度特征 | daily | daily |
| `style_index_return` | 风格指数收益 | daily | daily |
| `style_momentum` | 风格动量 | daily | daily |
| `style_acceleration` | 风格加速度特征 | daily | daily |
| `industry_return` | 申万一级行业指数收益 | daily | daily |
| `industry_breadth` | 行业宽度 | daily | daily |
| `etf_flow` | ETF资金流向 | daily | daily |
| `etf_flow_momentum` | ETF资金流动量 | daily | daily |
| `analyst_revision` | 分析师盈利预测修正 | daily | daily |
| `consensus_eps` | 一致预期EPS | daily | daily |
| `rating_momentum` | 评级动量 | daily | daily |
| `option_iv` | 期权隐含波动率 | daily | daily |
| `iv_term_structure` | IV期限结构 | daily | daily |
| `market_technical` | 横截面技术特征 | daily | daily |
| `index_acceleration_features` | 指数加速度特征 | daily | daily |
| `macro_bond_rate` | 中美国债收益率、期限利差 | daily | daily |
| `macro_rate_percentile` | 利率历史分位数 | daily | daily |
| `dragon_tiger` | 龙虎榜汇总特征 | daily | daily |
| `dragon_tiger_inst` | 龙虎榜机构明细 | daily | daily |
| `blocktrade` | 大宗交易折溢价 | daily | daily |
| `global_index` | 国际指数日行情 | daily | daily |
| `global_index_momentum` | 国际指数动量特征 | daily | daily |
| `global_risk_sentiment` | 全球风险情绪指标 | daily | daily |
| `overnight_return` | 隔夜收益（美股/亚太） | daily | daily |
| `rsrs` | RSRS择时指标 | daily | daily |
| `rsrs_signal` | RSRS交易信号 | daily | daily |
| `analyst_revision_weekly` | 分析师预期（周频） | weekly | weekly |
| `dragon_tiger_weekly` | 龙虎榜汇总（周频） | weekly | weekly |
| `dragon_tiger_inst_weekly` | 龙虎榜机构（周频） | weekly | weekly |
| `blocktrade_weekly` | 大宗交易（周频） | weekly | weekly |
| `repurchase_weekly` | 股票回购（周频） | weekly | weekly |
| `holdertrade_weekly` | 股东增减持（周频） | weekly | weekly |

**总计: 64个Fetcher**

## ✨ 新增功能 (v2.2.0)

### 波动率与风险指标

```python
from data_infra import DataRegistry

registry = DataRegistry(data_dir="data/feature_store")

# 获取指数实现波动率
vol_data = registry.get("volatility")
hs300_vol_20d = vol_data["HS300_波动率_20日"]
hs300_vol_60d = vol_data["HS300_波动率_60日"]
hs300_vol_252d = vol_data["HS300_波动率_252日"]

# 计算波动风险溢价 (VRP)
erp_data = registry.get("valuation")["HS300_ERP"]
vrp = hs300_vol_20d - (1 / hs300_vol_20d)  # 近似计算
```

### 风格指数分析

```python
# 获取风格指数收益
style_data = registry.get("style")

# 规模指数
large_cap = style_data["HS300_收益"]      # 大盘
small_cap = style_data["ZZ1000_收益"]     # 小盘

# 价值vs成长
value_index = style_data["HS300_价值收益"]
growth_index = style_data["HS300_成长收益"]
value_premium = value_index - growth_index

# 红利与低波
div_index = style_data["中证红利收益"]
low_vol = style_data["红利低波100收益"]
```

### 行业指数分析

```python
# 获取申万一级行业指数
industry_data = registry.get("industry_return")

# 核心行业
banking = industry_data["银行"]
tech = industry_data["计算机"]
medicine = industry_data["医药生物"]

# 计算行业轮动信号
industry_momentum = industry_data.pct_change(20).rank(axis=1, pct=True)
tech_momentum = industry_momentum["计算机"]
```

### 分析师预期分析

```python
# 获取分析师盈利预测修正
analyst_data = registry.get("analyst_expectation")

# EPS 上调/下调比率
eps_upgrade_ratio = analyst_data["EPS_上调下调_比率"]

# 评级变化
rating_upgrades = analyst_data["评级_上调_家数"]
rating_downgrades = analyst_data["评级_下调_家数"]
```

### ETF资金流分析

```python
# 获取ETF资金流
etf_data = registry.get("etf_flow")

# 宽基ETF资金流
hs300_etf_flow = etf_data["ETF_HS300_资金流"]
zz500_etf_flow = etf_data["ETF_ZZ500_资金流"]

# 行业ETF资金流
bank_etf_flow = etf_data["ETF_BANK_资金流"]
tech_etf_flow = etf_data["ETF_TECH_资金流"]
```

## 🔧 高级用法

### 自定义数据加载器

```python
from data_infra import DataRegistry

registry = DataRegistry(data_dir="data/feature_store")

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

# 或运行特定指标（新增更多选项）
results = run_pipeline(names=[
    "valuation", "margin", "volatility", "style",
    "industry_return", "etf_flow", "analyst_expectation"
])
```

### 数据访问

```python
# 之前
import pandas as pd
df = pd.read_csv("data/feature_store/monthly/valuation.csv", index_col=0, parse_dates=True)

# 之后
from data_infra import DataRegistry
registry = DataRegistry("data")
df = registry.get("valuation")

# 新增：直接获取特定指标
pe_indicator = registry.get_indicator("HS300_PE_Percentile_10Y")
vol_indicator = registry.get_indicator("HS300_波动率_20日")
style_return = registry.get_indicator("HS300_成长收益")
```

### 新增功能迁移

```python
# 波动率分析（新增）
from data_infra import DataRegistry
registry = DataRegistry("data")
vol_data = registry.get("volatility")

# 风格指数（新增）
style_data = registry.get("style")

# 行业分析（新增）
industry_data = registry.get("industry_return")

# ETF资金流（新增）
etf_data = registry.get("etf_flow")
```

## 🔗 依赖关系

- `pandas >= 1.5.0`
- `numpy >= 1.20.0`
- `psycopg2-binary` (数据库连接)
- `PyYAML` (schema 验证)

## 📋 更新日志

### v2.6.0 (最新)

- ✅ **新增国际指数**: `GlobalIndexFetcher`, `GlobalIndexMomentumFetcher`, `GlobalRiskSentimentFetcher`, `OvernightReturnFetcher` - 外围市场风险偏好
- ✅ **新增RSRS择时**: `RSRSFetcher`, `RSRSSignalFetcher` - 阻力支撑相对强度指标
- ✅ **覆盖18个国际指数**: 美股(SPX/DJI/IXIC)、港股(HSI/HKTECH)、亚太(N225/KS11/TWII)、欧洲(FTSE/DAX)等
- ✅ **Fetcher总数**: 64个（日频+周频）

### v2.5.0

- ✅ **新增龙虎榜分析**: `DragonTigerFetcher`, `DragonTigerInstFetcher` - 上榜股票、机构/游资净买入
- ✅ **新增大宗交易**: `BlockTradeFetcher` - 折溢价分布、机构动向
- ✅ **新增周频版本**: `AnalystRevisionWeeklyFetcher`, `DragonTigerWeeklyFetcher`, `BlockTradeWeeklyFetcher`, `RepurchaseWeeklyFetcher`, `HolderTradeWeeklyFetcher`
- ✅ **优化ST识别**: 使用 `tushare.stock_st` 表精确识别ST股票
- ✅ **修复日期范围**: 移除过于严格的日期限制，数据量大幅增加

### v2.2.0

- ✅ **新增期货持仓深化**: `FuturesPositionAdvancedFetcher` - 席位集中度、主力/散户分层、Z-Score趋势、拐点检测
- ✅ **新增横截面技术特征**: `MarketTechnicalFetcher` - 动量、波动、成交活跃度、价量背离
- ✅ **新增加速度特征**: `FuturesBasisAccelerationFetcher`, `VolatilityAccelerationFetcher`, `StyleAccelerationFetcher`, `IndexAccelerationFeaturesFetcher`
- ✅ **增强资金流向**: `MoneyFlowFetcher` 新增大单/特大单字段 (`Net_LG_*`, `Net_ELG_*`)
- ✅ **修复线程安全**: 连接池改用 `ThreadedConnectionPool` 支持并行模式
- ✅ **修复输出目录**: 波动率、期权IV等fetcher的output_subdir统一为daily
- ✅ **优化日志输出**: 使用ASCII兼容符号 `[OK]`/`[FAIL]` 替代Unicode

### v2.1.0

- ✅ **新增波动率指标**: `volatility.py` - 指数实现波动率 (20/60/252日年化)
- ✅ **新增风格指数**: `style.py` - 规模、红利、价值/成长、低波、质量风格指数收益
- ✅ **新增行业指数**: `industry.py` - 申万一级行业指数收益和宽度指标
- ✅ **新增ETF资金流**: `etf.py` - 宽基和行业ETF份额变化和资金流向
- ✅ **新增分析师预期**: `analyst.py` - 盈利预测修正、评级变化、上调/下调家数比
- ✅ **新增指数基本面**: `index_fundamental.py` - 指数层面PE/PB/ROE/PEG（加权计算）
- ✅ **新增期权IV**: `option_iv.py` - 期权隐含波动率计算
- ✅ **增强数据转换**: 新增 `rolling_zscore`、`rolling_sum`、`align_to_trading_days` 等函数
- ✅ **改进数据访问**: 支持按指标名称直接获取，简化数据访问接口

### v2.0.0

- ✅ 初始版本发布
- ✅ 统一数据流水线架构
- ✅ 模块化 Fetcher 设计
- ✅ 数据清洗和验证工具
- ✅ 基础指标获取（估值、融资、宽度、资金流、期货、期权）

## 📄 License

Internal use only.

---

*文档版本: v2.6 | 更新日期: 2025-12-09 | Fetchers: 64个*
