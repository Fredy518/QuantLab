# 实施计划：QuantLab 代码质量改进

本实施计划将设计转化为可执行的任务列表。任务按优先级和依赖关系组织。

## 任务组织原则

- 按优先级分阶段：安全 → 可交付 → 正确性 → 可维护性 → 文档
- 每个任务独立可测试
- 高优先级任务优先完成
- 核心功能测试必须完成，其他测试可选

---

## 阶段 1：安全和可交付（高优先级）

- [x] 1. 敏感凭证管理



  - [x] 1.1 重构 ConnectionManager


    - 修改 `src/data_infra/connection.py`
    - 实现 `_load_db_config()` 从 ALPHADB_URL 环境变量读取连接字符串
    - 实现 `_parse_db_url()` 解析 PostgreSQL 连接字符串格式
    - 实现 `_validate_config()` 验证配置完整性
    - 实现 `_log_connection_info()` 安全记录日志（不输出密码）
    - 支持开发模式（QUANTLAB_DEV_MODE=true 允许空密码）
    - _需求: R1-AC1, R1-AC2, R1-AC3, R1-AC4, R1-AC5, R1-AC6_

  - [x] 1.2 更新 database_reader.py


    - 修改 `src/data_infra/database_reader.py`
    - 移除硬编码密码（line 53）
    - 使用 `get_connection()` 统一接口
    - _需求: R1-AC1_

  - [x] 1.3 创建配置文件模板


    - 创建 `.env.example` 文件
    - 包含 ALPHADB_URL 连接字符串示例
    - 添加注释说明连接字符串格式
    - _需求: R1-AC7_

  - [x] 1.4 更新 .gitignore


    - 确保 `.env` 文件被忽略
    - 添加 `.env.local` 等变体
    - _需求: R1-AC1_

  - [x] 1.5 添加 python-dotenv 依赖


    - 更新 `pyproject.toml` 添加 `python-dotenv>=1.0.0` 到核心依赖
    - _需求: R1-AC7_

  - [x] 1.6 测试敏感凭证管理





    - 单元测试：缺失 ALPHADB_URL 时抛出错误
    - 单元测试：正确解析 PostgreSQL 连接字符串
    - 单元测试：开发模式允许空密码
    - 单元测试：日志不输出密码
    - _需求: R1-AC9_



- [ ] 2. CLI 和打包配置




  - [x] 2.1 迁移 CLI 模块


    - 创建 `src/quantlab/cli.py`
    - 从根目录 `quantlab_cli.py` 迁移代码
    - 更新所有导入语句使用新包名 `quantlab.strategy_lab.*`
    - _需求: R3-AC1, R3-AC2, R3-AC3_


  - [x] 2.2 更新 pyproject.toml console_scripts

    - 修改 `[project.scripts]` 指向 `quantlab.cli:main`
    - _需求: R3-AC2_


  - [ ] 2.3 创建兼容层（可选）


    - 创建 `src/strategy_lab_hky/__init__.py`
    - 提供弃用警告
    - 重定向到新包名
    - _需求: R3-AC4_

  - [x] 2.4 统一 Python 版本声明


    - 更新 `pyproject.toml` requires-python 为 ">=3.10"
    - 更新分类器为 Python 3.10, 3.11, 3.12
    - 更新 `README.md` 说明 Python 3.10+
    - _需求: R3-AC5, R3-AC6_

  - [x] 2.5 修复可选依赖边界





    - 将 scipy 移至核心依赖（eval 模块需要）
    - 或在 `src/quantlab/eval/factor.py` 和 `strategy.py` 中使用延迟导入
    - 提供清晰的错误提示
    - _需求: R3-AC7, R3-AC8_


  - [ ] 2.6 修复包排除配置



    - 更新 `pyproject.toml` 的 `[tool.setuptools.packages.find]`
    - 正确排除测试包：`"*.tests*"`, `"quantlab.strategy_lab.tests*"`, `"data_infra.tests*"`
    - _需求: R3-AC9_




  - [ ] 2.7 测试打包和 CLI
    - 构建 wheel 包：`python -m build`
    - 在虚拟环境中安装测试
    - 验证 CLI 命令可用：`quantlab --help`
    - 验证导入正常：`python -c "from quantlab.cli import main"`
    - _需求: R3-AC1, R3-AC2_

