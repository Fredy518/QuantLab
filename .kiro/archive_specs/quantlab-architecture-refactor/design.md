# Design Document: QuantLab Architecture Refactor

## Overview

本设计文档描述 QuantLab 项目架构调整的技术实现方案。该方案分三阶段实施：

1. **Phase 1 (高优先级)**: 统一输出目录结构，解决 `outputs/`、`results/`、`test_outputs/`、`AutogluonModels/` 多处散落的问题
2. **Phase 2 (中优先级)**: 提升可用性，包括统一 CLI 入口、脚本整理、配置集中
3. **Phase 3 (低优先级)**: 目录与包现代化，引入 `src/` 布局和 `pyproject.toml`

核心设计原则：
- **渐进式迁移**: 通过兼容层确保旧路径在过渡期内可用
- **最小破坏性**: 优先修改配置和默认值，而非大规模重写代码
- **清晰的语义边界**: Feature_Store (`data/`) vs 实验产物 (`outputs/`)

## Architecture

### Target Directory Structure

```text
QuantLab/
├── configs/                    # 业务配置统一管理
│   ├── strategy/               # 策略/实验配置
│   └── data/                   # 数据 schema
├── data/                       # Feature Store
│   ├── daily/
│   ├── weekly/
│   ├── monthly/
│   └── standardized/           # 吸收 root standardized/
├── outputs/                    # 运行产物（.gitignore）
│   ├── experiments/            # 实验结果
│   ├── models/                 # ML 模型
│   │   └── AutogluonModels/
│   └── tests/                  # 测试输出
│       └── coverage/
├── scripts/
│   ├── data_infra/
│   └── strategy_lab/
├── src/                        # Phase 3: 源码
│   ├── data_infra/
│   └── quantlab/
│       └── strategy_lab/
├── docs/
│   ├── roadmap/
│   └── strategy_lab/
├── archive/                    # 历史归档
├── quantlab_cli.py             # CLI 入口
└── pyproject.toml              # Phase 3: 包管理
```

### Data Flow Diagram

```mermaid
flowchart LR
    subgraph DataInfra["data_infra"]
        DP[DataPipeline]
    end
    
    subgraph FeatureStore["data/ (Feature Store)"]
        Daily[daily/]
        Weekly[weekly/]
        Monthly[monthly/]
        Std[standardized/]
    end
    
    subgraph StrategyLab["strategy_lab_hky"]
        Runner[Runner]
        Pipeline[Experiment Pipeline]
    end
    
    subgraph Outputs["outputs/"]
        Exp[experiments/]
        Models[models/]
        Tests[tests/]
    end
    
    DP --> Daily
    DP --> Weekly
    DP --> Monthly
    DP --> Std
    
    Daily --> Runner
    Std --> Runner
    Runner --> Exp
    Runner --> Models
    
    Pipeline --> Exp
    Pipeline --> Models
```

## Components and Interfaces

### 0. ProjectRoot (Phase 1 - Foundation)

集中管理项目根目录定位逻辑，所有 Resolver 共用此模块。

```python
# strategy_lab_hky/core/project_root.py

from pathlib import Path
from functools import lru_cache

@lru_cache(maxsize=1)
def get_project_root() -> Path:
    """
    获取项目根目录。
    
    定位策略：
    1. 当前布局：从 core/ 向上 2 层 (strategy_lab_hky/core/ -> QuantLab/)
    2. Phase 3 src 布局：从 core/ 向上 4 层 (src/quantlab/strategy_lab/core/ -> QuantLab/)
    
    通过检测 pyproject.toml 或 .git 目录来确定根目录。
    """
    current = Path(__file__).resolve().parent
    
    # 向上查找，直到找到项目标识文件
    for _ in range(10):  # 最多向上 10 层
        if (current / "pyproject.toml").exists() or (current / ".git").exists():
            return current
        if current.parent == current:  # 到达文件系统根
            break
        current = current.parent
    
    # 回退：使用相对路径（当前布局）
    return Path(__file__).resolve().parent.parent.parent

PROJECT_ROOT = get_project_root()
```

