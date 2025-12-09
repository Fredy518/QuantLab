# PostgreSQL 数据库探索总结

> 数据库: alphadb | 更新时间: 2025-12-05

## 📊 Schema 概览

| Schema | 用途 |
|--------|------|
| `tushare` | 主数据源，包含股票、指数、期货、期权、宏观等全量数据 |
| `akshare` | 补充数据源（涨停原因、债券利率等） |
| `ifind` | 基金市场数据 |
| `pgs_factors` | 因子数据（G因子、P因子、财务数据PIT） |
| `pytdx` | 通达信日线数据 |
| `public` | 系统表（任务状态） |

---

## 🗂️ tushare Schema 完整表清单

### 按数据量排序

| 表名 | 大小 | 估计行数 | 说明 |
|------|------|----------|------|
| `stock_factor_pro` | 14 GB | 26,000,000+ | 个股日频因子（含技术指标） |
| `index_factor_pro` | 8.9 GB | 200,000+ | 指数日频因子（含技术指标） |
| `index_weight` | 4.7 GB | 5,000,000+ | 指数成分股权重 |
| `stock_moneyflow` | 3.4 GB | 9,000,000+ | 个股资金流向 |
| `stock_margindetail` | 1.4 GB | 4,000,000+ | 个股融资融券明细 |
| `future_holding` | 1.1 GB | 3,000,000+ | 期货持仓数据 |
| `stock_chips` | 1.0 GB | 3,000,000+ | 筹码分布 |
| `option_daily` | 900 MB | 2,500,000+ | 期权日行情 |
| `stock_limitlist` | 100 MB | 350,000+ | 涨跌停统计 |
| `cbond_share` | 80 MB | 200,000+ | 可转债转股数据 |
| `fina_express` | 70 MB | 150,000+ | 业绩快报 |
| `stock_dividend` | 50 MB | 100,000+ | 分红送股 |
| `index_swdaily` | 40 MB | 100,000+ | 申万行业指数日行情 |
| `index_cidaily` | 35 MB | 80,000+ | 中信行业指数日行情 |
| `future_daily` | 30 MB | 80,000+ | 期货日行情 |
| `index_dailybasic` | 25 MB | 60,000+ | 指数基本面（PE/PB/换手率） |
| `stock_margin` | 15 MB | 11,000+ | 融资融券汇总（交易所级别） |
| `macro_shibor` | 1 MB | 4,700+ | SHIBOR利率 |
| `macro_hibor` | 1 MB | 4,000+ | HIBOR利率 |

---

## 📈 核心数据表详解

### 1. 指数因子表 `tushare.index_factor_pro`

**用途**: 指数级别的日频因子，包含 OHLCV + 丰富技术指标

**覆盖的主要指数**:

| 指数代码 | 名称 | 起始日期 | 结束日期 |
|---------|------|---------|---------|
| 000001.SH | 上证综指 | 2000-01-04 | 2025-12-04 |
| 000300.SH | 沪深300 | 2005-01-04 | 2025-12-04 |
| 000905.SH | 中证500 | 2005-01-04 | 2025-12-04 |
| 000985.CSI | 中证全指 | 2005-01-04 | 2025-12-04 |
| 399006.SZ | 创业板指 | 2010-06-01 | 2025-12-04 |
| 000016.SH | 上证50 | 2004-01-02 | 2025-12-04 |

**关键字段**:

- 基础行情: `open, high, low, close, volume, amount, pre_close, change, pct_change`
- 均线系列: `ma_bfq_5/10/20/30/60/90/250`, `ema_bfq_5/10/20/30/60/90/250`
- MACD: `macd_bfq, macd_dif_bfq, macd_dea_bfq`
- KDJ: `kdj_bfq, kdj_k_bfq, kdj_d_bfq, kdj_j_bfq`
- RSI: `rsi_bfq_6/12/24`
- 布林带: `boll_upper_bfq, boll_mid_bfq, boll_lower_bfq`
- 其他: `cci_bfq, atr_bfq, obv_bfq, mfi_bfq, roc_bfq, psy_bfq, vr_bfq, wr_bfq, dmi_*`
- 连续统计: `updays, downdays, topdays, lowdays`

