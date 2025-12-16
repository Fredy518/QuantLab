"""
价值因子（Value Factor）

本模块实现基于基本面指标的价值因子。价值因子假设低估值的股票
（如低 P/E、低 P/B）在未来会有更好的表现。

运行方式：
python -m quantlab.alphas.value

参考文献：
- Fama & French (1992): "The Cross-Section of Expected Stock Returns"
- Graham & Dodd (1934): "Security Analysis"
"""

import pandas as pd
import numpy as np
from .metadata import AlphaMetadata


# 元数据定义
METADATA = AlphaMetadata(
    name="Value",
    description="价值因子：基于基本面指标（如 P/E、P/B、P/S）的价值评估。"
                "假设低估值的股票在未来会有更好的表现。",
    parameters={
        "metric": {
            "type": "str",
            "default": "pb",
            "description": "估值指标：pb (市净率), pe (市盈率), ps (市销率)"
        },
        "window": {
            "type": "int",
            "default": 20,
            "description": "计算窗口（天数）。用于平滑估值指标"
        }
    },
    expected_ic_range=(0.02, 0.10),
    applicable_frequencies=["daily", "weekly"],
    reference="Fama & French (1992)",
    author="QuantLab",
    created_at="2024-01-15",
    tags=["value", "fundamental", "long-term"],
    notes="避免 lookahead bias：因子值在 t 时刻仅使用 t 及之前的数据。"
          "需要基本面数据（市值、净资产、收入等）。"
          "建议与其他因子组合使用以降低风险。"
)


def calculate_pb_ratio(
    price: pd.Series,
    book_value: pd.Series,
    window: int = 20
) -> pd.Series:
    """
    计算市净率（Price-to-Book Ratio）
    
    市净率 = 股价 / 每股净资产
    
    低市净率通常表示股票被低估。
    
    Args:
        price: 股价序列（DatetimeIndex）
        book_value: 每股净资产序列（DatetimeIndex）
        window: 平滑窗口（天数），默认 20
        
    Returns:
        市净率序列（DatetimeIndex）
        
    Example:
        >>> price = pd.Series([100, 101, 102], 
        ...                    index=pd.date_range('2024-01-01', periods=3))
        >>> book_value = pd.Series([50, 50, 50],
        ...                        index=pd.date_range('2024-01-01', periods=3))
        >>> pb = calculate_pb_ratio(price, book_value)
        >>> print(pb)
        2024-01-01    2.0
        2024-01-02    2.02
        2024-01-03    2.04
        dtype: float64
    """
    # 验证输入
    if (book_value <= 0).any():
        raise ValueError("book_value 必须为正数")
    
    # 计算市净率
    pb_ratio = price / book_value
    
    # 使用滚动平均平滑
    pb_smoothed = pb_ratio.rolling(window=window, min_periods=1).mean()
    
    return pb_smoothed


def calculate_value_score(
    pb_ratio: pd.Series,
    pe_ratio: pd.Series = None,
    ps_ratio: pd.Series = None,
    weights: dict = None
) -> pd.Series:
    """
    计算综合价值评分
    
    将多个估值指标组合成单一价值评分。
    低评分表示股票被低估（更有价值）。
    
    Args:
        pb_ratio: 市净率序列
        pe_ratio: 市盈率序列（可选）
        ps_ratio: 市销率序列（可选）
        weights: 权重字典，格式为 {'pb': 0.5, 'pe': 0.3, 'ps': 0.2}
                如果为 None，则使用等权重
        
    Returns:
        价值评分序列（0-1 之间，低分表示更有价值）
        
    Example:
        >>> pb = pd.Series([2.0, 2.5, 3.0])
        >>> pe = pd.Series([15, 20, 25])
        >>> value_score = calculate_value_score(pb, pe_ratio=pe)
    """
    # 收集可用的指标
    metrics = {'pb': pb_ratio}
    if pe_ratio is not None:
        metrics['pe'] = pe_ratio
    if ps_ratio is not None:
        metrics['ps'] = ps_ratio
    
    # 设置默认权重
    if weights is None:
        n_metrics = len(metrics)
        weights = {key: 1.0 / n_metrics for key in metrics.keys()}
    
    # 验证权重
    if abs(sum(weights.values()) - 1.0) > 1e-6:
        raise ValueError(f"权重之和必须为 1，当前值：{sum(weights.values())}")
    
    # 对每个指标进行排名（0-1 之间）
    ranked_metrics = {}
    for key, metric in metrics.items():
        # 排名：低值得到低分（更有价值）
        ranked = metric.rank(pct=True)
        ranked_metrics[key] = ranked
    
    # 加权组合
    value_score = pd.Series(0.0, index=pb_ratio.index)
    for key, metric in ranked_metrics.items():
        value_score += weights[key] * metric
    
    return value_score


