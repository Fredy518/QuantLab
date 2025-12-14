# Implementation Plan: Strategy Lab HKY 适度重构

## Phase 1: 基础设施建设

- [x] 1. 建立统一的配置管理系统





  - [x] 1.1 创建 `core/exceptions.py`，定义配置相关异常


    - 定义 ConfigValidationError、ConfigNotFoundError 等异常类
    - _Requirements: 2.2_
  
  - [x] 1.2 创建 `core/config_manager.py`，实现 ConfigManager 类


    - 实现 `load_config()` 支持 YAML 和 Python 配置
    - 实现 `validate_config()` 进行配置验证
    - 实现 `merge_configs()` 进行配置合并
    - 使用 1.1 中定义的异常类
    - _Requirements: 2.1, 2.2, 2.3_
  
  - [x] 1.3 为 ConfigManager 编写属性测试






    - **Property 2: Config Loading Consistency**
    - **Validates: Requirements 2.1, 2.2**
  
  - [x] 1.4 更新 `core/__init__.py`，导出 ConfigManager 和异常类


    - 仅导出公共接口，不使用通配符导入
    - _Requirements: 1.3_

- [x] 2. 建立统一的指标计算系统





  - [x] 2.1 创建 `validation/metrics_calculator.py`，实现 MetricsCalculator 类


    - 定义 RegressionMetrics 和 ClassificationMetrics 数据类
    - 实现 `compute_regression_metrics()` 方法
    - 实现 `compute_classification_metrics()` 方法
    - _Requirements: 4.1, 4.2, 4.3_
  
  - [x] 2.2 为 MetricsCalculator 编写属性测试



    - **Property 4: Metrics Calculation Consistency**
    - **Validates: Requirements 4.1, 4.2**
  
  - [x] 2.3 更新 `validation/__init__.py`，导出 MetricsCalculator


    - 仅导出公共接口，不使用通配符导入
    - _Requirements: 1.3_

- [x] 3. 建立统一的训练器基类和工厂





  - [x] 3.1 创建 `model/base_trainer.py`，实现 BaseTrainer 基类


    - 定义 TrainResult 数据类
    - 定义 BaseTrainer 抽象基类，包含 train()、predict()、time_series_cv() 等方法
    - _Requirements: 3.1, 3.2, 3.3_
  
  - [x] 3.2 创建 `model/trainer_factory.py`，实现 TrainerFactory 工厂类


    - 实现 `create_trainer()` 方法，支持 lightgbm、random_forest、decision_tree 等
    - _Requirements: 3.1, 3.4_
  
  - [x] 3.3 为 TrainerFactory 编写属性测试



    - **Property 3: Trainer Interface Uniformity**
    - **Validates: Requirements 3.1, 3.2**
  
  - [x] 3.4 更新 `model/__init__.py`，导出 BaseTrainer 和 TrainerFactory


    - 仅导出公共接口，不使用通配符导入
    - _Requirements: 1.3_

- [x] 4. 建立统一的运行器基类和工厂





  - [x] 4.1 创建 `runner/base_runner.py`，实现 BaseRunner 基类


    - 定义 RunStatus 枚举和 RunResult 数据类
    - 定义 BaseRunner 抽象基类，包含 run()、_load_config()、_save_results() 等方法
    - _Requirements: 6.1, 6.2_
  
  - [x] 4.2 创建 `runner/runner_factory.py`，实现 RunnerFactory 工厂类


    - 实现 `create_runner()` 方法，支持 single、batch、multi_index_timing、factor_combination 等
    - _Requirements: 6.1, 6.3_
  
  - [x] 4.3 为 RunnerFactory 编写属性测试



    - **Property 5: Runner Result Uniformity**
    - **Validates: Requirements 6.1, 6.2**
  
  - [x] 4.4 更新 `runner/__init__.py`，导出 BaseRunner 和 RunnerFactory


    - 仅导出公共接口，不使用通配符导入
    - _Requirements: 1.3_
  
  - [x] 4.5 创建 `runners/__init__.py` 作为向后兼容 facade


    - 从 runner/ 导入并重新导出，保证旧的 `from strategy_lab_hky.runners import` 仍可用
    - 在文档中标记为 deprecated，建议使用 `from strategy_lab_hky.runner import`
    - _Requirements: 1.2_

- [ ] 5. Checkpoint - 确保所有基础设施测试通过
  - 确保所有测试通过，询问用户是否有问题。

## Phase 2: 数据层重构

