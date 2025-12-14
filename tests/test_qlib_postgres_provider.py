"""
qlib PostgreSQL 数据提供者集成测试

测试 QlibPostgresProvider 的核心功能：
- 日历获取
- 特征数据获取
- 数据格式正确性

需求: 2.1

注意：
- 这是集成测试，需要外部 alphadb 和 qlib 依赖
- 使用 pytest.mark.integration 标记
- 测试前需要确保 alphadb 可访问
"""

import pytest
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

try:
    from qlib.data import BaseProvider
    HAS_QLIB = True
except ImportError:
    HAS_QLIB = False

from quantlab.engines.backtest.qlib_adapter import QlibPostgresProvider


# 仅在安装了 qlib 时运行这些测试
pytestmark = pytest.mark.skipif(not HAS_QLIB, reason="qlib 未安装")


@pytest.mark.integration
class TestQlibPostgresProvider:
    """QlibPostgresProvider 集成测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 QlibPostgresProvider 实例"""
        return QlibPostgresProvider()
    
    @pytest.fixture
    def test_dates(self):
        """测试日期范围"""
        end_date = datetime(2023, 12, 31)
        start_date = end_date - timedelta(days=30)
        return start_date, end_date
    
    @pytest.fixture
    def test_symbols(self):
        """测试证券代码"""
        return ['000001.SZ', '600000.SH']
    
    def test_provider_initialization(self):
        """测试 QlibPostgresProvider 初始化"""
        provider = QlibPostgresProvider()
        assert provider is not None
        assert isinstance(provider, BaseProvider)
    
    def test_calendar_with_string_dates(self, provider, test_dates):
        """测试日历获取（字符串格式日期）"""
        start_date, end_date = test_dates
        
        # 使用字符串格式日期
        calendar = provider.calendar(
            start_time=start_date.strftime('%Y-%m-%d'),
            end_time=end_date.strftime('%Y-%m-%d'),
            freq='day'
        )
        
        # 验证返回值
        assert calendar is not None
        assert len(calendar) > 0
        assert all(isinstance(d, pd.Timestamp) for d in calendar)
        
        # 验证日期顺序
        assert calendar[0] <= calendar[-1]
    
    def test_calendar_with_datetime_objects(self, provider, test_dates):
        """测试日历获取（datetime 对象）"""
        start_date, end_date = test_dates
        
        # 使用 datetime 对象
        calendar = provider.calendar(
            start_time=start_date,
            end_time=end_date,
            freq='day'
        )
        
        # 验证返回值
        assert calendar is not None
        assert len(calendar) > 0
        assert all(isinstance(d, pd.Timestamp) for d in calendar)
    
    def test_calendar_invalid_frequency(self, provider, test_dates):
        """测试日历获取（无效频率）"""
        start_date, end_date = test_dates
        
        # 不支持的频率应该抛出异常
        with pytest.raises(ValueError, match="仅支持日度频率"):
            provider.calendar(
                start_time=start_date,
                end_time=end_date,
                freq='week'
            )
    
    def test_calendar_missing_dates(self, provider):
        """测试日历获取（缺失日期参数）"""
        # 缺失 start_time 应该抛出异常
        with pytest.raises(ValueError, match="不能为空"):
            provider.calendar(
                start_time=None,
                end_time=datetime(2023, 12, 31),
                freq='day'
            )
        
        # 缺失 end_time 应该抛出异常
        with pytest.raises(ValueError, match="不能为空"):
            provider.calendar(
                start_time=datetime(2023, 1, 1),
                end_time=None,
                freq='day'
            )
    
    def test_features_with_single_symbol(self, provider, test_dates):
        """测试特征获取（单个证券）"""
        start_date, end_date = test_dates
        
        features = provider.features(
            instruments='000001.SZ',
            fields=['$open', '$close', '$volume'],
            start_time=start_date,
            end_time=end_date,
            freq='day'
        )
        
        # 验证返回值
        assert features is not None
        assert isinstance(features, pd.DataFrame)
        
        # 验证索引
        assert features.index.names == ['date', 'instrument']
        
        # 验证列
        assert '$open' in features.columns
        assert '$close' in features.columns
        assert '$volume' in features.columns
    
    def test_features_with_multiple_symbols(self, provider, test_dates, test_symbols):
        """测试特征获取（多个证券）"""
        start_date, end_date = test_dates
        
        features = provider.features(
            instruments=test_symbols,
            fields=['$open', '$close', '$volume'],
            start_time=start_date,
            end_time=end_date,
            freq='day'
        )
        
        # 验证返回值
        assert features is not None
        assert isinstance(features, pd.DataFrame)
        
        # 验证索引
        assert features.index.names == ['date', 'instrument']
        
        # 验证数据
        if not features.empty:
            # 检查是否包含所有证券
            instruments_in_result = features.index.get_level_values('instrument').unique()
            assert len(instruments_in_result) > 0
    
    def test_features_with_string_dates(self, provider, test_dates, test_symbols):
        """测试特征获取（字符串格式日期）"""
        start_date, end_date = test_dates
        
        features = provider.features(
            instruments=test_symbols,
            fields=['$open', '$close'],
            start_time=start_date.strftime('%Y-%m-%d'),
            end_time=end_date.strftime('%Y-%m-%d'),
            freq='day'
        )
        
        # 验证返回值
        assert features is not None
        assert isinstance(features, pd.DataFrame)
    
    def test_features_with_all_fields(self, provider, test_dates):
        """测试特征获取（所有支持的字段）"""
        start_date, end_date = test_dates
        
        all_fields = ['$open', '$high', '$low', '$close', '$volume', '$amount']
        
        features = provider.features(
            instruments='000001.SZ',
            fields=all_fields,
            start_time=start_date,
            end_time=end_date,
            freq='day'
        )
        
        # 验证返回值
        assert features is not None
        assert isinstance(features, pd.DataFrame)
        
        # 验证列（可能不是所有字段都有数据）
        for field in all_fields:
            if field in features.columns:
                # 验证数据类型
                assert pd.api.types.is_numeric_dtype(features[field])
    
    def test_features_invalid_frequency(self, provider, test_dates, test_symbols):
        """测试特征获取（无效频率）"""
        start_date, end_date = test_dates
        
        # 不支持的频率应该抛出异常
        with pytest.raises(ValueError, match="仅支持日度频率"):
            provider.features(
                instruments=test_symbols,
                fields=['$open', '$close'],
                start_time=start_date,
                end_time=end_date,
                freq='week'
            )
    
    def test_features_empty_instruments(self, provider, test_dates):
        """测试特征获取（空证券列表）"""
        start_date, end_date = test_dates
        
        # 空证券列表应该抛出异常
        with pytest.raises(ValueError, match="不能为空"):
            provider.features(
                instruments=[],
                fields=['$open', '$close'],
                start_time=start_date,
                end_time=end_date,
                freq='day'
            )
    
    def test_features_missing_dates(self, provider, test_symbols):
        """测试特征获取（缺失日期参数）"""
        # 缺失 start_time 应该抛出异常
        with pytest.raises(ValueError, match="不能为空"):
            provider.features(
                instruments=test_symbols,
                fields=['$open', '$close'],
                start_time=None,
                end_time=datetime(2023, 12, 31),
                freq='day'
            )
        
        # 缺失 end_time 应该抛出异常
        with pytest.raises(ValueError, match="不能为空"):
            provider.features(
                instruments=test_symbols,
                fields=['$open', '$close'],
                start_time=datetime(2023, 1, 1),
                end_time=None,
                freq='day'
            )
    
    def test_features_data_format(self, provider, test_dates):
        """测试特征数据格式正确性"""
        start_date, end_date = test_dates
        
        features = provider.features(
            instruments='000001.SZ',
            fields=['$open', '$close', '$volume'],
            start_time=start_date,
            end_time=end_date,
            freq='day'
        )
        
        if not features.empty:
            # 验证数值列的数据类型
            assert pd.api.types.is_numeric_dtype(features['$open'])
            assert pd.api.types.is_numeric_dtype(features['$close'])
            assert pd.api.types.is_numeric_dtype(features['$volume'])
            
            # 验证价格数据的合理性（开盘价、最高价、最低价、收盘价的关系）
            # 注意：这里只验证 open 和 close，因为没有 high 和 low
            assert (features['$open'] > 0).all() or features['$open'].isna().all()
            assert (features['$close'] > 0).all() or features['$close'].isna().all()
            assert (features['$volume'] >= 0).all() or features['$volume'].isna().all()
    
    def test_instruments_not_implemented(self, provider):
        """测试 instruments 接口（应该抛出 NotImplementedError）"""
        with pytest.raises(NotImplementedError, match="快速模式不支持"):
            provider.instruments()
    
    def test_list_instruments_not_implemented(self, provider):
        """测试 list_instruments 接口（应该抛出 NotImplementedError）"""
        with pytest.raises(NotImplementedError, match="快速模式不支持"):
            provider.list_instruments('000001.SZ')
    
    def test_parse_datetime_with_various_formats(self, provider):
        """测试日期时间解析（多种格式）"""
        # 测试 datetime 对象
        dt = datetime(2023, 1, 1)
        assert provider._parse_datetime(dt) == dt
        
        # 测试字符串格式 YYYY-MM-DD
        result = provider._parse_datetime('2023-01-01')
        assert result.year == 2023
        assert result.month == 1
        assert result.day == 1
        
        # 测试字符串格式 YYYY-MM-DD HH:MM:SS
        result = provider._parse_datetime('2023-01-01 10:30:00')
        assert result.year == 2023
        assert result.hour == 10
        assert result.minute == 30
        
        # 测试 None
        assert provider._parse_datetime(None) is None
        
        # 测试无效格式
        with pytest.raises(ValueError, match="无法解析"):
            provider._parse_datetime('invalid-date')
    
    def test_convert_field_names(self, provider):
        """测试字段名称转换"""
        # 测试标准字段
        qlib_fields = ['$open', '$close', '$volume']
        converted = provider._convert_field_names(qlib_fields)
        assert converted == ['open', 'close', 'volume']
        
        # 测试所有支持的字段
        all_qlib_fields = ['$open', '$high', '$low', '$close', '$volume', '$amount']
        converted = provider._convert_field_names(all_qlib_fields)
        assert converted == ['open', 'high', 'low', 'close', 'volume', 'amount']
        
        # 测试不带 $ 的字段
        fields = ['open', 'close']
        converted = provider._convert_field_names(fields)
        assert converted == ['open', 'close']
        
        # 测试混合格式
        mixed_fields = ['$open', 'close', '$volume']
        converted = provider._convert_field_names(mixed_fields)
        assert converted == ['open', 'close', 'volume']


