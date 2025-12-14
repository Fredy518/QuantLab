# Requirements Document: QuantLab Research Workspace

## Introduction

本需求文档定义 QuantLab 作为研究型 monorepo 的架构重构方案。

### 项目定位

- **个人研究中枢**：不对外发布、不做服务，专注于策略研究
- **策略范式不设限**：ML/DL/传统/事件驱动/因子研究都能自然共存
- **核心理念**：稳定内核小而精，研究工作区大而自由

### 两大区域

- **Stable_Core（`src/quantlab` + `data_infra`）**：变更少、跨项目复用、可测试
- **Research_Workspace（`research/`）**：按论文/想法/临时探索组织，允许快速试错和不完美代码；成熟后再上收到内核

### 目标形态

**Stable Core** 包含：
- `core/`：项目根定位、统一路径/输出、日志、轻量配置
- `data/`：Feature Store 访问、特征构造/变换、多频率对齐与样本切分
- `alphas/`：可复用因子/alpha 原语（纯函数/小类，不强制继承）
- `engines/`：回测引擎（hikyuu/qlib）、ML 工具箱、组合构建
- `eval/`：因子/策略评估与稳健性验证（以研究问题为中心）
- `strategy_lab/`：现有 7 层框架保留为可选工具箱，不再是必经主路

**Research Workspace** 推荐（非强制）：
- `papers/`：论文复现（含元数据：标题、作者、年份、链接）
- `ideas/`：想法验证（最小结构：notebook + 可选 src）
- `playground/`：快速实验（任意结构）
- `_template/`：项目模板

## Glossary

- **Stable_Core**: 稳定内核（对应 `src/quantlab` 和 `data_infra`），提供数据访问、回测引擎、评估工具等原语能力，变更频率低
- **Research_Project**: 研究工作区中的独立项目，可包含 notebooks、私有代码、配置、依赖声明
- **AlphaDB**: 本地 PostgreSQL 数据库 `alphadb`（由外部流程维护），作为上游权威数据源（Source of Truth）供 QuantLab 只读访问
- **Data_Infrastructure**: `data_infra`（本项目内），只读读取 alphadb，将“研究常用的数据产品”物化输出到 `data/`，不回写 alphadb
- **Data_Directory**: 根目录 `data/`（本项目内），研究友好的物化数据产品库/快照库（可重建、可追溯）；默认只允许 `data_infra` 写入，研究代码只读
- **Feature_Store**: 特征仓库（建议为 `data/feature_store/`，兼容旧布局 `data/daily|weekly|monthly`），存储清洗后的市场数据和计算好的特征
- **Backtest_Engine**: 回测引擎（`quantlab/engines/backtest/`），默认使用 hikyuu，可选配 qlib 用于 AI 策略
- **Run_Metadata**: 运行元数据，包含配置快照、git hash、数据哈希、随机种子，用于复现
- **Upstreaming**: 将研究项目中验证成熟的代码"上收"到 Stable_Core 的过程，需满足通用性、测试、文档准入标准

---

## Requirement 1: 数据现实与分工 - 三层数据观

**User Story:** 作为研究者，我希望清晰区分数据源职责，这样我可以在研究和回测中使用最合适的数据源，而不产生混淆。

### 背景

QuantLab 需要同时面对多类数据资产，必须明确边界与单向依赖：

1. **alphadb（本地 Postgres）**：上游权威源（Source of Truth），由外部流程维护；QuantLab 只读访问
2. **data/（根目录数据目录）**：研究侧物化数据产品库/快照库，由 `data_infra` 从 alphadb 读取并产出；研究项目默认只读消费
3. **hikyuu store（E:/stock）**：回测侧高性能行情源，由 hikyuu GUI 维护（封闭流程），QuantLab 只读访问

### Acceptance Criteria

