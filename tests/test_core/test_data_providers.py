"""
数据源提供者接口测试

测试 ResearchDataProvider 和 BacktestDataProvider 接口定义。
"""

import pytest
from datetime import datetime
from abc import ABC
from quantlab.data.providers import ResearchDataProvider, BacktestDataProvider


class TestResearchDataProviderInterface:
    """测试 ResearchDataProvider 接口"""

    def test_research_provider_is_abstract(self):
        """测试 ResearchDataProvider 是抽象类"""
        assert issubclass(ResearchDataProvider, ABC)

    def test_research_provider_has_required_methods(self):
        """测试 ResearchDataProvider 有必需的抽象方法"""
        required_methods = {"get_bars", "get_calendar"}
        provider_methods = {
            name for name, method in ResearchDataProvider.__dict__.items()
            if hasattr(method, "__isabstractmethod__") and method.__isabstractmethod__
        }
        assert required_methods.issubset(provider_methods)

    def test_research_provider_cannot_instantiate(self):
        """测试 ResearchDataProvider 不能直接实例化"""
        with pytest.raises(TypeError):
            ResearchDataProvider()

    def test_research_provider_get_adjust_factors_default_raises(self):
        """测试 ResearchDataProvider.get_adjust_factors 默认抛出 NotImplementedError"""
        
        class ConcreteProvider(ResearchDataProvider):
            def get_bars(self, symbols, start_date, end_date, frequency="1d"):
                return None
            
            def get_calendar(self, start_date, end_date):
                return []
        
        provider = ConcreteProvider()
        with pytest.raises(NotImplementedError):
            provider.get_adjust_factors([], datetime.now(), datetime.now())

    def test_research_provider_get_adjust_factors_error_message(self):
        """测试 get_adjust_factors 错误消息包含类名"""
        
        class CustomProvider(ResearchDataProvider):
            def get_bars(self, symbols, start_date, end_date, frequency="1d"):
                return None
            
            def get_calendar(self, start_date, end_date):
                return []
        
        provider = CustomProvider()
        with pytest.raises(NotImplementedError) as exc_info:
            provider.get_adjust_factors([], datetime.now(), datetime.now())
        
        assert "CustomProvider" in str(exc_info.value)
        assert "does not support adjust factors" in str(exc_info.value)


class TestBacktestDataProviderInterface:
    """测试 BacktestDataProvider 接口"""

    def test_backtest_provider_is_abstract(self):
        """测试 BacktestDataProvider 是抽象类"""
        assert issubclass(BacktestDataProvider, ABC)

    def test_backtest_provider_has_required_methods(self):
        """测试 BacktestDataProvider 有必需的抽象方法"""
        required_methods = {"get_calendar"}
        provider_methods = {
            name for name, method in BacktestDataProvider.__dict__.items()
            if hasattr(method, "__isabstractmethod__") and method.__isabstractmethod__
        }
        assert required_methods.issubset(provider_methods)

    def test_backtest_provider_cannot_instantiate(self):
        """测试 BacktestDataProvider 不能直接实例化"""
        with pytest.raises(TypeError):
            BacktestDataProvider()

    def test_backtest_provider_allows_custom_methods(self):
        """测试 BacktestDataProvider 允许子类定义自己的数据获取方法"""
        
        class CustomBacktestProvider(BacktestDataProvider):
            def get_calendar(self, start_date, end_date):
                return []
            
            def get_kdata(self, symbol, start_date, end_date):
                """自定义方法，不强制统一接口"""
                return None
            
            def get_indicator(self, symbol, indicator_name):
                """自定义方法，不强制统一接口"""
                return None
        
        provider = CustomBacktestProvider()
        assert hasattr(provider, "get_kdata")
        assert hasattr(provider, "get_indicator")
        assert callable(provider.get_kdata)
        assert callable(provider.get_indicator)


class TestProviderInterfaceImports:
    """测试提供者接口导入"""

    def test_import_from_providers_module(self):
        """测试从 providers 模块导入"""
        from quantlab.data.providers import ResearchDataProvider, BacktestDataProvider
        assert ResearchDataProvider is not None
        assert BacktestDataProvider is not None

    def test_import_from_data_module(self):
        """测试从 data 模块导入"""
        from quantlab.data import ResearchDataProvider, BacktestDataProvider
        assert ResearchDataProvider is not None
        assert BacktestDataProvider is not None

    def test_import_from_quantlab_module(self):
        """测试从 quantlab 模块导入"""
        from quantlab.data.providers import ResearchDataProvider, BacktestDataProvider
        assert ResearchDataProvider is not None
        assert BacktestDataProvider is not None


class TestProviderInterfaceDocumentation:
    """测试提供者接口文档"""

    def test_research_provider_has_docstring(self):
        """测试 ResearchDataProvider 有文档字符串"""
        assert ResearchDataProvider.__doc__ is not None
        assert len(ResearchDataProvider.__doc__) > 0

    def test_backtest_provider_has_docstring(self):
        """测试 BacktestDataProvider 有文档字符串"""
        assert BacktestDataProvider.__doc__ is not None
        assert len(BacktestDataProvider.__doc__) > 0

    def test_get_bars_has_docstring(self):
        """测试 get_bars 方法有文档字符串"""
        assert ResearchDataProvider.get_bars.__doc__ is not None

    def test_get_calendar_has_docstring(self):
        """测试 get_calendar 方法有文档字符串"""
        assert ResearchDataProvider.get_calendar.__doc__ is not None
        assert BacktestDataProvider.get_calendar.__doc__ is not None
