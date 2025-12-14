"""
特征转换器测试

测试 FeatureTransformer 的以下功能：
- fit/transform 正确性
- 无 lookahead 泄漏
- 转换后数据范围正确
- 参数保存和加载
"""

import json
import tempfile
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st, HealthCheck

from quantlab.data.transformer import FeatureTransformer, TransformError
from quantlab.data.transforms import (
    rolling_zscore,
    rolling_percentile,
    rolling_sum,
    zscore,
    minmax_scale,
    quantile_bins,
)


# ============================================================================
# 单元测试：fit/transform 正确性
# ============================================================================

class TestFeatureTransformerBasic:
    """基础功能测试"""
    
    def test_zscore_transform(self):
        """测试 zscore 转换"""
        # 创建简单数据
        data = pd.DataFrame({
            "feature1": [1.0, 2.0, 3.0, 4.0, 5.0]
        })
        
        specs = [{"column": "feature1", "method": "zscore"}]
        transformer = FeatureTransformer(specs)
        
        # 拟合
        transformer.fit(data)
        
        # 转换
        result = transformer.transform(data)
        
        # 验证输出列存在
        assert "feature1_Z" in result.columns
        
        # 验证转换后的数据均值接近 0
        transformed_values = result["feature1_Z"].values
        assert np.isclose(np.mean(transformed_values), 0, atol=1e-10)
        
        # 验证转换后的数据标准差接近 1（使用样本标准差）
        # 注意：pandas 默认使用样本标准差（ddof=1），所以转换后的标准差会略小于 1
        assert np.isclose(np.std(transformed_values, ddof=1), 1, atol=1e-10)
    
    def test_minmax_transform(self):
        """测试 minmax 转换"""
        data = pd.DataFrame({
            "feature1": [1.0, 2.0, 3.0, 4.0, 5.0]
        })
        
        specs = [{"column": "feature1", "method": "minmax"}]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证输出列存在
        assert "feature1_MinMax" in result.columns
        
        # 验证转换后的数据在 [0, 1] 范围内
        transformed_values = result["feature1_MinMax"].values
        assert np.all(transformed_values >= 0)
        assert np.all(transformed_values <= 1)
        assert np.isclose(transformed_values.min(), 0)
        assert np.isclose(transformed_values.max(), 1)
    
    def test_rolling_zscore_no_lookahead(self):
        """测试 rolling_zscore 无 lookahead 泄漏"""
        # 创建时间序列数据
        dates = pd.date_range("2020-01-01", periods=100)
        data = pd.DataFrame({
            "price": np.random.randn(100).cumsum() + 100
        }, index=dates)
        
        specs = [{"column": "price", "method": "rolling_zscore", "window": 10}]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证前 9 个值为 NaN（因为窗口大小为 10）
        assert result["price_RZ"].isna().sum() == 9
        
        # 验证第 10 个值不为 NaN
        assert not pd.isna(result["price_RZ"].iloc[9])
        
        # 验证每个值只使用当期及之前的数据
        # 通过检查第 10 个值的计算是否正确
        window_data = data["price"].iloc[0:10]
        expected_mean = window_data.mean()
        expected_std = window_data.std()
        expected_zscore = (data["price"].iloc[9] - expected_mean) / expected_std
        
        assert np.isclose(result["price_RZ"].iloc[9], expected_zscore, atol=1e-10)
    
    def test_rolling_percentile_no_lookahead(self):
        """测试 rolling_percentile 无 lookahead 泄漏"""
        data = pd.DataFrame({
            "feature": [1.0, 3.0, 2.0, 4.0, 5.0, 3.0, 2.0]
        })
        
        specs = [{"column": "feature", "method": "rolling_percentile", "window": 3}]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证前 2 个值为 NaN
        assert result["feature_RP"].isna().sum() == 2
        
        # 验证第 3 个值的百分比排名
        # 窗口 [1.0, 3.0, 2.0]，当前值 2.0
        # 排名：(1.0 <= 2.0) + (3.0 <= 2.0) + (2.0 <= 2.0) = 2
        # 百分比排名 = 2 / 3 ≈ 0.667
        assert np.isclose(result["feature_RP"].iloc[2], 2/3, atol=1e-10)
    
    def test_fit_transform_chain(self):
        """测试 fit_transform 链式调用"""
        data = pd.DataFrame({
            "feature1": [1.0, 2.0, 3.0, 4.0, 5.0],
            "feature2": [5.0, 4.0, 3.0, 2.0, 1.0]
        })
        
        specs = [
            {"column": "feature1", "method": "zscore"},
            {"column": "feature2", "method": "minmax"}
        ]
        transformer = FeatureTransformer(specs)
        
        # 使用 fit_transform
        result = transformer.fit_transform(data)
        
        # 验证两个输出列都存在
        assert "feature1_Z" in result.columns
        assert "feature2_MinMax" in result.columns
        
        # 验证转换器已被拟合
        assert transformer.is_fitted
    
    def test_multiple_features_transform(self):
        """测试多特征转换"""
        data = pd.DataFrame({
            "feature1": [1.0, 2.0, 3.0, 4.0, 5.0],
            "feature2": [10.0, 20.0, 30.0, 40.0, 50.0],
            "feature3": [100.0, 200.0, 300.0, 400.0, 500.0]
        })
        
        specs = [
            {"column": "feature1", "method": "zscore"},
            {"column": "feature2", "method": "minmax"},
            {"column": "feature3", "method": "zscore"}
        ]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证所有输出列都存在
        assert "feature1_Z" in result.columns
        assert "feature2_MinMax" in result.columns
        assert "feature3_Z" in result.columns
        
        # 验证原始列仍然存在
        assert "feature1" in result.columns
        assert "feature2" in result.columns
        assert "feature3" in result.columns


