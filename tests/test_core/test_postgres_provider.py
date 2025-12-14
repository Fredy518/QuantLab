"""
PostgresRawProvider 集成测试

测试从 alphadb 读取行情数据、交易日历和复权因子的功能。

标记为 pytest.mark.integration，需要外部 alphadb 数据库连接。
"""

import pytest
from datetime import datetime, timedelta
import pandas as pd
from unittest.mock import patch, MagicMock

from quantlab.data.providers import PostgresRawProvider
from data_infra.connection import DatabaseQueryError


@pytest.mark.integration
class TestPostgresRawProvider:
    """PostgresRawProvider 集成测试类"""
    
    @pytest.fixture
    def provider(self):
        """创建 PostgresRawProvider 实例"""
        return PostgresRawProvider()
    
    @pytest.fixture
    def sample_dates(self):
        """提供示例日期范围"""
        end_date = datetime(2023, 12, 31)
        start_date = end_date - timedelta(days=30)
        return start_date, end_date
    
    @pytest.fixture
    def sample_symbols(self):
        """提供示例股票代码"""
        return ['000001.SZ', '600000.SH']
    
    # ==================== get_bars 测试 ====================
    
    def test_get_bars_returns_dataframe(self, provider, sample_dates, sample_symbols):
        """测试 get_bars 返回 DataFrame"""
        start_date, end_date = sample_dates
        
        result = provider.get_bars(sample_symbols, start_date, end_date)
        
        # 验证返回类型
        assert isinstance(result, pd.DataFrame)
    
    def test_get_bars_has_correct_columns(self, provider, sample_dates, sample_symbols):
        """测试 get_bars 返回正确的列"""
        start_date, end_date = sample_dates
        
        result = provider.get_bars(sample_symbols, start_date, end_date)
        
        if not result.empty:
            # 验证必需的列存在
            expected_columns = {'open', 'high', 'low', 'close', 'volume', 'amount'}
            assert expected_columns.issubset(set(result.columns))
    
    def test_get_bars_has_multiindex(self, provider, sample_dates, sample_symbols):
        """测试 get_bars 返回 MultiIndex DataFrame"""
        start_date, end_date = sample_dates
        
        result = provider.get_bars(sample_symbols, start_date, end_date)
        
        if not result.empty:
            # 验证索引是 MultiIndex
            assert isinstance(result.index, pd.MultiIndex)
            # 验证索引名称
            assert result.index.names == ['trade_date', 'ts_code']
    
    def test_get_bars_index_is_datetime(self, provider, sample_dates, sample_symbols):
        """测试 get_bars 的日期索引是 datetime 类型"""
        start_date, end_date = sample_dates
        
        result = provider.get_bars(sample_symbols, start_date, end_date)
        
        if not result.empty:
            # 验证第一层索引（trade_date）是 DatetimeIndex
            assert isinstance(result.index.get_level_values(0), pd.DatetimeIndex)
    
    def test_get_bars_numeric_columns(self, provider, sample_dates, sample_symbols):
        """测试 get_bars 的数值列是正确的数据类型"""
        start_date, end_date = sample_dates
        
        result = provider.get_bars(sample_symbols, start_date, end_date)
        
        if not result.empty:
            # 验证数值列的数据类型
            numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount']
            for col in numeric_cols:
                if col in result.columns:
                    assert pd.api.types.is_numeric_dtype(result[col])
    
    def test_get_bars_empty_symbols_raises_error(self, provider, sample_dates):
        """测试 get_bars 空 symbols 列表抛出错误"""
        start_date, end_date = sample_dates
        
        with pytest.raises(ValueError, match="symbols 列表不能为空"):
            provider.get_bars([], start_date, end_date)
    
    def test_get_bars_invalid_frequency_raises_error(self, provider, sample_dates, sample_symbols):
        """测试 get_bars 不支持的频率抛出错误"""
        start_date, end_date = sample_dates
        
        with pytest.raises(ValueError, match="暂不支持频率"):
            provider.get_bars(sample_symbols, start_date, end_date, frequency="1w")
    
    def test_get_bars_invalid_date_range_raises_error(self, provider, sample_symbols):
        """测试 get_bars 无效的日期范围抛出错误"""
        start_date = datetime(2023, 12, 31)
        end_date = datetime(2023, 1, 1)
        
        with pytest.raises(ValueError, match="start_date 必须小于 end_date"):
            provider.get_bars(sample_symbols, start_date, end_date)
    
    # ==================== get_calendar 测试 ====================
    
    def test_get_calendar_returns_list(self, provider, sample_dates):
        """测试 get_calendar 返回列表"""
        start_date, end_date = sample_dates
        
        result = provider.get_calendar(start_date, end_date)
        
        # 验证返回类型
        assert isinstance(result, list)
    
    def test_get_calendar_returns_datetime_objects(self, provider, sample_dates):
        """测试 get_calendar 返回 datetime 对象"""
        start_date, end_date = sample_dates
        
        result = provider.get_calendar(start_date, end_date)
        
        if result:
            # 验证列表中的元素是 datetime 对象
            for date in result:
                assert isinstance(date, (datetime, pd.Timestamp))
    
    def test_get_calendar_is_sorted(self, provider, sample_dates):
        """测试 get_calendar 返回的日期是升序排列"""
        start_date, end_date = sample_dates
        
        result = provider.get_calendar(start_date, end_date)
        
        if len(result) > 1:
            # 验证日期是升序排列
            for i in range(len(result) - 1):
                assert result[i] <= result[i + 1]
    
    def test_get_calendar_within_date_range(self, provider, sample_dates):
        """测试 get_calendar 返回的日期在指定范围内"""
        start_date, end_date = sample_dates
        
        result = provider.get_calendar(start_date, end_date)
        
        if result:
            # 验证所有日期都在范围内
            for date in result:
                # 转换为 datetime 以便比较
                if isinstance(date, pd.Timestamp):
                    date = date.to_pydatetime()
                assert start_date <= date <= end_date
    
    def test_get_calendar_invalid_date_range_raises_error(self, provider):
        """测试 get_calendar 无效的日期范围抛出错误"""
        start_date = datetime(2023, 12, 31)
        end_date = datetime(2023, 1, 1)
        
        with pytest.raises(ValueError, match="start_date 必须小于 end_date"):
            provider.get_calendar(start_date, end_date)
    
    # ==================== get_adjust_factors 测试 ====================
    
    def test_get_adjust_factors_returns_dataframe(self, provider, sample_dates, sample_symbols):
        """测试 get_adjust_factors 返回 DataFrame"""
        start_date, end_date = sample_dates
        
        # 注意：如果表不存在，会返回空 DataFrame
        result = provider.get_adjust_factors(sample_symbols, start_date, end_date)
        
        # 验证返回类型
        assert isinstance(result, pd.DataFrame)
    
    def test_get_adjust_factors_has_correct_columns(self, provider, sample_dates, sample_symbols):
        """测试 get_adjust_factors 返回正确的列"""
        start_date, end_date = sample_dates
        
        result = provider.get_adjust_factors(sample_symbols, start_date, end_date)
        
        # 验证必需的列存在（即使是空 DataFrame）
        assert 'adj_factor' in result.columns
        
        if not result.empty:
            # 如果有数据，验证列名
            pass
    
    def test_get_adjust_factors_has_multiindex(self, provider, sample_dates, sample_symbols):
        """测试 get_adjust_factors 返回 MultiIndex DataFrame"""
        start_date, end_date = sample_dates
        
        result = provider.get_adjust_factors(sample_symbols, start_date, end_date)
        
        if not result.empty:
            # 验证索引是 MultiIndex
            assert isinstance(result.index, pd.MultiIndex)
            # 验证索引名称
            assert result.index.names == ['trade_date', 'ts_code']
    
    def test_get_adjust_factors_numeric_column(self, provider, sample_dates, sample_symbols):
        """测试 get_adjust_factors 的数值列是正确的数据类型"""
        start_date, end_date = sample_dates
        
        result = provider.get_adjust_factors(sample_symbols, start_date, end_date)
        
        if not result.empty:
            # 验证 adj_factor 列的数据类型
            assert pd.api.types.is_numeric_dtype(result['adj_factor'])
    
    def test_get_adjust_factors_empty_symbols_raises_error(self, provider, sample_dates):
        """测试 get_adjust_factors 空 symbols 列表抛出错误"""
        start_date, end_date = sample_dates
        
        with pytest.raises(ValueError, match="symbols 列表不能为空"):
            provider.get_adjust_factors([], start_date, end_date)
    
    def test_get_adjust_factors_invalid_date_range_raises_error(self, provider, sample_symbols):
        """测试 get_adjust_factors 无效的日期范围抛出错误"""
        start_date = datetime(2023, 12, 31)
        end_date = datetime(2023, 1, 1)
        
        with pytest.raises(ValueError, match="start_date 必须小于 end_date"):
            provider.get_adjust_factors(sample_symbols, start_date, end_date)


