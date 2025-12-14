"""
Alpha 因子库的单元测试

测试内容：
- 因子计算的正确性
- 元数据的完整性
- 无 lookahead bias
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from quantlab.alphas import AlphaMetadata, momentum, value


class TestAlphaMetadata:
    """测试 AlphaMetadata 数据类"""
    
    def test_metadata_creation(self):
        """测试元数据创建"""
        meta = AlphaMetadata(
            name="Test Factor",
            description="A test factor",
            parameters={"period": {"type": "int", "default": 20}},
            expected_ic_range=(0.01, 0.10),
            applicable_frequencies=["daily"],
            author="Test Author"
        )
        
        assert meta.name == "Test Factor"
        assert meta.description == "A test factor"
        assert meta.expected_ic_range == (0.01, 0.10)
        assert meta.applicable_frequencies == ["daily"]
        assert meta.author == "Test Author"
    
    def test_metadata_validation_ic_range(self):
        """测试 IC 范围验证"""
        # IC 范围超出 [0, 1]
        with pytest.raises(ValueError, match="expected_ic_range 必须在"):
            AlphaMetadata(
                name="Test",
                description="Test",
                expected_ic_range=(-1.1, 0.5)
            )
        
        # min_ic > max_ic
        with pytest.raises(ValueError, match="expected_ic_range 必须在"):
            AlphaMetadata(
                name="Test",
                description="Test",
                expected_ic_range=(0.5, 0.1)
            )
    
    def test_metadata_validation_frequencies(self):
        """测试频率验证"""
        with pytest.raises(ValueError, match="applicable_frequencies 包含无效值"):
            AlphaMetadata(
                name="Test",
                description="Test",
                applicable_frequencies=["daily", "invalid_freq"]
            )
    
    def test_metadata_to_dict(self):
        """测试元数据转换为字典"""
        meta = AlphaMetadata(
            name="Test Factor",
            description="A test factor",
            parameters={"period": {"type": "int", "default": 20}},
            expected_ic_range=(0.01, 0.10),
            applicable_frequencies=["daily"],
            author="Test Author"
        )
        
        meta_dict = meta.to_dict()
        
        assert isinstance(meta_dict, dict)
        assert meta_dict["name"] == "Test Factor"
        assert meta_dict["description"] == "A test factor"
        assert meta_dict["expected_ic_range"] == (0.01, 0.10)
    
    def test_metadata_str_representation(self):
        """测试元数据字符串表示"""
        meta = AlphaMetadata(
            name="Test Factor",
            description="A test factor",
            author="Test Author"
        )
        
        str_repr = str(meta)
        
        assert "Test Factor" in str_repr
        assert "A test factor" in str_repr
        assert "Test Author" in str_repr


class TestMomentumFactor:
    """测试动量因子"""
    
    @pytest.fixture
    def sample_prices(self):
        """生成示例价格数据"""
        dates = pd.date_range('2024-01-01', periods=50)
        # 生成随机游走价格
        np.random.seed(42)
        prices = pd.Series(
            100 + np.random.randn(50).cumsum(),
            index=dates,
            name='close'
        )
        return prices
    
    def test_momentum_calculation(self, sample_prices):
        """测试动量因子计算"""
        momentum_factor = momentum.calculate_momentum(
            sample_prices,
            periods=5,
            lag=1
        )
        
        # 检查返回类型
        assert isinstance(momentum_factor, pd.Series)
        assert len(momentum_factor) == len(sample_prices)
        
        # 检查前 lag + periods 个值应为 NaN
        assert momentum_factor.iloc[:6].isna().all()
        
        # 检查后续值不为 NaN
        assert not momentum_factor.iloc[6:].isna().all()
    
    def test_momentum_calculation_correctness(self):
        """测试动量因子计算的正确性"""
        # 使用简单的价格序列进行验证
        prices = pd.Series([100, 101, 102, 103, 104, 105])
        
        # 计算 periods=2, lag=1 的动量
        # 需要 lag + periods = 1 + 2 = 3 个历史数据点
        # 所以前 3 个值（索引 0, 1, 2）应该是 NaN
        # t=3: (prices[2] - prices[0]) / prices[0] = (102 - 100) / 100 = 0.02
        # t=4: (prices[3] - prices[1]) / prices[1] = (103 - 101) / 101 ≈ 0.0198
        momentum_factor = momentum.calculate_momentum(prices, periods=2, lag=1)
        
        # 检查第 4 个值（索引 3）
        expected_value = (102 - 100) / 100
        assert np.isclose(momentum_factor.iloc[3], expected_value)
        
        # 检查第 5 个值（索引 4）
        expected_value = (103 - 101) / 101
        assert np.isclose(momentum_factor.iloc[4], expected_value)
    
    def test_momentum_no_lookahead_bias(self, sample_prices):
        """测试动量因子无 lookahead bias"""
        momentum_factor = momentum.calculate_momentum(
            sample_prices,
            periods=5,
            lag=1
        )
        
        # 验证：t 时刻的因子值只依赖 t 及之前的数据
        # 即：不能使用 t+1 或更后的数据
        
        # 手动计算第 10 个值（索引 9）
        # 应该使用 prices[9-1] 和 prices[9-1-5] = prices[3]
        t = 9
        expected = (sample_prices.iloc[t - 1] - sample_prices.iloc[t - 1 - 5]) / sample_prices.iloc[t - 1 - 5]
        
        assert np.isclose(momentum_factor.iloc[t], expected)
    
    def test_momentum_with_lag(self, sample_prices):
        """测试带滞后的动量因子"""
        momentum_lag0 = momentum.calculate_momentum(sample_prices, periods=5, lag=0)
        momentum_lag1 = momentum.calculate_momentum(sample_prices, periods=5, lag=1)
        
        # 两者应该不同
        assert not momentum_lag0.equals(momentum_lag1)
        
        # lag=0 应该比 lag=1 更早有非 NaN 值
        assert momentum_lag0.iloc[:5].isna().all()
        assert momentum_lag1.iloc[:6].isna().all()
    
    def test_momentum_invalid_periods(self, sample_prices):
        """测试无效的 periods 参数"""
        with pytest.raises(ValueError, match="periods 必须为正整数"):
            momentum.calculate_momentum(sample_prices, periods=0)
        
        with pytest.raises(ValueError, match="periods 必须为正整数"):
            momentum.calculate_momentum(sample_prices, periods=-1)
    
    def test_momentum_invalid_lag(self, sample_prices):
        """测试无效的 lag 参数"""
        with pytest.raises(ValueError, match="lag 必须为非负整数"):
            momentum.calculate_momentum(sample_prices, lag=-1)
    
    def test_momentum_rank(self):
        """测试动量因子排名"""
        # 生成多只股票的价格数据
        dates = pd.date_range('2024-01-01', periods=20)
        prices = pd.DataFrame({
            'stock_a': np.arange(100, 120),
            'stock_b': np.arange(50, 70),
            'stock_c': np.arange(200, 220),
        }, index=dates)
        
        momentum_rank = momentum.calculate_momentum_rank(prices, periods=5, lag=1)
        
        # 检查返回类型
        assert isinstance(momentum_rank, pd.DataFrame)
        assert momentum_rank.shape == prices.shape
        
        # 检查排名值在 0-1 之间
        valid_values = momentum_rank.dropna().values.flatten()
        assert (valid_values >= 0).all() and (valid_values <= 1).all()
    
    def test_momentum_metadata(self):
        """测试动量因子元数据"""
        meta = momentum.METADATA
        
        assert meta.name == "Momentum"
        assert "动量" in meta.description
        assert "periods" in meta.parameters
        assert "lag" in meta.parameters
        assert meta.expected_ic_range[0] > 0
        assert meta.expected_ic_range[1] <= 1
        assert "daily" in meta.applicable_frequencies


class TestValueFactor:
    """测试价值因子"""
    
    @pytest.fixture
    def sample_data(self):
        """生成示例数据"""
        dates = pd.date_range('2024-01-01', periods=50)
        np.random.seed(42)
        
        price = pd.Series(
            100 + np.random.randn(50).cumsum(),
            index=dates,
            name='price'
        )
        
        book_value = pd.Series(
            50 + np.random.randn(50).cumsum(),
            index=dates,
            name='book_value'
        )
        
        # 确保 book_value 为正
        book_value = book_value.abs() + 1
        
        return price, book_value
    
    def test_pb_ratio_calculation(self, sample_data):
        """测试市净率计算"""
        price, book_value = sample_data
        
        pb_ratio = value.calculate_pb_ratio(price, book_value, window=5)
        
        # 检查返回类型
        assert isinstance(pb_ratio, pd.Series)
        assert len(pb_ratio) == len(price)
        
        # 检查市净率为正
        assert (pb_ratio > 0).all()
    
    def test_pb_ratio_correctness(self):
        """测试市净率计算的正确性"""
        price = pd.Series([100, 100, 100])
        book_value = pd.Series([50, 50, 50])
        
        pb_ratio = value.calculate_pb_ratio(price, book_value, window=1)
        
        # P/B = 100 / 50 = 2.0
        expected = 2.0
        assert np.isclose(pb_ratio.iloc[-1], expected)
    
    def test_pb_ratio_invalid_book_value(self):
        """测试无效的 book_value"""
        price = pd.Series([100, 100, 100])
        book_value = pd.Series([50, 0, 50])  # 包含 0
        
        with pytest.raises(ValueError, match="book_value 必须为正数"):
            value.calculate_pb_ratio(price, book_value)
    
    def test_value_score_calculation(self, sample_data):
        """测试综合价值评分"""
        price, book_value = sample_data
        
        pb_ratio = value.calculate_pb_ratio(price, book_value, window=5)
        
        value_score = value.calculate_value_score(pb_ratio)
        
        # 检查返回类型
        assert isinstance(value_score, pd.Series)
        assert len(value_score) == len(pb_ratio)
        
        # 检查评分在 0-1 之间
        valid_scores = value_score.dropna()
        assert (valid_scores >= 0).all() and (valid_scores <= 1).all()
    
    def test_value_score_weights(self, sample_data):
        """测试价值评分的权重"""
        price, book_value = sample_data
        
        pb_ratio = value.calculate_pb_ratio(price, book_value, window=5)
        
        # 测试自定义权重
        weights = {'pb': 1.0}
        value_score = value.calculate_value_score(pb_ratio, weights=weights)
        
        assert isinstance(value_score, pd.Series)
    
    def test_value_score_invalid_weights(self, sample_data):
        """测试无效的权重"""
        price, book_value = sample_data
        
        pb_ratio = value.calculate_pb_ratio(price, book_value, window=5)
        
        # 权重之和不为 1
        with pytest.raises(ValueError, match="权重之和必须为 1"):
            weights = {'pb': 0.5}  # 总和为 0.5
            value.calculate_value_score(pb_ratio, weights=weights)
    
    def test_value_factor_calculation(self, sample_data):
        """测试价值因子计算"""
        price, book_value = sample_data
        
        value_factor = value.calculate_value_factor(
            price,
            book_value,
            metric="pb",
            window=5
        )
        
        # 检查返回类型
        assert isinstance(value_factor, pd.Series)
        assert len(value_factor) == len(price)
    
    def test_value_factor_invalid_metric(self, sample_data):
        """测试无效的指标"""
        price, book_value = sample_data
        
        with pytest.raises(ValueError, match="不支持的指标"):
            value.calculate_value_factor(
                price,
                book_value,
                metric="invalid_metric"
            )
    
    def test_value_rank(self):
        """测试价值因子排名"""
        # 生成多只股票的数据
        dates = pd.date_range('2024-01-01', periods=20)
        prices = pd.DataFrame({
            'stock_a': np.arange(100, 120),
            'stock_b': np.arange(50, 70),
            'stock_c': np.arange(200, 220),
        }, index=dates)
        
        book_values = pd.DataFrame({
            'stock_a': np.arange(50, 70),
            'stock_b': np.arange(25, 45),
            'stock_c': np.arange(100, 120),
        }, index=dates)
        
        value_rank = value.calculate_value_rank(prices, book_values, window=5)
        
        # 检查返回类型
        assert isinstance(value_rank, pd.DataFrame)
        assert value_rank.shape == prices.shape
        
        # 检查排名值在 0-1 之间
        valid_values = value_rank.dropna().values.flatten()
        assert (valid_values >= 0).all() and (valid_values <= 1).all()
    
    def test_value_metadata(self):
        """测试价值因子元数据"""
        meta = value.METADATA
        
        assert meta.name == "Value"
        assert "价值" in meta.description
        assert "metric" in meta.parameters
        assert "window" in meta.parameters
        assert meta.expected_ic_range[0] > 0
        assert meta.expected_ic_range[1] <= 1
        assert "daily" in meta.applicable_frequencies


class TestFactorIntegration:
    """因子集成测试"""
    
    def test_multiple_factors_together(self):
        """测试多个因子一起使用"""
        dates = pd.date_range('2024-01-01', periods=50)
        np.random.seed(42)
        
        prices = pd.Series(
            100 + np.random.randn(50).cumsum(),
            index=dates
        )
        
        book_values = pd.Series(
            50 + np.random.randn(50).cumsum(),
            index=dates
        )
        book_values = book_values.abs() + 1
        
        # 计算多个因子
        momentum_factor = momentum.calculate_momentum(prices, periods=5)
        value_factor = value.calculate_value_factor(prices, book_values, metric="pb")
        
        # 检查两个因子都返回了有效数据
        assert isinstance(momentum_factor, pd.Series)
        assert isinstance(value_factor, pd.Series)
        
        # 检查长度相同
        assert len(momentum_factor) == len(value_factor)
    
    def test_factor_metadata_consistency(self):
        """测试因子元数据的一致性"""
        # 检查所有因子都有 METADATA
        assert hasattr(momentum, 'METADATA')
        assert hasattr(value, 'METADATA')
        
        # 检查元数据类型
        assert isinstance(momentum.METADATA, AlphaMetadata)
        assert isinstance(value.METADATA, AlphaMetadata)
        
        # 检查必要字段
        for meta in [momentum.METADATA, value.METADATA]:
            assert meta.name
            assert meta.description
            assert meta.expected_ic_range
            assert meta.applicable_frequencies
