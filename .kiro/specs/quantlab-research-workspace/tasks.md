# 实施计划：QuantLab 研究工作区

本实施计划将设计转化为可执行的任务列表。任务按照依赖关系组织，每个任务都引用相应的需求。

## 任务组织原则

- 任务按模块组织，每个模块独立可测试
- 核心基础设施优先，然后是数据层、引擎层、评估层
- 每个任务包含明确的验收标准
- 测试任务标记为可选（*），但核心功能测试除外

## 实施状态总结

**已完成的阶段**：
- ✅ 阶段 1：核心基础设施（完成）
- ✅ 阶段 2：数据源抽象层（完成）
- ✅ 阶段 3：Feature Store 访问层（完成）
- ✅ 阶段 4：Alpha 因子库（完成）
- ✅ 阶段 5：回测引擎（完成）
- ✅ 阶段 6：qlib 适配器（完成）
- ✅ 阶段 7：评估工具集（完成）
- ⏳ 阶段 8-10：其他阶段（未开始）

**当前重点**：进入阶段 8（Portfolio 与 ML 模块占位）

---

## 阶段 1：核心基础设施 ✅

- [x] 1. 项目根目录定位与路径管理


    - [x] 1.1 在新 quantlab/core 中封装 ProjectRoot


    - 从 `src/quantlab/strategy_lab/core/project_root.py` 迁移/薄封装
    - 创建 `src/quantlab/core/project_root.py`
    - 导出 `get_project_root()` 和 `PROJECT_ROOT` 常量
    - 避免 Stable Core 反向依赖可选工具箱
    - _需求: R3-AC1, R3-AC7_

    - [x] 1.2 创建新的 quantlab/core 目录并实现 PathManager 模块

    - 创建 `src/quantlab/core/` 目录
    - 创建 `src/quantlab/core/paths.py`
    - 定义所有核心目录常量（DATA_DIR, OUTPUTS_DIR, RESEARCH_DIR 等）
    - 定义新 data/ 结构常量（META_DIR, BASE_DIR, FEATURE_STORE_DIR, DERIVED_DIR, SNAPSHOTS_DIR）
    - 定义 FEATURE_STORE_DAILY/WEEKLY/MONTHLY 指向 feature_store/ 子目录
    - 定义 QLIB_STORE = DERIVED_DIR / "qlib_store"
    - 实现 `get_research_project_path()` 和 `get_run_output_path()`
    - 实现 `ensure_dir()` 确保目录存在
    - _需求: R3-AC1_

    - [x] 1.3 迁移并适配轻量级日志工具


    - 创建 `src/quantlab/core/logging.py`
    - 从 strategy_lab 提取简化的日志配置
    - 提供简单的日志配置和输出
    - 支持不同日志级别
    - _需求: 3.1_

    - [x] 1.4 迁移并适配轻量级配置加载


    - 创建 `src/quantlab/core/config.py`
    - 从 strategy_lab/core/config_manager.py 提取核心功能
    - 支持 YAML/JSON 配置文件加载
    - 提供配置合并和覆盖机制
    - _需求: 3.1_

    - [x] 1.5 实现 src-layout 免安装导入支持


    - 创建 `src/quantlab/core/bootstrap.py`
    - 实现 `setup_import_path()` 函数，自动将 src/ 添加到 sys.path
    - 复用现有 project_root 模块功能
    - 提供使用指南：在研究脚本/Notebook 开头调用 bootstrap
    - 备选方案文档：PYTHONPATH=src 或 pip install -e .
    - _需求: 3.7_

    - [x] 1.6 测试核心基础设施


    - 单元测试：项目根定位在不同目录层级
    - 单元测试：路径管理器返回正确路径
    - 单元测试：ensure_dir 创建目录
    - 单元测试：配置加载正确
    - 单元测试：bootstrap 导入路径设置正确
    - _需求: R3-AC1, R3-AC7_

