# -*- coding: utf-8 -*-
"""
实验追踪器

轻量级实验元数据追踪，支持：
1. 记录实验配置和结果
2. 比较不同实验
3. 查询历史实验
4. 导出实验报告

设计原则：
- 无外部依赖（纯 JSON 存储）
- 与现有工作流无缝集成
- 支持增量更新
"""

import hashlib
import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ExperimentRecord:
    """实验记录"""
    
    # 基本信息
    experiment_id: str
    name: str
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    status: str = "created"  # created, running, completed, failed
    
    # 配置
    config: Dict[str, Any] = field(default_factory=dict)
    
    # 数据信息
    dataset_path: Optional[str] = None
    dataset_hash: Optional[str] = None
    n_samples: int = 0
    n_features: int = 0
    date_range: Optional[Dict[str, str]] = None
    
    # 模型信息
    model_type: Optional[str] = None
    model_params: Dict[str, Any] = field(default_factory=dict)
    
    # 训练结果
    train_metrics: Dict[str, float] = field(default_factory=dict)
    validation_metrics: Dict[str, float] = field(default_factory=dict)
    
    # 回测结果
    backtest_metrics: Dict[str, float] = field(default_factory=dict)
    
    # 文件路径
    model_path: Optional[str] = None
    output_dir: Optional[str] = None
    
    # 标签和备注
    tags: List[str] = field(default_factory=list)
    notes: str = ""
    
    # 更新时间
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExperimentRecord":
        """从字典创建"""
        return cls(**data)
    
    def update(self, **kwargs) -> None:
        """更新字段"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now().isoformat()


class ExperimentTracker:
    """实验追踪器
    
    用于记录和管理 ML 实验的元数据。
    
    Examples
    --------
    >>> tracker = ExperimentTracker("outputs/experiments")
    >>> 
    >>> # 创建新实验
    >>> exp = tracker.create_experiment(
    ...     name="timing_lgbm_v1",
    ...     config={"model": "lgbm", "train_span": 156},
    ... )
    >>> 
    >>> # 更新实验状态
    >>> tracker.update_experiment(exp.experiment_id, status="running")
    >>> 
    >>> # 记录训练结果
    >>> tracker.log_metrics(exp.experiment_id, train_metrics={"accuracy": 0.75})
    >>> 
    >>> # 查询实验
    >>> experiments = tracker.list_experiments(model_type="lgbm")
    >>> 
    >>> # 比较实验
    >>> comparison = tracker.compare_experiments(["exp_001", "exp_002"])
    """
    
    def __init__(
        self,
        base_dir: Union[str, Path, None] = None,
        auto_save: bool = True,
    ):
        """
        Parameters
        ----------
        base_dir : str or Path or None
            实验数据存储目录。如果为None，会自动推断目录位置
        auto_save : bool
            是否自动保存更改
        """
        if base_dir is None:
            base_dir = self._infer_base_dir()
        elif isinstance(base_dir, str) and base_dir.startswith("auto:"):
            # 支持 "auto:output_dir" 这样的语法
            _, reference_dir = base_dir.split(":", 1)
            base_dir = self._infer_base_dir_from_reference(Path(reference_dir))

        self.base_dir = Path(base_dir)
        self.auto_save = auto_save

        # 创建目录
        self.base_dir.mkdir(parents=True, exist_ok=True)

        # 实验索引文件
        self.index_file = self.base_dir / "experiments_index.json"
        
        # 加载索引
        self._index: Dict[str, str] = self._load_index()

    def _infer_base_dir(self) -> Path:
        """自动推断实验目录位置"""
        # 尝试查找项目根目录下的 experiments 目录
        try:
            # 查找项目根目录（包含 data_infra 和 strategy_lab_hky 的目录）
            script_dir = Path(__file__).resolve()
            for parent in script_dir.parents:
                if (parent / "data_infra").is_dir() and (parent / "strategy_lab_hky").is_dir():
                    experiments_dir = parent / "outputs" / "experiments"
                    return experiments_dir
        except Exception:
            pass

        # 回退到当前目录下的 experiments
        return Path("experiments")

    def _infer_base_dir_from_reference(self, reference_dir: Path) -> Path:
        """从参考目录推断实验目录位置

        Parameters
        ----------
        reference_dir : Path
            参考目录，通常是输出目录

        Returns
        -------
        Path
            实验目录路径
        """
        # 假设实验目录与输出目录同级
        experiments_dir = reference_dir.parent / "experiments"

        # 如果不存在，尝试在项目根目录下创建
        if not experiments_dir.exists():
            try:
                script_dir = Path(__file__).resolve()
                for parent in script_dir.parents:
                    if (parent / "data_infra").is_dir() and (parent / "strategy_lab_hky").is_dir():
                        experiments_dir = parent / "outputs" / "experiments"
                        break
            except Exception:
                pass

        return experiments_dir

    def _load_index(self) -> Dict[str, str]:
        """加载实验索引"""
        if self.index_file.exists():
            with open(self.index_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}
    
    def _save_index(self) -> None:
        """保存实验索引"""
        with open(self.index_file, "w", encoding="utf-8") as f:
            json.dump(self._index, f, indent=2, ensure_ascii=False)
    
    def _get_experiment_path(self, experiment_id: str) -> Path:
        """获取实验文件路径"""
        return self.base_dir / f"{experiment_id}.json"
    
    def _generate_experiment_id(self, name: str) -> str:
        """生成实验 ID"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        hash_suffix = hashlib.md5(f"{name}_{timestamp}".encode()).hexdigest()[:6]
        return f"exp_{timestamp}_{hash_suffix}"
    
    def create_experiment(
        self,
        name: str,
        config: Optional[Dict[str, Any]] = None,
        model_type: Optional[str] = None,
        model_params: Optional[Dict[str, Any]] = None,
        dataset_path: Optional[str] = None,
        tags: Optional[List[str]] = None,
        notes: str = "",
    ) -> ExperimentRecord:
        """创建新实验
        
        Parameters
        ----------
        name : str
            实验名称
        config : dict, optional
            实验配置
        model_type : str, optional
            模型类型
        model_params : dict, optional
            模型参数
        dataset_path : str, optional
            数据集路径
        tags : list of str, optional
            标签
        notes : str
            备注
        
        Returns
        -------
        ExperimentRecord
            创建的实验记录
        """
        experiment_id = self._generate_experiment_id(name)
        
        record = ExperimentRecord(
            experiment_id=experiment_id,
            name=name,
            config=config or {},
            model_type=model_type,
            model_params=model_params or {},
            dataset_path=dataset_path,
            tags=tags or [],
            notes=notes,
        )
        
        # 保存实验
        self._save_experiment(record)
        
        # 更新索引
        self._index[experiment_id] = name
        if self.auto_save:
            self._save_index()
        
        logger.info(f"创建实验: {experiment_id} ({name})")
        
        return record
    
    def _save_experiment(self, record: ExperimentRecord) -> None:
        """保存实验记录"""
        path = self._get_experiment_path(record.experiment_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(record.to_dict(), f, indent=2, ensure_ascii=False)
    
    def load_experiment(self, experiment_id: str) -> ExperimentRecord:
        """加载实验记录
        
        Parameters
        ----------
        experiment_id : str
            实验 ID
        
        Returns
        -------
        ExperimentRecord
        """
        path = self._get_experiment_path(experiment_id)
        
        if not path.exists():
            raise FileNotFoundError(f"实验不存在: {experiment_id}")
        
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        return ExperimentRecord.from_dict(data)
    
    def update_experiment(
        self,
        experiment_id: str,
        **kwargs,
    ) -> ExperimentRecord:
        """更新实验记录
        
        Parameters
        ----------
        experiment_id : str
            实验 ID
        **kwargs
            要更新的字段
        
        Returns
        -------
        ExperimentRecord
            更新后的记录
        """
        record = self.load_experiment(experiment_id)
        record.update(**kwargs)
        
        if self.auto_save:
            self._save_experiment(record)
        
        return record
    
    def log_metrics(
        self,
        experiment_id: str,
        train_metrics: Optional[Dict[str, float]] = None,
        validation_metrics: Optional[Dict[str, float]] = None,
        backtest_metrics: Optional[Dict[str, float]] = None,
    ) -> ExperimentRecord:
        """记录指标
        
        Parameters
        ----------
        experiment_id : str
            实验 ID
        train_metrics : dict, optional
            训练指标
        validation_metrics : dict, optional
            验证指标
        backtest_metrics : dict, optional
            回测指标
        
        Returns
        -------
        ExperimentRecord
        """
        record = self.load_experiment(experiment_id)
        
        if train_metrics:
            record.train_metrics.update(train_metrics)
        if validation_metrics:
            record.validation_metrics.update(validation_metrics)
        if backtest_metrics:
            record.backtest_metrics.update(backtest_metrics)
        
        record.updated_at = datetime.now().isoformat()
        
        if self.auto_save:
            self._save_experiment(record)
        
        return record
    
    def set_status(
        self,
        experiment_id: str,
        status: str,
    ) -> ExperimentRecord:
        """设置实验状态
        
        Parameters
        ----------
        experiment_id : str
            实验 ID
        status : str
            状态: created, running, completed, failed
        """
        return self.update_experiment(experiment_id, status=status)
    
    def list_experiments(
        self,
        name_pattern: Optional[str] = None,
        model_type: Optional[str] = None,
        status: Optional[str] = None,
        tags: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[ExperimentRecord]:
        """列出实验
        
        Parameters
        ----------
        name_pattern : str, optional
            名称模式（支持子串匹配）
        model_type : str, optional
            模型类型过滤
        status : str, optional
            状态过滤
        tags : list of str, optional
            标签过滤（满足任一标签）
        start_date : str, optional
            创建时间起始
        end_date : str, optional
            创建时间结束
        
        Returns
        -------
        list of ExperimentRecord
        """
        experiments = []
        
        for exp_id in self._index:
            try:
                record = self.load_experiment(exp_id)
                
                # 应用过滤器
                if name_pattern and name_pattern.lower() not in record.name.lower():
                    continue
                
                if model_type and record.model_type != model_type:
                    continue
                
                if status and record.status != status:
                    continue
                
                if tags and not any(t in record.tags for t in tags):
                    continue
                
                if start_date and record.created_at < start_date:
                    continue
                
                if end_date and record.created_at > end_date:
                    continue
                
                experiments.append(record)
                
            except Exception as e:
                logger.warning(f"加载实验 {exp_id} 失败: {e}")
        
        # 按创建时间排序（最新在前）
        experiments.sort(key=lambda x: x.created_at, reverse=True)
        
        return experiments
    
    def compare_experiments(
        self,
        experiment_ids: List[str],
        metrics: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """比较多个实验
        
        Parameters
        ----------
        experiment_ids : list of str
            要比较的实验 ID 列表
        metrics : list of str, optional
            要比较的指标（默认比较所有指标）
        
        Returns
        -------
        pd.DataFrame
            比较结果表格
        """
        records = []
        
        for exp_id in experiment_ids:
            try:
                record = self.load_experiment(exp_id)
                
                row = {
                    "experiment_id": record.experiment_id,
                    "name": record.name,
                    "status": record.status,
                    "model_type": record.model_type,
                    "created_at": record.created_at,
                }
                
                # 添加训练指标
                for key, value in record.train_metrics.items():
                    if metrics is None or key in metrics:
                        row[f"train_{key}"] = value
                
                # 添加验证指标
                for key, value in record.validation_metrics.items():
                    if metrics is None or key in metrics:
                        row[f"val_{key}"] = value
                
                # 添加回测指标
                for key, value in record.backtest_metrics.items():
                    if metrics is None or key in metrics:
                        row[f"bt_{key}"] = value
                
                records.append(row)
                
            except Exception as e:
                logger.warning(f"加载实验 {exp_id} 失败: {e}")
        
        return pd.DataFrame(records)
    
    def get_best_experiment(
        self,
        metric: str,
        metric_type: str = "validation",
        higher_is_better: bool = True,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Optional[ExperimentRecord]:
        """获取最佳实验
        
        Parameters
        ----------
        metric : str
            要优化的指标
        metric_type : str
            指标类型: train, validation, backtest
        higher_is_better : bool
            是否越大越好
        filters : dict, optional
            过滤条件
        
        Returns
        -------
        ExperimentRecord or None
        """
        experiments = self.list_experiments(**(filters or {}))
        
        if not experiments:
            return None
        
        best_record = None
        best_value = None
        
        for record in experiments:
            if metric_type == "train":
                metrics = record.train_metrics
            elif metric_type == "validation":
                metrics = record.validation_metrics
            else:
                metrics = record.backtest_metrics
            
            value = metrics.get(metric)
            if value is None:
                continue
            
            if best_value is None:
                best_value = value
                best_record = record
            elif higher_is_better and value > best_value:
                best_value = value
                best_record = record
            elif not higher_is_better and value < best_value:
                best_value = value
                best_record = record
        
        return best_record
    
    def delete_experiment(self, experiment_id: str) -> bool:
        """删除实验
        
        Parameters
        ----------
        experiment_id : str
            实验 ID
        
        Returns
        -------
        bool
            是否成功删除
        """
        path = self._get_experiment_path(experiment_id)
        
        if path.exists():
            path.unlink()
            self._index.pop(experiment_id, None)
            if self.auto_save:
                self._save_index()
            logger.info(f"删除实验: {experiment_id}")
            return True
        
        return False
    
    def export_to_csv(
        self,
        output_path: Union[str, Path],
        filters: Optional[Dict[str, Any]] = None,
    ) -> Path:
        """导出实验到 CSV
        
        Parameters
        ----------
        output_path : str or Path
            输出路径
        filters : dict, optional
            过滤条件
        
        Returns
        -------
        Path
            输出文件路径
        """
        experiments = self.list_experiments(**(filters or {}))
        
        if not experiments:
            logger.warning("没有实验可导出")
            return None
        
        exp_ids = [exp.experiment_id for exp in experiments]
        df = self.compare_experiments(exp_ids)
        
        output_path = Path(output_path)
        df.to_csv(output_path, index=False, encoding="utf-8-sig")
        
        logger.info(f"导出 {len(df)} 个实验到: {output_path}")
        
        return output_path
    
    def generate_report(
        self,
        experiment_ids: Optional[List[str]] = None,
        output_path: Optional[Union[str, Path]] = None,
    ) -> str:
        """生成实验报告
        
        Parameters
        ----------
        experiment_ids : list of str, optional
            要包含的实验（默认全部）
        output_path : str or Path, optional
            输出文件路径
        
        Returns
        -------
        str
            Markdown 格式的报告
        """
        if experiment_ids:
            experiments = [self.load_experiment(eid) for eid in experiment_ids]
        else:
            experiments = self.list_experiments()
        
        # 生成 Markdown 报告
        lines = [
            "# 实验报告",
            f"\n生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"\n共 {len(experiments)} 个实验\n",
            "## 实验列表\n",
        ]
        
        for exp in experiments:
            lines.append(f"### {exp.name} ({exp.experiment_id})")
            lines.append(f"- 状态: {exp.status}")
            lines.append(f"- 模型: {exp.model_type}")
            lines.append(f"- 创建时间: {exp.created_at}")
            
            if exp.train_metrics:
                lines.append(f"- 训练指标: {exp.train_metrics}")
            if exp.validation_metrics:
                lines.append(f"- 验证指标: {exp.validation_metrics}")
            if exp.backtest_metrics:
                lines.append(f"- 回测指标: {exp.backtest_metrics}")
            
            lines.append("")
        
        report = "\n".join(lines)
        
        if output_path:
            output_path = Path(output_path)
            output_path.write_text(report, encoding="utf-8")
            logger.info(f"报告已保存到: {output_path}")
        
        return report


# 便捷函数
def get_tracker(base_dir: Union[str, Path, None] = None) -> ExperimentTracker:
    """获取实验追踪器实例

    Parameters
    ----------
    base_dir : str or Path or None
        实验目录路径。如果为None，会自动推断

    Returns
    -------
    ExperimentTracker
        配置好的追踪器实例
    """
    return ExperimentTracker(base_dir)


__all__ = [
    "ExperimentRecord",
    "ExperimentTracker",
    "get_tracker",
]