@pytest.mark.integration
class TestQlibPostgresProviderEdgeCases:
    """QlibPostgresProvider 边界情况测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 QlibPostgresProvider 实例"""
        return QlibPostgresProvider()
    
    def test_features_with_nonexistent_symbol(self, provider):
        """测试特征获取（不存在的证券）"""
        # 不存在的证券代码可能返回空 DataFrame 或抛出异常
        # 这取决于 alphadb 的实现
        try:
            features = provider.features(
                instruments='NONEXISTENT.XX',
                fields=['$open', '$close'],
                start_time='2023-01-01',
                end_time='2023-12-31',
                freq='day'
            )
            # 如果返回空 DataFrame，这是可以接受的
            assert isinstance(features, pd.DataFrame)
        except Exception as e:
            # 如果抛出异常，这也是可以接受的
            pass
    
    def test_calendar_with_future_flag(self, provider):
        """测试日历获取（future 标志）"""
        # future=True 应该被忽略并记录警告
        calendar = provider.calendar(
            start_time='2023-01-01',
            end_time='2023-12-31',
            freq='day',
            future=True
        )
        
        # 应该返回正常的日历数据
        assert calendar is not None
        assert len(calendar) > 0
    
    def test_features_with_disk_cache_parameter(self, provider):
        """测试特征获取（disk_cache 参数）"""
        # disk_cache 参数应该被忽略
        features = provider.features(
            instruments='000001.SZ',
            fields=['$open', '$close'],
            start_time='2023-01-01',
            end_time='2023-12-31',
            freq='day',
            disk_cache=1
        )
        
        # 应该返回正常的特征数据
        assert features is not None
        assert isinstance(features, pd.DataFrame)