- [x] 2. 运行元数据管理

  - [x] 2.1 实现 RunMetadata 数据类
    - 创建 `src/quantlab/core/run_metadata.py`
    - 定义 RunMetadata dataclass（包含 run_id, git 信息, 数据版本, 配置快照等）
    - 实现 `create()` 类方法生成元数据
    - 实现 `save()` 方法保存到 run_meta.json
    - _需求: 7.3_

  - [x] 2.2 实现 git 信息获取
    - 实现 `_get_git_info()` 静态方法
    - 获取 git hash, branch, dirty 状态
    - 处理 git 不可用的情况
    - _需求: 7.3_

  - [x] 2.3 实现数据版本信息获取




    - 实现 `_get_data_version()` 静态方法
    - 支持 alphadb, hikyuu, mixed 三种模式
    - 返回 data_snapshot_id（从 data/_meta/current.json 读取）
    - 返回 data_manifest_path（指向 manifest.json 的路径）
    - 记录 alphadb 快照信息
    - 记录 hikyuu store 版本
    - 记录 qlib_store_meta_path（如使用）
    - 在 run_meta.json 中记录 data_snapshot_id 和 data_manifest_path
    - _需求: R1-AC3, R7-AC3, R7-AC4_

  - [x] 2.4 实现价格来源显式声明
    - 每次 run 必须声明 price_source（alphadb/hikyuu/mixed）
    - 若 price_source = "mixed"，必须同时记录两边版本
    - 在 run_meta.json 中添加 price_source_note 字段
    - 系统提示潜在口径差异
    - _需求: 1.8, 7.3_

  - [x] 2.5 属性测试：元数据序列化 round-trip
    - **属性测试：元数据序列化/反序列化一致性**
    - 使用 hypothesis 生成随机元数据
    - 验证序列化后反序列化保持一致
    - _需求: 7.3_

---

## 阶段 2：数据源抽象层 ✅

**边界定义**：
- **PostgresRawProvider**：研究侧临时直连工具，提供最小原语（交易日历、OHLCV、复权因子）
- **不做**：指标/特征计算、缺失处理口径、频率对齐、去极值/标准化、样本切分
- **不做**：研究常用数据产品的物化与版本管理（这些由 data_infra → data/ 负责）
- **主流程**：研究项目通过 data/ 的 snapshot_id + manifest 消费数据产品

- [x] 3. 数据源提供者接口

  - [x] 3.1 创建数据提供者目录结构
    - 创建 `src/quantlab/data/` 目录
    - 创建 `src/quantlab/data/providers/` 目录
    - 创建 `src/quantlab/data/__init__.py`
    - 创建 `src/quantlab/data/providers/__init__.py`
    - _需求: 1.1_

  - [x] 3.2 定义 ResearchDataProvider 接口
    - 创建 `src/quantlab/data/providers/interface.py`
    - 定义 ResearchDataProvider 抽象基类
    - 定义 `get_bars()`, `get_calendar()` 抽象方法
    - 定义 `get_adjust_factors()` 可选方法（默认抛出 NotImplementedError）
    - _需求: 1.1, 1.4_

  - [x] 3.3 定义 BacktestDataProvider 接口
    - 在 `interface.py` 中定义 BacktestDataProvider 抽象基类
    - 定义 `get_calendar()` 抽象方法
    - 不强制统一数据获取方法，由子类根据引擎定义
    - _需求: 1.1_

- [x] 4. PostgresRawProvider 实现

  - [x] 4.1 实现 PostgresRawProvider
    - 创建 `src/quantlab/data/providers/postgres.py`
    - 继承 ResearchDataProvider
    - 复用现有 data_infra/connection.py 和 database_reader.py
    - 实现 `get_bars()` 从 alphadb 读取行情
    - 实现 `get_calendar()` 从 alphadb 读取交易日历
    - 实现 `get_adjust_factors()` 从 alphadb 读取复权因子
    - _需求: 1.1, 1.2_

  - [x] 4.2 测试 PostgresRawProvider（集成测试）
    - 集成测试：连接 alphadb 并读取真实数据
    - 集成测试：get_bars 返回正确格式的 DataFrame
    - 集成测试：get_calendar 返回交易日列表
    - 集成测试：get_adjust_factors 返回复权因子
    - 标记为 pytest.mark.integration，依赖外部 alphadb
    - _需求: 1.1_

