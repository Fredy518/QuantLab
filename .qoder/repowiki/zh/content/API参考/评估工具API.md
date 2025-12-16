# 评估工具API

<cite>
**本文引用的文件**
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py)
- [src/quantlab/eval/ic_analyzer.py](file://src/quantlab/eval/ic_analyzer.py)
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py)
- [src/quantlab/eval/attribution.py](file://src/quantlab/eval/attribution.py)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py)
- [src/quantlab/eval/__init__.py](file://src/quantlab/eval/__init__.py)
- [tests/test_factor_evaluation.py](file://tests/test_factor_evaluation.py)
- [tests/test_strategy_evaluation.py](file://tests/test_strategy_evaluation.py)
- [examples/pcr_strategy_demo.py](file://examples/pcr_strategy_demo.py)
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
本文件为量化实验室评估模块的全面API文档，聚焦两大核心能力：
- 因子评估（evaluate_factor）：提供IC/IR、IC衰减、分层回测、显著性检验等方法，输出统一的FactorReport。
- 策略评估（evaluate_strategy）：提供收益、波动率、夏普比率、最大回撤、索提诺比率、卡尔玛比率、信息比率、胜率、盈亏比、归因分析等，输出统一的StrategyReport。

同时，文档涵盖稳健性检验（参数敏感性、稳定性分析、Walk-Forward验证）以及评估结果的可视化与报告生成建议，并给出多维度评估的组合使用示例与最佳实践。

## 项目结构
评估模块位于src/quantlab/eval目录，采用“稳定内核”设计，将IC分析、经济指标计算、归因分析等核心逻辑独立封装，避免对strategy_lab的直接耦合；对外通过统一入口导出evaluate_factor、evaluate_strategy等主函数。

```mermaid
graph TB
subgraph "评估模块"
A["factor.py<br/>因子评估"]
B["strategy.py<br/>策略评估"]
C["ic_analyzer.py<br/>IC/IR分析"]
D["economic_metrics.py<br/>经济指标"]
E["attribution.py<br/>归因分析"]
F["robustness.py<br/>稳健性检验"]
G["__init__.py<br/>统一导出"]
end
A --> C
B --> D
B --> E
F --> B
G --> A
G --> B
G --> F
```

图示来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L1-L393)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L1-L513)
- [src/quantlab/eval/ic_analyzer.py](file://src/quantlab/eval/ic_analyzer.py#L1-L334)
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L1-L328)
- [src/quantlab/eval/attribution.py](file://src/quantlab/eval/attribution.py#L1-L173)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L1-L784)
- [src/quantlab/eval/__init__.py](file://src/quantlab/eval/__init__.py#L1-L51)

章节来源
- [src/quantlab/eval/__init__.py](file://src/quantlab/eval/__init__.py#L1-L51)

## 核心组件
- 因子评估（evaluate_factor）
  - 输入：因子序列、目标收益序列（可选多周期收益）、横截面数据框与日期列（用于横截面IC）、分层数、IC计算方法、显著性水平等。
  - 输出：FactorReport，包含IC均值/标准差/IR、t统计量/p值、正向比例、样本数、IC序列、IC衰减、分层回测、显著性检验等。
- 策略评估（evaluate_strategy）
  - 输入：回测结果对象（包含权益曲线、交易记录、持仓等）、策略名称、无风险利率、每年交易日数、基准收益序列（可选）。
  - 输出：StrategyReport，包含总/年化收益、波动率、最大回撤、夏普/索提诺/卡尔玛比率、信息比率（可选）、交易统计（总交易次数、胜率、盈亏比、平均盈亏）、归因分析（触发来源统计）等。
- 稳健性检验（check_robustness）
  - 提供参数敏感性、稳定性分析、Walk-Forward验证，输出RobustnessReport，支持保存CSV/json/文本报告。

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L264-L393)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L381-L513)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L483-L784)

## 架构总览
评估模块遵循“稳定内核 + 高阶接口”的设计原则：
- 稳定内核：ic_analyzer（横截面IC/滚动IR/IC衰减）、economic_metrics（年化收益/夏普/最大回撤/索提诺/卡尔玛/信息比率）、attribution（触发归因/交易时机分析）。
- 高阶接口：factor.evaluate_factor、strategy.evaluate_strategy，负责数据对齐、调用稳定内核、组装报告。
- 稳健性：robustness.check_robustness串联参数敏感性、稳定性与Walk-Forward，形成闭环验证。

```mermaid
sequenceDiagram
participant U as "用户代码"
participant FE as "evaluate_factor"
participant IA as "IC分析器"
participant ER as "经济指标"
participant AT as "归因分析"
U->>FE : 传入因子序列、收益序列、可选参数
FE->>IA : 计算横截面IC/统计/滚动IR/IC衰减
FE->>FE : 分层回测
FE->>FE : 显著性检验
FE-->>U : 返回FactorReport
U->>ER : 计算年化收益/夏普/最大回撤等
U->>AT : 触发来源统计/交易时机分析
```

图示来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L264-L393)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L381-L513)
- [src/quantlab/eval/ic_analyzer.py](file://src/quantlab/eval/ic_analyzer.py#L144-L261)
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L64-L209)
- [src/quantlab/eval/attribution.py](file://src/quantlab/eval/attribution.py#L23-L173)

## 详细组件分析

### 因子评估（evaluate_factor）
- 功能要点
  - IC/IR：支持皮尔逊/斯皮尔曼两种方法；横截面IC优先，失败则回退到全样本IC。
  - IC衰减：对多持有期收益计算IC，形成衰减序列。
  - 分层回测：按因子值分层，计算每层平均收益，附加多空收益。
  - 显著性检验：对IC序列进行t检验，判断是否显著不为零。
- 关键参数
  - factor/returns：因子与收益序列（索引为日期）。
  - factor_name/target_name：因子/目标标识。
  - returns_dict：多周期收益字典（如'1D'/'5D'/'20D'）。
  - n_quantiles：分层数。
  - method：'spearman'或'pearson'。
  - alpha：显著性水平。
  - date_col/df：横截面IC所需的日期列与完整数据框。
- 返回值
  - FactorReport：包含ic_mean/ic_std/icir/t_stat/p_value/positive_ratio/n_valid、ic_series、ic_decay、layered_returns、significance等。

```mermaid
flowchart TD
Start(["进入 evaluate_factor"]) --> Align["对齐因子与收益"]
Align --> CheckSize{"样本数≥3？"}
CheckSize -- 否 --> Warn["警告并返回NaN报告"]
CheckSize -- 是 --> Mode{"提供横截面数据？"}
Mode -- 是 --> CSIC["横截面IC计算"]
Mode -- 否 --> FullIC["全样本IC计算"]
CSIC --> Merge["合并统计/序列"]
FullIC --> Merge
Merge --> Decay{"提供多周期收益？"}
Decay -- 是 --> ICDecay["计算IC衰减"]
Decay -- 否 --> SkipDecay["跳过"]
Merge --> Layer["分层回测n_quantiles"]
Merge --> Sign["显著性检验alpha"]
Layer --> Build["组装FactorReport"]
Sign --> Build
ICDecay --> Build
SkipDecay --> Build
Build --> End(["返回FactorReport"])
```

图示来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L264-L393)

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L114-L393)
- [src/quantlab/eval/ic_analyzer.py](file://src/quantlab/eval/ic_analyzer.py#L68-L142)

### 策略评估（evaluate_strategy）
- 功能要点
  - 收益与风险：总/年化收益、波动率、最大回撤及其持续天数。
  - 风险调整：夏普、索提诺、卡尔玛比率。
  - 信息比率：若提供基准收益序列，计算超额收益与跟踪误差。
  - 交易统计：总交易次数、胜率（按配对买卖计算）、盈亏比、平均盈利/亏损。
  - 归因分析：统计买卖触发来源频次与收益贡献。
- 关键参数
  - backtest_result：包含equity_curve/trades/positions等字段的对象。
  - strategy_name/risk_free_rate/periods_per_year/benchmark_returns。
- 返回值
  - StrategyReport：包含total_return/annual_return/volatility/max_drawdown/max_drawdown_duration/sharpe_ratio/sortino_ratio/calmar_ratio/information_ratio/total_trades/win_rate/profit_factor/avg_win/avg_loss/attribution/n_periods/risk_free_rate/periods_per_year等。

```mermaid
sequenceDiagram
participant U as "用户代码"
participant ES as "evaluate_strategy"
participant EM as "经济指标计算"
participant TR as "交易统计"
participant AT as "归因分析"
U->>ES : 传入回测结果与参数
ES->>EM : 年化收益/波动率/最大回撤/夏普/索提诺/卡尔玛
ES->>TR : 胜率/盈亏比/平均盈亏
ES->>AT : 触发来源统计
ES-->>U : 返回StrategyReport
```

图示来源
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L381-L513)
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L64-L209)
- [src/quantlab/eval/attribution.py](file://src/quantlab/eval/attribution.py#L23-L173)

章节来源
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L1-L513)
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L1-L328)