def calculate_value_factor(
    price: pd.Series,
    book_value: pd.Series,
    metric: str = "pb",
    window: int = 20
) -> pd.Series:
    """
    计算价值因子
    
    基于指定的估值指标计算价值因子。
    因子值越大通常表示股票越“便宜”（更有价值），例如使用 `1 / PB`。
    
    Args:
        price: 股价序列（DatetimeIndex）
        book_value: 每股净资产序列（DatetimeIndex）
        metric: 估值指标，默认 "pb"（市净率）
        window: 平滑窗口（天数），默认 20
        
    Returns:
        价值因子序列（DatetimeIndex）
        
    Example:
        >>> price = pd.Series([100, 101, 102, 103, 104],
        ...                    index=pd.date_range('2024-01-01', periods=5))
        >>> book_value = pd.Series([50, 50, 50, 50, 50],
        ...                        index=pd.date_range('2024-01-01', periods=5))
        >>> value_factor = calculate_value_factor(price, book_value, metric="pb")
    """
    if metric == "pb":
        # 计算市净率，然后反向（低市净率 = 高因子值）
        pb = calculate_pb_ratio(price, book_value, window=window)
        # 反向排名：低 P/B 得到高因子值
        value_factor = 1.0 / (pb + 1e-8)  # 加小值避免除以零
        return value_factor
    else:
        raise ValueError(f"不支持的指标：{metric}。支持的指标：pb")


def calculate_value_rank(
    prices: pd.DataFrame,
    book_values: pd.DataFrame,
    metric: str = "pb",
    window: int = 20
) -> pd.DataFrame:
    """
    计算价值因子的排名版本
    
    对每个时刻的所有股票价值因子进行排名，返回 0-1 之间的排名分数。
    
    Args:
        prices: 股价 DataFrame（columns 为 symbol）
        book_values: 每股净资产 DataFrame（columns 为 symbol）
        metric: 估值指标，默认 "pb"
        window: 平滑窗口（天数），默认 20
        
    Returns:
        排名后的价值因子 DataFrame（0-1 之间）
        
    Example:
        >>> prices = pd.DataFrame({
        ...     'stock_a': [100, 101, 102],
        ...     'stock_b': [50, 51, 52]
        ... }, index=pd.date_range('2024-01-01', periods=3))
        >>> book_values = pd.DataFrame({
        ...     'stock_a': [50, 50, 50],
        ...     'stock_b': [25, 25, 25]
        ... }, index=pd.date_range('2024-01-01', periods=3))
        >>> value_rank = calculate_value_rank(prices, book_values)
    """
    # 对每列（每只股票）计算价值因子
    value_factors = {}
    for symbol in prices.columns:
        value_factors[symbol] = calculate_value_factor(
            prices[symbol],
            book_values[symbol],
            metric=metric,
            window=window
        )
    
    value_df = pd.DataFrame(value_factors)
    
    # 对每行（每个时刻）进行排名
    value_rank = value_df.rank(axis=1, pct=True)
    
    return value_rank


# 使用示例
if __name__ == "__main__":
    # 示例 1：单只股票的市净率
    print("=" * 60)
    print("示例 1：单只股票的市净率")
    print("=" * 60)
    
    # 生成示例数据
    dates = pd.date_range('2024-01-01', periods=30)
    price = pd.Series(
        np.random.randn(30).cumsum() + 100,
        index=dates,
        name='price'
    )
    book_value = pd.Series(
        np.random.randn(30).cumsum() + 50,
        index=dates,
        name='book_value'
    )
    
    # 计算市净率
    pb = calculate_pb_ratio(price, book_value, window=5)
    
    print("\n股价序列（前 10 行）:")
    print(price.head(10))
    
    print("\n每股净资产序列（前 10 行）:")
    print(book_value.head(10))
    
    print("\n市净率（前 10 行）:")
    print(pb.head(10))
    
    # 示例 2：价值因子
    print("\n" + "=" * 60)
    print("示例 2：价值因子")
    print("=" * 60)
    
    value_factor = calculate_value_factor(price, book_value, metric="pb", window=5)
    
    print("\n价值因子（前 10 行）:")
    print(value_factor.head(10))
    
    print("\n价值因子统计:")
    print(value_factor.describe())
    
    # 示例 3：多只股票的价值因子排名
    print("\n" + "=" * 60)
    print("示例 3：多只股票的价值因子排名")
    print("=" * 60)
    
    # 生成示例数据
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=20)
    prices_multi = pd.DataFrame({
        'stock_a': np.random.randn(20).cumsum() + 100,
        'stock_b': np.random.randn(20).cumsum() + 100,
        'stock_c': np.random.randn(20).cumsum() + 100,
    }, index=dates)
    
    book_values_multi = pd.DataFrame({
        'stock_a': np.random.randn(20).cumsum() + 50,
        'stock_b': np.random.randn(20).cumsum() + 50,
        'stock_c': np.random.randn(20).cumsum() + 50,
    }, index=dates)
    
    # 计算排名后的价值因子
    value_rank = calculate_value_rank(prices_multi, book_values_multi, window=5)
    
    print("\n股价 DataFrame（前 5 行）:")
    print(prices_multi.head())
    
    print("\n排名后的价值因子（前 5 行）:")
    print(value_rank.head())
    
    print("\n元数据:")
    print(METADATA)
