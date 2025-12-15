# QuantLab 数据基础设施指标盘点（data_infra）

> 本文档回答几个问题：  
> 1）data_infra 从哪些数据库表取数？  
> 2）每个 Fetcher 的核心逻辑是什么？  
> 3）产出哪些指标？它们代表什么含义？  
> 4）这些指标在 A 股择时/风格轮动中能提供什么信息？

更新时间：2025-12-08（基于当前代码结构与流水线，全部 58 个 Fetcher 测试通过）

---

## 1 总体设计与数据流

- **数据源**  
  - 主库：PostgreSQL 中的 `tushare.*`、`akshare.*` 表  
  - 典型表：`index_dailybasic`、`stock_factor_pro`、`index_factor_pro`、`stock_moneyflow`、`stock_margin`、`option_daily`、`index_swmember` 等
- **数据频率设计**  
  - 绝大部分 Fetcher 以 **日频** 为原始输出（`output_subdir = "daily"`），统一写入：
    - `data/feature_store/daily/<name>.csv`
  - 少数慢变量 / 截面快照保持 **月度层**：
    - `data/feature_store/monthly/valuation.csv`, `margin.csv`, `index_roe.csv`, `index_peg.csv` 等
  - 周度 / 月度视图在研究层中通过重采样或 standardized 脚本派生，不再由 Fetcher 直接输出。
- **命名与分类**  
  - Fetcher 名称 = 文件名/类名 = 输出文件名（例如 `ValuationFetcher → valuation.csv`）  
  - 指标按功能划分为：估值与基本面、杠杆与资金流、宽度与情绪、期货/期权、指数技术面、风格/行业、截面聚合、分析师预期等。

---

## 2 Fetcher 总览（按功能分类）

> 下文每个 Fetcher 都会详细展开。这里只给一个导航表，方便整体把握。

| 类别 | Fetcher 名称 | 输出文件（data/feature_store） | 主要数据表 |
|------|--------------|--------------------------|------------|
| 估值 / 基本面 | `ValuationFetcher` | `monthly/valuation.csv` | `tushare.index_dailybasic`, `akshare.macro_bond_rate` |
|  | `IndexFundamentalFetcher` | `daily/index_fundamental.csv` | `tushare.index_weight`, `tushare.stock_dailybasic` |
|  | `IndexROEFetcher` | `monthly/index_roe.csv` | `tushare.index_weight`, `tushare.fina_indicator` |
|  | `IndexPEGFetcher` | `monthly/index_peg.csv` | `tushare.index_weight`, `tushare.stock_dailybasic`, `tushare.fina_indicator` |
| 杠杆 / 两融 | `MarginFetcher` | `monthly/margin.csv` | `tushare.stock_margin`, `tushare.stock_dailybasic` |
|  | `MarginTurnoverFetcher` | `daily/margin_turnover_ratio.csv` | `tushare.stock_margin`, `tushare.stock_daily` |
|  | `MarginDetailFetcher` | `daily/margin_detail.csv` | `tushare.stock_margin` |
| 资金流向 | `MoneyFlowFetcher` | `daily/money_flow.csv` | `tushare.stock_moneyflow`, `tushare.stock_dailybasic` |
|  | `ETFFlowFetcher` | `daily/etf_flow.csv` | `tushare.fund_etf_basic`, `tushare.fund_share`, `tushare.fund_nav` |
| 宽度 / 极端行情 | `MarketBreadthFetcher` | `daily/market_breadth.csv` | `tushare.stock_factor_pro`, `tushare.stock_limitlist` |
|  | `NewHighLowFetcher` | `daily/new_high_new_low_diff.csv` | `tushare.stock_factor_pro` |
|  | `LimitUpDownFeaturesFetcher` | `daily/limit_updown_features.csv` | `tushare.stock_limitlist` |
|  | `LimitIndustryDistributionFetcher` | `daily/limit_industry_distribution.csv` | `tushare.stock_limitlist`, `tushare.stock_factor_pro` |
|  | `MarketSentimentCompositeFetcher` | `daily/market_sentiment_composite.csv` | `tushare.stock_limitlist`, `tushare.stock_factor_pro` |
| 期货 / 期权 | `FuturesBasisFetcher` | `daily/futures_basis.csv` | `tushare.future_daily`, `tushare.index_factor_pro` |
|  | `FuturesBasisAccelerationFetcher` | `daily/futures_basis_acceleration.csv` | `tushare.future_daily`, `tushare.index_factor_pro` |
|  | `MemberPositionFetcher` | `daily/member_position.csv` | `tushare.future_holding` |
|  | `FuturesTop20PositionFetcher` | `daily/futures_top20_position.csv` | `tushare.future_holding` |
|  | `FuturesPositionAdvancedFetcher` | `daily/futures_position_advanced.csv` | `tushare.future_holding` |
|  | `PCRFetcher` | `weekly/pcr_weekly.csv` | `tushare.option_basic`, `tushare.option_daily` |
|  | `OptionIVFetcher` | `daily/option_iv.csv` | `tushare.option_daily`, `tushare.option_basic`, `tushare.fund_daily`, `tushare.macro_shibor` |
|  | `IVTermStructureFetcher` | `daily/iv_term_structure.csv` | `tushare.option_daily`, `tushare.option_basic` |
| 指数技术 / 波动 | `IndexFactorProFetcher` | `daily/index_factor_pro.csv` | `tushare.index_factor_pro` |
|  | `IndexTrendFeaturesFetcher` | `daily/index_trend_features.csv` | `tushare.index_factor_pro` |
|  | `IndexMomentumFeaturesFetcher` | `daily/index_momentum_features.csv` | `tushare.index_factor_pro` |
|  | `IndexVolatilityFeaturesFetcher` | `daily/index_volatility_features.csv` | `tushare.index_factor_pro` |
|  | `IndexSentimentFeaturesFetcher` | `daily/index_sentiment_features.csv` | `tushare.index_factor_pro` |
|  | `IndexDivergenceFeaturesFetcher` | `daily/index_divergence_features.csv` | `tushare.index_factor_pro` |
|  | `IndexVolatilityFetcher` | `daily/index_volatility.csv` | `tushare.index_factor_pro` |
|  | `IndexBollSignalsFetcher` | `daily/index_boll_signals.csv` | `tushare.index_factor_pro` |
|  | `IndexMA120DistanceFetcher` | `daily/index_ma120_distance.csv` | `tushare.index_factor_pro` |
| 风格 / 行业 | `StyleIndexReturnFetcher` | `daily/style_index_return.csv` | `tushare.index_factor_pro` |
|  | `StyleMomentumFetcher` | `daily/style_momentum.csv` | `tushare.index_factor_pro` |
|  | `IndustryReturnFetcher` | `daily/industry_return.csv` | `tushare.index_swdaily`, `tushare.index_swmember` |
|  | `IndustryBreadthFetcher` | `daily/industry_breadth.csv` | `tushare.index_swdaily`, `tushare.index_swmember` |
|  | `MarketIndustryFlowFetcher` | `daily/market_industry_flow.csv` | `tushare.index_swmember`, `tushare.stock_factor_pro` |
| 截面分布 | `MarketReturnDistributionFetcher` | `daily/market_return_distribution.csv` | `tushare.stock_factor_pro` |
|  | `MarketValuationDistributionFetcher` | `daily/market_valuation_distribution.csv` | `tushare.stock_factor_pro` |
|  | `MarketTurnoverDistributionFetcher` | `daily/market_turnover_distribution.csv` | `tushare.stock_factor_pro` |
|  | `MarketMomentumDistributionFetcher` | `daily/market_momentum_distribution.csv` | `tushare.stock_factor_pro` |
|  | `MarketSizeDispersionFetcher` | `daily/market_size_dispersion.csv` | `tushare.stock_factor_pro` |
|  | `MarketVolatilityDistributionFetcher` | `daily/market_volatility_distribution.csv` | `tushare.stock_factor_pro` |
| 横截面技术 | `MarketTechnicalFetcher` | `daily/market_technical.csv` | `tushare.stock_factor_pro` |
| 加速度特征 | `FuturesBasisAccelerationFetcher` | `daily/futures_basis_acceleration.csv` | `tushare.future_daily`, `tushare.index_factor_pro` |
|  | `VolatilityAccelerationFetcher` | `daily/volatility_acceleration.csv` | `tushare.index_factor_pro` |
|  | `StyleAccelerationFetcher` | `daily/style_acceleration.csv` | `tushare.index_factor_pro` |
|  | `IndexAccelerationFeaturesFetcher` | `daily/index_acceleration_features.csv` | `tushare.index_factor_pro` |
| 分析师预期 | `AnalystRevisionFetcher` | `daily/analyst_revision.csv` | `tushare.stock_report_rc` |
|  | `ConsensusEPSFetcher` | `daily/consensus_eps.csv` | `tushare.stock_report_rc` |
|  | `RatingMomentumFetcher` | `daily/rating_momentum.csv` | `tushare.stock_report_rc` |
| 龙虎榜 | `DragonTigerFetcher` | `daily/dragon_tiger.csv` | `tushare.stock_toplist` |
|  | `DragonTigerInstFetcher` | `daily/dragon_tiger_inst.csv` | `tushare.stock_topinst` |
| 大宗交易 | `BlockTradeFetcher` | `daily/blocktrade.csv` | `tushare.stock_blocktrade` |
| **周频版本** | `AnalystRevisionWeeklyFetcher` | `weekly/analyst_revision_weekly.csv` | `tushare.stock_report_rc` |
|  | `DragonTigerWeeklyFetcher` | `weekly/dragon_tiger_weekly.csv` | `tushare.stock_toplist` |
|  | `DragonTigerInstWeeklyFetcher` | `weekly/dragon_tiger_inst_weekly.csv` | `tushare.stock_topinst` |
|  | `BlockTradeWeeklyFetcher` | `weekly/blocktrade_weekly.csv` | `tushare.stock_blocktrade` |
|  | `RepurchaseWeeklyFetcher` | `weekly/repurchase_weekly.csv` | `tushare.stock_repurchase` |
|  | `HolderTradeWeeklyFetcher` | `weekly/holdertrade_weekly.csv` | `tushare.stock_holdertrade` |