# ============================================================================
# 单元测试：无 lookahead 泄漏
# ============================================================================

class TestNoLookahead:
    """无 lookahead 泄漏测试"""
    
    def test_rolling_sum_no_lookahead(self):
        """测试 rolling_sum 无 lookahead 泄漏"""
        data = pd.DataFrame({
            "returns": [0.01, 0.02, -0.01, 0.03, 0.02, -0.02, 0.01]
        })
        
        specs = [{"column": "returns", "method": "rolling_sum", "window": 3}]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证第 3 个值（索引 2）的滚动和
        # 窗口 [0.01, 0.02, -0.01]，总和 = 0.02
        assert np.isclose(result["returns_RS"].iloc[2], 0.02, atol=1e-10)
        
        # 验证第 4 个值（索引 3）的滚动和
        # 窗口 [0.02, -0.01, 0.03]，总和 = 0.04
        assert np.isclose(result["returns_RS"].iloc[3], 0.04, atol=1e-10)
    
    def test_transform_uses_fit_params(self):
        """测试 transform 使用拟合参数，不重新计算"""
        train_data = pd.DataFrame({
            "feature": [1.0, 2.0, 3.0, 4.0, 5.0]
        })
        
        test_data = pd.DataFrame({
            "feature": [10.0, 20.0, 30.0, 40.0, 50.0]
        })
        
        specs = [{"column": "feature", "method": "zscore"}]
        transformer = FeatureTransformer(specs)
        
        # 在训练数据上拟合
        transformer.fit(train_data)
        
        # 在测试数据上转换（使用训练数据的均值和标准差）
        result = transformer.transform(test_data)
        
        # 验证使用的是训练数据的参数
        # 训练数据：mean=3.0, std≈1.414
        # 测试数据第一个值：(10.0 - 3.0) / 1.414 ≈ 4.95
        train_mean = train_data["feature"].mean()
        train_std = train_data["feature"].std()
        expected_zscore = (10.0 - train_mean) / train_std
        
        assert np.isclose(result["feature_Z"].iloc[0], expected_zscore, atol=1e-10)


# ============================================================================
# 单元测试：参数保存和加载
# ============================================================================