### 1. OutputPathResolver (Phase 1)

路径解析工具模块，提供统一的输出路径管理。

```python
# strategy_lab_hky/core/output_paths.py

from pathlib import Path
from datetime import datetime
from enum import Enum
from typing import Union
import warnings

from .project_root import PROJECT_ROOT

class OutputType(Enum):
    EXPERIMENTS = "experiments"
    MODELS = "models"
    TESTS = "tests"

class OutputPathResolver:
    """统一的输出路径解析器"""
    
    OUTPUTS_BASE = PROJECT_ROOT / "outputs"
    
    _TYPE_PATHS = {
        OutputType.EXPERIMENTS: OUTPUTS_BASE / "experiments",
        OutputType.MODELS: OUTPUTS_BASE / "models",
        OutputType.TESTS: OUTPUTS_BASE / "tests",
    }
    
    @classmethod
    def get_base_path(cls, output_type: Union[OutputType, str]) -> Path:
        """
        获取指定类型的基础输出路径。
        
        Args:
            output_type: OutputType 枚举或其字符串值 ("experiments", "models", "tests")
        
        Returns:
            对应的输出目录路径
        
        Raises:
            ValueError: 如果 output_type 无效
        """
        # 统一转换为 OutputType 枚举
        if isinstance(output_type, str):
            try:
                output_type = OutputType(output_type)
            except ValueError:
                valid_types = [t.value for t in OutputType]
                raise ValueError(
                    f"Invalid output type: '{output_type}'. "
                    f"Valid types: {valid_types}"
                )
        
        if output_type not in cls._TYPE_PATHS:
            valid_types = [t.value for t in OutputType]
            raise ValueError(
                f"Invalid output type: {output_type}. "
                f"Valid types: {valid_types}"
            )
        return cls._TYPE_PATHS[output_type]
    
    @classmethod
    def get_timestamped_path(
        cls, 
        output_type: Union[OutputType, str], 
        prefix: str = "",
        timestamp: datetime = None
    ) -> Path:
        """
        生成带时间戳的输出路径。
        
        Args:
            output_type: 输出类型
            prefix: 路径前缀
            timestamp: 指定时间戳（默认使用当前时间）
        """
        base = cls.get_base_path(output_type)
        ts = timestamp or datetime.now()
        ts_str = ts.strftime("%Y%m%d_%H%M%S")
        name = f"{prefix}_{ts_str}" if prefix else ts_str
        return base / name
    
    @classmethod
    def ensure_directory(cls, path: Path) -> Path:
        """确保目录存在"""
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @classmethod
    def serialize(cls, path: Path) -> str:
        """序列化路径为字符串"""
        return str(path.resolve())
    
    @classmethod
    def deserialize(cls, path_str: str) -> Path:
        """反序列化字符串为路径"""
        return Path(path_str)
```

### 2. StandardizedPathResolver (Phase 1)

处理 `standardized/` → `data/feature_store/standardized/` 迁移的兼容层。

```python
# strategy_lab_hky/core/standardized_paths.py

from pathlib import Path
import warnings

from .project_root import PROJECT_ROOT

class StandardizedPathResolver:
    """standardized 路径迁移兼容层"""
    
    NEW_PATH = PROJECT_ROOT / "data" / "standardized"
    OLD_PATH = PROJECT_ROOT / "standardized"
    
    @classmethod
    def get_path(cls) -> Path:
        """获取 standardized 数据路径，优先使用新路径"""
        if cls.NEW_PATH.exists():
            return cls.NEW_PATH
        elif cls.OLD_PATH.exists():
            warnings.warn(
                f"Using legacy path '{cls.OLD_PATH}'. "
                f"Please migrate to '{cls.NEW_PATH}'.",
                DeprecationWarning,
                stacklevel=2
            )
            return cls.OLD_PATH
        else:
            # 默认返回新路径（用于创建）
            return cls.NEW_PATH
    
    @classmethod
    def is_migration_complete(cls) -> bool:
        """检查迁移是否完成（新路径存在且旧路径已移除）"""
        return cls.NEW_PATH.exists() and not cls.OLD_PATH.exists()
```

