"""
QlibPostgresProvider 使用示例

演示如何使用 QlibPostgresProvider 进行快速模式的 qlib 回测。

快速模式特点：
- 直连 alphadb，实时获取数据
- 灵活性高，适合小规模试错和调参
- 性能较低，不适合大规模回测

需求: 2.1
"""

import sys
from pathlib import Path

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from datetime import datetime
from quantlab.engines.backtest.qlib_adapter import QlibPostgresProvider


def example_basic_usage():
    """基本使用示例"""
    print("=" * 60)
    print("QlibPostgresProvider 基本使用示例")
    print("=" * 60)
    
    # 创建提供者实例
    provider = QlibPostgresProvider()
    print("✓ QlibPostgresProvider 初始化成功")
    
    # 定义时间范围
    start_date = '2023-01-01'
    end_date = '2023-12-31'
    
    # 获取交易日历
    print(f"\n获取交易日历 [{start_date}, {end_date}]...")
    calendar = provider.calendar(
        start_time=start_date,
        end_time=end_date,
        freq='day'
    )
    print(f"✓ 获取到 {len(calendar)} 个交易日")
    print(f"  首个交易日: {calendar[0]}")
    print(f"  最后交易日: {calendar[-1]}")
    
    # 获取特征数据
    print(f"\n获取特征数据...")
    symbols = ['000001.SZ', '600000.SH']
    fields = ['$open', '$close', '$volume']
    
    features = provider.features(
        instruments=symbols,
        fields=fields,
        start_time=start_date,
        end_time=end_date,
        freq='day'
    )
    
    print(f"✓ 获取到特征数据")
    print(f"  数据形状: {features.shape}")
    print(f"  索引: {features.index.names}")
    print(f"  列: {list(features.columns)}")
    
    if not features.empty:
        print(f"\n数据样本:")
        print(features.head())


def example_single_symbol():
    """单个证券示例"""
    print("\n" + "=" * 60)
    print("单个证券数据获取示例")
    print("=" * 60)
    
    provider = QlibPostgresProvider()
    
    # 获取单个证券的数据
    symbol = '000001.SZ'
    start_date = '2023-11-01'
    end_date = '2023-11-30'
    
    print(f"\n获取 {symbol} 的数据 [{start_date}, {end_date}]...")
    
    features = provider.features(
        instruments=symbol,
        fields=['$open', '$high', '$low', '$close', '$volume'],
        start_time=start_date,
        end_time=end_date,
        freq='day'
    )
    
    if not features.empty:
        print(f"✓ 获取到 {len(features)} 条数据")
        print(f"\n数据统计:")
        print(features.describe())
    else:
        print("✗ 未获取到数据")


def example_multiple_symbols():
    """多个证券示例"""
    print("\n" + "=" * 60)
    print("多个证券数据获取示例")
    print("=" * 60)
    
    provider = QlibPostgresProvider()
    
    # 获取多个证券的数据
    symbols = ['000001.SZ', '600000.SH', '000858.SZ']
    start_date = '2023-11-01'
    end_date = '2023-11-30'
    
    print(f"\n获取 {len(symbols)} 个证券的数据 [{start_date}, {end_date}]...")
    print(f"证券列表: {symbols}")
    
    features = provider.features(
        instruments=symbols,
        fields=['$open', '$close', '$volume'],
        start_time=start_date,
        end_time=end_date,
        freq='day'
    )
    
    if not features.empty:
        print(f"✓ 获取到 {len(features)} 条数据")
        
        # 按证券统计
        for symbol in symbols:
            symbol_data = features.xs(symbol, level='instrument')
            print(f"\n{symbol}: {len(symbol_data)} 条数据")
            if len(symbol_data) > 0:
                print(f"  收盘价范围: {symbol_data['$close'].min():.2f} - {symbol_data['$close'].max():.2f}")
    else:
        print("✗ 未获取到数据")


def example_error_handling():
    """错误处理示例"""
    print("\n" + "=" * 60)
    print("错误处理示例")
    print("=" * 60)
    
    provider = QlibPostgresProvider()
    
    # 示例 1: 不支持的频率
    print("\n示例 1: 不支持的频率")
    try:
        provider.calendar(
            start_time='2023-01-01',
            end_time='2023-12-31',
            freq='week'  # 不支持的频率
        )
    except ValueError as e:
        print(f"✓ 捕获到预期的错误: {e}")
    
    # 示例 2: 缺失日期参数
    print("\n示例 2: 缺失日期参数")
    try:
        provider.features(
            instruments='000001.SZ',
            fields=['$open', '$close'],
            start_time=None,  # 缺失 start_time
            end_time='2023-12-31',
            freq='day'
        )
    except ValueError as e:
        print(f"✓ 捕获到预期的错误: {e}")
    
    # 示例 3: 不支持的接口
    print("\n示例 3: 不支持的接口")
    try:
        provider.instruments()  # 快速模式不支持
    except NotImplementedError as e:
        print(f"✓ 捕获到预期的错误: {e}")


def example_date_format_flexibility():
    """日期格式灵活性示例"""
    print("\n" + "=" * 60)
    print("日期格式灵活性示例")
    print("=" * 60)
    
    provider = QlibPostgresProvider()
    
    # 示例 1: 字符串格式
    print("\n示例 1: 字符串格式 (YYYY-MM-DD)")
    calendar1 = provider.calendar(
        start_time='2023-01-01',
        end_time='2023-01-31',
        freq='day'
    )
    print(f"✓ 获取到 {len(calendar1)} 个交易日")
    
    # 示例 2: datetime 对象
    print("\n示例 2: datetime 对象")
    calendar2 = provider.calendar(
        start_time=datetime(2023, 1, 1),
        end_time=datetime(2023, 1, 31),
        freq='day'
    )
    print(f"✓ 获取到 {len(calendar2)} 个交易日")
    
    # 验证两种方式返回相同结果
    if calendar1 == calendar2:
        print("✓ 两种日期格式返回相同结果")


if __name__ == '__main__':
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 58 + "║")
    print("║" + "  QlibPostgresProvider 使用示例".center(58) + "║")
    print("║" + "  快速模式：直连 alphadb，实时获取数据".center(58) + "║")
    print("║" + " " * 58 + "║")
    print("╚" + "=" * 58 + "╝")
    
    try:
        # 运行所有示例
        example_basic_usage()
        example_single_symbol()
        example_multiple_symbols()
        example_date_format_flexibility()
        example_error_handling()
        
        print("\n" + "=" * 60)
        print("所有示例运行完成！")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n✗ 运行示例时出错: {e}")
        import traceback
        traceback.print_exc()