### 经济指标计算（PerformanceMetrics相关）
虽然稳定内核未定义名为PerformanceMetrics的类，但其内部的EconomicMetrics数据类与EconomicMetricsCalculator类承担了“性能指标”的职责：
- EconomicMetrics：封装年化收益、波动率、夏普、索提诺、最大回撤、回撤持续天数、卡尔玛、总收益、胜率、盈亏比等字段，并提供to_dict便于序列化。
- EconomicMetricsCalculator：以returns或equity_curve为输入，统一计算上述指标集合；支持从equity_curve或returns构造，支持比较多个策略的指标。

章节来源
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L33-L62)
- [src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L211-L328)

### 归因分析（TriggerAttribution）
- 功能要点
  - 统计买卖触发来源频次、收益归因（按触发来源聚合交易回报）。
  - 可选分析交易时机（未来1周/1月/3月收益）。
- 接口
  - analyze_triggers：返回TriggerAttribution实例。
  - analyze_trade_timing：返回包含未来时段收益的DataFrame。
  - generate_attribution_report：生成可打印的归因报告文本，支持输出到文件。

章节来源
- [src/quantlab/eval/attribution.py](file://src/quantlab/eval/attribution.py#L23-L173)

### 稳健性检验（check_robustness）
- 方法
  - 参数敏感性：遍历参数网格，计算各组合得分（默认以sharpe_ratio为指标）。
  - 稳定性分析：按时间段切分，评估各阶段表现一致性。
  - Walk-Forward：锚定滚动窗口，训练期选择最优参数，测试期评估，判断过拟合与参数一致性。
- 输出
  - RobustnessReport：包含参数敏感性、稳定性、Walk-Forward三部分结果，支持保存为CSV/json/文本。

```mermaid
flowchart TD
S(["开始稳健性检验"]) --> PS{"启用参数敏感性？"}
PS -- 是 --> Grid["生成参数组合"]
Grid --> Loop["逐组合回测并评分"]
Loop --> PSRes["汇总参数敏感性结果"]
PS -- 否 --> SA{"启用稳定性分析？"}
SA -- 是 --> Split["自动/手动划分时间段"]
Split --> PeriodLoop["逐时间段回测并评分"]
PeriodLoop --> SARes["汇总稳定性结果"]
SA -- 否 --> WF{"启用Walk-Forward？"}
WF -- 是 --> WFL["锚定滚动窗口训练/测试"]
WFL --> WFRes["汇总Walk-Forward结果"]
WF -- 否 --> Done
PSRes --> Done
SARes --> Done
WFRes --> Done
Done --> Report["生成RobustnessReport并保存"]
```

图示来源
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L483-L784)

