# 实现注意事项

本文档补充了从"规范"到"实施"的关键细节，确保实现过程中不会遗漏重要的技术决策。

## 1. 工厂模式实现

### ❌ 错误做法

```python
# 不要这样做！
class TrainerFactory:
    _trainers = {
        'lightgbm': 'LGBMTrainer',  # 字符串映射
        'random_forest': 'RFTrainer',
    }
    
    @classmethod
    def create_trainer(cls, model_type: str, config: dict):
        trainer_class = cls._trainers[model_type]  # 这是字符串，不是类
        return trainer_class(config)  # 会报错！
```

### ✅ 正确做法

```python
from typing import Type, Dict

class TrainerFactory:
    # 存放类对象，而非字符串
    _trainers: Dict[str, Type[BaseTrainer]] = {}
    
    @classmethod
    def register(cls, model_type: str, trainer_class: Type[BaseTrainer]):
        """注册训练器类"""
        cls._trainers[model_type] = trainer_class
    
    @classmethod
    def create_trainer(cls, model_type: str, config: dict) -> BaseTrainer:
        """创建训练器"""
        if model_type not in cls._trainers:
            raise ValueError(f"Unsupported model type: {model_type}")
        trainer_class = cls._trainers[model_type]
        return trainer_class(config)

# 在 model/__init__.py 中初始化
from .lgbm import LGBMTrainer
from .sklearn_tree import RFTrainer, DTTrainer

TrainerFactory.register('lightgbm', LGBMTrainer)
TrainerFactory.register('random_forest', RFTrainer)
TrainerFactory.register('decision_tree', DTTrainer)
```

### 优点

- **避免循环导入**：工厂类不需要直接导入所有实现类
- **易于扩展**：新增模型类型只需调用 `register()` 方法
- **类型安全**：使用 `Type[BaseTrainer]` 进行类型检查

### 同样适用于

- `RunnerFactory`
- 任何其他工厂类

---

## 2. BaseRunner 的配置参数

### 问题

设计文档中 `_load_config()` 的示例代码不够清晰，容易导致实现时的混淆。

### 解决方案

**支持两种输入类型**：

```python
from typing import Union

class BaseRunner(ABC):
    def __init__(self, config: Union[str, dict]):
        """
        初始化运行器
        
        Args:
            config: 配置路径（str）或已解析的配置字典（dict）
                   - 若为 str，则视为配置文件路径，由 _load_config() 加载
                   - 若为 dict，则直接使用
        """
        self.config = config
    
    def _load_config(self) -> dict:
        """
        加载配置（模板方法）
        
        支持两种输入：
        - self.config 为 str：视为路径，通过 ConfigManager.load_config() 加载
        - self.config 为 dict：直接返回
        """
        if isinstance(self.config, str):
            return ConfigManager.load_config(self.config)
        elif isinstance(self.config, dict):
            return self.config
        else:
            raise TypeError(f"config must be str or dict, got {type(self.config)}")
```

### 使用示例

```python
# 方式 1：传入配置文件路径
runner = SingleRunner('configs/global.yaml')
result = runner.run()

# 方式 2：传入已解析的配置字典
config = ConfigManager.load_config('configs/global.yaml')
runner = SingleRunner(config)
result = runner.run()
```

### 优点

- **灵活性**：支持两种常见的使用方式
- **清晰性**：通过类型标注明确表示支持的输入类型
- **可测试性**：单元测试可以直接传入 dict，无需创建临时文件

---

## 3. 目录清理策略

### 问题

"删除目录但保留 facade"的表述不够具体，容易导致误解。

### 解决方案

**分阶段清理**：

#### 第 1 步：创建 Facade（Phase 2-5 中已完成）

```
features/
├── __init__.py          # ← Facade 文件
│   # 内容：from strategy_lab_hky.data import *
└── (其他旧文件)

data/
├── __init__.py
├── feature_loader.py    # ← 新位置
├── feature_builder.py
└── ...
```

#### 第 2 步：迁移所有导入（Phase 8 中完成）

- 所有内部代码改为导入新位置
- 外部代码可继续使用旧导入（通过 facade）

