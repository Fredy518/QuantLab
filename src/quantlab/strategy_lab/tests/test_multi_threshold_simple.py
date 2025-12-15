"""简单测试：多阈值仓位管理"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

print("开始测试...")

try:
    from quantlab.strategy_lab.components.money_managers.mm_position import MM_MultiThreshold
    print("✓ 导入成功")
except Exception as e:
    print(f"✗ 导入失败: {e}")
    sys.exit(1)

try:
    import pandas as pd
    df = pd.read_csv('data/feature_store/weekly/pcr_weekly.csv', index_col=0, nrows=1)
    print(f"✓ 数据文件读取成功，列: {list(df.columns)}")
except Exception as e:
    print(f"✗ 数据文件读取失败: {e}")
    sys.exit(1)

try:
    mm = MM_MultiThreshold(
        indicator_file='data/feature_store/weekly/pcr_weekly.csv',
        column='PCR_OI',
        thresholds=[1.5, 1.0, 0.8],
        positions=[0.8, 0.6, 0.4, 0.3],
        signal_type='contrarian',
        name='MM_PCR'
    )
    print("✓ 多阈值仓位管理组件创建成功")
except Exception as e:
    print(f"✗ 组件创建失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy
    strategy = TimingStrategy(name='Test', money_manager=mm)
    print("✓ 策略创建成功")
except Exception as e:
    print(f"✗ 策略创建失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n所有测试通过！")
