# 设计文档：均值回归策略

## 概述

本系统实现一个基于均值回归的A股选股策略，通过识别超跌股票并利用LightGBM多因子模型进行排序选股。策略采用TopK-NDrop调仓机制，实现低换手率和高风险调整收益。

### 关键设计决策

1. **低换手率设计**：TopK=8, NDrop=1，每日仅调仓1只股票，最小化交易成本
2. **两阶段筛选**：先用均值偏离因子筛选1000只候选股，再用波动率过滤剔除极端值
3. **多因子模型**：使用LightGBM对候选池进行截面排序，预测次日收益
4. **系统性风控**：基于中证1000指数15日跌幅触发清仓机制，规避暴跌风险
5. **复用基础设施**：最大化复用QuantLab的DataRegistry、ml_models、validation组件

### 预期表现

基于策略描述的历史回测表现：
- 总收益：195.32%
- 年化收益：80.83%
- 最大回撤：24%
- 信息比率：2.827
- 夏普比率：2.112
- 胜率：55.7%
- 盈亏比：2.062

## 架构

### 系统架构图

```text
┌─────────────────────────────────────────────────────────────────┐
│                     配置层                                       │
│  configs/strategy/mean_reversion.yaml                           │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ 策略配置: TopK, NDrop, 候选池大小, 风控参数          │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   数据层 (复用 DataRegistry)                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ 市场数据     │───▶│ 因子数据     │───▶│ 指数数据     │      │
│  │ 加载器       │    │ 加载器       │    │ (中证1000)   │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   股票选择层                                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ 股票池       │───▶│ 均值回归     │───▶│ 波动率       │      │
│  │ 构建器       │    │ 选择器       │    │ 过滤器       │      │
│  │              │    │              │    │              │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
│         │                    │                    │             │
│         └────────────────────┴────────────────────┘             │
│                              │                                  │
│                              ▼                                  │
│                    候选池 (1000只股票)                          │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   特征工程层                                     │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ 特征构建器                                            │      │
│  │ ├─ 均值回归因子                                      │      │
│  │ ├─ 波动率特征                                        │      │
│  │ ├─ 动量特征 (5日, 10日, 20日)                        │      │
│  │ ├─ 量价特征                                          │      │
│  │ └─ Alpha158 因子                                     │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   模型层 (复用 ml_models)                        │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ LightGBM回归模型                                      │      │
│  │ ├─ 训练: 时间序列交叉验证                            │      │
│  │ ├─ 预测: 次日收益                                    │      │
│  │ └─ 输出: 用于排序的因子得分                          │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   组合管理层                                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ 风险         │───▶│ TopK-NDrop   │───▶│ 仓位         │      │
│  │ 控制器       │    │ 调仓器       │    │ 管理器       │      │
│  │ (中证1000)   │    │              │    │              │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   回测与评估层                                   │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ 回测器       │───▶│ 绩效         │───▶│ 信号         │      │
│  │ (含交易成本) │    │ 评估器       │    │ 生成器       │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
```

### 目录结构

```text
strategy_lab_hky/
├── mean_reversion/                  # 新增子包
│   ├── __init__.py
│   ├── universe_builder.py          # 股票池构建
│   ├── mean_reversion_selector.py   # 均值偏离选择器
│   ├── volatility_filter.py         # 波动率筛选器
│   ├── feature_constructor.py       # 特征构建
│   ├── topk_ndrop_rebalancer.py     # TopK-NDrop调仓逻辑
│   ├── risk_controller.py           # 中证1000风控
│   ├── portfolio_manager.py         # 组合管理
│   ├── backtester.py                # 回测引擎
│   ├── performance_evaluator.py     # 绩效评估
│   └── signal_generator.py          # 信号生成
├── configs/
│   └── strategy/
│       └── mean_reversion.yaml      # 策略配置
└── runners/
    └── run_mean_reversion.py        # 策略运行器
```

### 与现有基础设施的集成

| 组件 | 复用方式 | 说明 |
|------|---------|------|
| DataRegistry | 直接复用 | 获取行情数据、因子数据 |
| LGBMRegressorModel | 直接复用 | ml_models 中的 LightGBM 模型 |
| Alpha158 因子 | 直接复用 | 现有因子库 |
| 序列化器 | 直接复用 | 模型和结果序列化 |
| 验证模块 | 扩展 | 新增策略特定的验证指标 |


## 组件和接口

### 1. UniverseBuilder (新建: `mean_reversion/universe_builder.py`)