---

## 阶段 2：正确性（高优先级）


- [x] 3. 回测引擎实现状态


  - [x] 3.1 标记 HikyuuBacktestEngine 为未实现


    - 修改 `src/quantlab/engines/backtest/hikyuu_adapter.py`
    - 在 `run()` 方法中抛出 NotImplementedError
    - 提供清晰的错误消息和替代方案
    - 在 `__init__()` 中添加警告日志
    - _需求: R2-AC1, R2-AC2_

  - [x] 3.2 移除伪实现代码

    - 删除或注释掉随机生成代码（line 313, 375, 447）
    - 保留接口定义和文档字符串
    - _需求: R2-AC1_

  - [x] 3.3 更新文档说明

    - 在类文档字符串中说明当前状态
    - 提供使用 strategy_lab runner 的示例
    - 说明真实实现需要的步骤
    - _需求: R2-AC2_


  - [x] 3.4 添加真实实现路径注释



    - 在代码中添加注释说明如何实现真实适配器
    - 引用 hikyuu API 文档
    - _需求: R2-AC3, R2-AC4, R2-AC5, R2-AC6, R2-AC7_


  - [x] 3.5 测试回测引擎状态


    - 单元测试：调用 run() 抛出 NotImplementedError
    - 单元测试：错误消息包含替代方案
    - _需求: R2-AC1, R2-AC2_

---

## 阶段 3：可维护性（中优先级）


- [x] 4. 移除 sys.path 注入







  - [x] 4.1 移除 strategy_lab 中的 sys.path 修改




    - 修改 `src/quantlab/strategy_lab/analysis/attribution.py` (line 15)
    - 修改 `src/quantlab/strategy_lab/core/db_kdata_loader.py` (line 19)
    - 移除所有 `sys.path.insert()` 调用
    - 使用正确的相对或绝对导入

    - _需求: R4-AC1, R4-AC2_

  - [x] 4.2 搜索并移除其他 sys.path 修改



    - 全局搜索 `sys.path.insert`
    - 逐个文件检查和修复
    - _需求: R4-AC1_


  - [x] 4.3 更新 pytest 配置

    - 确保 `pytest.ini` 包含 `pythonpath = src`
    - _需求: R4-AC2_

  - [x] 4.4 测试导入路径


    - 单元测试：从不同目录导入模块
    - 集成测试：pytest 运行所有测试
    - _需求: R4-AC1_


- [x] 5. 替换通配符导入





  - [x] 5.1 重构 components/__init__.py

    - 修改 `src/quantlab/strategy_lab/components/__init__.py` (line 5)
    - 使用显式导入或定义 __all__
    - _需求: R4-AC3_

  - [x] 5.2 重构 strategies/timing_strategy.py

    - 修改 `src/quantlab/strategy_lab/strategies/timing_strategy.py` (line 17)
    - 使用显式导入
    - _需求: R4-AC3_

  - [x] 5.3 搜索并修复其他通配符导入

    - 全局搜索 `from .* import \*`
    - 逐个文件检查和修复
    - _需求: R4-AC3_




- [x] 6. 替换 print 为 logging





  - [x] 6.1 替换导入时 print


    - 修改 `src/quantlab/strategy_lab/core/data_adapter.py` (line 21)
    - 移除或改为 `logger.debug()`
    - _需求: R4-AC4, R4-AC5_

  - [x] 6.2 替换运行时 print


    - 修改 `src/quantlab/eval/robustness.py` (line 340)
    - 修改 `src/quantlab/strategy_lab/analysis/feature_evaluator.py` (多处)
    - 使用 `logger.info()` 或 `logger.debug()`
    - _需求: R4-AC4_

  - [x] 6.3 搜索并替换其他 print


    - 全局搜索库代码中的 `print(`
    - 排除测试代码和脚本
    - 逐个替换为 logging
    - _需求: R4-AC4_



