# -*- coding: utf-8 -*-
"""
Multi-Index Timing Prediction System

多指数择时预测框架，支持对中国A股市场5个主要指数进行未来收益/方向预测。

主要组件：
- FeatureLoader: 从 DataRegistry 加载所有已注册数据集
- PanelBuilder: 构建 (trade_date, index_id) 面板数据结构
- LabelGenerator: 生成回归和分类标签
- ModelTrainer: 统一模型训练器（包装 ml_models）
- Evaluator: 模型评估器（包装 validation）
- ConfigLoader: 配置加载和验证
- ModelSerializer: 模型序列化（包装 ml_models.model_manager）
- PredictionSerializer: 预测结果序列化
- MultiIndexTimingPipeline: 统一的实验管道接口

Note: This module is located under experiment/ as part of the restructuring.
The original multi_index_timing/ module is kept as a backward-compatible facade.
"""

from .features import FeatureLoader, PanelBuilder
from .labels import LabelGenerator
from .model_trainer import ModelTrainer
from .evaluator import Evaluator
from .config import ConfigLoader, ConfigValidationError, load_config
from .serializers import ModelSerializer, PredictionSerializer
from .pipeline import MultiIndexTimingPipeline

__all__ = [
    "FeatureLoader",
    "PanelBuilder",
    "LabelGenerator",
    "ModelTrainer",
    "Evaluator",
    "ConfigLoader",
    "ConfigValidationError",
    "load_config",
    "ModelSerializer",
    "PredictionSerializer",
    "MultiIndexTimingPipeline",
]
