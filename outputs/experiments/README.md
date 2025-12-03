# Feature Exploration Notebooks

本目录包含特征探索的模块化 Notebook 系列，从原始的 `feature_exploration.ipynb` 拆分而来。

## 目录结构

```
outputs/experiments/
├── README.md                        # 本说明文件
├── feature_exploration.ipynb        # 原始 notebook (已归档)
├── 01_data_loading.ipynb           # 数据加载与缓存
├── 02_feature_engineering.ipynb    # 特征工程
├── 03_feature_selection.ipynb      # 特征选择 (IC分析, 组内PK)
├── 04_validation.ipynb             # 有效性验证 (Bucket, 时序稳定性)
├── 05_api_demo.ipynb               # API 接口演示
└── cache/                          # 中间结果缓存目录
    ├── all_features.pkl
    ├── ic_results.pkl
    └── selected_features.pkl
```

## 运行顺序

1. **01_data_loading.ipynb**
   - 加载 standardized 目录下的标准化指标
   - 合并对齐数据
   - 构建目标变量 (前瞻收益)
   - 缓存结果供后续使用

2. **02_feature_engineering.ipynb**
   - 加载特征元数据 (YAML)
   - 构建交叉指标特征
   - 应用变换 (分位数、Z-score 等)
   - 更新缓存

3. **03_feature_selection.ipynb**
   - IC 分析 (使用 API 模块)
   - 组内 PK 选代表
   - OOS 验证
   - 输出选中特征列表

4. **04_validation.ipynb**
   - Bucket 分组检验
   - 时序稳定性检验
   - 特征相关性分析
   - 验证报告汇总

5. **05_api_demo.ipynb**
   - 演示 `feature_evaluator.py` 模块用法
   - 各类独立使用
   - 一键 Pipeline 调用

## 依赖模块

```
strategy_lab_hky/
├── configs/
│   ├── exploration_config.py       # 共享配置 (路径, 常量, 缓存工具)
│   └── feature_metadata.yaml       # 特征元数据配置
└── analyzers/
    └── feature_evaluator.py        # 特征评估 API 模块
```

## 缓存说明

各 Notebook 通过 `exploration_config.py` 中的缓存函数共享中间结果:

```python
from strategy_lab_hky.configs.exploration_config import (
    save_to_cache,      # 保存到 cache/
    load_from_cache,    # 从 cache/ 加载
    cache_exists        # 检查缓存是否存在
)
```

## 快速开始

```python
# 方式1: 按顺序运行所有 Notebook
# 运行 01 → 02 → 03 → 04 → 05

# 方式2: 直接使用 API 模块
from strategy_lab_hky.analyzers.feature_evaluator import (
    run_feature_evaluation_pipeline
)

results = run_feature_evaluation_pipeline(
    df=your_data,
    feature_cols=['feat1', 'feat2'],
    target_cols=['fwd_ret_1M'],
    date_col=None  # 使用 index 作为日期
)
```

## 注意事项

1. **日期列**: 数据使用 DatetimeIndex，API 调用时设置 `date_col=None`
2. **PCA 默认关闭**: `FeatureReducer.run_full_reduction(use_pca=False)`
3. **缓存位置**: `outputs/experiments/cache/`
