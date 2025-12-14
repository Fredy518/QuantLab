# Portfolio 模块

## 概述

Portfolio 模块提供组合构建、约束管理、成本/滑点处理等功能，支持从因子/预测到实际持仓的完整链路。

**当前状态**：骨架阶段（v0.1.0），具体功能待实现。

## 规划功能

### 1. 组合构建（Portfolio Construction）

- **权重优化**：
  - 最小方差组合（Minimum Variance Portfolio）
  - 最大夏普比率组合（Maximum Sharpe Ratio）
  - 目标跟踪（Target Tracking）
  - 风险平价（Risk Parity）

- **目标函数**：
  - 最小化风险
  - 最大化收益
  - 最大化夏普比率
  - 自定义目标函数

### 2. 约束管理（Constraints）

- **权重约束**：
  - 单个股票最大权重
  - 最小权重（排除过小持仓）
  - 多空约束（仅多头、多空对冲等）

- **行业约束**：
  - 行业权重上下限
  - 行业集中度控制

- **个股约束**：
  - 个股权重上下限
  - 流动性约束（日均成交额最小值）
  - 市值约束

- **其他约束**：
  - 持仓数量约束
  - 换手率约束

### 3. 成本模型（Cost Model）

- **交易成本**：
  - 佣金（固定/比例）
  - 印花税
  - 过户费

- **滑点**：
  - 线性滑点模型
  - 非线性滑点模型（基于成交量）

- **市场冲击**：
  - 临时冲击（Temporary Impact）
  - 永久冲击（Permanent Impact）

### 4. 再平衡策略（Rebalancing）

- **定期再平衡**：
  - 日度、周度、月度再平衡
  - 自定义再平衡周期

- **阈值再平衡**：
  - 权重偏离阈值触发再平衡
  - 成本-收益权衡

## 使用示例（规划中）

```python
from quantlab.portfolio import PortfolioBuilder, Constraints, CostModel

# 1. 定义约束
constraints = Constraints(
    max_weight=0.1,              # 单个股票最大权重 10%
    min_weight=0.001,            # 最小权重 0.1%
    industry_limits={
        "银行": (0.15, 0.25),    # 行业权重范围
        "房地产": (0.05, 0.15),
    },
    liquidity_min=1e6,           # 日均成交额最小值
    max_positions=50,            # 最多持仓 50 只
)

# 2. 定义成本模型
cost_model = CostModel(
    commission_rate=0.001,       # 佣金 0.1%
    stamp_tax_rate=0.001,        # 印花税 0.1%（仅卖出）
    slippage_rate=0.0005,        # 滑点 0.05%
)

# 3. 构建组合
builder = PortfolioBuilder(
    universe=symbols,
    constraints=constraints,
    cost_model=cost_model,
)

# 4. 优化权重
portfolio = builder.build(
    expected_returns=returns_forecast,
    cov_matrix=covariance,
    objective="max_sharpe",      # 最大化夏普比率
)

# 5. 评估成本
cost = portfolio.estimate_cost(
    prev_weights=prev_weights,
    transaction_cost_rate=0.001,
)

# 6. 再平衡
rebalanced = portfolio.rebalance(
    current_weights=current_weights,
    threshold=0.05,              # 权重偏离 5% 时再平衡
)
```

## 迁移计划

1. **第一阶段**：从 strategy_lab 提取现有组合构建逻辑（如有）
2. **第二阶段**：实现通用约束框架和基础优化器
3. **第三阶段**：支持多种优化目标和成本模型
4. **第四阶段**：集成到回测引擎和评估工具

## 与其他模块的关系

- **输入**：来自 `quantlab/eval/` 的因子评估结果、预测收益
- **输出**：组合权重、再平衡信号
- **集成**：与 `quantlab/engines/backtest/` 集成，支持成本模型和再平衡

## 参考资源

- Markowitz, H. (1952). Portfolio Selection. *The Journal of Finance*
- Sharpe, W. F. (1964). Capital Asset Prices: A Theory of Market Equilibrium
- Clarke, R., de Silva, H., & Thorley, S. (2016). Fundamentals of Efficient Factor Investing

## 开发指南

### 添加新的优化目标

```python
# 在 portfolio/optimizers.py 中添加
class CustomOptimizer(BaseOptimizer):
    def optimize(self, ...):
        # 实现自定义优化逻辑
        pass
```

### 添加新的约束

```python
# 在 portfolio/constraints.py 中添加
class CustomConstraint(BaseConstraint):
    def validate(self, weights):
        # 验证权重是否满足约束
        pass
```

### 添加新的成本模型

```python
# 在 portfolio/costs.py 中添加
class CustomCostModel(BaseCostModel):
    def calculate_cost(self, ...):
        # 计算交易成本
        pass
```

## 常见问题

**Q: 何时使用 Portfolio 模块？**
A: 当你需要从因子/预测转换为实际持仓时。例如：
- 因子评估后的权重优化
- ML 模型预测后的组合构建
- 风险管理中的约束优化

**Q: 支持多空策略吗？**
A: 规划中支持。当前骨架阶段暂未实现。

**Q: 如何处理交易成本？**
A: 通过 `CostModel` 类定义成本参数，在权重优化时考虑成本影响。

## 贡献指南

欢迎贡献新的优化器、约束、成本模型等。请参考 `CONTRIBUTING.md`。