> 下面按类别依次详细说明：数据来源 → 计算逻辑 → 指标含义 → 对 A 股择时的帮助。

---

## 3 入库优先级清单

> 分类原则：按"计算复杂度"和"数据增值程度"划分，避免将简单数据搬运与复杂计算混为一谈。

### 3.1 强烈建议入库（复杂计算 / 跨表聚合 / 模型推导）

这类 Fetcher 涉及跨表 JOIN、全市场扫描、滚动统计、模型计算等，直接查库难以复现：

| 类别 | Fetcher | 计算复杂度说明 |
|------|---------|---------------|
| 估值 | `valuation` | 滚动分位数（10Y/12M）、ERP 股债溢价计算 |
| 基本面 | `index_fundamental` | 成分权重 × 个股估值 → 加权 PE/PB |
| 基本面 | `index_roe`, `index_peg` | 成分权重 × 财报 ROE/增速 → 加权指标 |
| 期货 | `futures_basis` | 期现价差 + 持仓加权主力合约基差 |
| 期货 | `futures_position_advanced` | 席位集中度、主力/散户分层、Z-Score 趋势、拐点检测 |
| 期权 | `option_iv` | BS 模型反推隐含波动率（需 scipy） |
| 期权 | `iv_term_structure` | 期限结构斜率计算 |
| 期权 | `pcr_weekly` | 多标的 PCR 聚合 + 滚动 Z-Score/分位数 |
| 宽度 | `market_breadth` | 全市场 MA 占比、涨跌停统计 |
| 宽度 | `new_high_new_low_diff` | 252 日滚动高低点 → 新高新低事件 |
| 截面 | `market_return_distribution` | 全市场涨跌分布统计（均值/中位/IQR/std） |
| 截面 | `market_valuation_distribution` | 全市场 PE/PB 分布 + 异常值过滤 |
| 截面 | `market_turnover_distribution` | 换手率分布 + 成交集中度 |
| 截面 | `market_momentum_distribution` | RSI/MACD 分布 + 超买超卖比例 |
| 截面 | `market_size_dispersion` | 大小盘收益差、市值集中度 |
| 截面 | `market_volatility_distribution` | ATR%/振幅分布 + 高波动比例 |
| 技术 | `market_technical` | 全市场动量/波动/量比/价量背离聚合 |
| 技术 | `index_divergence_features` | OLS 斜率计算 → 背离分数 |
| 情绪 | `limit_updown_features` | 涨跌停统计 + ST 精确识别 + 连板/炸板率 |
| 情绪 | `limit_industry_distribution` | 涨停行业集中度（HHI） |
| 风险偏好 | `risk_appetite_composite` | 多维度风险偏好综合评分 |
| 资金流 | `money_flow` | 全市场资金流聚合 + 规模归一化 |
| 资金流 | `etf_flow` | 多 ETF 份额变化 → 资金流估算 |
| 行业 | `market_industry_flow` | 申万二级 × 涨跌 × 成交额截面 |
| 行业 | `industry_breadth` | 行业收益分布统计（偏度/标准差） |


### 3.2 建议入库（中等计算 / 有一定增值）

这类 Fetcher 有滚动计算或简单聚合，但计算逻辑相对直接：

