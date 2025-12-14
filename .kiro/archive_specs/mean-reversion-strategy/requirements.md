# 需求文档

## 介绍

本系统是一个基于均值回归的A股选股策略框架，通过识别超跌股票并利用LightGBM多因子模型进行排序选股。策略核心思想是捕捉短期价格偏离均线后的回归机会，同时通过严格的风控机制规避系统性风险。

系统特点：
1. **低换手率设计**：TopK=8, NDrop=1，每日仅调仓1只股票，降低交易成本
2. **均值回归筛选**：从全A股中筛选价格与20日均线偏离度最大的1000只股票
3. **多因子排序**：使用LightGBM模型对候选池进行截面排序
4. **系统性风控**：基于中证1000指数的15日跌幅进行风险过滤

### 性能目标

- **年化收益目标**：> 60%
- **最大回撤控制**：< 30%
- **信息比率目标**：> 2.0
- **夏普比率目标**：> 1.8
- **日均换手率**：< 15%（每日调仓1/8仓位）

### 与现有基础设施的集成

本策略将复用 QuantLab 现有基础设施：

| 组件 | 复用方式 |
|------|---------|
| 数据加载 | 复用 DataRegistry 获取行情和因子数据 |
| 因子计算 | 扩展现有因子库，新增均线偏离、波动率筛选因子 |
| 模型训练 | 复用 ml_models 的 LGBMRegressorModel |
| 回测框架 | 新增 TopK-NDrop 调仓逻辑的回测器 |
| 风控模块 | 新增基于指数跌幅的系统性风控 |

## 术语表

- **均值偏离因子 (Mean_Reversion_Factor)**：计算为 (当前价格 - MA20) / MA20，负值越大表示越超跌
- **候选股票池 (Candidate_Pool)**：通过均值偏离和波动率筛选后的1000只股票
- **股票池 (Stock_Universe)**：全A股市场剔除高风险股票后的基础池
- **高风险股票 (High_Risk_Stock)**：包括ST股、*ST股、创业板、科创板、涨跌停股票
- **波动率筛选器 (Volatility_Filter)**：剔除波动率极端（前1%和后1%）的股票
- **TopK-NDrop调仓机制 (TopK_NDrop_Rebalance)**：持仓TopK只股票，每日替换表现最差的NDrop只
- **因子得分 (Factor_Score)**：LightGBM模型输出的预测值，用于股票排序
- **中证1000风控过滤器 (CSI1000_Risk_Filter)**：基于中证1000指数15日跌幅判断系统性风险
- **清仓阈值 (Clearance_Threshold)**：中证1000指数15日跌幅 >= 12% 时触发清仓
- **Alpha158因子集 (Alpha158_Factors)**：包含158个技术指标因子
- **截面排序 (Cross_Sectional_Ranking)**：在每个交易日对所有候选股票进行排序

## 需求

### 需求 1

**用户故事：** 作为量化交易员，我想通过过滤高风险股票来构建股票池，以便我可以专注于稳定且可交易的股票。

#### 验收标准

1. 当构建股票池时，股票池构建器应从市场中的所有A股开始
2. 当过滤股票时，股票池构建器应排除具有ST或*ST标识的股票
3. 当过滤股票时，股票池构建器应排除在创业板上市的股票（代码以300开头）
4. 当过滤股票时，股票池构建器应排除在科创板上市的股票（代码以688开头）
5. 当过滤股票时，股票池构建器应排除在当前交易日涨跌停的股票
6. 当过滤股票时，股票池构建器应排除停牌状态的股票
7. 当过滤股票时，股票池构建器应排除历史数据少于60个交易日的股票
8. 当股票池构建完成时，股票池构建器应为每个交易日返回有效股票代码列表

### 需求 2

**用户故事：** 作为量化交易员，我想计算均值回归因子并选择最超跌的股票，以便我可以识别潜在的反弹机会。

#### 验收标准

1. 当计算均值回归因子时，因子计算器应为每只股票计算 (收盘价 - MA20) / MA20
2. 当MA20不可用（历史数据不足）时，因子计算器应将该股票的因子值标记为NaN
3. 当选择候选池时，池选择器应按均值回归因子升序排列股票池中的所有股票
4. 当选择候选池时，池选择器应选择底部1000只股票（最负偏离，最超跌）
5. 当可用股票少于1000只时，池选择器应使用所有可用股票并记录警告
6. 当候选池被选择时，池选择器应确保所有选择的股票都具有有效的均值回归因子值

