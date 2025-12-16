# 回测引擎API

<cite>
**本文引用的文件**
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py)
- [Qlib适配器模块入口](file://src/quantlab/engines/backtest/qlib_adapter/__init__.py)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py)
- [回测结果序列化单元测试](file://tests/test_core/test_backtest_result.py)
- [Hikyuu适配器单元测试](file://tests/test_hikyuu_adapter.py)
- [策略评估工具（指标计算）](file://src/quantlab/eval/strategy.py)
- [Hikyuu Provider初始化与环境说明](file://examples/HIKYUU_ISSUE_SUMMARY.md)
- [Hikyuu Provider使用说明](file://examples/README_HIKYUU_DEMO.md)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考量](#性能考量)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件面向量化研究与策略开发团队，系统化梳理回测引擎API，重点覆盖：
- BacktestEngine抽象接口与BacktestResult统一结果模型
- HikyuuAdapter与QlibAdapter两种适配器的实现机制与差异
- run_backtest()方法的参数配置与策略契约
- 适配器模式如何统一不同后端的回测入口
- Hikyuu与Qlib两种后端的配置示例与性能对比
- 回测结果的结构、获取方式与序列化方法（权益曲线、交易记录、绩效指标）

## 项目结构
回测子系统位于src/quantlab/engines/backtest目录，包含统一接口与两个适配器：
- interface.py：定义BacktestEngine抽象接口与BacktestResult统一结果模型
- hikyuu_adapter.py：将任意策略的run_backtest输出转换为统一BacktestResult
- qlib_adapter：包含快速模式与冻结模式两类数据提供方案
  - __init__.py：模块入口，延迟导入QlibPostgresProvider与QlibStoreBuilder
  - postgres_provider.py：快速模式，直连PostgresRawProvider获取数据
  - store_builder.py：冻结模式，物化OHLCV与日历/instruments，生成可复现的LocalProvider数据集

```mermaid
graph TB
subgraph "回测引擎"
I["BacktestEngine<br/>抽象接口"]
R["BacktestResult<br/>统一结果模型"]
end
subgraph "适配器"
H["HikyuuBacktestEngine<br/>适配器"]
QF["QlibPostgresProvider<br/>快速模式"]
QB["QlibStoreBuilder<br/>冻结模式"]
end
I --> H
I --> QF
I --> QB
H --> R
QF --> R
QB --> R
```

图表来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [Qlib适配器模块入口](file://src/quantlab/engines/backtest/qlib_adapter/__init__.py#L1-L37)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L1-L393)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L1-L435)

章节来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L1-L170)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [Qlib适配器模块入口](file://src/quantlab/engines/backtest/qlib_adapter/__init__.py#L1-L37)

## 核心组件
- BacktestEngine抽象接口
  - run(strategy, start_date, end_date, initial_capital=1000000, **kwargs) -> BacktestResult
  - 设计目标：轻量统一接口、多框架适配、统一输出
- BacktestResult统一结果模型
  - equity_curve: 权益曲线（DatetimeIndex Series）
  - trades: 交易记录 DataFrame
  - positions: 持仓记录 DataFrame
  - metrics: 绩效指标字典（total_return、annual_return、volatility、sharpe_ratio、max_drawdown、win_rate、total_trades、trigger_counts等）
  - logs: 运行日志列表
  - output_path: 输出路径（初始为None，save()时设置）
  - run_meta: 运行元数据字典
  - save(output_dir): 将权益曲线、交易记录、持仓记录、指标和元数据保存为CSV/JSON文件

章节来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L18-L169)

## 架构总览
回测引擎采用“适配器模式”，通过BacktestEngine抽象接口屏蔽不同后端（Hikyuu、Qlib）的差异，统一输出BacktestResult。Hikyuu适配器直接复用策略自身的run_backtest输出；Qlib适配器通过数据提供者（快速/冻结模式）为策略提供数据。

```mermaid
classDiagram
class BacktestEngine {
+run(strategy, start_date, end_date, initial_capital=1000000, **kwargs) BacktestResult
}
class BacktestResult {
+equity_curve : Series
+trades : DataFrame
+positions : DataFrame
+metrics : Dict
+logs : List
+output_path : Path
+run_meta : Dict
+save(output_dir) Path
}
class HikyuuBacktestEngine {
-store_path : str
+run(strategy, start_date, end_date, initial_capital=1000000, **kwargs) BacktestResult
-_load_price_data(ts_code, start_date, end_date, data_dir) DataFrame
-_convert_result(raw_result, start_date, end_date, initial_capital, commission, rebalance_freq) BacktestResult
-_extract_metrics(raw_result) Dict
-_build_positions(equity_curve, trades_df) DataFrame
}
class QlibPostgresProvider {
+calendar(start_time, end_time, freq="day", future=False) List
+features(instruments, fields, start_time, end_time, freq="day", ...) DataFrame
+instruments(...) DataFrame
+list_instruments(...) Union
}
class QlibStoreBuilder {
+build(instruments, start_date, end_date, fields=None, freq="day") Path
}
BacktestEngine <|-- HikyuuBacktestEngine
BacktestEngine <|-- QlibPostgresProvider
BacktestEngine <|-- QlibStoreBuilder
BacktestEngine --> BacktestResult
```

图表来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L132-L169)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L32-L256)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L30-L393)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L30-L435)

## 详细组件分析

### BacktestEngine与BacktestResult
- BacktestEngine.run()签名与职责
  - 参数：strategy（任意策略对象，需提供run_backtest方法）、start_date、end_date、initial_capital（默认100万）、kwargs（引擎特定参数）
  - 返回：BacktestResult统一结果对象
- BacktestResult.save()序列化
  - 输出文件：equity_curve.csv、trades.csv、positions.csv、metrics.json、run_meta.json
  - 自动处理numpy类型、datetime、pandas对象的序列化
  - 更新output_path属性

章节来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L132-L169)
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L49-L129)
- [回测结果序列化单元测试](file://tests/test_core/test_backtest_result.py#L1-L330)

### HikyuuBacktestEngine（Hikyuu适配器）
- 设计要点
  - 复用现有策略的run_backtest输出，不重写撮合逻辑
  - 默认要求调用方传入price_data（DataFrame），包含'close'列，index为日期
  - 若未提供price_data，尝试从DB/CSV加载（便利功能，依赖本地环境）
  - 将策略原始结果转换为统一BacktestResult，补充trades、positions、metrics、run_meta
- 关键方法
  - run(strategy, start_date, end_date, initial_capital=1000000, **kwargs) -> BacktestResult
    - kwargs支持：price_data（推荐）、ts_code（可选，用于DB/CSV加载）、data_dir（可选，默认'data'）、commission（可选，默认0.001）、rebalance_freq（可选，默认'daily'）
  - _load_price_data(ts_code, start_date, end_date, data_dir) -> DataFrame
    - 优先通过PostgresRawProvider.get_bars获取日线数据
    - 失败则回退到data_dir/index_price.csv
  - _convert_result(raw_result, start_date, end_date, initial_capital, commission, rebalance_freq) -> BacktestResult
    - 从raw_result提取equity_curve与trades
    - 从trades构建positions（基于动作与持仓序列）
    - 从raw_result提取指标（total_return、annual_return、volatility、sharpe_ratio、max_drawdown、win_rate、total_trades、trigger_counts等）
    - 生成run_meta（包含engine、start_date、end_date、initial_capital、commission、rebalance_freq、store_path、strategy等）
  - _extract_metrics(raw_result) -> Dict
  - _build_positions(equity_curve, trades_df) -> DataFrame

```mermaid
sequenceDiagram
participant U as "用户代码"
participant E as "HikyuuBacktestEngine"
participant S as "策略对象"
participant R as "原始回测结果"
participant B as "BacktestResult"
U->>E : 调用 run(strategy, start_date, end_date, initial_capital, **kwargs)
E->>E : 校验price_data或加载price_data
E->>S : 调用 strategy.run_backtest(price_data, start_date, end_date, initial_capital, commission, rebalance_freq)
S-->>E : 返回 R包含equity_curve与trades等
E->>E : _convert_result(R, start_date, end_date, initial_capital, commission, rebalance_freq)
E-->>U : 返回 BBacktestResult
```

图表来源
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L206)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L154-L206)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L208-L256)