- [x] 5. HikyuuProvider 实现

  - [x] 5.1 实现 HikyuuProvider
    - 创建 `src/quantlab/data/providers/hikyuu.py`
    - 继承 BacktestDataProvider
    - 实现 `__init__()` 只读模式打开 hikyuu store
    - 实现 `_ensure_readonly()` 确保只读访问
    - 实现 `get_kdata()` 返回 hikyuu 原生 KData 对象
    - 实现 `get_indicator()` 返回 hikyuu 原生 Indicator 对象
    - 实现 `get_calendar()` 从 hikyuu 获取交易日历
    - _需求: 1.2, 1.3_

  - [x] 5.2 实现 DataFrame 转换方法（可选）
    - 实现 `get_bars_as_dataframe()` 用于研究侧
    - 调用 `get_kdata()` 然后转换为 DataFrame
    - 添加性能警告注释
    - _需求: 1.2_

  - [x] 5.3 测试 HikyuuProvider（集成测试）
    - 集成测试：只读模式初始化
    - 集成测试：若目录可写则 warning，不提供写 API
    - 集成测试：读取 hikyuu store 真实数据
    - 标记为 pytest.mark.integration，依赖外部 hikyuu store
    - _需求: R1-AC5, R1-AC6_

---

## 阶段 2.5：数据物化与快照管理

- [x] 5.5 data/ 目录结构与快照管理







  - [x] 2.5.1 创建 data/ 新目录结构

    - 创建 `data/_meta/` 目录（catalog + current 指针）
    - 创建 `data/base/` 目录（calendar/universe/benchmarks）
    - 创建 `data/feature_store/` 目录（daily/weekly/monthly）
    - 创建 `data/derived/` 目录（qlib_store 等派生存储）
    - 创建 `data/snapshots/` 目录（不可变快照）
    - _需求: R1-AC1, R1-AC2, R1-AC3_

  - [x] 2.5.2 实现 data_infra 物化流程


    - data_infra 只读访问 alphadb
    - 物化数据产品到 data/feature_store/
    - 生成 data/_meta/catalog.yaml（数据集名→路径/格式/schema）
    - 生成 data/_meta/current.json（默认 snapshot 指针）
    - 生成 manifest.json 记录数据版本和哈希
    - _需求: R1-AC1, R1-AC2_

  - [x] 2.5.3 实现快照管理（轻快照优先）


    - 优先实现轻快照：manifest.json + hashes + 指针
    - 支持创建快照到 data/snapshots/<snapshot_id>/
    - 快照包含 manifest.json 记录数据版本和引用
    - 支持按 snapshot_id 读取历史数据
    - 后续增强：全量复制/硬链接/增量快照（可选）
    - _需求: R1-AC3, R7-AC3_

  - [x] 2.5.4 明确数据访问权限规则


    - 默认仅 data_infra 可写入 data/
    - 研究代码只读消费 data/
    - 在 README 和文档中明确说明此规则
    - 添加权限检查和警告机制
    - _需求: R1-AC4_

---

## 阶段 3：Feature Store 访问层