### 需求 3

**用户故事：** 作为量化交易员，我想过滤掉波动率极端的股票，以便我可以确保均值回归特性稳定。

#### 验收标准

1. 当计算波动率时，波动率计算器应计算日收益率的20日滚动标准差
2. 当按波动率过滤时，波动率过滤器应计算候选池中波动率的第1和第99百分位数
3. 当按波动率过滤时，波动率过滤器应排除波动率低于第1百分位数的股票
4. 当按波动率过滤时，波动率过滤器应排除波动率高于第99百分位数的股票
5. 当无法计算波动率（数据不足）时，波动率过滤器应排除该股票
6. 当构建过滤后的池时，波动率过滤器应返回大约980只股票（1000 * 0.98）

### 需求 4

**用户故事：** 作为量化交易员，我想计算多因子特征用于模型训练，以便我可以使用机器学习预测未来股票收益。

#### 验收标准

1. 当构建特征时，特征构建器应包括均值回归因子作为主要特征
2. 当构建特征时，特征构建器应包括20日波动率作为特征
3. 当构建特征时，特征构建器应包括动量因子（5日、10日、20日收益）
4. 当构建特征时，特征构建器应包括量价因子（成交量比率、换手率、VWAP偏离）
5. 当构建特征时，特征构建器应包括现有因子库中的Alpha158因子集
6. 当构建特征时，特征构建器应确保所有特征在T日收盘时可用（无前瞻偏差）
7. 当特征在过滤池中的缺失率超过30%时，特征构建器应排除该特征
8. 当股票在所有特征中的缺失率超过50%时，特征构建器应从训练中排除该股票

### 需求 5

**用户故事：** 作为量化交易员，我想训练LightGBM模型按预测收益对股票进行排序，以便我可以为投资组合选择最佳股票。

#### 验收标准

1. 当训练模型时，模型训练器应使用ml_models中的LGBMRegressorModel
2. 当生成标签时，标签生成器应计算次日收盘价到收盘价收益作为目标变量
3. 当训练模型时，模型训练器应使用带扩展窗口的时间序列交叉验证
4. 当执行交叉验证时，模型训练器应确保没有前瞻偏差（在过去训练，在未来验证）
5. 当模型训练完成时，模型训练器应输出特征重要性排序
6. 当生成预测时，模型预测器应为过滤池中的每只股票输出因子得分
7. 当生成预测时，模型预测器应通过按因子得分降序排序股票来执行截面排序

### 需求 6

**用户故事：** 作为量化交易员，我想实现TopK-NDrop调仓逻辑，以便我可以维持低换手率的集中投资组合。

#### 验收标准

1. 当初始化投资组合时，投资组合管理器应将TopK=8和NDrop=1设置为默认参数
2. 当投资组合为空（第一天）时，投资组合管理器应按因子得分选择前8只股票
3. 当投资组合有现有持仓时，投资组合管理器应按因子得分对当前持仓进行排序
4. 当调仓时，投资组合管理器应识别当前持仓中的底部NDrop只股票（最低因子得分）
5. 当调仓时，投资组合管理器应识别非持仓中的顶部NDrop只股票（未持有的最高因子得分）
6. 当调仓时，投资组合管理器应卖出底部NDrop持仓并买入顶部NDrop非持仓
7. 当多只股票具有相同因子得分时，投资组合管理器应使用确定性平局打破规则（例如股票代码顺序）
8. 当调仓时，投资组合管理器应维持等权重分配（每只股票1/TopK）
9. 当持仓股票不再在过滤池中时（例如变成ST），投资组合管理器应强制卖出该股票，无论NDrop限制如何

### 需求 7

**用户故事：** 作为量化交易员，我想实现基于中证1000的风险控制，以便我可以避免系统性市场崩溃。

#### 验收标准