| 类别 | Fetcher | 说明 |
|------|---------|------|
| 杠杆 | `margin`, `margin_turnover_ratio` | 两融占比 + 滚动 Z-Score |
| 杠杆 | `margin_detail` | 融资/融券明细聚合 |
| 期货 | `member_position`, `futures_top20_position` | 持仓聚合 + 多空比 |
| 技术 | `index_trend_features` | 均线偏离度、斜率计算 |
| 技术 | `index_momentum_features` | RSI/MACD/KDJ + Z-Score |
| 技术 | `index_volatility_features` | 多窗口波动率 + ATR |
| 技术 | `index_sentiment_features` | PSY/CCI/WR + 连涨跌天数 |
| 技术 | `index_volatility` | 实现波动率（简单但常用） |
| 风格 | `style_momentum` | 风格收益差（大小盘、价值成长） |
| 龙虎榜 | `dragon_tiger`, `dragon_tiger_inst` | 买卖金额聚合 + 机构/游资分层 |
| 大宗 | `blocktrade` | 折溢价分布统计 |
| 分析师 | `analyst_revision`, `consensus_eps`, `rating_momentum` | 评级/EPS 聚合 + 动量 |
| 风险偏好 | `cb_risk_appetite`, `st_risk_appetite`, `bse_risk_appetite`, `micro_cap_risk_appetite` | 边缘市场资金流 |

### 3.3 可选入库（加速度/衍生特征）

这类 Fetcher 是对基础指标的二阶导数或衍生计算，可在研究层动态计算：

- `futures_basis_acceleration`：基差加速度
- `volatility_acceleration`：波动率加速度
- `style_acceleration`：风格动量加速度
- `index_acceleration_features`：指数技术指标加速度
- `macro_rate_percentile`：利率分位数（基于 `macro_bond_rate`）

### 3.4 不建议入库（数据搬运型）

这类 Fetcher 主要是从数据库拉取原始数据，计算成分极少，建议直接查库：

| Fetcher | 原因 |
|---------|------|
| `index_factor_pro` | 直接拉取 `tushare.index_factor_pro` 原始字段 |
| `macro_bond_rate` | 直接拉取宏观利率表 |
| `style_index_return` | 仅 `pct_change` 计算 |
| `industry_return` | 仅行业指数收益率 |
| `index_boll_signals` | 简单布林带突破计数 |
| `index_ma120_distance` | 简单 MA 偏离度 |

> **原则**：复杂计算优先落库保持 schema 稳定；简单搬运/衍生类在研究层按需计算，避免冗余存储。

> 原则：原子指标优先落库保持 schema 稳定；组合/滤波/平滑类先在研究层试验，有稳健增益再并行新增列或新版本表，保留原始列不覆盖。

---

## 4 估值与基本面指标

### 4.1 ValuationFetcher（指数估值 + 股债溢价）

- **数据来源**
  - `tushare.index_dailybasic`：沪深 300 / 中证 500 / 创业板等指数的 `pe_ttm`, `pb`
  - `akshare.macro_bond_rate`：`macro_bond_rate` 表中，中国 10 年期国债收益率 (`country='CN', term='10y'`)

- **主要逻辑**
  - 对每个指数：
    - 计算 10 年滚动窗口和 12 个月滚动窗口内的 PE / PB 历史分位数；
    - 计算股债溢价：`ERP = 1/PE - 10Y_Yield`（收益率先除以 100 转小数）；
    - 国债收益率用指数交易日对齐并前向填充。

- **输出 & 指标含义**
  - `HS300_PE`, `HS300_PB` 等原始估值水平；
  - `HS300_PE_Percentile_10Y`, `HS300_PB_Percentile_12M` 等历史分位数；
  - `HS300_ERP`, `ZZ500_ERP`, `CYB_ERP` 等股债溢价；
  - `China_10Y_Yield` 国债收益率。

- **择时帮助**
  - 提供中长周期的“性价比”视角：估值越低、ERP 越高，越偏向长期风险补偿充足；
  - 在组合层面可作为“价值 / 防御”因子，常与宽度、情绪指标配合使用。

### 4.2 IndexFundamentalFetcher（指数层面 PE/PB 结构）

- **数据来源**
  - `tushare.index_weight`：指数成分股及权重（近 60 日）
  - `tushare.stock_dailybasic`：个股 `pe_ttm`, `pb`, `total_mv`（近 30 日）

- **主要逻辑**
  - 对每个目标指数（沪深 300、中证 500、1000、上证 50）：
    - 用最近的成分权重 + 近 30 日个股估值数据；
    - 权重归一化后计算：
      - 逆 PE 加权得到指数层面加权 PE；
      - 同理计算加权 PB；
      - 估值分布的中位数、标准差和覆盖度；
    - 再计算加权 PE 的 5 日变化和 1 年分位数。

- **输出 & 含义**
  - `<idx>_Weighted_PE/PB`：更接近真实“成分股组合”的估值；
  - `<idx>_PE_Median/Std`：成分股估值分布；
  - `<idx>_Weighted_PE_Change_5D`、`Percentile_1Y`：估值变化速度与历史相对位置。

- **择时帮助**
  - 相比单纯指数 PE，这类指标更精细地反映了指数内部结构升级 / 降级；
  - 在大盘 vs 中小盘轮动、价值 vs 成长轮动的场景下，可与风格收益、资金流结合使用。

### 4.3 IndexROEFetcher / IndexPEGFetcher（ROE 及 PEG 快照）

- **数据来源**
  - `tushare.index_weight`：指数成分及权重（取最新一次）
  - `tushare.fina_indicator`：个股 `roe`, `roe_dt`, `netprofit_yoy`
  - `tushare.stock_dailybasic`（PEG 用）：个股 `pe_ttm`, `total_mv`

- **主要逻辑**
  - 对每个指数：
    - 使用最近一期成分权重与最新财报 ROE / 盈利增速；
    - 计算加权 ROE / 扣非 ROE / 盈利增速；以及 ROE 分布（中位数/分位数）；
    - 使用加权 PE / 盈利增速构造 PEG 快照（仅在增速为正时）。
  - 输出通常是一行（`trade_date = 最近财报期对应日期`），属于慢变量。

- **输出 & 含义**
  - `<idx>_Weighted_ROE`，`Weighted_Profit_Growth`，`ROE_Median/Q25/Q75`；
  - `<idx>_Weighted_PEG`, `<idx>_PEG_Median` 等。

- **择时帮助**
  - 适合月度 / 季度视角的“盈利质量 + 估值”联合判断；
  - 常用于结构性判断：例如盈利高增、估值合理的指数适合作为进攻方向。

---

## 5 杠杆与资金流指标

### 5.1 MarginFetcher / MarginTurnoverFetcher / MarginDetailFetcher（融资融券）

- **数据来源**
  - `tushare.stock_margin`：两融余额与交易额（按日）
  - `tushare.stock_daily`：全市场成交额
  - `tushare.stock_dailybasic`：总市值、流通市值