#### 第 3 步：清理旧文件（Phase 13 中执行）

```
features/
├── __init__.py          # ← 保留 Facade
└── (删除所有其他文件)

data/
├── __init__.py
├── feature_loader.py    # ← 新位置
├── feature_builder.py
└── ...
```

### 具体操作

```bash
# 保留 facade 文件
rm -f features/feature_loader.py
rm -f features/feature_builder.py
rm -f features/feature_store.py
rm -f features/transforms.py
# 但保留 features/__init__.py

# 同样处理其他目录
rm -f ml_models/*.py  # 除了 __init__.py
rm -f analyzers/*.py  # 除了 __init__.py
rm -f runners/*.py    # 除了 __init__.py
```

### Facade 文件示例

```python
# features/__init__.py（deprecated）
"""
向后兼容 facade

此模块已迁移到 strategy_lab_hky.data
请使用：from strategy_lab_hky.data import FeatureLoader
"""

import warnings

warnings.warn(
    "strategy_lab_hky.features is deprecated, use strategy_lab_hky.data instead",
    DeprecationWarning,
    stacklevel=2
)

# 重新导出所有公共接口
from strategy_lab_hky.data import (
    FeatureLoader,
    FeatureBuilder,
    FeatureStore,
    DataAdapter,
)

__all__ = [
    'FeatureLoader',
    'FeatureBuilder',
    'FeatureStore',
    'DataAdapter',
]
```

---

## 4. CLI 调用路径

### 问题

重构后需要支持新旧两种调用方式，但文档中没有明确说明如何验证。

### 解决方案

**两种调用方式都应该工作**：

```bash
# 新方式（推荐）
python -m strategy_lab_hky.runner.run_single --config configs/global.yaml

# 旧方式（兼容，通过 facade）
python -m strategy_lab_hky.runners.run_single --config configs/global.yaml
```

### 实现方式

#### 方式 1：runners 包作为 facade

```
runners/
├── __init__.py          # 导入并重新导出 runner 中的所有内容
├── run_single.py        # 导入 runner.run_single 并重新导出
├── run_batch.py         # 导入 runner.run_batch 并重新导出
└── ...

runner/
├── __init__.py
├── base_runner.py
├── run_single.py        # 真实实现
├── run_batch.py         # 真实实现
└── ...
```

#### 方式 2：runners/__init__.py 的内容

```python
# runners/__init__.py（deprecated）
"""
向后兼容 facade

此模块已迁移到 strategy_lab_hky.runner
请使用：python -m strategy_lab_hky.runner.run_single
"""

import warnings

warnings.warn(
    "strategy_lab_hky.runners is deprecated, use strategy_lab_hky.runner instead",
    DeprecationWarning,
    stacklevel=2
)

# 重新导出所有公共接口
from strategy_lab_hky.runner import (
    BaseRunner,
    RunnerFactory,
    RunStatus,
    RunResult,
)

__all__ = [
    'BaseRunner',
    'RunnerFactory',
    'RunStatus',
    'RunResult',
]
```

#### 方式 3：runners/run_single.py 的内容

```python
# runners/run_single.py（deprecated）
"""
向后兼容 facade

此模块已迁移到 strategy_lab_hky.runner.run_single
"""

import warnings

warnings.warn(
    "strategy_lab_hky.runners.run_single is deprecated, "
    "use strategy_lab_hky.runner.run_single instead",
    DeprecationWarning,
    stacklevel=2
)

# 重新导出所有公共接口
from strategy_lab_hky.runner.run_single import *
```

### 验证方式

在 Phase 29.4 中执行以下验证：

```bash
# 测试新方式
python -m strategy_lab_hky.runner.run_single --help
python -m strategy_lab_hky.runner.run_batch --help

# 测试旧方式（应该有 deprecation warning）
python -m strategy_lab_hky.runners.run_single --help
python -m strategy_lab_hky.runners.run_batch --help

# 两种方式应该产生相同的结果
python -m strategy_lab_hky.runner.run_single --config test.yaml > new.log
python -m strategy_lab_hky.runners.run_single --config test.yaml > old.log
diff new.log old.log  # 应该相同（除了 deprecation warning）
```