章节来源
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L206)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L154-L206)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L208-L256)
- [Hikyuu适配器单元测试](file://tests/test_hikyuu_adapter.py#L1-L155)

### Qlib适配器（快速模式与冻结模式）
- 快速模式（QlibPostgresProvider）
  - 直连PostgresRawProvider，实时获取日线OHLCV数据
  - 适合小规模试错与调参，灵活性高但性能较低
  - 提供calendar与features接口，字段名映射（$open/$close等）
- 冻结模式（QlibStoreBuilder）
  - 从alphadb物化生成LocalProvider数据集，包含features/、calendar.txt、instruments.txt、qlib_store_meta.json
  - 高性能、可复现、支持版本追踪
  - 生成目录结构与元数据，便于大规模回测与论文复现

```mermaid
flowchart TD
Start(["开始"]) --> Mode{"选择模式"}
Mode --> |快速模式| Fast["QlibPostgresProvider<br/>直连PostgresRawProvider"]
Mode --> |冻结模式| Freeze["QlibStoreBuilder<br/>物化OHLCV/日历/instruments"]
Fast --> Cal["calendar()<br/>日历接口"]
Fast --> Feat["features()<br/>特征接口"]
Freeze --> Build["build()<br/>物化数据并写入store目录"]
Freeze --> Meta["生成qlib_store_meta.json"]
Cal --> End(["结束"])
Feat --> End
Build --> End
Meta --> End
```

图表来源
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L30-L393)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L30-L435)

