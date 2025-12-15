# ML 工具箱 (quantlab.engines.ml)

## 概述

ML 工具箱为 QuantLab 提供机器学习和深度学习策略的支持框架。当前版本为骨架实现，为未来功能扩展预留接口。

## 设计理念

1. **轻量级集成**：不重复造轮子，优先集成成熟的 ML 库（scikit-learn、XGBoost、LightGBM 等）
2. **时间序列友好**：所有工具都考虑时间序列特性，防止 lookahead bias
3. **与回测引擎解耦**：ML 模型训练独立于回测引擎，通过统一接口集成
4. **可复现性**：支持随机种子、模型保存/加载、参数记录

## 当前状态

### 已实现
- 目录结构骨架
- 模块文档和使用指南

### 计划中（未实现）
- 特征工程与预处理
- 模型训练与验证
- 预测与回测集成
- 模型解释与分析
- 在线学习与适应

## 使用建议

### 对于传统 ML 策略

直接使用 scikit-learn 或 XGBoost：

```python
from sklearn.ensemble import RandomForestClassifier
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder

# 加载数据
loader = FeatureLoader(frequency='daily')
builder = FeatureBuilder(loader)
X, y = builder.build_xy(
    feature_names=['momentum', 'value'],
    label_fn=builder.build_label_forward_return()
)

# 训练模型
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X, y)

# 预测
predictions = model.predict(X_test)
```

### 对于 AI 策略（qlib 集成）

使用 qlib 的 ML 模块进行 prediction-based 回测：

```python
from quantlab.engines.backtest.qlib_adapter import QlibStoreBuilder
from qlib.contrib.model.pytorch_lstm import LSTM

# 构建 qlib store
builder = QlibStoreBuilder()
store_meta = builder.build(
    instruments=['000001.SZ', '600000.SH'],
    start_date='2020-01-01',
    end_date='2023-12-31'
)

# 使用 qlib 的 LSTM 模型
model = LSTM()
# ... qlib 训练流程
```

### 对于自定义 ML 策略

实现自定义策略并通过 qlib 引擎运行：

```python
from quantlab.engines.backtest.qlib_adapter import QlibPostgresProvider
import qlib

# 配置 qlib 使用 PostgresRawProvider
qlib.init(provider=QlibPostgresProvider())

# 实现自定义策略
class MyMLStrategy:
    def __init__(self, model):
        self.model = model
    
    def predict(self, features):
        return self.model.predict(features)

# 运行回测
# ... qlib 回测流程
```

## 相关文档

- [设计文档](../../../../.kiro/specs/quantlab-research-workspace/design.md) - 整体架构设计
- [需求文档](../../../../.kiro/specs/quantlab-research-workspace/requirements.md) - 功能需求
- [qlib 适配器](../backtest/qlib_adapter/README.md) - qlib 集成指南
- [特征加载器](../../../../data/README.md) - 数据访问指南

## 贡献指南

当实现新的 ML 工具时，请遵循以下原则：

1. **防止 lookahead bias**：所有时间序列操作必须使用 forward fill 或 expanding window
2. **支持可复现性**：提供随机种子参数，记录所有超参数
3. **文档完整**：包含 docstring、使用示例、参数说明
4. **测试覆盖**：至少包含核心功能的单元测试
5. **性能考虑**：大规模数据集上的性能表现

## 常见问题

### Q: 为什么 ML 工具箱还没有实现？
A: 当前优先级是建立稳定的数据访问层和回测引擎。ML 工具箱会在这些基础设施稳定后逐步完善。

### Q: 我可以使用其他 ML 库吗？
A: 完全可以。QuantLab 不限制 ML 库的选择，只要遵循时间序列友好的原则即可。

### Q: 如何集成自定义 ML 模型？
A: 通过 `quantlab.engines.backtest.qlib_adapter` 或直接编写回测逻辑，无需依赖 ML 工具箱。

## 许可证

同 QuantLab 主项目
