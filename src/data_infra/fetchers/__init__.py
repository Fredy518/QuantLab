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

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.fetchers.valuation import ValuationFetcher
from data_infra.fetchers.margin import MarginFetcher, MarginTurnoverFetcher, MarginDetailFetcher
from data_infra.fetchers.breadth import MarketBreadthFetcher, NewHighLowFetcher
from data_infra.fetchers.flow import MoneyFlowFetcher
from data_infra.fetchers.futures import (
    FuturesBasisFetcher,
    MemberPositionFetcher,
    FuturesTop20PositionFetcher,
    FuturesBasisAccelerationFetcher,
    FuturesPositionAdvancedFetcher,
)
from data_infra.fetchers.options import PCRFetcher
from data_infra.fetchers.index import IndexBollSignalsFetcher, IndexMA120DistanceFetcher
from data_infra.fetchers.volatility import IndexVolatilityFetcher, VolatilityAccelerationFetcher
from data_infra.fetchers.style import StyleIndexReturnFetcher, StyleMomentumFetcher, StyleAccelerationFetcher
from data_infra.fetchers.industry import IndustryReturnFetcher, IndustryBreadthFetcher, MarketIndustryFlowFetcher
from data_infra.fetchers.etf import ETFFlowFetcher, ETFFlowMomentumFetcher
from data_infra.fetchers.analyst import AnalystRevisionFetcher, ConsensusEPSFetcher, RatingMomentumFetcher
from data_infra.fetchers.option_iv import OptionIVFetcher, IVTermStructureFetcher
from data_infra.fetchers.index_fundamental import IndexFundamentalFetcher, IndexROEFetcher, IndexPEGFetcher

# 新增：基于 tushare.index_factor_pro 的指数因子
from data_infra.fetchers.index_factor_pro import (
    IndexFactorProFetcher,
    IndexTrendFeaturesFetcher,
    IndexMomentumFeaturesFetcher,
    IndexVolatilityFeaturesFetcher,
    IndexSentimentFeaturesFetcher,
    IndexDivergenceFeaturesFetcher,
    IndexAccelerationFeaturesFetcher,
)

# 新增：基于 tushare.stock_factor_pro 的市场截面聚合特征
from data_infra.fetchers.market_cross_section import (
    MarketReturnDistributionFetcher,
    MarketValuationDistributionFetcher,
    MarketTurnoverDistributionFetcher,
    MarketMomentumDistributionFetcher,
    MarketSizeDispersionFetcher,
    MarketVolatilityDistributionFetcher,
)

# 市场技术特征（动量、波动、成交活跃度、价量背离）
from data_infra.fetchers.market_technical import MarketTechnicalFetcher

# 涨跌停行为特征（短线情绪：连板、炸板、封板时间）
from data_infra.fetchers.limit_features import (
    LimitUpDownFeaturesFetcher,
    LimitIndustryDistributionFetcher,
)

# 新增：宏观利率
from data_infra.fetchers.macro_rate import (
    MacroBondRateFetcher,
    MacroRatePercentileFetcher,
)



# 风险偏好代理（边缘市场资金流向：可转债、ST、北交所、微盘股）
from data_infra.fetchers.risk_appetite import (
    ConvertibleBondRiskAppetiteFetcher,
    STStockRiskAppetiteFetcher,
    BSERiskAppetiteFetcher,
    MicroCapRiskAppetiteFetcher,
    RiskAppetiteCompositeFetcher,
)

# 新增：龙虎榜特征（机构净买入、游资活跃度）
from data_infra.fetchers.dragon_tiger import (
    DragonTigerFetcher,
    DragonTigerInstFetcher,
)



# 新增：大宗交易特征（折溢价、机构动向）
from data_infra.fetchers.blocktrade import BlockTradeFetcher

# 新增：国际指数（外围市场风险偏好）
from data_infra.fetchers.global_index import (
    GlobalIndexFetcher,
    GlobalIndexMomentumFetcher,
    GlobalRiskSentimentFetcher,
    OvernightReturnFetcher,
)

# 新增：RSRS 择时指标
from data_infra.fetchers.rsrs import RSRSFetcher, RSRSSignalFetcher

# 新增：周频版本（稀疏事件数据）
from data_infra.fetchers.analyst_weekly import AnalystRevisionWeeklyFetcher
from data_infra.fetchers.dragon_tiger_weekly import DragonTigerWeeklyFetcher, DragonTigerInstWeeklyFetcher
from data_infra.fetchers.blocktrade_weekly import BlockTradeWeeklyFetcher
from data_infra.fetchers.repurchase_weekly import RepurchaseWeeklyFetcher
from data_infra.fetchers.holdertrade_weekly import HolderTradeWeeklyFetcher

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
    "FuturesBasisAccelerationFetcher",
    "FuturesPositionAdvancedFetcher",
    # 期权
    "PCRFetcher",
    # 指数
    "IndexBollSignalsFetcher",
    "IndexMA120DistanceFetcher",
    # 波动率
    "IndexVolatilityFetcher",
    "VolatilityAccelerationFetcher",
    # 风格指数
    "StyleIndexReturnFetcher",
    "StyleMomentumFetcher",
    "StyleAccelerationFetcher",
    # 行业指数
    "IndustryReturnFetcher",
    "IndustryBreadthFetcher",
    "MarketIndustryFlowFetcher",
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
    # 新增：指数因子专业版 (index_factor_pro)
    "IndexFactorProFetcher",
    "IndexTrendFeaturesFetcher",
    "IndexMomentumFeaturesFetcher",
    "IndexVolatilityFeaturesFetcher",
    "IndexSentimentFeaturesFetcher",
    "IndexDivergenceFeaturesFetcher",
    "IndexAccelerationFeaturesFetcher",
    # 新增：市场截面聚合特征 (stock_factor_pro)
    "MarketReturnDistributionFetcher",
    "MarketValuationDistributionFetcher",
    "MarketTurnoverDistributionFetcher",
    "MarketMomentumDistributionFetcher",
    "MarketSizeDispersionFetcher",
    "MarketVolatilityDistributionFetcher",
    # 市场技术特征
    "MarketTechnicalFetcher",
    # 涨跌停行为特征（短线情绪）
    "LimitUpDownFeaturesFetcher",
    "LimitIndustryDistributionFetcher",
    # 新增：宏观利率
    "MacroBondRateFetcher",
    "MacroRatePercentileFetcher",

    # 风险偏好代理（边缘市场资金流向）
    "ConvertibleBondRiskAppetiteFetcher",
    "STStockRiskAppetiteFetcher",
    "BSERiskAppetiteFetcher",
    "MicroCapRiskAppetiteFetcher",
    "RiskAppetiteCompositeFetcher",
    # 龙虎榜特征
    "DragonTigerFetcher",
    "DragonTigerInstFetcher",

    # 大宗交易特征
    "BlockTradeFetcher",
    # 国际指数（外围市场风险偏好）
    "GlobalIndexFetcher",
    "GlobalIndexMomentumFetcher",
    "GlobalRiskSentimentFetcher",
    "OvernightReturnFetcher",
    # RSRS 择时指标
    "RSRSFetcher",
    "RSRSSignalFetcher",
    # 周频版本（稀疏事件数据）
    "AnalystRevisionWeeklyFetcher",
    "DragonTigerWeeklyFetcher",
    "DragonTigerInstWeeklyFetcher",
    "BlockTradeWeeklyFetcher",
    "RepurchaseWeeklyFetcher",
    "HolderTradeWeeklyFetcher",
]