### 3. CLI Entry Point (Phase 2)

统一的命令行入口。

```python
# quantlab_cli.py

import argparse
import sys
from typing import Optional

TASKS = {
    "data-pipeline": {
        "description": "Run data_infra pipeline to generate features",
        "module": "data_infra.run_pipeline",
        "function": "main"
    },
    "multi-index": {
        "description": "Run MultiIndexTimingPipeline experiment",
        "module": "strategy_lab_hky.experiment.multi_index_timing.pipeline",
        "function": "run"
    },
    "factor-combo": {
        "description": "Run FactorCombinationPipeline experiment",
        "module": "strategy_lab_hky.experiment.factor_combination.pipeline",
        "function": "run"
    },
    "single": {
        "description": "Run SingleStrategyRunner",
        "module": "strategy_lab_hky.runner.single_runner",
        "function": "run"
    },
}

def main(args: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="quantlab",
        description="QuantLab unified CLI entry point"
    )
    parser.add_argument(
        "--task", "-t",
        choices=list(TASKS.keys()),
        required=True,
        help="Task to execute"
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default=None,
        help="Override default output directory"
    )
    
    parsed = parser.parse_args(args)
    task_config = TASKS[parsed.task]
    
    # Dynamic import and execution
    import importlib
    module = importlib.import_module(task_config["module"])
    func = getattr(module, task_config["function"])
    
    # 适配层：确保底层函数支持 output_dir 参数
    # 如果底层函数不支持 output_dir，则忽略该参数
    import inspect
    sig = inspect.signature(func)
    
    kwargs = {}
    if parsed.output_dir and "output_dir" in sig.parameters:
        kwargs["output_dir"] = parsed.output_dir
    elif parsed.output_dir:
        print(f"Warning: Task '{parsed.task}' does not support --output-dir, ignoring.")
    
    return func(**kwargs)

if __name__ == "__main__":
    sys.exit(main())
```

**实现说明**: CLI 使用 `inspect.signature` 检查底层函数是否支持 `output_dir` 参数，避免 TypeError。在实现阶段，建议统一所有 Runner/Pipeline 的签名以支持该参数。

### 4. ConfigPathResolver (Phase 2)

配置路径解析器，支持新旧路径过渡。

```python
# strategy_lab_hky/core/config_paths.py

from pathlib import Path
import warnings
from typing import Optional

from .project_root import PROJECT_ROOT

class ConfigPathResolver:
    """配置路径解析器，支持迁移过渡"""
    
    NEW_CONFIGS_BASE = PROJECT_ROOT / "configs"
    OLD_CONFIGS_BASE = PROJECT_ROOT / "strategy_lab_hky" / "configs"
    
    @classmethod
    def get_strategy_config_path(cls, config_name: str) -> Path:
        """获取策略配置路径"""
        new_path = cls.NEW_CONFIGS_BASE / "strategy" / config_name
        old_path = cls.OLD_CONFIGS_BASE / config_name
        
        if new_path.exists():
            return new_path
        elif old_path.exists():
            warnings.warn(
                f"Using deprecated config path '{old_path}'. "
                f"Please migrate to '{new_path}'.",
                DeprecationWarning,
                stacklevel=2
            )
            return old_path
        else:
            return new_path  # 默认新路径
    
    @classmethod
    def get_data_schema_path(cls) -> Path:
        """获取数据 schema 路径"""
        new_path = cls.NEW_CONFIGS_BASE / "data" / "schema.yaml"
        old_path = cls.PROJECT_ROOT / "data" / "schema.yaml"
        
        if new_path.exists():
            return new_path
        elif old_path.exists():
            warnings.warn(
                f"Using legacy schema path '{old_path}'. "
                f"Please migrate to '{new_path}'.",
                DeprecationWarning,
                stacklevel=2
            )
            return old_path
        else:
            return new_path
```