负责构建基础股票池，过滤高风险股票。

```python
from typing import List, Set
from datetime import date
import pandas as pd

class UniverseBuilder:
    """股票池构建器"""
    
    def __init__(self):
        self.st_pattern = r'ST|\\*ST'
        self.chinext_prefix = '300'
        self.star_prefix = '688'
    
    def build_universe(
        self,
        trade_date: date,
        market_data: pd.DataFrame
    ) -> List[str]:
        """
        构建指定日期的股票池
        
        Args:
            trade_date: 交易日期
            market_data: 市场数据，包含 stock_code, name, status, 
                        limit_up, limit_down, list_date
        
        Returns:
            有效股票代码列表
        """
        pass
    
    def _is_st_stock(self, stock_name: str) -> bool:
        """判断是否为ST股"""
        pass
    
    def _is_chinext(self, stock_code: str) -> bool:
        """判断是否为创业板"""
        pass
    
    def _is_star_market(self, stock_code: str) -> bool:
        """判断是否为科创板"""
        pass
    
    def _is_limit_stock(self, row: pd.Series) -> bool:
        """判断是否涨跌停"""
        pass
    
    def _has_sufficient_history(
        self,
        stock_code: str,
        trade_date: date,
        min_days: int = 60
    ) -> bool:
        """判断是否有足够的历史数据"""
        pass
```

### 2. MeanReversionSelector (新建: `mean_reversion/mean_reversion_selector.py`)

计算均值偏离因子并选择候选股票池。

```python
from typing import List, Tuple
import pandas as pd
import numpy as np

class MeanReversionSelector:
    """均值回归选择器"""
    
    def __init__(
        self,
        ma_period: int = 20,
        candidate_size: int = 1000
    ):
        self.ma_period = ma_period
        self.candidate_size = candidate_size
    
    def calculate_mean_reversion_factor(
        self,
        price_data: pd.DataFrame
    ) -> pd.Series:
        """
        计算均值偏离因子
        
        Args:
            price_data: 价格数据，MultiIndex (trade_date, stock_code)
        
        Returns:
            均值偏离因子 = (close - MA20) / MA20
        """
        pass
    
    def select_candidates(
        self,
        universe: List[str],
        mean_reversion_factor: pd.Series,
        trade_date: date
    ) -> Tuple[List[str], pd.Series]:
        """
        选择候选股票池
        
        选择均值偏离度最负的 candidate_size 只股票
        
        Returns:
            (候选股票列表, 对应的因子值)
        """
        pass
```

### 3. VolatilityFilter (新建: `mean_reversion/volatility_filter.py`)

过滤极端波动率股票。

```python
from typing import List, Tuple
import pandas as pd
import numpy as np

class VolatilityFilter:
    """波动率筛选器"""
    
    def __init__(
        self,
        volatility_window: int = 20,
        lower_percentile: float = 1.0,
        upper_percentile: float = 99.0
    ):
        self.volatility_window = volatility_window
        self.lower_percentile = lower_percentile
        self.upper_percentile = upper_percentile
    
    def calculate_volatility(
        self,
        return_data: pd.DataFrame
    ) -> pd.Series:
        """
        计算滚动波动率
        
        Args:
            return_data: 收益率数据，MultiIndex (trade_date, stock_code)
        
        Returns:
            20日滚动标准差
        """
        pass
    
    def filter_by_volatility(
        self,
        candidates: List[str],
        volatility: pd.Series,
        trade_date: date
    ) -> List[str]:
        """
        过滤极端波动率股票
        
        剔除波动率在 1% 和 99% 分位数之外的股票
        
        Returns:
            过滤后的股票列表
        """
        pass
```

### 4. FeatureConstructor (新建: `mean_reversion/feature_constructor.py`)

构建多因子特征矩阵。

