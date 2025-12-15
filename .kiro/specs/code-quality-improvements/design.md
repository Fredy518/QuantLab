# Design Document: QuantLab Code Quality Improvements

## Overview

本设计文档描述 QuantLab 代码质量改进的技术实现方案，基于需求文档中定义的 5 个核心需求。

### 设计原则

1. **最小侵入**：优先使用配置和环境变量，避免大规模重构
2. **向后兼容**：提供兼容层和迁移路径
3. **渐进式改进**：按优先级分阶段实施
4. **清晰标记**：未实现功能明确抛出异常

### 改进范围

- **安全层**：敏感凭证管理
- **正确性层**：回测引擎实现状态
- **打包层**：CLI 和依赖配置
- **代码规范层**：导入、日志、异常处理
- **文档层**：配置和文档一致性

---

## Architecture

### 配置管理架构

```
Environment Variables (highest priority)
    ↓
Config Files (.env, config.yaml)
    ↓
Explicit Parameters
    ↓
Safe Defaults (non-sensitive only)
```

### 包结构调整

```
Before:
quantlab_cli.py (root)  →  不会被打包

After:
src/quantlab/cli.py     →  会被打包
```

---

## Component Design

### 1. 敏感凭证管理 (Requirement 1)

#### 1.1 ConnectionManager 重构

**当前问题**：
```python
# src/data_infra/connection.py (line 36)
def get_connection(config=None):
    if config is None:
        config = {
            'host': 'localhost',
            'port': 5432,
            'database': 'alphadb',
            'user': 'postgres',
            'password': 'your_password_here'  # 硬编码密码！
        }
```

**设计方案**：

```python
# src/data_infra/connection.py

import os
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)

def get_connection(config: Optional[Dict] = None):
    """
    获取数据库连接
    
    配置优先级：
    1. 显式传入的 config 参数
    2. 环境变量 (ALPHADB_*)
    3. 配置文件 (.env 或 config.yaml)
    4. 安全默认值（仅非敏感信息）
    """
    if config is None:
        config = _load_db_config()
    
    # 验证必需字段
    _validate_config(config)
    
    # 记录连接信息（不包含密码）
    _log_connection_info(config)
    
    return _create_connection(config)

def _load_db_config() -> Dict:
    """从环境变量和配置文件加载配置
    
    使用 PostgreSQL 连接字符串格式：
    ALPHADB_URL=postgresql://user:password@host:port/database
    """
    # 可选：从 .env 文件加载
    env_file = os.path.join(os.getcwd(), '.env')
    if os.path.exists(env_file):
        from dotenv import load_dotenv
        load_dotenv(env_file)
    
    # 从 ALPHADB_URL 环境变量读取连接字符串
    db_url = os.getenv('ALPHADB_URL')
    if not db_url:
        raise ValueError(
            "ALPHADB_URL environment variable not set. "
            "Expected format: postgresql://user:password@host:port/database"
        )
    
    return _parse_db_url(db_url)

def _parse_db_url(url: str) -> Dict:
    """解析 PostgreSQL 连接字符串
    
    格式：postgresql://[user[:password]@][host][:port][/database]
    
    示例：
    - postgresql://postgres:mypass@localhost:5432/alphadb
    - postgresql://postgres@localhost/alphadb
    - postgresql://localhost/alphadb
    """
    from urllib.parse import urlparse
    
    # 支持 postgresql:// 和 postgres:// 两种格式
    if url.startswith('postgres://'):
        url = url.replace('postgres://', 'postgresql://', 1)
    
    try:
        parsed = urlparse(url)
        
        if parsed.scheme not in ('postgresql', 'postgres'):
            raise ValueError(f"Invalid database URL scheme: {parsed.scheme}")
        
        config = {
            'host': parsed.hostname or 'localhost',
            'port': parsed.port or 5432,
            'database': parsed.path.lstrip('/') or 'alphadb',
            'user': parsed.username or 'postgres',
            'password': parsed.password,  # 可能为 None
        }
        
        return config
    except Exception as e:
        raise ValueError(
            f"Failed to parse ALPHADB_URL: {e}. "
            f"Expected format: postgresql://user:password@host:port/database"
        )

def _validate_config(config: Dict) -> None:
    """验证配置完整性"""
    required_fields = ['host', 'port', 'database', 'user']
    missing = [f for f in required_fields if not config.get(f)]
    
    if missing:
        raise ValueError(
            f"Missing required database config fields: {missing}. "
            f"Please set via environment variables or config file."
        )
    
    # 密码验证（开发模式可选）
    if not config.get('password'):
        if os.getenv('QUANTLAB_DEV_MODE') == 'true':
            logger.warning(
                "Database password not set. Running in DEV mode with empty password. "
                "This is INSECURE and should only be used for local development."
            )
        else:
            raise ValueError(
                "Database password not set. Please set ALPHADB_PASSWORD environment variable "
                "or add to .env file. For local development, set QUANTLAB_DEV_MODE=true."
            )

def _log_connection_info(config: Dict) -> None:
    """记录连接信息（不包含密码）"""
    safe_config = {
        'host': config['host'],
        'port': config['port'],
        'database': config['database'],
        'user': config['user'],
        'password': '***' if config.get('password') else None
    }
    logger.info(f"Connecting to database: {safe_config}")
```