- **主要逻辑**
  - `MarginFetcher`：
    - 聚合 `rzye`（融资余额）、`total_mv`、`circ_mv`；
    - 计算融资余额占总市值 / 流通市值的比例，并滚动 Z-Score（约 1 年窗口）。
  - `MarginTurnoverFetcher`：
    - 聚合两融成交额（融资买入 + 融券卖出）与全市场成交额；
    - 计算两融成交占比及 20 日均线的放大程度。
  - `MarginDetailFetcher`：
    - 聚合融资 / 融券余额与余量、买入/偿还量等；
    - 构造融资/融券比、融券余量变化、净买入/净卖出、Z-Score 等。

- **指标 & 择时含义**
  - 融资余额占比（`Margin_CircMV_Ratio_ZScore`）：
    - 高位：杠杆偏高 → 中长期风险累积；
    - 低位：筹码轻、风险偏低 → 中长期估值修复空间大。
  - 两融成交占比（`Margin_Turnover_Ratio_Spike`）：
    - 突然放大常伴随情绪极端（恐慌砍仓或疯狂加杠杆）。
  - 融券余量与其变化：
    - 反映做空力量的强弱与券源紧张程度，对极端下跌和快速反弹均有指示意义。

### 5.2 MoneyFlowFetcher（全市场主力资金流）

- **数据来源**
  - `tushare.stock_moneyflow`：个股资金流（`net_mf_amount`, `net_mf_amount_lg`, `net_mf_amount_elg`）
  - `tushare.stock_dailybasic`：个股流通市值 `circ_mv`

- **主要逻辑**
  - 按日聚合全市场 `net_mf_amount`（主力净流入）、`net_mf_amount_lg`（大单）、`net_mf_amount_elg`（特大单）；
  - 与全市场流通市值比值得到“净流入率”（日度 + 周度累积）；
  - 对净流入金额做 252 日滚动 Z-Score 和分位数。

- **输出列说明**
  - 绝对量：
    - `total_net_mf_amount`：日度主力净流入
    - `Net_LG_Amount`：大单净流入（元）
    - `Net_ELG_Amount`：特大单净流入（元）
  - 规模归一化（日度净流入率）：
    - `Net_MF_Rate_Daily`：主力净流入率
    - `Net_LG_Rate_Daily`：大单净流入率
    - `Net_ELG_Rate_Daily`：特大单净流入率
  - 结构占比（占总净流入比例）：
    - `Net_LG_Share`：大单占总净流入比例
    - `Net_ELG_Share`：特大单占总净流入比例
  - 稳定化（252 日滚动）：
    - `Net_MF_ZScore`, `Net_LG_ZScore`, `Net_ELG_ZScore`：Z-Score
    - `Net_MF_Rate_ZScore`, `Net_LG_Rate_ZScore`, `Net_ELG_Rate_ZScore`：净流入率 Z-Score
    - `Net_MF_Rate_Pctl`, `Net_LG_Rate_Pctl`, `Net_ELG_Rate_Pctl`：净流入率分位数
    - `Net_LG_Pctl`, `Net_ELG_Pctl`：绝对量分位数
  - 周度聚合（周内日度累加）：
    - `Net_MF_Rate_Weekly`：主力周度净流入率
    - `Net_LG_Rate_Weekly`：大单周度净流入率
    - `Net_ELG_Rate_Weekly`：特大单周度净流入率

- **指标 & 择时含义**
  - `total_net_mf_amount` / `Net_MF_ZScore`：
    - 区分“系统性放量流入/流出”；
  - `Net_MF_Rate_Daily/Weekly`：
    - 剥离市值规模的影响，作为“资金偏好风险资产”的强弱度量。

### 5.3 ETFFlowFetcher（宽基 ETF 申赎流 / AUM 变化）

- **数据来源**
  - `tushare.fund_etf_basic`：ETF 基本信息（`ts_code`, `index_code`）
  - `tushare.fund_share`：ETF 份额 `fd_share`（单位：万份）
  - `tushare.fund_nav`：ETF 净值 `unit_nav`

- **主要逻辑**
  - 动态枚举所有跟踪核心宽基指数的 ETF（沪深 300、中证 500、1000、50、创业板、科创 50 等）；
  - 对每只 ETF：
    - 计算份额变化：`Δshare`；
    - 资金流 ≈ `Δshare * unit_nav / 1e4`（亿元）；
  - 按指数分组汇总，得到：
    - 份额变化、资金流、5 日累计流入；
  - 按全体宽基 ETF 再聚合：
    - `Broad_ETF_Flow_Amount`、Z-Score、5/20 日累计、`ETF_Flow_Momentum` 等。

- **指标 & 择时含义**
  - 指数级别的 `*_Flow_Amount`：
    - 显示被动资金 / 机构在各宽基指数上的申赎偏好。
  - `Broad_ETF_Flow_Amount` 与其 Z-Score：
    - 衡量整体宽基 ETF 的“资金风向”；
    - 在极端流出/流入阶段，常与市场情绪和后续收益呈显著关系。

### 5.4 期货持仓相关（FuturesBasis / MemberPosition / FuturesTop20Position）

- **数据来源**
  - `tushare.future_daily`：股指期货行情（IF/IC/IM）
  - `tushare.future_holding`：持仓数据（多头/空头/变化）
  - `tushare.index_factor_pro`：现货指数价格

- **主要逻辑与指标**
  - `FuturesBasisFetcher`：
    - 用 `future_daily` 与现货指数收盘价，计算 IF/IC/IM 的加权基差（按持仓驱动主力合约）；
    - 指标：`IF_Basis`, `IC_Basis`, `IM_Basis`。
  - `MemberPositionFetcher`：
    - 对 IF/IC/IH/IM 的会员持仓求和；
    - 指标：净多头、净变化、多空比等。
  - `FuturesTop20PositionFetcher`：
    - 针对前 20 席位，计算净多头/净变化/多空比及其 Z-Score。

- **择时含义**
  - 指数期货基差 + 多空持仓结构 → 风险对冲意愿和预期方向；
  - 前 20 席位绕不开大机构，更适合作为“主力偏好”的 proxy。

---

## 6 宽度、极端行情与情绪指标

### 6.1 MarketBreadthFetcher / NewHighLowFetcher

- **数据来源**
  - `tushare.stock_factor_pro`：个股复权价与均线
  - `tushare.stock_limitlist`：涨跌停事件

- **主要逻辑**
  - MA 宽度：统计 `close_hfq` 高于 `ma_hfq_60/90` 的股票占比；
  - 新高新低：对每只股票用 252 日滚动高/低点构造 52 周新高/新低事件，再按日聚合。

- **指标 & 择时含义**
  - `Above_MA60/90_Ratio`：中短期趋势参与度，极低常对应恐慌 / 超卖区；
  - `new_high_new_low_diff`：市场“扩散度”，为负时下跌主导且创新低多，常对应弱势阶段。

