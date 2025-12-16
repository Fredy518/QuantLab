# Alpha 因子库

## 概述

本库提供可复用的 alpha 因子实现，支持研究项目快速集成和因子评估。

## 设计原则

1. **纯函数优先**：因子实现为纯函数或轻量级类，无需继承框架基类
2. **最小依赖**：仅依赖 pandas/numpy，避免重型框架依赖
3. **元数据完整**：每个因子包含 AlphaMetadata，记录参数、预期 IC 范围、适用频率等
4. **无 Lookahead Bias**：所有因子严格避免使用未来信息
5. **多频率支持**：因子应支持日度、周度、月度等多个频率

## 目录结构

```
alphas/
├── __init__.py              # 模块入口
├── README.md                # 本文件
├── metadata.py              # AlphaMetadata 定义
├── momentum.py              # 动量因子
├── value.py                 # 价值因子
├── qlib_alpha158.py         # qlib Alpha158 因子集成
└── utils.py                 # 因子计算工具函数（可选）
```

## 因子命名约定

### 文件命名
- 按因子类别命名：`momentum.py`、`value.py`、`quality.py` 等
- 避免使用 `factor_1.py` 这样的通用名称

### 函数命名
- 计算函数：`calculate_<factor_name>` 或 `<factor_name>`
- 示例：`calculate_momentum`、`rsi`、`macd`

### 元数据变量
- 统一使用 `METADATA` 作为模块级元数据变量
- 示例：`momentum.METADATA`

## 因子实现模板

```python
# src/quantlab/alphas/example.py

import pandas as pd
import numpy as np
from .metadata import AlphaMetadata

# 元数据定义
METADATA = AlphaMetadata(
    name="Example Factor",
    description="示例因子描述",
    parameters={
        "periods": {"type": "int", "default": 20, "description": "计算周期"},
    },
    expected_ic_range=(0.01, 0.10),
    applicable_frequencies=["daily", "weekly"],
    reference="https://example.com/paper",
    author="Your Name",
    created_at="2024-01-01"
)

def calculate_example(prices: pd.Series, periods: int = 20) -> pd.Series:
    """
    计算示例因子
    
    Args:
        prices: 价格序列（DatetimeIndex）
        periods: 计算周期
        
    Returns:
        因子值序列（DatetimeIndex）
    """
    # 实现因子计算逻辑
    factor = prices.pct_change(periods)
    return factor
```

## 使用示例

### 基础使用

```python
from quantlab.alphas import momentum
import pandas as pd

# 假设 prices 是 DataFrame，包含 'close' 列
factor_values = momentum.calculate_momentum(prices['close'], periods=20)

# 获取因子元数据
print(momentum.METADATA.description)
print(momentum.METADATA.expected_ic_range)
```

### 在研究项目中使用

```python
from quantlab.alphas import momentum
from quantlab.data import FeatureLoader

# 1. 加载数据
loader = FeatureLoader(frequency="daily")
prices = loader.load("close")

# 2. 计算因子
factor = momentum.calculate_momentum(prices, periods=20)  # 支持 Series 或 DataFrame（逐列计算）

# 3. 简单评估示例（IC）：用下一期收益做相关系数
returns_fwd = prices.pct_change().shift(-1)
ic_by_date = factor.corrwith(returns_fwd, axis=1)

print(f"IC Mean: {ic_by_date.mean():.4f}")
print(f"IC Std:  {ic_by_date.std():.4f}")
```

### 使用 qlib Alpha158 因子集

```python
from quantlab.alphas.qlib_alpha158 import Alpha158Provider, get_alpha158_factors

# 方式 1：使用 Provider 类（推荐，更灵活）
provider = Alpha158Provider()
factors = provider.get_factors(
    instruments=["000001.SZ", "600000.SH"],
    start_time="2023-01-01",
    end_time="2023-12-31"
)
print(f"Alpha158 因子数量: {len(factors.columns)}")  # 158 个因子

# 方式 2：使用便捷函数（快速使用）
factors = get_alpha158_factors(
    instruments=["000001.SZ", "600000.SH"],
    start_time="2023-01-01",
    end_time="2023-12-31",
    auto_build_store=True  # 自动构建 qlib_store（如果不存在）
)

# 选择单个因子
klen_factor = factors["KLEN"]  # K线实体长度

# 用于机器学习
dataset = provider.get_dataset(
    instruments=["000001.SZ", "600000.SH"],
    segments={
        "train": ("2015-01-01", "2020-12-31"),
        "valid": ("2021-01-01", "2021-12-31"),
        "test":  ("2022-01-01", "2023-12-31")
    }
)

from qlib.contrib.model.gbdt import LGBModel
model = LGBModel()
model.fit(dataset)
```

## 因子评估

阶段 4 仅提供因子库与示例实现；因子评估/回测能力会在后续阶段引入。
在此之前，可以用 pandas/numpy 快速做 IC/分层等基础验证。
- IC（信息系数）及其统计量
- IR（信息比率）
- IC 衰减分析
- 分层回测收益
- 显著性检验

## Upstreaming 准入标准

将因子上收到本库需满足：
1. ✅ 代码通用性：移除硬编码路径、项目特定配置
2. ✅ 测试覆盖：至少包含核心功能的单元测试
3. ✅ 文档完整：函数有 docstring，包含参数说明和返回值说明
4. ✅ 元数据完整：AlphaMetadata 包含所有必要字段
5. ✅ 无 Lookahead Bias：严格验证因子不使用未来信息

## 常见问题

### Q: 因子可以依赖其他因子吗？
A: 可以。在 `calculate_*` 函数中调用其他因子函数即可。建议在文档中说明依赖关系。

### Q: 如何处理缺失值？
A: 因子函数应返回包含 NaN 的 Series。数据清理由 FeatureBuilder 或评估工具负责。

### Q: 因子支持多个输出吗？
A: 建议每个因子返回单一 Series。如需多个输出，可返回 DataFrame，但需在文档中明确说明。

### Q: 如何测试因子无 Lookahead Bias？
A: 在单元测试中验证：
- 因子值在 t 时刻只依赖 t 及之前的数据
- 不使用 `shift(-n)` 或其他前向操作
- 使用 `expanding()` 而非 `rolling()` 来模拟实时计算

## 参考资源

- [稳定内核架构](../../../docs/STABLE_CORE_ARCHITECTURE.md)
- [研究工作区指南](../../../docs/RESEARCH_WORKSPACE_GUIDE.md)
- [需求文档（研究工作区）](../../../.kiro/specs/quantlab-research-workspace/requirements.md)