1. GIVEN alphadb 由外部流程维护 WHEN QuantLab 访问 alphadb THEN 系统 SHALL 将其作为上游权威源；`data_infra` SHALL 仅以只读方式访问并 SHALL NOT 回写 alphadb
2. GIVEN `data_infra` 需要为研究产出数据产品 WHEN 物化数据 THEN 系统 SHALL 将产物写入根目录 `data/`，并生成可追溯元数据（如 `snapshot_id` 与 `manifest.json`）
3. GIVEN 多项目研究需要统一口径 WHEN 研究项目读取数据 THEN 系统 SHALL 支持按 `snapshot_id` 消费 `data/` 的不可变快照；每次 run SHALL 在 `run_meta.json` 中记录所用 `snapshot_id`/manifest 引用
4. GIVEN `data/` 为研究数据产品库 WHEN 研究代码访问 `data/` THEN 系统 SHALL 将其视为只读消费层（默认仅允许 `data_infra` 写入；研究者如需变更需通过 `data_infra` 重建）
5. GIVEN 研究者需要回测行情 WHEN 使用 Backtest_Engine(hikyuu) THEN 系统 SHALL 直接读取 hikyuu store（E:/stock），QuantLab 绝不写入/改动此目录
6. GIVEN 系统访问 hikyuu store WHEN 连接 E:/stock THEN 系统 SHALL 使用只读连接/只读模式，并在尝试写入时显式报错
7. GIVEN 系统需要数据源抽象 WHEN 提供数据访问接口 THEN 系统 SHALL 实现极小的 Provider 接口（get_bars、get_calendar、get_adjust_factors 等）
8. GIVEN Provider 接口实现 WHEN 研究场景 THEN 系统 SHALL 提供 PostgresRawProvider(alphadb) 返回 DataFrame
9. GIVEN Provider 接口实现 WHEN 回测场景 THEN 系统 SHALL 提供 HikyuuProvider(E:/stock) 返回 hikyuu KData/Indicator
10. GIVEN 研究代码或回测引擎 WHEN 访问数据 THEN 系统 SHALL 依赖 Provider 接口或 Feature_Store API，而非硬绑存储路径
11. GIVEN 实验或项目配置 WHEN 指定行情来源 THEN 系统 SHALL 支持 per-run/per-project 配置 price_source = alphadb | hikyuu | mixed，并在 run_meta.json 里记录；若 mixed 或两边口径可能不一致，则系统 SHALL 提示潜在差异

### 三层数据观（附录）

```
alphadb (Postgres, upstream)              →  上游权威源（外部维护，QuantLab 只读）
    ↓ data_infra materialize (read-only)
data/ (Data_Directory, snapshots+products) →  研究侧物化数据产品库/快照库（供多项目共享与复现）
    ↓ consume by snapshot_id
Research Projects / Feature APIs

hikyuu store (E:/stock)     →  回测侧高性能行情源（只读）
    ↓ BacktestEngine(hikyuu)
Backtest Results
```

## Requirement 2: qlib 适配 - 双模式数据访问

**User Story:** 作为研究者，我希望在使用 qlib 引擎时能灵活选择数据模式，这样我可以在快速试错和严格复现之间切换。

### Acceptance Criteria

1. GIVEN 研究者使用 qlib 引擎 WHEN 需要快速试错 THEN 系统 SHALL 提供快速模式（QlibPostgresProvider 直连 alphadb），适合小规模调参
2. GIVEN 研究者使用 qlib 引擎 WHEN 需要严格复现 THEN 系统 SHALL 提供冻结模式（QlibStoreBuilder 从 alphadb 物化生成 qlib LocalProvider 数据集）
3. GIVEN 冻结模式被使用 WHEN 生成 qlib store THEN 系统 SHALL 固定交易日历、instruments/universe、字段口径、代码映射，并产出 qlib_store_meta.json
4. GIVEN qlib store 被创建 WHEN 记录元数据 THEN 系统 SHALL 在 qlib_store_meta.json 中包含 alphadb 快照信息、生成时间、数据版本
5. GIVEN 研究者运行 qlib 回测 WHEN 使用冻结模式 THEN 系统 SHALL 在 run_meta.json 中记录 qlib_store_meta.json 的引用

### qlib 数据模式对比（附录）

| 模式 | 数据源 | 适用场景 | 优点 | 缺点 |
|------|--------|---------|------|------|
| 快速模式 | QlibPostgresProvider → alphadb | 小规模试想法、调参 | 实时、灵活 | 性能较低 |
| 冻结模式 | QlibStoreBuilder → data/derived/qlib_store/ | 大批跑、写报告、严格复现 | 高性能、可复现 | 需要预先物化 |

## Requirement 3: 稳定内核 - 基础设施与数据原语

**User Story:** 作为研究者，我希望有轻量级基础设施和稳定的数据访问，这样我可以专注于策略逻辑而不是管道细节。

### Acceptance Criteria

1. GIVEN 研究者需要项目根路径 WHEN 使用 `quantlab/core/` THEN 系统 SHALL 提供 project_root 检测、统一路径管理（data/outputs/configs）、简单日志工具、轻量配置加载（YAML/JSON）
2. GIVEN 研究者需要历史数据 WHEN 调用 Feature_Store 访问 API THEN 系统 SHALL 返回日度/周度/月度频率的清洗后数据
3. GIVEN 研究者需要组装训练数据 WHEN 使用 FeatureBuilder THEN 系统 SHALL 提供 X/y 组装与标签构建；频率对齐/样本切分由 FeatureLoader 或数据层原语完成（可扩展特征转换能力）
4. GIVEN 研究者需要可复用因子 WHEN 使用 `quantlab/alphas/` THEN 系统 SHALL 提供纯函数或轻量级类返回 Series/DataFrame，无需继承基类，可选元数据（描述、参数、预期 IC）
5. GIVEN data_infra 需要扩展 WHEN 添加新数据源或 fetcher THEN 系统 SHALL 提供迁移脚本或文档，尽量不破坏核心数据 schema
6. GIVEN 研究者使用基础设施 THEN 系统 SHALL NOT 对研究代码施加框架约束
7. GIVEN 研究脚本或 Notebook 在仓库内运行 WHEN 导入 Stable_Core THEN 系统 SHALL 无需安装发布包即可导入（依赖 project_root/路径管理自动定位）