### 6.2 LimitUpDownFeatures / LimitIndustryDistribution / MarketSentimentComposite

- **数据来源**
  - `tushare.stock_limitlist`：每日涨跌停、连板、封板次数、封板时间
  - `tushare.stock_factor_pro`：全市场涨跌分布、换手率

- **核心逻辑与指标**
  - `LimitUpDownFeaturesFetcher`：
    - 基于 `tushare.stock_limitlist`，首先按 **非 ST 口径** 统计“总体情绪”：
      - 非 ST 涨停/跌停家数、涨停金额、炸板率（封板失败率）、连板高度、早盘封板比例等；
      - 输出如 `limit_up_count`, `limit_up_down_ratio`, `consec_3_count`, `max_consec_limit`, `early_limit_ratio` 及对应 Z-Score / 分位数；
    - 同时保留：
      - 含 ST 的总涨跌停家数 `limit_up_count_all` / `limit_down_count_all` 作为参考；
      - 分板块统计：10cm 主板（非 ST）、20cm 板（科创 + 创业，非 ST）、ST（5cm） 的涨跌停家数，例如 `limit_up_count_main`, `limit_up_count_20cm`, `limit_up_count_st`。
  - `LimitIndustryDistributionFetcher`：
    - 按行业统计涨停家数，计算集中度（HHI）、Top1/Top3 行业占比、行业数等。
  - `MarketSentimentCompositeFetcher`：
    - 复用涨跌停 + 全市场涨跌分布：
      - 使用 **非 ST 涨跌停** 与 **自由流通换手率 `turnover_rate_f`** 构造 `up_ratio`, `limit_up_ratio`, `broken_limit_ratio`, `avg_turnover`；
      - 加权合成情绪指数 `sentiment_index` 及其 Z-Score、分位数、变化。

- **择时含义**
  - 涨停高度 / 集中度 + 炸板率 → “打板环境”和情绪极端的典型刻画；
  - `sentiment_index` 高位且放大常对应情绪亢奋，低位对应恐慌，可作为反向或顺势信号依据。

---

## 7 截面聚合与成交结构（stock_factor_pro）

### 7.1 MarketReturn / Valuation / Turnover / Momentum / Size / Volatility Distribution

- **数据来源**
  - `tushare.stock_factor_pro`：个股日收益、估值、换手、技术指标等

- **主要逻辑与指标**
  - `MarketReturnDistributionFetcher`：
    - 统计每日涨跌家数、强涨/强跌、涨停/跌停数量、收益分布（均值/中位数/IQR/std）；
    - 新增：上涨/下跌个股平均涨跌幅 `avg_up/down_return`。
  - `MarketValuationDistributionFetcher`：
    - 过滤异常值后，计算 PE/PB 的中位数、四分位距、高估/低估股票比例。
  - `MarketTurnoverDistributionFetcher`：
    - 使用 **自由流通换手率 `turnover_rate_f`** 的中位/均值/分位数；
    - 高/低换手比例（同样基于 `turnover_rate_f`）；
    - 全市场成交额（亿元）及其 5/20 日变化；
    - 新增：上涨/下跌成交额与其在市场内比重，以及前 10/50 名个股成交额集中度。
  - `MarketMomentumDistributionFetcher`：
    - 全市场 RSI 中位数、超买/超卖比例；
    - MACD 金叉/零轴上方比例；
    - 多个均线之上股票比例以及综合 MA 强度评分。
  - `MarketSizeDispersionFetcher`：
    - 以市值分位分组，计算大盘 vs 小盘收益差、成交集中度、前 10% 市值集中度。
  - `MarketVolatilityDistributionFetcher`：
    - ATR% 分布、日内振幅分布、高波动股票比例及 Z-Score/分位数。

- **择时含义**
  - 提供“全市场截面”视角：涨跌、估值、换手、波动率在整个股票池的分布形态；
  - 可用于识别熊市末期的极端超卖、牛市中后段的高估 / 高换手 / 高波；
  - 大小盘分化指标适合与风格收益、ETF 流向一起使用，识别风格轮动。

### 7.2 MarketIndustryFlowFetcher（申万二级行业 × 涨跌 × 成交额）

- **数据来源**
  - `tushare.index_swmember`：申万行业成分股（`l2_code`, `in_date`, `out_date`）
  - `tushare.stock_factor_pro`：个股收益与成交额

- **主要逻辑**
  - 将每只股票按 `ts_code` + 交易日期落在某个 `l2_code` 的有效区间内；
  - 对 `(trade_date, l2_code)` 聚合：
    - 上涨/下跌家数与比例；
    - 行业内总成交额、上涨成交额、下跌成交额及其占比；
    - 上涨/下跌个股平均涨跌幅；
  - 再对每个 `trade_date` 统计全市场成交额，将行业成交额标准化为“市场份额”。

- **输出 & 择时含义**
  - 每个申万二级行业对应若干列，例如：
    - `801010_l2_up_ratio`、`801010_l2_industry_amount_ratio_market` 等（具体前缀以实际 `l2_code` 为准）；
  - 帮助回答：
    - 哪些行业在上涨时放量、在下跌时缩量 → 主线 / 伪主线；
    - 行业成交占比趋势 → 板块轮动的强弱与持续性；
    - 同时还可与指数收益结合做“行业背离”研究。

---

## 8 指数技术与波动率（index_factor_pro）

### 8.1 IndexFactorProFetcher（原始指数因子）

- **数据来源**
  - `tushare.index_factor_pro`：各类指数的价格、量价与技术因子。

- **主要逻辑**
  - 对一组核心指数（`CORE_INDEXES`）或风格指数（`STYLE_INDEXES`）：
    - 按 `ts_code` + `trade_date` 拉取选定指标组（趋势/动量/波动/量价/情绪/趋势强度）；
    - 转为宽表，列名统一为 `<别名>_<原始字段>`（如 `HS300_ma_bfq_20`）。

- **用途**
  - 作为其他指数特征 Fetcher 的“数据源层”，避免重复 SQL；
  - 也可直接用作指数技术因子的原始输入。

### 8.2 IndexTrend / Momentum / Volatility / Sentiment Features

- **数据来源**  
  - 均来自 `tushare.index_factor_pro`。

- **IndexTrendFeaturesFetcher**
  - 价格相对均线偏离度（如 `HS300_price_to_MA20`）；
  - 均线斜率（`MA20/60/250_slope_20d`）；
  - 价格在 250 日高低区间位置（`price_position_250d`）。

- **IndexMomentumFeaturesFetcher**
  - RSI、MACD、KDJ 的数值、Z-Score、超买超卖信号；
  - 多周期收益率（5/10/20/60 日）、收益 Z-Score；
  - 价格相对布林带位置与突破信号；
  - 下行波动率等。