- [x] 6. FeatureLoader 实现





  - [x] 6.1 实现新的 FeatureLoader

    - 创建 `src/quantlab/data/loader.py`
    - 实现 `__init__()` 初始化频率和基础路径
    - 默认从 `data/feature_store/<freq>/` 读取
    - 支持按 snapshot_id 从 `data/snapshots/<snapshot_id>/feature_store/<freq>/` 读取
    - 实现 `load()` 加载单个特征
    - 实现 `load_multiple()` 加载多个特征并合并
    - 可选：兼容旧布局回退到 `data/daily|weekly|monthly`（向后兼容）
    - _需求: R3-AC2, R3-AC3, R1-AC3_

  - [x] 6.2 实现多频率对齐

    - 实现 `align_frequencies()` 方法
    - 使用 forward fill 对齐到目标频率
    - 添加 lookahead 防止约束（只能使用当期及之前信息）
    - 处理缺失值
    - _需求: 3.3_

  - [x] 6.3 属性测试：频率对齐正确性

    - **属性测试：多频率对齐无 lookahead**
    - 生成随机多频率数据
    - 验证对齐后无未来信息泄漏
    - _需求: R3-AC3_

- [x] 7. FeatureBuilder 实现





  - [x] 7.1 实现新的 FeatureBuilder

    - 创建 `src/quantlab/data/builder.py`
    - 实现 `__init__()` 接收 FeatureLoader
    - 实现 `build_xy()` 组装 X 和 y
    - 实现日期过滤和 NaN 对齐
    - 区别于现有 strategy_lab 的 FeatureBuilder，专注于研究侧
    - _需求: 3.3_

  - [x] 7.2 实现标签构建函数

    - 实现 `build_label_forward_return()` 构建前向收益率标签
    - 支持自定义标签构建函数
    - _需求: 3.3_

  - [x] 7.3 测试 FeatureBuilder

    - 单元测试：build_xy 返回正确的 X, y
    - 单元测试：日期过滤正确
    - 单元测试：NaN 对齐正确
    - _需求: R3-AC3_

- [x] 8. FeatureTransformer 迁移/包装





  **重要说明**：复用 strategy_lab/data/ 现有实现。

  - [x] 8.1 迁移 FeatureTransformer

    - 从 `src/quantlab/strategy_lab/data/feature_store.py` 提取 FeatureTransformer 类
    - 从 `src/quantlab/strategy_lab/data/transforms.py` 提取转换函数
    - 包装现有实现，对齐新接口到 `src/quantlab/data/transformer.py`
    - 必要时简化/重构，但优先复用而非重写
    - 支持 fit/transform 模式（防泄漏）
    - 支持特征重放（时间序列场景）
    - _需求: 3.3_

  - [x] 8.2 迁移常用转换器

    - 从 `src/quantlab/strategy_lab/data/transforms.py` 迁移转换函数
    - 迁移标准化转换器（zscore, rolling_zscore）
    - 迁移归一化转换器（minmax_scale）
    - 迁移其他转换器（rolling_percentile, rolling_sum, quantile_bins）
    - 确保所有转换器防止 lookahead
    - _需求: 3.3_


  - [x] 8.3 测试 FeatureTransformer
    - 单元测试：fit/transform 正确
    - 单元测试：无 lookahead 泄漏
    - 属性测试：转换后数据范围正确
    - _需求: R3-AC3_

---

## 阶段 4：Alpha 因子库

- [x] 9. Alpha 因子库骨架





  - [x] 9.1 创建 alphas 目录结构


    - 创建 `src/quantlab/alphas/` 目录
    - 创建 `__init__.py` 和 `README.md`
    - 定义因子命名和组织约定
    - _需求: 3.4_

  - [x] 9.2 定义 AlphaMetadata


    - 在 `src/quantlab/alphas/metadata.py` 中定义 AlphaMetadata dataclass
    - 包含 name, description, parameters, expected_ic_range, applicable_frequencies, reference, author, created_at
    - _需求: 3.4_

  - [x] 9.3 实现示例因子


    - 实现 `momentum.py` 动量因子
    - 实现 `value.py` 价值因子
    - 每个因子包含纯函数和元数据
    - 添加使用示例
    - _需求: 3.4_

  - [x] 9.4 测试 Alpha 因子


    - 单元测试：示例因子计算正确
    - 单元测试：元数据完整
    - _需求: R3-AC4_

