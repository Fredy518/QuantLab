# -*- coding: utf-8 -*-
"""
Tests for the main module entry point (strategy_lab_hky/__init__.py).

These tests verify that:
1. All expected public interfaces are exported
2. No wildcard imports are used
3. The __all__ list matches the actual exports
4. Each layer's main interfaces are accessible

Requirements: 1.3 (explicit exports, no wildcard imports)
"""

import pytest


class TestMainModuleExports:
    """Test that the main module exports the correct interfaces."""

    def test_version_exported(self):
        """Test that __version__ is exported."""
        import strategy_lab_hky
        
        assert hasattr(strategy_lab_hky, "__version__")
        assert isinstance(strategy_lab_hky.__version__, str)
        assert strategy_lab_hky.__version__ == "2.0.0"

    def test_all_list_defined(self):
        """Test that __all__ is defined and is a list."""
        import strategy_lab_hky
        
        assert hasattr(strategy_lab_hky, "__all__")
        assert isinstance(strategy_lab_hky.__all__, list)
        assert len(strategy_lab_hky.__all__) > 0

    def test_all_exports_are_accessible(self):
        """Test that all items in __all__ are actually accessible."""
        import strategy_lab_hky
        
        for name in strategy_lab_hky.__all__:
            assert hasattr(strategy_lab_hky, name), f"'{name}' in __all__ but not accessible"


class TestCoreLayerExports:
    """Test Layer 1: Core Layer exports."""

    def test_config_manager_exported(self):
        """Test that ConfigManager is exported."""
        from strategy_lab_hky import ConfigManager
        
        assert ConfigManager is not None
        assert hasattr(ConfigManager, "load_config")

    def test_config_exceptions_exported(self):
        """Test that config exceptions are exported."""
        from strategy_lab_hky import (
            ConfigError,
            ConfigNotFoundError,
            ConfigValidationError,
        )
        
        assert issubclass(ConfigNotFoundError, ConfigError)
        assert issubclass(ConfigValidationError, ConfigError)

    def test_logging_utilities_exported(self):
        """Test that logging utilities are exported."""
        from strategy_lab_hky import get_logger, setup_logging
        
        assert callable(get_logger)
        assert callable(setup_logging)

    def test_experiment_tracker_exported(self):
        """Test that experiment tracker is exported."""
        from strategy_lab_hky import ExperimentTracker, get_tracker
        
        assert ExperimentTracker is not None
        assert callable(get_tracker)

    def test_strategy_factory_exported(self):
        """Test that strategy factory is exported."""
        from strategy_lab_hky import StrategyFactory, StrategyConfig
        
        assert StrategyFactory is not None
        assert StrategyConfig is not None


class TestDataLayerExports:
    """Test Layer 2: Data Layer exports."""

    def test_feature_builder_exported(self):
        """Test that FeatureBuilder is exported."""
        from strategy_lab_hky import FeatureBuilder, LabelConfig
        
        assert FeatureBuilder is not None
        assert LabelConfig is not None

    def test_feature_transformer_exported(self):
        """Test that FeatureTransformer is exported."""
        from strategy_lab_hky import FeatureTransformer
        
        assert FeatureTransformer is not None

    def test_data_aligner_exported(self):
        """Test that DataAligner is exported."""
        from strategy_lab_hky import DataAligner, IndicatorLoader
        
        assert DataAligner is not None
        assert IndicatorLoader is not None

    def test_db_kdata_loader_exported(self):
        """Test that DbKDataLoader is exported."""
        from strategy_lab_hky import DbKDataLoader
        
        assert DbKDataLoader is not None


class TestModelLayerExports:
    """Test Layer 3: Model Layer exports."""

    def test_base_classes_exported(self):
        """Test that base classes are exported."""
        from strategy_lab_hky import BaseMLModel, BaseTrainer, TrainResult
        
        assert BaseMLModel is not None
        assert BaseTrainer is not None
        assert TrainResult is not None

    def test_trainer_factory_exported(self):
        """Test that TrainerFactory is exported."""
        from strategy_lab_hky import TrainerFactory
        
        assert TrainerFactory is not None
        assert hasattr(TrainerFactory, "create_trainer")

    def test_model_manager_exported(self):
        """Test that ModelManager is exported."""
        from strategy_lab_hky import ModelManager
        
        assert ModelManager is not None


class TestValidationLayerExports:
    """Test Layer 4: Validation Layer exports."""

    def test_metrics_calculator_exported(self):
        """Test that MetricsCalculator is exported."""
        from strategy_lab_hky import (
            MetricsCalculator,
            RegressionMetrics,
            ClassificationMetrics,
        )
        
        assert MetricsCalculator is not None
        assert RegressionMetrics is not None
        assert ClassificationMetrics is not None

    def test_time_series_cv_exported(self):
        """Test that TimeSeriesCV is exported."""
        from strategy_lab_hky import TimeSeriesCV, create_cv
        
        assert TimeSeriesCV is not None
        assert callable(create_cv)

    def test_validators_exported(self):
        """Test that validators are exported."""
        from strategy_lab_hky import create_validator
        
        assert callable(create_validator)

    def test_significance_test_exported(self):
        """Test that SignificanceTest is exported."""
        from strategy_lab_hky import SignificanceTest
        
        assert SignificanceTest is not None