#### 1.2 环境变量配置示例

**使用 PostgreSQL 连接字符串（推荐）**：

```bash
# .env 文件
# PostgreSQL 连接字符串格式：postgresql://user:password@host:port/database
ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb

# 或使用 postgres:// 别名
# ALPHADB_URL=postgres://postgres:your_password@localhost:5432/alphadb

# Development Mode (allows empty password)
# QUANTLAB_DEV_MODE=true
```

**连接字符串格式说明**：
```
postgresql://[user[:password]@][host][:port][/database][?param=value]

示例：
- postgresql://postgres:mypass@localhost:5432/alphadb
- postgresql://postgres@localhost/alphadb (默认端口 5432)
- postgresql://localhost/alphadb (默认用户 postgres，默认端口 5432)
```



#### 1.3 文档更新

在 README.md 中添加配置说明：
```markdown
## Configuration

### Database Connection

QuantLab requires database credentials. Configure via:

1. **PostgreSQL Connection String** (recommended):
   ```bash
   # Using environment variable
   export ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
   
   # Or in .env file
   ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
   ```

2. **.env File** (recommended for development):
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   # ALPHADB_URL=postgresql://postgres:password@localhost:5432/alphadb
   ```

4. **Development Mode** (local only, insecure):
   ```bash
   export QUANTLAB_DEV_MODE=true
   # Allows empty password for local PostgreSQL
   ```

### Connection String Format

```
postgresql://[user[:password]@][host][:port][/database]

Examples:
- postgresql://postgres:mypass@localhost:5432/alphadb  (full)
- postgresql://postgres@localhost/alphadb              (default port)
- postgresql://localhost/alphadb                       (default user & port)
```
```

---

### 2. 回测引擎实现状态 (Requirement 2)

#### 2.1 当前问题分析

**伪实现代码**：
```python
# src/quantlab/engines/backtest/hikyuu_adapter.py (line 313)
def _extract_equity_curve(self, portfolio):
    # 伪代码：生成随机权益曲线
    dates = pd.date_range(start='2020-01-01', end='2023-12-31', freq='D')
    equity = 1000000 * (1 + np.random.normal(0.0005, 0.02, len(dates))).cumprod()
    return pd.Series(equity, index=dates)
```

**问题**：
- 随机生成结果，不可复现
- 与真实回测无关
- 误导用户

#### 2.2 设计方案：明确标记未实现

**方案 A：抛出 NotImplementedError（推荐）**

```python
# src/quantlab/engines/backtest/hikyuu_adapter.py