---

## 阶段 5：回测引擎

- [x] 10. 回测引擎统一接口





  - [x] 10.1 创建回测引擎目录结构

    - 创建 `src/quantlab/engines/` 目录
    - 创建 `src/quantlab/engines/backtest/` 目录
    - 创建相应的 `__init__.py` 文件
    - _需求: 4.1_

  - [x] 10.2 定义统一的 BacktestResult 数据类

    - 创建 `src/quantlab/engines/backtest/interface.py`
    - 定义新的 BacktestResult dataclass（区别于 strategy_lab 的版本）
    - 包含 equity_curve, trades, positions, metrics, logs, output_path, run_meta
    - 实现 `save()` 方法保存结果到磁盘
    - _需求: 4.1, 4.4_

  - [x] 10.3 定义 BacktestEngine 接口

    - 在 `interface.py` 中定义 BacktestEngine 抽象基类
    - 定义 `run()` 抽象方法
    - 输入：strategy, start_date, end_date, initial_capital
    - 输出：统一的 BacktestResult 对象
    - _需求: 4.1_

  - [x] 10.4 测试 BacktestResult

    - 单元测试：save() 保存所有文件
    - 单元测试：文件格式正确（CSV, JSON）
    - _需求: R4-AC1, R4-AC4_

- [x] 11. hikyuu 回测引擎适配器（迁移/包装）





  **重要说明**：此任务迁移并包装 strategy_lab 现有回测能力到新目录，对齐统一接口。不重写撮合逻辑。

  - [x] 11.1 迁移并包装现有 hikyuu 集成


    - 从 `src/quantlab/strategy_lab/runner/base_runner.py` 提取现有 hikyuu 回测逻辑
    - 从 `src/quantlab/strategy_lab/runner/run_single.py` 等提取具体实现
    - 创建 `src/quantlab/engines/backtest/hikyuu_adapter.py`
    - 继承 BacktestEngine
    - 包装/复用现有 runner 实现，对齐新接口
    - 实现 `__init__()` 初始化 HikyuuProvider
    - _需求: 4.2_

  - [x] 11.2 实现 run() 方法（包装现有逻辑）


    - 实现 `run()` 方法调用现有回测逻辑
    - 注意：HikyuuProvider 的核心能力是 get_kdata()/get_indicator()
    - 优先使用 hikyuu 原生对象，避免 DataFrame 转换开销
    - _需求: 4.2_

  - [x] 11.3 迁移结果提取和转换逻辑


    - 从 `src/quantlab/strategy_lab/runner/base_runner.py` 迁移结果提取逻辑
    - 从 `src/quantlab/strategy_lab/strategies/timing_strategy.py` 参考 BacktestResult 结构
    - 迁移 `_extract_equity_curve()` 提取权益曲线
    - 迁移 `_extract_trades()` 提取交易记录
    - 迁移 `_extract_positions()` 提取持仓记录
    - 迁移 `_calculate_metrics()` 计算绩效指标
    - 转换为统一的 BacktestResult 格式
    - _需求: 4.2, 4.4_

  - [x] 11.4 实现运行元数据构建


    - 实现 `_build_run_meta()` 方法
    - 记录引擎类型、价格来源、hikyuu store 路径等
    - _需求: 4.2_

  - [x] 11.5 集成测试：hikyuu 回测端到端



    - 集成测试：运行简单策略并验证结果
    - 集成测试：BacktestResult 格式正确
    - 标记为 pytest.mark.integration，依赖外部 hikyuu store
    - _需求: 4.2_

---

## 阶段 6：qlib 适配器