- [x] 6. 重构数据层（features → data）





  - [x] 6.1 创建 `data/` 目录，将 `features/` 中的文件迁移过来


    - 移动 feature_loader.py、feature_builder.py、feature_store.py、transforms.py
    - 移动 db_kdata_loader.py 和 data_adapter.py
    - _Requirements: 1.1, 1.2_
  
  - [x] 6.2 更新 `data/__init__.py`，仅导出公共接口


    - 导出 FeatureLoader、FeatureBuilder、FeatureStore、DataAdapter
    - 不使用通配符导入
    - _Requirements: 1.3_
  
  - [x] 6.3 更新所有导入路径，将 `from features import` 改为 `from strategy_lab_hky.data import`


    - 更新 multi_index_timing/ 中的导入
    - 更新 factor_combination/ 中的导入
    - 更新 runner/ 中的导入
    - 更新 tests/ 中的导入
    - 使用绝对导入路径（from strategy_lab_hky.data import），避免与顶层 data/ 目录混淆
    - _Requirements: 1.2_
  

  - [x] 6.4 创建 `features/__init__.py` 作为向后兼容 facade

    - 从 data/ 导入并重新导出，保证旧的 `from strategy_lab_hky.features import` 仍可用
    - 在文档中标记为 deprecated，建议使用 `from strategy_lab_hky.data import`
    - _Requirements: 1.2_
  

  - [x] 6.5 为数据层编写集成测试


    - 测试 FeatureLoader 和 FeatureBuilder 的集成
    - 测试数据对齐功能
    - _Requirements: 1.2_

- [ ] 7. Checkpoint - 确保所有数据层测试通过
  - 确保所有测试通过，询问用户是否有问题。

## Phase 3: 模型层重构

- [x] 8. 重构模型层（ml_models → model）





  - [x] 8.1 创建 `model/` 目录，将 `ml_models/` 中的文件迁移过来


    - 移动 base.py、lgbm.py、sklearn_tree.py、autogluon_tabular.py、model_manager.py
    - _Requirements: 1.1, 1.2_
  

  - [x] 8.2 更新 `model/__init__.py`，仅导出公共接口

    - 导出 BaseModel、LGBMModel、RFModel、DTModel、ModelManager、BaseTrainer、TrainerFactory
    - 不使用通配符导入
    - _Requirements: 1.3_
  
  - [x] 8.3 更新所有导入路径，将 `from ml_models import` 改为 `from strategy_lab_hky.model import`


    - 更新 multi_index_timing/ 中的导入
    - 更新 factor_combination/ 中的导入
    - 更新 runner/ 中的导入
    - 更新 tests/ 中的导入
    - 使用绝对导入路径（from strategy_lab_hky.model import）
    - _Requirements: 1.2_
  

  - [x] 8.4 创建 `ml_models/__init__.py` 作为向后兼容 facade

    - 从 model/ 导入并重新导出，保证旧的 `from strategy_lab_hky.ml_models import` 仍可用
    - 在文档中标记为 deprecated，建议使用 `from strategy_lab_hky.model import`
    - _Requirements: 1.2_
  

  - [x] 8.5 为模型层编写集成测试


    - 测试 TrainerFactory 创建不同类型的训练器
    - 测试训练器的统一接口
    - _Requirements: 3.1, 3.2_

- [ ] 9. Checkpoint - 确保所有模型层测试通过
  - 确保所有测试通过，询问用户是否有问题。

## Phase 4: 验证层重构

- [x] 10. 重构验证层





  - [x] 10.1 整理 `validation/` 目录，确保结构清晰


    - 确保包含 metrics_calculator.py、validators.py、walk_forward.py、significance.py、time_series_cv.py
    - _Requirements: 1.1_
  
  - [x] 10.2 更新 `validation/__init__.py`，仅导出公共接口


    - 导出 MetricsCalculator、TimeSeriesCV、SignificanceTest 等
    - 不使用通配符导入
    - _Requirements: 1.3_
  
  - [x] 10.3 为验证层编写集成测试



    - 测试 MetricsCalculator 的各种指标计算
    - 测试 TimeSeriesCV 的交叉验证
    - _Requirements: 4.1, 4.2_

- [ ] 11. Checkpoint - 确保所有验证层测试通过
  - 确保所有测试通过，询问用户是否有问题。

## Phase 5: 分析层重构

