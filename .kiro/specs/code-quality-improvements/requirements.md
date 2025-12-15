# Requirements Document: QuantLab Code Quality Improvements

## Introduction

本需求文档定义 QuantLab 代码质量改进方案，基于全项目代码复核结果，系统性地解决安全性、正确性、可维护性和可交付性问题。

### 项目背景

在完成 QuantLab 研究工作区架构重构后，进行了全面的代码复核，发现了多个层级的问题：
- **安全风险**：硬编码数据库密码
- **正确性问题**：回测引擎伪实现、随机生成结果
- **可交付性问题**：打包配置错误、CLI 不可用、Python 版本不一致
- **可维护性问题**：sys.path 注入、通配符导入、静默异常、硬编码路径

### 改进目标

1. **消除安全风险**：移除所有硬编码敏感信息
2. **确保正确性**：修复或明确标记伪实现
3. **保证可交付**：修复打包和 CLI 配置
4. **提升可维护性**：清理技术债、统一代码规范

## Glossary

- **Sensitive_Credentials**: 敏感凭证，包括数据库密码、API 密钥等不应硬编码在代码中的信息
- **Stub_Implementation**: 桩实现/伪实现，用于占位的临时代码，不应在生产环境使用
- **Package_Distribution**: 包分发，通过 pip/wheel 安装的 Python 包
- **Console_Script**: 控制台脚本，通过 pyproject.toml 定义的命令行入口点
- **Import_Side_Effect**: 导入副作用，在 import 时执行的代码（如修改 sys.path、print、创建目录等）
- **Wildcard_Import**: 通配符导入，使用 `from module import *` 的导入方式
- **Technical_Debt**: 技术债，为了快速交付而采用的次优解决方案，需要后续改进

---

## Requirement 1: 安全 - 移除硬编码敏感凭证

**User Story:** 作为开发者，我希望敏感凭证不被硬编码在代码中，这样可以避免泄露风险并支持多环境配置。

### Acceptance Criteria

1. GIVEN 系统需要数据库连接 WHEN 初始化 ConnectionManager THEN 系统 SHALL 从 ALPHADB_URL 环境变量读取连接字符串，或回退到分离的环境变量
2. GIVEN 连接字符串格式 WHEN 解析 ALPHADB_URL THEN 系统 SHALL 支持 PostgreSQL URL 格式（postgresql://user:password@host:port/database）
3. GIVEN 代码中存在默认数据库配置 WHEN 提供默认值 THEN 系统 SHALL 仅包含非敏感信息（host、port、database），密码字段 SHALL 为 None 或空字符串
4. GIVEN 密码未配置 WHEN 尝试连接数据库 THEN 系统 SHALL 抛出清晰的错误信息，提示用户配置 ALPHADB_URL 或分离的环境变量
5. GIVEN 系统记录日志 WHEN 打印连接信息 THEN 系统 SHALL 仅记录 host、port、database，SHALL NOT 记录密码
6. GIVEN 开发环境需要快速启动 WHEN 使用开发模式 THEN 系统 MAY 允许空密码（仅限本地开发），并 SHALL 在日志中明确警告
7. GIVEN 配置来源多样 WHEN 加载配置 THEN 系统 SHALL 支持优先级：ALPHADB_URL > 分离环境变量 > .env 文件 > 默认值（非敏感）
8. GIVEN 需要向后兼容 WHEN 迁移到新配置方式 THEN 系统 SHALL 同时支持 ALPHADB_URL 和分离的环境变量（ALPHADB_HOST 等）
9. GIVEN 需要测试数据库连接 WHEN 编写单元测试 THEN 测试 SHALL 验证缺失密码时的错误处理行为，以及 URL 解析的正确性

### 受影响文件

- `src/data_infra/connection.py` (line 36)
- `src/data_infra/database_reader.py` (line 53)

---

## Requirement 2: 正确性 - 修复或标记回测引擎伪实现

**User Story:** 作为研究者，我希望回测引擎返回真实结果或明确标记为未实现，这样可以避免基于错误结果做出决策。

### Acceptance Criteria