章节来源
- [Qlib适配器模块入口](file://src/quantlab/engines/backtest/qlib_adapter/__init__.py#L1-L37)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L30-L393)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L30-L435)

### run_backtest()方法参数配置与策略契约
- Hikyuu适配器对策略的要求
  - 策略对象需提供run_backtest方法，接收以下参数：
    - price_data: DataFrame（必须包含'close'列，index为日期）
    - start_date: str（YYYY-MM-DD）
    - end_date: str（YYYY-MM-DD）
    - initial_capital: float（默认100万）
    - commission: float（默认0.001）
    - rebalance_freq: str（默认'daily'）
  - 返回：包含equity_curve与trades等字段的对象（适配器会从中抽取指标与交易记录）
- Qlib适配器对策略的要求
  - 通过数据提供者（快速/冻结模式）提供日线OHLCV数据，策略按约定读取
  - 快速模式：实时查询，字段名遵循qlib约定（如'$open'）
  - 冻结模式：本地存储，性能更高，适合大规模回测

章节来源
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L121)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L122-L153)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L134-L239)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L77-L179)

### 回测结果结构、获取与序列化
- BacktestResult字段
  - equity_curve: 权益曲线（DatetimeIndex Series）
  - trades: 交易记录（DataFrame，至少包含date、action、price、position、trigger等）
  - positions: 持仓记录（DataFrame，包含date、position、position_value）
  - metrics: 绩效指标（total_return、annual_return、volatility、sharpe_ratio、max_drawdown、win_rate、total_trades、trigger_counts等）
  - logs: 运行日志
  - output_path: 输出路径
  - run_meta: 运行元数据（包含engine、start_date、end_date、initial_capital、commission、rebalance_freq、store_path、strategy等）
- 序列化与保存
  - save(output_dir)：生成equity_curve.csv、trades.csv、positions.csv、metrics.json、run_meta.json
  - 自动处理numpy类型、datetime、pandas对象的序列化
- 指标计算工具
  - evaluate_strategy(backtest_result, ...)：基于BacktestResult计算策略指标（total_return、annual_return、volatility、max_drawdown、sharpe_ratio、sortino_ratio、calmar_ratio、胜率等）