---

### 2. 个股因子表 `tushare.stock_factor_pro`

**用途**: 个股日频因子，用于计算截面聚合特征

**数据范围**: 2005-01-04 ~ 2025-12-04, 覆盖 5992 只股票

**关键字段**:

- 行情 (含复权): `open/high/low/close, open_hfq/high_hfq/low_hfq/close_hfq`
- 涨跌幅: `pct_chg, change`
- 成交: `volume, amount, turnover_rate, turnover_rate_f, volume_ratio`
- 估值: `pe, pe_ttm, pb, ps, ps_ttm, dv_ratio, dv_ttm`
- 市值: `total_mv, circ_mv, total_share, float_share, free_share`
- 技术指标 (后复权): 与 index_factor_pro 类似的 `*_hfq` 系列
- 连续统计: `updays, downdays, topdays, lowdays`

---

### 3. 资金流向表 `tushare.stock_moneyflow`

**用途**: 个股资金流向，可用于计算市场整体资金流特征

**数据范围**: 2010-01-04 ~ 2025-12-04, 覆盖 5810 只股票

**关键字段**:

- 小单: `buy_sm_vol/amount, sell_sm_vol/amount`
- 中单: `buy_md_vol/amount, sell_md_vol/amount`
- 大单: `buy_lg_vol/amount, sell_lg_vol/amount`
- 特大单: `buy_elg_vol/amount, sell_elg_vol/amount`
- 净流入: `net_mf_vol, net_mf_amount`

---

### 4. 涨跌停表 `tushare.stock_limitlist`

**用途**: 涨跌停统计，用于计算市场情绪特征

**数据范围**: 2007-01-04 ~ 2025-12-04, 共 350,330 条记录

**关键字段**:

- `ts_code, trade_date, name, industry`
- `close, pct_chg, amount, float_mv, total_mv`
- `first_time, last_time` - 首次/最后封板时间
- `open_times` - 打开次数
- `limit_times` - 连板天数
- `limit` - 涨停/跌停标识 (U/D)

---

### 5. 融资融券表

#### 5.1 个股明细 `tushare.stock_margindetail`

**关键字段**:

- `rzye` - 融资余额
- `rqye` - 融券余额
- `rzmre` - 融资买入额
- `rqyl` - 融券余量
- `rzche` - 融资偿还额
- `rqmcl` - 融券卖出量
- `rzrqye` - 融资融券余额

#### 5.2 交易所汇总 `tushare.stock_margin`

**数据范围**: 2010-03-31 ~ 2025-12-03

**关键字段**:

- `exchange_id` - 交易所 (SSE/SZSE/BSE)
- `rzye, rzmre, rzche` - 融资系列
- `rqye, rqmcl, rqyl` - 融券系列
- `rzrqye` - 融资融券余额合计

---

### 6. 指数基本面 `tushare.index_dailybasic`

**数据范围**: 2004-01-02 ~ 2025-12-04

**关键字段**:

- `total_mv, float_mv` - 总市值/流通市值
- `total_share, float_share, free_share` - 股本结构
- `pe, pe_ttm, pb` - 估值指标
- `turnover_rate, turnover_rate_f` - 换手率

---

### 7. 指数成分权重 `tushare.index_weight`

**用途**: 指数成分股权重，用于加权聚合

**覆盖情况**:

| 指数代码 | 起始日期 | 日期数 | 成分股数 |
|---------|---------|-------|---------|
| 000300.SH | 2016-01-29 | 193 | 622 |
| 000905.SH | 2008-01-31 | 589 | 1710 |
| 000985.CSI | 2012-10-31 | 21 | 5519 |
| 399006.SZ | 2010-06-30 | 188 | 338 |

---

### 8. 宏观利率表 `tushare.macro_shibor`

**数据范围**: 2006-10-08 ~ 2025-12-04

**关键字段**:

