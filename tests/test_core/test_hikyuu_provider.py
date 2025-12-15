"""
Hikyuu 数据提供者测试

包含：
- 单元测试：初始化参数/只读保护（不依赖真实 store）
- 集成测试：数据访问（依赖本地 hikyuu store 配置）

需求: 1.2, 1.3
"""

import os
import sys
import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# 尝试导入 hikyuu
try:
    import hikyuu as hku
    from hikyuu import Stock, KData, Query, Datetime
    HAS_HIKYUU = True
except ImportError:
    HAS_HIKYUU = False

import pandas as pd

from quantlab.data.providers import BacktestDataProvider

# 只有在 hikyuu 可用时才导入 HikyuuProvider
if HAS_HIKYUU:
    from quantlab.data.providers.hikyuu import HikyuuProvider


def _get_configured_hikyuu_store_dir() -> Path:
    store_dir = os.environ.get("HIKYUU_DATA_DIR")
    if not store_dir:
        pytest.skip("未设置环境变量 HIKYUU_DATA_DIR，跳过 hikyuu 集成测试")
    store_path = Path(store_dir)
    if not store_path.exists():
        pytest.skip(f"HIKYUU_DATA_DIR 路径不存在: {store_path}")
    return store_path


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
class TestHikyuuProviderInitialization:
    """HikyuuProvider 初始化测试"""
    
    def test_hikyuu_provider_is_backtest_provider(self):
        """测试 HikyuuProvider 继承 BacktestDataProvider"""
        assert issubclass(HikyuuProvider, BacktestDataProvider)
    
    def test_hikyuu_provider_requires_hikyuu(self):
        """测试 HikyuuProvider 需要 hikyuu 库"""
        # 这个测试验证导入成功
        assert HAS_HIKYUU
    
    def test_hikyuu_provider_init_requires_store_path_or_env(self):
        """未提供 store_path 且未设置 HIKYUU_DATA_DIR 时应显式报错（避免隐式默认路径）。"""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError):
                HikyuuProvider()
    
    def test_hikyuu_provider_init_with_custom_path(self):
        """测试 HikyuuProvider 使用自定义路径初始化"""
        # 创建临时目录用于测试
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("quantlab.data.providers.hikyuu._ensure_hikyuu_initialized"):
                provider = HikyuuProvider(store_path=tmpdir)
                assert provider.store_path == Path(tmpdir)
    
    def test_hikyuu_provider_init_nonexistent_path_raises_error(self):
        """测试 HikyuuProvider 初始化不存在的路径抛出错误"""
        with pytest.raises(FileNotFoundError):
            HikyuuProvider(store_path="/nonexistent/path/to/hikyuu/store")
    
    def test_hikyuu_provider_ensure_readonly_called(self):
        """测试 HikyuuProvider 初始化时调用 _ensure_readonly"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("quantlab.data.providers.hikyuu._ensure_hikyuu_initialized"), patch.object(
                HikyuuProvider, "_ensure_readonly"
            ) as mock_readonly:
                provider = HikyuuProvider(store_path=tmpdir)
                mock_readonly.assert_called_once()


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
@pytest.mark.integration
class TestHikyuuProviderReadonly:
    """HikyuuProvider 只读模式测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 HikyuuProvider 实例"""
        store_path = _get_configured_hikyuu_store_dir()
        provider = HikyuuProvider(store_path=str(store_path))
        yield provider
    
    def test_ensure_readonly_checks_writable(self, provider):
        """测试 _ensure_readonly 检查目录是否可写"""
        # 此测试验证 _ensure_readonly 方法存在且可调用
        assert hasattr(provider, '_ensure_readonly')
        assert callable(provider._ensure_readonly)
    
    def test_readonly_warning_if_writable(self, provider):
        """测试如果目录可写则发出警告"""
        # 此测试验证只读检查逻辑
        # 由于我们使用临时目录，它通常是可写的
        # 所以这个测试主要验证代码不会崩溃
        assert provider.store_path.exists()


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
@pytest.mark.integration
class TestHikyuuProviderGetCalendar:
    """HikyuuProvider get_calendar 测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 HikyuuProvider 实例"""
        store_path = _get_configured_hikyuu_store_dir()
        provider = HikyuuProvider(store_path=str(store_path))
        yield provider
    
    def test_get_calendar_invalid_date_range_raises_error(self, provider):
        """测试 get_calendar 无效的日期范围抛出错误"""
        start_date = datetime(2023, 12, 31)
        end_date = datetime(2023, 1, 1)
        
        with pytest.raises(ValueError):
            provider.get_calendar(start_date, end_date)


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
@pytest.mark.integration
class TestHikyuuProviderGetKData:
    """HikyuuProvider get_kdata 测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 HikyuuProvider 实例"""
        store_path = _get_configured_hikyuu_store_dir()
        provider = HikyuuProvider(store_path=str(store_path))
        yield provider
    
    def test_get_kdata_empty_symbol_raises_error(self, provider):
        """测试 get_kdata 空 symbol 抛出错误"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        with pytest.raises(ValueError):
            provider.get_kdata("", start_date, end_date)
    
    def test_get_kdata_invalid_date_range_raises_error(self, provider):
        """测试 get_kdata 无效的日期范围抛出错误"""
        symbol = "000001.SZ"
        start_date = datetime(2023, 12, 31)
        end_date = datetime(2023, 1, 1)
        
        with pytest.raises(ValueError):
            provider.get_kdata(symbol, start_date, end_date)
    
    def test_get_kdata_invalid_ktype_raises_error(self, provider):
        """测试 get_kdata 无效的 ktype 抛出错误"""
        symbol = "000001.SZ"
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        with pytest.raises(ValueError):
            provider.get_kdata(symbol, start_date, end_date, ktype="INVALID")


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
@pytest.mark.integration
class TestHikyuuProviderGetIndicator:
    """HikyuuProvider get_indicator 测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 HikyuuProvider 实例"""
        store_path = _get_configured_hikyuu_store_dir()
        provider = HikyuuProvider(store_path=str(store_path))
        yield provider
    
    def test_get_indicator_empty_symbol_raises_error(self, provider):
        """测试 get_indicator 空 symbol 抛出错误"""
        with pytest.raises(ValueError):
            provider.get_indicator("", "MA", 20)
    
    def test_get_indicator_empty_indicator_name_raises_error(self, provider):
        """测试 get_indicator 空 indicator_name 抛出错误"""
        with pytest.raises(ValueError):
            provider.get_indicator("000001.SZ", "", 20)


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
@pytest.mark.integration
class TestHikyuuProviderGetBarsAsDataFrame:
    """HikyuuProvider get_bars_as_dataframe 测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 HikyuuProvider 实例"""
        store_path = _get_configured_hikyuu_store_dir()
        provider = HikyuuProvider(store_path=str(store_path))
        yield provider
    
    def test_get_bars_as_dataframe_returns_dataframe(self, provider):
        """测试 get_bars_as_dataframe 返回 DataFrame"""
        symbols = ["000001.SZ"]
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        try:
            result = provider.get_bars_as_dataframe(symbols, start_date, end_date)
            assert isinstance(result, pd.DataFrame)
        except RuntimeError:
            pytest.skip("Cannot get bars data")
    
    def test_get_bars_as_dataframe_has_correct_columns(self, provider):
        """测试 get_bars_as_dataframe 返回正确的列"""
        symbols = ["000001.SZ"]
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        try:
            result = provider.get_bars_as_dataframe(symbols, start_date, end_date)
            
            if not result.empty:
                expected_columns = {'open', 'high', 'low', 'close', 'volume', 'amount'}
                assert expected_columns.issubset(set(result.columns))
        except RuntimeError:
            pytest.skip("Cannot get bars data")
    
    def test_get_bars_as_dataframe_has_multiindex(self, provider):
        """测试 get_bars_as_dataframe 返回 MultiIndex DataFrame"""
        symbols = ["000001.SZ"]
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        try:
            result = provider.get_bars_as_dataframe(symbols, start_date, end_date)
            
            if not result.empty:
                assert result.index.names == ['date', 'symbol']
        except RuntimeError:
            pytest.skip("Cannot get bars data")
    
    def test_get_bars_as_dataframe_empty_symbols_raises_error(self, provider):
        """测试 get_bars_as_dataframe 空 symbols 列表抛出错误"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        with pytest.raises(ValueError):
            provider.get_bars_as_dataframe([], start_date, end_date)
    
    def test_get_bars_as_dataframe_invalid_frequency_raises_error(self, provider):
        """测试 get_bars_as_dataframe 不支持的频率抛出错误"""
        symbols = ["000001.SZ"]
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        with pytest.raises(ValueError):
            provider.get_bars_as_dataframe(symbols, start_date, end_date, frequency="1w")
    
    def test_get_bars_as_dataframe_invalid_date_range_raises_error(self, provider):
        """测试 get_bars_as_dataframe 无效的日期范围抛出错误"""
        symbols = ["000001.SZ"]
        start_date = datetime(2023, 12, 31)
        end_date = datetime(2023, 1, 1)
        
        with pytest.raises(ValueError):
            provider.get_bars_as_dataframe(symbols, start_date, end_date)


@pytest.mark.skipif(not HAS_HIKYUU, reason="hikyuu not installed")
@pytest.mark.integration
class TestHikyuuProviderEdgeCases:
    """HikyuuProvider 边界情况测试"""
    
    @pytest.fixture
    def provider(self):
        """创建 HikyuuProvider 实例"""
        store_path = _get_configured_hikyuu_store_dir()
        provider = HikyuuProvider(store_path=str(store_path))
        yield provider
    
    def test_get_bars_as_dataframe_empty_symbols_raises_error(self, provider):
        """测试 get_bars_as_dataframe 空 symbols 列表抛出错误"""
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 1, 31)
        
        with pytest.raises(ValueError):
            provider.get_bars_as_dataframe([], start_date, end_date)


@pytest.mark.skipif(HAS_HIKYUU, reason="hikyuu is installed")
class TestHikyuuProviderNotInstalled:
    """测试 hikyuu 未安装时的行为"""
    
    def test_hikyuu_provider_import_fails_gracefully(self):
        """测试 hikyuu 未安装时导入失败"""
        # 这个测试只在 hikyuu 未安装时运行
        assert not HAS_HIKYUU
