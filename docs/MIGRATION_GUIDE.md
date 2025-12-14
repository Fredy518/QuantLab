# 迁移指南：从旧架构迁移到新架构

本指南帮助你从旧的 `strategy_lab_hky` 架构迁移到新的 QuantLab 研究工作区架构。

## 📋 目录

1. [架构变更概览](#架构变更概览)
2. [导入路径映射](#导入路径映射)
3. [API 变更](#api-变更)
4. [数据迁移](#数据迁移)
5. [项目迁移步骤](#项目迁移步骤)
6. [自动化迁移工具](#自动化迁移工具)
7. [常见问题](#常见问题)

---

## 架构变更概览

### 旧架构（strategy_lab_hky）

```
src/quantlab/strategy_lab/
├── runner/              # 回测引擎
├── analysis/            # 分析工具
├── validation/          # 验证工具
├── strategies/          # 策略实现
└── core/                # 核心工具
```

### 新架构（QuantLab Research Workspace）

```
src/quantlab/
├── core/                # 基础设施（新）
├── data/                # Feature Store 访问层（新）
├── alphas/              # 因子库（新）
├── engines/             # 回测引擎（新）
├── eval/                # 评估工具集（新）
└── strategy_lab/        # 旧框架（保留为可选工具箱）

research/               # 研究工作区（新）
├── papers/             # 论文复现
├── ideas/              # 想法验证
├── playground/         # 快速实验
└── _template/          # 项目模板
```

### 核心变更

| 方面 | 旧架构 | 新架构 | 说明 |
|------|--------|--------|------|
| **项目组织** | 单一 strategy_lab | 多项目 research/ | 支持多个独立研究项目 |
| **数据访问** | 硬编码路径 | Provider 接口 | 灵活支持多数据源 |
| **回测引擎** | strategy_lab/runner | engines/backtest | 统一接口，多引擎适配 |
| **评估工具** | strategy_lab/analysis | eval/ | 以研究问题为中心 |
| **基础设施** | 分散 | core/ | 集中管理 |
| **复现性** | 无元数据 | run_metadata.json | 完整的实验可复现 |

---

## 导入路径映射

### 回测引擎

**旧导入方式**：
```python
from src.quantlab.strategy_lab.runner import SingleRunner, MultiIndexRunner
from src.quantlab.strategy_lab.strategies import TimingStrategy
```

**新导入方式**：
```python
# 使用新的统一接口
from quantlab.engines.backtest import HikyuuBacktestEngine, BacktestResult

# 或保留旧方式（兼容）
from quantlab.strategy_lab.runner import SingleRunner  # 仍可用
```

### 分析工具

**旧导入方式**：
```python
from src.quantlab.strategy_lab.analysis import FeatureEvaluator, PerformanceAnalyzer
from src.quantlab.strategy_lab.validation import RobustnessValidator
```

**新导入方式**：
```python
# 使用新的评估工具集
from quantlab.eval.factor import evaluate_factor, FactorReport
from quantlab.eval.strategy import evaluate_strategy, StrategyReport
from quantlab.eval.robustness import check_robustness, RobustnessReport
```

### 数据访问

**旧导入方式**：
```python
from src.quantlab.strategy_lab.data import FeatureStore
from src.data_infra import DataRegistry
```

**新导入方式**：
```python
# 使用新的 Feature Store 访问层
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder
from quantlab.data.providers import PostgresRawProvider, HikyuuProvider

# 或继续使用 data_infra（兼容）
from data_infra import DataRegistry
```

### 基础设施

**旧导入方式**：
```python
from src.quantlab.strategy_lab.core import ConfigManager, ProjectRoot
```

**新导入方式**：
```python
# 使用新的基础设施
from quantlab.core.paths import PathManager
from quantlab.core.config import ConfigManager
from quantlab.core.run_metadata import RunMetadata
from quantlab.core.bootstrap import setup_import_path
```

### 完整映射表

| 旧路径 | 新路径 | 说明 |
|--------|--------|------|
| `strategy_lab.runner` | `engines.backtest` | 回测引擎 |
| `strategy_lab.analysis` | `eval.factor` / `eval.strategy` | 评估工具 |
| `strategy_lab.validation` | `eval.robustness` | 稳健性检验 |
| `strategy_lab.data` | `data.loader` / `data.builder` | 数据访问 |
| `strategy_lab.core` | `core.*` | 基础设施 |
| `strategy_lab.strategies` | `research/*/src/` | 项目特定策略 |

---

## API 变更

### 回测引擎 API

**旧 API**：
```python
runner = SingleRunner(config=config)
result = runner.run()
result.save_to_disk(output_dir)
```

**新 API**：
```python
# 创建运行元数据
meta = RunMetadata.create(
    project_name="my_project",
    config=config,
    price_source="alphadb"
)

# 运行回测
engine = HikyuuBacktestEngine()
result = engine.run(
    strategy=strategy,
    start_date="2023-01-01",
    end_date="2023-12-31",
    initial_capital=1000000
)

# 保存结果
output_dir = Path(meta.output_dir)
result.save(output_dir)
meta.save(output_dir)
```

### 因子评估 API

**旧 API**：
```python
evaluator = FeatureEvaluator(factor_data, returns)
ic = evaluator.calculate_ic()
ir = evaluator.calculate_ir()
```

**新 API**：
```python
from quantlab.eval.factor import evaluate_factor

report = evaluate_factor(
    factor=factor_series,
    returns=returns_series,
    periods=5,
    n_quantiles=5
)

print(f"IC: {report.ic_mean:.4f}")
print(f"IR: {report.ir:.4f}")
```

### 策略评估 API

**旧 API**：
```python
analyzer = PerformanceAnalyzer(backtest_result)
annual_return = analyzer.calculate_annual_return()
sharpe = analyzer.calculate_sharpe()
```

**新 API**：
```python
from quantlab.eval.strategy import evaluate_strategy

report = evaluate_strategy(backtest_result)

print(f"年化收益: {report.annual_return:.2%}")
print(f"夏普比率: {report.sharpe:.2f}")
print(f"最大回撤: {report.max_drawdown:.2%}")
```

### 数据加载 API

**旧 API**：
```python
feature_store = FeatureStore(frequency="daily")
data = feature_store.load("momentum")
```

**新 API**：
```python
from quantlab.data.loader import FeatureLoader

loader = FeatureLoader(frequency="daily")
data = loader.load("momentum")

# 或加载多个特征
features = loader.load_multiple(["momentum", "volatility"])
```

---

## 数据迁移

### Feature Store 迁移

**旧结构**：
```
data/
├── daily/
├── weekly/
└── monthly/
```

**新结构**：
```
data/
├── feature_store/
│   ├── daily/
│   ├── weekly/
│   └── monthly/
├── base/
├── derived/
└── snapshots/
```

**迁移步骤**（PowerShell）：

```powershell
# 1. 创建新目录结构
New-Item -ItemType Directory -Path "data/feature_store" -Force
New-Item -ItemType Directory -Path "data/base" -Force
New-Item -ItemType Directory -Path "data/derived" -Force
New-Item -ItemType Directory -Path "data/snapshots" -Force

# 2. 迁移现有特征数据
Move-Item -Path "data/daily" -Destination "data/feature_store/daily" -Force
Move-Item -Path "data/weekly" -Destination "data/feature_store/weekly" -Force
Move-Item -Path "data/monthly" -Destination "data/feature_store/monthly" -Force

# 3. 创建元数据目录
New-Item -ItemType Directory -Path "data/_meta" -Force
```

### 实验结果迁移

**旧结构**：
```
results/
├── experiment_001/
├── experiment_002/
└── ...
```

**新结构**：
```
outputs/research/
├── my_project/
│   ├── run_001/
│   ├── run_002/
│   └── ...
└── another_project/
    └── ...
```

**迁移步骤**（PowerShell）：

```powershell
# 1. 创建输出目录
New-Item -ItemType Directory -Path "outputs/research" -Force

# 2. 按项目分类迁移结果
# 假设 results/ 中的每个目录对应一个项目
$projects = Get-ChildItem -Path "results" -Directory

foreach ($project in $projects) {
    $projectName = $project.Name
    $targetDir = "outputs/research/$projectName"
    
    New-Item -ItemType Directory -Path $targetDir -Force
    Copy-Item -Path $project.FullName -Destination $targetDir -Recurse -Force
}

# 3. 为每个运行生成 run_meta.json（可选）
# 需要手动编写脚本或使用 Python 生成
```

### 模型迁移

**旧结构**：
```
AutogluonModels/
strategy_lab_hky/AutogluonModels/
```

**新结构**：
```
outputs/models/AutogluonModels/
```

**迁移步骤**（PowerShell）：

```powershell
# 1. 创建模型目录
New-Item -ItemType Directory -Path "outputs/models" -Force

# 2. 迁移 AutoGluon 模型
if (Test-Path "AutogluonModels") {
    Copy-Item -Path "AutogluonModels" -Destination "outputs/models/" -Recurse -Force
}

if (Test-Path "strategy_lab_hky/AutogluonModels") {
    Copy-Item -Path "strategy_lab_hky/AutogluonModels" -Destination "outputs/models/" -Recurse -Force
}

# 3. 清理旧目录（可选）
# Remove-Item -Path "AutogluonModels" -Recurse -Force
# Remove-Item -Path "strategy_lab_hky/AutogluonModels" -Recurse -Force
```

---

## 项目迁移步骤

### 步骤 1：创建研究项目

```bash
# 使用模板创建新项目
cp -r research/_template research/papers/my_paper_name

# 或手动创建
mkdir -p research/papers/my_paper_name/{notebooks,src,configs}
```

### 步骤 2：迁移代码

```bash
# 复制旧项目代码到新位置
cp -r old_project_path/* research/papers/my_paper_name/src/

# 更新导入路径（见下文）
```

### 步骤 3：更新导入路径

**使用 PowerShell 批量替换**：

```powershell
# 替换回测引擎导入
Get-ChildItem -Path "research/papers/my_paper_name" -Filter "*.py" -Recurse | 
    ForEach-Object {
        (Get-Content $_.FullName) -replace 
            'from src\.quantlab\.strategy_lab\.runner import', 
            'from quantlab.engines.backtest import' |
        Set-Content $_.FullName
    }

# 替换分析工具导入
Get-ChildItem -Path "research/papers/my_paper_name" -Filter "*.py" -Recurse | 
    ForEach-Object {
        (Get-Content $_.FullName) -replace 
            'from src\.quantlab\.strategy_lab\.analysis import', 
            'from quantlab.eval.factor import' |
        Set-Content $_.FullName
    }

# 替换数据访问导入
Get-ChildItem -Path "research/papers/my_paper_name" -Filter "*.py" -Recurse | 
    ForEach-Object {
        (Get-Content $_.FullName) -replace 
            'from src\.quantlab\.strategy_lab\.data import', 
            'from quantlab.data.loader import' |
        Set-Content $_.FullName
    }
```

### 步骤 4：更新配置

```yaml
# 旧配置格式
strategy:
  name: "momentum"
  params:
    lookback: 20

# 新配置格式（兼容旧格式）
strategy:
  name: "momentum"
  params:
    lookback: 20

# 新增字段
price_source: "alphadb"  # 或 "hikyuu" 或 "mixed"
random_seed: 42
```

### 步骤 5：测试迁移

```python
# 测试导入
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval.factor import evaluate_factor
from quantlab.data.loader import FeatureLoader

print("✓ 所有导入成功")

# 测试基本功能
loader = FeatureLoader(frequency="daily")
print("✓ Feature Store 访问正常")

engine = HikyuuBacktestEngine()
print("✓ 回测引擎初始化正常")
```

---

## 自动化迁移工具

### Python 迁移脚本

创建 `scripts/migrate_project.py`：

```python
#!/usr/bin/env python
"""
自动化项目迁移脚本

用法：
    python scripts/migrate_project.py --old-path <old_path> --new-name <project_name>
"""

import argparse
import shutil
from pathlib import Path
import re

def migrate_imports(file_path):
    """更新文件中的导入路径"""
    
    replacements = [
        (r'from src\.quantlab\.strategy_lab\.runner import', 
         'from quantlab.engines.backtest import'),
        (r'from src\.quantlab\.strategy_lab\.analysis import', 
         'from quantlab.eval.factor import'),
        (r'from src\.quantlab\.strategy_lab\.validation import', 
         'from quantlab.eval.robustness import'),
        (r'from src\.quantlab\.strategy_lab\.data import', 
         'from quantlab.data.loader import'),
        (r'from src\.quantlab\.strategy_lab\.core import', 
         'from quantlab.core import'),
    ]
    
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    for old_pattern, new_pattern in replacements:
        content = re.sub(old_pattern, new_pattern, content)
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)

def migrate_project(old_path, project_name, project_type="papers"):
    """迁移整个项目"""
    
    old_path = Path(old_path)
    new_path = Path("research") / project_type / project_name
    
    # 创建新目录
    new_path.mkdir(parents=True, exist_ok=True)
    
    # 复制文件
    for item in old_path.iterdir():
        if item.is_dir():
            shutil.copytree(item, new_path / item.name, dirs_exist_ok=True)
        else:
            shutil.copy2(item, new_path / item.name)
    
    # 更新导入路径
    for py_file in new_path.rglob("*.py"):
        migrate_imports(py_file)
    
    print(f"✓ 项目已迁移到 {new_path}")
    print(f"✓ 导入路径已更新")
    print(f"\n后续步骤：")
    print(f"1. 检查 {new_path}/README.md")
    print(f"2. 更新 {new_path}/requirements.txt")
    print(f"3. 运行测试确保功能正常")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="迁移项目到新架构")
    parser.add_argument("--old-path", required=True, help="旧项目路径")
    parser.add_argument("--new-name", required=True, help="新项目名称")
    parser.add_argument("--type", default="papers", help="项目类型 (papers/ideas/playground)")
    
    args = parser.parse_args()
    
    migrate_project(args.old_path, args.new_name, args.type)
```

### PowerShell 迁移脚本

创建 `scripts/migrate_project.ps1`：

```powershell
# 迁移项目到新架构
# 用法: .\scripts\migrate_project.ps1 -OldPath <old_path> -NewName <project_name>

param(
    [Parameter(Mandatory=$true)]
    [string]$OldPath,
    
    [Parameter(Mandatory=$true)]
    [string]$NewName,
    
    [string]$Type = "papers"
)

$newPath = "research/$Type/$NewName"

# 创建新目录
New-Item -ItemType Directory -Path $newPath -Force | Out-Null

# 复制文件
Copy-Item -Path "$OldPath/*" -Destination $newPath -Recurse -Force

# 更新导入路径
$replacements = @(
    @{
        Old = 'from src\.quantlab\.strategy_lab\.runner import'
        New = 'from quantlab.engines.backtest import'
    },
    @{
        Old = 'from src\.quantlab\.strategy_lab\.analysis import'
        New = 'from quantlab.eval.factor import'
    },
    @{
        Old = 'from src\.quantlab\.strategy_lab\.validation import'
        New = 'from quantlab.eval.robustness import'
    },
    @{
        Old = 'from src\.quantlab\.strategy_lab\.data import'
        New = 'from quantlab.data.loader import'
    }
)

Get-ChildItem -Path $newPath -Filter "*.py" -Recurse | 
    ForEach-Object {
        $content = Get-Content $_.FullName
        
        foreach ($replacement in $replacements) {
            $content = $content -replace $replacement.Old, $replacement.New
        }
        
        Set-Content $_.FullName $content
    }

Write-Host "✓ 项目已迁移到 $newPath"
Write-Host "✓ 导入路径已更新"
Write-Host ""
Write-Host "后续步骤："
Write-Host "1. 检查 $newPath/README.md"
Write-Host "2. 更新 $newPath/requirements.txt"
Write-Host "3. 运行测试确保功能正常"
```

---

## 常见问题

### Q1: 我可以同时使用旧架构和新架构吗？

**A**: 是的。旧的 `strategy_lab` 框架被保留为可选工具箱，可以继续使用。但建议新项目使用新架构。

### Q2: 如何处理依赖于旧 API 的代码？

**A**: 
1. 优先使用新 API（推荐）
2. 如果必须使用旧 API，可以继续导入 `quantlab.strategy_lab`
3. 逐步重构代码以使用新 API

### Q3: 数据迁移后，旧代码还能工作吗？

**A**: 需要更新数据访问路径。使用新的 `FeatureLoader` 或 `PathManager` 来访问数据。

### Q4: 如何处理自定义配置？

**A**: 
1. 将配置文件复制到新项目的 `configs/` 目录
2. 更新配置格式（如需要）
3. 使用 `quantlab.core.config.ConfigManager` 加载配置

### Q5: 如何确保迁移后的代码正确？

**A**:
1. 运行单元测试
2. 对比旧代码和新代码的输出
3. 检查 `run_meta.json` 中的元数据是否完整

### Q6: 旧的 `results/` 目录中的数据会丢失吗？

**A**: 不会。迁移脚本会复制数据到 `outputs/research/`。旧目录可以保留作为备份。

### Q7: 如何处理 Notebook 中的导入？

**A**:
```python
# 在 Notebook 开头添加
from quantlab.core.bootstrap import setup_import_path
setup_import_path()

# 然后更新导入语句
from quantlab.engines.backtest import HikyuuBacktestEngine
from quantlab.eval.factor import evaluate_factor
```

---

## 支持

如有迁移问题，请：

1. 查看 [`README.md`](../README.md) 了解新架构概览
2. 查看 [`docs/`](../docs/) 中的相关文档
3. 检查 [`examples/`](../examples/) 中的使用示例
4. 参考 [`research/_template/`](../research/_template/) 中的项目模板