### 5. Package Facade (Phase 3)

兼容性外观模块，支持包重命名过渡。

```python
# src/quantlab/strategy_lab/__init__.py (Phase 3)

"""
quantlab.strategy_lab - Facade for strategy_lab_hky

This module re-exports public interfaces from strategy_lab_hky.
Use `from quantlab.strategy_lab import ...` for new code.
"""

# Re-export core components
from strategy_lab_hky.core import *
from strategy_lab_hky.data import *
from strategy_lab_hky.model import *
from strategy_lab_hky.validation import *
from strategy_lab_hky.analysis import *
from strategy_lab_hky.experiment import *
from strategy_lab_hky.runner import *

__all__ = [
    # Core
    "OutputPathResolver",
    "ConfigPathResolver",
    # Runner
    "BaseRunner",
    "RunnerFactory",
    # ... other public APIs
]
```

```python
# strategy_lab_hky/__init__.py (Phase 3 - deprecated facade)

import warnings

warnings.warn(
    "Importing from 'strategy_lab_hky' is deprecated. "
    "Use 'from quantlab.strategy_lab import ...' instead.",
    DeprecationWarning,
    stacklevel=2
)

# Forward imports to new location
from quantlab.strategy_lab import *
```

## Data Models

### OutputPath

```python
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from typing import Optional

@dataclass
class OutputPath:
    """输出路径数据模型"""
    base_type: str  # "experiments" | "models" | "tests"
    timestamp: datetime
    prefix: Optional[str] = None
    
    @property
    def path(self) -> Path:
        from .output_paths import OutputPathResolver, OutputType
        base = OutputPathResolver.get_base_path(OutputType(self.base_type))
        ts_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        name = f"{self.prefix}_{ts_str}" if self.prefix else ts_str
        return base / name
    
    def serialize(self) -> dict:
        return {
            "base_type": self.base_type,
            "timestamp": self.timestamp.isoformat(),
            "prefix": self.prefix,
        }
    
    @classmethod
    def deserialize(cls, data: dict) -> "OutputPath":
        return cls(
            base_type=data["base_type"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            prefix=data.get("prefix"),
        )
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Based on the acceptance criteria analysis, the following correctness properties have been identified:

### Property 1: Path Serialization Round-Trip

*For any* valid OutputPath object, serializing it to a dictionary and then deserializing back SHALL produce an equivalent OutputPath object with the same base_type, timestamp, and prefix.

**Validates: Requirements 5.6, 5.7**

### Property 2: Timestamp Format Consistency

*For any* datetime value, when the path resolver generates a timestamped path, the timestamp portion of the path name SHALL match the pattern `YYYYMMDD_HHMMSS` (e.g., `20251210_143052`).

**Validates: Requirements 5.5**

### Property 3: Invalid Output Type Error Handling

*For any* string that is not a valid OutputType enum value ("experiments", "models", "tests"), calling `get_base_path()` SHALL raise a ValueError with a descriptive message listing valid types.

**Validates: Requirements 5.4**

### Property 4: Configuration Override Precedence

*For any* Runner or Pipeline instance, when an explicit output_dir is provided in configuration, the instance SHALL use that path instead of the default `outputs/experiments/` path.

**Validates: Requirements 4.4, 4.5**

### Property 5: Default Output Path Segregation

*For any* strategy Runner or experiment Pipeline instance created without explicit output configuration, the default output path SHALL be under `outputs/experiments/`, not under `data/` or any legacy directory.

**Validates: Requirements 4.1, 4.2**

### Property 6: CLI Invalid Task Error Handling

*For any* task name string that is not in the valid task list, invoking the CLI SHALL result in an error message that lists all valid task names.

**Validates: Requirements 6.6**

### Property 7: CLI Output Directory Override

*For any* valid task and any valid directory path provided via `--output-dir`, the CLI SHALL pass that directory to the underlying task executor, overriding the default.

**Validates: Requirements 6.7**

### Property 8: Deprecated Path Warning Emission

*For any* access to configuration or standardized data through legacy paths (when both old and new paths exist), the system SHALL emit a DeprecationWarning indicating the new path to use.

**Validates: Requirements 2.4, 8.6**

### Property 9: Facade Import Equivalence

*For any* public symbol exported from `strategy_lab_hky`, importing it via `quantlab.strategy_lab` SHALL resolve to the same object as importing directly from `strategy_lab_hky`.

**Validates: Requirements 12.1, 12.2**

## Error Handling

### Path Resolution Errors

| Error Condition | Exception Type | Message Format |
|-----------------|----------------|----------------|
| Invalid output type | `ValueError` | "Invalid output type: {type}. Valid types: {list}" |
| Path not found (strict mode) | `FileNotFoundError` | "Path does not exist: {path}" |
| Permission denied | `PermissionError` | "Cannot write to: {path}" |

### CLI Errors

| Error Condition | Exit Code | Message Format |
|-----------------|-----------|----------------|
| Invalid task | 2 | "Invalid task: {task}. Valid tasks: {list}" |
| Missing required arg | 2 | "error: the following arguments are required: --task" |
| Task execution failure | 1 | "Task '{task}' failed: {error}" |

### Configuration Errors

| Error Condition | Exception Type | Message Format |
|-----------------|----------------|----------------|
| Config file not found | `FileNotFoundError` | "Configuration not found: {path}" |
| Invalid config format | `ConfigValidationError` | "Invalid configuration: {details}" |


## Testing Strategy

### Testing Framework

- **Unit Testing**: pytest
- **Property-Based Testing**: hypothesis (Python PBT library)
- **Minimum iterations**: 100 per property test

### Dual Testing Approach

本项目采用单元测试与属性测试相结合的策略：

1. **Unit Tests**: 验证具体示例和边界情况
   - 目录结构初始化
   - CLI 各任务执行
   - 特定路径解析

2. **Property-Based Tests**: 验证通用属性在所有输入下成立
   - 路径序列化/反序列化 round-trip
   - 时间戳格式一致性
   - 错误处理行为

### Test File Organization

```text
tests/
├── test_core/
│   ├── test_output_paths.py          # OutputPathResolver tests
│   ├── test_standardized_paths.py    # StandardizedPathResolver tests
│   └── test_config_paths.py          # ConfigPathResolver tests
├── test_cli/
│   └── test_quantlab_cli.py          # CLI entry point tests
└── test_integration/
    └── test_path_migration.py        # Migration compatibility tests
