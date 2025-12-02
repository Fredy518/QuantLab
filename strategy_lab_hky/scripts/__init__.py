# -*- coding: utf-8 -*-
"""
ML 工作流脚本

包含端到端 ML 策略开发的命令行工具:
- run_data_pipeline.py: 运行数据获取流水线
- build_ml_dataset.py: 构建 ML 训练数据集
- train_timing_model.py: Walk-Forward 模型训练
- backtest_ml_strategy.py: ML 策略回测

用法示例:
    # 获取数据
    python -m strategy_lab_hky.scripts.run_data_pipeline --group core_ml
    
    # 构建数据集
    python -m strategy_lab_hky.scripts.build_ml_dataset --config configs/ml_timing.yaml
    
    # 训练模型
    python -m strategy_lab_hky.scripts.train_timing_model --model lgbm
    
    # 回测
    python -m strategy_lab_hky.scripts.backtest_ml_strategy
"""