## Requirement 4: 回测引擎 - hikyuu 默认，qlib 可选

**User Story:** 作为研究者，我希望有统一的回测接口，这样我可以在传统策略和 AI 策略之间切换而不重写代码。

### Acceptance Criteria

1. GIVEN 研究者需要回测 WHEN 使用 Backtest_Engine THEN 系统 SHALL 提供最小统一接口（输入：策略逻辑+数据，输出：BacktestResult）
2. GIVEN 研究者使用传统策略 WHEN 选择 hikyuu 引擎 THEN 系统 SHALL 作为默认事件驱动回测路径；必要时提供向量化/批回测辅助工具
3. GIVEN 研究者使用 AI 策略 WHEN 选择 qlib 引擎 THEN 系统 SHALL 支持 prediction-based 策略，适配 qlib 的 Executor 和 Backtest 模块
4. GIVEN 回测完成 WHEN 获取结果 THEN 两种引擎 SHALL 返回统一的 BacktestResult 对象（包含 equity_curve、trades、positions、metrics、logs）
5. GIVEN 研究者有自定义回测需求 WHEN 不使用内置引擎 THEN 系统 SHALL 允许直接编写回测逻辑，无需适配器

## Requirement 5: 评估工具集 - 以研究问题为中心

**User Story:** 作为研究者，我希望有统一的评估工具，这样我可以快速评估因子有效性和策略表现。

### Acceptance Criteria

1. GIVEN 研究者需要评估因子 WHEN 使用评估 API THEN 系统 SHALL 提供以研究问题为中心的高阶接口（如因子评估、策略评估、稳健性检查），返回 IC/IR、分层回测、显著性检验结果
2. GIVEN 研究者需要评估策略 WHEN 使用策略评估 API THEN 系统 SHALL 返回绩效指标、归因分析、风险调整收益
3. GIVEN 研究者需要检查稳健性 WHEN 使用稳健性检查 API THEN 系统 SHALL 返回参数敏感性和稳定性分析
4. GIVEN 评估结果生成 WHEN 保存到磁盘 THEN 系统 SHALL 包含足够元数据以支持复现（配置、数据版本、随机种子）
5. GIVEN 研究者需要自定义评估 THEN 系统 SHALL 提供底层工具函数（如 IC 计算、分层函数），允许组合使用

### API 设计参考（附录）

```python
# 因子评估
evaluate_factor(factor_series, returns, **kwargs) -> FactorReport

# 策略评估
evaluate_strategy(backtest_result, **kwargs) -> StrategyReport

# 稳健性检查
check_robustness(strategy, param_grid, **kwargs) -> RobustnessReport
```

## Requirement 6: 研究工作区 - 项目一等公民

**User Story:** 作为研究者，我希望快速创建和管理研究项目，这样我可以组织论文复现、想法验证和快速实验。

### Acceptance Criteria

1. GIVEN 研究者需要新项目 WHEN 在 `research/` 下创建子目录 THEN 系统 SHALL 提供推荐模板（包含 README、notebooks/、src/、configs/），但允许任意扩展
2. GIVEN 研究项目有特定依赖 WHEN 项目包含 requirements.txt 或 pyproject.toml THEN 系统 SHALL 提供推荐的隔离方式与模板（如 conda env 或 venv）；允许项目声明依赖文件
3. GIVEN 研究者编写项目代码 THEN 系统 SHALL NOT 要求继承框架基类或遵循特定层次结构
4. GIVEN 研究项目成熟 WHEN 代码验证通过 THEN 系统 SHALL 支持将通用组件 Upstreaming 到 Stable_Core
5. GIVEN 研究者需要快速试错 WHEN 使用 `research/playground/` THEN 系统 SHALL 允许任意结构，无文档或版本控制要求

### 推荐目录约定（非强制）

```
research/
├── papers/          # 论文复现（含元数据：标题、作者、年份、链接）
├── ideas/           # 想法验证（最小结构：notebook + 可选 src）
└── playground/      # 快速实验（任意结构）
```

## Requirement 7: 工作流与复现 - 批跑主路，Notebook 探索

**User Story:** 作为研究者，我希望批量运行实验并保留完整的复现信息，这样我可以追溯和对比历史结果。

### Acceptance Criteria

