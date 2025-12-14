# Archived Configuration Files

此目录包含已归档的配置文件。这些文件已被迁移到新的模块化目录结构中。

## 归档原因

为了更好地组织配置文件，我们将模块特定的配置文件迁移到了各自的子目录中：

- `multi_index_timing.yaml` → `multi_index_timing/config.yaml`
- `factor_combination.yaml` → `factor_combination/config.yaml`

## 新的配置结构

```
configs/
├── global.yaml                    # 全局配置
├── multi_index_timing/            # 多指数择时配置
│   ├── config.yaml
│   └── README.md
├── factor_combination/            # 因子组合配置
│   ├── config.yaml
│   └── README.md
├── data_pipeline.yaml             # 数据流水线配置
├── feature_metadata.yaml          # 特征元数据
├── indicator_mappings.yaml        # 指标映射
├── ml.yaml                        # ML 通用配置
├── ml_timing.yaml                 # ML 择时配置
├── strategy_configs.yaml          # 策略配置
├── exploration_config.py          # 探索配置（Python）
└── archive/                       # 归档目录
    └── README.md
```

## 注意事项

- 请使用新的配置路径
- 旧的配置文件保留在此目录仅供参考
- 如需恢复，可从此目录复制
