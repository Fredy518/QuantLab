# Strategy Lab HKY Configuration

配置文件目录，按照模块化方式组织。

## 目录结构

```
configs/
├── README.md                      # 本文件
├── global.yaml                    # 全局配置（随机种子、数据根目录等）
│
├── multi_index_timing/            # 多指数择时模块配置
│   ├── config.yaml                # 主配置文件
│   └── README.md                  # 配置说明
│
├── factor_combination/            # 因子组合模块配置
│   ├── config.yaml                # 主配置文件
│   └── README.md                  # 配置说明
│
├── data_pipeline.yaml             # 数据流水线配置
├── feature_metadata.yaml          # 特征元数据配置
├── indicator_mappings.yaml        # 指标映射配置
├── ml.yaml                        # ML 通用配置
├── ml_timing.yaml                 # ML 择时配置
├── strategy_configs.yaml          # 策略配置
├── exploration_config.py          # 探索配置（Python）
│
└── archive/                       # 归档目录（已迁移的旧配置）
    ├── README.md
    ├── multi_index_timing.yaml.bak
    └── factor_combination.yaml.bak
```

## 配置文件说明

### 全局配置

- `global.yaml` - 全局默认配置，包含随机种子、数据根目录等

### 模块配置

- `multi_index_timing/` - 多指数择时预测框架配置
- `factor_combination/` - 因子组合实验框架配置

### 通用配置

- `data_pipeline.yaml` - 数据流水线配置，定义数据获取和处理流程
- `feature_metadata.yaml` - 特征元数据，定义特征的主题、逻辑、方向等
- `indicator_mappings.yaml` - 指标映射，定义指标的文件路径、阈值等
- `ml.yaml` - ML 通用配置，定义模型参数
- `ml_timing.yaml` - ML 择时配置，定义完整的 ML 工作流
- `strategy_configs.yaml` - 策略配置，定义各种择时策略

### Python 配置

- `exploration_config.py` - 特征探索共享配置，包含路径、参数和工具函数

## 使用方式

### 使用 ConfigManager 加载配置

```python
from strategy_lab_hky.core import ConfigManager

# 加载全局配置
global_config = ConfigManager.load_config("strategy_lab_hky/configs/global.yaml")

# 加载模块配置
mit_config = ConfigManager.load_config("strategy_lab_hky/configs/multi_index_timing/config.yaml")
fc_config = ConfigManager.load_config("strategy_lab_hky/configs/factor_combination/config.yaml")

# 合并配置（模块配置优先级更高）
merged = ConfigManager.merge_configs(global_config, mit_config)
```

### 配置优先级

1. 全局配置（`global.yaml`）- 最低优先级
2. 模块配置（`<module>/config.yaml`）- 中等优先级
3. 运行时参数 - 最高优先级

## 添加新模块配置

1. 创建模块目录：`configs/<module_name>/`
2. 创建配置文件：`configs/<module_name>/config.yaml`
3. 创建说明文档：`configs/<module_name>/README.md`
4. 更新本 README.md

## 归档说明

`archive/` 目录包含已迁移的旧配置文件，仅供参考。请使用新的模块化配置路径。