class HikyuuBacktestEngine(BacktestEngine):
    """hikyuu 回测引擎适配器
    
    状态：未实现（Stub）
    
    当前版本仅提供接口定义。真实实现需要：
    1. 从 hikyuu System 对象提取回测结果
    2. 从 TradeManager 提取交易记录
    3. 从 Performance 对象提取绩效指标
    
    临时方案：使用 strategy_lab 现有 runner
    """
    
    def __init__(self, store_path: str = "E:/stock"):
        self.provider = HikyuuProvider(store_path)
        logger.warning(
            "HikyuuBacktestEngine is a stub implementation. "
            "Use quantlab.strategy_lab.runner for real backtesting."
        )
    
    def run(
        self,
        strategy,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs
    ) -> BacktestResult:
        """运行回测（未实现）"""
        raise NotImplementedError(
            "HikyuuBacktestEngine is not yet implemented. "
            "Please use one of the following alternatives:\n"
            "1. quantlab.strategy_lab.runner.run_single() for hikyuu backtesting\n"
            "2. Implement real adapter by extracting data from hikyuu objects\n"
            "3. Use qlib adapter for ML-based strategies"
        )
```

**方案 B：返回标记的空结果（不推荐）**

```python
def run(self, strategy, start_date, end_date, initial_capital=1000000, **kwargs):
    """运行回测（桩实现）"""
    logger.warning("Using stub implementation - results are not real!")
    
    # 返回空结果，明确标记
    return BacktestResult(
        equity_curve=pd.Series(dtype=float),
        trades=pd.DataFrame(),
        positions=pd.DataFrame(),
        metrics={'is_stub': True, 'warning': 'Stub implementation'},
        logs=['WARNING: This is a stub implementation'],
        output_path=None,
        run_meta={'engine': 'hikyuu_stub', 'is_stub': True}
    )
```

#### 2.3 真实实现路径（可选）

如果要实现真实适配器，需要：

```python
def _extract_equity_curve_real(self, tm: hku.TradeManager) -> pd.Series:
    """从 hikyuu TradeManager 提取真实权益曲线"""
    # 实际实现需要调用 hikyuu API
    # 示例伪代码：
    funds_records = tm.getFundsRecord()  # 获取资金记录
    equity_curve = pd.Series(
        [record.total_assets for record in funds_records],
        index=[record.datetime for record in funds_records]
    )
    return equity_curve

def _extract_trades_real(self, tm: hku.TradeManager) -> pd.DataFrame:
    """从 hikyuu TradeManager 提取真实交易记录"""
    trade_list = tm.getTradeList()
    trades = pd.DataFrame([
        {
            'datetime': trade.datetime,
            'stock': trade.stock.market_code,
            'direction': 'BUY' if trade.business == hku.BUSINESS.BUY else 'SELL',
            'price': trade.realPrice,
            'quantity': trade.number,
            'amount': trade.cost
        }
        for trade in trade_list
    ])
    return trades
```

---

### 3. 打包和 CLI 配置 (Requirement 3)

#### 3.1 CLI 模块迁移

**迁移步骤**：

1. **创建新 CLI 模块**：
```python
# src/quantlab/cli.py

"""QuantLab CLI 入口点"""

import sys
from quantlab.strategy_lab.experiment.multi_index_timing import pipeline

# 任务映射（更新包名）
TASKS = {
    'run_experiment': 'quantlab.strategy_lab.experiment.multi_index_timing.pipeline:run_experiment',
    'analyze_results': 'quantlab.strategy_lab.experiment.multi_index_timing.pipeline:analyze_results',
    # ... 其他任务
}

def main():
    """CLI 主入口"""
    if len(sys.argv) < 2:
        print("Usage: quantlab <task_name> [args...]")
        print(f"Available tasks: {', '.join(TASKS.keys())}")
        sys.exit(1)
    
    task_name = sys.argv[1]
    if task_name not in TASKS:
        print(f"Unknown task: {task_name}")
        sys.exit(1)
    
    # 动态导入并执行任务
    module_path, func_name = TASKS[task_name].split(':')
    module = __import__(module_path, fromlist=[func_name])
    func = getattr(module, func_name)
    
    # 执行任务
    func(*sys.argv[2:])

if __name__ == '__main__':
    main()
```

2. **更新 pyproject.toml**：
```toml
[project.scripts]
quantlab = "quantlab.cli:main"
```

3. **创建兼容层（可选）**：
```python
# src/strategy_lab_hky/__init__.py (兼容层)

"""
Compatibility layer for old package name.

DEPRECATED: This module is deprecated. Use 'quantlab.strategy_lab' instead.
"""

