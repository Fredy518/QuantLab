"""
数据获取器子包

提供模块化的数据获取能力，从原有的 data_fetcher.py 重构而来。

使用方式
--------
1. 通过 FetcherRegistry 获取实例：
   
   >>> from data_infra.fetchers import FetcherRegistry
   >>> fetcher = FetcherRegistry.get("valuation")
   >>> df = fetcher.fetch("2020-01-01", "2024-01-01")

2. 批量执行所有获取器：
   
   >>> FetcherRegistry.run_all("2020-01-01", "2024-01-01", output_dir=Path("data"))

3. 直接实例化特定获取器：
   
   >>> from data_infra.fetchers import ValuationFetcher
   >>> fetcher = ValuationFetcher()
   >>> df = fetcher.fetch("2020-01-01", "2024-01-01")
"""

from .base import BaseFetcher, FetcherRegistry
from .valuation import ValuationFetcher
from .margin import MarginFetcher, MarginTurnoverFetcher
from .breadth import MarketBreadthFetcher, NewHighLowFetcher
from .flow import MoneyFlowFetcher
from .futures import FuturesBasisFetcher, MemberPositionFetcher
from .options import PCRFetcher
from .index import IndexBollSignalsFetcher, IndexMA120DistanceFetcher

__all__ = [
    # 基类
    "BaseFetcher",
    "FetcherRegistry",
    # 估值
    "ValuationFetcher",
    # 融资融券
    "MarginFetcher",
    "MarginTurnoverFetcher",
    # 市场宽度
    "MarketBreadthFetcher",
    "NewHighLowFetcher",
    # 资金流向
    "MoneyFlowFetcher",
    # 期货
    "FuturesBasisFetcher",
    "MemberPositionFetcher",
    # 期权
    "PCRFetcher",
    # 指数
    "IndexBollSignalsFetcher",
    "IndexMA120DistanceFetcher",
]