- `on` - 隔夜
- `1w, 2w, 1m, 3m, 6m, 9m, 12m` - 各期限利率

---

### 9. 申万行业指数 `tushare.index_swdaily`

**用途**: 申万行业指数日行情

**关键字段**:

- `ts_code, name`
- `open, high, low, close, pct_change`
- `volume, amount`
- `pe, pb, float_mv, total_mv`

---

### 10. 中信行业指数 `tushare.index_cidaily`

**数据范围**: 2010-01-04 ~ 2025-12-04 (629个交易日)

**关键字段**:

- `ts_code` - 中信行业代码 (CI005xxx.CI)
- `open, high, low, close, pct_change`
- `volume, amount`

---

### 11. 筹码分布 `tushare.stock_chips`

**用途**: 个股筹码分布

**关键字段**:

- `his_low, his_high` - 历史最低/最高
- `cost_5pct/15pct/50pct/85pct/95pct` - 分位成本
- `weight_avg` - 加权平均成本
- `winner_rate` - 获利比例

---

### 12. 期货持仓 `tushare.future_holding`

**用途**: 期货持仓数据（含股指期货）

**关键字段**:

- `symbol, broker, exchange`
- `volume, vol_chg` - 成交量/变化
- `long_hld, long_chg` - 多头持仓/变化
- `short_hld, short_chg` - 空头持仓/变化

---

### 13. 期货日行情 `tushare.future_daily`

**数据范围**: 2010-04-16 ~ 2025-12-04

**关键字段**:

- `ts_code, trade_date`
- `pre_close, pre_settle` - 前收盘/前结算
- `open, high, low, close, settle` - OHLC + 结算价
- `volume, amount, oi, oi_chg` - 成交量/金额/持仓量/持仓变化

---

### 14. 期权日行情 `tushare.option_daily`

**用途**: 期权行情，可计算 VIX 类波动率指标

**关键字段**:

- `pre_settle, settle` - 结算价
- `open, high, low, close`
- `volume, amount, oi` - 成交量/金额/持仓量

---

### 15. 可转债相关表

#### 15.1 基本信息 `tushare.cbond_basic`

- 债券基本信息、转股条款、赎回/回售条款

#### 15.2 转股数据 `tushare.cbond_share`

- 转股价格、转股比例、剩余规模

#### 15.3 赎回公告 `tushare.cbond_call`

- 强赎公告、赎回价格、赎回日期

#### 15.4 发行信息 `tushare.cbond_issue`

- 发行规模、网上/网下申购、中签率

#### 15.5 票面利率 `tushare.cbond_rate`

- 各期票面利率

---

### 16. 基金相关表

#### 16.1 基金基本信息 `tushare.fund_basic`

- 基金代码、名称、管理人、托管人、类型

#### 16.2 ETF基本信息 `tushare.fund_etf_basic`

- ETF代码、跟踪指数、管理费率

#### 16.3 ETF跟踪指数 `tushare.fund_etf_index`

- 指数名称、发布方、基准日期

#### 16.4 基金分红 `tushare.fund_dividend`

- 分红公告、除息日、派息金额

---

### 17. 股票基础信息表

#### 17.1 股票基本信息 `tushare.stock_basic`

- `ts_code, symbol, name, area, industry`
- `market, exchange, list_status, list_date`
- `act_name, act_ent_type` - 实控人、企业类型

#### 17.2 股票更名记录 `tushare.stock_namechange`

- 历史名称变更记录

#### 17.3 代码映射 `tushare.stock_code_mapping`

- 新旧代码映射（北交所代码变更）

#### 17.4 AH股比价 `tushare.stock_ahcomparison`

**数据范围**: 2025-08-12 ~ 2025-12-04

- AH溢价率、比价

---

### 18. 行业分类表

#### 18.1 申万行业成分 `tushare.index_swmember`

- 三级行业分类、成分股、调入调出日期

#### 18.2 中信行业成分 `tushare.index_cimember`

- 三级行业分类、成分股、调入调出日期

---

### 19. 概念板块表

