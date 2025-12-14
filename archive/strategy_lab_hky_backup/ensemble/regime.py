# -*- coding: utf-8 -*-
"""
市场状态识别器

提供多种市场状态识别方法：
- rule_based: 基于规则的简单状态识别
- hmm: 基于隐马尔可夫模型的状态识别

状态定义：
- bull: 牛市（趋势向上，波动率适中）
- bear: 熊市（趋势向下，波动率上升）
- sideways: 震荡市（无明显趋势）
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from ..core.logging import get_logger

logger = get_logger('regime')


@dataclass
class RegimeState:
    """市场状态"""
    regime: str              # 'bull', 'bear', 'sideways'
    confidence: float        # 置信度 0-1
    start_date: str
    end_date: str
    features: Dict[str, float] = field(default_factory=dict)  # 特征值
    
    # HMM 专用
    state_id: int = -1  # HMM 隐状态 ID
    transition_probs: Dict[str, float] = field(default_factory=dict)  # 转移概率


class RegimeDetector:
    """市场状态识别器
    
    当前实现：基于趋势和波动率的规则型识别
    
    识别规则：
    - bull: MA20 > MA60 且 波动率 < 阈值
    - bear: MA20 < MA60 且 波动率 > 阈值
    - sideways: 其他情况
    
    Examples
    --------
    >>> detector = RegimeDetector(method='rule_based')
    >>> regimes = detector.detect(price_data)
    >>> current_regime = detector.get_current_regime(price_data)
    >>> print(f"当前市场状态: {current_regime.regime}")
    """
    
    SUPPORTED_METHODS = ['rule_based', 'hmm']  # hmm 为预留接口
    
    def __init__(
        self,
        method: str = 'rule_based',
        ma_short: int = 20,
        ma_long: int = 60,
        volatility_window: int = 20,
        volatility_threshold: float = 0.02,
    ):
        """
        Parameters
        ----------
        method : str
            识别方法: 'rule_based' (当前实现), 'hmm' (TODO)
        ma_short : int
            短期均线周期
        ma_long : int
            长期均线周期
        volatility_window : int
            波动率计算窗口
        volatility_threshold : float
            波动率阈值（日度）
        """
        self.method = method
        self.ma_short = ma_short
        self.ma_long = ma_long
        self.volatility_window = volatility_window
        self.volatility_threshold = volatility_threshold
        
        if method == 'hmm':
            logger.info("HMM 方法将在首次检测时自动初始化")
        
        self._hmm_model = None
    
    def _calculate_features(self, price_data: pd.DataFrame) -> pd.DataFrame:
        """计算特征"""
        df = price_data.copy()
        close = df['close'] if 'close' in df.columns else df.iloc[:, 0]
        
        # 均线
        df['ma_short'] = close.rolling(self.ma_short).mean()
        df['ma_long'] = close.rolling(self.ma_long).mean()
        
        # 趋势指标：短期均线相对长期均线的位置
        df['trend'] = (df['ma_short'] - df['ma_long']) / df['ma_long']
        
        # 波动率
        returns = close.pct_change()
        df['volatility'] = returns.rolling(self.volatility_window).std()
        
        # 动量
        df['momentum'] = close.pct_change(self.ma_short)
        
        return df
    
    def _classify_regime(
        self,
        trend: float,
        volatility: float,
        momentum: float,
    ) -> Tuple[str, float]:
        """分类单个时点的市场状态
        
        Returns
        -------
        Tuple[str, float]
            (状态, 置信度)
        """
        # 牛市：趋势向上，波动率适中
        if trend > 0.02 and volatility < self.volatility_threshold * 1.5:
            confidence = min(abs(trend) * 10, 1.0)
            return 'bull', confidence
        
        # 熊市：趋势向下，波动率上升
        if trend < -0.02 and volatility > self.volatility_threshold:
            confidence = min(abs(trend) * 10, 1.0)
            return 'bear', confidence
        
        # 震荡市
        return 'sideways', 0.5
    
    def detect(
        self,
        price_data: pd.DataFrame,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[RegimeState]:
        """检测历史市场状态
        
        Parameters
        ----------
        price_data : pd.DataFrame
            价格数据
        start_date : str, optional
            开始日期
        end_date : str, optional
            结束日期
        
        Returns
        -------
        List[RegimeState]
            市场状态列表
        """
        df = self._calculate_features(price_data)
        
        if start_date:
            df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        
        df = df.dropna()
        
        if len(df) == 0:
            return []
        
        # 逐日分类
        regimes = []
        current_regime = None
        regime_start = None
        
        for idx, row in df.iterrows():
            regime, confidence = self._classify_regime(
                row['trend'],
                row['volatility'],
                row['momentum'],
            )
            
            if regime != current_regime:
                # 保存上一个状态
                if current_regime is not None:
                    regimes.append(RegimeState(
                        regime=current_regime,
                        confidence=confidence,
                        start_date=str(regime_start.date()),
                        end_date=str(idx.date()),
                        features={
                            'trend': row['trend'],
                            'volatility': row['volatility'],
                            'momentum': row['momentum'],
                        }
                    ))
                
                current_regime = regime
                regime_start = idx
        
        # 保存最后一个状态
        if current_regime is not None:
            regimes.append(RegimeState(
                regime=current_regime,
                confidence=confidence,
                start_date=str(regime_start.date()),
                end_date=str(df.index[-1].date()),
                features={
                    'trend': df['trend'].iloc[-1],
                    'volatility': df['volatility'].iloc[-1],
                    'momentum': df['momentum'].iloc[-1],
                }
            ))
        
        return regimes
    
    def get_current_regime(self, price_data: pd.DataFrame) -> RegimeState:
        """获取当前市场状态
        
        Parameters
        ----------
        price_data : pd.DataFrame
            价格数据
        
        Returns
        -------
        RegimeState
            当前市场状态
        """
        df = self._calculate_features(price_data)
        df = df.dropna()
        
        if len(df) == 0:
            return RegimeState(
                regime='unknown',
                confidence=0.0,
                start_date='',
                end_date='',
                features={},
            )
        
        last_row = df.iloc[-1]
        regime, confidence = self._classify_regime(
            last_row['trend'],
            last_row['volatility'],
            last_row['momentum'],
        )
        
        return RegimeState(
            regime=regime,
            confidence=confidence,
            start_date=str(df.index[-1].date()),
            end_date=str(df.index[-1].date()),
            features={
                'trend': last_row['trend'],
                'volatility': last_row['volatility'],
                'momentum': last_row['momentum'],
            }
        )
    
    def plot_regimes(
        self,
        price_data: pd.DataFrame,
        regimes: List[RegimeState] = None,
        figsize: tuple = (14, 8),
    ):
        """绘制市场状态图
        
        Parameters
        ----------
        price_data : pd.DataFrame
            价格数据
        regimes : List[RegimeState], optional
            市场状态列表（如果为 None 则自动检测）
        figsize : tuple
            图片大小
        """
        try:
            import matplotlib.pyplot as plt
            import matplotlib.patches as mpatches
        except ImportError:
            print("需要安装 matplotlib: pip install matplotlib")
            return
        
        if regimes is None:
            regimes = self.detect(price_data)
        
        fig, ax = plt.subplots(figsize=figsize)
        
        # 绘制价格
        close = price_data['close'] if 'close' in price_data.columns else price_data.iloc[:, 0]
        ax.plot(close, color='black', linewidth=1)
        
        # 绘制状态背景
        colors = {'bull': 'lightgreen', 'bear': 'lightcoral', 'sideways': 'lightyellow'}
        
        for state in regimes:
            start = pd.Timestamp(state.start_date)
            end = pd.Timestamp(state.end_date)
            ax.axvspan(start, end, alpha=0.3, color=colors.get(state.regime, 'gray'))
        
        # 图例
        patches = [
            mpatches.Patch(color='lightgreen', alpha=0.3, label='牛市'),
            mpatches.Patch(color='lightcoral', alpha=0.3, label='熊市'),
            mpatches.Patch(color='lightyellow', alpha=0.3, label='震荡'),
        ]
        ax.legend(handles=patches, loc='upper left')
        
        ax.set_title('市场状态识别')
        ax.set_xlabel('日期')
        ax.set_ylabel('价格')
        
        plt.tight_layout()
        plt.show()


# ============ HMM 实现 ============

class HMMRegimeDetector(RegimeDetector):
    """基于隐马尔可夫模型（HMM）的市场状态识别器
    
    使用 Gaussian HMM 识别市场状态：
    - 特征：收益率、波动率、动量
    - 状态数：默认 3（牛市、熊市、震荡）
    - 自动将隐状态映射到语义标签
    
    Examples
    --------
    >>> detector = HMMRegimeDetector(n_states=3)
    >>> 
    >>> # 训练模型
    >>> detector.fit(price_data)
    >>> 
    >>> # 检测状态
    >>> regimes = detector.detect(price_data)
    >>> 
    >>> # 获取当前状态
    >>> current = detector.get_current_regime(price_data)
    >>> print(f"当前: {current.regime} (置信度: {current.confidence:.1%})")
    >>> 
    >>> # 预测下一状态
    >>> next_probs = detector.predict_next_state(price_data)
    """
    
    def __init__(
        self,
        n_states: int = 3,
        n_iter: int = 100,
        covariance_type: str = 'full',
        random_state: int = 42,
        **kwargs
    ):
        """
        Parameters
        ----------
        n_states : int
            隐状态数量（默认 3）
        n_iter : int
            EM 算法最大迭代次数
        covariance_type : str
            协方差类型: 'full', 'diag', 'spherical'
        random_state : int
            随机种子
        """
        # 调用父类但跳过 HMM 警告
        self.method = 'hmm'
        self.ma_short = kwargs.get('ma_short', 20)
        self.ma_long = kwargs.get('ma_long', 60)
        self.volatility_window = kwargs.get('volatility_window', 20)
        self.volatility_threshold = kwargs.get('volatility_threshold', 0.02)
        
        self.n_states = n_states
        self.n_iter = n_iter
        self.covariance_type = covariance_type
        self.random_state = random_state
        
        self._model = None
        self._feature_scaler = None
        self._state_mapping = {}  # 隐状态 -> 语义标签
        self._is_fitted = False
        
        # 尝试导入 hmmlearn
        self._hmmlearn = None
        try:
            from hmmlearn import hmm
            self._hmmlearn = hmm
        except ImportError:
            logger.warning("未安装 hmmlearn，HMM 功能将使用简化版本")
    
    def _extract_features(self, price_data: pd.DataFrame) -> np.ndarray:
        """提取 HMM 特征
        
        特征包括：
        - 收益率
        - 波动率（滚动标准差）
        - 动量（价格变化率）
        - 成交量变化（如果有）
        """
        df = price_data.copy()
        close = df['close'] if 'close' in df.columns else df.iloc[:, 0]
        
        features = pd.DataFrame(index=df.index)
        
        # 日收益率
        features['returns'] = close.pct_change()
        
        # 波动率（年化）
        features['volatility'] = features['returns'].rolling(self.volatility_window).std() * np.sqrt(252)
        
        # 动量
        features['momentum'] = close.pct_change(self.ma_short)
        
        # 趋势强度
        ma_short = close.rolling(self.ma_short).mean()
        ma_long = close.rolling(self.ma_long).mean()
        features['trend'] = (ma_short - ma_long) / ma_long
        
        # 成交量变化（如果有）
        if 'volume' in df.columns:
            features['volume_change'] = df['volume'].pct_change().rolling(5).mean()
        
        return features.dropna()
    
    def _map_states_to_regimes(self, features: pd.DataFrame, states: np.ndarray) -> Dict[int, str]:
        """将隐状态映射到语义标签
        
        基于状态特征统计判断：
        - 收益率高、波动率低 -> bull
        - 收益率低、波动率高 -> bear
        - 其他 -> sideways
        """
        mapping = {}
        
        state_stats = []
        for state_id in range(self.n_states):
            mask = states == state_id
            if mask.sum() == 0:
                continue
            
            state_features = features.iloc[mask]
            stats = {
                'state_id': state_id,
                'mean_return': state_features['returns'].mean(),
                'mean_volatility': state_features['volatility'].mean(),
                'mean_momentum': state_features['momentum'].mean(),
                'count': mask.sum(),
            }
            state_stats.append(stats)
        
        if len(state_stats) == 0:
            return {i: 'sideways' for i in range(self.n_states)}
        
        # 排序并分配标签
        sorted_by_return = sorted(state_stats, key=lambda x: x['mean_return'], reverse=True)
        sorted_by_volatility = sorted(state_stats, key=lambda x: x['mean_volatility'])
        
        # 收益最高的是牛市
        bull_state = sorted_by_return[0]['state_id']
        mapping[bull_state] = 'bull'
        
        # 收益最低的是熊市
        bear_state = sorted_by_return[-1]['state_id']
        if bear_state != bull_state:
            mapping[bear_state] = 'bear'
        
        # 其余是震荡
        for stats in state_stats:
            if stats['state_id'] not in mapping:
                mapping[stats['state_id']] = 'sideways'
        
        return mapping
    
    def fit(self, price_data: pd.DataFrame) -> 'HMMRegimeDetector':
        """训练 HMM 模型
        
        Parameters
        ----------
        price_data : pd.DataFrame
            历史价格数据
        
        Returns
        -------
        self
        """
        features = self._extract_features(price_data)
        
        if len(features) < self.n_states * 10:
            logger.warning(f"训练数据不足 ({len(features)} 行)，建议至少 {self.n_states * 100} 行")
        
        # 标准化特征
        from sklearn.preprocessing import StandardScaler
        self._feature_scaler = StandardScaler()
        
        feature_cols = ['returns', 'volatility', 'momentum', 'trend']
        if 'volume_change' in features.columns:
            feature_cols.append('volume_change')
        
        X = features[feature_cols].values
        X_scaled = self._feature_scaler.fit_transform(X)
        
        # 训练 HMM
        if self._hmmlearn is not None:
            self._model = self._hmmlearn.GaussianHMM(
                n_components=self.n_states,
                covariance_type=self.covariance_type,
                n_iter=self.n_iter,
                random_state=self.random_state,
            )
            self._model.fit(X_scaled)
            
            # 预测状态
            states = self._model.predict(X_scaled)
        else:
            # 简化版：使用 K-Means 聚类代替 HMM
            logger.info("使用 K-Means 作为 HMM 的简化替代")
            from sklearn.cluster import KMeans
            
            self._model = KMeans(
                n_clusters=self.n_states,
                random_state=self.random_state,
                n_init=10,
            )
            states = self._model.fit_predict(X_scaled)
        
        # 映射状态到语义标签
        self._state_mapping = self._map_states_to_regimes(features, states)
        self._is_fitted = True
        
        logger.info(f"HMM 模型训练完成，状态映射: {self._state_mapping}")
        
        return self
    
    def detect(
        self,
        price_data: pd.DataFrame,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[RegimeState]:
        """检测历史市场状态"""
        # 自动训练
        if not self._is_fitted:
            self.fit(price_data)
        
        features = self._extract_features(price_data)
        
        if start_date:
            features = features[features.index >= start_date]
        if end_date:
            features = features[features.index <= end_date]
        
        if len(features) == 0:
            return []
        
        # 标准化
        feature_cols = ['returns', 'volatility', 'momentum', 'trend']
        if 'volume_change' in features.columns:
            feature_cols.append('volume_change')
        
        X = features[feature_cols].values
        X_scaled = self._feature_scaler.transform(X)
        
        # 预测状态
        if self._hmmlearn is not None:
            states = self._model.predict(X_scaled)
            probs = self._model.predict_proba(X_scaled)
        else:
            states = self._model.predict(X_scaled)
            # K-Means 没有概率输出，使用距离作为置信度
            distances = self._model.transform(X_scaled)
            probs = 1 / (1 + distances)
            probs = probs / probs.sum(axis=1, keepdims=True)
        
        # 构建状态列表
        regimes = []
        current_state = None
        regime_start = None
        
        for i, (idx, row) in enumerate(features.iterrows()):
            state_id = states[i]
            regime = self._state_mapping.get(state_id, 'sideways')
            confidence = probs[i, state_id] if probs.ndim > 1 else 0.5
            
            if regime != current_state:
                if current_state is not None:
                    regimes.append(RegimeState(
                        regime=current_state,
                        confidence=float(last_confidence),
                        start_date=str(regime_start.date()),
                        end_date=str(prev_idx.date()),
                        state_id=int(last_state_id),
                        features={
                            'returns': float(row['returns']),
                            'volatility': float(row['volatility']),
                            'momentum': float(row['momentum']),
                        }
                    ))
                
                current_state = regime
                regime_start = idx
                last_state_id = state_id
            
            prev_idx = idx
            last_confidence = confidence
            last_state_id = state_id
        
        # 保存最后一个状态
        if current_state is not None:
            regimes.append(RegimeState(
                regime=current_state,
                confidence=float(last_confidence),
                start_date=str(regime_start.date()),
                end_date=str(features.index[-1].date()),
                state_id=int(last_state_id),
                features={
                    'returns': float(features['returns'].iloc[-1]),
                    'volatility': float(features['volatility'].iloc[-1]),
                    'momentum': float(features['momentum'].iloc[-1]),
                }
            ))
        
        return regimes
    
    def get_current_regime(self, price_data: pd.DataFrame) -> RegimeState:
        """获取当前市场状态"""
        if not self._is_fitted:
            self.fit(price_data)
        
        features = self._extract_features(price_data)
        
        if len(features) == 0:
            return RegimeState(
                regime='unknown',
                confidence=0.0,
                start_date='',
                end_date='',
            )
        
        # 获取最后一行
        last_features = features.iloc[[-1]]
        
        feature_cols = ['returns', 'volatility', 'momentum', 'trend']
        if 'volume_change' in features.columns:
            feature_cols.append('volume_change')
        
        X = last_features[feature_cols].values
        X_scaled = self._feature_scaler.transform(X)
        
        # 预测
        if self._hmmlearn is not None:
            state_id = self._model.predict(X_scaled)[0]
            probs = self._model.predict_proba(X_scaled)[0]
        else:
            state_id = self._model.predict(X_scaled)[0]
            distances = self._model.transform(X_scaled)
            probs = 1 / (1 + distances[0])
            probs = probs / probs.sum()
        
        regime = self._state_mapping.get(state_id, 'sideways')
        confidence = probs[state_id]
        
        # 获取转移概率
        transition_probs = {}
        if self._hmmlearn is not None and hasattr(self._model, 'transmat_'):
            for i, prob in enumerate(self._model.transmat_[state_id]):
                target_regime = self._state_mapping.get(i, 'sideways')
                transition_probs[target_regime] = float(prob)
        
        return RegimeState(
            regime=regime,
            confidence=float(confidence),
            start_date=str(features.index[-1].date()),
            end_date=str(features.index[-1].date()),
            state_id=int(state_id),
            features={
                'returns': float(last_features['returns'].iloc[0]),
                'volatility': float(last_features['volatility'].iloc[0]),
                'momentum': float(last_features['momentum'].iloc[0]),
            },
            transition_probs=transition_probs,
        )
    
    def predict_next_state(self, price_data: pd.DataFrame) -> Dict[str, float]:
        """预测下一个状态的概率
        
        Parameters
        ----------
        price_data : pd.DataFrame
            价格数据
        
        Returns
        -------
        Dict[str, float]
            状态到概率的映射
        """
        current = self.get_current_regime(price_data)
        
        if not current.transition_probs:
            # 如果没有转移概率，返回当前状态
            return {current.regime: current.confidence}
        
        return current.transition_probs
    
    def get_model_summary(self) -> Dict[str, Any]:
        """获取模型摘要"""
        if not self._is_fitted:
            return {'error': '模型未训练'}
        
        summary = {
            'n_states': self.n_states,
            'state_mapping': self._state_mapping,
            'is_fitted': self._is_fitted,
        }
        
        if self._hmmlearn is not None and hasattr(self._model, 'transmat_'):
            summary['transition_matrix'] = self._model.transmat_.tolist()
            summary['means'] = self._model.means_.tolist()
        
        return summary


def create_regime_detector(method: str = 'rule_based', **kwargs) -> RegimeDetector:
    """创建市场状态识别器
    
    Parameters
    ----------
    method : str
        识别方法: 'rule_based' 或 'hmm'
    **kwargs
        其他参数
    
    Returns
    -------
    RegimeDetector
    """
    if method == 'hmm':
        return HMMRegimeDetector(**kwargs)
    else:
        return RegimeDetector(method=method, **kwargs)

