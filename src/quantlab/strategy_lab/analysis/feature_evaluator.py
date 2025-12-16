"""
特征评估 API 模块
=================

将 feature_exploration.ipynb 中的核心逻辑抽取为可复用的 API。

核心组件:
- TargetBuilder: 收益率目标构建（多周期、超额收益、分类标签）
- ICAnalyzer: IC 分析及预处理
- FeatureReducer: 特征约简（稳定性筛选 + 冗余剔除 + 降维）
- FeatureSelector: 组内 PK 选代表

使用示例:
    from quantlab.strategy_lab.analysis.feature_evaluator import (
        load_feature_metadata, TargetBuilder, ICAnalyzer, FeatureReducer
    )
    
    # 加载元数据
    metadata = load_feature_metadata()
    
    # 构建目标
    builder = TargetBuilder(df, index_col='index_close')
    df = builder.build_forward_returns()
    
    # 分析 IC
    analyzer = ICAnalyzer(df, feature_cols, target_cols)
    ic_results = analyzer.run()
    
    # 特征约简
    reducer = FeatureReducer(df, feature_cols)
    reduced_features = reducer.run_full_reduction()
"""

import warnings
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats
import yaml

from data_infra.connection import get_connection_manager

logger = logging.getLogger(__name__)


# ============================================================================
# 元数据加载
# ============================================================================

def get_default_metadata_path() -> Path:
    """获取默认元数据文件路径"""
    return Path(__file__).parent.parent / 'configs' / 'feature_metadata.yaml'


def load_feature_metadata(path: Optional[Union[str, Path]] = None) -> Dict:
    """
    加载特征元数据配置

    参数
    ----------
    path : Optional[Union[str, Path]]
        YAML 文件路径，None 则使用默认路径

    返回值
    -------
    Dict
        完整的元数据字典
    """
    if path is None:
        path = get_default_metadata_path()
    path = Path(path)
    
    if not path.exists():
        warnings.warn(f"元数据文件不存在: {path}，返回空配置")
        return {}
    
    with open(path, 'r', encoding='utf-8') as f:
        metadata = yaml.safe_load(f)
    
    return metadata


def get_scoring_config(metadata: Optional[Dict] = None) -> Dict:
    """
    获取评分函数配置

    参数
    ----------
    metadata : Optional[Dict]
        元数据字典，None 则重新加载

    返回值
    -------
    Dict
        评分配置字典，包含 weights/thresholds/selection
    """
    if metadata is None:
        metadata = load_feature_metadata()
    
    default_config = {
        'weights': {'ic': 0.40, 'stability': 0.30, 'significance': 0.30},
        'thresholds': {
            'ic_max_score': 0.30, 'stability_max_score': 5.0,
            'p_value_strong': 0.01, 'p_value_weak': 0.05, 'p_value_marginal': 0.10
        },
        'selection': {'min_score': 0.15, 'corr_threshold': 0.85, 'top_k_per_group': 2}
    }
    
    return metadata.get('scoring_config', default_config)


def get_indicator_info(indicator_name: str, metadata: Optional[Dict] = None) -> Dict:
    """
    查询单个指标的元数据

    参数
    ----------
    indicator_name : str
        指标名称
    metadata : Optional[Dict]
        元数据字典

    返回值
    -------
    Dict
        包含 theme/logic/direction/desc 的字典
    """
    if metadata is None:
        metadata = load_feature_metadata()
    
    for theme_key, theme_data in metadata.items():
        if theme_key == 'scoring_config':
            continue
        if not isinstance(theme_data, dict):
            continue
            
        indicators = theme_data.get('indicators', {})
        if indicator_name in indicators:
            info = indicators[indicator_name].copy()
            info['theme'] = theme_data.get('theme', theme_key)
            return info
    
    return {'theme': 'unknown', 'logic': 'neutral', 'direction': 'adaptive', 'desc': ''}


# ============================================================================
# 目标构建器
# ============================================================================

@dataclass
class TargetConfig:
    """目标构建配置"""
    periods: List[str] = field(default_factory=lambda: ['1W', '2W', '1M', '3M'])
    benchmark_cols: List[str] = field(default_factory=list)
    classification_thresholds: Dict[str, List[float]] = field(default_factory=dict)
    # 推荐用于分析的目标列表
    analysis_targets: List[str] = field(default_factory=lambda: [
        'fwd_ret_1W', 'fwd_ret_2W', 'fwd_ret_1M', 'fwd_ret_3M'
    ])