```python
from typing import List, Dict
import pandas as pd
import numpy as np

class FeatureConstructor:
    """特征构建器"""
    
    def __init__(
        self,
        include_alpha158: bool = True,
        missing_threshold: float = 0.3
    ):
        self.include_alpha158 = include_alpha158
        self.missing_threshold = missing_threshold
    
    def construct_features(
        self,
        stock_pool: List[str],
        trade_date: date,
        market_data: pd.DataFrame,
        factor_data: pd.DataFrame
    ) -> pd.DataFrame:
        """
        构建特征矩阵
        
        Args:
            stock_pool: 股票池
            trade_date: 交易日期
            market_data: 行情数据
            factor_data: 因子数据
        
        Returns:
            特征矩阵，index=stock_code, columns=features
        """
        pass
    
    def _add_mean_reversion_features(
        self,
        features: pd.DataFrame,
        market_data: pd.DataFrame
    ) -> pd.DataFrame:
        """添加均值偏离特征"""
        pass
    
    def _add_volatility_features(
        self,
        features: pd.DataFrame,
        market_data: pd.DataFrame
    ) -> pd.DataFrame:
        """添加波动率特征"""
        pass
    
    def _add_momentum_features(
        self,
        features: pd.DataFrame,
        market_data: pd.DataFrame
    ) -> pd.DataFrame:
        """添加动量特征 (5d, 10d, 20d returns)"""
        pass
    
    def _add_volume_price_features(
        self,
        features: pd.DataFrame,
        market_data: pd.DataFrame
    ) -> pd.DataFrame:
        """添加量价特征 (volume_ratio, turnover, vwap_deviation)"""
        pass
    
    def _add_alpha158_features(
        self,
        features: pd.DataFrame,
        factor_data: pd.DataFrame
    ) -> pd.DataFrame:
        """添加 Alpha158 因子"""
        pass
    
    def _filter_features_by_missing_rate(
        self,
        features: pd.DataFrame
    ) -> pd.DataFrame:
        """过滤缺失率过高的特征"""
        pass
```


### 5. TopKNDropRebalancer (新建: `mean_reversion/topk_ndrop_rebalancer.py`)

实现TopK-NDrop调仓逻辑。

```python
from typing import List, Dict, Tuple
from dataclasses import dataclass
import pandas as pd

@dataclass
class RebalanceAction:
    """调仓动作"""
    to_sell: List[str]  # 卖出股票列表
    to_buy: List[str]   # 买入股票列表
    target_weights: Dict[str, float]  # 目标权重

class TopKNDropRebalancer:
    """TopK-NDrop 调仓器"""
    
    def __init__(
        self,
        top_k: int = 8,
        n_drop: int = 1
    ):
        self.top_k = top_k
        self.n_drop = n_drop
        self.current_holdings: List[str] = []
    
    def rebalance(
        self,
        factor_scores: pd.Series,  # stock_code -> score
        forced_sell: List[str] = None
    ) -> RebalanceAction:
        """
        执行调仓
        
        Args:
            factor_scores: 因子得分，index=stock_code
            forced_sell: 强制卖出列表（如股票退市、ST等）
        
        Returns:
            调仓动作
        """
        pass
    
    def _initial_selection(
        self,
        factor_scores: pd.Series
    ) -> RebalanceAction:
        """首次建仓：选择得分最高的 top_k 只股票"""
        pass
    
    def _incremental_rebalance(
        self,
        factor_scores: pd.Series,
        forced_sell: List[str]
    ) -> RebalanceAction:
        """
        增量调仓
        
        1. 处理强制卖出
        2. 对当前持仓按因子得分排序
        3. 卖出得分最低的 n_drop 只
        4. 买入非持仓中得分最高的 n_drop 只
        """
        pass
    
    def _calculate_target_weights(
        self,
        holdings: List[str]
    ) -> Dict[str, float]:
        """计算目标权重（等权）"""
        return {stock: 1.0 / len(holdings) for stock in holdings}
    
    def update_holdings(self, new_holdings: List[str]):
        """更新当前持仓"""
        self.current_holdings = new_holdings
```

### 6. RiskController (新建: `mean_reversion/risk_controller.py`)

基于中证1000指数的系统性风控。

```python
from typing import Optional
from datetime import date, timedelta
import pandas as pd

class RiskController:
    """风险控制器"""
    
    def __init__(
        self,
        lookback_days: int = 15,
        clearance_threshold: float = -0.12,
        clearance_duration: int = 1
    ):
        self.lookback_days = lookback_days
        self.clearance_threshold = clearance_threshold
        self.clearance_duration = clearance_duration
        self.clearance_end_date: Optional[date] = None
    
    def check_risk_condition(
        self,
        trade_date: date,
        csi1000_data: pd.DataFrame
    ) -> bool:
        """
        检查风险条件
        
        Args:
            trade_date: 当前交易日
            csi1000_data: 中证1000指数数据，包含 trade_date, close
        
        Returns:
            True 表示触发清仓，False 表示正常
        """
        pass
    
    def _calculate_return(
        self,
        csi1000_data: pd.DataFrame,
        trade_date: date
    ) -> Optional[float]:
        """
        计算 lookback_days 日收益率
        
        Returns:
            (close_t - close_{t-lookback_days}) / close_{t-lookback_days}
        """
        pass
    
    def is_in_clearance_period(self, trade_date: date) -> bool:
        """判断是否在清仓期内"""
        if self.clearance_end_date is None:
            return False
        return trade_date <= self.clearance_end_date
    
    def trigger_clearance(self, trade_date: date):
        """触发清仓"""
        self.clearance_end_date = trade_date + timedelta(days=self.clearance_duration)
```