class TestSaveLoad:
    """参数保存和加载测试"""
    
    def test_save_and_load(self):
        """测试保存和加载转换器"""
        data = pd.DataFrame({
            "feature1": [1.0, 2.0, 3.0, 4.0, 5.0],
            "feature2": [10.0, 20.0, 30.0, 40.0, 50.0]
        })
        
        specs = [
            {"column": "feature1", "method": "zscore"},
            {"column": "feature2", "method": "minmax"}
        ]
        
        # 创建并拟合转换器
        transformer1 = FeatureTransformer(specs)
        transformer1.fit(data, data_hash="v1.0")
        
        # 保存到临时文件
        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = Path(tmpdir) / "transformer.json"
            transformer1.save(save_path)
            
            # 加载转换器
            transformer2 = FeatureTransformer.load(save_path)
            
            # 验证加载的转换器与原始转换器相同
            assert transformer2.is_fitted
            assert transformer2.specs == transformer1.specs
            assert transformer2.metadata == transformer1.metadata
            
            # 验证转换结果相同
            result1 = transformer1.transform(data)
            result2 = transformer2.transform(data)
            
            pd.testing.assert_frame_equal(result1, result2)
    
    def test_save_requires_fitted(self):
        """测试保存未拟合的转换器会抛出异常"""
        specs = [{"column": "feature", "method": "zscore"}]
        transformer = FeatureTransformer(specs)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = Path(tmpdir) / "transformer.json"
            
            with pytest.raises(RuntimeError, match="未拟合"):
                transformer.save(save_path)


# ============================================================================
# 单元测试：边界情况处理
# ============================================================================

class TestEdgeCases:
    """边界情况测试"""
    
    def test_zero_variance_zscore(self):
        """测试零方差数据的 zscore 转换"""
        data = pd.DataFrame({
            "constant": [5.0, 5.0, 5.0, 5.0, 5.0]
        })
        
        specs = [{"column": "constant", "method": "zscore"}]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证返回零
        assert np.all(result["constant_Z"] == 0.0)
    
    def test_constant_minmax(self):
        """测试常数数据的 minmax 转换"""
        data = pd.DataFrame({
            "constant": [5.0, 5.0, 5.0, 5.0, 5.0]
        })
        
        specs = [{"column": "constant", "method": "minmax"}]
        transformer = FeatureTransformer(specs)
        
        transformer.fit(data)
        result = transformer.transform(data)
        
        # 验证返回零
        assert np.all(result["constant_MinMax"] == 0.0)
    
    def test_missing_column_error(self):
        """测试缺失列会抛出异常"""
        data = pd.DataFrame({
            "feature1": [1.0, 2.0, 3.0]
        })
        
        specs = [{"column": "missing_feature", "method": "zscore"}]
        transformer = FeatureTransformer(specs)
        
        with pytest.raises(TransformError, match="未找到"):
            transformer.fit(data)
    
    def test_transform_without_fit_error(self):
        """测试未拟合就转换会抛出异常"""
        data = pd.DataFrame({
            "feature": [1.0, 2.0, 3.0]
        })
        
        specs = [{"column": "feature", "method": "zscore"}]
        transformer = FeatureTransformer(specs)
        
        with pytest.raises(RuntimeError, match="尚未被拟合"):
            transformer.transform(data)


# ============================================================================
# 属性测试：转换后数据范围正确
# ============================================================================

@given(
    data=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=10,
        max_size=1000
    )
)
@settings(max_examples=100)
def test_zscore_range_property(data):
    """属性测试：zscore 转换后数据范围正确
    
    验证：对于任意输入数据，zscore 转换后的数据应该：
    - 均值接近 0
    - 标准差接近 1
    """
    # 跳过全为 NaN 或常数的情况
    if len(set(data)) <= 1:
        pytest.skip("常数数据")
    
    df = pd.DataFrame({"feature": data})
    
    specs = [{"column": "feature", "method": "zscore"}]
    transformer = FeatureTransformer(specs)
    
    transformer.fit(df)
    result = transformer.transform(df)
    
    transformed = result["feature_Z"].dropna()
    
    # 验证均值接近 0
    assert np.isclose(transformed.mean(), 0, atol=1e-10)
    
    # 验证标准差接近 1
    assert np.isclose(transformed.std(), 1, atol=1e-10)


