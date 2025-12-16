# QuantLab 使用示例

本目录包含 QuantLab 新架构的完整使用示例，展示如何使用稳定内核的各个模块。

## 📚 示例列表

### 1. 数据源提供者示例

**文件**: `data_providers_demo.py`

演示如何使用数据源提供者接口访问不同的数据源。

**关键概念**:
- `ResearchDataProvider` - 研究侧数据提供者（返回 DataFrame）
- `BacktestDataProvider` - 回测侧数据提供者（返回引擎原生对象）
- `PostgresRawProvider` - alphadb 数据提供者
- `HikyuuProvider` - hikyuu store 数据提供者

**运行方式**:
```bash
python examples/data_providers_demo.py
```

**学习内容**:
- 如何创建自定义数据提供者
- 研究侧和回测侧数据提供者的区别
- 数据源接口设计理念

---

### 2. 运行元数据管理示例

**文件**: `run_metadata_demo.py`

演示如何使用 `RunMetadata` 类记录实验的完整元数据，确保实验可复现。

**关键概念**:
- `RunMetadata` - 运行元数据类
- `price_source` - 价格来源声明（alphadb/hikyuu/mixed）
- `run_meta.json` - 元数据文件
- 复现性管理

**运行方式**:
```bash
python examples/run_metadata_demo.py
```

**学习内容**:
- 如何创建和保存运行元数据
- 如何处理混合价格来源
- 如何使用元数据复现实验
- 路径管理工具的使用

---

### 3. qlib PostgreSQL 提供者示例

**文件**: `qlib_postgres_provider_demo.py`

演示如何使用 `QlibPostgresProvider` 进行 qlib 快速模式回测。

**关键概念**:
- `QlibPostgresProvider` - qlib 快速模式（直连 alphadb）
- 实时数据获取
- 灵活的参数调整

**运行方式**:
```bash
python examples/qlib_postgres_provider_demo.py
```

**学习内容**:
- 如何使用 qlib 快速模式
- 如何获取交易日历和特征数据
- 错误处理和日期格式灵活性
- 单个/多个证券数据获取

---

### 4. HikyuuProvider 分钟级行情演示

**文件**: `hikyuu_provider_demo.ipynb`

交互式 Jupyter Notebook，演示如何使用 `HikyuuProvider` 获取分钟级行情数据。

**关键概念**:
- `HikyuuProvider` - hikyuu store 数据提供者
- 分钟级数据获取
- DataFrame 转换
- 数据分析

**运行方式**:
```bash
jupyter notebook examples/hikyuu_provider_demo.ipynb
```

**学习内容**:
- 如何初始化 HikyuuProvider
- 如何获取不同频率的 K 线数据
- 如何进行基本的数据分析
- 性能优化建议

**相关文档**:
- `DEMO_QUICKSTART.md` - 5 分钟快速开始
- `README_HIKYUU_DEMO.md` - 详细使用指南
- `HIKYUU_DEMO_SUMMARY.md` - 功能总结

---

### 5. 稳健性检验示例

**文件**: `robustness_check_demo.py`

演示如何使用 `quantlab.eval.robustness` 模块进行稳健性检验。

**关键概念**:
- `check_robustness()` - 完整的稳健性检验
- 参数敏感性分析
- 稳定性分析
- Walk-Forward 分析

**运行方式**:
```bash
python examples/robustness_check_demo.py
```

**学习内容**:
- 如何进行参数敏感性分析
- 如何进行稳定性分析
- 如何进行完整的稳健性检验
- 如何解读稳健性报告

---

### 6. Alpha158 因子集成示例

**文件**: `alpha158_demo.py`

演示如何在 QuantLab 中使用 qlib 的 Alpha158 因子集（158 个技术因子）。

**关键概念**:
- `Alpha158Provider` - Alpha158 因子提供者
- `QlibStoreBuilder` - qlib 数据物化工具
- qlib 机器学习 workflow
- 因子集成与评估

**运行方式**:
```bash
python examples/alpha158_demo.py
```

**学习内容**:
- 如何使用 Alpha158 因子集
- 如何构建和使用 qlib_store
- 如何将 Alpha158 用于机器学习
- 如何与 QuantLab 评估工具集成

**前置要求**:
- 安装 qlib: `pip install qlib-ai`
- 配置 alphadb 数据库连接

---

## 🚀 快速开始

### 第一步：设置环境