### 7. PortfolioManager (新建: `mean_reversion/portfolio_manager.py`)

组合管理器，整合调仓和风控逻辑。

```python
from typing import Dict, List
from datetime import date
import pandas as pd

from .topk_ndrop_rebalancer import TopKNDropRebalancer, RebalanceAction
from .risk_controller import RiskController

class PortfolioManager:
    """组合管理器"""
    
    def __init__(
        self,
        rebalancer: TopKNDropRebalancer,
        risk_controller: RiskController
    ):
        self.rebalancer = rebalancer
        self.risk_controller = risk_controller
        self.current_positions: Dict[str, float] = {}  # stock_code -> weight
    
    def execute_daily_rebalance(
        self,
        trade_date: date,
        factor_scores: pd.Series,
        csi1000_data: pd.DataFrame,
        forced_sell: List[str] = None
    ) -> RebalanceAction:
        """
        执行每日调仓
        
        流程：
        1. 检查风控条件
        2. 如果触发清仓，卖出所有持仓
        3. 如果在清仓期，不进行任何操作
        4. 否则，执行正常的 TopK-NDrop 调仓
        
        Returns:
            调仓动作
        """
        pass
    
    def update_positions(self, action: RebalanceAction):
        """更新持仓"""
        self.current_positions = action.target_weights
        self.rebalancer.update_holdings(list(action.target_weights.keys()))
```

### 8. Backtester (新建: `mean_reversion/backtester.py`)

回测引擎，模拟真实交易。

```python
from typing import Dict, List, Tuple
from dataclasses import dataclass
from datetime import date
import pandas as pd
import numpy as np

@dataclass
class TradeRecord:
    """交易记录"""
    trade_date: date
    stock_code: str
    action: str  # 'buy' or 'sell'
    price: float
    shares: float
    amount: float
    commission: float
    stamp_tax: float
    slippage: float

@dataclass
class BacktestConfig:
    """回测配置"""
    initial_capital: float = 1_000_000.0
    commission_rate: float = 0.0003
    stamp_tax_rate: float = 0.001
    slippage_rate: float = 0.001

class Backtester:
    """回测引擎"""
    
    def __init__(self, config: BacktestConfig):
        self.config = config
        self.cash = config.initial_capital
        self.positions: Dict[str, float] = {}  # stock_code -> shares
        self.portfolio_value_history: List[Tuple[date, float]] = []
        self.trade_records: List[TradeRecord] = []
    
    def run_backtest(
        self,
        start_date: date,
        end_date: date,
        portfolio_manager: 'PortfolioManager',
        market_data: pd.DataFrame,
        factor_scores_history: pd.DataFrame,
        csi1000_data: pd.DataFrame
    ) -> pd.DataFrame:
        """
        运行回测
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            portfolio_manager: 组合管理器
            market_data: 市场数据
            factor_scores_history: 历史因子得分
            csi1000_data: 中证1000数据
        
        Returns:
            每日组合价值 DataFrame
        """
        pass
    
    def _execute_trades(
        self,
        trade_date: date,
        action: RebalanceAction,
        market_data: pd.DataFrame
    ) -> bool:
        """
        执行交易
        
        使用次日开盘价执行
        
        Returns:
            是否成功执行
        """
        pass
    
    def _calculate_portfolio_value(
        self,
        trade_date: date,
        market_data: pd.DataFrame
    ) -> float:
        """计算组合市值（使用收盘价）"""
        pass
    
    def _calculate_transaction_cost(
        self,
        action: str,
        amount: float
    ) -> Tuple[float, float, float]:
        """
        计算交易成本
        
        Returns:
            (commission, stamp_tax, slippage)
        """
        pass
```


### 9. PerformanceEvaluator (新建: `mean_reversion/performance_evaluator.py`)

绩效评估器，计算全面的风险调整收益指标。