#### 19.1 同花顺概念 `tushare.stock_thsindex`

- 概念板块代码、名称、成分股数量

#### 19.2 开盘啦概念 `tushare.stock_kplconcept`

**数据范围**: 2024-10-14 ~ 2025-12-04

- 概念涨停数、上涨数

#### 19.3 开盘啦概念成分 `tushare.stock_kplmember`

- 概念成分股映射

#### 19.4 东财概念 `tushare.stock_dcindex`

**数据范围**: 2024-12-20 ~ 2025-12-04

- 概念领涨股、涨跌幅、上涨/下跌家数

---

### 20. 宏观经济表

#### 20.1 货币供应 `tushare.macro_cn_m`

- M0/M1/M2 及同比/环比

#### 20.2 CPI `tushare.macro_cpi`

- 全国/城镇/农村 CPI

#### 20.3 社会融资 `tushare.macro_sf_month`

- 社融增量、存量

#### 20.4 HIBOR `tushare.macro_hibor`

- 香港银行间拆借利率

---

### 21. 其他表

#### 21.1 交易日历 `tushare.others_calendar`

- 各交易所交易日历

#### 21.2 业绩快报 `tushare.fina_express`

- 营收、净利润、ROE、EPS

#### 21.3 分红送股 `tushare.stock_dividend`

- 送股、转增、派息

#### 21.4 指数基本信息 `tushare.index_basic`

- 指数代码、名称、发布方、基准日

#### 21.5 期货基本信息 `tushare.future_basic`

- 合约代码、乘数、交易单位

---

## 🗂️ 其他 Schema 数据表

### akshare Schema

| 表名 | 大小 | 说明 |
|------|------|------|
| `stock_limitup_reason` | 50 MB | 涨停原因分析 |
| `macro_bond_rate` | 7.7 MB | 中美国债收益率 |
| `stock_basic` | 1.5 MB | 股票基本信息 |

---

## 📊 akshare Schema 详解

### 1. 国债收益率 `akshare.macro_bond_rate`

**用途**: 中美国债收益率曲线，用于计算期限利差、中美利差等宏观指标

**数据范围**:

| 国家 | 起始日期 | 结束日期 | 记录数 |
|------|---------|---------|--------|
| US (美国) | 1990-12-19 | 2025-12-03 | 33,912 |
| CN (中国) | 2002-01-04 | 2025-12-04 | 23,908 |

**期限覆盖**: `2y, 5y, 10y, 30y`

**字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | date | 日期 |
| `country` | varchar | 国家代码 (CN/US) |
| `term` | varchar | 期限 (2y/5y/10y/30y) |
| `yield` | numeric | 收益率 (%) |

**最新数据示例 (2025-12-04)**:

| 国家 | 2Y | 5Y | 10Y | 30Y |
|------|-----|-----|------|------|
| CN | 1.41% | 1.65% | 1.87% | 2.28% |
| US | 3.49% | 3.62% | 4.06% | 4.73% |

**可计算指标**:

- 期限利差: `10y - 2y` (收益率曲线斜率)
- 中美利差: `CN_10y - US_10y` (跨境资金流动指标)
- 超长端利差: `30y - 10y`

---

### 2. 涨停原因 `akshare.stock_limitup_reason`

**用途**: 每日涨停股票的涨停原因分析，用于市场情绪和热点追踪

**数据范围**: 2022-11-28 ~ 2025-12-04, 共 48,799 条记录

**字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| `trade_date` | date | 交易日期 |
| `ts_code` | varchar | 股票代码 |
| `name` | varchar | 股票名称 |
| `reason` | text | 涨停原因标签（多个用+连接） |
| `reason_detail` | text | 涨停原因详细说明 |

**涨停原因分布 (TOP 20)**:

| 涨停原因 | 出现次数 |
|---------|---------|
| ST板块 | 1,096 |
| 成交量创历史新高+超500只个股涨停 | 527 |
| 市场超500股涨停 | 293 |
| 小盘股 | 291 |
| ST板块+预重整 | 126 |
| ST板块+重整 | 113 |
| ST板块+增持 | 66 |
| 超500股涨停 | 64 |
| 证券+国企 | 32 |
| 房地产+北京国资 | 20 |
| 减肥药+创新药 | 19 |
| 证券+互联网金融 | 18 |

