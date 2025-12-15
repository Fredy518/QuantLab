# Fetcher 数据质量审查报告

## 审查结论

经过全面审查，58 个 fetcher 中：
- **无问题**: 37 个
- **可接受问题**: 16 个（问题有合理解释）
- **已删除**: 1 个（shareholder_structure）

---

## 问题分类与处理建议

### 1. 低样本量问题（可接受）

这类问题是**数据本身的特性**，不是 fetcher 逻辑问题：

| Fetcher | 问题列 | 原因 | 处理建议 |
|---------|--------|------|----------|
| limit_updown_features | limit_down_count | 牛市/震荡市跌停很少（27%天数=0） | 保留，这是市场特征 |
| new_high_new_low_diff | new_low_count | 牛市新低很少（30%天数=0） | 保留，这是市场特征 |
| market_return_distribution | limit_down_count | 同上 | 保留 |
| blocktrade | trade_count | 早期大宗交易不活跃 | 保留 |
| money_flow | - | 资金流数据从2010年开始 | 保留 |

### 2. 高缺失率问题（可接受）

这类问题是**金融产品上市时间不同**导致的：

| Fetcher | 缺失原因 | 处理建议 |
|---------|----------|----------|
| option_iv | 50ETF期权2015上市，中证500/创业板期权2022上市 | 保留，按品种分析时注意时间范围 |
| futures_basis | IF 2010上市，IC 2015上市，IM 2022上市 | 保留，同上 |
| futures_basis_acceleration | 同上 | 保留 |

### 3. 极端值问题（需关注）

| Fetcher | 问题 | 原因 | 处理建议 |
|---------|------|------|----------|
| market_industry_flow | 16列极端值 | 行业成交额比例在极端行情下波动大 | 保留，但使用时需 winsorize |
| bse_risk_appetite | 3列极端值 | 北交所早期流动性差 | 保留，但使用时需注意 |
| risk_appetite_composite | 2列极端值 | 综合指标继承了子指标的极端值 | 保留，但使用时需 winsorize |
| margin_detail | 1列极端值 | 融券余量变化在极端行情下波动大 | 保留 |

### 4. 已删除的 Fetcher

| Fetcher | 删除原因 |
|---------|----------|
| shareholder_structure | 1) 32%天数样本<10，代表性差<br>2) 极端值68.5万%<br>3) 披露时点集中（季报/年报） |
| limitup_reason_stats | 数据源仅从2022-11-28开始 |
| hot_topic_tracker | 同上 |

---

## 稀疏事件数据处理（2025-12-08 更新）

### 问题背景

以下三类数据属于**稀疏事件数据**，每日仅覆盖少量股票：

| Fetcher | 日均覆盖率 | 特点 |
|---------|-----------|------|
| analyst_revision | ~2.3% | 分析师研报不定期发布 |
| dragon_tiger | ~0.93% | 仅异动股票上榜 |
| blocktrade | ~0.83% | 大宗交易不频繁 |

### 双频率方案

针对稀疏数据，提供**日频**和**周频**两套独立方案：

#### 日频版本（保留）
- 适用场景：高频研究、日内信号
- 处理方式：滚动窗口平滑 + 覆盖率加权
- 文件：`data/feature_store/daily/analyst_revision.csv` 等

#### 周频版本（新增）
- 适用场景：周度调仓的择时策略
- 处理方式：周内原始数据直接聚合
- 文件：`data/feature_store/weekly/analyst_revision_weekly.csv` 等

| 日频 Fetcher | 周频 Fetcher |
|-------------|-------------|
| analyst_revision | analyst_revision_weekly |
| dragon_tiger | dragon_tiger_weekly |
| dragon_tiger_inst | dragon_tiger_inst_weekly |
| blocktrade | blocktrade_weekly |
| - | repurchase_weekly |
| - | holdertrade_weekly |

### 新增：股票回购与股东增减持（仅周频）

这两类数据更加稀疏，仅提供周频版本：

| Fetcher | 数据来源 | 核心指标 |
|---------|---------|---------|
| repurchase_weekly | stock_repurchase | 回购金额、回购进度、大额回购 |
| holdertrade_weekly | stock_holdertrade | 净增减持、按股东类型分层、大额增减持 |

**股票回购**：公司用自有资金回购股票，是管理层看多信号
**股东增减持**：高管/大股东增减持反映内部人对公司前景判断

### 周频版本特有指标

1. **周累计统计**：`total_reports`, `stock_count`, `total_net`
2. **周内分布**：`monday_ratio`, `friday_ratio`, `early_week_ratio`
3. **周环比变化**：`*_wow` (week-over-week)
4. **4周移动平均**：`*_ma4w`（月度趋势）
5. **季度累计**：`*_sum13w`

### 日频版本改进

1. **覆盖率指标**：`coverage_ratio`, `coverage_weight`
2. **数据质量标志**：`data_quality` (normal/low_sample/unreliable)
3. **滚动窗口聚合**：5日/10日累计和平均
4. **极端值处理**：winsorize（1%-99%）
5. **覆盖率加权指标**：`weighted_*`

### 使用建议

1. **择时策略**：优先使用周频版本
2. **高频研究**：使用日频版本的滚动窗口指标
3. **关注 data_quality 标志**，`unreliable` 数据需谨慎使用
4. **低覆盖率时期**（如节假日前后）的数据代表性较差

---

## 特征工程建议

### 使用时需注意的 Fetcher

1. **option_iv / futures_basis**: 按品种分析时注意上市时间
2. **risk_appetite 系列**: 使用前建议 winsorize 处理极端值
3. **market_industry_flow**: 1311列，建议只使用核心行业
4. **analyst/dragon_tiger/blocktrade**: 稀疏数据，优先使用滚动窗口指标

### 数据质量良好的核心 Fetcher

- 估值: valuation, index_fundamental
- 宽度: market_breadth, limit_updown_features
- 技术: index_factor_pro, market_technical
- 情绪: dragon_tiger, analyst_revision（使用滚动指标）
- 资金流: etf_flow, money_flow

---

## 审查时间

2025-12-08（稀疏数据处理更新）