```python
from typing import Dict, Tuple
from dataclasses import dataclass
import pandas as pd
import numpy as np

@dataclass
class PerformanceMetrics:
    """绩效指标"""
    # 收益指标
    total_return: float
    annualized_return: float
    cagr: float
    
    # 风险指标
    max_drawdown: float
    volatility: float
    downside_deviation: float
    
    # 风险调整指标
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    information_ratio: float
    
    # 相对指标
    alpha: float
    beta: float
    
    # 交易指标
    win_rate: float
    profit_loss_ratio: float
    avg_daily_turnover: float
    
    # 超额收益
    excess_return: float

class PerformanceEvaluator:
    """绩效评估器"""
    
    def __init__(
        self,
        risk_free_rate: float = 0.03,
        trading_days_per_year: int = 252
    ):
        self.risk_free_rate = risk_free_rate
        self.trading_days_per_year = trading_days_per_year
    
    def evaluate(
        self,
        portfolio_values: pd.Series,  # index=trade_date
        benchmark_values: pd.Series,  # CSI1000
        trade_records: List['TradeRecord']
    ) -> PerformanceMetrics:
        """
        评估策略绩效
        
        Returns:
            完整的绩效指标
        """
        pass
    
    def _calculate_returns(
        self,
        values: pd.Series
    ) -> pd.Series:
        """计算日收益率"""
        return values.pct_change().fillna(0)
    
    def _calculate_total_return(
        self,
        values: pd.Series
    ) -> float:
        """计算总收益"""
        return (values.iloc[-1] / values.iloc[0]) - 1
    
    def _calculate_annualized_return(
        self,
        total_return: float,
        n_days: int
    ) -> float:
        """计算年化收益"""
        years = n_days / self.trading_days_per_year
        return (1 + total_return) ** (1 / years) - 1
    
    def _calculate_max_drawdown(
        self,
        values: pd.Series
    ) -> float:
        """计算最大回撤"""
        cummax = values.cummax()
        drawdown = (values - cummax) / cummax
        return drawdown.min()
    
    def _calculate_sharpe_ratio(
        self,
        returns: pd.Series
    ) -> float:
        """计算夏普比率"""
        excess_returns = returns - self.risk_free_rate / self.trading_days_per_year
        return np.sqrt(self.trading_days_per_year) * excess_returns.mean() / returns.std()
    
    def _calculate_sortino_ratio(
        self,
        returns: pd.Series
    ) -> float:
        """计算索提诺比率"""
        excess_returns = returns - self.risk_free_rate / self.trading_days_per_year
        downside_returns = returns[returns < 0]
        downside_std = downside_returns.std()
        return np.sqrt(self.trading_days_per_year) * excess_returns.mean() / downside_std
    
    def _calculate_information_ratio(
        self,
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series
    ) -> float:
        """计算信息比率"""
        excess_returns = strategy_returns - benchmark_returns
        tracking_error = excess_returns.std()
        return np.sqrt(self.trading_days_per_year) * excess_returns.mean() / tracking_error
    
    def _calculate_alpha_beta(
        self,
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series
    ) -> Tuple[float, float]:
        """计算 alpha 和 beta"""
        covariance = np.cov(strategy_returns, benchmark_returns)[0, 1]
        benchmark_variance = benchmark_returns.var()
        beta = covariance / benchmark_variance
        
        strategy_mean = strategy_returns.mean() * self.trading_days_per_year
        benchmark_mean = benchmark_returns.mean() * self.trading_days_per_year
        alpha = strategy_mean - beta * benchmark_mean
        
        return alpha, beta
    
    def _calculate_win_rate(
        self,
        returns: pd.Series
    ) -> float:
        """计算胜率"""
        return (returns > 0).sum() / len(returns)
    
    def _calculate_profit_loss_ratio(
        self,
        returns: pd.Series
    ) -> float:
        """计算盈亏比"""
        wins = returns[returns > 0]
        losses = returns[returns < 0]
        if len(losses) == 0:
            return np.inf
        return wins.mean() / abs(losses.mean())
```

### 10. SignalGenerator (新建: `mean_reversion/signal_generator.py`)

生成每日交易信号文件。