章节来源
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L1-L482)

## 依赖关系分析
- 模块内聚与耦合
  - factor与strategy模块分别依赖稳定内核（ic_analyzer、economic_metrics、attribution），保持对strategy_lab的解耦。
  - robustness模块依赖strategy接口（通过回测结果对象）进行稳健性验证。
- 外部依赖
  - numpy、pandas、scipy用于数值计算与统计。
  - dataclasses用于报告数据结构。

```mermaid
graph LR
FE["factor.evaluate_factor"] --> IA["ic_analyzer"]
ES["strategy.evaluate_strategy"] --> EM["economic_metrics"]
ES --> AT["attribution"]
RB["robustness.check_robustness"] --> ES
```

图示来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L1-L120)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L1-L60)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L483-L590)

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L1-L120)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L1-L60)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L483-L590)

## 性能考量
- 时间复杂度
  - IC计算：对齐后线性扫描，整体O(N)。
  - 分层回测：按因子值分层并聚合，O(N log N)（排序qcut）。
  - 横截面IC：按日期分组，每组内计算IC，整体约O(D·K)（D为日期数，K为日均样本）。
  - 经济指标：日度收益序列的统计，O(N)。
- 内存与数据对齐
  - 建议在调用前完成因子与收益的对齐与缺失值处理，减少重复计算。
  - 大规模横截面IC时，注意分组数量与内存占用。
- 并行化机会
  - 参数敏感性与Walk-Forward可并行化（策略工厂与回测过程）。

[本节为通用指导，无需特定文件来源]

## 故障排查指南
- 因子评估
  - 样本不足：当有效样本小于3时，返回NaN指标并发出警告。请检查因子/收益序列的对齐与缺失值。
  - 横截面IC失败：会回退到全样本IC；若仍失败，检查date_col与df字段完整性。
  - 分层回测为空：当样本不足或分层数过大导致每层样本过少时返回空DataFrame。
  - 显著性检验：当样本数不足或全部IC相同（方差为0）时，返回非显著或特殊消息。
- 策略评估
  - 权益曲线不足：返回零指标并发出警告；请确认equity_curve长度至少为2。
  - 交易统计缺失：当trades缺少必要字段（action/price）或无交易时，胜率/盈亏比为None。
  - 信息比率：当基准收益序列对齐失败或方差为0时，返回0或警告。
- 稳健性检验
  - 参数敏感性：个别组合回测失败会被记录为极低得分，不影响整体统计。
  - Walk-Forward：若训练期无法选出最优参数，将使用默认参数；测试期失败则记为0分。

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L303-L393)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L410-L513)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L592-L784)