- [x] 12. qlib 快速模式





  - [x] 12.1 创建 qlib 适配器目录结构


    - 创建 `src/quantlab/engines/backtest/qlib_adapter/` 目录
    - 创建 `__init__.py` 文件
    - _需求: 2.1_

  - [x] 12.2 实现 QlibPostgresProvider


    - 创建 `src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py`
    - 继承 qlib.data.BaseProvider
    - 实现 `__init__()` 初始化 PostgresRawProvider
    - 实现 `calendar()` 适配 qlib 日历接口
    - 实现 `features()` 适配 qlib 特征接口
    - _需求: 2.1_

  - [x] 12.3 测试 QlibPostgresProvider（集成测试）



    - 集成测试：qlib 可以使用此 Provider
    - 集成测试：数据格式正确
    - 标记为 pytest.mark.integration，依赖外部 alphadb 和 qlib
    - _需求: 2.1_

- [x] 13. qlib 冻结模式






  - [x] 13.1 实现 QlibStoreBuilder

    - 创建 `src/quantlab/engines/backtest/qlib_adapter/store_builder.py`
    - 实现 `__init__()` 初始化 PostgresRawProvider
    - 实现 `build()` 方法构建 qlib store
    - 输出路径统一为 `data/derived/qlib_store/`
    - run_meta.json 记录 qlib_store_meta_path 引用
    - _需求: R2-AC2, R2-AC3_

  - [x] 13.2 实现代码映射

    - 实现 `_build_code_mapping()` 方法
    - alphadb 代码（000001.SZ）→ qlib 代码（SZ000001）
    - _需求: 2.3_

  - [x] 13.3 实现数据物化

    - 实现 `_convert_to_qlib_format()` 转换数据格式
    - 实现 `_write_qlib_store()` 写入 data/derived/qlib_store/ 目录
    - 实现 `_write_calendar()` 固化交易日历
    - 实现 `_write_instruments()` 固化 Universe
    - _需求: R2-AC2, R2-AC3_

  - [x] 13.4 实现元数据生成

    - 生成 qlib_store_meta.json 到 data/derived/qlib_store/
    - 包含 alphadb 快照、代码映射、日历、instruments 等
    - run_meta.json 记录 qlib_store_meta_path 引用此文件
    - _需求: R2-AC3, R2-AC4_


  - [x] 13.5 测试 QlibStoreBuilder（集成测试）


    - 集成测试：构建 qlib store
    - 集成测试：qlib 可以加载生成的 store
    - 集成测试：元数据完整
    - 标记为 pytest.mark.integration，依赖外部 alphadb 和 qlib
    - _需求: 2.2, 2.3_

---

## 阶段 7：评估工具集

- [x] 14. 因子评估（迁移/包装）






**重要说明**：复用 strategy_lab/analysis/ 现有因子评估实现。

    - [x] 14.1 创建评估工具目录结构

    - 创建 `src/quantlab/eval/` 目录
    - 创建 `__init__.py` 文件
    - _需求: 5.1_

    - [x] 14.2 定义 FactorReport 数据类

    - 创建 `src/quantlab/eval/factor.py`
    - 定义 FactorReport dataclass
    - 包含 IC, IR, IC 衰减, 分层回测, 显著性检验
    - _需求: 5.1_

    - [x] 14.3 迁移 evaluate_factor 函数

    - 从 `src/quantlab/strategy_lab/analysis/feature_evaluator.py` 提取因子评估逻辑
    - 从 `src/quantlab/strategy_lab/analysis/ic_analyzer.py` 提取 IC 计算逻辑
    - 包装现有实现到 `evaluate_factor()` 主函数
    - 迁移 `_calculate_ic()` 计算 IC
    - 迁移 `_calculate_ic_decay()` IC 衰减分析
    - 迁移 `_layered_backtest()` 分层回测
    - 迁移 `_significance_test()` 显著性检验
    - _需求: 5.1, 5.2_

    - [x] 14.4 测试因子评估

    - 单元测试：IC 计算正确
    - 单元测试：分层回测正确
    - 属性测试：evaluate_factor 对任意因子返回有效报告
    - _需求: R5-AC1, R5-AC2_