```

### Property Test Examples

```python
# tests/test_core/test_output_paths.py

from hypothesis import given, strategies as st
from datetime import datetime
from strategy_lab_hky.core.output_paths import OutputPathResolver, OutputType, OutputPath
import re

# **Feature: quantlab-architecture-refactor, Property 1: Path Serialization Round-Trip**
# **Validates: Requirements 5.6, 5.7**
@given(
    base_type=st.sampled_from([t.value for t in OutputType]),
    timestamp=st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2030, 12, 31)),
    prefix=st.one_of(st.none(), st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('L', 'N'))))
)
def test_output_path_round_trip(base_type, timestamp, prefix):
    """For any valid OutputPath, serialize then deserialize should return equivalent object."""
    original = OutputPath(base_type=base_type, timestamp=timestamp, prefix=prefix)
    serialized = original.serialize()
    deserialized = OutputPath.deserialize(serialized)
    
    assert deserialized.base_type == original.base_type
    assert deserialized.timestamp == original.timestamp
    assert deserialized.prefix == original.prefix


# **Feature: quantlab-architecture-refactor, Property 2: Timestamp Format Consistency**
# **Validates: Requirements 5.5**
@given(timestamp=st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2030, 12, 31)))
def test_timestamp_format_consistency(timestamp):
    """For any datetime, timestamped path generated with that timestamp should match YYYYMMDD_HHMMSS format."""
    # 使用生成的 timestamp 参数，而非当前时间
    path = OutputPathResolver.get_timestamped_path(
        OutputType.EXPERIMENTS, 
        prefix="test",
        timestamp=timestamp  # 传入生成的时间戳
    )
    path_name = path.name
    
    # Extract timestamp portion (after prefix_)
    match = re.search(r'(\d{8}_\d{6})$', path_name)
    assert match is not None, f"Path name '{path_name}' does not end with timestamp format"
    
    ts_str = match.group(1)
    # Verify it matches the input timestamp
    expected_ts_str = timestamp.strftime("%Y%m%d_%H%M%S")
    assert ts_str == expected_ts_str, f"Expected {expected_ts_str}, got {ts_str}"


