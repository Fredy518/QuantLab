"""
动量因子（Momentum Factor）

本模块实现基于价格变化的动量因子。动量因子假设过去表现好的股票
在未来一段时间内仍会继续表现好。

运行方式：
python -m quantlab.alphas.momentum

参考文献：
- Jegadeesh & Titman (1993): "Returns to Buying Winners and Selling Losers"
"""

import pandas as pd
import numpy as np
from .metadata import AlphaMetadata


# 元数据定义
METADATA = AlphaMetadata(
    name="Momentum",
    description="动量因子：计算过去 N 个周期的收益率。基于动量效应假设，"
                "过去表现好的股票在未来一段时间内仍会继续表现好。",
    parameters={
        "periods": {
            "type": "int",
            "default": 20,
            "description": "计算周期（天数）。常用值：5, 10, 20, 60"
        },
        "lag": {
            "type": "int",
            "default": 1,
            "description": "滞后期数（天数）。用于避免短期反转效应。"
                          "例如 lag=1 表示使用 t-periods 到 t-1 的收益率"
        }
    },
    expected_ic_range=(0.01, 0.08),
    applicable_frequencies=["daily", "weekly"],
    reference="Jegadeesh & Titman (1993)",
    author="QuantLab",
    created_at="2024-01-15",
    tags=["momentum", "technical", "short-term"],
    notes="避免 lookahead bias：因子值在 t 时刻仅使用 t 及之前的数据。"
          "建议与其他因子组合使用以降低风险。"
)


def calculate_momentum(
    prices: pd.Series,
    periods: int = 20,
    lag: int = 1
) -> pd.Series:
    """
    计算动量因子
    
    动量因子 = (P_t-lag - P_t-lag-periods) / P_t-lag-periods
    
    即：计算从 t-lag-periods 到 t-lag 的收益率
    
    Args:
        prices: 价格序列（DatetimeIndex），通常为收盘价
        periods: 计算周期（天数），默认 20
        lag: 滞后期数（天数），默认 1。用于避免短期反转效应
        
    Returns:
        动量因子值序列（DatetimeIndex）
        
    Example:
        >>> import pandas as pd
        >>> prices = pd.Series([100, 101, 102, 103, 104], 
        ...                     index=pd.date_range('2024-01-01', periods=5))
        >>> momentum = calculate_momentum(prices, periods=2, lag=1)
        >>> print(momentum)
        2024-01-01         NaN
        2024-01-02         NaN
        2024-01-03         NaN
        2024-01-04    0.019804  # (102 - 100) / 100
        2024-01-05    0.009709  # (103 - 101) / 101
        dtype: float64
    """
    # 验证输入
    if periods <= 0:
        raise ValueError(f"periods 必须为正整数，当前值：{periods}")
    if lag < 0:
        raise ValueError(f"lag 必须为非负整数，当前值：{lag}")
    
    # 计算收益率
    # 使用 shift(lag) 获取 t-lag 时刻的价格
    # 使用 shift(lag + periods) 获取 t-lag-periods 时刻的价格
    price_t_lag = prices.shift(lag)
    price_t_lag_periods = prices.shift(lag + periods)
    
    # 计算动量：(P_t-lag - P_t-lag-periods) / P_t-lag-periods
    momentum = (price_t_lag - price_t_lag_periods) / price_t_lag_periods
    
    return momentum


def calculate_momentum_rank(
    prices: pd.DataFrame,
    periods: int = 20,
    lag: int = 1
) -> pd.DataFrame:
    """
    计算动量因子的排名版本
    
    对每个时刻的所有股票动量值进行排名，返回 0-1 之间的排名分数。
    
    Args:
        prices: 价格 DataFrame（MultiIndex: (date, symbol) 或 columns 为 symbol）
        periods: 计算周期（天数）
        lag: 滞后期数（天数）
        
    Returns:
        排名后的动量因子 DataFrame（0-1 之间）
        
    Example:
        >>> prices = pd.DataFrame({
        ...     'stock_a': [100, 101, 102, 103, 104],
        ...     'stock_b': [50, 51, 52, 53, 54]
        ... }, index=pd.date_range('2024-01-01', periods=5))
        >>> momentum_rank = calculate_momentum_rank(prices, periods=2, lag=1)
    """
    # 对每列（每只股票）计算动量
    momentum_df = prices.apply(
        lambda col: calculate_momentum(col, periods=periods, lag=lag)
    )
    
    # 对每行（每个时刻）进行排名
    # rank(method='average') 处理并列情况
    # pct=True 返回 0-1 之间的排名分数
    momentum_rank = momentum_df.rank(axis=1, pct=True)
    
    return momentum_rank


# 使用示例
if __name__ == "__main__":
    # 示例 1：单只股票的动量因子
    print("=" * 60)
    print("示例 1：单只股票的动量因子")
    print("=" * 60)
    
    # 生成示例数据
    dates = pd.date_range('2024-01-01', periods=30)
    prices = pd.Series(
        np.random.randn(30).cumsum() + 100,
        index=dates,
        name='close'
    )
    
    # 计算动量因子
    momentum_factor = calculate_momentum(prices, periods=5, lag=1)
    
    print("\n价格序列（前 10 行）:")
    print(prices.head(10))
    
    print("\n动量因子（前 10 行）:")
    print(momentum_factor.head(10))
    
    print("\n动量因子统计:")
    print(momentum_factor.describe())
    
    # 示例 2：多只股票的动量因子排名
    print("\n" + "=" * 60)
    print("示例 2：多只股票的动量因子排名")
    print("=" * 60)
    
    # 生成示例数据
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=20)
    prices_multi = pd.DataFrame({
        'stock_a': np.random.randn(20).cumsum() + 100,
        'stock_b': np.random.randn(20).cumsum() + 100,
        'stock_c': np.random.randn(20).cumsum() + 100,
    }, index=dates)
    
    # 计算排名后的动量因子
    momentum_rank = calculate_momentum_rank(prices_multi, periods=5, lag=1)
    
    print("\n价格 DataFrame（前 5 行）:")
    print(prices_multi.head())
    
    print("\n排名后的动量因子（后 5 行）:")
    print(momentum_rank.tail())
    
    print("\n元数据:")
    print(METADATA)