**每日涨停数量统计 (近期)**:

| 日期 | 涨停数 |
|------|--------|
| 2025-12-04 | 83 |
| 2025-12-03 | 54 |
| 2025-12-02 | 54 |
| 2025-12-01 | 76 |
| 2025-11-28 | 81 |
| 2025-11-17 | 100 |
| 2025-11-13 | 104 |

**可计算指标**:

- 每日涨停家数
- 热点板块追踪（reason 字段解析）
- ST板块涨停占比
- 连板股统计

---

### 3. 股票基本信息 `akshare.stock_basic`

**用途**: 股票代码映射表

**记录数**: 5,519 只股票

**字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| `stockid` | int | 内部ID |
| `code` | varchar | 股票代码 (6位) |
| `name` | varchar | 股票名称 |
| `ts_code` | varchar | Tushare格式代码 |
| `market` | varchar | 市场 (SH/SZ) |
| `exchange` | varchar | 交易所名称 |

### ifind Schema

| 表名 | 大小 | 说明 |
|------|------|------|
| `fund_market_look` | 61 MB | 基金市场观察 |

### pgs_factors Schema

| 表名 | 大小 | 说明 |
|------|------|------|
| `p_factor` | 1.8 GB | P因子 |
| `g_factor` | 1.5 GB | G因子 |
| `pit_industry_classification` | 498 MB | PIT行业分类 |
| `pit_income_quarterly` | 200 MB | PIT季度利润表 |
| `pit_financial_indicators` | 170 MB | PIT财务指标 |
| `pit_balance_quarterly` | 129 MB | PIT季度资产负债表 |

### pytdx Schema

| 表名 | 大小 | 说明 |
|------|------|------|
| `stock_daily` | 775 MB | 通达信日线数据 |

---

## 🎯 特征扩展规划

### 第一优先级：直接使用 index_factor_pro

1. **趋势类**: MA/EMA 多周期组合、MACD 信号、价格位置
2. **动量类**: RSI、KDJ、ROC、MTM
3. **波动类**: ATR、布林带宽度、价格振幅
4. **量价类**: OBV、VR、MFI
5. **情绪类**: PSY、连续涨跌天数

### 第二优先级：截面聚合 (stock_factor_pro)

1. **涨跌分布**: 上涨/下跌/涨停/跌停家数及比例
2. **估值分布**: PE/PB 中位数、分位数
3. **换手率分布**: 市场整体换手、高换手股占比
4. **动量截面**: RSI 中位数、超买超卖比例
5. **市值加权**: 大盘股 vs 小盘股表现差异

### 第三优先级：资金流与情绪

1. **资金流向**: 大单净流入、主力资金流
2. **涨跌停**: 涨停家数、连板高度、炸板率
3. **融资融券**: 融资余额变化、杠杆水平

### 第四优先级：宏观与跨市场

1. **利率**: SHIBOR 各期限、期限利差
2. **期货持仓**: 股指期货多空比
3. **期权隐含波动率**: 从期权价格反推

---

## 📁 Fetcher 设计（已实现）

```text
data_infra/fetchers/
├── index_factor_pro.py        # 指数因子（含加速度特征）
├── market_cross_section.py    # 截面聚合
├── market_technical.py        # 横截面技术特征（动量/波动/价量背离）
├── limit_features.py          # 涨跌停特征
├── flow.py                    # 资金流向（含大单/特大单）
├── margin.py                  # 融资融券
├── futures.py                 # 期货持仓（含持仓深化特征）
├── options.py                 # 期权PCR
├── option_iv.py               # 期权隐含波动率
├── industry.py                # 行业指数
├── style.py                   # 风格指数（含加速度）
├── etf.py                     # ETF资金流
├── analyst.py                 # 分析师预期
├── valuation.py               # 估值指标
├── volatility.py              # 波动率（含加速度）
├── macro_rate.py              # 宏观利率
├── limitup_reason.py          # 涨停原因分析
└── risk_appetite.py           # 风险偏好代理
```