- **IndexVolatilityFeaturesFetcher**
  - 各窗口历史波动率（HV_20/60/120d）；
  - ATR 与 ATR% 及其 Z-Score；
  - 布林带宽度与日内波动，以及下行波动率。

- **IndexSentimentFeaturesFetcher**
  - PSY、CCI、WR 等情绪类技术指标及其 Z-Score；
  - 连续涨跌天数、顶部/底部天数；
  - 20 日收益的偏度和峰度。

- **IndexVolatilityFetcher**
  - 用 `close` 和 `pct_change` 直接计算 20/60/252 日实现波动率及 1 年分位百分位；
  - 补充更“简洁”的波动率视图。

- **IndexBollSignals / IndexMA120Distance**
  - 布林带上/下轨突破计数；
  - 指数相对 MA120 的距离。

- **择时含义**
  - 这些指标从“单指数路径”刻画趋势、动量与波动环境；
  - 与宽度/截面/资金流组合，可构建完整的“价-量-情绪”画面。

### 8.3 IndexDivergenceFeaturesFetcher（指数背离特征）

- **数据来源**
  - `tushare.index_factor_pro`：`close`, `pct_change`, `rsi_bfq_6`, `macd_bfq`

- **主要逻辑**
  - 对每个核心指数：
    - 在窗口 N（当前实现 20、60 日）内，计算价格与指标的 OLS 斜率：
      - `Slope_Price = rolling_slope(close, N)`  
      - `Slope_RSI = rolling_slope(RSI6, N)`  
      - `Slope_MACD = rolling_slope(macd_bfq, N)`
    - 定义背离分数：
      - `RSI_DivScore_N = Slope_RSI - Slope_Price`
      - `MACD_DivScore_N = Slope_MACD - Slope_Price`
    - 对 DivScore 做 252 日滚动 Z-Score。

- **输出示例**
  - `HS300_RSI6_DivScore_20d`, `HS300_RSI6_DivScore_20d_zscore`
  - `HS300_MACD_DivScore_60d`, `HS300_MACD_DivScore_60d_zscore`

- **择时含义**
  - 将“背离”从离散事件变成连续状态：
    - 价格斜率向下、指标斜率向上 → 看涨背离（DivScore 显著为正）；
    - 价格斜率向上、指标斜率向下 → 看跌背离（DivScore 显著为负）。
  - 非常适合做“趋势内反转”或“趋势衰竭”的连续监控信号。

---

## 9 风格与行业指标

### 9.1 StyleIndexReturn / StyleMomentum（风格收益与相对强弱）

- **数据来源**  
  - `tushare.index_factor_pro`：风格指数价格，如 HS300_VAL/GRO、DIV、LV100 等。

- **主要逻辑**
  - `StyleIndexReturnFetcher`：
    - 将各风格指数转为收益率序列（1/5/20/60 日）；
    - 列名为 `<STYLE_ALIAS>_Return_<Nd>`。
  - `StyleMomentumFetcher`：
    - 针对关键风格（大盘 vs 小盘、价值 vs 成长、红利 vs 基准）计算收益差；
    - 如 `Large_Small_Mom_20D = HS300_20D_return - ZZ1000_20D_return`。

- **择时含义**
  - 风格收益 + 风格动量为“风格轮动策略”提供基础；
  - 与 ETF 流向、行业成交结构结合，可以识别市场当前偏好的“风格主线”。

### 9.2 IndustryReturn / IndustryBreadth（申万一级行业）

- **数据来源**  
  - `tushare.index_swdaily`：申万行业指数日行情  
  - `tushare.index_swmember`：申万行业代码映射（此处使用 l1_code）

- **主要逻辑**
  - `IndustryReturnFetcher`：
    - 对所有有效的申万一级行业指数，计算日收益率（宽表形式）。
  - `IndustryBreadthFetcher`：
    - 对行业收益矩阵按日聚合，统计：
      - 上涨行业占比、强势/弱势行业占比；
      - 行业收益标准差与偏度；
      - 5 日滚动上涨行业占比。

- **择时含义**
  - 行业收益矩阵直接支持行业轮动模型、行业多空组合；
  - 行业宽度指标衡量“行情扩散程度”，集中于少数行业时，中长期风格风险加大。

### 9.3 MarketIndustryFlow（申万二级行业成交结构）  

> 已在第 6.2 节详细介绍，这里只强调：它是“行业 × 涨跌 × 成交额”的截面版本，是行业维度资金流与情绪的核心模块。

---

## 10 期权与波动率指标

### 10.1 PCRFetcher（ETF 期权 Put/Call Ratio）

- **数据来源**
  - `tushare.option_basic`：ETF 期权基本信息（仅 SSE/SZSE，`opt_code`, `call_put` 等）
  - `tushare.option_daily`：ETF 期权日行情（`amount`, `oi`）

- **主要逻辑**
  - 识别 ETF 期权标的（50ETF、300ETF、500ETF、科创 50、创业板等）；
  - 对每个标的及全市场：
    - 分别按 `call_put` 聚合成交额与持仓量；
    - 计算：
      - `PCR_Turnover = amount_P / amount_C`
      - `PCR_OI = oi_P / oi_C`
    - 对全市场 PCR 做滚动 Z-Score、分位数、周内极值等。

- **择时含义**
  - 高 PCR_OI / PCR_Turnover：通常代表保护/看空需求强，适合“情绪底”或反转信号研究；
  - 低 PCR：多头乐观，可能对应风险偏好过高。

### 10.2 OptionIV / IVTermStructure（隐含波动率与期限结构）

- **数据来源**
  - `tushare.option_daily`、`tushare.option_basic`
  - `tushare.fund_daily`（ETF 价格）
  - `tushare.macro_shibor`（无风险利率）

- **主要逻辑**
  - `OptionIVFetcher`：
    - 选取近月/次近月平值期权，使用 Black-Scholes 反推 IV（若无 scipy 则使用 Proxy）；
    - 计算：
      - 平值、Call、Put IV 及其加权平均；
      - 波动率偏斜（Put - Call）；
      - 5 日变化、20 日均值与分位数。
  - `IVTermStructureFetcher`：
    - 按到期月份聚合 Call 期权平均价与行权价；
    - 构造近月/远月 IV 代理，计算期限结构斜率与变化。

- **择时含义**
  - 期权隐含波动率是“未来不确定性”的直接报价；
  - 在股指处于高位、IV 被压得很低时→潜在“平静后风暴”，在底部高 IV 时→风险补偿已经释放；
  - 期限结构由正转负常见于风险事件前后。

---

## 11 分析师预期指标

### 11.1 AnalystRevision（盈利预期修正情绪）

- **数据来源**
  - `tushare.stock_report_rc`：分析师研报（盈利预测、评级等）