- [x] 15. 策略评估（迁移/包装）





**重要说明**：复用 strategy_lab/analysis/ 现有策略评估实现。

    - [x] 15.1 定义 StrategyReport 数据类


    - 创建 `src/quantlab/eval/strategy.py`
    - 定义 StrategyReport dataclass
    - 包含收益、夏普、最大回撤、胜率、盈亏比、归因、风险调整指标
    - _需求: 5.2_

    - [x] 15.2 迁移 evaluate_strategy 函数

    - 从 `src/quantlab/strategy_lab/analysis/performance.py` 提取策略评估逻辑
    - 从 `src/quantlab/strategy_lab/analysis/attribution.py` 提取归因分析逻辑
    - 从 `src/quantlab/strategy_lab/analysis/economic_metrics.py` 提取经济指标逻辑
    - 包装现有实现到 `evaluate_strategy()` 主函数
    - 迁移 `_calculate_annual_return()` 年化收益
    - 迁移 `_calculate_sharpe()` 夏普比率
    - 迁移 `_calculate_max_drawdown()` 最大回撤
    - 迁移 `_calculate_win_rate()` 胜率
    - 迁移 `_calculate_profit_factor()` 盈亏比
    - 迁移 `_perform_attribution()` 归因分析
    - 迁移 `_calculate_risk_adjusted_metrics()` 风险调整指标
    - _需求: 5.2_

    - [x] 15.3 测试策略评估


    - 单元测试：各项指标计算正确
    - 单元测试：evaluate_strategy 返回完整报告
    - _需求: R5-AC2, R5-AC4_

- [x] 16. 稳健性检查（迁移/包装）





**重要说明**：复用 strategy_lab/validation/ 现有稳健性检查实现。


    - [x] 16.1 迁移 check_robustness 函数

    - 从 `src/quantlab/strategy_lab/validation/validators.py` 提取稳健性检查逻辑
    - 从 `src/quantlab/strategy_lab/validation/walk_forward.py` 提取 walk-forward 逻辑
    - 从 `src/quantlab/strategy_lab/validation/time_series_cv.py` 提取时间序列交叉验证逻辑
    - 创建 `src/quantlab/eval/robustness.py`
    - 包装现有实现到 `check_robustness()` 主函数
    - 支持参数扫描和敏感性分析
    - 支持稳定性分析
    - _需求: 5.3_

    - [x] 16.2 测试稳健性检查


    - 单元测试：参数扫描正确
    - 单元测试：敏感性分析正确
    - _需求: R5-AC3_

---

## 阶段 8：Portfolio 与 ML 模块占位

- [x] 17. Portfolio 模块（暂缓实现）





    - [x] 17.1 创建 portfolio 目录骨架


    - 创建 `src/quantlab/portfolio/` 目录
    - 创建 `__init__.py` 和 `README.md` 说明未来规划
    - 暂不实现具体功能（组合构建、约束、成本/滑点）
    - _需求: 设计文档_

- [x] 18. ML 工具箱（暂缓实现）





    - [x] 18.1 创建 ml 目录骨架


    - 创建 `src/quantlab/engines/ml/` 目录
    - 创建 `__init__.py` 和 `README.md` 说明未来规划
    - 暂不实现具体功能
    - _需求: 设计文档_

---

## 阶段 9：研究工作区

- [x] 19. 研究项目模板





    - [x] 19.1 创建研究工作区根目录


    - 创建 `research/` 目录
    - _需求: 6.1_

    - [x] 19.2 创建项目模板目录结构


    - 创建 `research/_template/` 目录
    - 创建 notebooks/, src/, configs/, outputs/ 子目录
    - _需求: 6.1, 6.3_

    - [x] 19.3 创建 README.md 模板


    - 创建 `research/_template/README.md`
    - 包含项目说明、论文信息、数据需求、运行方式、上收计划等章节
    - _需求: 6.1_

    - [x] 19.4 创建示例文件


    - 创建 `research/_template/notebooks/01_exploration.ipynb`
    - 创建 `research/_template/src/strategy.py`
    - 创建 `research/_template/configs/default.yaml`
    - 创建 `research/_template/requirements.txt`
    - _需求: 6.1_

