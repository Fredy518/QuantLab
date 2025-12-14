"""
数据校验模块

基于 schema.yaml 定义的规则进行数据质量校验。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yaml

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """校验结果"""
    
    dataset_name: str
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def passed(self) -> bool:
        """别名：is_valid"""
        return self.is_valid
    
    def __str__(self) -> str:
        status = "✓ PASS" if self.is_valid else "✗ FAIL"
        lines = [f"{status} {self.dataset_name}"]
        for err in self.errors:
            lines.append(f"  [ERROR] {err}")
        for warn in self.warnings:
            lines.append(f"  [WARN] {warn}")
        return "\n".join(lines)


class DataValidator:
    """数据校验器
    
    Parameters
    ----------
    schema_path : Path or str
        schema.yaml 文件路径
    data_root : Path or str
        数据根目录
    
    Examples
    --------
    >>> validator = DataValidator("data/schema.yaml", "data/")
    >>> results = validator.validate_all()
    >>> for r in results:
    ...     print(r)
    
    >>> # 使用 from_yaml 类方法
    >>> validator = DataValidator.from_yaml("data/schema.yaml")
    >>> result = validator.validate(df, "valuation")
    """
    
    def __init__(self, schema_path: Path, data_root: Optional[Path] = None):
        self.schema_path = Path(schema_path)
        self.data_root = Path(data_root) if data_root else self.schema_path.parent
        self.schema = self._load_schema()
    
    @classmethod
    def from_yaml(cls, schema_path: Path) -> "DataValidator":
        """从 YAML 文件创建验证器
        
        Parameters
        ----------
        schema_path : Path
            schema.yaml 文件路径
        
        Returns
        -------
        DataValidator
            验证器实例
        """
        return cls(schema_path)
    
    def _load_schema(self) -> Dict[str, Any]:
        """加载 schema 定义"""
        if not self.schema_path.exists():
            raise FileNotFoundError(f"Schema file not found: {self.schema_path}")
        
        with open(self.schema_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    
    def _get_dataset_config(self, name: str) -> Optional[Dict[str, Any]]:
        """获取数据集配置"""
        for dataset_config in self.schema.get("datasets", []):
            if dataset_config.get("name") == name:
                return dataset_config
        return None
    
    def validate(self, df: pd.DataFrame, name: str) -> ValidationResult:
        """校验 DataFrame
        
        Parameters
        ----------
        df : pd.DataFrame
            待校验数据
        name : str
            数据集名称，用于匹配 schema 中的配置
        
        Returns
        -------
        ValidationResult
        """
        result = ValidationResult(dataset_name=name, is_valid=True)
        result.stats["row_count"] = len(df)
        result.stats["column_count"] = len(df.columns)
        
        # 获取数据集配置
        config = self._get_dataset_config(name)
        if config is None:
            result.warnings.append(f"未找到数据集 '{name}' 的 schema 配置，使用默认检查")
            config = {}
        
        # 检查必需列
        required_columns = config.get("required_columns", [])
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            result.is_valid = False
            result.errors.append(f"缺失必需列: {missing_columns}")
        
        # 执行检查规则（即使缺列也继续）
        checks = config.get("checks", {})
        self._run_checks(df, checks, result)
        
        # 检查数值范围
        ranges = config.get("ranges", {})
        self._check_ranges(df, ranges, result)
        
        return result
    
    def validate_all(self) -> List[ValidationResult]:
        """校验所有数据集"""
        results = []
        for dataset_config in self.schema.get("datasets", []):
            result = self.validate_dataset(dataset_config)
            results.append(result)
        return results
    
    def validate_dataset(self, config: Dict[str, Any]) -> ValidationResult:
        """校验单个数据集（从文件加载）
        
        Parameters
        ----------
        config : dict
            数据集配置，包含 path, required_columns, checks, ranges 等
        
        Returns
        -------
        ValidationResult
        """
        name = config.get("name", "unknown")
        path = self.data_root / config.get("path", "")
        
        result = ValidationResult(dataset_name=name, is_valid=True)
        
        # 检查文件存在性（支持 csv 和 parquet）
        csv_path = path
        parquet_path = Path(str(path).replace(".csv", ".parquet"))
        
        actual_path = None
        if csv_path.exists():
            actual_path = csv_path
        elif parquet_path.exists():
            actual_path = parquet_path
        
        if actual_path is None:
            result.is_valid = False
            result.errors.append(f"文件不存在: {path} (也未找到 .parquet 版本)")
            return result
        
        # 加载数据
        try:
            if actual_path.suffix == ".parquet":
                df = pd.read_parquet(actual_path)
            else:
                df = pd.read_csv(actual_path, index_col=0, parse_dates=True)
        except Exception as e:
            result.is_valid = False
            result.errors.append(f"无法读取文件 {actual_path}: {type(e).__name__}: {e}")
            return result
        
        result.stats["row_count"] = len(df)
        result.stats["column_count"] = len(df.columns)
        result.stats["date_range"] = f"{df.index.min()} ~ {df.index.max()}" if len(df) > 0 else "N/A"
        result.stats["file_path"] = str(actual_path)
        
        # 检查必需列（不再提前返回，继续执行其他检查）
        required_columns = config.get("required_columns", [])
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            result.is_valid = False
            result.errors.append(f"缺失必需列: {missing_columns}")
        
        # 执行检查规则
        checks = config.get("checks", {})
        self._run_checks(df, checks, result)
        
        # 检查数值范围
        ranges = config.get("ranges", {})
        self._check_ranges(df, ranges, result)
        
        return result
    
    def _run_checks(self, df: pd.DataFrame, checks: Dict[str, Any], result: ValidationResult) -> None:
        """执行检查规则"""
        
        # 缺失值比例检查
        max_missing = checks.get("max_missing_ratio", 1.0)
        for col in df.columns:
            missing_ratio = df[col].isna().mean()
            if missing_ratio > max_missing:
                result.warnings.append(
                    f"列 '{col}' 缺失率 {missing_ratio:.2%} 超过阈值 {max_missing:.2%}"
                )
            result.stats[f"{col}_missing_ratio"] = round(missing_ratio, 4)
        
        # 索引单调性检查
        if checks.get("enforce_monotonic_index", False):
            if not df.index.is_monotonic_increasing:
                result.warnings.append("索引非单调递增")
        
        # 重复索引检查
        if not checks.get("allow_duplicates", True):
            dup_count = df.index.duplicated().sum()
            if dup_count > 0:
                result.is_valid = False
                result.errors.append(f"存在 {dup_count} 个重复索引")
        
        # 无穷值检查
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            inf_count = np.isinf(df[col]).sum()
            if inf_count > 0:
                result.is_valid = False
                result.errors.append(f"列 '{col}' 存在 {inf_count} 个无穷值")
    
    def _check_ranges(self, df: pd.DataFrame, ranges: Dict[str, List[float]], result: ValidationResult) -> None:
        """检查数值范围"""
        for col, (min_val, max_val) in ranges.items():
            if col not in df.columns:
                continue
            
            col_data = df[col].dropna()
            if len(col_data) == 0:
                continue
            
            actual_min = col_data.min()
            actual_max = col_data.max()
            
            # 记录实际范围
            result.stats[f"{col}_range"] = f"[{actual_min:.4f}, {actual_max:.4f}]"
            
            # 检查是否超出预期范围
            out_of_range = ((col_data < min_val) | (col_data > max_val)).sum()
            if out_of_range > 0:
                pct = out_of_range / len(col_data)
                if pct > 0.01:  # 超过 1% 才警告
                    result.warnings.append(
                        f"列 '{col}' 有 {out_of_range} 个值 ({pct:.2%}) 超出范围 [{min_val}, {max_val}]"
                    )


def validate_dataframe(
    df: pd.DataFrame,
    name: str = "dataframe",
    required_cols: Optional[List[str]] = None,
    required_columns: Optional[List[str]] = None,  # 别名
    ranges: Optional[Dict[str, Tuple[float, float]]] = None,
    max_missing_ratio: float = 0.1,
    allow_nan: bool = True,
) -> ValidationResult:
    """快速校验单个 DataFrame
    
    Parameters
    ----------
    df : pd.DataFrame
        待校验数据
    name : str
        数据集名称
    required_cols : list of str, optional
        必需列（与 required_columns 等价）
    required_columns : list of str, optional
        必需列（与 required_cols 等价）
    ranges : dict, optional
        列值范围，格式 {"col": (min, max)}
    max_missing_ratio : float
        最大允许缺失比例
    allow_nan : bool
        是否允许 NaN（如为 False，任何 NaN 都会导致失败）
    
    Returns
    -------
    ValidationResult
    """
    result = ValidationResult(dataset_name=name, is_valid=True)
    result.stats["row_count"] = len(df)
    result.stats["column_count"] = len(df.columns)
    
    # 合并必需列参数
    req_cols = required_cols or required_columns or []
    
    # 检查必需列
    if req_cols:
        missing = [c for c in req_cols if c not in df.columns]
        if missing:
            result.is_valid = False
            result.errors.append(f"缺失必需列: {missing}")
    
    # 检查缺失率
    for col in df.columns:
        ratio = df[col].isna().mean()
        if ratio > max_missing_ratio:
            if allow_nan:
                result.warnings.append(f"列 '{col}' 缺失率 {ratio:.2%}")
            else:
                result.is_valid = False
                result.errors.append(f"列 '{col}' 缺失率 {ratio:.2%} 超过阈值")
    
    # 检查范围
    if ranges:
        for col, (min_v, max_v) in ranges.items():
            if col in df.columns:
                oob = ((df[col] < min_v) | (df[col] > max_v)).sum()
                if oob > 0:
                    result.warnings.append(f"列 '{col}' 有 {oob} 个值超出范围 [{min_v}, {max_v}]")
    
    # 检查无穷值
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    for col in numeric_cols:
        if np.isinf(df[col]).any():
            result.is_valid = False
            result.errors.append(f"列 '{col}' 存在无穷值")
    
    return result
