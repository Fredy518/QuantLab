# Research Workspace

QuantLab 研究工作区是一个自由、灵活的空间，用于策略研究、论文复现和想法验证。

## 目录结构

### papers/

**用途**：论文复现与学术研究

- 存放论文复现项目
- 每个项目应包含元数据：论文标题、作者、年份、链接
- 推荐结构：
  ```
  papers/<paper_name>/
  ├── README.md              # 论文信息与复现说明
  ├── notebooks/             # 探索性分析
  ├── src/                   # 策略实现
  ├── configs/               # 配置文件
  ├── requirements.txt       # 项目依赖
  └── outputs/               # 运行结果（可选）
  ```

### ideas/

**用途**：想法验证与快速原型

- 存放新想法的验证项目
- 最小结构：notebook + 可选 src/
- 允许不完美的代码和快速试错
- 推荐结构：
  ```
  ideas/<idea_name>/
  ├── README.md              # 想法描述
  ├── notebook.ipynb         # 主要探索
  └── src/                   # 可选：策略代码
  ```

### playground/

**用途**：快速实验与临时探索

- 完全自由的实验空间
- 无需遵循特定结构
- 无文档或版本控制要求
- 适合：
  - 数据探索
  - 指标计算
  - 快速原型
  - 临时调试

## 项目模板

使用 `_template/` 目录中的模板快速创建新项目：

```bash
# 复制模板
cp -r research/_template research/papers/my_paper
# 或
cp -r research/_template research/ideas/my_idea
```

模板包含：
- README.md 模板
- notebooks/ 目录
- src/ 目录（策略代码）
- configs/ 目录（配置文件）
- requirements.txt（依赖声明）

## 工作流

### 1. 创建项目

选择合适的目录（papers/ideas/playground）并创建项目目录。

### 2. 开发与探索

- **Notebook 探索**：使用 Jupyter 进行交互式数据探索
- **脚本开发**：在 src/ 中编写可复用的策略逻辑
- **配置管理**：在 configs/ 中管理参数和配置

### 3. 批量运行

使用 Python 脚本进行批量回测和参数扫描：

```bash
python src/strategy.py --config configs/default.yaml
```

### 4. 结果管理

- 默认输出到 `outputs/research/<project_name>/<run_id>/`
- 每次运行生成 `run_meta.json` 记录元数据（git hash、数据版本、配置等）
- 支持自定义输出路径

### 5. Upstreaming（可选）

当代码成熟时，可将通用组件上收到稳定内核：

- **因子函数** → `quantlab/alphas/`
- **工具函数** → `quantlab/` 相应模块
- **评估工具** → `quantlab/eval/`

上收前需满足：
- [ ] 代码通用性（移除硬编码路径）
- [ ] 最小测试覆盖
- [ ] 函数/类有 docstring
- [ ] 模块有 README

## 数据访问

### 研究侧数据

使用 `quantlab.data.FeatureLoader` 访问 Feature Store：

```python
from quantlab.data import FeatureLoader

loader = FeatureLoader(frequency="daily")
features = loader.load_multiple(["momentum", "value"])
```

### 回测行情

使用 `quantlab.engines.backtest` 进行回测：

```python
from quantlab.engines.backtest import HikyuuBacktestEngine

engine = HikyuuBacktestEngine()
result = engine.run(strategy, start_date, end_date)
```

### 数据版本管理

每次运行会记录数据版本信息：

```python
from quantlab.core.run_metadata import RunMetadata

meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="alphadb",  # 或 "hikyuu" 或 "mixed"
)
meta.save(output_dir)
```

## 依赖管理

### 项目级依赖

在项目目录中创建 `requirements.txt`：

```bash
# 安装项目依赖
pip install -r research/papers/my_paper/requirements.txt
```

### 隔离环境（推荐）

使用 conda 或 venv 为项目创建隔离环境：

```bash
# conda
conda create -n my_paper python=3.10
conda activate my_paper
pip install -r requirements.txt

# 或 venv
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 最佳实践

### 1. 清晰的项目结构

```
research/papers/my_paper/
├── README.md              # 论文信息、复现说明
├── notebooks/
│   ├── 01_exploration.ipynb
│   └── 02_analysis.ipynb
├── src/
│   ├── __init__.py
│   ├── strategy.py
│   └── utils.py
├── configs/
│   ├── default.yaml
│   └── tuning.yaml
├── requirements.txt
└── outputs/               # 运行结果
```

### 2. 版本控制

- 提交代码和配置到 git
- 不提交 outputs/ 和 .ipynb_checkpoints/
- 在 .gitignore 中排除大文件和临时文件

### 3. 可复现性

- 记录 random seed
- 使用 `run_meta.json` 追踪数据版本
- 在 README 中说明运行方式和依赖

### 4. 代码质量

- 使用有意义的变量名
- 添加注释说明复杂逻辑
- 定期重构和清理代码

### 5. 文档

- 在 README 中说明项目目标和关键发现
- 为函数添加 docstring
- 记录重要的设计决策

## 常见问题

### Q: 如何在 Notebook 中导入稳定内核？

A: 使用 bootstrap 模块自动设置导入路径：

```python
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

from quantlab.data import FeatureLoader
from quantlab.engines.backtest import HikyuuBacktestEngine
```

### Q: 如何在不同项目间共享数据？

A: 使用 `data/` 目录中的 Feature Store 和快照：

```python
from quantlab.data import FeatureLoader

# 按 snapshot_id 加载历史数据
loader = FeatureLoader(frequency="daily", snapshot_id="20240101_120000")
```

### Q: 如何将项目代码上收到稳定内核？

A: 遵循 upstreaming 检查清单：

1. 重构代码移除项目特定逻辑
2. 添加单元测试
3. 编写 docstring 和 README
4. 提交 PR 或讨论上收计划

### Q: 如何管理项目依赖？

A: 在项目目录中创建 `requirements.txt`，使用隔离环境：

```bash
pip install -r research/papers/my_paper/requirements.txt
```

## 相关文档

- [稳定内核文档](../docs/README.md)
- [数据基础设施](../docs/data_infra/README.md)
- [回测引擎](../src/quantlab/engines/backtest/README.md)
- [评估工具](../src/quantlab/eval/README.md)