- **主要逻辑**
  - 仅使用 Q4 年度预测，且只保留 **forecast_year = report_year + 1**（下一财年）；
  - 在 `[end_date - 2 年, end_date]` 区间内抓取数据，保证回测时窗口相对 `end_date` 而不是 `CURRENT_DATE`；
  - 按 `report_date` 聚合：
    - 统计总报告数、覆盖股票数、机构数；
    - 将评级映射为统一类别（buy/overweight/neutral/underweight/sell），计算正向和负向评级占比；
    - 构造净情绪 `Rating_Sentiment` 及其滚动均值和 5 日变化。

- **择时含义**
  - 捕捉“卖方对下一年盈利预期”的情绪方向；
  - 在市场底部附近，常见 EPS 预测下调趋缓甚至转为上调；
  - 可与一致预期 EPS 水平（下文）结合使用，区分“预期恢复 vs 预期过度乐观”。

### 11.2 ConsensusEPS（一致预期 EPS 水平与变化）

- **数据来源**
  - 同样是 `tushare.stock_report_rc`。

- **主要逻辑**
  - 在 `[end_date - 1 年, end_date]` 取 Q4、FY+1 的报告；
  - 对每只股票、每天、每个季度，只保留最新一份 EPS 预测；
  - 按天聚合：
    - EPS 中位数 / 均值 / 标准差；
    - 净利润中位数 / 均值；
    - 覆盖股票数量；
  - 对 EPS 中位数计算 5 日 / 20 日变化率，并记录连续上调的“streak”。

- **择时含义**
  - 高度概括的“全市场盈利预期路径”；
  - 中长期底部往往伴随 EPS 预期从下调转为上调；
  - 与估值、资金流、情绪组合使用，可识别“基本面改善 vs 纯情绪反弹”。

### 11.3 RatingMomentum（评级动量与活跃度）

- **数据来源**
  - `tushare.stock_report_rc`。

- **主要逻辑**
  - 在 `[end_date - 1 年, end_date]` 取有评级的研报；
  - 用统一评分映射将各种评级文本标准化为数值（buy=2, overweight=1, neutral=0, underweight=-1, sell=-2）；
  - 按天聚合：
    - 评级得分总和/均值/数量；
    - 标准化得分；
    - 5 日 / 20 日均值及其差值（动量）；
    - 报告数量的 5 日均值与变化。

- **择时含义**
  - 反映卖方整体站队的“速度”：近几周变得更偏多还是更偏空；
  - 活跃度也很关键：极端行情时，报告量会明显放大或收缩。

---

## 12 新增特征模块

### 12.1 FuturesPositionAdvancedFetcher（期货持仓深化特征）

- **数据来源**
  - `tushare.future_holding`：股指期货会员持仓数据

- **主要逻辑**
  - 基于 IF/IC/IH/IM 的会员持仓数据，计算高级持仓指标：
  - 席位集中度：
    - `Top5_Long_Conc`：前 5 席位多头持仓占比
    - `Top5_Short_Conc`：前 5 席位空头持仓占比
    - `Top10_Long_Conc`：前 10 席位多头持仓占比
    - `Top5_Long_Conc_Chg5D`：集中度 5 日变化
  - 主力/散户分层：
    - `Top5_NetLong`：头部席位（Top5）净多空
    - `Bottom5_NetLong`：尾部席位（Bottom5）净多空
    - `MainRetail_Divergence`：主力散户分歧度（Top5 - Bottom5）
    - `MainRetail_Div_ZScore`：分歧度 Z-Score
  - 净多空趋势特征：
    - `NetLong_ZScore`：净多空 60 日滚动 Z-Score
    - `NetLong_Pctl`：净多空 252 日滚动分位数
    - `ZScore_Chg1D/Chg5D`：Z-Score 变化率（趋势方向）
    - `ZScore_Accel`：Z-Score 加速度（趋势强度变化）
    - `ZScore_EMA10`：Z-Score 平滑值
  - 拐点检测：
    - `ZScore_Extreme_High/Low`：Z-Score 极值信号（>2 或 <-2）
    - `Reversal_From_High/Low`：反转信号（从极值区域回归）
    - `Trend_Strength_3D`：3 日趋势强度

- **输出示例**
  - `IF_Top5_Long_Conc`, `IF_MainRetail_Divergence`, `IF_NetLong_ZScore`
  - `IC_ZScore_Accel`, `IC_Reversal_From_Low`, `IM_Trend_Strength_3D`

- **择时含义**
  - 席位集中度上升 → 主力资金集中，可能预示大行情；
  - 主力散户分歧度扩大 → 市场分歧加剧，关注方向选择；
  - Z-Score 极值 + 反转信号 → 情绪极端后的拐点识别；
  - 趋势强度与加速度 → 判断当前趋势的持续性。

### 12.2 MarketTechnicalFetcher（横截面技术特征）

- **数据来源**
  - `tushare.stock_factor_pro`：个股价格、成交量、技术指标

- **主要逻辑**
  - 基于全市场个股数据，计算横截面技术特征聚合：
  - 动量特征：
    - `Mom_5D/10D/20D/60D_Median`：各周期动量中位数
    - `Mom_20D_Spread`：动量 IQR（分化程度）
    - `Mom_20D_Dispersion`：动量标准差
    - `Mom_5D/20D/60D_Pos_Ratio`：正动量股票比例
    - `Strong_Mom_Ratio`：强动量股票比例（20日涨幅>10%）
    - `Weak_Mom_Ratio`：弱动量股票比例（20日跌幅>10%）
    - `Mom_Strength_Diff`：强弱动量差
  - 波动特征：
    - `Vol_20D/60D_Median`：波动率中位数
    - `Vol_20D_Q75/Mean`：波动率分布
    - `High_Vol_Ratio`：高波动股票比例（年化>50%）
    - `Low_Vol_Ratio`：低波动股票比例（年化<20%）
    - `Vol_Ratio_20_60`：短期/长期波动率比
  - 成交活跃度：
    - `Vol_Ratio_5D/20D_Median`：量比中位数
    - `Vol_Expand_Ratio`：放量股票比例（量比>1.5）
    - `Vol_Shrink_Ratio`：缩量股票比例（量比<0.7）
    - `Vol_Activity_Diff`：放量缩量差
  - 价量背离：
    - `Price_Up_Vol_Down_Ratio`：价涨量缩比例
    - `Price_Down_Vol_Up_Ratio`：价跌量增比例
    - `Vol_Price_Aligned_Ratio`：量价同向比例
    - `Divergence_Intensity`：背离强度

- **输出示例**
  - `Mom_20D_Median`, `Mom_20D_Pos_Ratio_ZScore`, `Vol_20D_Median_Pctl`
  - `Vol_Activity_Diff`, `Divergence_Intensity_ZScore`

- **择时含义**
  - 动量中位数 + 正动量比例 → 市场整体趋势强度；
  - 动量分化程度 → 市场一致性，分化大时风格轮动加剧；
  - 波动率变化 → 风险环境，短期/长期比上升预示波动加剧；
  - 价量背离强度 → 市场健康度，背离多时趋势可能衰竭。