---

## 📊 新增/补充数据表详解

### 22. 财务指标表 `tushare.fina_indicator`

**用途**: 个股财务指标，用于计算指数层面 ROE/PEG 等基本面指标

**数据量**: 348,133 条记录

**关键字段**:

- 基础: `ts_code, ann_date, end_date`
- 盈利能力: `eps, dt_eps, roe, roe_dt, roa, npta, roic`
- 增长: `netprofit_yoy, or_yoy, op_yoy, ebt_yoy`
- 估值相关: `gross_margin, profit_dedt`
- 偿债能力: `current_ratio, quick_ratio, cash_ratio`
- 运营效率: `inv_turn, ar_turn, ca_turn, fa_turn`

**PIT 处理**: 使用 `ann_date`（公告日期）过滤，避免未来信息泄露

---

### 23. 分析师研报 `tushare.stock_report_rc`

**用途**: 分析师盈利预测与评级，用于计算一致预期 EPS、评级动量等

**数据量**: 2,780,412 条记录

**关键字段**:

- 基础: `ts_code, report_date, org_name, author_name`
- 预测: `quarter, eps, pe, np (净利润), roe`
- 评级: `rating, classify, report_type`
- 目标价: `tp (目标价), max_price`

---

### 24. 基金净值 `tushare.fund_nav`

**用途**: 基金净值数据，用于计算 ETF 资金流

**数据量**: 32,426,149 条记录

**关键字段**:

- `ts_code, nav_date, ann_date`
- `unit_nav` - 单位净值
- `accum_nav` - 累计净值
- `accum_div` - 累计分红
- `net_asset, total_netasset` - 净资产

---

### 25. 基金份额 `tushare.fund_share`

**用途**: 基金份额变动，用于计算 ETF 申赎流

**数据量**: 2,282,863 条记录

**关键字段**:

- `ts_code, trade_date`
- `fd_share` - 基金份额（万份）

---

### 26. 基金日行情 `tushare.fund_daily`

**用途**: 基金日行情，用于获取 ETF 价格

**数据量**: 2,764,194 条记录

**关键字段**:

- `ts_code, trade_date`
- `open, high, low, close, pre_close`
- `change, pct_chg`
- `volume, amount`

---

### 27. 期权基本信息 `tushare.option_basic`

**用途**: 期权合约基本信息，用于期权 IV 计算

**数据量**: 157,758 条记录

**关键字段**:

- `ts_code, exchange, name`
- `opt_code` - 标的代码
- `call_put` - 认购/认沽 (C/P)
- `exercise_price` - 行权价
- `maturity_date` - 到期日
- `list_date, delist_date` - 上市/退市日期

---

### 28. ST 股票记录 `tushare.stock_st`

**用途**: ST 股票历史记录，用于风险偏好指标计算

**数据量**: 300,545 条记录

**关键字段**:

- `ts_code, name, trade_date`
- `type` - ST 类型代码
- `type_name` - ST 类型名称（ST、*ST、退市整理等）

---

### 29. 可转债日行情 `tushare.cbond_daily`

**用途**: 可转债日行情

**数据量**: 705,385 条记录

**关键字段**:

- `ts_code, trade_date`
- `open, high, low, close, pre_close`
- `change, pct_chg`
- `volume, amount`

---

### 30. 可转债因子 `tushare.cbond_factor_pro`

**用途**: 可转债技术因子

**数据量**: 384,045 条记录

---

### 31. 基金因子 `tushare.fund_factor_pro`

**用途**: 基金技术因子

**数据量**: 2,106,520 条记录

---

### 32. 股票质押统计 `tushare.stock_pledgestat`

**用途**: 股票质押统计，可用于市场风险监控

**数据量**: 2,099,916 条记录

---

### 33. 股东人数 `tushare.stock_holdernumber`

