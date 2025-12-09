# QuantLab 源码解析

> 📖 本文档详细解析 QuantLab 量化实验室的核心源码结构、数据获取模块、指标计算逻辑和数据基础设施。

---

## 目录

- [项目架构概览](#项目架构概览)
- [核心模块解析](#核心模块解析)
  - [数据基础设施 (data_infra/)](#数据基础设施-data_infra)
  - [策略实验室 (strategy_lab_hky/)](#策略实验室-strategy_lab_hky)
- [Fetcher 完整列表](#fetcher-完整列表)
- [指标计算详解](#指标计算详解)
- [数据流与依赖关系](#数据流与依赖关系)
- [扩展与维护](#扩展与维护)

---

## 项目架构概览

```text
QuantLab/
├── data_infra/              # 🔹 数据基础设施包（v2.5.0, 58个Fetcher）
│   ├── __init__.py          #    包入口，导出所有公共 API
│   ├── connection.py        #    数据库连接池管理
│   ├── registry.py          #    统一数据访问层（DataRegistry）
│   ├── pipeline.py          #    数据管道编排
│   ├── database_reader.py   #    数据库读取工具
│   ├── cleaners/            #    数据清洗工具
│   │   ├── transforms.py    #    转换函数 (zscore, winsorize 等)
│   │   ├── validators.py    #    数据验证器
│   │   └── alignment.py     #    日期对齐工具
│   ├── fetchers/            #    模块化数据获取器（29个文件）
│   └── tests/               #    单元测试
├── data/                    # 📁 输出目录
│   ├── daily/               #    日度层指标
│   ├── weekly/              #    周度层指标
│   └── monthly/             #    月度层指标
├── standardized/            # 📁 标准化指标输出
├── strategy_lab_hky/        # 🎯 策略实验室（择时策略开发）
├── scripts/                 # 🔧 工具脚本
├── validation_results/      # 📊 验证结果
└── archive/                 # 📁 历史归档文件
```

### 核心设计理念

1. **分层架构**：月度层（战略仓位） + 周度层（战术节奏） + 日度层（高频信号）
2. **指标驱动**：58个 Fetcher，覆盖估值/资金/技术/情绪/宏观五大维度
3. **数据质量优先**：内置验证、去极值、标准化处理
4. **可扩展性**：模块化设计，易于添加新指标和策略

---

## 核心模块解析

### 数据基础设施 (data_infra/)

`data_infra/` 是重构后的统一数据基础设施包，提供完整的数据获取、清洗、验证和访问能力。

#### 1. 连接管理 (connection.py)

```python
class ConnectionManager:
    """
    单例模式的数据库连接池管理器
    
    特性:
    - psycopg2 ThreadedConnectionPool（支持并行模式）
    - 默认 minconn=1, maxconn=10
    - 线程安全、自动重连
    
    使用:
    >>> from data_infra import get_connection_manager
    >>> cm = get_connection_manager()
    >>> with cm.get_connection() as conn:
    ...     cursor = conn.cursor()
    ...     cursor.execute("SELECT 1")
    """
```

#### 2. 数据清洗 (cleaners/)

**transforms.py** - 15+ 变换函数：

| 函数 | 说明 |
|------|------|
| `zscore(series)` | Z-Score 标准化 |
| `rolling_zscore(series, window)` | 滚动 Z-Score |
| `rolling_percentile(series, window)` | 滚动历史分位数 |
| `rolling_sum(series, window)` | 滚动求和 |
| `winsorize(series, lower, upper)` | 去极值（分位数截断） |
| `quantile_bins(series, quantiles)` | 分位数分箱 |
| `minmax_scale(series)` | Min-Max 归一化 |
| `ffill_align(series)` | 前向填充对齐 |
| `rolling_rank(series, window)` | 滚动排名 |
| `diff_pct(series, periods)` | 百分比变化 |
| `log_return(series)` | 对数收益率 |
| `ema(series, span)` | 指数移动平均 |

**validators.py** - 数据验证：

```python
class DataValidator:
    """
    数据验证器
    
    支持:
    - 必需列检查
    - 值域范围检查
    - 缺失率检查
    - 无穷值检查
    - YAML Schema 加载
    """

def validate_dataframe(df, required_cols, max_missing_ratio=0.1):
    """快捷验证函数"""
```

**alignment.py** - 多频率对齐：

```python
def align_to_trading_days(df, trading_days, method='ffill'):
    """对齐到交易日历"""

def resample_to_frequency(df, freq, agg_method='last'):
    """重采样到指定频率"""

def merge_multi_frequency(dataframes, target_index):
    """多频率数据合并"""
```

#### 3. 模块化 Fetcher (fetchers/)

```python
class BaseFetcher(ABC):
    """
    Fetcher 抽象基类
    
    属性:
    - name: str           # Fetcher 名称
    - frequency: str      # 数据频率 (daily/weekly/monthly)
    - output_subdir: str  # 输出子目录
    
    生命周期:
    1. __init__(): 初始化配置
    2. fetch(): 从数据库获取原始数据
    3. clean(): 数据清洗和变换
    4. save(): 保存到文件
    5. run(): 完整流程
    """

class FetcherRegistry:
    """
    Fetcher 注册表（单例）
    
    方法:
    - get(name): 获取 Fetcher 实例
    - list_all(): 列出所有已注册 Fetcher
    - run_all(): 批量执行所有 Fetcher
    """
```

#### 4. 数据注册表 (registry.py)

```python
class DataRegistry:
    """
    统一数据访问层
    
    特性:
    - 自动扫描 data/ 目录
    - LRU 缓存
    - 元数据管理
    - 日期范围过滤
    
    使用:
    >>> from data_infra import DataRegistry
    >>> registry = DataRegistry(data_dir="data")
    >>> df = registry.get("valuation", start_date="2020-01-01")
    >>> indicator = registry.get_indicator("HS300_PE_Percentile_10Y")
    """
```

#### 5. 数据管道 (pipeline.py)

```python
@dataclass
class PipelineConfig:
    """
    管道配置
    
    参数:
    - output_dir: 输出目录
    - start_date: 数据起始日期
    - end_date: 数据结束日期
    - parallel: 是否并行执行
    - max_workers: 最大并行数
    - validate: 是否验证数据
    - continue_on_error: 错误时是否继续
    """

def run_pipeline(start_date, end_date, output_dir, parallel=True):
    """运行完整数据流水线"""
```

---

### 策略实验室 (strategy_lab_hky/)

基于 hikyuu 设计理念的策略测试平台，详见 `strategy_lab_hky/README.md`。

核心组件：

- **EV (Environment)**：月度层市场环境判定
- **CN (Condition)**：周度层系统有效条件
- **SG (Signal)**：买卖信号产生
- **ST (Stoploss)**：止损出场
- **MM (MoneyManager)**：仓位管理

---

## Fetcher 完整列表

`data_infra/fetchers/` 共包含 **58 个 Fetcher 类**，分布在 29 个模块文件中：

### 估值类 (valuation.py, index_fundamental.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `ValuationFetcher` | `monthly/valuation.csv` | 月度 | PE/PB/ERP 估值指标 |
| `IndexFundamentalFetcher` | `monthly/index_fundamental.csv` | 月度 | 指数加权 PE/PB |
| `IndexROEFetcher` | `monthly/index_roe.csv` | 月度 | 指数加权 ROE |
| `IndexPEGFetcher` | `monthly/index_peg.csv` | 月度 | 指数加权 PEG |

### 融资融券类 (margin.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `MarginFetcher` | `monthly/margin.csv` | 月度 | 融资余额/市值占比 |
| `MarginTurnoverFetcher` | `daily/margin_turnover_ratio.csv` | 日度 | 两融交易占比 |
| `MarginDetailFetcher` | `daily/margin_detail.csv` | 日度 | 融资/融券余额比 |

### 市场宽度类 (breadth.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `MarketBreadthFetcher` | `daily/market_breadth.csv` | 日度 | MA占比/涨跌停 |
| `NewHighLowFetcher` | `daily/new_high_new_low_diff.csv` | 日度 | 52周新高新低 |

### 资金流向类 (flow.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `MoneyFlowFetcher` | `daily/money_flow.csv` | 日度 | 主力资金流向（含大单/特大单） |

### 期货类 (futures.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `FuturesBasisFetcher` | `daily/futures_basis.csv` | 日度 | 股指期货基差 |
| `MemberPositionFetcher` | `daily/member_position.csv` | 日度 | 会员持仓净多空 |
| `FuturesTop20PositionFetcher` | `daily/futures_top20_position.csv` | 日度 | 前20席位净多空 |
| `FuturesBasisAccelerationFetcher` | `daily/futures_basis_acceleration.csv` | 日度 | 基差加速度特征 |
| `FuturesPositionAdvancedFetcher` | `daily/futures_position_advanced.csv` | 日度 | 席位集中度/主力散户分层/拐点检测 |

### 期权类 (options.py, option_iv.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `PCRFetcher` | `daily/pcr.csv` | 日度 | 期权认沽购比 |
| `OptionIVFetcher` | `daily/option_iv.csv` | 日度 | 隐含波动率 (BS反推) |
| `IVTermStructureFetcher` | `daily/iv_term_structure.csv` | 日度 | IV期限结构 |

### 指数技术类 (index.py, index_factor_pro.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `IndexBollSignalsFetcher` | `daily/index_boll_signals.csv` | 日度 | 布林带突破 |
| `IndexMA120DistanceFetcher` | `daily/index_ma120_distance.csv` | 日度 | MA120偏离度 |
| `IndexFactorProFetcher` | `daily/index_factor_pro.csv` | 日度 | 指数因子专业版 |
| `IndexTrendFeaturesFetcher` | `daily/index_trend_features.csv` | 日度 | 趋势特征 |
| `IndexMomentumFeaturesFetcher` | `daily/index_momentum_features.csv` | 日度 | 动量特征 |
| `IndexVolatilityFeaturesFetcher` | `daily/index_volatility_features.csv` | 日度 | 波动率特征 |
| `IndexSentimentFeaturesFetcher` | `daily/index_sentiment_features.csv` | 日度 | 情绪特征 |
| `IndexDivergenceFeaturesFetcher` | `daily/index_divergence_features.csv` | 日度 | 背离特征 |
| `IndexAccelerationFeaturesFetcher` | `daily/index_acceleration_features.csv` | 日度 | 加速度特征 |

### 波动率类 (volatility.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `IndexVolatilityFetcher` | `daily/index_volatility.csv` | 日度 | 指数实现波动率 |
| `VolatilityAccelerationFetcher` | `daily/volatility_acceleration.csv` | 日度 | 波动率加速度 |

### 风格指数类 (style.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `StyleIndexReturnFetcher` | `daily/style_index_return.csv` | 日度 | 风格指数收益 |
| `StyleMomentumFetcher` | `daily/style_momentum.csv` | 日度 | 风格动量 |
| `StyleAccelerationFetcher` | `daily/style_acceleration.csv` | 日度 | 风格加速度 |

### 行业指数类 (industry.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `IndustryReturnFetcher` | `daily/industry_return.csv` | 日度 | 申万一级行业收益 |
| `IndustryBreadthFetcher` | `daily/industry_breadth.csv` | 日度 | 行业宽度 |
| `MarketIndustryFlowFetcher` | `daily/market_industry_flow.csv` | 日度 | 行业资金流向 |

### ETF资金流类 (etf.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `ETFFlowFetcher` | `daily/etf_flow.csv` | 日度 | ETF份额变化 |
| `ETFFlowMomentumFetcher` | `daily/etf_flow_momentum.csv` | 日度 | ETF资金流动量 |

### 分析师预期类 (analyst.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `AnalystRevisionFetcher` | `daily/analyst_revision.csv` | 日度 | 盈利预期修正 |
| `ConsensusEPSFetcher` | `daily/consensus_eps.csv` | 日度 | 一致预期EPS |
| `RatingMomentumFetcher` | `daily/rating_momentum.csv` | 日度 | 评级动量 |

### 市场截面聚合类 (market_cross_section.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `MarketReturnDistributionFetcher` | `daily/market_return_distribution.csv` | 日度 | 收益率分布 |
| `MarketValuationDistributionFetcher` | `daily/market_valuation_distribution.csv` | 日度 | 估值分布 |
| `MarketTurnoverDistributionFetcher` | `daily/market_turnover_distribution.csv` | 日度 | 换手率分布 |
| `MarketMomentumDistributionFetcher` | `daily/market_momentum_distribution.csv` | 日度 | 动量分布 |
| `MarketSizeDispersionFetcher` | `daily/market_size_dispersion.csv` | 日度 | 市值离散度 |
| `MarketVolatilityDistributionFetcher` | `daily/market_volatility_distribution.csv` | 日度 | 波动率分布 |

### 市场技术类 (market_technical.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `MarketTechnicalFetcher` | `daily/market_technical.csv` | 日度 | 动量/波动/成交活跃度/价量背离 |

### 涨跌停特征类 (limit_features.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `LimitUpDownFeaturesFetcher` | `daily/limit_up_down_features.csv` | 日度 | 涨跌停行为特征 |
| `LimitIndustryDistributionFetcher` | `daily/limit_industry_distribution.csv` | 日度 | 涨跌停行业分布 |

### 宏观利率类 (macro_rate.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `MacroBondRateFetcher` | `daily/macro_bond_rate.csv` | 日度 | 中美国债收益率、期限利差 |
| `MacroRatePercentileFetcher` | `daily/macro_rate_percentile.csv` | 日度 | 利率历史分位数 |

### 风险偏好代理类 (risk_appetite.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `ConvertibleBondRiskAppetiteFetcher` | `daily/cb_risk_appetite.csv` | 日度 | 可转债风险偏好 |
| `STStockRiskAppetiteFetcher` | `daily/st_risk_appetite.csv` | 日度 | ST股票风险偏好 |
| `BSERiskAppetiteFetcher` | `daily/bse_risk_appetite.csv` | 日度 | 北交所风险偏好 |
| `MicroCapRiskAppetiteFetcher` | `daily/microcap_risk_appetite.csv` | 日度 | 微盘股风险偏好 |
| `RiskAppetiteCompositeFetcher` | `daily/risk_appetite_composite.csv` | 日度 | 风险偏好综合指数 |

### 龙虎榜类 (dragon_tiger.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `DragonTigerFetcher` | `daily/dragon_tiger.csv` | 日度 | 龙虎榜汇总特征 |
| `DragonTigerInstFetcher` | `daily/dragon_tiger_inst.csv` | 日度 | 龙虎榜机构明细 |

### 大宗交易类 (blocktrade.py)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `BlockTradeFetcher` | `daily/blocktrade.csv` | 日度 | 大宗交易折溢价 |

### 周频版本 (稀疏事件数据)

| Fetcher | 输出文件 | 频率 | 描述 |
|---------|----------|------|------|
| `AnalystRevisionWeeklyFetcher` | `weekly/analyst_revision_weekly.csv` | 周度 | 分析师预期（周频） |
| `DragonTigerWeeklyFetcher` | `weekly/dragon_tiger_weekly.csv` | 周度 | 龙虎榜汇总（周频） |
| `DragonTigerInstWeeklyFetcher` | `weekly/dragon_tiger_inst_weekly.csv` | 周度 | 龙虎榜机构（周频） |
| `BlockTradeWeeklyFetcher` | `weekly/blocktrade_weekly.csv` | 周度 | 大宗交易（周频） |
| `RepurchaseWeeklyFetcher` | `weekly/repurchase_weekly.csv` | 周度 | 股票回购（周频） |
| `HolderTradeWeeklyFetcher` | `weekly/holdertrade_weekly.csv` | 周度 | 股东增减持（周频） |

---

## 指标计算详解

### 一、月度层指标（战略仓位）

月度层指标用于决定**这一个月整体是轻仓、正常还是重仓**。

#### 1.1 估值与风险溢价 (valuation.csv)

**数据来源**：

- `tushare.index_dailybasic`: PE_TTM, PB
- `akshare.macro_bond_rate`: 10年国债收益率

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{INDEX}_PE` | 原始值 | 滚动市盈率 |
| `{INDEX}_PB` | 原始值 | 市净率 |
| `{INDEX}_PE_Percentile_10Y` | `rolling(2520).rank(pct=True)` | 10年历史分位数 |
| `{INDEX}_PE_Percentile_12M` | `rolling(252).rank(pct=True)` | 12月历史分位数 |
| `China_10Y_Yield` | 前向填充 | 10年国债收益率 |
| `{INDEX}_ERP` | `1/PE - Yield` | 股权风险溢价 |

**ERP 计算公式**：

$$ERP = \frac{1}{PE_{TTM}} - Y_{10Y}$$

**使用场景**：

- ERP > 3%：高仓区间（权益相对债券有吸引力）
- ERP < 1%：低仓区间（股市被抬得很贵）

#### 1.2 融资余额与杠杆水平 (margin.csv)

**数据来源**：

- `tushare.stock_margin`: 融资余额 (rzye，单位：元)
- `tushare.stock_dailybasic`: 总市值/流通市值 (单位：万元)

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `total_margin_balance` | `SUM(rzye)` | 全市场融资余额 |
| `Margin_TotalMV_Ratio` | `balance / (total_mv * 10000)` | 融资/总市值 |
| `Margin_CircMV_Ratio` | `balance / (circ_mv * 10000)` | 融资/流通市值 |
| `Margin_CircMV_Ratio_ZScore` | 滚动 Z-Score | 标准化得分 |

**使用场景**：

- Z-Score > 2：杠杆过热，减仓信号
- Z-Score < -1：杠杆去化充分，可考虑加仓

### 二、日度层指标（高频信号）

#### 2.1 市场宽度 (market_breadth.csv)

**数据来源**：

- `tushare.stock_factor_pro`: close_hfq, ma_hfq_60, ma_hfq_90
- `tushare.stock_limitlist`: 涨跌停

**生成列**：


| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Above_MA60_Ratio` | SQL 聚合 | MA60 上方占比 |
| `Above_MA90_Ratio` | SQL 聚合 | MA90 上方占比 |
| `limit_up_count` | `SUM(limit='U')` | 涨停家数 |
| `limit_down_count` | `SUM(limit='D')` | 跌停家数 |
| `limit_up_down_ratio` | `up / (down + 1)` | 涨跌停比 |

**使用场景**：

- MA60占比 < 25%：偏恐慌
- 涨跌停比 > 8：极度亢奋
- 涨跌停比 < 0.3：极度恐慌

#### 2.2 主力资金流向 (money_flow.csv)

**数据来源**：

- `tushare.stock_moneyflow`: net_mf_amount（元）
- `tushare.stock_dailybasic`: circ_mv（万元）

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `total_net_mf_amount` | `SUM(net_mf_amount)` | 全市场主力净流入 |
| `Net_MF_ZScore` | 滚动 Z-Score | 标准化得分 |
| `Net_LG_*` | 大单净流入 | 大单资金流向 |
| `Net_ELG_*` | 特大单净流入 | 特大单资金流向 |

#### 2.3 股指期货基差 (futures_basis.csv)

**期货-指数映射**：

- IF → 沪深300 (000300.SH)
- IC → 中证500 (000905.SH)
- IM → 中证1000 (000852.SH)

**基差计算**（按持仓量加权）：

```python
# 单合约基差
basis = close_idx - close_fut  # 正值=贴水

# 加权平均
weighted_basis = (basis * oi).sum() / oi.sum()
```

**使用场景**：

- 贴水明显放大：避险/套保盘浓重 → 谨慎
- 贴水收敛/转升水：风险偏好回暖 → 偏进攻

#### 2.4 期货持仓深化特征 (futures_position_advanced.csv)

**生成列**：

| 列名 | 含义 |
|------|------|
| `席位集中度_HHI` | 持仓集中度指数 |
| `主力净多_ZScore` | 主力净多头标准化 |
| `散户净多_ZScore` | 散户净多头标准化 |
| `净多拐点信号` | 拐点检测信号 |

#### 2.5 波动率指标 (index_volatility.csv)

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Index}_波动率_20日` | `std(returns) * sqrt(252) * 100` | 20日年化波动率(%) |
| `{Index}_波动率_60日` | 同上 | 60日年化波动率(%) |
| `{Index}_波动率_252日` | 同上 | 252日年化波动率(%) |
| `{Index}_波动率_20日_分位数` | `rolling(252).rank(pct=True)` | 波动率历史分位数 |

**使用场景**：

- 波动率分位数 > 0.9：高波动环境，注意风控
- 波动率分位数 < 0.2：低波蓄势，可能酝酿突破

#### 2.6 风格指数收益 (style_index_return.csv)

**覆盖指数**（13个风格指数）：

| 指数代码 | 名称 | 风格类型 |
|----------|------|----------|
| 000016.SH | 上证50 | 大盘蓝筹 |
| 000300.SH | 沪深300 | 大盘综合 |
| 000905.SH | 中证500 | 中盘成长 |
| 000852.SH | 中证1000 | 小盘成长 |
| 000922.CSI | 中证红利 | 红利策略 |
| H30269.CSI | 红利低波 | 红利+低波 |
| 000919.CSI | 300价值 | 价值风格 |
| 000918.CSI | 300成长 | 成长风格 |

#### 2.7 行业指数收益 (industry_return.csv)

**数据来源**：`tushare.index_swdaily` (申万一级行业)

**覆盖行业**：31个申万一级行业指数

#### 2.8 宏观利率 (macro_bond_rate.csv)

**数据来源**：`akshare.macro_bond_rate`

**生成列**：

| 列名 | 含义 |
|------|------|
| `CN_10Y` | 中国10年国债收益率 |
| `US_10Y` | 美国10年国债收益率 |
| `CN_US_Spread` | 中美利差 |
| `CN_Term_Spread` | 中国期限利差 (10Y-2Y) |

#### 2.9 龙虎榜特征 (dragon_tiger.csv)

**数据来源**：

- `tushare.stock_toplist`: 龙虎榜数据
- `tushare.stock_topinst`: 龙虎榜机构明细

**生成列**：

| 列名 | 含义 |
|------|------|
| `上榜股票数` | 当日龙虎榜股票数量 |
| `机构净买入` | 机构席位净买入金额 |
| `游资净买入` | 游资席位净买入金额 |
| `机构买入占比` | 机构买入占总成交比例 |

#### 2.10 大宗交易 (blocktrade.csv)

**数据来源**：`tushare.stock_blocktrade`

**生成列**：

| 列名 | 含义 |
|------|------|
| `大宗交易笔数` | 当日大宗交易笔数 |
| `平均折价率` | 大宗交易平均折价率 |
| `溢价交易占比` | 溢价成交占比 |

---

## 数据流与依赖关系

### 数据表依赖

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                        PostgreSQL (alphadb)                              │
├─────────────────────────────────────────────────────────────────────────┤
│  【估值层】                                                               │
│  tushare.index_dailybasic  ──→  valuation.csv (PE/PB)                   │
│  akshare.macro_bond_rate   ──→  valuation.csv (Yield/ERP)               │
│                                                                          │
│  【两融层】                                                               │
│  tushare.stock_margin      ──→  margin.csv, margin_turnover.csv         │
│  tushare.stock_margindetail ──→ margin_detail.csv                       │
│                                                                          │
│  【市场宽度层】                                                           │
│  tushare.stock_factor_pro  ──→  market_breadth.csv, new_high.csv        │
│  tushare.stock_limitlist   ──→  market_breadth.csv, limit_features.csv  │
│  tushare.stock_moneyflow   ──→  money_flow.csv                          │
│                                                                          │
│  【期权期货层】                                                           │
│  tushare.option_basic      ──→  pcr.csv, option_iv.csv                  │
│  tushare.option_daily      ──→  pcr.csv, option_iv.csv, iv_term.csv     │
│  tushare.future_daily      ──→  futures_basis.csv                       │
│  tushare.future_holding    ──→  member_position.csv, top20_position.csv │
│                                                                          │
│  【指数技术层】                                                           │
│  tushare.index_factor_pro  ──→  boll_signals, ma120, volatility, style  │
│                                                                          │
│  【行业层】                                                               │
│  tushare.index_swdaily     ──→  industry_return, industry_breadth       │
│                                                                          │
│  【ETF资金流层】                                                          │
│  tushare.fund_share        ──→  etf_flow, etf_flow_momentum             │
│                                                                          │
│  【分析师预期层】                                                         │
│  tushare.stock_report_rc   ──→  analyst_revision, consensus_eps, rating │
│                                                                          │
│  【龙虎榜/大宗交易层】                                                    │
│  tushare.stock_toplist     ──→  dragon_tiger.csv                        │
│  tushare.stock_topinst     ──→  dragon_tiger_inst.csv                   │
│  tushare.stock_blocktrade  ──→  blocktrade.csv                          │
│                                                                          │
│  【宏观利率层】                                                           │
│  akshare.macro_bond_rate   ──→  macro_bond_rate.csv                     │
└─────────────────────────────────────────────────────────────────────────┘
```

### 数据单位一致性

| 数据表 | 字段 | 单位 | 说明 |
|--------|------|------|------|
| `stock_margin` | `rzye`, `rzmre`, `rzche` | 元 | 融资余额、买入额、卖出额 |
| `stock_dailybasic` | `total_mv`, `circ_mv` | 万元 | 总市值、流通市值 |
| `stock_daily` | `amount` | 千元 | 成交额 |
| `stock_moneyflow` | `net_mf_amount` | 元 | 主力净流入 |

---

## 扩展与维护

### 添加新 Fetcher

1. 在 `data_infra/fetchers/` 中创建新文件：

```python
# data_infra/fetchers/new_indicator.py
from .base import BaseFetcher, FetcherRegistry

@FetcherRegistry.register
class NewIndicatorFetcher(BaseFetcher):
    name = "new_indicator"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        query = """SELECT ... FROM ..."""
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        df = super().clean(df)
        # 自定义清洗逻辑
        return df
```

2. 在 `data_infra/fetchers/__init__.py` 中导入：

```python
from .new_indicator import NewIndicatorFetcher
```

### 运行测试

```bash
cd QuantLab
python -m pytest data_infra/tests/ -v
```

### 性能优化建议

1. **大数据集使用 SQL 聚合**：避免在 Python 中处理全量数据
2. **分批查询**：期权等数据量大的表分批获取
3. **向量化操作**：使用 pandas/numpy 向量化替代循环
4. **连接池复用**：使用 `data_infra.connection` 管理连接

---

## 参考文档

- `data_infra/README.md`：数据基础设施使用指南
- `data_infra/DB_EXPLORATION_SUMMARY.md`：数据库表结构详解
- `strategy_lab_hky/README.md`：策略实验室使用指南
- `strategy_lab_hky/SOURCE_CODE_GUIDE.md`：策略源码详解

---

*文档版本: v2.5 | 更新日期: 2025-12-09 | Fetchers: 58个 | 指标维度: 12个*
