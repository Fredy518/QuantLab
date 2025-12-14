# -*- coding: utf-8 -*-
"""
Configuration Loading and Validation

负责加载和验证 multi_index_timing.yaml 配置文件。

已迁移到使用统一的 ConfigManager 接口。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import yaml

# Import unified ConfigManager and exceptions from core
from quantlab.strategy_lab.core.config_manager import ConfigManager
from quantlab.strategy_lab.core.exceptions import (
    ConfigValidationError as CoreConfigValidationError,
    ConfigNotFoundError,
)

logger = logging.getLogger(__name__)


# Keep backward compatibility alias
ConfigValidationError = CoreConfigValidationError


class ConfigLoader:
    """配置加载器 - 加载和验证配置文件
    
    负责：
    1. 从 YAML 文件加载配置
    2. 验证配置值的有效性
    3. 提供默认值
    
    Attributes
    ----------
    VALID_WINDOWS : set
        有效的预测窗口集合
    VALID_CV_STRATEGIES : set
        有效的交叉验证策略
    VALID_TASKS : set
        有效的任务类型
    VALID_MODES : set
        有效的运行模式
    """
    
    VALID_WINDOWS: Set[int] = {1, 5, 10}
    VALID_CV_STRATEGIES: Set[str] = {'expanding', 'rolling'}
    VALID_TASKS: Set[str] = {'regression', 'classification'}
    VALID_MODES: Set[str] = {'backtest', 'live'}
    
    # 默认配置
    DEFAULT_CONFIG: Dict[str, Any] = {
        'prediction': {
            'windows': [1, 5, 10],
            'default_window': 5,
        },
        'labels': {
            'quantile_lookback': 756,
            'quantile_thresholds': [0.2, 0.4, 0.6, 0.8],
        },
        'model': {
            'type': 'lightgbm',
            'task': 'regression',
            'hyperparams': {
                'num_leaves': 31,
                'learning_rate': 0.05,
                'n_estimators': 500,
                'min_child_samples': 20,
                'subsample': 0.8,
                'colsample_bytree': 0.8,
                'reg_alpha': 0.1,
                'reg_lambda': 0.1,
                'verbose': -1,
            },
        },
        'cv': {
            'strategy': 'expanding',
            'n_splits': 5,
            'min_train_size': 504,
        },
        'evaluation': {
            'timing_threshold': 0.55,
            'benchmark': 'buy_and_hold',
            'transaction_cost': 0.0,
        },
        'features': {
            'exclude_datasets': [],
            'exclude_columns': [],
            'missing_col_threshold': 0.3,
            'missing_row_threshold': 0.5,
        },
        'random_seed': 2025,
        'mode': 'backtest',
    }
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Parameters
        ----------
        config_path : str, optional
            配置文件路径，如果为 None 则使用默认路径
        """
        if config_path is None:
            # 默认路径 - 使用新的模块化配置目录
            config_path = Path(__file__).parent.parent.parent / 'configs' / 'multi_index_timing' / 'config.yaml'
        
        self.config_path = Path(config_path)
        self._config: Optional[Dict[str, Any]] = None
    
    def load(self) -> Dict[str, Any]:
        """加载配置文件
        
        使用统一的 ConfigManager 进行配置加载和合并。
        
        Returns
        -------
        dict
            配置字典
        
        Raises
        ------
        FileNotFoundError
            如果配置文件不存在
        ConfigValidationError
            如果配置值无效
        """
        if not self.config_path.exists():
            logger.warning(f"Config file not found: {self.config_path}, using defaults")
            self._config = self.DEFAULT_CONFIG.copy()
            return self._config
        
        # Use unified ConfigManager for loading
        try:
            loaded_config = ConfigManager.load_config(self.config_path)
        except ConfigNotFoundError:
            logger.warning(f"Config file not found: {self.config_path}, using defaults")
            self._config = self.DEFAULT_CONFIG.copy()
            return self._config
        
        # Use ConfigManager.merge_configs for merging with defaults
        self._config = ConfigManager.merge_configs(
            self.DEFAULT_CONFIG.copy(),
            loaded_config,
            deep=True
        )
        
        # 验证配置
        self.validate(self._config)
        
        logger.info(f"Loaded config from {self.config_path}")
        
        return self._config
    
    def validate(self, config: Dict[str, Any]) -> None:
        """验证配置值
        
        Parameters
        ----------
        config : dict
            配置字典
        
        Raises
        ------
        ConfigValidationError
            如果配置值无效
        """
        errors = []
        
        # 验证预测窗口
        if 'prediction' in config:
            windows = config['prediction'].get('windows', [])
            for w in windows:
                if w not in self.VALID_WINDOWS:
                    errors.append(
                        f"Invalid prediction window: {w}. "
                        f"Must be one of {self.VALID_WINDOWS}"
                    )
            
            default_window = config['prediction'].get('default_window')
            if default_window is not None and default_window not in self.VALID_WINDOWS:
                errors.append(
                    f"Invalid default_window: {default_window}. "
                    f"Must be one of {self.VALID_WINDOWS}"
                )
        
        # 验证标签配置
        if 'labels' in config:
            lookback = config['labels'].get('quantile_lookback', 756)
            if not isinstance(lookback, int) or lookback <= 0:
                errors.append(
                    f"Invalid quantile_lookback: {lookback}. "
                    "Must be a positive integer"
                )
            
            thresholds = config['labels'].get('quantile_thresholds', [])
            if not all(0 < t < 1 for t in thresholds):
                errors.append(
                    f"Invalid quantile_thresholds: {thresholds}. "
                    "All values must be between 0 and 1"
                )
        
        # 验证模型配置
        if 'model' in config:
            task = config['model'].get('task')
            if task is not None and task not in self.VALID_TASKS:
                errors.append(
                    f"Invalid task: {task}. "
                    f"Must be one of {self.VALID_TASKS}"
                )
        
        # 验证交叉验证配置
        if 'cv' in config:
            strategy = config['cv'].get('strategy')
            if strategy is not None and strategy not in self.VALID_CV_STRATEGIES:
                errors.append(
                    f"Invalid cv strategy: {strategy}. "
                    f"Must be one of {self.VALID_CV_STRATEGIES}"
                )
            
            n_splits = config['cv'].get('n_splits', 5)
            if not isinstance(n_splits, int) or n_splits <= 0:
                errors.append(
                    f"Invalid n_splits: {n_splits}. "
                    "Must be a positive integer"
                )
            
            min_train_size = config['cv'].get('min_train_size', 504)
            if not isinstance(min_train_size, int) or min_train_size <= 0:
                errors.append(
                    f"Invalid min_train_size: {min_train_size}. "
                    "Must be a positive integer"
                )
        
        # 验证评估配置
        if 'evaluation' in config:
            threshold = config['evaluation'].get('timing_threshold', 0.55)
            if not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
                errors.append(
                    f"Invalid timing_threshold: {threshold}. "
                    "Must be between 0 and 1"
                )
        
        # 验证特征配置
        if 'features' in config:
            col_threshold = config['features'].get('missing_col_threshold', 0.3)
            if not isinstance(col_threshold, (int, float)) or not 0 <= col_threshold <= 1:
                errors.append(
                    f"Invalid missing_col_threshold: {col_threshold}. "
                    "Must be between 0 and 1"
                )
            
            row_threshold = config['features'].get('missing_row_threshold', 0.5)
            if not isinstance(row_threshold, (int, float)) or not 0 <= row_threshold <= 1:
                errors.append(
                    f"Invalid missing_row_threshold: {row_threshold}. "
                    "Must be between 0 and 1"
                )
        
        # 验证运行模式
        mode = config.get('mode')
        if mode is not None and mode not in self.VALID_MODES:
            errors.append(
                f"Invalid mode: {mode}. "
                f"Must be one of {self.VALID_MODES}"
            )
        
        # 如果有错误，抛出异常
        if errors:
            raise ConfigValidationError(errors=errors)
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值
        
        Parameters
        ----------
        key : str
            配置键，支持点分隔的嵌套键（如 'model.hyperparams.num_leaves'）
        default : any
            默认值
        
        Returns
        -------
        any
            配置值
        """
        if self._config is None:
            self.load()
        
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def _merge_with_defaults(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """将配置与默认值合并
        
        使用统一的 ConfigManager.merge_configs 进行合并。
        """
        return ConfigManager.merge_configs(self.DEFAULT_CONFIG.copy(), config, deep=True)
    
    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """深度合并两个字典
        
        Deprecated: 使用 ConfigManager.merge_configs 代替。
        保留此方法以保持向后兼容性。
        """
        return ConfigManager.merge_configs(base, override, deep=True)


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """便捷函数：加载配置
    
    Parameters
    ----------
    config_path : str, optional
        配置文件路径
    
    Returns
    -------
    dict
        配置字典
    """
    loader = ConfigLoader(config_path)
    return loader.load()
