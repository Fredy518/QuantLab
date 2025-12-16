"""
数据源提供者接口使用示例

演示如何使用 ResearchDataProvider 和 BacktestDataProvider 接口。

运行方式：
python examples/data_providers_demo.py
"""

import sys
from pathlib import Path

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from datetime import datetime
from quantlab.data.providers import ResearchDataProvider, BacktestDataProvider


class MockResearchProvider(ResearchDataProvider):
    """
    模拟研究侧数据提供者
    
    在实际应用中，这会连接到 alphadb 或其他数据源。
    """
    
    def get_bars(self, symbols, start_date, end_date, frequency="1d"):
        """
        获取行情数据
        
        在实际实现中，这会从 alphadb 查询数据。
        """
        print(f"获取行情数据: {symbols}, {start_date} - {end_date}, 频率: {frequency}")
        # 返回 DataFrame（这里仅为示例）
        return None
    
    def get_calendar(self, start_date, end_date):
        """获取交易日历"""
        print(f"获取交易日历: {start_date} - {end_date}")
        # 返回日期列表
        return []
    
    def get_adjust_factors(self, symbols, start_date, end_date):
        """获取复权因子"""
        print(f"获取复权因子: {symbols}, {start_date} - {end_date}")
        # 返回复权因子 DataFrame
        return None


class MockBacktestProvider(BacktestDataProvider):
    """
    模拟回测侧数据提供者
    
    在实际应用中，这会连接到 hikyuu store 或其他回测数据源。
    """
    
    def get_calendar(self, start_date, end_date):
        """获取交易日历"""
        print(f"获取回测日历: {start_date} - {end_date}")
        return []
    
    def get_kdata(self, symbol, start_date, end_date, ktype="DAY"):
        """
        获取 K 线数据（回测侧特定方法）
        
        在实际实现中，这会返回 hikyuu KData 对象。
        """
        print(f"获取 K 线数据: {symbol}, {start_date} - {end_date}, 类型: {ktype}")
        return None
    
    def get_indicator(self, symbol, indicator_name, *args):
        """
        获取技术指标（回测侧特定方法）
        
        在实际实现中，这会返回 hikyuu Indicator 对象。
        """
        print(f"获取指标: {symbol}, {indicator_name}, 参数: {args}")
        return None


def demo_research_provider():
    """演示研究侧数据提供者"""
    print("=" * 60)
    print("研究侧数据提供者演示")
    print("=" * 60)
    
    provider = MockResearchProvider()
    
    # 获取行情数据
    start_date = datetime(2023, 1, 1)
    end_date = datetime(2023, 12, 31)
    symbols = ["000001.SZ", "600000.SH"]
    
    provider.get_bars(symbols, start_date, end_date, frequency="1d")
    provider.get_calendar(start_date, end_date)
    provider.get_adjust_factors(symbols, start_date, end_date)
    
    print()


def demo_backtest_provider():
    """演示回测侧数据提供者"""
    print("=" * 60)
    print("回测侧数据提供者演示")
    print("=" * 60)
    
    provider = MockBacktestProvider()
    
    # 获取交易日历
    start_date = datetime(2023, 1, 1)
    end_date = datetime(2023, 12, 31)
    
    provider.get_calendar(start_date, end_date)
    
    # 获取 K 线数据
    provider.get_kdata("000001.SZ", start_date, end_date)
    
    # 获取技术指标
    provider.get_indicator("000001.SZ", "MA", 20)
    
    print()


def demo_interface_design():
    """演示接口设计理念"""
    print("=" * 60)
    print("接口设计理念")
    print("=" * 60)
    
    print("""
1. 研究侧数据提供者 (ResearchDataProvider)
   - 返回 pandas DataFrame，便于数据处理
   - 提供统一的 get_bars() 和 get_calendar() 接口
   - 可选的 get_adjust_factors() 方法
   - 适合特征工程和数据分析

2. 回测侧数据提供者 (BacktestDataProvider)
   - 返回引擎原生对象，保持最佳性能
   - 不强制统一返回类型
   - 由子类根据具体引擎定义数据获取方法
   - 例如 HikyuuProvider 提供 get_kdata()、get_indicator()
   - 适合高性能回测

3. 设计优势
   - 数据源解耦：研究和回测可使用不同数据源
   - 灵活性：支持多种数据源和引擎
   - 性能：回测侧保持原生对象的性能优势
   - 易用性：研究侧提供统一的 DataFrame 接口
    """)


if __name__ == "__main__":
    demo_research_provider()
    demo_backtest_provider()
    demo_interface_design()
    
    print("=" * 60)
    print("演示完成")
    print("=" * 60)
