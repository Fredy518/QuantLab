# -*- coding: utf-8 -*-
"""
Configuration Loader for Factor Combination Lab

负责加载和验证 YAML 配置文件。

已迁移到使用统一的 ConfigManager 接口。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Literal

import yaml

# Import unified ConfigManager and exceptions from core
from quantlab.strategy_lab.core.config_manager import ConfigManager
from quantlab.strategy_lab.core.exceptions import (
    ConfigValidationError,
    ConfigNotFoundError,
)

logger = logging.getLogger(__name__)


@dataclass
class CombinationConfig:
    """单个因子组合配置"""
    name: str
    factors: List[str]
    model_type: Literal['lightgbm', 'random_forest', 'decision_tree'] = 'lightgbm'
    hyperparams: Dict = field(default_factory=dict)
    # 可选元数据（从 YAML 的 metadata 字段展开）
    factor_direction: Optional[Literal['momentum', 'contrarian']] = None
    normalize: bool = False
    winsorize: bool = False


@dataclass
class ExperimentConfig:
    """完整实验配置"""
    combinations: List[CombinationConfig]
    prediction_window: int = 5
    cv_n_splits: int = 5
    cv_strategy: str = 'expanding'
    ic_rolling_window: int = 20
    layered_n_groups: int = 5
    random_seed: int = 2025


class ConfigLoader:
    """YAML 配置加载器"""
    
    def __init__(self, config_path: str):
        """
        Parameters
        ----------
        config_path : str
            YAML 配置文件路径
        """
        self.config_path = Path(config_path)
    
    def load(self) -> ExperimentConfig:
        """加载并解析配置文件
        
        使用统一的 ConfigManager 进行配置加载。
        
        Returns
        -------
        ExperimentConfig
            解析后的实验配置
        
        Raises
        ------
        FileNotFoundError
            配置文件不存在
        ValueError
            配置格式错误或包含不支持的 model_type
        """
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        # Use unified ConfigManager for loading
        try:
            config_dict = ConfigManager.load_config(self.config_path)
        except ConfigNotFoundError:
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        if config_dict is None or config_dict == {}:
            raise ValueError("Config file is empty")
        
        # 解析实验配置
        experiment_cfg = config_dict.get('experiment', {})
        ic_cfg = config_dict.get('ic_evaluation', {})
        layered_cfg = config_dict.get('layered_backtest', {})
        
        # 解析因子组合
        combinations_list = config_dict.get('combinations', [])
        combinations = []
        
        # 支持的模型类型（与 ExtendedModelTrainer.SUPPORTED_MODELS 对齐）
        SUPPORTED_MODEL_TYPES = {'lightgbm', 'random_forest', 'decision_tree'}
        
        for combo_dict in combinations_list:
            # 验证 model_type
            model_type = combo_dict.get('model_type', 'lightgbm')
            if model_type not in SUPPORTED_MODEL_TYPES:
                raise ValueError(
                    f"Combination '{combo_dict.get('name', 'unknown')}': "
                    f"unsupported model_type '{model_type}'. "
                    f"Supported: {SUPPORTED_MODEL_TYPES}"
                )
            
            # 展开 metadata 字段
            metadata = combo_dict.get('metadata', {})
            
            combo = CombinationConfig(
                name=combo_dict['name'],
                factors=combo_dict['factors'],
                model_type=model_type,
                hyperparams=combo_dict.get('hyperparams', {}),
                factor_direction=metadata.get('factor_direction'),
                normalize=metadata.get('normalize', False),
                winsorize=metadata.get('winsorize', False),
            )
            combinations.append(combo)
        
        # 构建 ExperimentConfig
        exp_config = ExperimentConfig(
            combinations=combinations,
            prediction_window=experiment_cfg.get('prediction_window', 5),
            cv_n_splits=experiment_cfg.get('cv_n_splits', 5),
            cv_strategy=experiment_cfg.get('cv_strategy', 'expanding'),
            ic_rolling_window=ic_cfg.get('rolling_window', 20),
            layered_n_groups=layered_cfg.get('n_groups', 5),
            random_seed=experiment_cfg.get('random_seed', 2025),
        )
        
        logger.info(f"Loaded config with {len(combinations)} combinations")
        
        return exp_config
    
    def validate_columns(
        self,
        config: ExperimentConfig,
        available_columns: List[str]
    ) -> ExperimentConfig:
        """验证因子列存在性
        
        - 移除不存在的列并记录警告
        - 若组合无有效列则抛出 ValueError
        
        Parameters
        ----------
        config : ExperimentConfig
            实验配置
        available_columns : List[str]
            可用的列名列表
        
        Returns
        -------
        ExperimentConfig
            验证后的配置（原地修改）
        
        Raises
        ------
        ValueError
            某个组合无有效列
        """
        available_set = set(available_columns)
        
        for combo in config.combinations:
            original_factors = combo.factors.copy()
            valid_factors = [f for f in combo.factors if f in available_set]
            
            # 记录缺失的列
            missing_factors = set(original_factors) - set(valid_factors)
            if missing_factors:
                logger.warning(
                    f"Combination '{combo.name}': {len(original_factors)} factors requested, "
                    f"{len(missing_factors)} missing ({missing_factors}), "
                    f"{len(valid_factors)} valid factors remaining"
                )
            
            # 检查是否有有效列
            if not valid_factors:
                raise ValueError(
                    f"Combination '{combo.name}' has zero valid columns after filtering. "
                    f"Original factors: {original_factors}, available: {available_columns}"
                )
            
            combo.factors = valid_factors
        
        logger.info(f"Validated {len(config.combinations)} combinations")
        
        return config
