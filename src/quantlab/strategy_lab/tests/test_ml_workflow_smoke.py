# -*- coding: utf-8 -*-
"""
ML 工作流端到端冒烟测试

测试完整的 ML 工作流: 数据加载 → 特征构建 → 模型训练 → 策略回测

使用模拟数据，不依赖真实数据库或文件。
"""

import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# 添加项目路径
def _find_project_root() -> Path:
    """查找项目根目录（包含 data_infra 和 strategy_lab_hky 的目录）"""
    script_dir = Path(__file__).resolve()
    # 从脚本位置向上查找，寻找同时包含 data_infra 和 strategy_lab_hky 的目录
    for parent in script_dir.parents:
        if (parent / "data_infra").is_dir() and (parent / "strategy_lab_hky").is_dir():
            return parent

    # 回退到原方法（向后兼容）
    return script_dir.parent.parent.parent

PROJECT_ROOT = _find_project_root()
sys.path.insert(0, str(PROJECT_ROOT))


# ============================================================================
# 测试数据生成
# ============================================================================

def generate_mock_weekly_data(n_weeks: int = 200) -> pd.DataFrame:
    """生成模拟的周度数据"""
    np.random.seed(2025)
    
    dates = pd.date_range(
        start="2020-01-01",
        periods=n_weeks,
        freq="W-FRI",
    )
    
    # 模拟价格（带趋势和噪声）
    trend = np.linspace(100, 150, n_weeks)
    noise = np.random.randn(n_weeks) * 5
    close = trend + noise
    
    # 模拟指标
    data = {
        "close": close,
        "open": close * (1 + np.random.randn(n_weeks) * 0.01),
        "high": close * (1 + np.abs(np.random.randn(n_weeks)) * 0.02),
        "low": close * (1 - np.abs(np.random.randn(n_weeks)) * 0.02),
        "volume": np.random.randint(1000000, 5000000, n_weeks),
        "Above_MA50_Ratio": np.clip(np.random.randn(n_weeks) * 0.15 + 0.5, 0, 1),
        "IF_Basis": np.random.randn(n_weeks) * 20 + 10,
        "HS300_ERP": np.random.randn(n_weeks) * 0.01 + 0.03,
    }
    
    df = pd.DataFrame(data, index=dates)
    df.index.name = "date"
    
    return df


def generate_mock_feature_dataset(n_samples: int = 150) -> tuple:
    """生成模拟的特征数据集"""
    np.random.seed(2025)
    
    dates = pd.date_range(
        start="2020-01-01",
        periods=n_samples,
        freq="W-FRI",
    )
    
    # 生成特征
    X = pd.DataFrame({
        "feature_1": np.random.randn(n_samples),
        "feature_2": np.random.randn(n_samples),
        "feature_3": np.random.randn(n_samples) * 0.5 + 0.2,
    }, index=dates)
    
    # 生成标签（与特征有弱相关性）
    prob = 1 / (1 + np.exp(-(X["feature_1"] * 0.5 + X["feature_2"] * 0.3)))
    y = (prob > 0.5).astype(int)
    y = pd.Series(y, index=dates, name="label")
    
    return X, y


# ============================================================================
# 单元测试
# ============================================================================

class TestFeatureBuilder:
    """FeatureBuilder 单元测试"""
    
    def test_build_returns_xy(self):
        """测试 build 方法返回 X, y"""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        
        # 准备数据
        df = generate_mock_weekly_data(100)
        # 计算标签并确保是 Series
        df["label"] = (df["close"].shift(-4) > df["close"]).astype(int)
        df = df.dropna()  # 先移除 NaN 避免 mask 问题
        
        # 创建 FeatureBuilder
        label_config = LabelConfig(
            label_col="label",
            horizon=0,
            label_fn=None,  # 使用 label_col
        )
        builder = FeatureBuilder(
            feature_cols=["Above_MA50_Ratio", "IF_Basis", "HS300_ERP"],
            label_config=label_config,
            dropna=False,  # 数据已清洗
        )
        
        # 执行
        X, y = builder.build(df)
        
        # 验证
        assert isinstance(X, pd.DataFrame)
        assert isinstance(y, pd.Series)
        assert len(X) == len(y)
        assert len(X) > 0
        assert set(X.columns) == {"Above_MA50_Ratio", "IF_Basis", "HS300_ERP"}