### 文档建议

在 README.md 和 API 文档中：

```markdown
## 运行器

### 推荐用法（新）

\`\`\`bash
python -m strategy_lab_hky.runner.run_single --config configs/global.yaml
\`\`\`

### 兼容用法（已弃用）

\`\`\`bash
# 不推荐，将在未来版本中移除
python -m strategy_lab_hky.runners.run_single --config configs/global.yaml
\`\`\`
```

---

## 5. 导入路径约定

### 原则

**始终使用绝对导入，包含完整的包名前缀**：

```python
# ✅ 正确
from strategy_lab_hky.data import FeatureLoader
from strategy_lab_hky.model import TrainerFactory
from strategy_lab_hky.runner import BaseRunner

# ❌ 错误（容易与顶层 data/ 目录混淆）
from data import FeatureLoader
from model import TrainerFactory
```

### 原因

- 避免与顶层 `data/` 目录混淆
- 明确表示导入来自 strategy_lab_hky 包
- 便于 IDE 自动补全和代码导航

---

## 6. 异常处理

### 异常类定义位置

```
core/
├── __init__.py
├── exceptions.py        # ← 所有异常类定义在这里
├── config_manager.py
└── ...
```

### 异常类示例

```python
# core/exceptions.py

class StrategyLabError(Exception):
    """Strategy Lab 基础异常"""
    pass

class ConfigError(StrategyLabError):
    """配置相关异常"""
    pass

class ConfigValidationError(ConfigError):
    """配置验证失败"""
    pass

class ConfigNotFoundError(ConfigError):
    """配置文件不存在"""
    pass

class TrainerError(StrategyLabError):
    """训练器相关异常"""
    pass

class RunnerError(StrategyLabError):
    """运行器相关异常"""
    pass
```

### 使用示例

```python
# core/config_manager.py
from .exceptions import ConfigValidationError, ConfigNotFoundError

class ConfigManager:
    @staticmethod
    def load_config(path: str) -> dict:
        if not os.path.exists(path):
            raise ConfigNotFoundError(f"Config file not found: {path}")
        # ...
    
    @staticmethod
    def validate_config(config: dict, schema: dict) -> dict:
        # 验证逻辑
        if not valid:
            raise ConfigValidationError(f"Invalid config: {error_msg}")
        return config
```

---

## 7. 检查清单

在开始实施前，请确认以下事项：

- [ ] 理解工厂模式的正确实现方式（注册模式）
- [ ] 理解 BaseRunner 支持两种配置输入类型
- [ ] 理解目录清理的分阶段策略（保留 facade）
- [ ] 理解 CLI 调用路径的兼容性要求
- [ ] 理解导入路径的约定（绝对导入）
- [ ] 理解异常类的定义和使用位置

---

## 8. 常见陷阱

### 陷阱 1：工厂类中的字符串映射

**问题**：使用字符串映射而非类对象
**后果**：运行时报错 `'str' object is not callable`
**解决**：使用注册模式，存放类对象

### 陷阱 2：BaseRunner 的配置参数类型不一致

**问题**：有时传入 str，有时传入 dict，但 `_load_config()` 没有处理两种情况
**后果**：某些调用方式会报错
**解决**：在 `_load_config()` 中检查类型，支持两种输入

### 陷阱 3：删除目录时误删 facade 文件

**问题**：在清理旧目录时不小心删除了 `__init__.py`
**后果**：旧代码无法导入，向后兼容性破坏
**解决**：明确指定要删除的文件，保留 `__init__.py`

### 陷阱 4：忘记更新 CLI 调用路径的文档

**问题**：用户仍然使用旧的调用方式，但文档没有说明
**后果**：用户困惑，支持负担增加
**解决**：在文档中明确标记新旧方式，推荐新方式

### 陷阱 5：导入路径混乱

**问题**：有时使用相对导入，有时使用绝对导入，有时省略包名
**后果**：代码难以维护，容易产生循环导入
**解决**：统一使用绝对导入，包含完整包名

---

## 总结

这些实现注意事项确保了从"规范"到"代码"的平稳过渡。在开始编码前，请仔细阅读本文档，避免常见陷阱。