- [x] 7. 修复静默异常





  - [x] 7.1 修复 data_infra/registry.py


    - 修改 `src/data_infra/registry.py` (line 322, 414, 427)
    - 添加异常日志记录
    - 仅捕获预期异常类型
    - _需求: R4-AC6_

  - [x] 7.2 搜索并修复其他静默异常


    - 全局搜索 `except.*:\s*pass`
    - 逐个检查和修复
    - _需求: R4-AC6_





- [x] 8. 移除硬编码路径和导入副作用



  - [x] 8.1 重构 exploration_config.py


    - 修改 `src/quantlab/strategy_lab/configs/exploration_config.py` (line 17)
    - 使用 `PathManager.PROJECT_ROOT`
    - 将导入时副作用移至 `setup_exploration_env()` 函数
    - _需求: R4-AC7, R4-AC8_

  - [x] 8.2 搜索并修复其他硬编码路径


    - 全局搜索绝对路径（如 `E:\`, `C:\`）
    - 逐个替换为相对路径或 PathManager

    - _需求: R4-AC7_


- [ ] 9. 清理测试包结构

  - [ ] 9.1 移除测试目录的 __init__.py
    - 检查 `src/quantlab/strategy_lab/tests/`
    - 检查 `src/data_infra/tests/`
    - 移除 `__init__.py` 文件（让它们不再是包）
    - _需求: R4-AC9_

  - [ ] 9.2 验证测试仍可运行
    - 运行 pytest 确保测试正常
    - _需求: R4-AC9_

---


## 阶段 4：文档和配置（低优先级）



- [x] 10. 统一配置文件




  - [x] 10.1 统一 pytest 配置


    - 删除 `pyproject.toml` 中的 `[tool.pytest.ini_options]`
    - 保留并完善 `pytest.ini`
    - 添加 markers 定义
    - _需求: R5-AC1_


  - [x] 10.2 验证配置生效


    - 运行 pytest 确认配置正确
    - _需求: R5-AC1_



- [x] 11. 更新文档





  - [x] 11.1 更新 README.md


    - 添加配置说明（环境变量、.env 文件）
    - 更新 Python 版本要求为 3.10+
    - 添加依赖说明（核心 vs 可选）
    - 更新安装示例
    - 更新所有代码示例使用新包名
    - _需求: R5-AC2, R5-AC4, R5-AC5_

  - [x] 11.2 更新 docs/ 目录


    - 搜索并替换 `strategy_lab_hky` 为 `quantlab.strategy_lab`
    - 更新 `docs/strategy_lab/README.md`
    - _需求: R5-AC2_

  - [x] 11.3 创建 ROADMAP.md


    - 列出技术债项目
    - 引用代码中的 TODO
    - 按优先级组织
    - _需求: R5-AC3_

  - [x] 11.4 创建 MIGRATION_GUIDE.md


    - 说明从旧版本迁移的步骤
    - 提供代码示例
    - 说明破坏性变更
    - _需求: R5-AC2_


---

## 检查点


- [ ] 12. 最终验证
  - 运行所有单元测试
  - 运行集成测试
  - 构建并安装包测试
  - 验证 CLI 可用
  - 检查无硬编码密码
  - 检查无导入时副作用
  - 询问用户是否有问题

---

## 实施说明

### 优先级说明

**必须完成（阶段 1-2）**：
- 安全问题（硬编码密码）
- 可交付问题（CLI、打包）
- 正确性问题（回测引擎）

**建议完成（阶段 3）**：
- 代码规范问题
- 可维护性改进

**可选完成（阶段 4）**：
- 文档更新
- 配置统一

### 测试策略

- 每个功能改进后立即测试
- 使用单元测试验证核心逻辑
- 使用集成测试验证端到端流程
- 在虚拟环境中测试打包安装

### 回滚策略

- 每个阶段完成后提交 git
- 如遇问题可回滚到上一个阶段
- 保留兼容层以支持渐进迁移

### 预估工作量

- 阶段 1: 1-2 天
- 阶段 2: 0.5-1 天
- 阶段 3: 2-3 天
- 阶段 4: 1 天

**总计**: 4.5-7 天
