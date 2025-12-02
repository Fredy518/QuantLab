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
from .margin import MarginFetcher, MarginTurnoverFetcher, MarginDetailFetcher
from .breadth import MarketBreadthFetcher, NewHighLowFetcher
from .flow import MoneyFlowFetcher
from .futures import FuturesBasisFetcher, MemberPositionFetcher, FuturesTop20PositionFetcher
from .options import PCRFetcher
from .index import IndexBollSignalsFetcher, IndexMA120DistanceFetcher
from .volatility import IndexVolatilityFetcher
from .style import StyleIndexReturnFetcher, StyleMomentumFetcher
from .industry import IndustryReturnFetcher, IndustryBreadthFetcher
from .etf import ETFFlowFetcher, ETFFlowMomentumFetcher
from .analyst import AnalystRevisionFetcher, ConsensusEPSFetcher, RatingMomentumFetcher
from .option_iv import OptionIVFetcher, IVTermStructureFetcher
from .index_fundamental import IndexFundamentalFetcher, IndexROEFetcher, IndexPEGFetcher

__all__ = [
    # 基类
    "BaseFetcher",
    "FetcherRegistry",
    # 估值
    "ValuationFetcher",
    # 融资融券
    "MarginFetcher",
    "MarginTurnoverFetcher",
    "MarginDetailFetcher",
    # 市场宽度
    "MarketBreadthFetcher",
    "NewHighLowFetcher",
    # 资金流向
    "MoneyFlowFetcher",
    # 期货
    "FuturesBasisFetcher",
    "MemberPositionFetcher",
    "FuturesTop20PositionFetcher",
    # 期权
    "PCRFetcher",
    # 指数
    "IndexBollSignalsFetcher",
    "IndexMA120DistanceFetcher",
    # 波动率
    "IndexVolatilityFetcher",
    # 风格指数
    "StyleIndexReturnFetcher",
    "StyleMomentumFetcher",
    # 行业指数
    "IndustryReturnFetcher",
    "IndustryBreadthFetcher",
    # ETF 资金流
    "ETFFlowFetcher",
    "ETFFlowMomentumFetcher",
    # 分析师预期 (Priority 2)
    "AnalystRevisionFetcher",
    "ConsensusEPSFetcher", 
    "RatingMomentumFetcher",
    # 期权隐含波动率 (Priority 2)
    "OptionIVFetcher",
    "IVTermStructureFetcher",
    # 指数基本面 (Priority 2)
    "IndexFundamentalFetcher",
    "IndexROEFetcher",
    "IndexPEGFetcher",
]