```bash
# 克隆项目
git clone https://github.com/your-repo/QuantLab.git
cd QuantLab

# 安装依赖
pip install -r requirements.txt

# 配置数据库连接
# 编辑 src/data_infra/connection.py
```

### 第二步：运行第一个示例

```bash
# 运行数据提供者示例
python examples/data_providers_demo.py

# 运行运行元数据示例
python examples/run_metadata_demo.py
```

### 第三步：探索 Notebook 示例

```bash
# 启动 Jupyter
jupyter notebook examples/

# 打开 hikyuu_provider_demo.ipynb
```

---

## 📖 学习路径

### 初级（了解基础）

1. **数据源提供者** (`data_providers_demo.py`)
   - 了解数据源接口设计
   - 理解研究侧和回测侧的区别

2. **运行元数据** (`run_metadata_demo.py`)
   - 学习如何记录实验信息
   - 理解复现性的重要性

### 中级（实践应用）

3. **qlib 快速模式** (`qlib_postgres_provider_demo.py`)
   - 学习如何使用 qlib 进行快速试错
   - 理解数据获取的灵活性

4. **HikyuuProvider** (`hikyuu_provider_demo.ipynb`)
   - 学习如何获取分钟级数据
   - 进行基本的数据分析

5. **Alpha158 因子集** (`alpha158_demo.py`)
   - 学习如何使用 qlib 内置因子集
   - 理解因子工程与机器学习流程

### 高级（深入优化）

6. **稳健性检验** (`robustness_check_demo.py`)
   - 学习如何进行参数优化
   - 理解策略的稳定性评估

---

## 🔄 导入路径说明

所有示例都使用新的导入路径。如果你有旧代码，请参考 [`docs/MIGRATION_GUIDE.md`](../docs/MIGRATION_GUIDE.md) 进行迁移。

### 新导入方式

```python
# 基础设施
from quantlab.core.bootstrap import setup_import_path
from quantlab.core.paths import PathManager
from quantlab.core.run_metadata import RunMetadata

# 数据访问
from quantlab.data.providers import PostgresRawProvider, HikyuuProvider
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder

# 回测引擎
from quantlab.engines.backtest import HikyuuBacktestEngine, BacktestResult

# 评估工具
from quantlab.eval.factor import evaluate_factor
from quantlab.eval.strategy import evaluate_strategy
from quantlab.eval.robustness import check_robustness

# qlib 适配器
from quantlab.engines.backtest.qlib_adapter import QlibPostgresProvider, QlibStoreBuilder
```

### 旧导入方式（已弃用）

```python
# ❌ 不推荐
from src.quantlab.strategy_lab.runner import SingleRunner
from src.quantlab.strategy_lab.analysis import FeatureEvaluator
```

---

## 💡 常见问题

### Q1: 如何在自己的项目中使用这些示例？

**A**: 
1. 复制相关示例代码到你的项目
2. 根据 `docs/MIGRATION_GUIDE.md` 更新导入路径
3. 根据你的数据源调整参数

### Q2: 示例中的数据从哪里来？

**A**: 
- `PostgresRawProvider` 示例：从 alphadb 读取
- `HikyuuProvider` 示例：从 hikyuu store 读取
- 其他示例：使用模拟数据

### Q3: 如何处理数据库连接错误？

**A**: 
1. 检查 `src/data_infra/connection.py` 中的连接参数
2. 确保 PostgreSQL 服务正在运行
3. 验证数据库用户名和密码

### Q4: 如何在 Notebook 中使用这些示例？

**A**: 
```python
# 在 Notebook 开头添加
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

# 然后导入所需模块
from quantlab.data.providers import PostgresRawProvider
# ...
```

### Q5: 示例代码可以直接用于生产环境吗？

**A**: 
- 示例代码主要用于学习和演示
- 生产环境需要添加错误处理、日志、监控等
- 参考 `research/_template/` 中的项目模板了解最佳实践

---

## 📚 相关文档

- [`README.md`](../README.md) - 项目总体介绍
- [`docs/MIGRATION_GUIDE.md`](../docs/MIGRATION_GUIDE.md) - 迁移指南
- [`docs/data_infra/README.md`](../docs/data_infra/README.md) - 数据基础设施文档
- [`research/_template/`](../research/_template/) - 项目模板

---

## 🤝 贡献

如果你有新的示例或改进建议，欢迎提交 Pull Request！

---

## 📝 许可证

本项目仅供学习和研究使用。