**用途**: 股东人数变化，可用于筹码集中度分析

**数据量**: 396,217 条记录

---

### 34. 股东增减持 `tushare.stock_holdertrade`

**用途**: 重要股东增减持记录

**数据量**: 105,777 条记录

---

### 35. 股票回购 `tushare.stock_repurchase`

**用途**: 股票回购记录

**数据量**: 43,596 条记录

---

### 36. 大宗交易 `tushare.stock_blocktrade`

**用途**: 大宗交易记录

**数据量**: 259,020 条记录

---

### 37. 龙虎榜 `tushare.stock_toplist`

**用途**: 龙虎榜数据

**数据量**: 233,448 条记录

---

### 38. 龙虎榜机构 `tushare.stock_topinst`

**用途**: 龙虎榜机构明细

**数据量**: 1,740,829 条记录

---

### 39. 国债收益率曲线 `tushare.macro_yieldcurve`

**用途**: 国债收益率曲线，可用于期限利差计算

**数据量**: 2,386,692 条记录

---

### 40. PMI 指数 `tushare.macro_pmi`

**用途**: 制造业/非制造业 PMI

**数据量**: 249 条记录

---

### 41. PPI 指数 `tushare.macro_ppi`

**用途**: 工业生产者出厂价格指数

**数据量**: 409 条记录

---

### 42. 经济日历 `tushare.macro_ecocal`

**用途**: 经济数据发布日历

**数据量**: 262,486 条记录

---

## 📁 Fetcher 设计（已实现）

```text
data_infra/fetchers/
├── index_factor_pro.py        # 指数因子（含加速度特征）
├── index_fundamental.py       # 指数基本面（PE/PB/ROE/PEG）
├── market_cross_section.py    # 截面聚合
├── market_technical.py        # 横截面技术特征（动量/波动/价量背离）
├── limit_features.py          # 涨跌停特征
├── flow.py                    # 资金流向（含大单/特大单）
├── margin.py                  # 融资融券
├── futures.py                 # 期货持仓（含持仓深化特征）
├── options.py                 # 期权PCR
├── option_iv.py               # 期权隐含波动率
├── industry.py                # 行业指数
├── style.py                   # 风格指数（含加速度）
├── etf.py                     # ETF资金流
├── analyst.py                 # 分析师预期
├── valuation.py               # 估值指标
├── volatility.py              # 波动率（含加速度）
├── macro_rate.py              # 宏观利率
├── limitup_reason.py          # 涨停原因分析
├── risk_appetite.py           # 风险偏好代理
├── breadth.py                 # 市场宽度
└── base.py                    # 基类
```

---

## 🔧 2025-12-05 修复记录

本次修复解决了 12 个 Fetcher 与数据库实际 Schema 不匹配的问题：

| Fetcher | 问题 | 修复方案 |
|---------|------|----------|
| `margin_detail` | `rqchl` 字段不存在 | 移除该字段，直接使用 `rqmcl` |
| `money_flow` | `net_mf_amount_lg/elg` 字段不存在 | 移除这些字段，仅使用 `net_mf_amount` |
| `etf_flow` | `fund_etf_basic` 无 `delist_date` 字段 | 改用 `status` 字段判断存续 |
| `index_factor_pro` | `ma_bfq_120` 字段不存在 | 从指标列表中移除 |
| `option_iv` | Decimal 类型算术运算错误 | 使用 `pd.to_numeric()` 转换 |
| `index_fundamental` | Decimal 类型转换 | 添加 `pd.to_numeric()` 转换 |
| `index_roe` | SQL 只返回每个指数 1 行数据 | 修复 SQL，使用 JOIN 获取所有成分股 |
| `index_peg` | 同上 | 同上 |
| `limit_features` | SQL `%ST%` 在 f-string 中转义错误 | 改用 `%%ST%%` |
| `market_technical` | PostgreSQL 不允许在同一 SELECT 中引用别名 | 使用嵌套 CTE |

**测试结果**: 57/57 Fetcher 全部通过

---

文档生成时间: 2025-12-09