- [x] 12. 重构分析层（analyzers → analysis）





  - [x] 12.1 创建 `analysis/` 目录，将 `analyzers/` 中的文件迁移过来


    - 移动 performance.py、attribution.py、feature_evaluator.py
    - _Requirements: 1.1, 1.2_
  

  - [x] 12.2 创建 `analysis/economic_metrics.py`，实现经济指标计算

    - 实现年化收益、夏普比率、最大回撤等计算
    - _Requirements: 4.4_
  

  - [x] 12.3 创建 `analysis/ic_analyzer.py`，实现 IC/IR 分析

    - 实现横截面 IC 计算、IC 统计、滚动 IR 等
    - _Requirements: 4.4_
  

  - [x] 12.4 更新 `analysis/__init__.py`，仅导出公共接口

    - 导出 PerformanceAnalyzer、AttributionAnalyzer、FeatureEvaluator、EconomicMetrics、ICAnalyzer
    - 不使用通配符导入
    - _Requirements: 1.3_
  

  - [x] 12.5 更新所有导入路径，将 `from analyzers import` 改为 `from strategy_lab_hky.analysis import`

    - 更新 runner/ 中的导入
    - 更新 tests/ 中的导入
    - 使用绝对导入路径（from strategy_lab_hky.analysis import）
    - _Requirements: 1.2_
  

  - [x] 12.6 创建 `analyzers/__init__.py` 作为向后兼容 facade

    - 从 analysis/ 导入并重新导出，保证旧的 `from strategy_lab_hky.analyzers import` 仍可用
    - 在文档中标记为 deprecated，建议使用 `from strategy_lab_hky.analysis import`
    - _Requirements: 1.2_
  

  - [x] 12.7 为分析层编写集成测试


    - 测试 PerformanceAnalyzer 的性能分析
    - 测试 EconomicMetrics 的经济指标计算
    - _Requirements: 4.4_

- [ ] 13. Checkpoint - 确保所有分析层测试通过
  - 确保所有测试通过，询问用户是否有问题。

## Phase 6: 实验层重构

- [x] 14. 重构实验层





  - [x] 14.0 创建 `experiment/base_pipeline.py`，实现 BasePipeline 基类


    - 定义 BasePipeline 抽象基类，包含 run()、_load_data()、_train_model()、_evaluate()、_save_results() 等方法
    - 定义 PipelineResult 数据类
    - _Requirements: 5.2, 5.3_
  

  - [x] 14.1 创建 `experiment/` 目录，将 `multi_index_timing/` 和 `factor_combination/` 移入

    - 创建 `experiment/multi_index_timing/` 和 `experiment/factor_combination/`
    - _Requirements: 1.1, 5.1_
  

  - [x] 14.2 为 multi_index_timing 创建统一的 Pipeline 接口

    - 创建 `experiment/multi_index_timing/pipeline.py`
    - 实现 MultiIndexTimingPipeline 类，继承 BasePipeline（来自 14.0）
    - _Requirements: 5.2, 5.3_
  


  - [x] 14.3 为 factor_combination 创建统一的 Pipeline 接口
    - 创建 `experiment/factor_combination/pipeline.py`
    - 实现 FactorCombinationPipeline 类，继承 BasePipeline（来自 14.0）
    - _Requirements: 5.2, 5.3_

  
  - [x] 14.4 创建 `experiment/__init__.py`，导出 Pipeline 类和基类

    - 导出 BasePipeline、MultiIndexTimingPipeline、FactorCombinationPipeline
    - 仅导出公共接口，不使用通配符导入
    - _Requirements: 1.3, 5.4_
  

  - [x] 14.5 为实验层编写集成测试


    - 测试 MultiIndexTimingPipeline 的完整流程
    - 测试 FactorCombinationPipeline 的完整流程
    - _Requirements: 5.2, 5.3_

- [x] 15. Checkpoint - 确保所有实验层测试通过
  - 确保所有测试通过，询问用户是否有问题。
  - ✅ All 15 experiment layer tests pass

## Phase 7: 运行器层重构

- [x] 16. 重构运行器层

  - [x] 16.1 更新现有运行器，使其继承 BaseRunner
    - 更新 run_single.py，使 SingleRunner 继承 BaseRunner
    - 更新 run_batch.py，使 BatchRunner 继承 BaseRunner
    - 更新 run_robustness.py，使 RobustnessRunner 继承 BaseRunner
    - _Requirements: 6.1, 6.2_

  - [x] 16.2 更新 multi_index_timing 运行器，使其继承 BaseRunner
    - 更新 run_multi_index_timing.py，使 MultiIndexTimingRunner 继承 BaseRunner
    - _Requirements: 6.1, 6.2_

  - [x] 16.3 更新 factor_combination 运行器，使其继承 BaseRunner
    - 更新 run_factor_combination.py，使 FactorCombinationRunner 继承 BaseRunner
    - _Requirements: 6.1, 6.2_

  - [x] 16.4 创建 `runner/run_comparison.py`，实现对比运行器
    - 实现 ComparisonRunner，支持对比多个实验结果
    - _Requirements: 6.1, 6.2_

  - [x] 16.5 更新 `runner/__init__.py`，导出所有运行器
    - 导出 BaseRunner、RunnerFactory、SingleRunner、BatchRunner 等
    - _Requirements: 1.3_

  - [x] 16.6 为运行器层编写集成测试
    - 测试各种运行器的执行流程
    - 测试 RunnerFactory 的创建功能
    - _Requirements: 6.1, 6.2_