import warnings
warnings.warn(
    "Package 'strategy_lab_hky' is deprecated. "
    "Use 'quantlab.strategy_lab' instead.",
    DeprecationWarning,
    stacklevel=2
)

# 重定向到新包
from quantlab import strategy_lab
```

#### 3.2 Python 版本统一

**更新 pyproject.toml**：
```toml
[project]
name = "quantlab"
requires-python = ">=3.10"

[project.classifiers]
"Programming Language :: Python :: 3.10"
"Programming Language :: Python :: 3.11"
"Programming Language :: Python :: 3.12"
```

**更新 README.md**：
```markdown
## Requirements

- Python 3.10+
- PostgreSQL 12+
```

**修复类型注解**：
```python
# 保持 Python 3.10+ 语法
from typing import Optional

def foo(x: str | None) -> int:  # 3.10+ 语法
    pass

# 或使用 Optional（3.9+ 兼容）
def foo(x: Optional[str]) -> int:
    pass
```

#### 3.3 依赖边界管理

**核心依赖 vs 可选依赖**：

```toml
[project]
dependencies = [
    "pandas>=1.5.0",
    "numpy>=1.23.0",
    "scipy>=1.9.0",  # 移至核心（eval 模块需要）
    "pyyaml>=6.0",
    "python-dotenv>=1.0.0",  # 新增：环境变量支持
]

[project.optional-dependencies]
data = [
    "pyarrow>=10.0.0",
    "tables>=3.8.0",
]
ml = [
    "scikit-learn>=1.2.0",
    "autogluon>=0.8.0",
]
backtest = [
    "hikyuu>=1.3.0",
    "qlib>=0.9.0",
]
dev = [
    "pytest>=7.0.0",
    "hypothesis>=6.0.0",
    "black>=23.0.0",
]
```

**延迟导入示例**（如果保持可选）：

```python
# src/quantlab/eval/factor.py

def evaluate_factor(factor, returns, **kwargs):
    """评估因子"""
    try:
        from scipy import stats
    except ImportError:
        raise ImportError(
            "scipy is required for factor evaluation. "
            "Install with: pip install quantlab[data]"
        )
    
    # 使用 scipy
    ic = factor.corr(returns, method='spearman')
    # ...
```

#### 3.4 包排除配置

**更新 pyproject.toml**：
```toml
[tool.setuptools.packages.find]
where = ["src"]
include = ["quantlab*", "data_infra*"]
exclude = [
    "*.tests",
    "*.tests.*",
    "tests.*",
    "tests",
    "quantlab.strategy_lab.tests*",
    "data_infra.tests*",
]
```

---

### 4. 代码规范改进 (Requirement 4)

#### 4.1 移除 sys.path 注入

**问题代码**：
```python
# src/quantlab/strategy_lab/analysis/attribution.py (line 15)
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))
```

**解决方案**：

1. **库代码**：完全移除 sys.path 修改
2. **入口脚本**：使用 bootstrap
3. **测试代码**：使用 pytest 的 pythonpath 配置

```python
# 库代码：直接使用相对或绝对导入
from quantlab.core import PathManager
from data_infra import connection

# 入口脚本/Notebook：
from quantlab.core.bootstrap import setup_import_path
setup_import_path()
```

**pytest 配置**：
```ini
# pytest.ini
[pytest]
pythonpath = src
```

#### 4.2 替换通配符导入

**问题代码**：
```python
# src/quantlab/strategy_lab/components/__init__.py
from .selector import *
from .signal_generator import *
from .position_sizer import *
```

**解决方案**：

```python
# 方案 A：显式导入（推荐）
from .selector import StockSelector, UniverseSelector
from .signal_generator import SignalGenerator, TrendSignal
from .position_sizer import PositionSizer, EqualWeightSizer

__all__ = [
    'StockSelector',
    'UniverseSelector',
    'SignalGenerator',
    'TrendSignal',
    'PositionSizer',
    'EqualWeightSizer',
]

# 方案 B：保留通配符但定义 __all__
from .selector import *
from .signal_generator import *
from .position_sizer import *