章节来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L18-L129)
- [回测结果序列化单元测试](file://tests/test_core/test_backtest_result.py#L1-L330)
- [策略评估工具（指标计算）](file://src/quantlab/eval/strategy.py#L388-L426)

## 依赖关系分析
- HikyuuBacktestEngine依赖
  - BacktestEngine、BacktestResult（统一接口与结果模型）
  - PostgresRawProvider（快速模式下获取OHLCV）
  - pandas（DataFrame/Series处理）
- Qlib适配器依赖
  - QlibPostgresProvider（快速模式）
  - QlibStoreBuilder（冻结模式）
  - PostgresRawProvider（数据源）
  - pandas、numpy（数据处理）
- BacktestResult依赖
  - pandas、numpy、json、datetime、pathlib（序列化与文件IO）

```mermaid
graph LR
H["HikyuuBacktestEngine"] --> IF["BacktestEngine/BacktestResult"]
H --> PG["PostgresRawProvider"]
QF["QlibPostgresProvider"] --> IF
QB["QlibStoreBuilder"] --> IF
QB --> PG
R["BacktestResult.save()"] --> IO["CSV/JSON 文件输出"]
```

图表来源
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L1-L256)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L1-L393)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L1-L435)
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L1-L170)

## 性能考量
- Hikyuu适配器
  - 优点：无需额外物化，直接使用策略自身回测逻辑，易于集成既有策略
  - 缺点：依赖策略输出格式，适配器负责指标与交易记录抽取
- Qlib快速模式
  - 优点：灵活、易用，适合小规模试错
  - 缺点：每次回测均访问数据库，性能较低，不适合大规模参数扫描
- Qlib冻结模式
  - 优点：高性能、可复现、支持版本追踪，适合大规模回测与论文复现
  - 缺点：需要预物化数据，增加存储与维护成本

章节来源
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L30-L129)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L30-L179)

## 故障排查指南
- Hikyuu Provider初始化与环境
  - 未设置环境变量或未提供store_path时，初始化会显式报错，避免隐式默认路径
  - 建议通过环境变量指定HIKYUU_DATA_DIR，或在代码中显式传入store_path
- HikyuuBacktestEngine
  - 未提供price_data或ts_code时会抛出异常
  - 若DB/CSV加载失败，会回退到CSV，仍失败则抛出异常
- Qlib快速模式
  - 仅支持日度频率（freq='day'），不支持future=True
  - instruments与list_instruments接口在快速模式下不支持，建议使用冻结模式或手动指定证券列表
- 回测结果保存
  - save()会自动创建输出目录，生成所有必要文件
  - 自动处理numpy类型与datetime序列化，确保metrics.json与run_meta.json可读

章节来源
- [Hikyuu Provider初始化与环境说明](file://examples/HIKYUU_ISSUE_SUMMARY.md#L1-L44)
- [Hikyuu Provider使用说明](file://examples/README_HIKYUU_DEMO.md#L53-L117)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L87-L153)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L73-L129)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L241-L303)
- [回测结果序列化单元测试](file://tests/test_core/test_backtest_result.py#L80-L208)

## 结论
本回测引擎通过BacktestEngine抽象接口与BacktestResult统一结果模型，实现了对Hikyuu与Qlib两大后端的统一适配。Hikyuu适配器强调“复用既有策略回测逻辑”，Qlib适配器提供快速与冻结两种模式以平衡灵活性与性能。结合统一的序列化与指标计算工具，用户可在同一套API下完成从策略开发、回测、评估到结果落地的全流程。

## 附录

### API参考清单
- BacktestEngine.run(strategy, start_date, end_date, initial_capital=1000000, **kwargs) -> BacktestResult
- BacktestResult.save(output_dir) -> Path
- HikyuuBacktestEngine.run(strategy, start_date, end_date, initial_capital=1000000, **kwargs) -> BacktestResult
- QlibPostgresProvider.calendar(start_time, end_time, freq="day", future=False) -> List[pd.Timestamp]
- QlibPostgresProvider.features(instruments, fields, start_time, end_time, freq="day", ...) -> pd.DataFrame
- QlibStoreBuilder.build(instruments, start_date, end_date, fields=None, freq="day") -> Path

章节来源
- [接口定义与统一结果模型](file://src/quantlab/engines/backtest/interface.py#L132-L169)
- [Hikyuu适配器](file://src/quantlab/engines/backtest/hikyuu_adapter.py#L54-L121)
- [Qlib快速模式数据提供者](file://src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py#L73-L239)
- [Qlib冻结模式Store构建器](file://src/quantlab/engines/backtest/qlib_adapter/store_builder.py#L77-L179)