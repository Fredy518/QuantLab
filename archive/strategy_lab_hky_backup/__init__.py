# -*- coding: utf-8 -*-
"""
Hikyuu 策略测试平台 (Strategy Lab HKY)

基于 hikyuu 框架的策略测试平台，采用 7 层分层架构：

Layer 1: Core Layer (核心层)
    配置管理、日志、实验追踪等基础设施
    
Layer 2: Data Layer (数据层)
    特征加载、特征构建、数据对齐
    
Layer 3: Model Layer (模型层)
    ML 模型、模型训练、模型管理
    
Layer 4: Validation Layer (验证层)
    指标计算、统计检验、交叉验证
    
Layer 5: Analysis Layer (分析层)
    性能分析、归因分析、特征评估
    
Layer 6: Experiment Layer (实验层)
    专项实验（多指数择时、因子组合）
    
Layer 7: Runner Layer (运行器层)
    编排各层组件，提供命令行和编程接口

Usage
-----
推荐使用分层导入方式：

    # Core layer
    from strategy_lab_hky.core import ConfigManager, get_logger
    
    # Data layer
    from strategy_lab_hky.data import FeatureBuilder, DataAligner
    
    # Model layer
    from strategy_lab_hky.model import TrainerFactory, BaseTrainer
    
    # Validation layer
    from strategy_lab_hky.validation import MetricsCalculator, TimeSeriesCV
    
    # Analysis layer
    from strategy_lab_hky.analysis import EconomicMetricsCalculator, ICAnalyzer
    
    # Experiment layer
    from strategy_lab_hky.experiment import MultiIndexTimingPipeline
    
    # Runner layer
    from strategy_lab_hky.runner import RunnerFactory, BaseRunner

也可以从主模块导入常用接口：

    from strategy_lab_hky import (
        ConfigManager,
        TrainerFactory,
        MetricsCalculator,
        RunnerFactory,
    )

Requirements: 1.3 (explicit exports, no wildcard imports)
"""

__version__ = "2.0.0"

# =============================================================================
# Layer 1: Core Layer - Configuration, Logging, Experiment Tracking
# =============================================================================
from strategy_lab_hky.core import (
    # Configuration management
    ConfigManager,
    ConfigError,
    ConfigNotFoundError,
    ConfigValidationError,
    # Logging
    get_logger,
    setup_logging,
    # Experiment tracking
    ExperimentTracker,
    get_tracker,
    # Strategy factory
    StrategyFactory,
    StrategyConfig,
)

# =============================================================================
# Layer 2: Data Layer - Feature Loading, Building, Transformation
# =============================================================================
from strategy_lab_hky.data import (
    # Feature building
    FeatureBuilder,
    LabelConfig,
    # Feature transformation
    FeatureTransformer,
    # Data loading and alignment
    DataAligner,
    IndicatorLoader,
    # K-line data loading
    DbKDataLoader,
)

# =============================================================================
# Layer 3: Model Layer - ML Models, Training, Management
# =============================================================================
from strategy_lab_hky.model import (
    # Base classes
    BaseMLModel,
    BaseTrainer,
    TrainResult,
    # Factory
    TrainerFactory,
    # Model management
    ModelManager,
)

# =============================================================================
# Layer 4: Validation Layer - Metrics, Cross-Validation, Significance Tests
# =============================================================================
from strategy_lab_hky.validation import (
    # Metrics calculator
    MetricsCalculator,
    RegressionMetrics,
    ClassificationMetrics,
    # Time series cross-validation
    TimeSeriesCV,
    create_cv,
    # Validators
    create_validator,
    # Significance tests
    SignificanceTest,
)

# =============================================================================
# Layer 5: Analysis Layer - Performance, Attribution, Feature Evaluation
# =============================================================================
from strategy_lab_hky.analysis import (
    # Performance analysis
    PerformanceMetrics,
    calculate_metrics,
    # Economic metrics
    EconomicMetrics,
    EconomicMetricsCalculator,
    # IC/IR analysis
    ICStats,
    CrossSectionalICAnalyzer,
    # Feature evaluation
    FeatureSelector,
    FeatureReducer,
)

# =============================================================================
# Layer 6: Experiment Layer - Specialized Experiments
# =============================================================================
from strategy_lab_hky.experiment import (
    # Base classes
    BasePipeline,
    PipelineResult,
    # Pipelines
    MultiIndexTimingPipeline,
    FactorCombinationPipeline,
)

# =============================================================================
# Layer 7: Runner Layer - Orchestration and CLI
# =============================================================================
from strategy_lab_hky.runner import (
    # Base classes
    BaseRunner,
    RunResult,
    RunStatus,
    # Factory
    RunnerFactory,
    # Concrete runners
    SingleRunner,
    BatchRunner,
    RobustnessRunner,
    MultiIndexTimingRunner,
    FactorCombinationRunner,
    ComparisonRunner,
)

# =============================================================================
# Optional: Dashboard (avoid forcing streamlit dependency)
# =============================================================================
try:
    from strategy_lab_hky.dashboard import run_dashboard
except ImportError:
    run_dashboard = None

# =============================================================================
# Explicit Public API
# =============================================================================
__all__ = [
    # Version
    "__version__",
    
    # Layer 1: Core
    "ConfigManager",
    "ConfigError",
    "ConfigNotFoundError",
    "ConfigValidationError",
    "get_logger",
    "setup_logging",
    "ExperimentTracker",
    "get_tracker",
    "StrategyFactory",
    "StrategyConfig",
    
    # Layer 2: Data
    "FeatureBuilder",
    "LabelConfig",
    "FeatureTransformer",
    "DataAligner",
    "IndicatorLoader",
    "DbKDataLoader",
    
    # Layer 3: Model
    "BaseMLModel",
    "BaseTrainer",
    "TrainResult",
    "TrainerFactory",
    "ModelManager",
    
    # Layer 4: Validation
    "MetricsCalculator",
    "RegressionMetrics",
    "ClassificationMetrics",
    "TimeSeriesCV",
    "create_cv",
    "create_validator",
    "SignificanceTest",
    
    # Layer 5: Analysis
    "PerformanceMetrics",
    "calculate_metrics",
    "EconomicMetrics",
    "EconomicMetricsCalculator",
    "ICStats",
    "CrossSectionalICAnalyzer",
    "FeatureSelector",
    "FeatureReducer",
    
    # Layer 6: Experiment
    "BasePipeline",
    "PipelineResult",
    "MultiIndexTimingPipeline",
    "FactorCombinationPipeline",
    
    # Layer 7: Runner
    "BaseRunner",
    "RunResult",
    "RunStatus",
    "RunnerFactory",
    "SingleRunner",
    "BatchRunner",
    "RobustnessRunner",
    "MultiIndexTimingRunner",
    "FactorCombinationRunner",
    "ComparisonRunner",
    
    # Optional
    "run_dashboard",
]