__all__ = [
    # 从各模块导出的名称
    'StockSelector',
    'UniverseSelector',
    # ...
]
```

#### 4.3 替换 print 为 logging

**问题代码**：
```python
# src/quantlab/strategy_lab/core/data_adapter.py (line 21)
print("Loading data adapter...")

# src/quantlab/eval/robustness.py (line 340)
print(f"Testing parameter: {param}")
```

**解决方案**：

```python
import logging

logger = logging.getLogger(__name__)

# 替换 print
logger.info("Loading data adapter...")
logger.debug(f"Testing parameter: {param}")

# 导入时的 print 改为 debug 或移除
# print("Module loaded")  # 移除
logger.debug("Module loaded")  # 或改为 debug
```

#### 4.4 修复静默异常

**问题代码**：
```python
# src/data_infra/registry.py (line 322)
try:
    dataset = load_dataset(name)
except Exception:
    pass  # 静默吞异常
```

**解决方案**：

```python
import logging

logger = logging.getLogger(__name__)

try:
    dataset = load_dataset(name)
except FileNotFoundError as e:
    logger.warning(f"Dataset {name} not found: {e}")
    return None
except Exception as e:
    logger.error(f"Failed to load dataset {name}: {e}", exc_info=True)
    raise  # 或返回 None，取决于业务逻辑
```

#### 4.5 移除硬编码路径

**问题代码**：
```python
# src/quantlab/strategy_lab/configs/exploration_config.py (line 17)
PROJECT_ROOT = Path(r"E:\QuantLab")

# 导入时副作用
CACHE_DIR.mkdir(parents=True, exist_ok=True)
random.seed(42)
warnings.filterwarnings('ignore')
```

**解决方案**：

```python
# 使用 PathManager
from quantlab.core.paths import PathManager

PROJECT_ROOT = PathManager.PROJECT_ROOT
CACHE_DIR = PathManager.DATA_DIR / "cache"

# 移除导入时副作用，改为显式函数
def setup_exploration_env(seed: int = 42):
    """设置探索环境"""
    PathManager.ensure_dir(CACHE_DIR)
    random.seed(seed)
    warnings.filterwarnings('ignore', category=FutureWarning)
    logger.info(f"Exploration environment initialized with seed={seed}")
```

---

### 5. 配置和文档统一 (Requirement 5)

#### 5.1 统一 pytest 配置

**决策**：保留 pytest.ini 作为唯一配置源

**删除 pyproject.toml 中的 pytest 配置**：
```toml
# 删除这部分
# [tool.pytest.ini_options]
# testpaths = ["tests"]
# python_files = ["test_*.py"]
```

**保留并完善 pytest.ini**：
```ini
[pytest]
pythonpath = src
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
markers =
    integration: marks tests as integration tests (deselect with '-m "not integration"')
    slow: marks tests as slow (deselect with '-m "not slow"')
addopts = 
    --strict-markers
    --tb=short
    -v
```

#### 5.2 更新文档包名

**全局搜索替换**：
```bash
# 搜索旧包名
rg "strategy_lab_hky" --type md

# 替换为新包名
# docs/strategy_lab/README.md
# README.md
# 等等
```

**示例**：
```markdown
# Before
from strategy_lab_hky.runner import run_single

# After
from quantlab.strategy_lab.runner import run_single
```

#### 5.3 TODO 管理

**创建 ROADMAP.md**：
```markdown
# QuantLab Roadmap

## Technical Debt

### High Priority
- [ ] Implement real hikyuu backtest adapter
- [ ] Add transaction cost model
- [ ] Implement slippage model

### Medium Priority
- [ ] Integrate trading calendar from alphadb
- [ ] Add more factor evaluation metrics
- [ ] Improve error messages

### Low Priority
- [ ] Optimize data loading performance
- [ ] Add more examples
```

**在代码中引用**：
```python
# src/data_infra/cleaners/alignment.py (line 198)
# TODO: 交易日历接入 - 见 ROADMAP.md #交易日历
```

#### 5.4 依赖文档

**更新 README.md**：
```markdown
## Installation

### Minimal Installation
```bash
pip install quantlab
```