1. 当检查风险条件时，风险控制器应计算中证1000指数的15日累计收益
2. 当中证1000的15日收益小于或等于-12%时，风险控制器应触发清仓信号
3. 当触发清仓信号时，风险控制器应指示投资组合管理器卖出所有持仓
4. 当处于清仓模式时，风险控制器应阻止任何新购买1个交易日
5. 当清仓期结束时，风险控制器应恢复正常的TopK-NDrop调仓
6. 当计算中证1000收益时，风险控制器应使用收盘价到收盘价收益：(close_t - close_{t-15}) / close_{t-15}
7. 当中证1000数据不可用时，风险控制器应记录错误并默认不清仓（继续正常操作）

### 需求 8

**用户故事：** 作为量化交易员，我想用现实的交易成本进行回测，以便我可以评估净收益。

#### 验收标准

1. 当执行交易时，回测器应假设在次日开盘价执行
2. 当计算交易成本时，回测器应应用可配置的佣金率（买卖默认0.0003）
3. 当计算交易成本时，回测器应仅在卖出时应用0.001的印花税
4. 当计算交易成本时，回测器应应用可配置的滑点率（买卖默认0.001）
5. 当股票涨停时，回测器应假设买入订单失败并跳过该交易
6. 当股票跌停时，回测器应假设卖出订单失败并推迟到下一天
7. 当计算投资组合价值时，回测器应使用日终收盘价进行市值标记
8. 当回测完成时，回测器应输出每日投资组合价值、持仓和交易记录

### 需求 9

**用户故事：** 作为量化交易员，我想使用综合指标评估策略性能，以便我可以评估风险调整收益。

#### 验收标准

1. 当计算性能指标时，性能评估器应计算总收益、年化收益和CAGR
2. 当计算风险指标时，性能评估器应计算最大回撤、波动率和下行偏差
3. 当计算风险调整指标时，性能评估器应计算夏普比率、索提诺比率和卡尔马比率
4. 当计算alpha和beta时，性能评估器应使用中证1000指数作为基准
5. 当计算信息比率时，性能评估器应计算 (策略收益 - 基准收益) / 跟踪误差
6. 当计算胜率时，性能评估器应计算正收益日期的比例
7. 当计算盈亏比时，性能评估器应计算平均赢利 / 平均亏损
8. 当报告指标时，性能评估器应将策略性能与中证1000买入持有基准进行比较
9. 当报告指标时，性能评估器应输出每日超额收益（策略收益 - 基准收益）

### 需求 10

**用户故事：** 作为量化交易员，我想以结构化格式生成每日交易信号，以便我可以手动或通过自动化系统执行交易。

#### 验收标准

1. 当生成信号时，信号生成器应输出包含日期、要买入股票、要卖出股票和目标权重的JSON文件
2. 当生成信号时，信号生成器应为每个头寸包括股票代码、股票名称、因子得分和目标权重
3. 当生成信号时，信号生成器应包括风险控制状态（正常/清仓）
4. 当生成信号时，信号生成器应包括投资组合统计（当前持仓数、换手率）
5. 当保存信号时，信号生成器应使用文件名格式：signal_table_meanreverse_{date}.json
6. 当清仓信号活跃时，信号生成器应输出空买入列表和完整卖出列表
7. 当生成信号时，信号生成器应验证总目标权重总和为1.0（或清仓模式下为0.0）

### 需求 11

**用户故事：** 作为量化交易员，我想灵活配置策略参数，以便我可以在不修改代码的情况下尝试不同的设置。

#### 验收标准

1. 当加载配置时，配置加载器应从YAML文件读取参数
2. 当加载配置时，配置加载器应支持配置TopK（默认8）和NDrop（默认1）
3. 当加载配置时，配置加载器应支持配置候选池大小（默认1000）
4. 当加载配置时，配置加载器应支持配置均值回归的MA周期（默认20）
5. 当加载配置时，配置加载器应支持配置波动率过滤百分位数（默认1%和99%）
6. 当加载配置时，配置加载器应支持配置中证1000风控参数（lookback=15, threshold=-0.12）
7. 当加载配置时，配置加载器应支持配置交易成本参数（佣金、印花税、滑点）
8. 当加载配置时，配置加载器应支持配置LightGBM超参数
9. 当加载配置时，配置加载器应验证所有参数并为无效值抛出清晰错误
10. 当配置更改时，系统应应用新参数而无需修改代码

