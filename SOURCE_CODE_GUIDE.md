# QuantLab 源码解析

> 📖 本文档详细解析 QuantLab 量化实验室的核心源码结构、数据获取模块、指标计算逻辑和数据基础设施。

---

## 目录

- [项目架构概览](#项目架构概览)
- [核心模块解析](#核心模块解析)
  - [数据获取层 (data_fetcher.py)](#数据获取层-data_fetcherpy)
  - [数据基础设施 (data_infra/)](#数据基础设施-data_infra)
  - [策略实验室 (strategy_lab_hky/)](#策略实验室-strategy_lab_hky)
- [指标计算详解](#指标计算详解)
  - [月度层指标（战略仓位）](#一月度层指标战略仓位)
  - [周度层指标（战术节奏）](#二周度层指标战术节奏)
- [数据流与依赖关系](#数据流与依赖关系)
- [扩展与维护](#扩展与维护)

---

## 项目架构概览

```
QuantLab/
├── data_infra/              # 🔹 数据基础设施包（20个Fetcher）
├── data_infra/              # 🔹 数据基础设施包（v0.1.0）
│   ├── connection.py        #    连接池管理
│   ├── cleaners/            #    数据清洗（transforms, validators, alignment）
│   ├── fetchers/            #    模块化Fetcher（11个独立Fetcher类）
│   ├── registry.py          #    统一数据访问层（DataRegistry）
│   └── pipeline.py          #    数据管道编排
├── data/                    # 📁 输出目录
│   ├── monthly/             #    月度层指标CSV
│   └── weekly/              #    周度层指标CSV
├── strategy_lab_hky/        # 🎯 策略实验室（择时策略开发）
│   ├── components/          #    EV/CN/SG/ST/MM 五大组件
│   ├── strategies/          #    策略模块
│   ├── ml_models/           #    机器学习模型
│   └── validation/          #    验证框架
├── validation_results/      # 📊 验证结果
└── archive/                 # 📁 历史归档文件
```

### 核心设计理念

1. **分层架构**：月度层（战略仓位） + 周度层（战术节奏）
2. **指标驱动**：15+ 核心指标，覆盖估值/资金/技术/情绪四大维度
3. **数据质量优先**：内置验证、去极值、标准化处理
4. **可扩展性**：模块化设计，易于添加新指标和策略

---

## 核心模块解析

### 数据获取层 (data_infra/fetchers/)

`data_infra/fetchers/` 提供模块化的数据获取能力，共 **20 个独立 Fetcher 类**：

#### Fetcher 完整列表

| Fetcher | 输出文件 | 层级 | 描述 |
|---------|----------|------|------|
| **估值类** | | | |
| `ValuationFetcher` | `monthly/valuation.csv` | 月度 | PE/PB/ERP 估值指标 |
| `IndexFundamentalFetcher` | `monthly/index_fundamental.csv` | 月度 | 🆕 指数加权PE/PB/ROE/PEG |
| **融资融券类** | | | |
| `MarginFetcher` | `monthly/margin.csv` | 月度 | 融资余额/市值占比 |
| `MarginTurnoverFetcher` | `weekly/margin_turnover_ratio.csv` | 周度 | 两融交易占比 |
| `MarginDetailFetcher` | `weekly/margin_detail.csv` | 周度 | 🆕 融资/融券余额比、融券余量变化 |
| **市场宽度类** | | | |
| `MarketBreadthFetcher` | `weekly/market_breadth.csv` | 周度 | MA占比/涨跌停 |
| `NewHighLowFetcher` | `weekly/new_high_new_low_diff.csv` | 周度 | 52周新高新低 |
| **资金流向类** | | | |
| `MoneyFlowFetcher` | `weekly/money_flow.csv` | 周度 | 主力资金流向 |
| **期货类** | | | |
| `FuturesBasisFetcher` | `weekly/futures_basis.csv` | 周度 | 股指期货基差 |
| `MemberPositionFetcher` | `weekly/member_position.csv` | 周度 | 会员持仓净多空 |
| `FuturesTop20PositionFetcher` | `weekly/futures_top20_position.csv` | 周度 | 🆕 前20席位净多空 |
| **期权类** | | | |
| `PCRFetcher` | `monthly/pcr_monthly.csv` | 月度 | 期权认沽购比 |
| `OptionIVFetcher` | `weekly/option_iv.csv` | 周度 | 🆕 隐含波动率(BS反推) |
| **指数类** | | | |
| `IndexBollSignalsFetcher` | `weekly/index_boll_signals.csv` | 周度 | 布林带突破 |
| `IndexMA120DistanceFetcher` | `weekly/index_ma120_distance.csv` | 周度 | MA120偏离度 |
| `IndexVolatilityFetcher` | `weekly/index_volatility.csv` | 周度 | 🆕 20/60/252日实现波动率 |
| **风格指数类** | | | |
| `StyleIndexReturnFetcher` | `weekly/style_index_return.csv` | 周度 | 🆕 风格指数收益（红利/价值/成长/低波） |
| `StyleMomentumFetcher` | `weekly/style_momentum.csv` | 周度 | 🆕 风格动量（大小盘/价值成长） |
| **行业指数类** | | | |
| `IndustryReturnFetcher` | `weekly/industry_return.csv` | 周度 | 🆕 申万一级行业收益 |
| `IndustryBreadthFetcher` | `weekly/industry_breadth.csv` | 周度 | 🆕 行业宽度/上涨行业占比 |
| **ETF资金流类** | | | |
| `ETFFlowFetcher` | `weekly/etf_flow.csv` | 周度 | 🆕 宽基/行业ETF份额变化 |
| `ETFFlowMomentumFetcher` | `weekly/etf_flow_momentum.csv` | 周度 | 🆕 ETF资金流动量 |
| **分析师预期类** | | | |
| `AnalystRevisionFetcher` | `weekly/analyst_revision.csv` | 周度 | 🆕 盈利预期修正方向 |
| `ConsensusEPSFetcher` | `weekly/consensus_eps.csv` | 周度 | 🆕 一致预期EPS变化 |
| `RatingMomentumFetcher` | `weekly/rating_momentum.csv` | 周度 | 🆕 评级动量 |

---

### 数据基础设施 (data_infra/)

`data_infra/` 是重构后的统一数据基础设施包，提供：

#### 1. 连接管理 (connection.py)

```python
class ConnectionManager:
    """
    单例模式的数据库连接池管理器
    
    特性:
    - psycopg2 连接池（默认 minconn=1, maxconn=5）
    - 线程安全
    - 自动重连
    
    使用:
    >>> from data_infra import get_connection
    >>> with get_connection() as conn:
    ...     cursor = conn.cursor()
    ...     cursor.execute("SELECT 1")
    """
```

#### 2. 数据清洗 (cleaners/)

**transforms.py** - 15+ 变换函数：
```python
# Z-Score 标准化（滚动窗口）
def rolling_zscore(series, window=252, min_periods=60):
    """
    滚动Z-Score标准化
    
    公式: Z_t = (X_t - μ_t) / σ_t
    其中 μ_t, σ_t 为过去 window 日的均值和标准差
    """

# 去极值（Winsorize）
def winsorize(series, window=252, n_std=3):
    """
    3σ 去极值处理
    
    将超出 [μ - 3σ, μ + 3σ] 的值截断到边界
    """

# 历史分位数
def rolling_percentile(series, window=2520, min_periods=252):
    """
    滚动历史分位数
    
    默认 10 年窗口（252*10 交易日）
    """
```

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
    - Parquet/CSV 格式
    - YAML Schema 加载
    """
```

**alignment.py** - 多频率对齐：
```python
def align_to_trading_days(df, trading_days, method='ffill', limit=None):
    """
    对齐到交易日历
    
    method:
    - 'ffill': 前向填充（默认）
    - 'bfill': 后向填充
    - 'nearest': 最近邻（带 tolerance 限制）
    """

def merge_multi_frequency(target_index, dataframes, on_conflict='keep_first'):
    """
    多频率数据合并
    
    on_conflict:
    - 'keep_first': 保留第一个（默认）
    - 'keep_last': 保留最后一个
    - 'raise': 抛出异常
    - 'warn': 警告并保留第一个
    """
```

#### 3. 模块化 Fetcher (fetchers/)

```python
class BaseFetcher(ABC):
    """
    Fetcher 抽象基类
    
    生命周期:
    1. __init__(): 初始化配置
    2. fetch(): 从数据库获取原始数据
    3. clean(): 数据清洗和变换
    4. save(): 保存到文件
    5. run(): 完整流程（返回 Optional[Path]）
    """

class FetcherRegistry:
    """
    Fetcher 注册表（单例）
    
    自动注册所有 Fetcher 子类
    支持按名称获取和批量执行
    """
```

#### 4. 数据注册表 (registry.py)

```python
class DataRegistry:
    """
    统一数据访问层（单例）
    
    特性:
    - 自动扫描 data/ 目录
    - LRU 缓存（默认 128 条目）
    - 元数据管理
    - 日期范围过滤
    
    使用:
    >>> from data_infra import DataRegistry
    >>> registry = DataRegistry()
    >>> df = registry.get('valuation', start_date='2020-01-01')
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
    - parallel: 是否并行执行
    - max_workers: 最大并行数
    - max_missing_ratio: 最大允许缺失率（默认 0.1）
    - allow_nan: 是否允许 NaN（默认 True）
    - skip_validation_if_no_schema: 无 Schema 时跳过验证
    """

class DataPipeline:
    """
    数据管道编排器
    
    支持:
    - 顺序/并行执行
    - 可选验证
    - 错误收集
    - 详细结果报告
    """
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
$$
ERP = \frac{1}{PE_{TTM}} - Y_{10Y}
$$

其中：
- $PE_{TTM}$：滚动市盈率
- $Y_{10Y}$：10年国债收益率（百分比形式）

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
| `Margin_CircMV_Ratio_Winsorized` | 3σ 去极值 | 去极值后占比 |
| `Margin_CircMV_Ratio_ZScore` | 滚动 Z-Score | 标准化得分 |

**Z-Score 计算**：
$$
Z_t = \frac{R_t - \mu_t}{\sigma_t}
$$

其中 $\mu_t, \sigma_t$ 为过去 252 日的滚动均值和标准差。

**使用场景**：
- Z-Score > 2：杠杆过热，减仓信号
- Z-Score < -1：杠杆去化充分，可考虑加仓

#### 1.3 期权认沽购比 (pcr_monthly.csv)

**数据来源**（仅 ETF 期权）：
- `tushare.option_basic`: 期权基本信息
- `tushare.option_daily`: 期权日行情

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `PCR_Turnover` | `Put_Amount / Call_Amount` | 成交额 PCR |
| `PCR_OI` | `Put_OI / Call_OI` | 持仓量 PCR |
| `PCR_OI_Percentile_1Y` | `rolling(252).rank(pct=True)` | 1年历史分位数 |

**使用场景**：
- 分位数 > 0.9：对冲需求极强，长期偏悲观 → 反向加仓
- 分位数 < 0.1：普遍乐观，自满情绪 → 减仓

---

### 二、周度层指标（战术节奏）

周度层指标用于决定**这周是更积极做多，还是防守、不追/减仓**。

#### 2.1 市场宽度 (market_breadth.csv)

**数据来源**：
- `tushare.stock_factor_pro`: close_hfq, ma_hfq_60, ma_hfq_90
- `tushare.stock_limitlist`: 涨跌停

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Above_MA50_Ratio` | Python 计算 | MA50 上方占比 |
| `Above_MA60_Ratio` | SQL 聚合 | MA60 上方占比 |
| `Above_MA90_Ratio` | SQL 聚合 | MA90 上方占比 |
| `limit_up_count` | `SUM(limit='U')` | 涨停家数 |
| `limit_down_count` | `SUM(limit='D')` | 跌停家数 |
| `limit_up_down_ratio` | `up / (down + 1)` | 涨跌停比 |

**MA50 占比计算**：
```python
# 为每只股票计算 MA50
price_df['ma50'] = price_df.groupby('ts_code')['close_hfq'].transform(
    lambda x: x.rolling(window=50, min_periods=50).mean()
)

# 统计占比
Above_MA50_Ratio = (close > ma50).sum() / total_count
```

**使用场景**：
- MA50占比 < 25%：偏恐慌
- MA50占比 < 12%：地狱级恐慌，反弹概率大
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
| `Net_MF_Rate_Daily` | `amount / (mv * 10000)` | 日度净流入率 |
| `Net_MF_Rate_Weekly` | 周聚合 | 周度净流入率 |

**使用场景**：
- 持续多周净流入高位：趋势强化，偏进攻
- 持续多周净流出：减仓/防御信号

#### 2.3 股指期货基差 (futures_basis.csv)

**数据来源**：
- `tushare.future_daily`: 期货数据
- `tushare.index_factor_pro`: 指数数据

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

#### 2.4 52周新高新低 (new_high_new_low_diff.csv)

**计算逻辑**：
```python
window = 252  # 52周

# 滚动最高/最低（排除当日）
rolling_max_prev = close.rolling(window).max().shift(1)
rolling_min_prev = close.rolling(window).min().shift(1)

# 新高/新低标记
new_high = close > rolling_max_prev
new_low = close < rolling_min_prev

# 聚合
new_high_new_low_diff = new_high.sum() - new_low.sum()
new_high_new_low_ratio = new_high.sum() / (new_low.sum() + 1)
```

**使用场景**：
- 新高/新低比 < 0.1：冰点区域，反弹概率高
- 指数新高但新高家数萎缩：结构性头部，谨慎追高

#### 2.5 其他周度指标

| 指标 | 文件 | 核心逻辑 |
|------|------|----------|
| 布林带突破 | `index_boll_signals.csv` | `close > boll_upper` / `close < boll_lower` |
| MA120偏离度 | `index_ma120_distance.csv` | `(close - ma120) / ma120 * 100` |
| 两融交易占比 | `margin_turnover_ratio.csv` | `(买入+卖出) / 总成交 * 100` |
| 期货会员持仓 | `member_position_*.csv` | 净多头/净变化/多空比 |

---

### 三、新增周度指标（v2.0）

以下指标基于 alphadb 中可用数据新增实现：

#### 3.1 指数波动率 (VolatilityFetcher)

**数据来源**：
- `tushare.index_factor_pro`: close_bfq（指数收盘价）

**覆盖指数**：
- 沪深300, 中证500, 中证1000, 上证50, 创业板指

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Index}_波动率_20日` | `std(returns) * sqrt(252) * 100` | 20日年化波动率(%) |
| `{Index}_波动率_60日` | `std(returns) * sqrt(252) * 100` | 60日年化波动率(%) |
| `{Index}_波动率_252日` | `std(returns) * sqrt(252) * 100` | 252日年化波动率(%) |
| `{Index}_波动率_20日_分位数` | `rolling(252).rank(pct=True)` | 波动率历史分位数 |

**波动率计算**：
```python
# 计算日度收益率
returns = close.pct_change()

# 年化波动率（标准公式）
vol_20d = returns.rolling(20).std() * np.sqrt(252) * 100  # 百分比形式

# 滚动历史分位数
vol_percentile = returns.rolling(252).rank(pct=True)
```

**使用场景**：
- 波动率分位数 > 0.9：高波动环境，注意风控
- 波动率分位数 < 0.2：低波蓄势，可能酝酿突破
- 波动率突然放大：市场转折信号，波动风险溢价(VRP)机会

#### 3.2 风格指数收益 (StyleReturnFetcher)

**数据来源**：
- `tushare.index_factor_pro`: close_bfq

**覆盖指数**（13个风格指数）：

| 指数代码 | 名称 | 风格类型 |
|----------|------|----------|
| 000016.SH | 上证50 | 大盘蓝筹 |
| 000300.SH | 沪深300 | 大盘综合 |
| 000905.SH | 中证500 | 中盘成长 |
| 000852.SH | 中证1000 | 小盘成长 |
| 000922.CSI | 中证红利 | 红利策略 |
| H30269.CSI | 红利低波 | 红利+低波 |
| 930955.CSI | 红利低波100 | 红利低波组合 |
| 399324.SZ | 深证红利 | 深市红利 |
| 000919.CSI | 300价值 | 价值风格 |
| 000918.CSI | 300成长 | 成长风格 |
| 399006.SZ | 创业板指 | 成长风格 |
| 931151.CSI | 中证质量 | 质量因子 |
| 931052.CSI | 中证1000低波 | 低波动策略 |

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Name}_收益` | `pct_change()` | 日度收益率 |
| `{Name}_收益_5日` | `pct_change(5)` | 周度收益率 |
| `{Name}_收益_20日` | `pct_change(20)` | 月度收益率 |

#### 3.3 风格动量 (StyleMomentumFetcher)

**数据来源**：依赖 StyleIndexReturnFetcher 输出

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Code}_MOM_20D` | `rolling(20).sum()` | 20日累计收益 |
| `BigSmall_MOM_Spread` | `000016_MOM_20D - 000852_MOM_20D` | 大小盘动量差 |
| `ValueGrowth_MOM_Spread` | `000922_MOM_20D - 399006_MOM_20D` | 价值成长动量差 |
| `Strongest_Style` | `argmax(all_MOM_20D)` | 当前最强风格 |

**使用场景**：
- `BigSmall_MOM_Spread > 0`：大盘强势，偏防御
- `BigSmall_MOM_Spread < 0`：小盘强势，偏进攻
- 风格切换时（最强风格变化）：调整持仓风格暴露

#### 3.4 行业指数收益 (IndustryReturnFetcher)

**数据来源**：
- `tushare.index_swdaily`: 申万一级行业日度数据

**覆盖行业**：31个申万一级行业指数

**核心行业示例**：
- 银行、房地产、医药生物、食品饮料
- 计算机、电子、通信、电气设备
- 化工、钢铁、有色金属、采掘
- 汽车、轻工制造、纺织服装等

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{行业名}行业收益` | `pct_change()` | 行业日度收益 |
| `{行业名}行业收益_5日` | `pct_change(5)` | 行业周度收益 |

#### 3.5 行业宽度 (IndustryBreadthFetcher)

**数据来源**：依赖 IndustryReturnFetcher 输出

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Industry_Up_Ratio` | `sum(return > 0) / 31` | 上涨行业占比 |
| `Industry_MOM_5D_Up_Ratio` | `sum(return_5d > 0) / 31` | 周度上涨占比 |
| `Top_Industry_5D` | `argmax(return_5d)` | 周最强行业 |
| `Bottom_Industry_5D` | `argmin(return_5d)` | 周最弱行业 |

**使用场景**：
- `Industry_Up_Ratio > 0.8`：普涨行情，大盘强势
- `Industry_Up_Ratio < 0.2`：普跌行情，偏防御
- 持续跟踪强势行业轮动

#### 3.6 ETF资金流 (ETFFlowFetcher)

**数据来源**：
- `tushare.fund_share`: ETF份额变动数据

**覆盖ETF**（主要宽基ETF）：

| 代码 | 名称 | 简称 |
|------|------|------|
| 510300.SH | 华泰柏瑞沪深300ETF | ETF_HS300 |
| 510500.SH | 南方中证500ETF | ETF_ZZ500 |
| 159919.SZ | 嘉实沪深300ETF | ETF_HS300_SZ |
| 510050.SH | 华夏上证50ETF | ETF_SZ50 |
| 159915.SZ | 易方达创业板ETF | ETF_CYB |
| 512100.SH | 南方中证1000ETF | ETF_ZZ1000 |
| 588000.SH | 华夏科创50ETF | ETF_KC50 |

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{ETF简称}_份额` | 直接读取 | 份额（亿份） |
| `{ETF简称}_份额变化` | `diff()` | 份额净变化 |
| `{ETF简称}_份额变化率` | `pct_change() * 100` | 份额变化率(%) |
| `{ETF简称}_资金流` | `份额变化 * 净值` | 资金流入流出量 |

**使用场景**：
- 份额持续增加：机构资金流入，市场偏乐观
- 份额大幅流出：机构减仓，风险偏好下降
- 宽基ETF vs 创业板ETF：判断资金对成长股偏好

#### 3.7 ETF资金流动量 (ETFFlowMomentumFetcher)

**数据来源**：依赖 ETFFlowFetcher 输出

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{ETF}_Share_Change_5D_Sum` | `rolling(5).sum()` | 5日份额变化累计 |
| `{ETF}_Share_Change_20D_Sum` | `rolling(20).sum()` | 20日份额变化累计 |
| `Total_Flow_MOM_5D` | `sum(all_5d_change)` | 宽基ETF 5日流入动量 |

#### 3.8 融资融券明细 (MarginDetailFetcher)

**数据来源**：
- `tushare.stock_margindetail`: 融资融券明细数据

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Total_RZYE` | `SUM(rzye)` | 全市场融资余额 |
| `Total_RQYE` | `SUM(rqye)` | 全市场融券余额 |
| `RZ_RQ_Ratio` | `RZYE / RQYE` | 融资/融券比 |
| `Total_RQYL` | `SUM(rqyl)` | 融券余量（股） |

**使用场景**：
- `RZ_RQ_Ratio` 下降：融券增加，看空力量上升
- 融资余额突然放量：杠杆资金入场，注意风险
- 融券余量高位：做空筹码集中，可能有空头回补

#### 3.9 期货前20席位持仓 (FuturesTop20PositionFetcher)

**数据来源**：
- `tushare.future_holding`: 期货会员持仓数据

**覆盖品种**：IF（沪深300）、IC（中证500）、IM（中证1000）

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Symbol}_Top20_Long` | `SUM(long_hld) [期货公司]` | 前20净多持仓 |
| `{Symbol}_Top20_Short` | `SUM(short_hld) [期货公司]` | 前20净空持仓 |
| `{Symbol}_Top20_Net` | `Long - Short` | 前20净持仓 |
| `{Symbol}_Top20_Net_Change` | `diff()` | 净持仓变化 |

**筛选逻辑**：
```sql
-- 只统计期货公司（排除券商自营）
WHERE broker LIKE '%期货%'
```

**使用场景**：
- `Top20_Net` 持续增加：机构看多
- `Top20_Net` 由正转负：机构转空
- 净持仓变化方向跟踪主力动向

---

### 四、第二优先级指标（v2.1）

基于 alphadb 数据库进一步扩展的高级指标：

#### 4.1 分析师盈利预期修正 (AnalystFetcher)

**数据来源**：
- `tushare.stock_report_rc`: 分析师研报数据（含评级、EPS/ROE预测）

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `研报数量` | `COUNT(*)` | 当日研报数量 |
| `买入评级家数` | 买入评级数 | 强烈看多信号 |
| `评级情绪` | `(正面 - 负面) / 总数` | 评级情绪指标 |
| `情绪_5日均值` | 5日移动均值 | 平滑后的情绪 |
| `情绪变化_5日` | 5日变化 | 情绪趋势 |
| `EPS上调下调_比率` | 上调/下调研报比 | EPS预期修正方向 |

**评级标准化映射**：
```python
RATING_TO_CATEGORY = {
    # 正面评级
    '买入': 'buy', 'Buy': 'buy', '强烈推荐': 'buy',
    '增持': 'overweight', '推荐': 'overweight',
    # 中性评级
    '中性': 'neutral', '持有': 'neutral',
    # 负面评级
    '减持': 'underweight', '卖出': 'sell'
}
```

**使用场景**：
- `情绪变化_5日 > 0`：分析师预期改善，市场可能上行
- `EPS上调下调_比率 > 1`：盈利预期普遍上调
- 研报数量激增：市场关注度提升，情绪指标重要性增强

#### 4.2 一致预期EPS变化 (ConsensusEPSFetcher)

**数据来源**：
- `tushare.stock_report_rc`: 对 FY+1 年 EPS 预测

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Consensus_EPS_Median` | `median(eps)` | 一致预期 EPS 中位数 |
| `Coverage_Count` | 有预测的股票数 | 分析师覆盖广度 |
| `Consensus_EPS_Change_5D` | 5日变化率(%) | EPS预期变化趋势 |
| `EPS_Up_Streak` | 连续上调天数 | 持续性信号 |

**使用场景**：
- `EPS_Up_Streak > 5`：盈利预期持续改善
- `Consensus_EPS_Change_20D < 0`：盈利下修周期

#### 4.3 评级动量 (RatingMomentumFetcher)

**数据来源**：同上

**评级数值化**：
- 买入 = 2
- 增持/推荐 = 1
- 中性/持有 = 0
- 减持/卖出 = -1

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Rating_Score_Sum` | `SUM(score)` | 当日评级总分 |
| `Rating_MOM_5D` | 5日评级均值 | 短期评级动量 |
| `Rating_MOM_20D` | 20日评级均值 | 中期评级动量 |
| `Rating_MOM_Spread` | `MOM_5D - MOM_20D` | 动量差（加速/减速） |

**使用场景**：
- `Rating_MOM_Spread > 0`：评级在加速改善
- `Rating_Activity_Change > 50%`：研报活跃度激增

#### 4.4 期权隐含波动率 (OptionIVFetcher)

**数据来源**：
- `tushare.option_daily`: 期权日线数据
- `tushare.option_basic`: 期权基本信息

**计算方法**（Black-Scholes 模型反推）：
```python
def implied_volatility(price, S, K, T, r, option_type):
    """
    使用 Brent 方法求解隐含波动率
    """
    def objective(sigma):
        if option_type == 'C':
            return bs_call_price(S, K, T, r, sigma) - price
        else:
            return bs_put_price(S, K, T, r, sigma) - price
    return brentq(objective, 0.001, 5.0)  # 0.1% 到 500% 之间搜索
```

**生成列**（基于50ETF期权）：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `上证50ETF_ATM_IV` | 持仓量加权平均 | 平值期权IV(%) |
| `上证50ETF_看涨_IV` | 看涨期权IV | Call IV均值 |
| `上证50ETF_看跌_IV` | 看跌期权IV | Put IV均值 |
| `上证50ETF_IV_偏斜` | `Put_IV - Call_IV` | 波动率偏斜度 |
| `上证50ETF_ATM_IV_分位数` | 60日历史分位数 | IV相对高低 |

**使用场景**：
- `ATM_IV_分位数 > 0.8`：市场恐慌情绪高涨，可能见底信号
- `IV_偏斜 > 5`：Put期权更贵，投资者避险情绪浓厚
- IV突然飙升：重大事件冲击，需关注风险敞口

#### 4.5 波动率期限结构 (IVTermStructureFetcher)

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `Near_IV_Proxy` | 近月期权价格/行权价 | 近月 IV 代理 |
| `Far_IV_Proxy` | 远月期权价格/行权价 | 远月 IV 代理 |
| `Term_Structure_Slope` | `Far - Near` | 期限结构斜率 |
| `Is_Contango` | `Slope > 0` | 正向/反向结构 |

**使用场景**：
- `Is_Contango = 1`：正常市场，远月 > 近月
- `Is_Contango = 0`（Backwardation）：短期恐慌，近月 > 远月

#### 4.6 指数层面基本面 (IndexFundamentalFetcher)

**数据来源**：
- `tushare.index_weight`: 指数成分股权重
- `tushare.stock_dailybasic`: 个股权重化指标

**覆盖指数**：沪深300、中证500、中证1000、上证50

**加权计算方法**（倒数加权法，更准确反映投资者视角）：
```python
# E/P 加权后再取倒数（等权重投资组合的 PE）
weighted_ep = (1/pe * weight_norm).sum()
weighted_pe = 1 / weighted_ep

# B/P 同样处理
weighted_bp = (1/pb * weight_norm).sum()
weighted_pb = 1 / weighted_bp
```

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Index}_加权PE` | 倒数加权PE | 指数层面PE |
| `{Index}_加权PB` | 倒数加权PB | 指数层面PB |
| `{Index}_PE_分位数_1年` | 1年滚动分位数 | 估值历史位置 |

#### 4.7 指数层面ROE (IndexROEFetcher)

**数据来源**：
- `tushare.index_weight`: 成分股权重
- `tushare.fina_indicator`: 财务指标（ROE、净利率等）

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Index}_加权ROE` | `SUM(roe_ttm * weight)` | 加权ROE |
| `{Index}_加权盈利增速` | `SUM(netprofit_yoy * weight)` | 加权盈利增速 |
| `{Index}_ROE_中位数` | 成分股ROE中位数 | ROE分布位置 |

#### 4.8 指数层面PEG (IndexPEGFetcher)

**计算逻辑**：
```python
# PEG = PE / 盈利增速
peg = weighted_pe / weighted_profit_growth
```

**生成列**：

| 列名 | 计算逻辑 | 含义 |
|------|----------|------|
| `{Index}_加权PEG` | `加权PE / 加权盈利增速` | 指数层面PEG |
| `{Index}_PEG_中位数` | 成分股PEG中位数 | PEG分布 |
| `{Index}_数据覆盖率` | 有效股票数比例 | 数据完整性 |

**使用场景**：
- `加权PEG < 1.0`：估值相对盈利增速合理
- `加权PEG > 2.0`：估值可能偏高或增速放缓
- 结合ROE判断成长质量和估值合理性

---

## 数据流与依赖关系

### 数据表依赖

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        PostgreSQL (alphadb)                              │
├─────────────────────────────────────────────────────────────────────────┤
│  【估值层】                                                               │
│  tushare.index_dailybasic  ──→  valuation.csv (PE/PB)                   │
│  akshare.macro_bond_rate   ──→  valuation.csv (Yield/ERP)               │
│                                                                          │
│  【两融层】                                                               │
│  tushare.stock_margin      ──→  margin.csv, margin_turnover.csv         │
│  tushare.stock_margindetail ──→ margin_detail.csv (融资融券拆分)         │
│  tushare.stock_dailybasic  ──→  margin.csv, money_flow.csv              │
│                                                                          │
│  【市场宽度层】                                                           │
│  tushare.stock_factor_pro  ──→  market_breadth.csv, new_high.csv        │
│  tushare.stock_limitlist   ──→  market_breadth.csv                      │
│  tushare.stock_moneyflow   ──→  money_flow.csv                          │
│                                                                          │
│  【期权期货层】                                                           │
│  tushare.option_basic      ──→  pcr_*.csv, option_iv.csv                │
│  tushare.option_daily      ──→  pcr_*.csv, option_iv.csv, iv_term.csv   │
│  tushare.future_daily      ──→  futures_basis.csv                       │
│  tushare.future_holding    ──→  member_position_*.csv, top20_position   │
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
│  【分析师预期层 (P2)】                                                    │
│  tushare.stock_report_rc   ──→  analyst_revision, consensus_eps, rating │
│                                                                          │
│  【指数基本面层 (P2)】                                                    │
│  tushare.index_weight      ──→  index_fundamental, index_roe, index_peg │
│  tushare.fina_indicator    ──→  index_roe, index_peg                    │
└─────────────────────────────────────────────────────────────────────────┘
```

### 预计算字段依赖

⚠️ **重要**：以下字段由数据源预计算，若发生变化可能影响指标准确性：

| 数据表 | 字段 | 使用场景 |
|--------|------|----------|
| `stock_factor_pro` | `ma_hfq_60`, `ma_hfq_90` | MA60/MA90 占比 |
| `stock_factor_pro` | `close_hfq` | 所有价格相关计算 |
| `index_factor_pro` | `boll_upper_bfq`, `boll_lower_bfq` | 布林带突破 |

### 数据单位一致性

| 数据表 | 字段 | 单位 | 说明 |
|--------|------|------|------|
| `stock_margin` | `rzye`, `rzmre`, `rzche` | 元 | 融资余额、买入额、卖出额 |
| `stock_dailybasic` | `total_mv`, `circ_mv` | 万元 | 总市值、流通市值 |
| `stock_daily` | `amount` | 千元 | 成交额 |
| `stock_moneyflow` | `net_mf_amount` | 元 | 主力净流入 |

---

## 扩展与维护

### 添加新指标

1. **在 `data_infra/fetchers/` 中添加新的 Fetcher 类**：
```python
def fetch_new_indicator(self):
    """获取新指标"""
    query = """SELECT ... FROM ..."""
    df = self.execute_query(query)
    # 数据处理
    self.save_csv(df, 'weekly', 'new_indicator.csv')
```

2. **在 `run_all()` 中调用**：
```python
def run_all(self):
    # ... 其他 fetcher
    self.fetch_new_indicator()
```

3. **（可选）使用 data_infra 模块化方式**：
```python
# data_infra/fetchers/new_indicator.py
from .base import BaseFetcher

class NewIndicatorFetcher(BaseFetcher):
    name = 'new_indicator'
    frequency = 'weekly'
    
    def fetch(self) -> pd.DataFrame:
        # 获取数据
        pass
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        # 清洗数据
        pass
```

### 数据质量检查

使用内置的 `validate_data_quality` 方法：

```python
# 自定义检查项
checks = {
    'missing_rate': {'threshold': 0.05, 'action': 'error'},  # 更严格
    'infinite_values': {'threshold': 0, 'action': 'error'}
}

fetcher.validate_data_quality(df, 'indicator_name', checks)
```

### 性能优化建议

1. **大数据集使用 SQL 聚合**：避免在 Python 中处理全量数据
2. **分批查询**：期权等数据量大的表分批获取
3. **向量化操作**：使用 pandas/numpy 向量化替代循环
4. **连接池复用**：使用 `data_infra.connection` 管理连接

---

## 参考文档

- `strategy_lab_hky/README.md`：策略实验室使用指南
- `strategy_lab_hky/SOURCE_CODE_GUIDE.md`：策略源码详解
- `data_infra/README.md`：数据基础设施文档
- `validation_results/`：指标验证结果

---

*文档版本: v2.3 | 更新日期: 2025-12-03 | Fetchers: 20个 | 指标维度: 8个*