- [x] 17. Checkpoint - 确保所有运行器层测试通过
  - 确保所有测试通过，询问用户是否有问题。
  - ✅ All 28 runner layer tests pass

## Phase 8: 迁移到新公共接口

- [x] 18. 迁移现有模块到新的统一接口





  - [x] 18.1 迁移 multi_index_timing 使用新的 ConfigManager


    - 将 multi_index_timing/config.py 的配置加载改为使用 ConfigManager
    - 更新 multi_index_timing/model_trainer.py 使用 BaseTrainer 和 TrainerFactory
    - 更新 multi_index_timing/evaluator.py 使用 MetricsCalculator
    - _Requirements: 2.1, 3.1, 4.1_
  

  - [x] 18.2 迁移 factor_combination 使用新的 ConfigManager

    - 将 factor_combination/config_loader.py 的配置加载改为使用 ConfigManager
    - 更新 factor_combination/extended_trainer.py 使用 BaseTrainer 和 TrainerFactory
    - 更新 factor_combination/ic_evaluator.py 使用 MetricsCalculator
    - _Requirements: 2.1, 3.1, 4.1_
  

  - [x] 18.3 迁移现有 runners 使用新的 BaseRunner 和 RunnerFactory

    - 更新 run_single.py、run_batch.py、run_robustness.py 继承 BaseRunner
    - 确保返回统一的 RunResult 对象
    - _Requirements: 6.1, 6.2_
  

  - [x] 18.4 编写迁移验证测试


    - 测试新旧接口的兼容性
    - 测试迁移后的功能一致性
    - _Requirements: 1.2, 2.1, 3.1, 4.1, 6.1_

## Phase 9: 配置文件重组织

- [x] 19. 重组织配置文件





  - [x] 19.1 创建 `configs/multi_index_timing/` 目录


    - 移动 multi_index_timing 相关的配置文件
    - 创建 README.md 说明配置项
    - _Requirements: 2.4_
  
  - [x] 19.2 创建 `configs/factor_combination/` 目录


    - 移动 factor_combination 相关的配置文件
    - 创建 README.md 说明配置项
    - _Requirements: 2.4_
  
  - [x] 19.3 整理 `configs/` 目录


    - 保留全局配置文件（global.yaml）
    - 删除或归档过时的配置文件
    - _Requirements: 2.4_

## Phase 10: 测试重组织

- [x] 20. 重组织测试文件





  - [x] 20.1 创建 `tests/test_core/` 目录


    - 移动 core 层相关的测试
    - _Requirements: 7.1, 7.3_
  
  - [x] 20.2 创建 `tests/test_data/` 目录


    - 移动 data 层相关的测试
    - _Requirements: 7.1, 7.3_
  
  - [x] 20.3 创建 `tests/test_model/` 目录


    - 移动 model 层相关的测试
    - _Requirements: 7.1, 7.3_
  
  - [x] 20.4 创建 `tests/test_validation/` 目录


    - 移动 validation 层相关的测试
    - _Requirements: 7.1, 7.3_
  
  - [x] 20.5 创建 `tests/test_analysis/` 目录


    - 移动 analysis 层相关的测试
    - _Requirements: 7.1, 7.3_
  
  - [x] 20.6 创建 `tests/test_experiment/` 目录


    - 创建 `tests/test_experiment/test_multi_index_timing/` 子目录
    - 创建 `tests/test_experiment/test_factor_combination/` 子目录
    - 移动相关的测试
    - _Requirements: 7.1, 7.3, 7.4_
  
  - [x] 20.7 创建 `tests/test_runner/` 目录


    - 移动 runner 层相关的测试
    - _Requirements: 7.1, 7.3_
  
  - [x] 20.8 为新的测试组织编写 conftest.py



    - 定义共享的 fixtures
    - 定义共享的配置
    - _Requirements: 7.1_

- [ ] 21. Checkpoint - 确保所有测试能够正确执行
  - 确保所有测试通过，询问用户是否有问题。

## Phase 11: 文档编写