```python
from typing import Dict, List
from datetime import date
import json
from dataclasses import dataclass, asdict

@dataclass
class StockSignal:
    """股票信号"""
    stock_code: str
    stock_name: str
    factor_score: float
    target_weight: float

@dataclass
class DailySignal:
    """每日信号"""
    trade_date: str
    risk_status: str  # 'normal' or 'clearance'
    to_buy: List[StockSignal]
    to_sell: List[StockSignal]
    current_holdings: List[StockSignal]
    portfolio_stats: Dict

class SignalGenerator:
    """信号生成器"""
    
    def generate_signal(
        self,
        trade_date: date,
        rebalance_action: 'RebalanceAction',
        factor_scores: pd.Series,
        stock_names: Dict[str, str],
        risk_status: str,
        portfolio_stats: Dict
    ) -> DailySignal:
        """
        生成每日信号
        
        Args:
            trade_date: 交易日期
            rebalance_action: 调仓动作
            factor_scores: 因子得分
            stock_names: 股票名称映射
            risk_status: 风险状态
            portfolio_stats: 组合统计信息
        
        Returns:
            每日信号对象
        """
        pass
    
    def save_signal(
        self,
        signal: DailySignal,
        output_dir: str
    ):
        """
        保存信号到 JSON 文件
        
        文件名格式: signal_table_meanreverse_{date}.json
        """
        pass
    
    def _validate_weights(
        self,
        target_weights: Dict[str, float]
    ) -> bool:
        """验证权重总和为 1.0（或 0.0 在清仓模式）"""
        total = sum(target_weights.values())
        return abs(total - 1.0) < 1e-6 or abs(total) < 1e-6
```

## 数据模型

### 配置模式 (mean_reversion.yaml)

```yaml
# 策略参数
strategy:
  name: mean_reversion
  top_k: 8
  n_drop: 1
  candidate_pool_size: 1000

# 均值回归参数
mean_reversion:
  ma_period: 20

# 波动率筛选参数
volatility_filter:
  window: 20
  lower_percentile: 1.0
  upper_percentile: 99.0

# 风控参数
risk_control:
  index: CSI1000
  lookback_days: 15
  clearance_threshold: -0.12
  clearance_duration: 1

# 特征工程参数
features:
  include_alpha158: true
  missing_threshold: 0.3
  momentum_periods: [5, 10, 20]

# 模型参数
model:
  type: lightgbm
  hyperparams:
    num_leaves: 31
    learning_rate: 0.05
    n_estimators: 100
    max_depth: -1
    min_child_samples: 20
  cv_n_splits: 5
  cv_strategy: expanding

# 回测参数
backtest:
  initial_capital: 1000000.0
  commission_rate: 0.0003
  stamp_tax_rate: 0.001
  slippage_rate: 0.001

# 绩效评估参数
evaluation:
  risk_free_rate: 0.03
  benchmark: CSI1000
```

### 输出模式

```text
outputs/experiments/mean_reversion/{run_id}/
├── config.yaml                          # 策略配置副本
├── backtest_results.csv                 # 回测结果
├── performance_metrics.json             # 绩效指标
├── trade_records.csv                    # 交易记录
├── daily_positions.csv                  # 每日持仓
├── signals/                             # 信号文件目录
│   ├── signal_table_meanreverse_20240101.json
│   ├── signal_table_meanreverse_20240102.json
│   └── ...
└── models/
    └── lgbm_model.joblib                # 训练好的模型
```


## 正确性属性

*属性是一个特征或行为，应该在系统的所有有效执行中保持为真——本质上，是关于系统应该做什么的正式陈述。属性作为人类可读规范和机器可验证正确性保证之间的桥梁。*

### 属性 1: 股票池过滤完整性

*对于任何* 具有各种特征（ST标识、创业板/科创板代码、涨跌停状态、停牌状态、历史长度）的股票集合，股票池构建器应排除所有匹配任何高风险标准的股票，并仅返回有效的可交易股票。

**验证: 需求 1.2, 1.3, 1.4, 1.5, 1.6, 1.7**

### 属性 2: 均值回归因子计算

*对于任何* 具有足够价格历史的股票，计算的均值回归因子应等于 (收盘价 - MA20) / MA20，没有足够历史的股票应具有 NaN 因子值。

**验证: 需求 2.1, 2.2**

### 属性 3: 候选池选择

*对于任何* 具有有效均值回归因子值的股票池，池选择器应按升序选择底部 N 只股票（最负偏离，最超跌），其中 N = min(1000, 可用股票数)，所有选择的股票应具有非 NaN 因子值。

**验证: 需求 2.3, 2.4, 2.6**

### 属性 4: 波动率过滤