1. GIVEN HikyuuBacktestEngine 当前为伪实现 WHEN 调用 run() 方法 THEN 系统 SHALL 抛出 NotImplementedError 并提供清晰的错误消息
2. GIVEN 伪实现被调用 WHEN 抛出 NotImplementedError THEN 错误消息 SHALL 包含："HikyuuBacktestEngine is not yet implemented. Please use strategy_lab runner or implement real adapter."
3. GIVEN 需要真实回测能力 WHEN 实现真实适配器 THEN 系统 SHALL 从 hikyuu 对象（System/TradeManager/Performance）提取真实数据
4. GIVEN 真实适配器实现 WHEN 提取权益曲线 THEN 系统 SHALL 从 hikyuu Performance 对象获取真实权益数据，而非随机生成
5. GIVEN 真实适配器实现 WHEN 提取交易记录 THEN 系统 SHALL 从 hikyuu TradeManager 获取真实交易列表
6. GIVEN 真实适配器实现 WHEN 提取持仓记录 THEN 系统 SHALL 从 hikyuu 获取真实持仓历史
7. GIVEN 真实适配器实现 WHEN 计算指标 THEN 系统 SHALL 基于真实数据计算 total_return、sharpe、max_drawdown 等指标
8. GIVEN 需要端到端测试 WHEN 编写集成测试 THEN 测试 SHALL 验证 BacktestResult 与 hikyuu 核心指标一致（标记为 pytest.mark.integration）
9. GIVEN 运行元数据需要标记 WHEN 使用伪实现 THEN run_meta SHALL 包含 "is_stub": true 字段

### 受影响文件

- `src/quantlab/engines/backtest/hikyuu_adapter.py` (line 245 起，多处)
  - line 313: 随机生成权益曲线
  - line 375: 示例交易记录
  - line 447: 示例持仓记录

---

## Requirement 3: 可交付性 - 修复打包和 CLI 配置

**User Story:** 作为用户，我希望通过 pip 安装后可以正常使用 CLI 命令，这样可以在任何环境中使用 QuantLab。

### Acceptance Criteria

1. GIVEN CLI 入口在根目录 WHEN 构建 wheel 包 THEN 系统 SHALL 将 CLI 模块移动到 src/ 目录下
2. GIVEN CLI 模块位置变更 WHEN 更新 pyproject.toml THEN console_scripts 配置 SHALL 指向 "quantlab.cli:main"
3. GIVEN CLI 模块导入旧包名 WHEN 更新导入语句 THEN 所有导入 SHALL 使用新包名 "quantlab.strategy_lab.*"
4. GIVEN 需要向后兼容 WHEN 提供兼容层 THEN 系统 MAY 创建 strategy_lab_hky 兼容模块，并 SHALL 提供弃用警告
5. GIVEN Python 版本声明为 3.9+ WHEN 代码使用 3.10+ 语法 THEN 系统 SHALL 统一升级 requires-python 到 ">=3.10"
6. GIVEN Python 版本升级 WHEN 更新配置 THEN pyproject.toml、README.md、分类器 SHALL 一致声明 Python 3.10+
7. GIVEN 核心模块依赖可选包 WHEN 用户安装最小集 THEN 系统 SHALL 使用延迟导入并提供清晰的错误提示
8. GIVEN scipy 被核心模块使用 WHEN 确定依赖策略 THEN scipy SHALL 移至核心依赖或使用延迟导入
9. GIVEN 包构建配置 WHEN 排除测试代码 THEN pyproject.toml SHALL 正确排除 "*.tests*" 和 "tests*"

### 受影响文件

- `quantlab_cli.py` (根目录，需迁移到 src/)
- `pyproject.toml` (line 10, 73, 82, 84)
- `src/quantlab/eval/factor.py` (line 27)
- `src/quantlab/eval/strategy.py` (line 28)

---

## Requirement 4: 可维护性 - 清理导入副作用和代码规范

**User Story:** 作为开发者，我希望库代码没有导入副作用，这样可以安全地导入和测试模块。

### Acceptance Criteria