class TestFeatureTransformer:
    """FeatureTransformer 单元测试"""
    
    def test_fit_transform(self):
        """测试 fit_transform 方法"""
        from quantlab.strategy_lab.data import FeatureTransformer
        
        # 准备数据
        df = generate_mock_weekly_data(100)
        
        # 创建变换器
        specs = [
            {"column": "Above_MA50_Ratio", "method": "zscore", "output": "ratio_z"},
            {"column": "IF_Basis", "method": "minmax", "output": "basis_norm"},
        ]
        transformer = FeatureTransformer(specs)
        
        # 执行
        result = transformer.fit_transform(df, auto_hash=True)
        
        # 验证
        assert "ratio_z" in result.columns
        assert "basis_norm" in result.columns
        assert len(result) == len(df)
    
    def test_save_load(self):
        """测试保存和加载"""
        from quantlab.strategy_lab.data import FeatureTransformer
        
        df = generate_mock_weekly_data(100)
        
        specs = [
            {"column": "Above_MA50_Ratio", "method": "zscore", "output": "ratio_z"},
        ]
        transformer = FeatureTransformer(specs)
        transformer.fit_transform(df, auto_hash=True)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "transformer.json"
            
            # 保存
            transformer.save(path)
            assert path.exists()
            
            # 加载
            loaded = FeatureTransformer.load(path)
            assert loaded is not None


class TestWalkForwardTrainer:
    """WalkForwardTrainer 单元测试"""
    
    def test_run_returns_result(self):
        """测试 run 方法返回结果"""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        from quantlab.strategy_lab.model import SklearnRFModel
        from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer
        from sklearn.metrics import accuracy_score
        
        # 准备数据
        X, y = generate_mock_feature_dataset(150)
        data = X.copy()
        data["_label"] = y
        
        # 创建 FeatureBuilder
        label_config = LabelConfig(
            label_col="_label",
            horizon=0,
            label_fn=None,
        )
        builder = FeatureBuilder(
            feature_cols=list(X.columns),
            label_config=label_config,
            dropna=False,
        )
        
        # 创建模型工厂（直接展开参数）
        def model_factory():
            return SklearnRFModel(n_estimators=10, max_depth=3, random_state=2025)
        
        # 创建训练器
        trainer = WalkForwardTrainer(
            train_span=80,
            test_span=20,
            step=20,
        )
        
        # 执行
        result = trainer.run(
            data=data,
            feature_builder=builder,
            model_factory=model_factory,
            metric_fn=accuracy_score,
        )
        
        # 验证
        assert result is not None
        assert len(result.folds) > 0
        assert result.avg_metric >= 0


class TestExperimentTracker:
    """ExperimentTracker 单元测试"""
    
    def test_create_and_load_experiment(self):
        """测试创建和加载实验"""
        from quantlab.strategy_lab.core.experiment_tracker import ExperimentTracker
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(base_dir=tmpdir)
            
            # 创建实验
            exp = tracker.create_experiment(
                name="test_exp",
                config={"model": "lgbm"},
                model_type="lgbm",
            )
            
            assert exp.experiment_id is not None
            assert exp.name == "test_exp"
            
            # 加载实验
            loaded = tracker.load_experiment(exp.experiment_id)
            assert loaded.name == exp.name
    
    def test_log_metrics(self):
        """测试记录指标"""
        from quantlab.strategy_lab.core.experiment_tracker import ExperimentTracker
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(base_dir=tmpdir)
            
            exp = tracker.create_experiment(name="test_metrics")
            
            # 记录指标
            tracker.log_metrics(
                exp.experiment_id,
                train_metrics={"accuracy": 0.75},
                validation_metrics={"accuracy": 0.72},
            )
            
            # 验证
            loaded = tracker.load_experiment(exp.experiment_id)
            assert loaded.train_metrics["accuracy"] == 0.75
            assert loaded.validation_metrics["accuracy"] == 0.72
    
    def test_list_and_compare(self):
        """测试列出和比较实验"""
        from quantlab.strategy_lab.core.experiment_tracker import ExperimentTracker
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(base_dir=tmpdir)
            
            # 创建多个实验
            exp1 = tracker.create_experiment(name="exp_1", model_type="lgbm")
            exp2 = tracker.create_experiment(name="exp_2", model_type="rf")
            
            tracker.log_metrics(exp1.experiment_id, validation_metrics={"accuracy": 0.75})
            tracker.log_metrics(exp2.experiment_id, validation_metrics={"accuracy": 0.72})
            
            # 列出
            experiments = tracker.list_experiments()
            assert len(experiments) == 2
            
            # 比较
            comparison = tracker.compare_experiments([exp1.experiment_id, exp2.experiment_id])
            assert len(comparison) == 2
            assert "val_accuracy" in comparison.columns