### Requirement 1

**User Story:** As a quantitative trader, I want to construct a stock universe by filtering out high-risk stocks, so that I can focus on stable and tradable stocks.

#### Acceptance Criteria

1. WHEN constructing Stock_Universe THEN the Universe_Builder SHALL start with all A-share stocks from the market
2. WHEN filtering stocks THEN the Universe_Builder SHALL exclude stocks with ST or *ST designation
3. WHEN filtering stocks THEN the Universe_Builder SHALL exclude stocks listed on ChiNext (创业板, code starting with 300)
4. WHEN filtering stocks THEN the Universe_Builder SHALL exclude stocks listed on STAR Market (科创板, code starting with 688)
5. WHEN filtering stocks THEN the Universe_Builder SHALL exclude stocks that hit daily limit up or limit down on the current trading day
6. WHEN filtering stocks THEN the Universe_Builder SHALL exclude stocks with suspension status
7. WHEN filtering stocks THEN the Universe_Builder SHALL exclude stocks with less than 60 trading days of history
8. WHEN the Stock_Universe is constructed THEN the Universe_Builder SHALL return a list of valid stock codes for each trading date

### Requirement 2

**User Story:** As a quantitative trader, I want to calculate mean reversion factors and select the most oversold stocks, so that I can identify potential rebound opportunities.

#### Acceptance Criteria

1. WHEN calculating Mean_Reversion_Factor THEN the Factor_Calculator SHALL compute (close_price - MA20) / MA20 for each stock
2. WHEN MA20 is not available (insufficient history) THEN the Factor_Calculator SHALL mark that stock's factor value as NaN
3. WHEN selecting Candidate_Pool THEN the Pool_Selector SHALL rank all stocks in Stock_Universe by Mean_Reversion_Factor in ascending order
4. WHEN selecting Candidate_Pool THEN the Pool_Selector SHALL select the bottom 1000 stocks (most negative deviation, most oversold)
5. WHEN fewer than 1000 stocks are available THEN the Pool_Selector SHALL use all available stocks and log a warning
6. WHEN the Candidate_Pool is selected THEN the Pool_Selector SHALL ensure all selected stocks have valid Mean_Reversion_Factor values

### Requirement 3

**User Story:** As a quantitative trader, I want to filter out stocks with extreme volatility, so that I can ensure mean reversion characteristics are stable.

#### Acceptance Criteria

1. WHEN calculating volatility THEN the Volatility_Calculator SHALL compute 20-day rolling standard deviation of daily returns
2. WHEN filtering by volatility THEN the Volatility_Filter SHALL compute the 1st and 99th percentile of volatility across the Candidate_Pool
3. WHEN filtering by volatility THEN the Volatility_Filter SHALL exclude stocks with volatility below the 1st percentile
4. WHEN filtering by volatility THEN the Volatility_Filter SHALL exclude stocks with volatility above the 99th percentile
5. WHEN volatility cannot be calculated (insufficient data) THEN the Volatility_Filter SHALL exclude that stock
6. WHEN the filtered pool is constructed THEN the Volatility_Filter SHALL return approximately 980 stocks (1000 * 0.98)

### Requirement 4

**User Story:** As a quantitative trader, I want to compute multi-factor features for model training, so that I can predict future stock returns using machine learning.

#### Acceptance Criteria

1. WHEN constructing features THEN the Feature_Constructor SHALL include Mean_Reversion_Factor as a primary feature
2. WHEN constructing features THEN the Feature_Constructor SHALL include 20-day volatility as a feature
3. WHEN constructing features THEN the Feature_Constructor SHALL include momentum factors (5-day, 10-day, 20-day returns)
4. WHEN constructing features THEN the Feature_Constructor SHALL include volume-price factors (volume ratio, turnover rate, VWAP deviation)
5. WHEN constructing features THEN the Feature_Constructor SHALL include Alpha158 factor set from existing factor library
6. WHEN constructing features THEN the Feature_Constructor SHALL ensure all features are available at T day close (no look-ahead bias)
7. WHEN a feature has missing rate exceeding 30% across the filtered pool THEN the Feature_Constructor SHALL exclude that feature
8. WHEN a stock has missing rate exceeding 50% across all features THEN the Feature_Constructor SHALL exclude that stock from training