class TestAnalysisLayerExports:
    """Test Layer 5: Analysis Layer exports."""

    def test_performance_metrics_exported(self):
        """Test that performance metrics are exported."""
        from strategy_lab_hky import PerformanceMetrics, calculate_metrics
        
        assert PerformanceMetrics is not None
        assert callable(calculate_metrics)

    def test_economic_metrics_exported(self):
        """Test that economic metrics are exported."""
        from strategy_lab_hky import EconomicMetrics, EconomicMetricsCalculator
        
        assert EconomicMetrics is not None
        assert EconomicMetricsCalculator is not None

    def test_ic_analysis_exported(self):
        """Test that IC analysis is exported."""
        from strategy_lab_hky import ICStats, CrossSectionalICAnalyzer
        
        assert ICStats is not None
        assert CrossSectionalICAnalyzer is not None

    def test_feature_evaluation_exported(self):
        """Test that feature evaluation is exported."""
        from strategy_lab_hky import FeatureSelector, FeatureReducer
        
        assert FeatureSelector is not None
        assert FeatureReducer is not None


class TestExperimentLayerExports:
    """Test Layer 6: Experiment Layer exports."""

    def test_base_pipeline_exported(self):
        """Test that BasePipeline is exported."""
        from strategy_lab_hky import BasePipeline, PipelineResult
        
        assert BasePipeline is not None
        assert PipelineResult is not None

    def test_multi_index_timing_pipeline_exported(self):
        """Test that MultiIndexTimingPipeline is exported."""
        from strategy_lab_hky import MultiIndexTimingPipeline
        
        assert MultiIndexTimingPipeline is not None

    def test_factor_combination_pipeline_exported(self):
        """Test that FactorCombinationPipeline is exported."""
        from strategy_lab_hky import FactorCombinationPipeline
        
        assert FactorCombinationPipeline is not None


class TestRunnerLayerExports:
    """Test Layer 7: Runner Layer exports."""

    def test_base_runner_exported(self):
        """Test that BaseRunner is exported."""
        from strategy_lab_hky import BaseRunner, RunResult, RunStatus
        
        assert BaseRunner is not None
        assert RunResult is not None
        assert RunStatus is not None

    def test_runner_factory_exported(self):
        """Test that RunnerFactory is exported."""
        from strategy_lab_hky import RunnerFactory
        
        assert RunnerFactory is not None
        assert hasattr(RunnerFactory, "create_runner")

    def test_concrete_runners_exported(self):
        """Test that concrete runners are exported."""
        from strategy_lab_hky import (
            SingleRunner,
            BatchRunner,
            RobustnessRunner,
            MultiIndexTimingRunner,
            FactorCombinationRunner,
            ComparisonRunner,
        )
        
        assert SingleRunner is not None
        assert BatchRunner is not None
        assert RobustnessRunner is not None
        assert MultiIndexTimingRunner is not None
        assert FactorCombinationRunner is not None
        assert ComparisonRunner is not None


class TestNoWildcardImports:
    """Test that no wildcard imports are used in the main module."""

    def test_no_wildcard_in_source(self):
        """Test that the main module doesn't use wildcard imports."""
        import inspect
        import strategy_lab_hky
        
        # Get the source file path
        source_file = inspect.getfile(strategy_lab_hky)
        
        # Read the source
        with open(source_file, "r", encoding="utf-8") as f:
            source = f.read()
        
        # Check for wildcard imports
        import re
        wildcard_pattern = r"from\s+\.\w+\s+import\s+\*"
        matches = re.findall(wildcard_pattern, source)
        
        assert len(matches) == 0, f"Found wildcard imports: {matches}"


class TestLayerImportPaths:
    """Test that layer-specific import paths work correctly."""

    def test_core_layer_import_path(self):
        """Test that core layer can be imported directly."""
        from strategy_lab_hky.core import ConfigManager, get_logger
        
        assert ConfigManager is not None
        assert callable(get_logger)

    def test_data_layer_import_path(self):
        """Test that data layer can be imported directly."""
        from strategy_lab_hky.data import FeatureBuilder, DataAligner
        
        assert FeatureBuilder is not None
        assert DataAligner is not None

    def test_model_layer_import_path(self):
        """Test that model layer can be imported directly."""
        from strategy_lab_hky.model import TrainerFactory, BaseTrainer
        
        assert TrainerFactory is not None
        assert BaseTrainer is not None

    def test_validation_layer_import_path(self):
        """Test that validation layer can be imported directly."""
        from strategy_lab_hky.validation import MetricsCalculator, TimeSeriesCV
        
        assert MetricsCalculator is not None
        assert TimeSeriesCV is not None

    def test_analysis_layer_import_path(self):
        """Test that analysis layer can be imported directly."""
        from strategy_lab_hky.analysis import EconomicMetricsCalculator
        
        assert EconomicMetricsCalculator is not None

    def test_experiment_layer_import_path(self):
        """Test that experiment layer can be imported directly."""
        from strategy_lab_hky.experiment import BasePipeline
        
        assert BasePipeline is not None

    def test_runner_layer_import_path(self):
        """Test that runner layer can be imported directly."""
        from strategy_lab_hky.runner import RunnerFactory, BaseRunner
        
        assert RunnerFactory is not None
        assert BaseRunner is not None
