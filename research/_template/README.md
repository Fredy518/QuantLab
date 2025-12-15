# [项目名称]

## 概述

简要描述项目目标、研究问题或论文信息。

## 论文信息（如适用）

- **标题**: 
- **作者**: 
- **年份**: 
- **链接**: 
- **关键假设**: 
- **与原文偏差**: 

## 数据需求

- **数据源**: alphadb / hikyuu / mixed
- **时间范围**: YYYY-MM-DD 至 YYYY-MM-DD
- **频率**: daily / weekly / monthly
- **特征列表**: 
  - feature_1
  - feature_2
  - ...

## 项目结构

```
.
├── README.md                    # 项目说明
├── notebooks/
│   └── 01_exploration.ipynb     # 探索性分析
├── src/
│   ├── __init__.py
│   ├── strategy.py              # 策略逻辑
│   └── utils.py                 # 项目私有工具
├── configs/
│   └── default.yaml             # 配置文件
├── requirements.txt             # 项目依赖
└── outputs/                     # 项目本地输出（可选）
```

## 运行方式

### 批跑（推荐）

```bash
# 使用默认配置运行
python src/strategy.py --config configs/default.yaml

# 使用自定义配置运行
python src/strategy.py --config configs/custom.yaml
```

### Notebook 探索

```bash
# 启动 Jupyter
jupyter notebook notebooks/01_exploration.ipynb
```

## 环境设置

### 创建虚拟环境（可选）

```bash
# 使用 conda
conda create -n <project_name> python=3.10
conda activate <project_name>

# 或使用 venv
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac
```

### 安装依赖

```bash
pip install -r requirements.txt
```

## 结果

- **最新运行**: outputs/<run_id>/
- **关键发现**: 
  - 发现 1
  - 发现 2
  - ...

## 复现说明

运行元数据保存在 `outputs/<run_id>/run_meta.json`，包含：
- git hash 和 branch
- 数据快照 ID 和 manifest 引用
- 配置快照
- 随机种子

使用相同的 `run_meta.json` 可以复现完全相同的结果。

## 上收计划

将成熟代码贡献回稳定内核的计划：

- [ ] 可复用因子 → `quantlab/alphas/`
- [ ] 通用工具函数 → `quantlab/utils/`
- [ ] 评估工具 → `quantlab/eval/`
- [ ] 其他通用组件 → 相应模块

### Upstreaming 检查清单

上收前请确保满足以下条件：

- [ ] 代码通用性：移除硬编码路径、项目特定配置
- [ ] 测试覆盖：至少包含核心功能的单元测试
- [ ] 文档：函数/类有 docstring，模块有 README
- [ ] 接口稳定性：明确版本号，记录破坏性变更

## 参考资源

- [QuantLab 文档](../../docs/README.md)
- [稳定内核架构](../../docs/STABLE_CORE_ARCHITECTURE.md)
- [数据访问指南](../../docs/data_infra/README.md)
- [回测引擎指南](../../src/quantlab/engines/backtest/)

## 联系方式

如有问题或建议，请联系项目维护者。