### Requirement 5

**User Story:** As a quantitative trader, I want to train a LightGBM model to rank stocks by predicted returns, so that I can select the best stocks for my portfolio.

#### Acceptance Criteria

1. WHEN training the model THEN the Model_Trainer SHALL use LGBMRegressorModel from ml_models
2. WHEN generating labels THEN the Label_Generator SHALL compute next-day close-to-close return as the target variable
3. WHEN training the model THEN the Model_Trainer SHALL use time-series cross-validation with expanding window
4. WHEN performing cross-validation THEN the Model_Trainer SHALL ensure no look-ahead bias (train on past, validate on future)
5. WHEN the model is trained THEN the Model_Trainer SHALL output feature importance rankings
6. WHEN generating predictions THEN the Model_Predictor SHALL output Factor_Score for each stock in the filtered pool
7. WHEN predictions are generated THEN the Model_Predictor SHALL perform Cross_Sectional_Ranking by sorting stocks by Factor_Score in descending order

### Requirement 6

**User Story:** As a quantitative trader, I want to implement TopK-NDrop rebalancing logic, so that I can maintain a concentrated portfolio with low turnover.

#### Acceptance Criteria

1. WHEN initializing the portfolio THEN the Portfolio_Manager SHALL set TopK=8 and NDrop=1 as default parameters
2. WHEN the portfolio is empty (first day) THEN the Portfolio_Manager SHALL select the top 8 stocks by Factor_Score
3. WHEN the portfolio has existing holdings THEN the Portfolio_Manager SHALL rank current holdings by Factor_Score
4. WHEN rebalancing THEN the Portfolio_Manager SHALL identify the bottom NDrop stocks (lowest Factor_Score) in current holdings
5. WHEN rebalancing THEN the Portfolio_Manager SHALL identify the top NDrop stocks from non-holdings (highest Factor_Score not currently held)
6. WHEN rebalancing THEN the Portfolio_Manager SHALL sell the bottom NDrop holdings and buy the top NDrop non-holdings
7. WHEN multiple stocks have identical Factor_Score THEN the Portfolio_Manager SHALL use a deterministic tie-breaking rule (e.g., stock code order)
8. WHEN rebalancing THEN the Portfolio_Manager SHALL maintain equal weight allocation (1/TopK per stock)
9. WHEN a holding stock is no longer in the filtered pool (e.g., becomes ST) THEN the Portfolio_Manager SHALL force sell that stock regardless of NDrop limit

### Requirement 7

**User Story:** As a quantitative trader, I want to implement CSI1000-based risk control, so that I can avoid systemic market crashes.

#### Acceptance Criteria

1. WHEN checking risk conditions THEN the Risk_Controller SHALL compute the 15-day cumulative return of CSI1000 index
2. WHEN the 15-day return of CSI1000 is less than or equal to -12% THEN the Risk_Controller SHALL trigger a clearance signal
3. WHEN a clearance signal is triggered THEN the Risk_Controller SHALL instruct the Portfolio_Manager to sell all holdings
4. WHEN in clearance mode THEN the Risk_Controller SHALL prevent any new purchases for 1 trading day
5. WHEN the clearance period ends THEN the Risk_Controller SHALL resume normal TopK-NDrop rebalancing
6. WHEN computing CSI1000 return THEN the Risk_Controller SHALL use close-to-close return: (close_t - close_{t-15}) / close_{t-15}
7. WHEN CSI1000 data is unavailable THEN the Risk_Controller SHALL log an error and default to no clearance (continue normal operation)

### Requirement 8

**User Story:** As a quantitative trader, I want to backtest the strategy with realistic transaction costs, so that I can evaluate net performance.

#### Acceptance Criteria

