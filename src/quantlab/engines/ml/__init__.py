"""
ML 工具箱 - 机器学习策略支持

本模块为 QuantLab 提供机器学习和深度学习策略的支持工具。

## 未来规划

当前版本为骨架实现，以下功能计划在后续版本中添加：

### 1. 特征工程与预处理
- 特征选择与降维
- 特征交互与组合
- 特征标准化与归一化
- 缺失值处理

### 2. 模型训练与验证
- 时间序列交叉验证
- Walk-forward 验证
- 超参数优化
- 模型选择与集成

### 3. 预测与回测集成
- 预测结果转换为交易信号
- 与 qlib 引擎集成
- 预测置信度处理
- 动态阈值调整

### 4. 模型解释与分析
- 特征重要性分析
- SHAP 值解释
- 模型性能分解
- 预测误差分析

### 5. 在线学习与适应
- 增量学习支持
- 概念漂移检测
- 模型更新策略
- 性能监控

## 使用指南

当前版本不提供具体实现。研究者可以：

1. **直接使用 scikit-learn/XGBoost/LightGBM** 进行模型训练
2. **集成 qlib 的 ML 模块** 用于 prediction-based 回测
3. **自定义 ML 策略** 并通过 `quantlab/engines/backtest/qlib_adapter` 运行

## 示例（未来）

```python
from quantlab.engines.ml import FeatureSelector, ModelTrainer

# 特征选择
selector = FeatureSelector(method='mutual_info')
selected_features = selector.fit_select(X, y)

# 模型训练
trainer = ModelTrainer(model='xgboost')
model = trainer.fit(X[selected_features], y)

# 预测
predictions = model.predict(X_test[selected_features])
```

## 相关模块

- `quantlab.engines.backtest.qlib_adapter`: qlib 回测引擎适配器
- `quantlab.data.loader`: 特征加载器
- `quantlab.data.builder`: 特征构建器
- `quantlab.eval.strategy`: 策略评估工具
"""

__version__ = "0.1.0"
__all__ = []