- [x] 22. 编写架构文档






  - [x] 22.1 创建 `docs/ARCHITECTURE.md`

    - 描述 7 层分层架构
    - 说明各层职责和依赖关系
    - _Requirements: 8.1_
  

  - [x] 22.2 创建 `docs/LAYERS.md`

    - 详细说明每一层的设计和接口
    - _Requirements: 8.1_
  


  - [x] 22.3 创建 `docs/API_REFERENCE.md`



    - 列出各层的公共 API
    - 提供使用示例
    - _Requirements: 8.1_

- [x] 23. 编写实验模块文档





  - [x] 23.1 创建 `docs/experiments/multi_index_timing.md`


    - 说明模块的设计、使用方式、扩展方法
    - _Requirements: 8.3_
  

  - [x] 23.2 创建 `docs/experiments/factor_combination.md`

    - 说明模块的设计、使用方式、扩展方法
    - _Requirements: 8.3_

- [x] 24. 编写示例代码





  - [x] 24.1 创建 `examples/data_layer/` 示例


    - 展示如何使用 FeatureLoader、FeatureBuilder 等
    - _Requirements: 8.2_
  

  - [x] 24.2 创建 `examples/model_layer/` 示例

    - 展示如何使用 TrainerFactory、BaseTrainer 等
    - _Requirements: 8.2_
  

  - [x] 24.3 创建 `examples/validation_layer/` 示例

    - 展示如何使用 MetricsCalculator、TimeSeriesCV 等
    - _Requirements: 8.2_
  

  - [x] 24.4 创建 `examples/analysis_layer/` 示例

    - 展示如何使用 PerformanceAnalyzer、EconomicMetrics 等
    - _Requirements: 8.2_
  


  - [x] 24.5 创建 `examples/experiment_layer/` 示例





    - 展示如何使用 MultiIndexTimingPipeline、FactorCombinationPipeline 等

    - _Requirements: 8.2_

  
  - [x] 24.6 创建 `examples/runner_layer/` 示例





    - 展示如何使用 RunnerFactory、BaseRunner 等
    - _Requirements: 8.2_

- [x] 25. 更新主 README.md






  - [x] 25.1 更新 `README.md`

    - 提供清晰的快速开始指南
    - 指向相应的文档和示例
    - _Requirements: 8.4_

- [x] 26. Checkpoint - 确保所有文档完整





  - 确保所有文档已编写，询问用户是否有问题。

## Phase 12: 主模块入口重设计


- [x] 27. 重设计主模块入口




  - [x] 27.1 更新 `strategy_lab_hky/__init__.py`


    - 仅导出各层的主要公共接口
    - 不使用通配符导入
    - 提供清晰的导入路径
    - _Requirements: 1.3_
  

  - [x] 27.2 编写主模块入口的单元测试


    - 测试导出的接口是否正确
    - _Requirements: 1.3_

- [ ] 28. Checkpoint - 确保主模块入口正确
  - 确保所有测试通过，询问用户是否有问题。

## Phase 13: 最终验证和清理

- [x] 29. 最终验证





  - [x] 29.1 运行完整的测试套件


    - 确保所有测试通过
    - _Requirements: 1.1, 1.2, 1.3_
  
  - [x] 29.2 验证依赖关系


    - 确保没有循环依赖
    - 确保没有跨层依赖
    - _Requirements: 1.2_
  
  - [x] 29.3 验证导入路径


    - 确保所有导入都使用新的路径
    - _Requirements: 1.2_
  
  - [x] 29.4 验证 CLI 调用路径


    - 验证新的调用方式能正常工作：`python -m strategy_lab_hky.runner.run_single`
    - 验证旧的调用方式仍能工作（通过 facade）：`python -m strategy_lab_hky.runners.run_single`
    - 在文档中推荐使用新的调用形式
    - _Requirements: 6.2_

- [x] 30. 清理和优化






  - [x] 30.1 清理过时的目录和文件

    - 对于 `features/`、`ml_models/`、`analyzers/`、`runners/` 目录：
      - 仅保留 `__init__.py` 文件（作为向后兼容 facade）
      - 删除或归档其他所有历史实现文件
      - 确保 facade 中的导入指向新位置（如 `from strategy_lab_hky.data import *`）
    - 删除或归档 `multi_index_timing/` 和 `factor_combination/` 目录（已迁移到 `experiment/`）
    - _Requirements: 1.1_
  

  - [x] 30.2 更新 .gitignore

    - 确保不提交过时的实现文件
    - 保留 facade `__init__.py` 文件的提交
    - _Requirements: 1.1_

- [x] 31. Final Checkpoint - 确保所有测试通过





  - 确保所有测试通过，询问用户是否有问题。

