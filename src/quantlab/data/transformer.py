"""
特征转换器模块

提供可保存和重放的拟合/转换助手类，支持：
- 多种转换方法（zscore、minmax、quantile、rolling_zscore 等）
- fit/transform 模式（防止数据泄漏）
- 特征重放（时间序列场景）
- 参数保存和加载

该模块复用 strategy_lab/data/feature_store.py 的现有实现，
对齐新接口到 quantlab/data/transformer.py。

示例
-------
>>> from quantlab.data.transformer import FeatureTransformer
>>> import pandas as pd
>>>
>>> # 训练阶段：仅在训练数据上拟合
>>> train_df = pd.read_csv("train.csv", index_col=0, parse_dates=True)
>>> specs = [
...     {"column": "momentum", "method": "rolling_zscore", "window": 52},
...     {"column": "value", "method": "zscore"},
... ]
>>> transformer = FeatureTransformer(specs)
>>> train_transformed = transformer.fit_transform(train_df, data_hash="v1.0")
>>> transformer.save("models/feature_params.json")
>>>
>>> # 推理阶段：加载并转换，无需重新拟合
>>> transformer2 = FeatureTransformer.load("models/feature_params.json")
>>> test_df = pd.read_csv("test.csv", index_col=0, parse_dates=True)
>>> test_transformed = transformer2.transform(test_df)  # 使用保存的参数

警告
-------
始终仅在**训练集**上调用 ``fit()`` 或 ``fit_transform()``。
在验证/测试数据上调用 ``fit()`` 会导致数据泄漏，使模型评估失效。
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, TypedDict, Union

import numpy as np
import pandas as pd

from .transforms import (
    rolling_percentile,
    rolling_sum,
    rolling_zscore,
    zscore,
    minmax_scale,
    quantile_bins,
)

logger = logging.getLogger(__name__)

# 架构版本，用于向前兼容性
_SCHEMA_VERSION = "1.0"

_SUPPORTED_METHODS = {
    "zscore",
    "minmax",
    "quantile",
    "rolling_zscore",
    "rolling_percentile",
    "rolling_sum"
}

_METHOD_SUFFIX = {
    "zscore": "Z",
    "minmax": "MinMax",
    "quantile": "Bin",
    "rolling_zscore": "RZ",
    "rolling_percentile": "RP",
    "rolling_sum": "RS",
}


class FeatureSpec(TypedDict, total=False):
    """特征规格字典的类型提示"""
    column: str  # 必需
    method: str
    window: int
    quantiles: List[float]
    output: str
    name: str


class TransformError(Exception):
    """带上下文信息的转换错误自定义异常"""
    def __init__(self, message: str, stage: str, spec_name: str):
        self.stage = stage
        self.spec_name = spec_name
        super().__init__(f"[{stage}] 规格 '{spec_name}': {message}")


class FeatureTransformer:
    """可保存和重放的拟合/转换助手类
    
    参数
    ----------
    specs : list of dict, 可选
        特征规格列表。每个规格必须包含：
        - ``column`` (str): 源列名
        - ``method`` (str): zscore、minmax、quantile、rolling_zscore、
          rolling_percentile、rolling_sum 之一
        - ``window`` (int): rolling_* 方法必需，必须 > 1
        - ``quantiles`` (list of float): quantile 方法的可选参数
        - ``output`` (str): 可选自定义输出列名
        - ``name`` (str): 可选规格标识符

    属性
    ----------
    state : dict
        每个规格的拟合参数（均值/标准差、最小值/最大值、边界等）
        使用 `get_state()` 获取安全副本。
    metadata : dict
        拟合元数据，包括时间戳、数据哈希、种子信息
    is_fitted : bool
        转换器是否已被拟合
    
    示例
    -------
    >>> specs = [
    ...     {"column": "feature1", "method": "zscore"},
    ...     {"column": "feature2", "method": "rolling_zscore", "window": 20},
    ... ]
    >>> transformer = FeatureTransformer(specs)
    >>> 
    >>> # 在训练数据上拟合
    >>> train_data = pd.DataFrame(...)
    >>> transformer.fit(train_data, data_hash="train_v1")
    >>> 
    >>> # 转换测试数据
    >>> test_data = pd.DataFrame(...)
    >>> transformed = transformer.transform(test_data)
    """

    def __init__(self, specs: Optional[List[Dict[str, Any]]] = None):
        """
        初始化特征转换器
        
        参数:
            specs: 特征规格列表（可选）
        
        异常:
            TypeError: 如果 specs 不是列表或字典
            ValueError: 如果规格不符合要求
        """
        self.specs = specs or []
        self._state: Dict[str, Dict[str, Any]] = {}
        self.metadata: Dict[str, Any] = {}
        self._validate_specs()

    @property
    def state(self) -> Dict[str, Dict[str, Any]]:
        """访问状态（建议只读，使用 get_state() 获取副本）"""
        return self._state
    
    @state.setter
    def state(self, value: Dict[str, Dict[str, Any]]) -> None:
        """设置状态"""
        self._state = value

    @property
    def is_fitted(self) -> bool:
        """检查转换器是否已被拟合"""
        return len(self._state) > 0

    def get_state(self) -> Dict[str, Dict[str, Any]]:
        """返回状态的深拷贝供外部安全使用"""
        return copy.deepcopy(self._state)

    def copy(self) -> "FeatureTransformer":
        """创建该转换器的深拷贝"""
        new = FeatureTransformer(copy.deepcopy(self.specs))
        new._state = copy.deepcopy(self._state)
        new.metadata = copy.deepcopy(self.metadata)
        return new

    # ------------------------------------------------------------------
    # 验证
    # ------------------------------------------------------------------
    def _validate_specs(self) -> None:
        """在初始化时验证规格以尽早捕获错误"""
        seen_outputs: Set[str] = set()
        for i, spec in enumerate(self.specs):
            if not isinstance(spec, dict):
                raise TypeError(f"Spec at index {i} must be a dict, got {type(spec)}")
            
            # 必需：column
            if "column" not in spec:
                raise ValueError(f"Spec at index {i} missing required 'column' field")
            
            # 验证方法
            method = spec.get("method", "zscore")
            if method not in _SUPPORTED_METHODS:
                raise ValueError(
                    f"Spec at index {i}: unsupported method '{method}'. "
                    f"Supported: {sorted(_SUPPORTED_METHODS)}"
                )
            
            # 验证 rolling 方法的窗口
            if method.startswith("rolling_"):
                window = spec.get("window")
                if window is None:
                    raise ValueError(f"Spec at index {i}: rolling method '{method}' requires 'window'")
                if not isinstance(window, int) or window <= 1:
                    raise ValueError(f"Spec at index {i}: window must be int > 1, got {window}")
            
            # 验证分位数
            if method == "quantile":
                quantiles = spec.get("quantiles", [0.25, 0.5, 0.75])
                if not all(0 < q < 1 for q in quantiles):
                    raise ValueError(f"Spec at index {i}: quantiles must be in (0, 1)")
            
            # 检查重复的输出名称
            output_name = self._output_name(spec)
            if output_name in seen_outputs:
                raise ValueError(f"Duplicate output name '{output_name}' detected in specs")
            seen_outputs.add(output_name)

    # ------------------------------------------------------------------
    # 公共 API
    # ------------------------------------------------------------------
    def fit(
        self, 
        df: pd.DataFrame, 
        data_hash: Optional[str] = None, 
        seed: Optional[int] = None,
        auto_hash: bool = False,
    ) -> "FeatureTransformer":
        """
        在训练数据上拟合转换器
        
        参数
        ----------
        df : pd.DataFrame
            要拟合的训练数据
        data_hash : str, 可选
            输入数据的哈希或版本标识符，用于可重现性。
            强烈推荐在生产环境中使用。
        seed : int, 可选
            使用的随机种子（用于日志/元数据目的）
        auto_hash : bool, 默认 False
            如果为 True 且 data_hash 为 None，则从 df 形状和列自动计算哈希。
        
        返回
        -------
        FeatureTransformer
            返回 self，支持链式调用
        
        异常
        ------
        TransformError
            如果必需的列缺失
        
        示例
        -------
        >>> transformer = FeatureTransformer(specs)
        >>> transformer.fit(train_df, data_hash="v1.0")
        """
        # 如果请求则自动计算数据哈希
        if auto_hash and data_hash is None:
            data_hash = self._compute_data_hash(df)
        
        # 如果没有 data_hash 则警告
        if data_hash is None:
            warnings.warn(
                "fit() 调用时未提供 data_hash。考虑提供 data_hash 或设置 "
                "auto_hash=True 以便更好地进行可重现性追踪。",
                UserWarning,
                stacklevel=2,
            )
        
        for spec in self.specs:
            key = self._spec_key(spec)
            try:
                self._state[key] = self._fit_spec(df, spec)
            except KeyError as e:
                raise TransformError(str(e), stage="fit", spec_name=key) from e
        
        # 记录可重现性元数据
        self.metadata = {
            "fit_timestamp": datetime.now(timezone.utc).isoformat(),
            "data_hash": data_hash,
            "seed": seed,
            "n_rows": len(df),
            "n_specs": len(self.specs),
        }
        return self

    def transform(self, df: pd.DataFrame, inplace: bool = False) -> pd.DataFrame:
        """
        使用拟合参数转换数据
        
        参数
        ----------
        df : pd.DataFrame
            要转换的数据
        inplace : bool, 默认 False
            如果为 True，原地修改 df
        
        返回
        -------
        pd.DataFrame
            包含新特征列的转换后数据
        
        异常
        ------
        RuntimeError
            如果转换器尚未被拟合
        TransformError
            如果必需的列缺失
        
        示例
        -------
        >>> transformer = FeatureTransformer.load("params.json")
        >>> transformed = transformer.transform(test_df)
        """
        if not self.is_fitted:
            raise RuntimeError(
                "FeatureTransformer 尚未被拟合。"
                "请先调用 fit() 或 fit_transform()。"
            )
        
        # 如果拟合时未设置 data_hash 则警告
        if self.metadata.get("data_hash") is None:
            logger.debug("转换时使用的模型拟合时未进行 data_hash 追踪。")
        
        target = df if inplace else df.copy()
        for spec in self.specs:
            key = self._spec_key(spec)
            column = spec["column"]
            if column not in df.columns:
                raise TransformError(
                    f"列 '{column}' 在输入 DataFrame 中未找到",
                    stage="transform",
                    spec_name=key,
                )
            series = df[column]
            params = self._state.get(key, {})
            target[self._output_name(spec)] = self._apply_transform(series, spec, params, key)
        return target

    def fit_transform(self, df: pd.DataFrame, inplace: bool = False, **fit_kwargs) -> pd.DataFrame:
        """
        拟合并转换数据
        
        参数
        ----------
        df : pd.DataFrame
            要拟合和转换的数据
        inplace : bool, 默认 False
            是否原地修改 df
        **fit_kwargs : dict
            传递给 fit() 的关键字参数
        
        返回
        -------
        pd.DataFrame
            转换后的数据
        
        示例
        -------
        >>> transformer = FeatureTransformer(specs)
        >>> transformed = transformer.fit_transform(train_df, data_hash="v1.0")
        """
        return self.fit(df, **fit_kwargs).transform(df, inplace=inplace)

    def save(self, path: Union[str, Path]) -> None:
        """
        将规格、状态和元数据保存到 JSON 文件
        
        参数
        ----------
        path : str or Path
            保存路径
        
        异常
        ------
        RuntimeError
            如果转换器尚未被拟合
        
        示例
        -------
        >>> transformer.fit(train_df)
        >>> transformer.save("models/feature_params.json")
        """
        if not self.is_fitted:
            raise RuntimeError("无法保存未拟合的转换器。请先调用 fit()。")
        
        payload = {
            "schema_version": _SCHEMA_VERSION,
            "specs": self.specs,
            "state": self._state,
            "metadata": self.metadata,
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Union[str, Path]) -> "FeatureTransformer":
        """
        从 JSON 文件加载转换器
        
        参数
        ----------
        path : str or Path
            加载路径
        
        返回
        -------
        FeatureTransformer
            加载的转换器实例
        
        异常
        ------
        FileNotFoundError
            如果文件不存在
        
        示例
        -------
        >>> transformer = FeatureTransformer.load("models/feature_params.json")
        >>> transformed = transformer.transform(test_df)
        """
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        
        # 检查架构版本以实现向前兼容性
        schema_version = data.get("schema_version", "1.0")
        if schema_version != _SCHEMA_VERSION:
            warnings.warn(
                f"加载特征状态时架构版本为 {schema_version}，"
                f"当前版本为 {_SCHEMA_VERSION}。某些字段可能不兼容。",
                UserWarning,
            )
        
        transformer = cls(data.get("specs", []))
        transformer._state = data.get("state", {})
        transformer.metadata = data.get("metadata", {})
        return transformer

    # ------------------------------------------------------------------
    # 内部辅助方法
    # ------------------------------------------------------------------
    def _spec_key(self, spec: Dict[str, Any]) -> str:
        """获取规格的唯一键"""
        return spec.get("name") or self._output_name(spec)

    def _output_name(self, spec: Dict[str, Any]) -> str:
        """获取规格的输出列名"""
        if spec.get("output"):
            return spec["output"]
        suffix = _METHOD_SUFFIX.get(spec.get("method", "zscore"), spec.get("method", "feat"))
        return f"{spec['column']}_{suffix}"

    def _compute_data_hash(self, df: pd.DataFrame) -> str:
        """从 DataFrame 的形状和列名计算轻量级哈希"""
        content = f"{df.shape}:{sorted(df.columns.tolist())}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _fit_spec(self, df: pd.DataFrame, spec: Dict[str, Any]) -> Dict[str, Any]:
        """拟合单个规格的参数"""
        method = spec.get("method", "zscore")
        column = spec["column"]
        spec_key = self._spec_key(spec)
        
        if column not in df.columns:
            raise KeyError(f"DataFrame 中未找到列 '{column}'")

        series = df[column].dropna()
        params: Dict[str, Any] = {"method": method}

        if method == "zscore":
            mean_val = float(series.mean()) if len(series) > 0 else 0.0
            std_val = float(series.std()) if len(series) > 1 else 0.0
            params["mean"] = mean_val
            params["std"] = std_val
            # 标记零方差以供下游感知
            if std_val == 0:
                params["_zero_variance"] = True
                logger.warning(
                    f"[fit] 规格 '{spec_key}'：检测到零方差（std=0）。"
                    "转换将返回零。"
                )
        elif method == "minmax":
            min_val = float(series.min()) if len(series) > 0 else 0.0
            max_val = float(series.max()) if len(series) > 0 else 0.0
            params["min"] = min_val
            params["max"] = max_val
            # 标记常数序列
            if min_val == max_val:
                params["_constant"] = True
                logger.warning(
                    f"[fit] 规格 '{spec_key}'：常数序列（min=max={min_val}）。"
                    "转换将返回零。"
                )
        elif method == "quantile":
            quantiles = spec.get("quantiles", [0.25, 0.5, 0.75])
            params["boundaries"] = [float(v) for v in df[column].quantile(quantiles)]
            params["quantiles"] = list(quantiles)
        elif method in {"rolling_zscore", "rolling_percentile", "rolling_sum"}:
            window: int = spec.get("window")  # type: ignore[assignment]
            if not window or window <= 1:
                raise ValueError(f"规格需要窗口 > 1，获得 {window}")
            params["window"] = window
            # 如果窗口 > 数据长度则警告
            if window > len(df):
                logger.warning(
                    f"[fit] 规格 '{spec_key}'：窗口 ({window}) > 数据长度 ({len(df)})。"
                    "转换可能返回大多数 NaN。"
                )
        else:
            raise ValueError(f"不支持的方法 '{method}'")

        return params

    def _apply_transform(
        self, 
        series: pd.Series, 
        spec: Dict[str, Any], 
        params: Dict[str, Any],
        spec_key: str,
    ) -> pd.Series:
        """应用转换，对边界情况进行安全检查"""
        method = spec.get("method", "zscore")

        if method == "zscore":
            # 安全处理：零方差返回零
            if params.get("_zero_variance"):
                logger.debug(f"[transform] 规格 '{spec_key}'：返回零（零方差）")
                return pd.Series(0.0, index=series.index)
            return zscore(series, params.get("mean", 0.0), params.get("std", 1.0))
        
        if method == "minmax":
            # 安全处理：常数序列返回零
            if params.get("_constant"):
                logger.debug(f"[transform] 规格 '{spec_key}'：返回零（常数）")
                return pd.Series(0.0, index=series.index)
            return minmax_scale(series, params.get("min", 0.0), params.get("max", 1.0))
        
        if method == "quantile":
            return quantile_bins(series, params.get("boundaries", []))
        
        if method == "rolling_zscore":
            window: int = spec.get("window") or params.get("window", 2)
            result = rolling_zscore(series, window)
            self._check_rolling_nan_ratio(result, spec_key, window, len(series))
            return result
        
        if method == "rolling_percentile":
            window = spec.get("window") or params.get("window", 2)
            result = rolling_percentile(series, window)
            self._check_rolling_nan_ratio(result, spec_key, window, len(series))
            return result
        
        if method == "rolling_sum":
            window = spec.get("window") or params.get("window", 2)
            result = rolling_sum(series, window)
            self._check_rolling_nan_ratio(result, spec_key, window, len(series))
            return result
        
        raise ValueError(f"不支持的方法 '{method}'")

    def _check_rolling_nan_ratio(
        self, 
        result: pd.Series, 
        spec_key: str, 
        window: int, 
        data_len: int,
    ) -> None:
        """如果滚动转换产生过多 NaN 则发出警告"""
        nan_ratio = result.isna().mean()
        if nan_ratio > 0.5:
            logger.warning(
                f"[transform] 规格 '{spec_key}'：{nan_ratio:.1%} NaN 值。"
                f"window={window}, data_len={data_len}。考虑使用更小的窗口。"
            )


__all__ = ["FeatureTransformer", "FeatureSpec", "TransformError"]