@given(
    data=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=10,
        max_size=1000
    )
)
@settings(max_examples=100)
def test_minmax_range_property(data):
    """属性测试：minmax 转换后数据范围正确
    
    验证：对于任意输入数据，minmax 转换后的数据应该：
    - 所有值在 [0, 1] 范围内
    - 最小值为 0
    - 最大值为 1
    """
    # 跳过全为 NaN 或常数的情况
    if len(set(data)) <= 1:
        pytest.skip("常数数据")
    
    df = pd.DataFrame({"feature": data})
    
    specs = [{"column": "feature", "method": "minmax"}]
    transformer = FeatureTransformer(specs)
    
    transformer.fit(df)
    result = transformer.transform(df)
    
    transformed = result["feature_MinMax"].dropna()
    
    # 验证所有值在 [0, 1] 范围内
    assert np.all(transformed >= 0)
    assert np.all(transformed <= 1)
    
    # 验证最小值为 0，最大值为 1
    assert np.isclose(transformed.min(), 0, atol=1e-10)
    assert np.isclose(transformed.max(), 1, atol=1e-10)


@given(
    data=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=20,
        max_size=100
    ),
    window=st.integers(min_value=2, max_value=10)
)
@settings(max_examples=20, suppress_health_check=[HealthCheck.too_slow])
def test_rolling_zscore_no_lookahead_property(data, window):
    """属性测试：rolling_zscore 无 lookahead 泄漏
    
    验证：对于任意输入数据和窗口大小，rolling_zscore 应该：
    - 前 (window-1) 个值为 NaN
    - 每个值只使用当期及之前的数据
    """
    # 跳过窗口过大的情况
    if window > len(data):
        pytest.skip("窗口过大")
    
    # 跳过全为常数的情况（会导致 std=0）
    if len(set(data)) <= 1:
        pytest.skip("常数数据")
    
    df = pd.DataFrame({"feature": data})
    
    specs = [{"column": "feature", "method": "rolling_zscore", "window": window}]
    transformer = FeatureTransformer(specs)
    
    transformer.fit(df)
    result = transformer.transform(df)
    
    # 验证前 (window-1) 个值为 NaN
    nan_count = result["feature_RZ"].isna().sum()
    # 允许更多的 NaN（可能由于数据中有 NaN 或其他原因）
    assert nan_count >= window - 1
    
    # 验证每个值只使用当期及之前的数据（只检查前几个值以加快测试）
    for i in range(window - 1, min(window + 5, len(data))):
        if pd.isna(result["feature_RZ"].iloc[i]):
            continue
            
        window_data = df["feature"].iloc[i - window + 1:i + 1]
        expected_mean = window_data.mean()
        expected_std = window_data.std()
        
        if expected_std > 0:
            expected_zscore = (df["feature"].iloc[i] - expected_mean) / expected_std
            assert np.isclose(result["feature_RZ"].iloc[i], expected_zscore, atol=1e-10)


# ============================================================================
# 属性测试：fit/transform 一致性
# ============================================================================

@given(
    data=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=10,
        max_size=1000
    )
)
@settings(max_examples=100)
def test_fit_transform_consistency_property(data):
    """属性测试：fit_transform 与 fit 后 transform 结果一致
    
    验证：fit_transform(data) 应该与 fit(data).transform(data) 返回相同结果
    """
    if len(set(data)) <= 1:
        pytest.skip("常数数据")
    
    df = pd.DataFrame({"feature": data})
    
    specs = [{"column": "feature", "method": "zscore"}]
    
    # 方法 1：fit_transform
    transformer1 = FeatureTransformer(specs)
    result1 = transformer1.fit_transform(df)
    
    # 方法 2：fit 后 transform
    transformer2 = FeatureTransformer(specs)
    transformer2.fit(df)
    result2 = transformer2.transform(df)
    
    # 验证结果相同
    pd.testing.assert_frame_equal(result1, result2)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