class TargetBuilder:
    """
    收益率目标构建器
    
    支持:
    1. 多周期前瞻收益率 (fwd_ret_1W, fwd_ret_2W, ...)
    2. 超额收益率（相对基准）
    3. 分类标签（涨/跌/震荡）
    
    Examples:
        builder = TargetBuilder(df, index_col='index_close')
        df = builder.build_forward_returns(['1W', '2W', '1M', '3M'])
        df = builder.build_excess_returns('benchmark_close', periods=['1M'])
        df = builder.build_classification_labels('fwd_ret_1M', thresholds=[-0.02, 0.02])
    """
    
    # 周期映射：期间名称 -> 交易日数
    PERIOD_MAP = {
        '1D': 1, '3D': 3, '1W': 5, '2W': 10,
        '1M': 20, '2M': 40, '3M': 60, '6M': 120, '1Y': 240
    }
    
    def __init__(self, df: pd.DataFrame, index_col: str = 'index_close',
                 date_col: str = 'date', conn_mgr: Optional[Any] = None):
        """
        参数
        ----------
        df : pd.DataFrame
            数据框，需包含日期和指数收盘价
        index_col : str
            指数收盘价列名
        date_col : str
            日期列名
        """
        self.df = df.copy()
        self.index_col = index_col
        self.date_col = date_col
        # 可选的数据库连接管理器，用于从数据库构建目标
        self.conn_mgr = conn_mgr
        self._ensure_sorted()
    
    def _ensure_sorted(self):
        """确保按日期排序"""
        if self.date_col in self.df.columns:
            self.df = self.df.sort_values(self.date_col).reset_index(drop=True)
    
    def build_forward_returns(self, periods: Optional[List[str]] = None,
                               price_col: Optional[str] = None) -> pd.DataFrame:
        """
        构建多周期前瞻收益率

        参数
        ----------
        periods : Optional[List[str]]
            周期列表，如 ['1W', '2W', '1M']
        price_col : Optional[str]
            价格列，默认使用 index_col

        返回值
        -------
        pd.DataFrame
            添加了 fwd_ret_XXX 列的 DataFrame
        """
        periods = periods or ['1W', '2W', '1M', '3M']
        price_col = price_col or self.index_col
        
        if price_col not in self.df.columns:
            raise ValueError(f"价格列 {price_col} 不存在")
        
        for period in periods:
            if period not in self.PERIOD_MAP:
                warnings.warn(f"未知周期 {period}，跳过")
                continue
            
            n_days = self.PERIOD_MAP[period]
            col_name = f'fwd_ret_{period}'
            
            # 计算 n 日后价格的收益率
            future_price = self.df[price_col].shift(-n_days)
            self.df[col_name] = future_price / self.df[price_col] - 1
        
        return self.df
    
    def build_excess_returns(self, benchmark_col: str,
                              periods: Optional[List[str]] = None,
                              price_col: Optional[str] = None) -> pd.DataFrame:
        """
        构建超额收益率（相对基准）

        参数
        ----------
        benchmark_col : str
            基准价格列
        periods : Optional[List[str]]
            周期列表
        price_col : Optional[str]
            资产价格列

        返回值
        -------
        pd.DataFrame
            添加了 fwd_excess_ret_XXX 列的 DataFrame
        """
        periods = periods or ['1W', '2W', '1M', '3M']
        price_col = price_col or self.index_col
        
        if benchmark_col not in self.df.columns:
            raise ValueError(f"基准列 {benchmark_col} 不存在")
        
        for period in periods:
            if period not in self.PERIOD_MAP:
                continue
            
            n_days = self.PERIOD_MAP[period]
            
            # 资产收益
            future_price = self.df[price_col].shift(-n_days)
            asset_ret = future_price / self.df[price_col] - 1
            
            # 基准收益
            future_bench = self.df[benchmark_col].shift(-n_days)
            bench_ret = future_bench / self.df[benchmark_col] - 1
            
            col_name = f'fwd_excess_ret_{period}'
            self.df[col_name] = asset_ret - bench_ret
        
        return self.df
    
    def build_classification_labels(self, return_col: str,
                                     thresholds: Optional[List[float]] = None,
                                     labels: Optional[List[int]] = None) -> pd.DataFrame:
        """
        构建分类标签

        参数
        ----------
        return_col : str
            收益率列名
        thresholds : Optional[List[float]]
            分界点列表，如 [-0.02, 0.02] 表示三分类
        labels : Optional[List[int]]
            标签值，如 [0, 1, 2] 或 [-1, 0, 1]

        返回值
        -------
        pd.DataFrame
            添加了 label_XXX 列的 DataFrame
        """
        thresholds = thresholds or [-0.02, 0.02]
        labels = labels or list(range(len(thresholds) + 1))
        
        if return_col not in self.df.columns:
            raise ValueError(f"收益率列 {return_col} 不存在")
        
        col_name = f'label_{return_col}'
        self.df[col_name] = pd.cut(
            self.df[return_col],
            bins=[-np.inf] + thresholds + [np.inf],
            labels=labels
        )
        
        return self.df
    
    def get_result(self) -> pd.DataFrame:
        """返回构建后的 DataFrame"""
        return self.df

    # ------------------------------------------------------------------
    # 基于数据库的指数收益率目标构建
    # ------------------------------------------------------------------

    def _get_conn_mgr(self) -> Any:
        """
        获取数据库连接管理器。
        
        优先使用初始化时传入的 conn_mgr，否则使用默认配置创建。
        """
        if self.conn_mgr is not None:
            return self.conn_mgr
        # 默认使用全局连接管理器
        return get_connection_manager()

    def _load_index_price_from_db(
        self,
        ts_code: str,
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> pd.Series:
        """
        从 tushare.index_factor_pro 加载指定指数的收盘价序列。
        
        Returns:
            pd.Series: index 为交易日期（datetime64[ns]），值为收盘价（float）
        """
        conn_mgr = self._get_conn_mgr()

        where_clauses = [f"ts_code = '{ts_code}'"]
        if start_date:
            where_clauses.append(f"trade_date >= '{start_date}'")
        if end_date:
            where_clauses.append(f"trade_date <= '{end_date}'")
        where_sql = " AND ".join(where_clauses)

        query = f"""
        SELECT trade_date, close
        FROM tushare.index_factor_pro
        WHERE {where_sql}
        ORDER BY trade_date
        """
        price_df = conn_mgr.query_to_dataframe(query)
        if price_df.empty:
            warnings.warn(f"[TargetBuilder] 从 tushare.index_factor_pro 未获取到 {ts_code} 的价格数据")
            return pd.Series(dtype=float)

        price_df['trade_date'] = pd.to_datetime(price_df['trade_date'])
        price_df = price_df.sort_values('trade_date')
        price_df['close'] = pd.to_numeric(price_df['close'], errors='coerce')
        price_df = price_df.dropna(subset=['close'])

        price_series = price_df.set_index('trade_date')['close']
        price_series.name = ts_code
        return price_series

    def _load_shibor_1w_from_db(
        self,
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> pd.Series:
        """
        从 tushare.macro_shibor 加载 1W Shibor 作为无风险收益率（年化）。
        
        返回日频无风险利率（年化转日度近似为 r_annual / 252）。
        """
        conn_mgr = self._get_conn_mgr()

        where_clauses = []
        if start_date:
            where_clauses.append(f"date >= '{start_date}'")
        if end_date:
            where_clauses.append(f"date <= '{end_date}'")
        where_sql = " AND ".join(where_clauses) or "TRUE"

        query = f'''
        SELECT date, "1w" AS shibor_1w
        FROM tushare.macro_shibor
        WHERE {where_sql}
        ORDER BY date
        '''
        rf_df = conn_mgr.query_to_dataframe(query)
        if rf_df.empty:
            warnings.warn("[TargetBuilder] 从 tushare.macro_shibor 未获取到 Shibor 1W 数据，"
                          "将无法构建超额无风险收益")
            return pd.Series(dtype=float)

        rf_df['date'] = pd.to_datetime(rf_df['date'])
        rf_df = rf_df.sort_values('date')
        rf_df['shibor_1w'] = pd.to_numeric(rf_df['shibor_1w'], errors='coerce')
        rf_df = rf_df.dropna(subset=['shibor_1w'])

        # 年化利率(%)->日度无风险收益率(小数)
        rf_daily = rf_df['shibor_1w'] / 100.0 / 252.0
        rf_daily.index = rf_df['date']
        rf_daily.name = 'rf_daily'
        return rf_daily

    @staticmethod
    def _compute_forward_return_series(price_series: pd.Series, horizon_days: int) -> pd.Series:
        """
        按给定交易日数计算前瞻收益率（与 notebook 中 TargetBuilder 保持一致）。
        """
        return price_series.pct_change(periods=horizon_days).shift(-horizon_days)

    @staticmethod
    def _compute_excess_return_series(
        target_returns: pd.Series,
        rf_daily: Optional[pd.Series],
        horizon_days: int,
    ) -> pd.Series:
        """
        计算相对无风险收益率的超额收益。
        
        若 rf_daily 为空，则使用默认 3%/年 作为无风险利率。
        """
        if rf_daily is None or rf_daily.empty:
            rf_daily_const = 0.03 / 252.0
            rf_cumulative = pd.Series(rf_daily_const * horizon_days, index=target_returns.index)
        else:
            # 对齐到目标收益的日期索引并向前填充
            rf_aligned = rf_daily.reindex(target_returns.index).ffill()
            rf_cumulative = rf_aligned.rolling(window=horizon_days).sum().shift(-horizon_days)

        return target_returns - rf_cumulative

    def build_index_targets_from_db(
        self,
        ts_code: str = '000985.CSI',
        periods: Optional[List[str]] = None,
        return_type: str = 'absolute',  # 'absolute' 或 'excess_rf'
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        suffix: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        使用数据库中的真实指数价格 + Shibor(1W) 构建前瞻收益目标。
        
        设计目标：
        - 保留原有自定义 price_col/benchmark_col 的用法；
        - 在此基础上，提供一个便捷接口，直接以中证全指等真实指数为目标。
        
        Args:
            ts_code: 指数代码，例如 '000985.CSI'（中证全指）
            periods: 周期列表，如 ['1W', '2W', '1M', '3M']
            return_type: 收益类型：
                - 'absolute': 绝对收益率
                - 'excess_rf': 相对无风险（Shibor 1W）的超额收益
            start_date: 起始日期（YYYY-MM-DD），None 则使用 df 的最小日期
            end_date: 结束日期（YYYY-MM-DD），None 则使用 df 的最大日期
            suffix: 自定义列名后缀；None 时：
                - absolute: 无后缀
                - excess_rf: 使用 '_exRF'
        
        Returns:
            包含新增 fwd_ret_XXX[[_exRF]] 列的 DataFrame（与 self.df 在日期上左连接）
        """
        periods = periods or ['1W', '2W', '1M', '3M']

        # 确保存在用于对齐的日期列；若不存在则从索引创建
        if self.date_col not in self.df.columns:
            self.df[self.date_col] = self.df.index

        # 推断默认起止日期：以特征数据的时间范围为准
        date_series = pd.to_datetime(self.df[self.date_col])
        if start_date is None and not date_series.empty:
            start_date = date_series.min().strftime('%Y-%m-%d')
        if end_date is None and not date_series.empty:
            end_date = date_series.max().strftime('%Y-%m-%d')

        # 1) 加载指数价格
        price_series = self._load_index_price_from_db(ts_code, start_date, end_date)
        if price_series.empty:
            warnings.warn("[TargetBuilder] 未构建任何指数目标，保持原始 DataFrame 不变")
            return self.df

        # 2) 如需超额收益，则加载无风险利率（Shibor 1W）
        rf_daily: Optional[pd.Series] = None
        if return_type == 'excess_rf':
            rf_daily = self._load_shibor_1w_from_db(start_date, end_date)

        # 默认后缀：absolute 无，excess_rf 为 _exRF
        if suffix is None:
            suffix = '' if return_type == 'absolute' else '_exRF'

        # 3) 逐周期构建收益序列
        targets = pd.DataFrame(index=price_series.index)
        for period in periods:
            if period not in self.PERIOD_MAP:
                warnings.warn(f"[TargetBuilder] 未知周期 {period}，已跳过")
                continue

            n_days = self.PERIOD_MAP[period]
            raw_ret = self._compute_forward_return_series(price_series, n_days)

            if return_type == 'absolute':
                final_ret = raw_ret
            elif return_type == 'excess_rf':
                final_ret = self._compute_excess_return_series(raw_ret, rf_daily, n_days)
            else:
                raise ValueError(f"不支持的 return_type: {return_type}")

            col_name = f'fwd_ret_{period}{suffix}'
            targets[col_name] = final_ret

        # 4) 将目标与原始 df 在日期维度对齐（左连接，保留全部特征行）
        targets = targets.reset_index()
        # price_series.index 名为 DatetimeIndex，reset_index 后列名为 'index'
        # 将其统一重命名为 self.date_col 以便 merge。
        if self.date_col in targets.columns:
            date_col_name = self.date_col
        elif 'index' in targets.columns:
            date_col_name = 'index'
        elif 'trade_date' in targets.columns:
            date_col_name = 'trade_date'
        else:
            raise ValueError("[TargetBuilder] 无法识别指数价格数据中的日期列用于对齐")

        if date_col_name != self.date_col:
            targets = targets.rename(columns={date_col_name: self.date_col})

        self.df[self.date_col] = pd.to_datetime(self.df[self.date_col])
        targets[self.date_col] = pd.to_datetime(targets[self.date_col])

        self.df = self.df.merge(targets, on=self.date_col, how='left')
        self._ensure_sorted()
        return self.df


# ============================================================================
# IC 分析器
# ============================================================================

@dataclass
class ICResult:
    """IC 分析结果"""
    feature: str
    target: str
    ic_mean: float
    ic_std: float
    icir: float
    t_stat: float
    p_value: float
    sign_ratio: float  # 正（或负）占比
    n_valid: int  # 有效样本数


class ICAnalyzer:
    """
    IC (Information Coefficient) 分析器
    
    计算每个特征与目标的 IC 统计量，支持预处理和批量分析。
    
    Examples:
        analyzer = ICAnalyzer(df, feature_cols=['feat1', 'feat2'], 
                              target_cols=['fwd_ret_1M'])
        results = analyzer.run()
        summary = analyzer.get_summary()
    """
    
    def __init__(self, df: pd.DataFrame,
                 feature_cols: List[str],
                 target_cols: List[str],
                 date_col: Optional[str] = None,
                 min_obs: int = 100):
        """
        参数
        ----------
        df : pd.DataFrame
            数据框
        feature_cols : List[str]
            特征列列表
        target_cols : List[str]
            目标列列表
        date_col : Optional[str]
            日期列名，None 则使用索引
        min_obs : int
            最小观测数
        """
        self.df = df.copy()
        self.feature_cols = list(feature_cols)
        self.target_cols = list(target_cols)
        self.min_obs = min_obs
        
        # 处理日期列：如果未指定或不存在，尝试从索引创建
        if date_col and date_col in self.df.columns:
            self.date_col = date_col
        else:
            # 日期在索引中，创建一个临时列
            self.date_col = '__date_index__'
            self.df[self.date_col] = self.df.index
        
        self.results: List[ICResult] = []
        self._valid_features: List[str] = []
    
    def preprocess(self, max_nan_ratio: float = 0.8,
                   min_variance: float = 1e-10) -> 'ICAnalyzer':
        """
        预处理：移除高缺失/常数列的特征
        
        Args:
            max_nan_ratio: 最大允许缺失比例
            min_variance: 最小方差阈值
            
        Returns:
            self，支持链式调用
        """
        # --- 1) 先清理目标列，避免后续 KeyError ---
        # 只保留在 df 中且非 None 的目标列
        original_targets = list(self.target_cols)
        self.target_cols = [
            col for col in self.target_cols
            if col is not None and col in self.df.columns
        ]
        removed_targets = set(original_targets) - set(self.target_cols)
        if removed_targets:
            logger.info(
                f"[ICAnalyzer] 预处理移除无效目标列: "
                f"{', '.join(str(c) for c in removed_targets)}"
            )
        
        # 如果所有目标列都被移除，则直接返回（后续 run 会返回空结果）
        if not self.target_cols:
            logger.warning("[ICAnalyzer] 警告: 无有效目标列，IC 分析将跳过")
            self._valid_features = []
            self.feature_cols = []
            return self
        
        # --- 2) 清理特征列 ---
        valid_features = []
        n_total = len(self.df)
        
        for col in self.feature_cols:
            if col not in self.df.columns:
                continue
            
            series = self.df[col]
            nan_ratio = series.isna().sum() / n_total
            
            # 跳过高缺失
            if nan_ratio > max_nan_ratio:
                continue
            
            # 跳过常数列
            if series.dropna().var() < min_variance:
                continue
            
            # 跳过样本不足
            if series.dropna().shape[0] < self.min_obs:
                continue
            
            valid_features.append(col)
        
        n_removed = len(self.feature_cols) - len(valid_features)
        if n_removed > 0:
            logger.info(f"[ICAnalyzer] 预处理移除 {n_removed} 个无效特征，剩余 {len(valid_features)} 个")
        
        self._valid_features = valid_features
        self.feature_cols = valid_features
        
        return self
    
    def _compute_ic(self, feature: str, target: str) -> Optional[ICResult]:
        """计算单个特征-目标对的 IC"""
        # 有效数据
        valid_mask = self.df[[feature, target]].notna().all(axis=1)
        x = self.df.loc[valid_mask, feature].values
        y = self.df.loc[valid_mask, target].values
        
        if len(x) < self.min_obs:
            return None
        
        try:
            # Spearman IC
            ic, p_value = stats.spearmanr(x, y)
            
            if np.isnan(ic):
                return None
            
            return ICResult(
                feature=feature,
                target=target,
                ic_mean=ic,
                ic_std=0.0,  # 单截面无 std
                icir=0.0,
                t_stat=ic * np.sqrt(len(x) - 2) / np.sqrt(1 - ic**2) if abs(ic) < 1 else 0,
                p_value=p_value,
                sign_ratio=1.0 if ic >= 0 else 0.0,
                n_valid=len(x)
            )
        except Exception:
            return None
    
    def _compute_rolling_ic(self, feature: str, target: str,
                            window: int = 20) -> Optional[ICResult]:
        """计算滚动 IC（时序稳定性）"""
        valid_mask = self.df[[feature, target]].notna().all(axis=1)
        sub_df = self.df.loc[valid_mask, [feature, target, self.date_col]].copy()
        
        if len(sub_df) < window * 2:
            return self._compute_ic(feature, target)
        
        # 滚动计算 IC
        ic_list = []
        for i in range(window, len(sub_df)):
            window_df = sub_df.iloc[i-window:i]
            try:
                ic, _ = stats.spearmanr(window_df[feature], window_df[target])
                if not np.isnan(ic):
                    ic_list.append(ic)
            except Exception:
                continue
        
        if len(ic_list) < 10:
            return self._compute_ic(feature, target)
        
        ic_arr = np.array(ic_list)
        ic_mean = np.mean(ic_arr)
        ic_std = np.std(ic_arr)
        icir = ic_mean / ic_std if ic_std > 0 else 0
        
        # t 检验
        t_stat, p_value = stats.ttest_1samp(ic_arr, 0)
        
        # 符号一致性
        sign_ratio = np.sum(ic_arr > 0) / len(ic_arr) if ic_mean >= 0 else np.sum(ic_arr < 0) / len(ic_arr)
        
        return ICResult(
            feature=feature,
            target=target,
            ic_mean=ic_mean,
            ic_std=ic_std,
            icir=icir,
            t_stat=t_stat,
            p_value=p_value,
            sign_ratio=sign_ratio,
            n_valid=len(sub_df)
        )
    
    def run(self, use_rolling: bool = True, window: int = 20) -> List[ICResult]:
        """
        执行 IC 分析

        参数
        ----------
        use_rolling : bool
            是否使用滚动窗口计算
        window : int
            滚动窗口大小

        返回值
        -------
        List[ICResult]
            ICResult 列表
        """
        self.results = []
        
        for feature in self.feature_cols:
            for target in self.target_cols:
                if use_rolling:
                    result = self._compute_rolling_ic(feature, target, window)
                else:
                    result = self._compute_ic(feature, target)
                
                if result is not None:
                    self.results.append(result)
        
        logger.info(f"[ICAnalyzer] 完成 {len(self.results)} 对特征-目标 IC 分析")
        return self.results
    
    def get_summary(self) -> pd.DataFrame:
        """获取汇总表"""
        if not self.results:
            return pd.DataFrame()
        
        return pd.DataFrame([
            {
                'feature': r.feature,
                'target': r.target,
                'IC_mean': r.ic_mean,
                'IC_std': r.ic_std,
                'ICIR': r.icir,
                't_stat': r.t_stat,
                'p_value': r.p_value,
                'sign_ratio': r.sign_ratio,
                'n_valid': r.n_valid
            }
            for r in self.results
        ])
    
    def get_effective_features(self, ic_threshold: float = 0.02,
                                p_threshold: float = 0.10) -> List[str]:
        """
        筛选有效特征
        
        Args:
            ic_threshold: IC 绝对值阈值
            p_threshold: p 值阈值
            
        Returns:
            有效特征名列表
        """
        effective = set()
        for r in self.results:
            if abs(r.ic_mean) >= ic_threshold and r.p_value <= p_threshold:
                effective.add(r.feature)
        return list(effective)


# ============================================================================
# 特征约简器
# ============================================================================

class FeatureReducer:
    """
    特征约简器
    
    三阶段筛选:
    1. 稳定性筛选：基于 IC 的 t 检验
    2. 冗余剔除：基于相关性聚类
    3. 降维（可选）：PCA 或组内 PK
    
    Examples:
        reducer = FeatureReducer(df, feature_cols)
        reduced = reducer.run_full_reduction(use_pca=False)
    """
    
    def __init__(self, df: pd.DataFrame,
                 feature_cols: List[str],
                 target_col: str = 'fwd_ret_1M'):
        """
        参数
        ----------
        df : pd.DataFrame
            数据框
        feature_cols : List[str]
            特征列列表
        target_col : str
            目标列（用于计算 IC）
        """
        self.df = df.copy()
        self.feature_cols = list(feature_cols)
        self.target_col = target_col
        
        self._stable_features: List[str] = []
        self._unique_features: List[str] = []
        self._final_features: List[str] = []
        self._theme_stats: Dict[str, Dict] = {}
    
    def stability_filter(self, p_threshold: float = 0.10) -> List[str]:
        """
        稳定性筛选
        
        基于 IC 的 t 检验，筛选统计显著的特征。
        
        Args:
            p_threshold: p 值阈值
            
        Returns:
            通过筛选的特征列表
        """
        analyzer = ICAnalyzer(self.df, self.feature_cols, [self.target_col])
        analyzer.preprocess()
        analyzer.run()
        
        self._stable_features = analyzer.get_effective_features(
            ic_threshold=0.0, p_threshold=p_threshold
        )
        
        logger.info(f"[FeatureReducer] 稳定性筛选: {len(self.feature_cols)} → {len(self._stable_features)}")
        return self._stable_features
    
    def redundancy_filter(self, features: Optional[List[str]] = None,
                          corr_threshold: float = 0.85) -> List[str]:
        """
        冗余剔除
        
        基于相关性矩阵，保留每组中 IC 最高的特征。
        
        Args:
            features: 待筛选特征，None 则使用稳定性筛选结果
            corr_threshold: 相关性阈值
            
        Returns:
            去重后的特征列表
        """
        features = features or self._stable_features
        if not features:
            return []
        
        # 计算相关性矩阵
        sub_df = self.df[features].dropna()
        if len(sub_df) < 10:
            return features
        
        corr_matrix = sub_df.corr().abs()
        
        # 贪婪去重
        selected = []
        remaining = set(features)
        
        while remaining:
            # 选择第一个
            candidate = list(remaining)[0]
            selected.append(candidate)
            remaining.remove(candidate)
            
            # 移除高相关的
            to_remove = set()
            for feat in remaining:
                if feat in corr_matrix.columns and candidate in corr_matrix.columns:
                    if corr_matrix.loc[candidate, feat] >= corr_threshold:
                        to_remove.add(feat)
            
            remaining -= to_remove
        
        self._unique_features = selected
        logger.info(f"[FeatureReducer] 冗余剔除: {len(features)} → {len(selected)}")
        return selected
    
    def run_full_reduction(self, use_pca: bool = False,
                           n_components: int = 10,
                           p_threshold: float = 0.10,
                           corr_threshold: float = 0.85) -> List[str]:
        """
        完整约简流程
        
        Args:
            use_pca: 是否使用 PCA 降维，默认 False（保留可解释性）
            n_components: PCA 成分数
            p_threshold: 稳定性筛选 p 值阈值
            corr_threshold: 冗余剔除相关性阈值
            
        Returns:
            最终特征列表
        """
        # Step 1: 稳定性筛选
        stable = self.stability_filter(p_threshold)
        
        # Step 2: 冗余剔除
        unique = self.redundancy_filter(stable, corr_threshold)
        
        # Step 3: 可选 PCA
        if use_pca and len(unique) > n_components:
            from sklearn.decomposition import PCA
            from sklearn.preprocessing import StandardScaler
            
            sub_df = self.df[unique].dropna()
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(sub_df)
            
            pca = PCA(n_components=n_components)
            X_pca = pca.fit_transform(X_scaled)
            
            # 创建 PCA 列
            pca_cols = [f'PC_{i+1}' for i in range(n_components)]
            for i, col in enumerate(pca_cols):
                self.df.loc[sub_df.index, col] = X_pca[:, i]
            
            self._final_features = pca_cols
            logger.info(f"[FeatureReducer] PCA 降维: {len(unique)} → {n_components}")
        else:
            self._final_features = unique
        
        # 计算 theme 统计
        self._compute_theme_stats()
        
        return self._final_features
    
    def _compute_theme_stats(self):
        """计算每个 theme 的特征数变化"""
        metadata = load_feature_metadata()
        
        original_counts = {}
        final_counts = {}
        
        for feat in self.feature_cols:
            info = get_indicator_info(feat, metadata)
            theme = info.get('theme', 'unknown')
            original_counts[theme] = original_counts.get(theme, 0) + 1
        
        for feat in self._final_features:
            info = get_indicator_info(feat, metadata)
            theme = info.get('theme', 'unknown')
            final_counts[theme] = final_counts.get(theme, 0) + 1
        
        all_themes = set(original_counts.keys()) | set(final_counts.keys())
        
        self._theme_stats = {
            theme: {
                'original': original_counts.get(theme, 0),
                'final': final_counts.get(theme, 0),
                'reduction_ratio': 1 - final_counts.get(theme, 0) / max(original_counts.get(theme, 1), 1)
            }
            for theme in all_themes
        }
    
    def get_theme_report(self) -> pd.DataFrame:
        """获取 theme 级别的约简报告"""
        if not self._theme_stats:
            self._compute_theme_stats()
        
        return pd.DataFrame([
            {
                'theme': theme,
                'original_count': stats['original'],
                'final_count': stats['final'],
                'reduction_ratio': f"{stats['reduction_ratio']:.1%}"
            }
            for theme, stats in self._theme_stats.items()
        ]).sort_values('original_count', ascending=False)
    
    def get_result_df(self) -> pd.DataFrame:
        """获取添加了最终特征的 DataFrame"""
        return self.df


# ============================================================================
# 特征选择器（组内 PK）
# ============================================================================

@dataclass
class FeatureScore:
    """特征评分结果"""
    feature: str
    theme: str
    logic: str
    ic_score: float
    stability_score: float
    significance_score: float
    total_score: float
    rank_in_group: int
    selected: bool


class FeatureSelector:
    """
    组内 PK 特征选择器
    
    基于 theme 分组，在每组内按评分选取代表性特征。
    
    评分公式（可配置）:
        score = w_ic * normalized_ic + w_stab * normalized_stability + w_sig * significance_score
    
    Examples:
        selector = FeatureSelector(ic_results, metadata)
        selected = selector.select_top_k(k=2)
        report = selector.get_report()
    """
    
    def __init__(self, ic_results: List[ICResult],
                 metadata: Optional[Dict] = None,
                 scoring_config: Optional[Dict] = None):
        """
        参数
        ----------
        ic_results : List[ICResult]
            ICAnalyzer 的结果
        metadata : Optional[Dict]
            特征元数据
        scoring_config : Optional[Dict]
            评分配置
        """
        self.ic_results = ic_results
        self.metadata = metadata or load_feature_metadata()
        self.scoring_config = scoring_config or get_scoring_config(self.metadata)
        
        self.scores: List[FeatureScore] = []
    
    def compute_scores(self, target: str = 'fwd_ret_1M') -> List[FeatureScore]:
        """
        计算所有特征的评分
        
        Args:
            target: 目标列名，用于筛选 IC 结果
            
        Returns:
            FeatureScore 列表
        """
        weights = self.scoring_config['weights']
        thresholds = self.scoring_config['thresholds']
        
        # 筛选目标
        target_results = [r for r in self.ic_results if r.target == target]
        if not target_results:
            target_results = self.ic_results
        
        # 计算评分
        self.scores = []
        for r in target_results:
            info = get_indicator_info(r.feature, self.metadata)
            
            # IC 评分（归一化）
            ic_score = min(abs(r.ic_mean) / thresholds['ic_max_score'], 1.0)
            
            # 稳定性评分
            stability_score = min(abs(r.icir) / thresholds['stability_max_score'], 1.0)
            
            # 显著性评分
            if r.p_value <= thresholds['p_value_strong']:
                significance_score = 1.0
            elif r.p_value <= thresholds['p_value_weak']:
                significance_score = 0.7
            elif r.p_value <= thresholds['p_value_marginal']:
                significance_score = 0.4
            else:
                significance_score = 0.0
            
            # 加权总分
            total_score = (
                weights['ic'] * ic_score +
                weights['stability'] * stability_score +
                weights['significance'] * significance_score
            )
            
            self.scores.append(FeatureScore(
                feature=r.feature,
                theme=info.get('theme', 'unknown'),
                logic=info.get('logic', 'neutral'),
                ic_score=ic_score,
                stability_score=stability_score,
                significance_score=significance_score,
                total_score=total_score,
                rank_in_group=0,
                selected=False
            ))
        
        # 组内排名
        self._rank_within_groups()
        
        return self.scores
    
    def _rank_within_groups(self):
        """计算组内排名"""
        # 按 theme 分组
        groups = {}
        for score in self.scores:
            if score.theme not in groups:
                groups[score.theme] = []
            groups[score.theme].append(score)
        
        # 排名
        for theme, group in groups.items():
            sorted_group = sorted(group, key=lambda x: x.total_score, reverse=True)
            for i, score in enumerate(sorted_group):
                score.rank_in_group = i + 1
    
    def select_top_k(self, k: Optional[int] = None,
                     min_score: Optional[float] = None) -> List[str]:
        """
        每组选择 Top-K
        
        Args:
            k: 每组最多选 k 个，None 则使用配置
            min_score: 最低评分阈值
            
        Returns:
            选中的特征名列表
        """
        if not self.scores:
            self.compute_scores()
        
        k = k or self.scoring_config['selection']['top_k_per_group']
        min_score = min_score or self.scoring_config['selection']['min_score']
        
        selected = []
        for score in self.scores:
            if score.rank_in_group <= k and score.total_score >= min_score:
                score.selected = True
                selected.append(score.feature)
        
        logger.info(f"[FeatureSelector] 组内 PK 选择: {len(self.scores)} → {len(selected)}")
        return selected
    
    def get_report(self) -> pd.DataFrame:
        """获取完整评分报告"""
        return pd.DataFrame([
            {
                'feature': s.feature,
                'theme': s.theme,
                'logic': s.logic,
                'ic_score': f"{s.ic_score:.3f}",
                'stability_score': f"{s.stability_score:.3f}",
                'significance_score': f"{s.significance_score:.3f}",
                'total_score': f"{s.total_score:.3f}",
                'rank_in_group': s.rank_in_group,
                'selected': '✓' if s.selected else ''
            }
            for s in sorted(self.scores, key=lambda x: (x.theme, -x.total_score))
        ])


# ============================================================================
# OOS 验证器（二.1）
# ============================================================================

@dataclass
class OOSResult:
    """OOS 验证结果"""
    feature: str
    train_ic: float
    valid_ic: float
    test_ic: float
    train_pvalue: float
    valid_pvalue: float
    test_pvalue: float
    sign_consistent: bool  # 训练与验证符号一致
    oos_pass: bool  # 通过 OOS 验证


class OOSValidator:
    """
    样本外验证器
    
    按时间划分 Train/Valid/Test，检验 IC 的 OOS 稳定性。
    
    Examples:
        validator = OOSValidator(df, feature_cols, 'fwd_ret_1M')
        results = validator.run(train_ratio=0.6, valid_ratio=0.2)
        passed = validator.get_passed_features()
    """
    
    def __init__(self, df: pd.DataFrame,
                 feature_cols: List[str],
                 target_col: str,
                 date_col: Optional[str] = None):
        """
        Args:
            df: 数据框
            feature_cols: 特征列
            target_col: 目标列
            date_col: 日期列名，None 则使用索引
        """
        # 处理日期列：如果未指定或不存在，按索引排序
        if date_col and date_col in df.columns:
            self.df = df.sort_values(date_col).copy()
            self.date_col = date_col
        else:
            # 日期在索引中，按索引排序
            self.df = df.sort_index().copy()
            self.date_col = None
        
        # 过滤无效特征列（None 或不在 df 中）
        original_features = list(feature_cols)
        self.feature_cols = [
            col for col in original_features
            if col is not None and col in self.df.columns
        ]
        removed_features = set(original_features) - set(self.feature_cols)
        if removed_features:
            logger.info(
                f"[OOSValidator] 忽略无效特征列: "
                f"{', '.join(str(c) for c in removed_features)}"
            )
        
        # 校验目标列是否存在
        if target_col is None or target_col not in self.df.columns:
            raise KeyError(f"OOSValidator 目标列不存在: {target_col}")
        
        self.target_col = target_col
        
        self.results: List[OOSResult] = []
    
    def split_by_time(self, train_ratio: float = 0.6,
                       valid_ratio: float = 0.2) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        按时间划分数据集
        
        Args:
            train_ratio: 训练集比例
            valid_ratio: 验证集比例（测试集 = 1 - train - valid）
            
        Returns:
            (train_df, valid_df, test_df)
        """
        n = len(self.df)
        train_end = int(n * train_ratio)
        valid_end = int(n * (train_ratio + valid_ratio))
        
        train_df = self.df.iloc[:train_end]
        valid_df = self.df.iloc[train_end:valid_end]
        test_df = self.df.iloc[valid_end:]
        
        logger.info(f"[OOSValidator] 数据划分: Train={len(train_df)}, Valid={len(valid_df)}, Test={len(test_df)}")
        return train_df, valid_df, test_df
    
    def _compute_ic_on_split(self, df: pd.DataFrame, feature: str) -> Tuple[float, float]:
        """在子集上计算 IC"""
        valid = df[[feature, self.target_col]].dropna()
        if len(valid) < 20:
            return np.nan, 1.0
        
        try:
            ic, pvalue = stats.spearmanr(valid[feature], valid[self.target_col])
            return ic, pvalue
        except Exception:
            return np.nan, 1.0
    
    def run(self, train_ratio: float = 0.6,
            valid_ratio: float = 0.2,
            oos_ic_threshold: float = 0.01,
            oos_p_threshold: float = 0.20) -> List[OOSResult]:
        """
        执行 OOS 验证
        
        Args:
            train_ratio: 训练集比例
            valid_ratio: 验证集比例
            oos_ic_threshold: OOS IC 阈值
            oos_p_threshold: OOS p 值阈值
            
        Returns:
            OOSResult 列表
        """
        train_df, valid_df, test_df = self.split_by_time(train_ratio, valid_ratio)
        
        self.results = []
        for feature in self.feature_cols:
            train_ic, train_p = self._compute_ic_on_split(train_df, feature)
            valid_ic, valid_p = self._compute_ic_on_split(valid_df, feature)
            test_ic, test_p = self._compute_ic_on_split(test_df, feature)
            
            # 符号一致性
            sign_consistent = (
                not np.isnan(train_ic) and not np.isnan(valid_ic) and
                np.sign(train_ic) == np.sign(valid_ic)
            )
            
            # OOS 通过条件：验证集 IC 同向且显著
            oos_pass = (
                sign_consistent and
                abs(valid_ic) >= oos_ic_threshold and
                valid_p <= oos_p_threshold
            )
            
            self.results.append(OOSResult(
                feature=feature,
                train_ic=train_ic,
                valid_ic=valid_ic,
                test_ic=test_ic,
                train_pvalue=train_p,
                valid_pvalue=valid_p,
                test_pvalue=test_p,
                sign_consistent=sign_consistent,
                oos_pass=oos_pass
            ))
        
        n_pass = sum(1 for r in self.results if r.oos_pass)
        logger.info(f"[OOSValidator] OOS 验证: {n_pass}/{len(self.results)} 通过")
        
        return self.results
    
    def get_summary(self) -> pd.DataFrame:
        """获取汇总表"""
        return pd.DataFrame([
            {
                'feature': r.feature,
                'train_IC': f"{r.train_ic:.4f}" if not np.isnan(r.train_ic) else 'N/A',
                'valid_IC': f"{r.valid_ic:.4f}" if not np.isnan(r.valid_ic) else 'N/A',
                'test_IC': f"{r.test_ic:.4f}" if not np.isnan(r.test_ic) else 'N/A',
                'train_p': f"{r.train_pvalue:.3f}" if not np.isnan(r.train_pvalue) else 'N/A',
                'valid_p': f"{r.valid_pvalue:.3f}" if not np.isnan(r.valid_pvalue) else 'N/A',
                'test_p': f"{r.test_pvalue:.3f}" if not np.isnan(r.test_pvalue) else 'N/A',
                'sign_consistent': '✓' if r.sign_consistent else '',
                'oos_pass': '✓' if r.oos_pass else ''
            }
            for r in self.results
        ])
    
    def get_passed_features(self) -> List[str]:
        """获取通过 OOS 验证的特征"""
        return [r.feature for r in self.results if r.oos_pass]


# ============================================================================
# 便捷函数
# ============================================================================

def run_feature_evaluation_pipeline(
    df: pd.DataFrame,
    feature_cols: List[str],
    target_cols: Optional[List[str]] = None,
    date_col: Optional[str] = None,
    use_oos: bool = True,
    top_k_per_group: int = 2
) -> Dict[str, Any]:
    """
    完整特征评估流水线
    
    Args:
        df: 数据框
        feature_cols: 特征列
        target_cols: 目标列
        date_col: 日期列名，None 则使用索引
        use_oos: 是否使用 OOS 验证
        top_k_per_group: 每组选 K 个
        
    Returns:
        包含各阶段结果的字典
    """
    target_cols = target_cols or ['fwd_ret_1M']
    main_target = target_cols[0]
    
    results = {
        'ic_results': None,
        'oos_results': None,
        'selected_features': [],
        'theme_report': None
    }
    
    # 1. IC 分析
    analyzer = ICAnalyzer(df, feature_cols, target_cols, date_col)
    analyzer.preprocess()
    ic_results = analyzer.run()
    results['ic_results'] = analyzer.get_summary()
    
    # 2. OOS 验证（可选）
    effective_features = analyzer.get_effective_features()
    
    if use_oos and effective_features:
        validator = OOSValidator(df, effective_features, main_target, date_col)
        validator.run()
        results['oos_results'] = validator.get_summary()
        oos_passed = validator.get_passed_features()
        
        # 只保留 OOS 通过的
        ic_results = [r for r in ic_results if r.feature in oos_passed]
    
    # 3. 组内 PK
    if ic_results:
        selector = FeatureSelector(ic_results)
        selector.compute_scores(main_target)
        results['selected_features'] = selector.select_top_k(k=top_k_per_group)
        results['selection_report'] = selector.get_report()
    
    # 4. Theme 报告
    reducer = FeatureReducer(df, feature_cols, main_target)
    reducer._final_features = results['selected_features']
    reducer._compute_theme_stats()
    results['theme_report'] = reducer.get_theme_report()
    
    return results