class TestWeeklyRegimeModel:
    """WeeklyRegimeModel 单元测试"""
    
    def test_predict_returns_regime(self):
        """测试预测返回 regime 和仓位"""
        from quantlab.strategy_lab.data import FeatureBuilder, LabelConfig
        from quantlab.strategy_lab.model import SklearnRFModel
        from quantlab.strategy_lab.ml_pipeline import WeeklyRegimeModel
        
        # 准备数据
        df = generate_mock_weekly_data(100)
        df["label"] = (df["close"].shift(-4) > df["close"]).astype(int)
        
        # 训练一个简单模型
        feature_cols = ["Above_MA50_Ratio", "IF_Basis", "HS300_ERP"]
        X = df[feature_cols].dropna()
        y = df.loc[X.index, "label"]
        
        model = SklearnRFModel(n_estimators=10, max_depth=3, random_state=2025)
        model.fit(X, y)
        
        # 创建 FeatureBuilder
        label_config = LabelConfig(label_col="label", horizon=0, label_fn=lambda x: x)
        builder = FeatureBuilder(
            feature_cols=feature_cols,
            label_config=label_config,
            dropna=False,
        )
        
        # 创建 WeeklyRegimeModel
        regime_model = WeeklyRegimeModel(
            model=model,
            feature_builder=builder,
            bullish_threshold=0.55,
            bearish_threshold=0.45,
            position_caps={"bull": 1.0, "neutral": 0.5, "bear": 0.0},
        )
        
        # 预测
        result = regime_model.predict(df)
        
        # 验证
        assert "regime" in result
        assert "position_cap" in result
        assert result["regime"] in ["bull", "neutral", "bear"]
        assert 0 <= result["position_cap"] <= 1


# ============================================================================
# 集成测试
# ============================================================================

class TestMLWorkflowIntegration:
    """ML 工作流集成测试"""
    
    def test_full_workflow_mock_data(self):
        """使用模拟数据测试完整工作流"""
        from quantlab.strategy_lab.data import FeatureBuilder, FeatureTransformer, LabelConfig
        from quantlab.strategy_lab.model import SklearnRFModel
        from quantlab.strategy_lab.ml_pipeline import WalkForwardTrainer, WeeklyRegimeModel
        from quantlab.strategy_lab.core.experiment_tracker import ExperimentTracker
        from sklearn.metrics import accuracy_score
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            
            # 1. 生成模拟数据
            raw_data = generate_mock_weekly_data(200)
            
            # 2. 特征变换
            specs = [
                {"column": "Above_MA50_Ratio", "method": "rolling_zscore", "window": 20, "output": "ratio_z"},
                {"column": "IF_Basis", "method": "zscore", "output": "basis_z"},
            ]
            transformer = FeatureTransformer(specs)
            transformed = transformer.fit_transform(raw_data, auto_hash=True)
            
            # 合并特征
            feature_cols = ["ratio_z", "basis_z", "HS300_ERP"]
            data = raw_data.copy()
            data["ratio_z"] = transformed["ratio_z"]
            data["basis_z"] = transformed["basis_z"]
            
            # 3. 构建标签（确保是整数类型）
            data["future_return"] = data["close"].shift(-4) / data["close"] - 1
            data["label"] = (data["future_return"] > 0).astype(int)
            
            # 准备 ML 数据
            data = data.dropna()
            # 确保标签是一维整数 Series
            data["_label"] = data["label"].astype(int)
            
            # 4. Walk-Forward 训练
            label_config = LabelConfig(label_col="_label", horizon=0, label_fn=None)
            builder = FeatureBuilder(
                feature_cols=feature_cols,
                label_config=label_config,
                dropna=False,
            )
            
            trainer = WalkForwardTrainer(train_span=80, test_span=20, step=20)
            
            def model_factory():
                return SklearnRFModel(n_estimators=10, max_depth=3, random_state=2025)
            
            result = trainer.run(
                data=data,
                feature_builder=builder,
                model_factory=model_factory,
                metric_fn=accuracy_score,
            )
            
            assert result.avg_metric > 0
            assert len(result.folds) > 0
            
            # 5. 实验追踪
            tracker = ExperimentTracker(base_dir=tmpdir / "experiments")
            exp = tracker.create_experiment(
                name="integration_test",
                model_type="rf",
            )
            tracker.log_metrics(
                exp.experiment_id,
                validation_metrics={"accuracy": result.avg_metric},
            )
            tracker.set_status(exp.experiment_id, "completed")
            
            # 验证实验记录
            loaded = tracker.load_experiment(exp.experiment_id)
            assert loaded.status == "completed"
            assert "accuracy" in loaded.validation_metrics
            
            # 6. 使用最后一个 fold 的模型进行预测
            # 注意：实际使用时应从 folds 获取模型
            # 这里重新训练一个用于演示
            X_train = data[feature_cols]
            y_train = data["_label"]
            
            final_model = SklearnRFModel(n_estimators=10, max_depth=3, random_state=2025)
            final_model.fit(X_train, y_train)
            
            # 7. 创建 WeeklyRegimeModel
            regime_model = WeeklyRegimeModel(
                model=final_model,
                feature_builder=builder,
                bullish_threshold=0.55,
                bearish_threshold=0.45,
            )
            
            # 预测最新 regime
            prediction = regime_model.predict(data)
            
            assert prediction["regime"] in ["bull", "neutral", "bear"]
            assert 0 <= prediction["position_cap"] <= 1
            
            print(f"\n集成测试通过!")
            print(f"  Walk-Forward 平均准确率: {result.avg_metric:.4f}")
            print(f"  Fold 数量: {len(result.folds)}")
            print(f"  最新预测 Regime: {prediction['regime']}")
            print(f"  建议仓位上限: {prediction['position_cap']:.2f}")


# ============================================================================
# 运行测试
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