- [x] 20. 研究工作区目录







    - [x] 20.1 创建研究工作区目录

    - 创建 `research/papers/` 目录
    - 创建 `research/ideas/` 目录
    - 创建 `research/playground/` 目录
    - _需求: 6.1, 6.2_

    - [x] 20.2 创建 README 说明


    - 创建 `research/README.md`
    - 说明各子目录用途和使用方式
    - _需求: 6.1_

---

## 阶段 10：迁移与文档

- [-] 21. 迁移现有代码



**重要说明**：迁移时复用现有代码，不重写。

- [x] 21.1 保留核心模块
    - ✅ `data/` 和 `data_infra/` 已存在且保持不变
    - ✅ 仅需调整访问 API
    - _需求: 9.1_


    - [x] 21.2 迁移现有实验






    - 整理 `archive/results/` 中的历史实验
    - 按项目分类移动到 `research/papers/` 或 `research/ideas/`
    - 保留原始结构
    - 使用 PowerShell 命令或手动操作（避免 Unix 命令）
    - _需求: 9.3_

    - [ ] 21.3 归档旧代码
    - 将不再使用的代码移动到 `archive/`
    - _需求: 9.4_


- [x] 22. 文档更新




    - [x] 22.1 更新 README.md


    - 反映新的目录结构
    - 更新使用方式和示例
    - 添加迁移说明
    - _需求: 9.5_

    - [x] 22.2 创建迁移指南


    - 创建 `docs/MIGRATION_GUIDE.md`
    - 提供从旧路径到新组织的映射表
    - 提供迁移步骤和示例（使用 PowerShell 命令）
    - _需求: 9.5_

    - [x] 22.3 更新示例代码


    - 更新所有示例使用新的导入路径和 API
    - _需求: 9.5_

---

## 检查点

- [ ] 23. 最终检查点 - 确保所有测试通过




    - 运行所有核心单元测试
    - 运行属性测试
    - 确保无回归
    - 询问用户是否有问题

---

## 实施说明

### 现有代码复用策略

基于当前代码分析，以下模块已存在可复用：

1. **项目根定位**：`src/quantlab/strategy_lab/core/project_root.py` 已实现
2. **配置管理**：`src/quantlab/strategy_lab/core/config_manager.py` 可提取核心功能
3. **数据基础设施**：`data_infra/` 完整可用，`data/` Feature Store 已就绪
4. **回测结果**：`src/quantlab/strategy_lab/strategies/timing_strategy.py` 中的 BacktestResult 可参考
5. **评估工具**：`src/quantlab/strategy_lab/analysis/` 和 `validation/` 可迁移

### 新架构重点

新架构的核心是创建轻量级、研究友好的接口层：
- 统一数据提供者接口（PostgresRawProvider, HikyuuProvider） 
- 统一回测引擎接口（hikyuu/qlib 适配器）
- 研究工作区结构（research/ 目录）
- 运行元数据管理（复现性）

### 迁移原则

1. **复用优先**：从现有 strategy_lab 提取和包装，不重写核心逻辑
2. **接口统一**：新接口层提供一致的 API，隐藏底层复杂性
3. **向后兼容**：保持现有 strategy_lab 可用，新架构作为补充
4. **渐进迁移**：可以逐步将研究项目迁移到新架构

### 可选增强

如果希望研究侧更省事，可以考虑添加一个小的 FeatureStore/Registry facade 任务，将 loader/builder/transformer 串起来提供统一入口。这不是必需项，可以在基础功能完成后根据实际使用体验决定是否添加。
