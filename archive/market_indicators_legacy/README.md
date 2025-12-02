# Market Indicators Legacy Archive

## 归档说明

本目录包含已迁移至研究指标体系的旧版市场监控指标相关文件。

**归档日期**: 2025-11-21

## 归档原因

根据项目重构计划，所有市场监控指标已迁移至统一的研究指标体系（`data_fetcher.py`），并输出到 `data/` 目录。旧版监控指标计算器（`market_indicators_calculator.py`）已不再维护，相关文件归档至此目录。

## 文件清单

### 核心脚本
- `market_indicators_calculator.py` - 旧版市场监控指标计算器

### 输出文件
- `market_indicators.csv` - 合并后的指标CSV文件
- `market_indicators_calculator.log` - 计算器运行日志
- `mkt_indicator_info.csv` - 指标信息说明文件
- `market_timing_indicators.html` - 市场择时指标可视化HTML
- `indicators_output/` - 单个指标CSV文件目录

## 迁移对照表

| 旧版指标 | 新版位置 | 状态 |
|---------|---------|------|
| EQUITY_RISK_PREMIUM_* | `data/monthly/valuation.csv` | ✅ 已迁移 |
| PE_HIST_* / PB_HIST_* | `data/monthly/valuation.csv` | ✅ 已迁移 |
| MAIN_NET_BUY | `data/weekly/money_flow.csv` | ✅ 已迁移 |
| MARGIN_BUY / MARGIN_NET_BUY | `data/monthly/margin.csv` | ✅ 已迁移 |
| UPPER_MA90_RATIO | `data/weekly/market_breadth.csv` | ✅ 已迁移 |
| NEW_HIGH_NEW_LOW_DIFF | `data/weekly/new_high_new_low_diff.csv` | ✅ 已迁移 |
| UPPER_BOLL_INDEX_* / LOWER_BOLL_INDEX_* | `data/weekly/index_boll_signals.csv` | ✅ 已迁移 |
| BASIS (IF/IC/IH/IM) | `data/weekly/futures_basis.csv` | ✅ 已迁移 |
| AMT_CALL_PUT_RATIO / OI_CALL_PUT_RATIO | `data/weekly/pcr_weekly.csv` | ✅ 已迁移 |
| MEMBER_POSITION_* | `data/weekly/member_position_*.csv` | ✅ 已迁移 |

## 后续计划

1. **验证阶段**: 使用 `data/` 目录下的研究指标进行有效性验证
2. **筛选阶段**: 基于验证结果筛选出核心有效指标
3. **监控面板**: 从研究指标中挑选验证合格的核心指标构建轻量级监控面板

## 注意事项

- 如需查看历史数据，可参考本目录下的文件
- 新的数据获取请使用 `data_fetcher.py`
- 所有新指标均输出到 `data/monthly/` 和 `data/weekly/` 目录

