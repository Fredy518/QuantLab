"""
FeatureBuilder 单元测试

测试 FeatureBuilder 的核心功能：
- build_xy 返回正确的 X, y
- 日期过滤正确
- NaN 对齐正确
- 标签构建函数正确
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

from quantlab.data.builder import FeatureBuilder
from quantlab.data.loader import FeatureLoader


class TestFeatureBuilderInit:
    """测试 FeatureBuilder 初始化"""
    
    def test_init_with_valid_loader(self):
        """测试使用有效的 FeatureLoader 初始化"""
        # 创建 mock loader
        mock_loader = Mock(spec=FeatureLoader)
        
        # 初始化 builder
        builder = FeatureBuilder(mock_loader)
        
        # 验证 loader 被正确设置
        assert builder.loader is mock_loader
    
    def test_init_with_invalid_loader(self):
        """测试使用无效的 loader 初始化应该抛出异常"""
        # 使用非 FeatureLoader 对象
        invalid_loader = "not a loader"
        
        # 应该抛出 TypeError
        with pytest.raises(TypeError):
            FeatureBuilder(invalid_loader)
    
    def test_init_with_none_loader(self):
        """测试使用 None 作为 loader 应该抛出异常"""
        with pytest.raises(TypeError):
            FeatureBuilder(None)


class TestBuildXY:
    """测试 build_xy 方法"""
    
    @pytest.fixture
    def mock_loader(self):
        """创建 mock FeatureLoader"""
        loader = Mock(spec=FeatureLoader)
        return loader
    
    @pytest.fixture
    def sample_features(self):
        """创建示例特征数据"""
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        
        # 创建两个特征
        feature1 = pd.DataFrame(
            np.random.randn(100, 3),
            index=dates,
            columns=["stock_1", "stock_2", "stock_3"]
        )
        
        feature2 = pd.DataFrame(
            np.random.randn(100, 3),
            index=dates,
            columns=["stock_1", "stock_2", "stock_3"]
        )
        
        return feature1, feature2
    
    def test_build_xy_basic(self, mock_loader, sample_features):
        """测试基本的 build_xy 功能"""
        feature1, feature2 = sample_features
        
        # 配置 mock loader
        mock_loader.load_multiple.return_value = feature1
        
        # 创建 builder
        builder = FeatureBuilder(mock_loader)
        
        # 定义简单的标签函数
        def label_fn(df):
            return pd.Series(np.random.randn(len(df)), index=df.index)
        
        # 调用 build_xy
        X, y = builder.build_xy(
            feature_names=["feature1"],
            label_fn=label_fn
        )
        
        # 验证返回值
        assert isinstance(X, pd.DataFrame)
        assert isinstance(y, pd.Series)
        assert len(X) == len(y)
        assert X.shape[0] > 0
    
    def test_build_xy_with_date_filtering(self, mock_loader, sample_features):
        """测试日期过滤功能"""
        feature1, _ = sample_features
        
        # 配置 mock loader
        mock_loader.load_multiple.return_value = feature1
        
        # 创建 builder
        builder = FeatureBuilder(mock_loader)
        
        # 定义标签函数
        def label_fn(df):
            return pd.Series(np.random.randn(len(df)), index=df.index)
        
        # 使用日期过滤
        start_date = "2020-01-20"
        end_date = "2020-02-10"
        
        X, y = builder.build_xy(
            feature_names=["feature1"],
            label_fn=label_fn,
            start_date=start_date,
            end_date=end_date
        )
        
        # 验证日期范围
        assert X.index.min() >= pd.Timestamp(start_date)
        assert X.index.max() <= pd.Timestamp(end_date)
        assert len(X) == len(y)
    
    def test_build_xy_with_nan_handling(self, mock_loader):
        """测试 NaN 对齐功能"""
        # 创建包含 NaN 的特征数据
        dates = pd.date_range("2020-01-01", periods=50, freq="D")
        feature_data = pd.DataFrame(
            np.random.randn(50, 3),
            index=dates,
            columns=["stock_1", "stock_2", "stock_3"]
        )
        
        # 在某些位置插入 NaN
        feature_data.iloc[5:10, 0] = np.nan
        feature_data.iloc[15:20, 1] = np.nan
        
        # 配置 mock loader
        mock_loader.load_multiple.return_value = feature_data
        
        # 创建 builder
        builder = FeatureBuilder(mock_loader)
        
        # 定义标签函数
        def label_fn(df):
            labels = pd.Series(np.random.randn(len(df)), index=df.index)
            # 在某些位置插入 NaN
            labels.iloc[25:30] = np.nan
            return labels
        
        # 调用 build_xy，启用 dropna
        X, y = builder.build_xy(
            feature_names=["feature1"],
            label_fn=label_fn,
            dropna=True,
            dropna_axis="rows"
        )
        
        # 验证没有 NaN
        assert not X.isna().any().any()
        assert not y.isna().any()
        assert len(X) == len(y)
    
    def test_build_xy_without_dropna(self, mock_loader):
        """测试禁用 dropna 时保留 NaN"""
        # 创建包含 NaN 的特征数据
        dates = pd.date_range("2020-01-01", periods=50, freq="D")
        feature_data = pd.DataFrame(
            np.random.randn(50, 3),
            index=dates,
            columns=["stock_1", "stock_2", "stock_3"]
        )
        
        # 在某些位置插入 NaN
        feature_data.iloc[5:10, 0] = np.nan
        
        # 配置 mock loader
        mock_loader.load_multiple.return_value = feature_data
        
        # 创建 builder
        builder = FeatureBuilder(mock_loader)
        
        # 定义标签函数
        def label_fn(df):
            return pd.Series(np.random.randn(len(df)), index=df.index)
        
        # 调用 build_xy，禁用 dropna
        X, y = builder.build_xy(
            feature_names=["feature1"],
            label_fn=label_fn,
            dropna=False
        )
        
        # 验证 NaN 被保留
        assert X.isna().any().any()
    
    def test_build_xy_empty_feature_names(self, mock_loader):
        """测试空特征名称列表应该抛出异常"""
        builder = FeatureBuilder(mock_loader)
        
        def label_fn(df):
            return pd.Series(np.random.randn(len(df)), index=df.index)
        
        # 应该抛出 ValueError
        with pytest.raises(ValueError):
            builder.build_xy(
                feature_names=[],
                label_fn=label_fn
            )
    
    def test_build_xy_invalid_label_fn(self, mock_loader, sample_features):
        """测试无效的标签函数应该抛出异常"""
        feature1, _ = sample_features
        mock_loader.load_multiple.return_value = feature1
        
        builder = FeatureBuilder(mock_loader)
        
        # 使用非可调用对象作为标签函数
        with pytest.raises(ValueError):
            builder.build_xy(
                feature_names=["feature1"],
                label_fn="not a function"
            )
    
    def test_build_xy_label_fn_returns_non_series(self, mock_loader, sample_features):
        """测试标签函数返回非 Series 应该抛出异常"""
        feature1, _ = sample_features
        mock_loader.load_multiple.return_value = feature1
        
        builder = FeatureBuilder(mock_loader)
        
        # 定义返回非 Series 的标签函数
        def bad_label_fn(df):
            return np.random.randn(len(df))  # 返回 numpy array 而不是 Series
        
        # 应该抛出 ValueError
        with pytest.raises(ValueError):
            builder.build_xy(
                feature_names=["feature1"],
                label_fn=bad_label_fn
            )


class TestBuildLabelForwardReturn:
    """测试 build_label_forward_return 方法"""
    
    @pytest.fixture
    def mock_loader(self):
        """创建 mock FeatureLoader"""
        return Mock(spec=FeatureLoader)
    
    @pytest.fixture
    def sample_prices(self):
        """创建示例价格数据"""
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        prices = pd.DataFrame(
            {
                "close": 100 + np.cumsum(np.random.randn(100) * 0.5)
            },
            index=dates
        )
        return prices
    
    def test_build_label_forward_return_simple(self, mock_loader, sample_prices):
        """测试简单收益率标签构建"""
        mock_loader.load_multiple.return_value = sample_prices
        
        builder = FeatureBuilder(mock_loader)
        
        # 创建标签函数
        label_fn = builder.build_label_forward_return(
            price_col="close",
            periods=5,
            compound=False
        )
        
        # 验证返回的是可调用对象
        assert callable(label_fn)
        
        # 调用标签函数
        labels = label_fn(sample_prices)
        
        # 验证返回值
        assert isinstance(labels, pd.Series)
        assert len(labels) == len(sample_prices)
    
    def test_build_label_forward_return_compound(self, mock_loader, sample_prices):
        """测试复合收益率标签构建"""
        mock_loader.load_multiple.return_value = sample_prices
        
        builder = FeatureBuilder(mock_loader)
        
        # 创建复合收益率标签函数
        label_fn = builder.build_label_forward_return(
            price_col="close",
            periods=5,
            compound=True
        )
        
        # 调用标签函数
        labels = label_fn(sample_prices)
        
        # 验证返回值
        assert isinstance(labels, pd.Series)
        assert len(labels) == len(sample_prices)
    
    def test_build_label_forward_return_invalid_periods(self, mock_loader):
        """测试无效的 periods 应该抛出异常"""
        builder = FeatureBuilder(mock_loader)
        
        # 测试负数 periods
        with pytest.raises(ValueError):
            builder.build_label_forward_return(periods=-1)
        
        # 测试零 periods
        with pytest.raises(ValueError):
            builder.build_label_forward_return(periods=0)
        
        # 测试非整数 periods
        with pytest.raises(ValueError):
            builder.build_label_forward_return(periods=5.5)
    
    def test_build_label_forward_return_missing_column(self, mock_loader):
        """测试缺失价格列应该抛出异常"""
        # 创建不包含 "close" 列的数据
        dates = pd.date_range("2020-01-01", periods=50, freq="D")
        data = pd.DataFrame(
            np.random.randn(50, 2),
            index=dates,
            columns=["open", "high"]
        )
        
        builder = FeatureBuilder(mock_loader)
        
        # 创建标签函数
        label_fn = builder.build_label_forward_return(price_col="close")
        
        # 调用标签函数应该抛出异常
        with pytest.raises(ValueError):
            label_fn(data)


class TestBuildLabelForwardReturnLog:
    """测试 build_label_forward_return_log 方法"""
    
    @pytest.fixture
    def mock_loader(self):
        """创建 mock FeatureLoader"""
        return Mock(spec=FeatureLoader)
    
    @pytest.fixture
    def sample_prices(self):
        """创建示例价格数据"""
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        prices = pd.DataFrame(
            {
                "close": 100 + np.cumsum(np.random.randn(100) * 0.5)
            },
            index=dates
        )
        return prices
    
    def test_build_label_forward_return_log(self, mock_loader, sample_prices):
        """测试对数收益率标签构建"""
        builder = FeatureBuilder(mock_loader)
        
        # 创建标签函数
        label_fn = builder.build_label_forward_return_log(
            price_col="close",
            periods=5
        )
        
        # 验证返回的是可调用对象
        assert callable(label_fn)
        
        # 调用标签函数
        labels = label_fn(sample_prices)
        
        # 验证返回值
        assert isinstance(labels, pd.Series)
        assert len(labels) == len(sample_prices)


class TestBuildLabelBinaryReturn:
    """测试 build_label_binary_return 方法"""
    
    @pytest.fixture
    def mock_loader(self):
        """创建 mock FeatureLoader"""
        return Mock(spec=FeatureLoader)
    
    @pytest.fixture
    def sample_prices(self):
        """创建示例价格数据"""
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        prices = pd.DataFrame(
            {
                "close": 100 + np.cumsum(np.random.randn(100) * 0.5)
            },
            index=dates
        )
        return prices
    
    def test_build_label_binary_return(self, mock_loader, sample_prices):
        """测试二分类标签构建"""
        builder = FeatureBuilder(mock_loader)
        
        # 创建标签函数
        label_fn = builder.build_label_binary_return(
            price_col="close",
            periods=5,
            threshold=0.0
        )
        
        # 验证返回的是可调用对象
        assert callable(label_fn)
        
        # 调用标签函数
        labels = label_fn(sample_prices)
        
        # 验证返回值
        assert isinstance(labels, pd.Series)
        assert len(labels) == len(sample_prices)
        # 验证标签只包含 0 和 1
        assert set(labels.dropna().unique()).issubset({0, 1})


class TestGetDataInfo:
    """测试 get_data_info 方法"""
    
    @pytest.fixture
    def mock_loader(self):
        """创建 mock FeatureLoader"""
        return Mock(spec=FeatureLoader)
    
    def test_get_data_info_basic(self, mock_loader):
        """测试基本的数据信息获取"""
        builder = FeatureBuilder(mock_loader)
        
        # 创建示例数据
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        X = pd.DataFrame(
            np.random.randn(100, 5),
            index=dates,
            columns=[f"feature_{i}" for i in range(5)]
        )
        y = pd.Series(np.random.randn(100), index=dates)
        
        # 获取数据信息
        info = builder.get_data_info(X, y)
        
        # 验证信息
        assert info["n_samples"] == 100
        assert info["n_features"] == 5
        assert info["X_missing_values"] == 0
        assert info["y_missing_values"] == 0
    
    def test_get_data_info_with_missing_values(self, mock_loader):
        """测试包含缺失值的数据信息获取"""
        builder = FeatureBuilder(mock_loader)
        
        # 创建包含 NaN 的数据
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        X = pd.DataFrame(
            np.random.randn(100, 5),
            index=dates,
            columns=[f"feature_{i}" for i in range(5)]
        )
        X.iloc[5:10, 0] = np.nan
        
        y = pd.Series(np.random.randn(100), index=dates)
        y.iloc[15:20] = np.nan
        
        # 获取数据信息
        info = builder.get_data_info(X, y)
        
        # 验证缺失值统计
        assert info["X_missing_values"] == 5
        assert info["y_missing_values"] == 5
        assert info["X_missing_ratio"] > 0
        assert info["y_missing_ratio"] > 0
    
    def test_get_data_info_binary_labels(self, mock_loader):
        """测试二分类标签的数据信息获取"""
        builder = FeatureBuilder(mock_loader)
        
        # 创建二分类标签
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        X = pd.DataFrame(
            np.random.randn(100, 5),
            index=dates,
            columns=[f"feature_{i}" for i in range(5)]
        )
        y = pd.Series(np.random.randint(0, 2, 100), index=dates)
        
        # 获取数据信息
        info = builder.get_data_info(X, y)
        
        # 验证标签分布
        assert info["label_distribution"] is not None
        assert 0 in info["label_distribution"]
        assert 1 in info["label_distribution"]


class TestFeatureBuilderIntegration:
    """集成测试：测试 FeatureBuilder 与 FeatureLoader 的交互"""
    
    def test_build_xy_with_real_loader_mock(self):
        """测试使用 mock loader 的完整流程"""
        # 创建 mock loader
        mock_loader = Mock(spec=FeatureLoader)
        
        # 创建示例特征数据
        dates = pd.date_range("2020-01-01", periods=100, freq="D")
        features = pd.DataFrame(
            np.random.randn(100, 3),
            index=dates,
            columns=["stock_1", "stock_2", "stock_3"]
        )
        
        # 配置 mock
        mock_loader.load_multiple.return_value = features
        
        # 创建 builder
        builder = FeatureBuilder(mock_loader)
        
        # 定义标签函数
        def label_fn(df):
            return pd.Series(np.random.randn(len(df)), index=df.index)
        
        # 构建 X 和 y
        X, y = builder.build_xy(
            feature_names=["feature1", "feature2"],
            label_fn=label_fn,
            start_date="2020-01-20",
            end_date="2020-02-10"
        )
        
        # 验证结果
        assert isinstance(X, pd.DataFrame)
        assert isinstance(y, pd.Series)
        assert len(X) == len(y)
        assert X.index.min() >= pd.Timestamp("2020-01-20")
        assert X.index.max() <= pd.Timestamp("2020-02-10")
        
        # 验证 mock 被正确调用
        mock_loader.load_multiple.assert_called_once_with(["feature1", "feature2"])