1. WHEN executing trades THEN the Backtester SHALL assume execution at next day's open price
2. WHEN computing transaction costs THEN the Backtester SHALL apply a configurable commission rate (default 0.0003 for buy and sell)
3. WHEN computing transaction costs THEN the Backtester SHALL apply stamp tax of 0.001 on sell transactions only
4. WHEN computing transaction costs THEN the Backtester SHALL apply a configurable slippage rate (default 0.001 for both buy and sell)
5. WHEN a stock hits limit up THEN the Backtester SHALL assume the buy order fails and skip that trade
6. WHEN a stock hits limit down THEN the Backtester SHALL assume the sell order fails and defer to next day
7. WHEN computing portfolio value THEN the Backtester SHALL use end-of-day close prices for mark-to-market
8. WHEN the backtest completes THEN the Backtester SHALL output daily portfolio value, holdings, and trade records

### Requirement 9

**User Story:** As a quantitative trader, I want to evaluate strategy performance using comprehensive metrics, so that I can assess risk-adjusted returns.

#### Acceptance Criteria

1. WHEN computing performance metrics THEN the Performance_Evaluator SHALL calculate total return, annualized return, and CAGR
2. WHEN computing risk metrics THEN the Performance_Evaluator SHALL calculate maximum drawdown, volatility, and downside deviation
3. WHEN computing risk-adjusted metrics THEN the Performance_Evaluator SHALL calculate Sharpe ratio, Sortino ratio, and Calmar ratio
4. WHEN computing alpha and beta THEN the Performance_Evaluator SHALL use CSI1000 index as the benchmark
5. WHEN computing information ratio THEN the Performance_Evaluator SHALL calculate (strategy_return - benchmark_return) / tracking_error
6. WHEN computing win rate THEN the Performance_Evaluator SHALL calculate the proportion of days with positive returns
7. WHEN computing profit-loss ratio THEN the Performance_Evaluator SHALL calculate average_win / average_loss
8. WHEN reporting metrics THEN the Performance_Evaluator SHALL compare strategy performance against CSI1000 buy-and-hold benchmark
9. WHEN reporting metrics THEN the Performance_Evaluator SHALL output daily excess return (strategy return - benchmark return)

### Requirement 10

**User Story:** As a quantitative trader, I want to generate daily trading signals in a structured format, so that I can execute trades manually or via automated systems.

#### Acceptance Criteria

1. WHEN generating signals THEN the Signal_Generator SHALL output a JSON file with date, stocks to buy, stocks to sell, and target weights
2. WHEN generating signals THEN the Signal_Generator SHALL include stock code, stock name, Factor_Score, and target weight for each position
3. WHEN generating signals THEN the Signal_Generator SHALL include risk control status (normal / clearance)
4. WHEN generating signals THEN the Signal_Generator SHALL include portfolio statistics (current holdings count, turnover rate)
5. WHEN saving signals THEN the Signal_Generator SHALL use filename format: signal_table_meanreverse_{date}.json
6. WHEN a clearance signal is active THEN the Signal_Generator SHALL output empty buy list and full sell list
7. WHEN generating signals THEN the Signal_Generator SHALL validate that total target weight sums to 1.0 (or 0.0 in clearance mode)

### Requirement 11

**User Story:** As a quantitative trader, I want to configure strategy parameters flexibly, so that I can experiment with different settings without code changes.

#### Acceptance Criteria

1. WHEN loading configuration THEN the Config_Loader SHALL read parameters from a YAML file
2. WHEN loading configuration THEN the Config_Loader SHALL support configuring TopK (default 8) and NDrop (default 1)
3. WHEN loading configuration THEN the Config_Loader SHALL support configuring Candidate_Pool size (default 1000)
4. WHEN loading configuration THEN the Config_Loader SHALL support configuring MA period for mean reversion (default 20)
5. WHEN loading configuration THEN the Config_Loader SHALL support configuring volatility filter percentiles (default 1% and 99%)
6. WHEN loading configuration THEN the Config_Loader SHALL support configuring CSI1000 risk filter parameters (lookback=15, threshold=-0.12)
7. WHEN loading configuration THEN the Config_Loader SHALL support configuring transaction cost parameters (commission, stamp_tax, slippage)
8. WHEN loading configuration THEN the Config_Loader SHALL support configuring LightGBM hyperparameters
9. WHEN loading configuration THEN the Config_Loader SHALL validate all parameters and raise clear errors for invalid values
10. WHEN configuration is changed THEN the system SHALL apply new parameters without requiring code modifications
