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
├── data_fetcher.py          # 🔹 核心数据获取模块（11个Fetcher方法）
├── database_reader.py       # 🔹 PostgreSQL数据库连接管理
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
└── analysis/                # 📊 分析脚本
```

### 核心设计理念

1. **分层架构**：月度层（战略仓位） + 周度层（战术节奏）
2. **指标驱动**：15+ 核心指标，覆盖估值/资金/技术/情绪四大维度
3. **数据质量优先**：内置验证、去极值、标准化处理
4. **可扩展性**：模块化设计，易于添加新指标和策略

---

## 核心模块解析

### 数据获取层 (data_fetcher.py)

`DataFetcher` 类是数据获取的核心，包含 11 个独立的 Fetcher 方法：

```python
class DataFetcher:
    """
    数据获取核心类
    
    核心属性:
    - reader: DatabaseReader 实例
    - output_dir: 输出目录（默认 'data'）
    - start_date: 数据起始日期（默认 '2007-01-01'）
    - indexes: 核心指数映射
    
    指数映射:
    - '000300.SH' → 'HS300' (沪深300)
    - '000905.SH' → 'ZZ500' (中证500)
    - '399006.SZ' → 'CYB'   (创业板指)
    """
```

#### Fetcher 方法一览

| 方法 | 输出文件 | 层级 | 描述 |
|------|----------|------|------|
| `fetch_valuation()` | `monthly/valuation.csv` | 月度 | PE/PB/ERP 估值指标 |
| `fetch_margin()` | `monthly/margin.csv` | 月度 | 融资余额/杠杆水平 |
| `fetch_pcr()` | `monthly/pcr_monthly.csv` | 月度 | 期权认沽购比 |
| `fetch_market_breadth()` | `weekly/market_breadth.csv` | 周度 | MA占比/涨跌停 |
| `fetch_money_flow()` | `weekly/money_flow.csv` | 周度 | 主力资金流向 |
| `fetch_futures_basis()` | `weekly/futures_basis.csv` | 周度 | 期货基差 |
| `fetch_new_high_new_low_diff()` | `weekly/new_high_new_low_diff.csv` | 周度 | 52周新高新低 |
| `fetch_index_boll_signals()` | `weekly/index_boll_signals.csv` | 周度 | 布林带突破 |
| `fetch_index_ma120_distance()` | `weekly/index_ma120_distance.csv` | 周度 | MA120偏离度 |
| `fetch_margin_turnover_ratio()` | `weekly/margin_turnover_ratio.csv` | 周度 | 两融交易占比 |
| `fetch_member_position()` | `weekly/member_position_*.csv` | 周度 | 期货会员持仓 |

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

## 数据流与依赖关系

### 数据表依赖

```
┌─────────────────────────────────────────────────────────────────┐
│                        PostgreSQL (alphadb)                      │
├─────────────────────────────────────────────────────────────────┤
│  tushare.index_dailybasic  ──→  valuation.csv (PE/PB)           │
│  akshare.macro_bond_rate   ──→  valuation.csv (Yield/ERP)       │
│  tushare.stock_margin      ──→  margin.csv, margin_turnover.csv │
│  tushare.stock_dailybasic  ──→  margin.csv, money_flow.csv      │
│  tushare.stock_factor_pro  ──→  market_breadth.csv, new_high.csv│
│  tushare.stock_limitlist   ──→  market_breadth.csv              │
│  tushare.stock_moneyflow   ──→  money_flow.csv                  │
│  tushare.option_basic      ──→  pcr_*.csv                       │
│  tushare.option_daily      ──→  pcr_*.csv                       │
│  tushare.future_daily      ──→  futures_basis.csv               │
│  tushare.future_holding    ──→  member_position_*.csv           │
│  tushare.index_factor_pro  ──→  boll_signals.csv, ma120.csv     │
└─────────────────────────────────────────────────────────────────┘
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

1. **在 `data_fetcher.py` 中添加方法**：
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

*文档版本: v2.0 | 更新日期: 2025-12-02*