*对于任何* 候选池，波动率过滤器应计算 20 日滚动波动率，排除低于第 1 百分位数和高于第 99 百分位数的股票，并返回大约 98% 的输入股票（排除数据不足的边缘情况）。

**验证: 需求 3.1, 3.2, 3.3, 3.4, 3.6**

### 属性 5: 特征构建完整性

*对于任何* 过滤的股票池，特征构建器应包括所有必需的特征（均值回归因子、波动率、动量、量价、Alpha158），排除缺失率 >30% 的特征，排除缺失率 >50% 的股票，并确保没有前瞻偏差（时间 T 的所有特征仅使用到 T 的数据）。

**验证: 需求 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8**

### 属性 6: 标签生成

*对于任何* 在时间 T 和 T+1 具有价格数据的股票，生成的标签应等于 (收盘价_{T+1} - 收盘价_T) / 收盘价_T。

**验证: 需求 5.2**

### 属性 7: 时间序列交叉验证时间顺序

*对于任何* 时间序列交叉验证折叠，所有训练日期应严格小于所有验证日期，确保没有前瞻偏差。

**验证: 需求 5.3, 5.4**

### 属性 8: 截面排序

*对于任何* 因子得分集合，模型预测器应按得分降序对股票进行排序，排序应是确定性的（通过股票代码顺序打破平局）。

**验证: 需求 5.7, 6.7**

### 属性 9: TopK-NDrop 初始选择

*对于任何* 具有因子得分的首日组合初始化，组合管理器应选择得分最高的 TopK 只股票，并分配等权重（每只股票 1/TopK）。

**验证: 需求 6.2, 6.8**

### 属性 10: TopK-NDrop 增量调仓

*对于任何* 具有 TopK 持仓和新因子得分的现有组合，调仓动作应卖出底部 NDrop 持仓（最低得分）并买入顶部 NDrop 非持仓（未持有的最高得分），保持 TopK 总持仓和等权重。

**验证: 需求 6.3, 6.4, 6.5, 6.6, 6.8**

### 属性 11: 强制卖出

*对于任何* 不再在过滤池中的持仓股票（例如，变成 ST、停牌或跌停），组合管理器应立即强制卖出该股票，无论 NDrop 限制如何。

**验证: 需求 6.9**

### 属性 12: 中证1000风险计算

*对于任何* 中证1000指数数据，风险控制器应计算 15 日收益为 (收盘价_t - 收盘价_{t-15}) / 收盘价_{t-15}，如果收益 <= -12% 则触发清仓。

**验证: 需求 7.1, 7.2, 7.6**

### 属性 13: 清仓行为

*对于任何* 清仓信号，风险控制器应指示卖出所有持仓，阻止新购买 1 个交易日，并在清仓期结束后恢复正常操作。

**验证: 需求 7.3, 7.4, 7.5**

### 属性 14: 交易执行时机

*对于任何* 第 T 日的调仓动作，回测器应在第 T+1 日开盘价执行交易，确保现实的执行时机。

**验证: 需求 8.1**

### 属性 15: 交易成本计算

*对于任何* 交易，回测器应在买入和卖出时应用佣金（默认 0.0003），仅在卖出时应用印花税（0.001），在买入和卖出时应用滑点（默认 0.001）。

**验证: 需求 8.2, 8.3, 8.4**

### 属性 16: 涨跌停处理

*对于任何* 涨停股票，买入订单应失败并被跳过；对于任何跌停股票，卖出订单应失败并推迟到下一日。

**验证: 需求 8.5, 8.6**

### 属性 17: 组合估值

*对于任何* 交易日，组合价值应使用所有持仓的日终收盘价加上现金计算。

**验证: 需求 8.7**

### 属性 18: 绩效指标计算

*对于任何* 组合价值序列和基准序列，绩效评估器应使用标准金融公式正确计算所有指标：总收益、年化收益、CAGR、最大回撤、波动率、夏普比率、索提诺比率、卡尔马比率、信息比率、alpha、beta、胜率和盈亏比。

**验证: 需求 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7**

### 属性 19: 信号格式验证

*对于任何* 生成的每日信号，JSON 输出应包含所有必需字段（交易日期、风险状态、买入、卖出、当前持仓、组合统计），目标权重在正常模式下应总和为 1.0，在清仓模式下应为 0.0。

**验证: 需求 10.1, 10.2, 10.3, 10.4, 10.7**

### 属性 20: 配置加载

