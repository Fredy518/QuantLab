# QuantLab 迁移指南

本指南帮助用户从旧版本迁移到新版本 QuantLab。

---

## 📋 目录

- [概述](#概述)
- [主要变更](#主要变更)
- [分步迁移指南](#分步迁移指南)
- [常见问题](#常见问题)
- [获取帮助](#获取帮助)

---

## 概述

QuantLab 进行了重大重构，主要变更包括：

1. **包名更新**：`strategy_lab_hky` → `quantlab.strategy_lab`
2. **数据库配置**：硬编码密码 → 环境变量
3. **Python 版本**：3.9+ → 3.10+
4. **依赖管理**：核心依赖 vs 可选依赖分离
5. **CLI 工具**：根目录脚本 → 包内模块

### 破坏性变更

以下变更可能影响现有代码：

| 变更 | 影响 | 迁移难度 |
|------|------|---------|
| 包名更新 | 所有导入语句 | 🟢 简单 |
| 数据库配置 | 连接代码 | 🟢 简单 |
| Python 版本 | 类型注解语法 | 🟡 中等 |
| 依赖分离 | 可选功能导入 | 🟡 中等 |
| CLI 迁移 | 命令行脚本 | 🟢 简单 |

---

## 主要变更

### 1. 包名更新

**旧包名**：`strategy_lab_hky`

**新包名**：`quantlab.strategy_lab`

**影响范围**：所有导入语句

**示例**：

```python
# ❌ 旧代码
from strategy_lab_hky.strategies.timing_strategy import TimingStrategy
from strategy_lab_hky.components.signals.sg_indicator import SG_ERP

# ✅ 新代码
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
from quantlab.strategy_lab.components.signals.sg_indicator import SG_ERP
```

---

### 2. 数据库配置

**旧方式**：硬编码密码

```python
# ❌ 旧代码 - 不安全！
def get_connection(config=None):
    if config is None:
        config = {
            'host': 'localhost',
            'port': 5432,
            'database': 'alphadb',
            'user': 'postgres',
            'password': 'your_password_here'  # 硬编码！
        }
```

**新方式**：环境变量

```python
# ✅ 新代码 - 安全
import os
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

# 从环境变量读取
db_url = os.getenv('ALPHADB_URL')
# 格式：postgresql://user:password@host:port/database
```

**配置步骤**：

1. **创建 .env 文件**：
   ```bash
   cp .env.example .env
   ```

2. **编辑 .env 文件**：
   ```bash
   # .env
   ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
   ```

3. **或设置环境变量**：
   ```bash
   # Linux/macOS
   export ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
   
   # Windows
   set ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
   ```

---

### 3. Python 版本

**旧版本**：Python 3.9+

**新版本**：Python 3.10+

**检查当前版本**：

```bash
python --version
```

**升级 Python**：

```bash
# 使用 conda
conda create -n quantlab python=3.10
conda activate quantlab

# 或使用 pyenv
pyenv install 3.10.0
pyenv local 3.10.0
```

**类型注解变更**：

```python
# ❌ 旧代码（3.9 兼容）
from typing import Optional, Union

def foo(x: Optional[str]) -> Union[int, str]:
    pass

# ✅ 新代码（3.10+ 推荐）
def foo(x: str | None) -> int | str:
    pass
```

---

### 4. 依赖管理

**旧方式**：所有依赖都是必需的

**新方式**：核心依赖 vs 可选依赖

**核心依赖**（必需）：
```
pandas>=1.5.0
numpy>=1.21.0
scipy>=1.9.0
PyYAML>=6.0
python-dotenv>=1.0.0
```

**可选依赖**：

```bash
# 数据基础设施（PostgreSQL/Arrow 等）
pip install -e ".[data]"

# 策略实验室/机器学习相关依赖
pip install -e ".[strategy]"

# 开发工具
pip install -e ".[dev]"

# 所有可选功能
pip install -e ".[full]"
```

**处理缺失依赖**：

```python
# ✅ 推荐做法：延迟导入
def use_ml_feature():
    try:
        from sklearn import preprocessing
    except ImportError:
        raise ImportError(
            "scikit-learn is required for ML features. "
            "Install with: pip install -e \".[strategy]\""
        )
    # 使用 preprocessing
```

---

### 5. CLI 工具

**旧方式**：根目录脚本

```bash
# ❌ 旧代码
python quantlab_cli.py run_experiment
```

**新方式**：包内命令

```bash
# ✅ 新代码
python -m quantlab.cli --task <task_name>
```

**安装 CLI**：

```bash
# 本仓库主要定位为自用研究工作区，推荐 editable 安装
pip install -e .

# 验证 CLI 可用（两种方式）
python -m quantlab.cli --help
python quantlab_cli.py --help
```

---

## 分步迁移指南

### 步骤 1：备份现有代码

```bash
# 创建备份分支
git checkout -b backup/old-version
git push origin backup/old-version

# 返回主分支
git checkout main
```

### 步骤 2：更新 Python 版本

```bash
# 检查当前版本
python --version

# 如果 < 3.10，升级 Python
conda create -n quantlab python=3.10
conda activate quantlab
```

### 步骤 3：更新依赖

```bash
# 在仓库目录进行 editable 安装（推荐）
pip install -e ".[dev]"

# 验证安装
python -c "import quantlab; print('✅ 安装成功')"
```

### 步骤 4：配置数据库

```bash
# 复制示例文件
cp .env.example .env

# 编辑 .env 文件
# ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb

# 或设置环境变量
export ALPHADB_URL=postgresql://postgres:your_password@localhost:5432/alphadb
```

### 步骤 5：更新导入语句

使用以下脚本自动替换导入语句：

**Python 脚本**：

```python
import os
import re
from pathlib import Path

def migrate_imports(directory):
    """递归替换所有 Python 文件中的导入语句"""
    pattern = r'from strategy_lab_hky'
    replacement = 'from quantlab.strategy_lab'
    
    for py_file in Path(directory).rglob('*.py'):
        if 'venv' in str(py_file) or '__pycache__' in str(py_file):
            continue
        
        with open(py_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        new_content = re.sub(pattern, replacement, content)
        
        if new_content != content:
            with open(py_file, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"✅ 更新: {py_file}")

# 运行迁移
migrate_imports('.')
```

**PowerShell 脚本**：

```powershell
# 替换所有 Python 文件中的导入
Get-ChildItem -Path . -Filter "*.py" -Recurse | 
    Where-Object { $_.FullName -notmatch 'venv|__pycache__' } |
    ForEach-Object {
        $content = Get-Content $_.FullName
        $newContent = $content -replace 'from strategy_lab_hky', 'from quantlab.strategy_lab'
        if ($content -ne $newContent) {
            Set-Content -Path $_.FullName -Value $newContent
            Write-Host "✅ 更新: $($_.FullName)"
        }
    }
```

**Bash 脚本**：

```bash
# 替换所有 Python 文件中的导入
find . -name "*.py" -not -path "*/venv/*" -not -path "*/__pycache__/*" | \
    xargs sed -i 's/from strategy_lab_hky/from quantlab.strategy_lab/g'

echo "✅ 迁移完成"
```

### 步骤 6：更新数据库连接代码

**旧代码**：

```python
from data_infra.connection import get_connection  # 旧版本接口（已移除）

# 硬编码配置
config = {
    'host': 'localhost',
    'port': 5432,
    'database': 'alphadb',
    'user': 'postgres',
    'password': 'your_password'
}
conn = get_connection(config)
```

**新代码**：

```python
from data_infra.connection import get_connection_manager

# 从环境变量读取
manager = get_connection_manager()  # 自动从 ALPHADB_URL / 分离环境变量读取
with manager.get_connection() as conn:
    ...
```

### 步骤 7：测试迁移

```bash
# 运行单元测试
pytest tests/ -v

# 运行特定测试
pytest tests/test_connection.py -v

# 检查导入
python -c "from quantlab.strategy_lab import *; print('✅ 导入成功')"
```

### 步骤 8：更新文档和脚本

```bash
# 更新 README
# 更新所有代码示例中的导入语句

# 更新 CLI 命令
# 旧：python quantlab_cli.py run_experiment
# 新：quantlab run_experiment
```

### 步骤 9：提交变更

```bash
# 查看变更
git status

# 添加变更
git add .

# 提交
git commit -m "chore: migrate to quantlab package name and new config system"

# 推送
git push origin main
```

---

## 常见问题

### Q1: 迁移后导入失败

**错误**：`ModuleNotFoundError: No module named 'quantlab'`

**解决方案**：

```bash
# 推荐：在仓库根目录做 editable 安装
pip install -e .

# 或者在不安装的情况下运行（研究脚本/Notebook）
# Windows: set PYTHONPATH=%cd%\\src
# macOS/Linux: export PYTHONPATH=$PWD/src
```

### Q2: 数据库连接失败

**错误**：`ValueError: ALPHADB_URL environment variable not set`

**解决方案**：

```bash
# 检查环境变量
echo $ALPHADB_URL  # Linux/macOS
echo %ALPHADB_URL%  # Windows

# 设置环境变量
export ALPHADB_URL=postgresql://postgres:password@localhost:5432/alphadb

# 或创建 .env 文件
cp .env.example .env
# 编辑 .env 文件
```

### Q3: Python 版本不兼容

**错误**：`SyntaxError: invalid syntax` (使用 3.9 运行 3.10+ 代码)

**解决方案**：

```bash
# 检查 Python 版本
python --version

# 升级到 3.10+
conda create -n quantlab python=3.10
conda activate quantlab
```

### Q4: 某些功能不可用

**错误**：`ImportError: No module named 'sklearn'`

**解决方案**：

```bash
# 安装可选依赖
pip install -e ".[strategy]"

# 或安装特定包
pip install scikit-learn
```

### Q5: 旧代码仍然可用吗？

**问题**：我想继续使用旧的 `strategy_lab_hky` 包名

**解决方案**：

不再提供 `strategy_lab_hky` 的兼容导入路径，请将导入统一替换为 `quantlab.strategy_lab`。

---

## 迁移检查清单

- [ ] 备份现有代码
- [ ] 升级 Python 到 3.10+
- [ ] 安装新版本 QuantLab
- [ ] 配置数据库环境变量
- [ ] 更新所有导入语句
- [ ] 更新数据库连接代码
- [ ] 运行单元测试
- [ ] 更新文档和脚本
- [ ] 提交变更
- [ ] 验证生产环境

---

## 获取帮助

如果遇到问题，请：

1. **查看文档**：[docs/](../docs/)
2. **搜索 Issues**：[GitHub Issues](https://github.com/your-repo/QuantLab/issues)
3. **提交新 Issue**：描述问题和错误信息
4. **联系开发者**：[your-email@example.com]

---

## 反馈

欢迎提供迁移过程中的反馈和建议！