1. GIVEN 库代码修改 sys.path WHEN 导入模块 THEN 系统 SHALL NOT 在库代码中使用 sys.path.insert
2. GIVEN 需要路径设置 WHEN 在入口脚本使用 THEN 系统 SHALL 仅在入口脚本/Notebook 中调用 bootstrap.setup_import_path()
3. GIVEN 库代码使用通配符导入 WHEN 重构导入 THEN 系统 SHALL 使用显式导入或明确定义 __all__
4. GIVEN 库代码包含 print 语句 WHEN 输出信息 THEN 系统 SHALL 使用 logging 模块替代 print
5. GIVEN 导入时执行 print WHEN 导入模块 THEN 系统 SHALL 移除导入时的 print，或改为 logger.debug
6. GIVEN 代码捕获异常 WHEN 处理异常 THEN 系统 SHALL 记录异常信息（至少 debug 级别），而非静默吞异常
7. GIVEN 配置文件硬编码路径 WHEN 使用路径 THEN 系统 SHALL 使用 PathManager.PROJECT_ROOT 推导路径
8. GIVEN 配置文件在导入时执行副作用 WHEN 导入配置 THEN 系统 SHALL 将副作用（mkdir、设置随机种子、过滤 warnings）移至显式函数
9. GIVEN 包含测试代码 WHEN 构建发行包 THEN 系统 SHALL 确保测试目录不被打包（移除 __init__.py 或调整 exclude）

### 受影响文件

- `src/quantlab/strategy_lab/analysis/attribution.py` (line 15)
- `src/quantlab/strategy_lab/core/db_kdata_loader.py` (line 19)
- `src/quantlab/strategy_lab/components/__init__.py` (line 5)
- `src/quantlab/strategy_lab/strategies/timing_strategy.py` (line 17)
- `src/quantlab/strategy_lab/core/data_adapter.py` (line 21)
- `src/quantlab/eval/robustness.py` (line 340)
- `src/quantlab/strategy_lab/analysis/feature_evaluator.py` (多处)
- `src/data_infra/registry.py` (line 322, 414, 427)
- `src/quantlab/strategy_lab/configs/exploration_config.py` (line 17)

---

## Requirement 5: 配置一致性 - 统一配置和文档

**User Story:** 作为开发者，我希望配置文件和文档保持一致，这样可以避免混淆和错误。

### Acceptance Criteria

1. GIVEN pytest 配置存在多处 WHEN 运行测试 THEN 系统 SHALL 保留唯一配置源（pytest.ini 或 pyproject.toml）
2. GIVEN 文档使用旧包名 WHEN 更新文档 THEN 所有文档 SHALL 使用新包名 "quantlab.strategy_lab"
3. GIVEN 代码包含 TODO WHEN 管理技术债 THEN 系统 SHALL 在 roadmap/issue 中跟踪 TODO 项
4. GIVEN 依赖边界不清 WHEN 定义依赖 THEN README SHALL 明确说明核心依赖 vs 可选依赖
5. GIVEN 可选依赖组存在 WHEN 用户安装 THEN README SHALL 提供安装示例（如 pip install quantlab[data]）

### 受影响文件

- `pytest.ini`
- `pyproject.toml` (line 92)
- `docs/strategy_lab/README.md`
- `README.md`
- `src/data_infra/cleaners/alignment.py` (line 198)

---

## 优先级排序

### 高优先级（影响安全/正确性/可交付）

1. **Requirement 1**: 移除硬编码密码（安全风险）
2. **Requirement 3**: 修复打包和 CLI（可交付性）
3. **Requirement 2**: 修复回测引擎伪实现（正确性）

### 中优先级（影响稳定性/可维护性）

4. **Requirement 4**: 清理导入副作用和代码规范

### 低优先级（文档和配置一致性）

5. **Requirement 5**: 统一配置和文档

---

## 实施策略

### 阶段 1：安全和可交付（必须完成）

- 移除硬编码密码
- 修复打包/CLI 配置
- 对齐 Python 版本声明

### 阶段 2：正确性（必须完成）

- 修复或明确标记回测引擎伪实现

### 阶段 3：可维护性（渐进式）

- 清理 sys.path 注入
- 替换通配符导入
- 替换 print 为 logging
- 修复静默异常

### 阶段 4：文档和配置（可选）

- 统一配置文件
- 更新文档
- 跟踪 TODO

---

## 验收标准

### 安全验收

- [ ] 代码中无硬编码密码
- [ ] 日志中不输出敏感信息
- [ ] 缺失密码时有清晰错误提示

### 可交付验收

- [ ] pip install 后 CLI 可用
- [ ] Python 版本声明一致
- [ ] 核心功能无可选依赖导入错误

### 正确性验收

- [ ] 回测引擎明确标记实现状态
- [ ] 伪实现抛出 NotImplementedError
- [ ] 真实实现通过集成测试

### 可维护性验收

- [ ] 库代码无 sys.path 修改
- [ ] 库代码无导入时 print
- [ ] 异常处理有日志记录