# **Feature: quantlab-architecture-refactor, Property 3: Invalid Output Type Error Handling**
# **Validates: Requirements 5.4**
@given(invalid_type=st.text(min_size=1).filter(lambda x: x not in ["experiments", "models", "tests"]))
def test_invalid_output_type_raises_error(invalid_type):
    """For any invalid output type string, get_base_path should raise ValueError."""
    import pytest
    
    # get_base_path 现在接受 str，会在内部转换并校验
    with pytest.raises(ValueError) as exc_info:
        OutputPathResolver.get_base_path(invalid_type)
    
    error_msg = str(exc_info.value)
    assert "Invalid output type" in error_msg
    # 错误信息应包含有效类型列表
    assert "experiments" in error_msg or "Valid types" in error_msg
```

### Unit Test Examples

```python
# tests/test_core/test_output_paths.py

def test_output_directory_structure_initialization():
    """Verify output directory structure is created correctly."""
    from strategy_lab_hky.core.output_paths import OutputPathResolver, OutputType
    
    for output_type in OutputType:
        path = OutputPathResolver.get_base_path(output_type)
        OutputPathResolver.ensure_directory(path)
        assert path.exists()
        assert path.is_dir()


def test_experiments_path_is_correct():
    """Verify experiments path resolves to outputs/experiments/."""
    from strategy_lab_hky.core.output_paths import OutputPathResolver, OutputType
    
    path = OutputPathResolver.get_base_path(OutputType.EXPERIMENTS)
    assert path.name == "experiments"
    assert path.parent.name == "outputs"


def test_models_path_is_correct():
    """Verify models path resolves to outputs/models/."""
    from strategy_lab_hky.core.output_paths import OutputPathResolver, OutputType
    
    path = OutputPathResolver.get_base_path(OutputType.MODELS)
    assert path.name == "models"
    assert path.parent.name == "outputs"
```

### CLI Tests

```python
# tests/test_cli/test_quantlab_cli.py

import pytest
from quantlab_cli import main, TASKS

def test_cli_help_displays_tasks(capsys):
    """CLI --help should display available tasks."""
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])
    
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    for task_name in TASKS.keys():
        assert task_name in captured.out


def test_cli_invalid_task_shows_error(capsys):
    """CLI with invalid task should show error with valid tasks."""
    with pytest.raises(SystemExit) as exc_info:
        main(["--task", "nonexistent-task"])
    
    assert exc_info.value.code == 2
    captured = capsys.readouterr()
    assert "invalid choice" in captured.err.lower()
```

### Coverage Configuration

```ini
# pytest.ini updates for Phase 3

[pytest]
testpaths = tests src
python_files = test_*.py
python_classes = Test*
python_functions = test_*

# Coverage output to new location
addopts = --cov=src --cov-report=html:outputs/tests/coverage --cov-report=term-missing
```