@pytest.mark.integration
class TestPostgresRawProviderEdgeCases:
    """PostgresRawProvider 边界情况测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 PostgresRawProvider 实例"""
        return PostgresRawProvider()
    
    def test_get_bars_single_symbol(self, provider):
        """测试 get_bars 单个股票代码"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        symbols = ['000001.SZ']
        
        result = provider.get_bars(symbols, start_date, end_date)
        
        # 验证返回 DataFrame
        assert isinstance(result, pd.DataFrame)
    
    def test_get_bars_many_symbols(self, provider):
        """测试 get_bars 多个股票代码"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        symbols = ['000001.SZ', '600000.SH', '000002.SZ', '600001.SH']
        
        result = provider.get_bars(symbols, start_date, end_date)
        
        # 验证返回 DataFrame
        assert isinstance(result, pd.DataFrame)
    
    def test_get_calendar_single_day_range(self, provider):
        """测试 get_calendar 单日范围"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 2)
        
        result = provider.get_calendar(start_date, end_date)
        
        # 验证返回列表
        assert isinstance(result, list)
    
    def test_get_calendar_long_range(self, provider):
        """测试 get_calendar 长期范围"""
        start_date = datetime(2020, 1, 1)
        end_date = datetime(2023, 12, 31)
        
        result = provider.get_calendar(start_date, end_date)
        
        # 验证返回列表
        assert isinstance(result, list)
        # 验证返回的日期数量合理（大约 4 年 * 250 个交易日）
        if result:
            assert len(result) > 500