### With Optional Features
```bash
# Data processing
pip install quantlab[data]

# Machine learning
pip install quantlab[ml]

# Backtesting
pip install quantlab[backtest]

# Development
pip install quantlab[dev]

# All features
pip install quantlab[data,ml,backtest,dev]
```

### Core Dependencies
- pandas, numpy, scipy: Data processing and analysis
- pyyaml: Configuration management
- python-dotenv: Environment variable support

### Optional Dependencies
- pyarrow, tables: High-performance data storage
- scikit-learn, autogluon: Machine learning
- hikyuu, qlib: Backtesting engines
```

---

## Testing Strategy

### 单元测试

```python
# tests/test_connection.py

def test_connection_missing_password():
    """测试缺失密码时的错误处理"""
    with pytest.raises(ValueError, match="password not set"):
        get_connection({'host': 'localhost', 'user': 'test'})

def test_connection_dev_mode():
    """测试开发模式允许空密码"""
    os.environ['QUANTLAB_DEV_MODE'] = 'true'
    conn = get_connection({'host': 'localhost', 'user': 'test'})
    assert conn is not None

def test_hikyuu_engine_not_implemented():
    """测试回测引擎抛出 NotImplementedError"""
    engine = HikyuuBacktestEngine()
    with pytest.raises(NotImplementedError, match="not yet implemented"):
        engine.run(None, datetime.now(), datetime.now())
```

### 集成测试

```python
# tests/integration/test_cli.py

@pytest.mark.integration
def test_cli_installed():
    """测试 CLI 安装后可用"""
    result = subprocess.run(['quantlab', '--help'], capture_output=True)
    assert result.returncode == 0
    assert b'Usage: quantlab' in result.stdout
```

---

## Migration Guide

### 开发者迁移步骤

1. **更新环境变量**：
   ```bash
   cp .env.example .env
   # 编辑 .env 添加数据库密码
   ```

2. **更新导入语句**：
   ```python
   # Old
   from strategy_lab_hky.runner import run_single
   
   # New
   from quantlab.strategy_lab.runner import run_single
   ```

3. **移除 sys.path 修改**：
   ```python
   # Old
   import sys
   sys.path.insert(0, ...)
   
   # New (in scripts/notebooks only)
   from quantlab.core.bootstrap import setup_import_path
   setup_import_path()
   ```

4. **更新 CLI 使用**：
   ```bash
   # Old
   python quantlab_cli.py run_experiment
   
   # New
   quantlab run_experiment
   ```

### 用户迁移步骤

1. **重新安装**：
   ```bash
   pip uninstall quantlab
   pip install quantlab[data,ml,backtest]
   ```

2. **配置环境变量**：
   ```bash
   export ALPHADB_PASSWORD=your_password
   ```

3. **更新脚本**：
   - 更新包名导入
   - 使用新 CLI 命令

---

## Implementation Phases

### Phase 1: 安全和可交付（1-2 天）
- [ ] 重构 ConnectionManager
- [ ] 创建 .env.example
- [ ] 迁移 CLI 到 src/
- [ ] 更新 pyproject.toml
- [ ] 统一 Python 版本声明

### Phase 2: 正确性（1 天）
- [ ] 标记回测引擎为 NotImplementedError
- [ ] 更新文档说明替代方案
- [ ] 添加单元测试

### Phase 3: 代码规范（2-3 天）
- [ ] 移除 sys.path 注入
- [ ] 替换通配符导入
- [ ] 替换 print 为 logging
- [ ] 修复静默异常
- [ ] 移除硬编码路径

### Phase 4: 文档和配置（1 天）
- [ ] 统一 pytest 配置
- [ ] 更新文档包名
- [ ] 创建 ROADMAP.md
- [ ] 更新 README.md

---

## Rollback Plan

如果改进导致问题：

1. **配置回滚**：恢复硬编码配置（临时）
2. **CLI 回滚**：保留根目录 quantlab_cli.py
3. **导入回滚**：保留兼容层
4. **版本回滚**：降级 Python 版本声明

---

## Success Metrics

- [ ] 无硬编码密码（安全扫描通过）
- [ ] pip install 后 CLI 可用
- [ ] 所有单元测试通过
- [ ] 文档和代码一致
- [ ] 无导入时副作用
