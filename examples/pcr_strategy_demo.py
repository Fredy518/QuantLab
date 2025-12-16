"""
PCR 策略演示脚本（示例）

注意：
- 该文件用于“研究工作区”的手工演示，不是 pytest 单元测试。
- 如需运行，请确保存在 `data/feature_store/weekly/pcr_weekly.csv` 及相应的指数价格数据来源。

运行方式：
python examples/pcr_strategy_demo.py
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from quantlab.strategy_lab.components.signals.sg_indicator import SG_Indicator
from quantlab.strategy_lab.strategies.timing_strategy import TimingStrategy


def main() -> int:
    data_file = Path("data/feature_store/weekly/pcr_weekly.csv")
    if not data_file.exists():
        print(f"数据文件不存在: {data_file}")
        print("请先准备数据，或调整 data_file 路径。")
        return 2

    df = pd.read_csv(data_file, index_col=0, nrows=1)
    available_columns = list(df.columns)
    print(f"可用列: {available_columns}")

    if "PCR_OI_ZScore" in available_columns:
        column = "PCR_OI_ZScore"
        buy_threshold = -0.5
        sell_threshold = 1.5
        print(f"使用 ZScore 列: {column}")
    elif "PCR_OI" in available_columns:
        column = "PCR_OI"
        buy_threshold = 1.2
        sell_threshold = 0.8
        print(f"使用原始值列: {column}")
        print("提示：如需使用 ZScore，请先生成标准化列。")
    else:
        print(f"未找到 PCR_OI 相关列。可用列: {available_columns}")
        return 2

    signal = SG_Indicator(
        indicator_file=str(data_file),
        column=column,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
        signal_type="contrarian",
        name="SG_PCR",
    )

    strategy = TimingStrategy(name="PCR_Strategy", signal=signal)

    try:
        price_path = Path("data/index_price.csv")
        if not price_path.exists():
            print(f"价格数据不存在: {price_path}")
            print("请准备 data/index_price.csv 或改写本脚本从 DB 加载。")
            return 2

        price_data = pd.read_csv(price_path, index_col=0, parse_dates=True)
        result = strategy.run_backtest(price_data=price_data, start_date="2015-03-01")
    except Exception as e:
        print(f"回测失败: {e}")
        return 1

    print(f"\n{'='*60}")
    print("策略回测结果: PCR Strategy")
    print(f"{'='*60}")
    print("\n绩效指标:")
    print(f"  总收益率:     {result.total_return:>10.2f}%")
    print(f"  年化收益率:   {result.annual_return:>10.2f}%")
    print(f"  夏普比率:     {result.sharpe_ratio:>10.2f}")
    print(f"  最大回撤:     {result.max_drawdown:>10.2f}%")
    print(f"  总交易次数:   {result.total_trades:>10d}")
    print(f"  结束时间:     {datetime.now().isoformat(timespec='seconds')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