1. GIVEN 研究者运行实验 WHEN 使用 Python 脚本批跑 THEN 系统 SHALL 作为主要工作流；SHOULD 允许通过脚本/工具进行参数扫描与并行执行
2. GIVEN 研究者探索数据或调试 WHEN 使用 Jupyter Notebook THEN 系统 SHALL 允许调用与脚本相同的业务逻辑（从 src/ 导入），Notebook 仅用于交互探索
3. GIVEN 实验运行 WHEN 开始执行 THEN 系统 SHALL 生成唯一 run_id 和 Run_Metadata（包含配置快照、git hash、data snapshot_id/manifest 引用、alphadb 快照/口径、hikyuu store 版本信息、随机种子；若用 qlib store 也记录其 meta）
4. GIVEN 实验完成 WHEN 保存结果 THEN 系统 SHALL 默认输出到 `outputs/research/<project_name>/<run_id>/`，包含 run_meta.json 和结果文件
5. GIVEN 研究者需要自定义输出路径 WHEN 在配置中指定 output_dir THEN 系统 SHALL 允许覆盖默认路径，但仍生成 run_meta.json

### 输出管理约定（推荐）

- **默认集中式**：`outputs/research/<project>/<run_id>/`
- **可选本地**：`research/<project>/outputs/<run_id>/`（项目隔离）
- **共享结果**：`outputs/experiments/`（跨项目对比）

## Requirement 8: Upstreaming 与治理 - 准入标准

**User Story:** 作为研究者，我希望有清晰的 upstreaming 流程，这样我可以将成熟代码贡献回稳定内核，同时保持内核质量。

### Acceptance Criteria

1. GIVEN 研究代码准备 upstreaming WHEN 提交前 THEN 系统 SHALL 要求满足准入标准：通用性重构、最小测试覆盖、API 文档、版本/接口说明
2. GIVEN 因子函数成熟 WHEN upstreaming THEN 系统 SHALL 将纯函数从 `research/*/src/` 移动到 `quantlab/alphas/`，并添加元数据（描述、参数、预期 IC 范围）
3. GIVEN 工具函数成熟 WHEN upstreaming THEN 系统 SHALL 重构为 Stable_Core 中的通用模块（放入合适子包），移除研究特定逻辑
4. GIVEN upstreaming 完成 WHEN 更新研究项目 THEN 系统 SHALL 修改导入路径，从 Stable_Core 导入而非本地 src
5. GIVEN upstreaming 冲突 WHEN 接口不兼容 THEN 系统 SHALL 必要时提供迁移说明/轻量适配，保证现有研究可继续运行

### Upstreaming 检查清单（附录）

- [ ] 代码通用性：移除硬编码路径、项目特定配置
- [ ] 测试覆盖：至少包含核心功能的单元测试
- [ ] 文档：函数/类有 docstring，模块有 README
- [ ] 接口稳定性：明确版本号，记录破坏性变更

## Requirement 9: 迁移路径 - 保留核心，重组外围

**User Story:** 作为研究者，我希望平滑迁移到新架构，这样我可以保留现有数据和核心代码，同时逐步采用新组织方式。

### Acceptance Criteria

1. GIVEN 迁移开始 WHEN 保留核心模块 THEN 系统 SHALL 维持 `data/` 和 `data_infra/` 不变，仅调整访问 API
2. GIVEN strategy_lab 需要重组 WHEN 提取可复用组件 THEN 系统 SHALL 将回测引擎移至 `quantlab/engines/backtest/`，评估工具移至 `quantlab/eval/`
3. GIVEN 现有实验需要迁移 WHEN 整理历史项目 THEN 系统 SHALL 将它们移动到 `research/papers/` 或 `research/ideas/`，保留原始结构
4. GIVEN 迁移完成 WHEN 清理旧结构 THEN 系统 SHALL 将不再使用的代码归档到 `archive/`，提供迁移映射文档
5. GIVEN 迁移文档创建 WHEN 研究者查阅 THEN 系统 SHALL 提供从旧路径到新组织的清晰映射表和示例

### 迁移映射（附录）

| 旧路径（实际） | 旧路径（别名） | 新路径 | 说明 |
|---------------|---------------|--------|------|
| `src/quantlab/strategy_lab/runner/` | `strategy_lab_hky/runner/` | `quantlab/engines/backtest/` | 回测引擎 |
| `src/quantlab/strategy_lab/analysis/` | `strategy_lab_hky/analysis/` | `quantlab/eval/` | 评估工具 |
| `src/quantlab/strategy_lab/validation/` | `strategy_lab_hky/validation/` | `quantlab/eval/` | 合并到评估 |
| `results/` | - | `research/papers/` 或 `archive/` | 按项目迁移或归档 |
| `src/quantlab/strategy_lab/` | `strategy_lab_hky/` | 保留为可选工具箱/逐步降级 | 不强制废弃 |
