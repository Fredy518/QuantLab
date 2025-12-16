# API参考

<cite>
**本文档引用的文件**
- [__init__.py](file://src\quantlab\__init__.py)
- [cli.py](file://src\quantlab\cli.py)
- [core\__init__.py](file://src\quantlab\core\__init__.py)
- [data\__init__.py](file://src\quantlab\data\__init__.py)
- [engines\__init__.py](file://src\quantlab\engines\__init__.py)
- [eval\__init__.py](file://src\quantlab\eval\__init__.py)
- [data\loader.py](file://src\quantlab\data\loader.py)
- [data\builder.py](file://src\quantlab\data\builder.py)
- [data\transformer.py](file://src\quantlab\data\transformer.py)
- [data\transforms.py](file://src\quantlab\data\transforms.py)
- [engines\backtest\interface.py](file://src\quantlab\engines\backtest\interface.py)
- [eval\factor.py](file://src\quantlab\eval\factor.py)
- [eval\strategy.py](file://src\quantlab\eval\strategy.py)
- [eval\robustness.py](file://src\quantlab\eval\robustness.py)
- [core\config.py](file://src\quantlab\core\config.py)
</cite>

## 目录
1. [数据模块](#数据模块)
2. [回测引擎模块](#回测引擎模块)
3. [评估模块](#评估模块)
4. [核心模块](#核心模块)
5. [命令行接口](#命令行接口)

## 数据模块

### FeatureLoader
特征加载器，用于从特征存储中加载特征数据，支持多频率对齐和快照管理。

**类签名**
```python
class FeatureLoader:
    def __init__(self, frequency: str = "daily", snapshot_id: Optional[str] = None)
    def load(self, feature_name: str) -> pd.DataFrame
    def load_multiple(self, feature_names: List[str], join_method: str = "inner") -> pd.DataFrame
    def align_frequencies(
        self,
        daily_features: Optional[List[str]] = None,
        weekly_features: Optional[List[str]] = None,
        monthly_features: Optional[List[str]] = None,
        target_freq: str = "daily",
        fill_method: str = "ffill"
    ) -> pd.DataFrame
    def list_available_features(self) -> List[str]
    def get_feature_shape(self, feature_name: str) -> tuple
```

**参数说明**
- `frequency`: 频率类型，支持 "daily", "weekly", "monthly"
- `snapshot_id`: 快照ID，如果指定则从快照目录读取；否则从默认目录读取
- `feature_name`: 特征名称（不含 .csv 后缀）
- `feature_names`: 特征名称列表
- `join_method`: 合并方式，支持 "inner", "outer", "left", "right"，默认为 "inner"
- `daily_features`: 日度特征名称列表（可选）
- `weekly_features`: 周度特征名称列表（可选）
- `monthly_features`: 月度特征名称列表（可选）
- `target_freq`: 目标频率，支持 "daily", "weekly", "monthly"
- `fill_method`: 填充方法，当前仅支持 "ffill"

**返回值类型**
- `load`: 返回 `pd.DataFrame`，特征数据，索引为日期（DatetimeIndex）
- `load_multiple`: 返回 `pd.DataFrame`，合并后的特征数据
- `align_frequencies`: 返回 `pd.DataFrame`，对齐后的特征数据，索引为目标频率的日期
- `list_available_features`: 返回 `List[str]`，特征名称列表（不含 .csv 后缀）
- `get_feature_shape`: 返回 `tuple`，(行数, 列数)

**异常情况**
- `ValueError`: 如果频率类型不支持
- `FileNotFoundError`: 如果特征文件不存在或路径不存在
- `ValueError`: 如果合并方式不支持
- `ValueError`: 如果没有指定任何特征或目标频率不支持

**使用示例**
```python
# 从默认目录加载日度特征
loader = FeatureLoader(frequency="daily")
df = loader.load("momentum")
print(df.shape)  # (252, 3000)

# 从快照加载特征（用于复现）
loader = FeatureLoader(frequency="daily", snapshot_id="20231201_120000")
df = loader.load_multiple(["momentum", "value", "quality"])
print(df.shape)  # (250, 9000)

# 多频率对齐
loader = FeatureLoader()
df = loader.align_frequencies(
    daily_features=["momentum"],
    weekly_features=["value"],
    monthly_features=["quality"],
    target_freq="daily"
)
print(df.shape)  # (252, 3000)
```

**Section sources**
- [data\loader.py](file://src\quantlab\data\loader.py#L20-L387)

### FeatureBuilder
特征构建器，负责从特征加载器组装训练数据（X 和 y），支持日期过滤、NaN 对齐等功能。

**类签名**
```python
class FeatureBuilder:
    def __init__(self, loader: FeatureLoader)
    def build_xy(
        self,
        feature_names: List[str],
        label_fn: Callable[[pd.DataFrame], pd.Series],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        dropna: bool = True,
        dropna_axis: str = "rows"
    ) -> Tuple[pd.DataFrame, pd.Series]
    def build_label_forward_return(
        self,
        price_col: str = "close",
        periods: int = 5,
        compound: bool = False
    ) -> Callable[[pd.DataFrame], pd.Series]
    def build_label_forward_return_log(
        self,
        price_col: str = "close",
        periods: int = 5
    ) -> Callable[[pd.DataFrame], pd.Series]
    def build_label_binary_return(
        self,
        price_col: str = "close",
        periods: int = 5,
        threshold: float = 0.0
    ) -> Callable[[pd.DataFrame], pd.Series]
    def get_data_info(self, X: pd.DataFrame, y: pd.Series) -> dict
```

**参数说明**
- `loader`: FeatureLoader 实例
- `feature_names`: 特征名称列表
- `label_fn`: 标签构建函数，接收 DataFrame 返回 Series
- `start_date`: 开始日期（可选），格式为 "YYYY-MM-DD"
- `end_date`: 结束日期（可选），格式为 "YYYY-MM-DD"
- `dropna`: 是否删除包含 NaN 的行/列，默认为 True
- `dropna_axis`: 删除 NaN 的轴向，支持 "rows" 或 "columns"，默认为 "rows"
- `price_col`: 价格列名，默认为 "close"
- `periods`: 前向周期数，默认为 5
- `compound`: 是否使用复合收益率，默认为 False
- `threshold`: 分类阈值，默认为 0.0

**返回值类型**
- `build_xy`: 返回 `Tuple[pd.DataFrame, pd.Series]`，(X, y) 元组
- `build_label_forward_return`: 返回 `Callable[[pd.DataFrame], pd.Series]`，标签构建函数
- `build_label_forward_return_log`: 返回 `Callable[[pd.DataFrame], pd.Series]`，标签构建函数
- `build_label_binary_return`: 返回 `Callable[[pd.DataFrame], pd.Series]`，标签构建函数
- `get_data_info`: 返回 `dict`，包含数据集信息的字典

**异常情况**
- `TypeError`: 如果 loader 不是 FeatureLoader 实例
- `ValueError`: 如果特征名称列表为空或标签构建失败
- `FileNotFoundError`: 如果特征文件不存在

**使用示例**
```python
from quantlab.data.loader import FeatureLoader
from quantlab.data.builder import FeatureBuilder

loader = FeatureLoader(frequency="daily")
builder = FeatureBuilder(loader)

# 定义标签构建函数
def label_fn(df):
    return df["close"].pct_change(5).shift(-5)

# 构建 X 和 y
X, y = builder.build_xy(
    feature_names=["momentum", "value"],
    label_fn=label_fn,
    start_date="2020-01-01",
    end_date="2023-12-31"
)
print(X.shape, y.shape)  # (750, 6000) (750,)

# 创建前向收益率标签构建函数
label_fn = builder.build_label_forward_return(
    price_col="close",
    periods=5,
    compound=False
)
X, y = builder.build_xy(
    feature_names=["momentum"],
    label_fn=label_fn
)
```

**Section sources**
- [data\builder.py](file://src\quantlab\data\builder.py#L19-L429)

### FeatureTransformer
可保存和重放的拟合/转换助手类，支持多种转换方法、fit/transform 模式、特征重放和参数保存。

**类签名**
```python
class FeatureTransformer:
    def __init__(self, specs: Optional[List[Dict[str, Any]]] = None)
    def fit(
        self, 
        df: pd.DataFrame, 
        data_hash: Optional[str] = None, 
        seed: Optional[int] = None,
        auto_hash: bool = False,
    ) -> "FeatureTransformer"
    def transform(self, df: pd.DataFrame, inplace: bool = False) -> pd.DataFrame
    def fit_transform(self, df: pd.DataFrame, inplace: bool = False, **fit_kwargs) -> pd.DataFrame
    def save(self, path: Union[str, Path]) -> None
    @classmethod
    def load(cls, path: Union[str, Path]) -> "FeatureTransformer"
    @property
    def state(self) -> Dict[str, Dict[str, Any]]
    @property
    def is_fitted(self) -> bool
    def get_state(self) -> Dict[str, Dict[str, Any]]
    def copy(self) -> "FeatureTransformer"
```

**参数说明**
- `specs`: 特征规格列表，每个规格包含 column, method, window, quantiles, output, name
- `df`: 要拟合或转换的 DataFrame
- `data_hash`: 输入数据的哈希或版本标识符
- `seed`: 使用的随机种子
- `auto_hash`: 是否自动计算数据哈希
- `inplace`: 是否原地修改 df
- `path`: 保存或加载的路径

**返回值类型**
- `fit`: 返回 self，支持链式调用
- `transform`: 返回 `pd.DataFrame`，包含新特征列的转换后数据
- `fit_transform`: 返回 `pd.DataFrame`，转换后的数据
- `save`: 无返回值
- `load`: 返回 `FeatureTransformer` 实例
- `state`: 返回状态字典
- `is_fitted`: 返回布尔值
- `get_state`: 返回状态的深拷贝
- `copy`: 返回该转换器的深拷贝

**异常情况**
- `TypeError`: 如果 specs 不是列表或字典
- `ValueError`: 如果规格不符合要求
- `TransformError`: 如果必需的列缺失
- `RuntimeError`: 如果转换器尚未被拟合
- `FileNotFoundError`: 如果文件不存在

**使用示例**
```python
from quantlab.data.transformer import FeatureTransformer

# 训练阶段：仅在训练数据上拟合
train_df = pd.read_csv("train.csv", index_col=0, parse_dates=True)
specs = [
    {"column": "momentum", "method": "rolling_zscore", "window": 52},
    {"column": "value", "method": "zscore"},
]
transformer = FeatureTransformer(specs)
train_transformed = transformer.fit_transform(train_df, data_hash="v1.0")
transformer.save("models/feature_params.json")

# 推理阶段：加载并转换，无需重新拟合
transformer2 = FeatureTransformer.load("models/feature_params.json")
test_df = pd.read_csv("test.csv", index_col=0, parse_dates=True)
test_transformed = transformer2.transform(test_df)  # 使用保存的参数
```

**Section sources**
- [data\transformer.py](file://src\quantlab\data\transformer.py#L104-L590)

### 转换函数
提供多种特征转换方法，包括标准化转换、分位数转换和滚动转换。

**函数签名**
```python
def rolling_zscore(series: pd.Series, window: int) -> pd.Series
def rolling_percentile(series: pd.Series, window: int) -> pd.Series
def rolling_sum(series: pd.Series, window: int) -> pd.Series
def zscore(series: pd.Series, mean: float, std: float) -> pd.Series
def minmax_scale(series: pd.Series, min_value: float, max_value: float) -> pd.Series
def quantile_bins(series: pd.Series, boundaries: Iterable[float]) -> pd.Series
```

**参数说明**
- `series`: 输入数据
- `window`: 窗口大小，必须 > 1
- `mean`: 均值参数
- `std`: 标准差参数
- `min_value`: 最小值参数
- `max_value`: 最大值参数
- `boundaries`: 分位数边界（已排序）

**返回值类型**
- 所有函数返回 `pd.Series`

**异常情况**
- 无显式异常，但会返回 NaN 或零值处理特殊情况

**使用示例**
```python
data = pd.Series([1, 2, 3, 4, 5])

# 滚动 Z-Score
result = rolling_zscore(data, window=2)
print(result)

# Min-Max 归一化
result = minmax_scale(data, min_value=1.0, max_value=5.0)
print(result)

# 分位数箱
result = quantile_bins(data, boundaries=[2.0, 4.0])
print(result)
```

**Section sources**
- [data\transforms.py](file://src\quantlab\data\transforms.py#L22-L274)

## 回测引擎模块

### BacktestResult
统一的回测结果对象，所有回测引擎都应返回此格式的结果。

**类签名**
```python
@dataclass
class BacktestResult:
    equity_curve: pd.Series
    trades: pd.DataFrame
    positions: pd.DataFrame
    metrics: Dict[str, Any]
    logs: List[str]
    output_path: Optional[Path]
    run_meta: Dict[str, Any]
    
    def save(self, output_dir: Path) -> Path
    @staticmethod
    def _make_serializable(obj: Any) -> Any
```

**属性说明**
- `equity_curve`: 权益曲线（DatetimeIndex Series）
- `trades`: 交易记录 DataFrame
- `positions`: 持仓记录 DataFrame
- `metrics`: 绩效指标字典（包含 total_return, sharpe, max_drawdown 等）
- `logs`: 运行日志列表
- `output_path`: 输出路径（初始为 None，save() 时设置）
- `run_meta`: 运行元数据字典

**方法说明**
- `save`: 保存回测结果到磁盘
- `_make_serializable`: 将对象转换为 JSON 可序列化的格式

**使用示例**
```python
# 假设从回测引擎获得结果
result = BacktestEngine().run(strategy, start_date, end_date)

# 保存结果
output_dir = Path("results/20231201")
result.save(output_dir)
```

**Section sources**
- [engines\backtest\interface.py](file://src\quantlab\engines\backtest\interface.py#L18-L130)

### BacktestEngine
回测引擎统一接口，所有回测引擎都应继承此类并实现 run() 方法。

**类签名**
```python
class BacktestEngine(ABC):
    @abstractmethod
    def run(
        self,
        strategy: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs
    ) -> BacktestResult:
        pass
```

**参数说明**
- `strategy`: 策略对象（格式由具体引擎定义）
- `start_date`: 回测开始日期
- `end_date`: 回测结束日期
- `initial_capital`: 初始资金（默认 100 万）
- `**kwargs`: 引擎特定参数

**返回值类型**
- `BacktestResult`: 统一的回测结果对象

**异常情况**
- `NotImplementedError`: 子类必须实现此方法

**使用示例**
```python
# 假设有一个具体的回测引擎实现
engine = HikyuuBacktestEngine()
result = engine.run(
    strategy=my_strategy,
    start_date=datetime(2020, 1, 1),
    end_date=datetime(2023, 12, 31),
    initial_capital=1000000
)
```

**Section sources**
- [engines\backtest\interface.py](file://src\quantlab\engines\backtest\interface.py#L132-L170)

## 评估模块

### 因子评估
提供因子有效性评估工具，包括 IC/IR 计算、IC 衰减分析、分层回测和显著性检验。

**类签名**
```python
@dataclass
class FactorReport:
    factor_name: str
    target_name: str
    ic_mean: float
    ic_std: float
    icir: float
    t_stat: float
    p_value: float
    positive_ratio: float
    n_valid: int
    ic_series: pd.Series = field(default_factory=pd.Series)
    ic_decay: Optional[pd.DataFrame] = None
    layered_returns: Optional[pd.DataFrame] = None
    significance: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str
    def to_dict(self) -> Dict[str, Any]

def evaluate_factor(
    factor: pd.Series,
    returns: pd.Series,
    factor_name: str = 'factor',
    target_name: str = 'returns',
    returns_dict: Optional[Dict[str, pd.Series]] = None,
    n_quantiles: int = 5,
    method: str = 'spearman',
    alpha: float = 0.05,
    date_col: Optional[str] = None,
    df: Optional[pd.DataFrame] = None,
) -> FactorReport:
    pass
```

**参数说明**
- `factor`: 因子值序列（DatetimeIndex）
- `returns`: 收益率序列（DatetimeIndex）
- `factor_name`: 因子名称
- `target_name`: 目标名称
- `returns_dict`: 不同持有期的收益率字典（用于 IC 衰减分析）
- `n_quantiles`: 分层数
- `method`: IC 计算方法 ('spearman' 或 'pearson')
- `alpha`: 显著性水平
- `date_col`: 日期列名（用于横截面 IC 计算）
- `df`: 完整数据框（用于横截面 IC 计算）

**返回值类型**
- `evaluate_factor`: 返回 `FactorReport` 对象

**异常情况**
- 无显式异常，但会发出警告处理特殊情况

**使用示例**
```python
factor = pd.Series([0.1, 0.2, -0.1, 0.3], index=dates)
returns = pd.Series([0.05, 0.15, -0.05, 0.25], index=dates)
report = evaluate_factor(factor, returns, factor_name='momentum')
print(report.ic_mean, report.icir)
```

**Section sources**
- [eval\factor.py](file://src\quantlab\eval\factor.py#L37-L393)

### 策略评估
提供策略绩效评估工具，包括收益、风险、交易统计和归因分析。

**类签名**
```python
@dataclass
class StrategyReport:
    strategy_name: str
    total_return: float
    annual_return: float
    volatility: float
    max_drawdown: float
    max_drawdown_duration: int
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    information_ratio: Optional[float] = None
    total_trades: int = 0
    win_rate: Optional[float] = None
    profit_factor: Optional[float] = None
    avg_win: Optional[float] = None
    avg_loss: Optional[float] = None
    attribution: Optional[Dict[str, Any]] = None
    n_periods: int = 0
    risk_free_rate: float = 0.02
    periods_per_year: int = 252
    
    def __str__(self) -> str
    def to_dict(self) -> Dict[str, Any]

def evaluate_strategy(
    backtest_result: 'BacktestResult',
    strategy_name: str = 'Strategy',
    risk_free_rate: float = 0.02,
    periods_per_year: int = 252,
    benchmark_returns: Optional[pd.Series] = None,
) -> StrategyReport:
    pass
```

**参数说明**
- `backtest_result`: 回测结果对象（BacktestResult）
- `strategy_name`: 策略名称
- `risk_free_rate`: 无风险利率（默认 2%）
- `periods_per_year`: 每年交易日数（默认 252）
- `benchmark_returns`: 基准收益率序列（用于计算信息比率）

**返回值类型**
- `evaluate_strategy`: 返回 `StrategyReport` 对象

**异常情况**
- 无显式异常，但会发出警告处理特殊情况

**使用示例**
```python
from quantlab.engines.backtest.interface import BacktestResult
result = BacktestResult(...)  # 回测结果
report = evaluate_strategy(result, strategy_name='MyStrategy')
print(report.sharpe_ratio, report.win_rate)
```

**Section sources**
- [eval\strategy.py](file://src\quantlab\eval\strategy.py#L43-L513)

### 稳健性检验
提供策略稳健性检验工具，包括参数敏感性分析、稳定性分析和 Walk-Forward 验证。

**类签名**
```python
@dataclass
class RobustnessReport:
    param_sensitivity: Optional[ParameterSensitivityResult] = None
    stability: Optional[StabilityAnalysisResult] = None
    walk_forward: Optional[WalkForwardResult] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def summary(self) -> str
    def save(self, output_dir: Path)

@dataclass
class ParameterSensitivityResult:
    param_grid: Dict[str, List[Any]]
    results: List[Dict[str, Any]] = field(default_factory=list)
    best_params: Dict[str, Any] = field(default_factory=dict)
    best_score: float = 0.0
    worst_score: float = 0.0
    avg_score: float = 0.0
    std_score: float = 0.0
    param_importance: Dict[str, float] = field(default_factory=dict)
    
    def to_dataframe(self) -> pd.DataFrame
    def summary(self) -> str

@dataclass
class StabilityAnalysisResult:
    period_results: List[Dict[str, Any]] = field(default_factory=list)
    avg_score: float = 0.0
    std_score: float = 0.0
    min_score: float = 0.0
    max_score: float = 0.0
    stability_score: float = 0.0
    is_stable: bool = False
    stability_threshold: float = 0.7
    
    def to_dataframe(self) -> pd.DataFrame
    def summary(self) -> str

def check_robustness(
    strategy_factory: Callable[[Dict[str, Any]], Any],
    price_data: pd.DataFrame,
    param_grid: Optional[Dict[str, List[Any]]] = None,
    objective: str = 'sharpe_ratio',
    check_param_sensitivity: bool = True,
    check_stability: bool = True,
    check_walk_forward: bool = True,
    n_splits: int = 5,
    stability_periods: Optional[List[Tuple[str, str]]] = None,
    verbose: int = 1,
    **backtest_kwargs
) -> RobustnessReport:
    pass
```

**参数说明**
- `strategy_factory`: 策略工厂函数，接收参数字典返回策略对象
- `price_data`: 价格数据
- `param_grid`: 参数网格，用于参数敏感性分析
- `objective`: 优化目标，默认 'sharpe_ratio'
- `check_param_sensitivity`: 是否执行参数敏感性分析
- `check_stability`: 是否执行稳定性分析
- `check_walk_forward`: 是否执行 Walk-Forward 验证
- `n_splits`: 验证折数
- `stability_periods`: 稳定性分析的时间段列表
- `verbose`: 日志级别
- `**backtest_kwargs`: 传递给回测函数的其他参数

**返回值类型**
- `check_robustness`: 返回 `RobustnessReport` 对象

**异常情况**
- 无显式异常，但会发出警告处理特殊情况

**使用示例**
```python
def strategy_factory(params):
    return MyStrategy(**params)

param_grid = {
    'buy_threshold': [0.02, 0.03, 0.04],
    'sell_threshold': [0.01, 0.02]
}

report = check_robustness(
    strategy_factory=strategy_factory,
    price_data=price_data,
    param_grid=param_grid,
    objective='sharpe_ratio'
)
print(report.summary())
```

**Section sources**
- [eval\robustness.py](file://src\quantlab\eval\robustness.py#L25-L784)

## 核心模块

### ConfigLoader
轻量级配置加载器，提供统一的配置文件加载接口，支持 YAML 和 JSON 格式。

**类签名**
```python
class ConfigLoader:
    @staticmethod
    def load_config(
        config_path: Union[str, Path],
        config_type: str = "auto",
    ) -> Dict[str, Any]
    @staticmethod
    def merge_configs(
        base: Dict[str, Any],
        override: Dict[str, Any],
        deep: bool = True,
    ) -> Dict[str, Any]
    @staticmethod
    def get_nested_value(
        config: Dict[str, Any],
        path: str,
        default: Optional[Any] = None,
    ) -> Any
    @staticmethod
    def set_nested_value(
        config: Dict[str, Any],
        path: str,
        value: Any,
    ) -> Dict[str, Any]
```

**参数说明**
- `config_path`: 配置文件路径
- `config_type`: 配置文件类型 ('yaml', 'json', 'auto')
- `base`: 基础配置字典
- `override`: 覆盖配置字典
- `deep`: 是否对嵌套字典进行深度合并
- `config`: 配置字典
- `path`: 点号分隔的路径
- `default`: 路径不存在时返回的默认值
- `value`: 要设置的值

**返回值类型**
- `load_config`: 返回 `Dict[str, Any]`，加载的配置字典
- `merge_configs`: 返回 `Dict[str, Any]`，合并后的配置字典
- `get_nested_value`: 返回 `Any`，指定路径的值
- `set_nested_value`: 返回 `Dict[str, Any]`，修改后的配置字典

**异常情况**
- `ConfigNotFoundError`: 配置文件不存在
- `ConfigParseError`: 配置文件解析失败
- `ValueError`: 不支持的配置文件类型

**使用示例**
```python
# 加载配置文件
config = ConfigLoader.load_config("configs/default.yaml")

# 合并配置
base = {"a": 1, "b": {"x": 1, "y": 2}}
override = {"b": {"x": 10}, "c": 3}
merged = ConfigLoader.merge_configs(base, override)

# 获取嵌套值
lr = ConfigLoader.get_nested_value(config, "model.lr")

# 设置嵌套值
ConfigLoader.set_nested_value(config, "model.lr", 0.001)
```

**Section sources**
- [core\config.py](file://src\quantlab\core\config.py#L60-L435)

## 命令行接口

QuantLab 提供统一的命令行接口，用于运行常见任务。

**可用命令**
- `data-pipeline`: 运行 data_infra pipeline 以生成特征
- `multi-index`: 运行 MultiIndexTimingPipeline 实验
- `factor-combo`: 运行 FactorCombinationPipeline 实验
- `single`: 运行 SingleStrategyRunner

**使用方法**
```bash
# 在安装后使用
quantlab --task <task_name> [--output-dir <path>]

# 或直接运行
python -m quantlab.cli --task <task_name> [--output-dir <path>]
```

**选项说明**
- `--task`, `-t`: 要执行的任务，必须指定
- `--output-dir`, `-o`: 覆盖默认输出目录

**使用示例**
```bash
# 运行数据管道
quantlab --task data-pipeline --output-dir ./results/data_pipeline

# 运行多指数时序策略实验
quantlab --task multi-index --output-dir ./results/multi_index

# 运行单策略回测
quantlab --task single --output-dir ./results/single
```

**Section sources**
- [cli.py](file://src\quantlab\cli.py#L1-L220)