## 结论
评估模块通过稳定内核与高阶接口的清晰分工，提供了从因子到策略、从单一指标到多维报告的完整评估能力。结合稳健性检验，可系统性地验证因子与策略的有效性与鲁棒性。建议在实际应用中：
- 先进行因子IC分析与分层回测，再进行策略收益与风险指标评估；
- 引入稳健性检验，确保参数与时间窗口的稳定性；
- 使用报告导出与可视化工具，形成可复用的评估流水线。

[本节为总结性内容，无需特定文件来源]

## 附录

### API参考与参数配置
- evaluate_factor
  - 输入
    - factor: pd.Series（DatetimeIndex）
    - returns: pd.Series（DatetimeIndex）
    - factor_name/target_name: str
    - returns_dict: Dict[str, pd.Series]（可选，用于IC衰减）
    - n_quantiles: int（默认5）
    - method: str（'spearman'或'pearson'）
    - alpha: float（显著性水平，默认0.05）
    - date_col: str（可选，横截面IC日期列）
    - df: pd.DataFrame（可选，横截面IC完整数据框）
  - 输出
    - FactorReport（包含ic_mean/ic_std/icir/t_stat/p_value/positive_ratio/n_valid、ic_series、ic_decay、layered_returns、significance）
- evaluate_strategy
  - 输入
    - backtest_result: 包含equity_curve/trades/positions等字段的对象
    - strategy_name: str
    - risk_free_rate: float（默认0.02）
    - periods_per_year: int（默认252）
    - benchmark_returns: pd.Series（可选）
  - 输出
    - StrategyReport（包含total_return/annual_return/volatility/max_drawdown/max_drawdown_duration/sharpe_ratio/sortino_ratio/calmar_ratio/information_ratio/total_trades/win_rate/profit_factor/avg_win/avg_loss/attribution/n_periods/risk_free_rate/periods_per_year）

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L264-L393)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L381-L513)

### 多维度评估组合示例
- 因子层面
  - 步骤：横截面IC/滚动IR/IC衰减 → 分层回测 → 显著性检验 → 报告汇总
  - 参考路径：[src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L264-L393)、[src/quantlab/eval/ic_analyzer.py](file://src/quantlab/eval/ic_analyzer.py#L144-L261)
- 策略层面
  - 步骤：年化收益/波动率/最大回撤 → 夏普/索提诺/卡尔玛 → 信息比率（可选） → 交易统计 → 归因分析
  - 参考路径：[src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L160-L513)、[src/quantlab/eval/economic_metrics.py](file://src/quantlab/eval/economic_metrics.py#L64-L209)、[src/quantlab/eval/attribution.py](file://src/quantlab/eval/attribution.py#L23-L173)
- 稳健性层面
  - 步骤：参数敏感性 → 稳定性分析 → Walk-Forward → 报告汇总与导出
  - 参考路径：[src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L483-L784)

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L264-L393)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L160-L513)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L483-L784)

### 评估结果可视化与报告生成
- 可视化建议
  - IC序列与滚动IR：折线图（日期x轴，IC/IRy轴）。
  - IC衰减：柱状图（持有期x轴，ICy轴）。
  - 分层回测：柱状图（分层数/多空收益x轴，平均收益y轴）。
  - 最大回撤：面积图叠加净值曲线，突出回撤区间。
  - 归因分析：饼图/条形图展示触发来源分布与收益贡献。
- 报告生成
  - 使用to_dict将报告转为字典，导出为JSON/CVS。
  - 稳健性报告支持保存为CSV/json/文本文件，便于版本对比与归档。
  - 参考路径：[src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L98-L112)、[src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L138-L158)、[src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L431-L481)

章节来源
- [src/quantlab/eval/factor.py](file://src/quantlab/eval/factor.py#L98-L112)
- [src/quantlab/eval/strategy.py](file://src/quantlab/eval/strategy.py#L138-L158)
- [src/quantlab/eval/robustness.py](file://src/quantlab/eval/robustness.py#L431-L481)

### 使用示例与参考
- 因子评估测试用例
  - 参考路径：[tests/test_factor_evaluation.py](file://tests/test_factor_evaluation.py#L1-L451)
- 策略评估测试用例
  - 参考路径：[tests/test_strategy_evaluation.py](file://tests/test_strategy_evaluation.py#L1-L622)
- 策略演示脚本（回测与指标打印）
  - 参考路径：[examples/pcr_strategy_demo.py](file://examples/pcr_strategy_demo.py#L1-L86)

章节来源
- [tests/test_factor_evaluation.py](file://tests/test_factor_evaluation.py#L1-L451)
- [tests/test_strategy_evaluation.py](file://tests/test_strategy_evaluation.py#L1-L622)
- [examples/pcr_strategy_demo.py](file://examples/pcr_strategy_demo.py#L1-L86)