### 12.3 加速度特征（Acceleration Features）

加速度特征用于捕捉指标变化的"二阶导数"，即变化速度的变化，适合识别趋势拐点和动量衰竭。

#### FuturesBasisAccelerationFetcher

- **数据来源**
  - `tushare.future_daily`：股指期货行情
  - `tushare.index_factor_pro`：现货指数价格

- **主要逻辑**
  - 计算 IF/IC/IM 基差的加速度特征：
    - `Basis_Accel`：基差加速度（短期斜率 - 长期斜率）
    - `Basis_EMA_10`：基差 10 日 EMA
    - `Basis_ZScore`：基差 60 日 Z-Score
    - `Basis_Pctl`：基差 252 日分位数

- **择时含义**
  - 正加速度：基差扩大加速（贴水加深或升水扩大）；
  - 负加速度：基差收敛加速，可能预示期现套利机会或情绪变化。

#### VolatilityAccelerationFetcher

- **数据来源**
  - `tushare.index_factor_pro`：指数波动率数据

- **主要逻辑**
  - 计算核心指数波动率的加速度特征：
    - 波动率变化速度
    - 波动率加速度
    - 波动率趋势强度

- **择时含义**
  - 波动率加速上升 → 风险事件可能加剧；
  - 波动率加速下降 → 市场趋于平静，可能酝酿新行情。

#### StyleAccelerationFetcher

- **数据来源**
  - `tushare.index_factor_pro`：风格指数数据

- **主要逻辑**
  - 计算风格指数收益的加速度特征：
    - 风格动量加速度
    - 风格轮动速度变化

- **择时含义**
  - 风格加速度变化 → 风格轮动拐点识别；
  - 与风格动量结合使用，判断风格趋势的持续性。

#### IndexAccelerationFeaturesFetcher

- **数据来源**
  - `tushare.index_factor_pro`：核心指数数据

- **主要逻辑**
  - 计算核心指数价格/技术指标的加速度特征：
    - 价格加速度
    - RSI/MACD 加速度
    - 趋势强度变化

- **择时含义**
  - 价格加速度 → 趋势强度变化，加速度转负可能预示趋势衰竭；
  - 技术指标加速度 → 动量/情绪变化的二阶信号。

---

## 13 使用与扩展建议

- **多层融合视角**  
  - 估值（Valuation/IndexFundamental）提供慢变量背景；
  - 技术/波动（IndexTrend/Momentum/Volatility/Divergence）描述价格路径；
  - 截面宽度与成交结构（MarketReturn/Turnover/IndustryFlow 等）刻画“行情扩散与资金偏好”；
  - 两融与 ETF 流向反映杠杆与偏好风险资产的资本流；
  - 分析师预期则提供“盈利故事”的外生信息。

- **对 A 股择时的帮助**
  - 短期（1–20 日）：更多依赖宽度、情绪、成交结构、ETF 流向、背离与波动环境、加速度特征；
  - 中期（1–6 个月）：结合估值、赢利预期修正、风格/行业轮动、跨市场情绪（期权、期货）、期货持仓深化；
  - 长期（>6 个月）：以估值、ROE/PEG、融资占比、宏观利率为主。

---

---

## 14 修复记录

### 2025-12-05 数据库 Schema 适配修复

本次修复解决了 12 个 Fetcher 与数据库实际 Schema 不匹配的问题。

| Fetcher | 问题 | 修复方案 |
|---------|------|----------|
| `margin_detail` | `rqchl` 字段不存在 | 移除该字段，直接使用 `rqmcl` |
| `money_flow` | `net_mf_amount_lg/elg` 字段不存在 | 移除这些字段，仅使用 `net_mf_amount` |
| `etf_flow` | `fund_etf_basic` 无 `delist_date` 字段 | 改用 `status` 字段判断存续（L=上市，D=退市） |
| `index_factor_pro` | `ma_bfq_120` 字段不存在 | 从指标列表中移除 |
| `option_iv` | Decimal 类型算术运算错误 | 使用 `pd.to_numeric()` 转换；修复重复 `set_index` |
| `index_fundamental` | Decimal 类型转换 | 添加 `pd.to_numeric()` 转换 |
| `index_roe` | SQL 只返回每个指数 1 行数据 | 修复 SQL，使用 JOIN 获取所有成分股权重 |
| `index_peg` | 同上 | 同上 |
| `limit_features` | SQL `%ST%` 在 f-string 中转义错误 | 改用 `%%ST%%` |
| `market_technical` | PostgreSQL 不允许在同一 SELECT 中引用别名 | 使用嵌套 CTE，先定义 `volume` 再在外层使用 |

### 2025-12-08 新增 Fetcher 与数据优化

**新增 4 个 Fetcher（基于新探索的数据表）：**

| Fetcher | 数据表 | 功能 |
|---------|--------|------|
| `DragonTigerFetcher` | `tushare.stock_toplist` | 龙虎榜汇总：上榜股票数、买卖金额、净买入 |
| `DragonTigerInstFetcher` | `tushare.stock_topinst` | 龙虎榜机构明细：机构 vs 游资净买入 |
| `BlockTradeFetcher` | `tushare.stock_blocktrade` | 大宗交易：折溢价分布、机构动向 |

**优化 `LimitUpDownFeaturesFetcher`：**
- 改用 `tushare.stock_st` 表精确识别 ST 股票，替代原有的名称匹配 `%ST%`

**修复日期范围限制（数据量大幅增加）：**

| Fetcher | 修复前 | 修复后 | 原因 |
|---------|--------|--------|------|
| `analyst_revision` | 700 行 | 5,685 行 | 移除 `end_date - 2 years` 限制 |
| `consensus_eps` | 351 行 | 5,685 行 | 移除 `end_date - 1 year` 限制 |
| `rating_momentum` | 351 行 | 5,708 行 | 移除 `end_date - 1 year` 限制 |
| `option_iv` | 242 行 | 2,630 行 | 移除 `CURRENT_DATE - 1 year` 限制 |
| `iv_term_structure` | 124 行 | 2,631 行 | 移除 `CURRENT_DATE - 6 months` 限制 |

**删除 2 个 Fetcher（数据源时间范围过短）：**
- `LimitUpReasonFetcher` / `HotTopicTrackerFetcher`：数据源 `akshare.stock_limitup_reason` 仅从 2022-11-28 开始

### 测试验证

- 全量数据更新：2007-01-01 至 2025-12-08
- 测试结果：59/59 成功
- 数据文件：56 个 daily + 11 个 weekly + 5 个 monthly

---

*本文件为手工维护的说明文档，反映当前代码与流水线设计。若以后增删 Fetcher，应同步更新此处的描述与用途。*