*对于任何* 有效的 YAML 配置文件，配置加载器应解析所有参数（TopK、NDrop、候选池大小、MA 周期、波动率百分位数、风控参数、交易成本、模型超参数）并验证其值，对无效输入抛出清晰错误。

**验证: 需求 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 11.9**


## 错误处理

### 数据层错误

- **InsufficientDataError**: 当股票历史数据不足以计算MA20或波动率时抛出
- **MissingIndexDataError**: 当中证1000指数数据缺失时记录错误并继续正常运行
- **DataAlignmentError**: 当特征和标签的时间索引无法对齐时抛出

### 股票选择错误

- **EmptyUniverseError**: 当过滤后的股票池为空时抛出
- **InsufficientCandidatesWarning**: 当候选股票少于1000只时记录警告
- **InvalidFactorValueError**: 当因子值包含无效值（inf, -inf）时抛出

### 组合管理错误

- **InvalidWeightError**: 当目标权重总和不等于1.0（或清仓模式下的0.0）时抛出
- **ForcedSellError**: 当强制卖出股票但无法执行时记录错误
- **RebalanceFailureError**: 当调仓逻辑失败时抛出

### 回测错误

- **TradeExecutionError**: 当交易执行失败（如涨跌停）时记录错误
- **InsufficientCashError**: 当现金不足以执行买入时抛出
- **PositionMismatchError**: 当持仓记录与实际不符时抛出

### 配置错误

- **InvalidConfigError**: YAML格式错误或缺少必需字段
- **ParameterValidationError**: 参数值超出有效范围（如TopK < 1, NDrop > TopK等）

## 测试策略

### 基于属性的测试框架

本项目使用 **Hypothesis** 作为属性测试框架，配置每个属性测试运行至少 100 次迭代。

### 单元测试

单元测试覆盖具体实现细节和边界情况：

1. **UniverseBuilder 测试**
   - 测试各种过滤规则的正确性
   - 测试边界情况（空市场、全部ST股等）

2. **MeanReversionSelector 测试**
   - 测试MA20计算的正确性
   - 测试候选池选择逻辑

3. **VolatilityFilter 测试**
   - 测试波动率计算
   - 测试百分位数过滤

4. **TopKNDropRebalancer 测试**
   - 测试初始建仓逻辑
   - 测试增量调仓逻辑
   - 测试强制卖出逻辑

5. **RiskController 测试**
   - 测试风控触发条件
   - 测试清仓期管理

6. **Backtester 测试**
   - 测试交易执行逻辑
   - 测试交易成本计算
   - 测试涨跌停处理

7. **PerformanceEvaluator 测试**
   - 测试各项指标计算的正确性
   - 使用已知结果的数据验证

### 基于属性的测试

每个正确性属性对应一个属性测试，使用 Hypothesis 生成随机输入：

1. **数据生成策略**：
   - 生成随机股票代码（包含各种前缀）
   - 生成随机价格序列（确保正值）
   - 生成随机因子得分
   - 生成随机持仓状态

2. **测试标注格式**：
   每个属性测试必须包含注释：
   ```python
   # **Feature: mean-reversion-strategy, Property {N}: {property_text}**
   ```

3. **关键属性测试**：
   - 属性 1 (股票池过滤): 验证所有过滤规则正确应用
   - 属性 3 (候选池选择): 验证选择逻辑和排序正确性
   - 属性 10 (TopK-NDrop 调仓): 验证调仓逻辑的正确性
   - 属性 13 (清仓行为): 验证风控机制的正确性
   - 属性 15 (交易成本): 验证交易成本计算的正确性

4. **边界情况生成**：
   - 生成极端市场条件（全部涨停、全部跌停）
   - 生成数据缺失情况
   - 生成极端因子值

### 集成测试

端到端集成测试验证完整流程：

1. **完整回测流程测试**
   - 从配置加载到信号生成的完整流程
   - 使用小规模历史数据验证

2. **多日调仓测试**
   - 验证连续多日的调仓逻辑
   - 验证持仓状态的正确维护

3. **风控触发测试**
   - 模拟市场暴跌场景
   - 验证清仓和恢复逻辑

4. **性能指标一致性测试**
   - 验证回测结果与手工计算一致
   - 验证与基准的对比正确

### 测试数据管理

- 使用固定随机种子确保测试可重现
- 为关键测试场景准备固定的测试数据集
- 使用 pytest fixtures 管理测试数据

### 持续测试

- 所有测试在每次代码提交时自动运行
- 属性测试失败时保存反例用于调试
- 维护测试覆盖率 > 80%