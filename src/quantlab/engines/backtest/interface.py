"""
回测引擎统一接口

定义 BacktestResult 数据类和 BacktestEngine 抽象基类，
确保所有回测引擎返回统一格式的结果。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional, Dict
import pandas as pd
import json
import numpy as np


@dataclass
class BacktestResult:
    """
    统一的回测结果对象
    
    所有回测引擎（hikyuu、qlib 等）都应返回此格式的结果，
    确保评估工具和后续分析可以统一处理。
    
    属性：
        equity_curve: 权益曲线（DatetimeIndex Series）
        trades: 交易记录 DataFrame
        positions: 持仓记录 DataFrame
        metrics: 绩效指标字典（包含 total_return, sharpe, max_drawdown 等）
        logs: 运行日志列表
        output_path: 输出路径（初始为 None，save() 时设置）
        run_meta: 运行元数据字典
    """
    
    # 核心结果
    equity_curve: pd.Series          # 权益曲线（DatetimeIndex）
    trades: pd.DataFrame             # 交易记录
    positions: pd.DataFrame          # 持仓记录
    
    # 绩效指标
    metrics: Dict[str, Any]          # 包含 total_return, sharpe, max_drawdown 等
    
    # 元数据
    logs: List[str]                  # 运行日志
    output_path: Optional[Path]      # 输出路径（初始为 None，save() 时设置）
    run_meta: Dict[str, Any]         # 运行元数据
    
    def save(self, output_dir: Path) -> Path:
        """
        保存回测结果到磁盘
        
        将权益曲线、交易记录、持仓记录、指标和元数据保存为 CSV/JSON 文件。
        
        参数：
            output_dir: 输出目录路径
            
        返回：
            输出目录路径
            
        生成的文件：
            - equity_curve.csv: 权益曲线
            - trades.csv: 交易记录
            - positions.csv: 持仓记录
            - metrics.json: 绩效指标
            - run_meta.json: 运行元数据
        """
        # 确保输出目录存在
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存权益曲线
        self.equity_curve.to_csv(output_dir / "equity_curve.csv")
        
        # 保存交易记录
        self.trades.to_csv(output_dir / "trades.csv", index=False)
        
        # 保存持仓记录
        self.positions.to_csv(output_dir / "positions.csv", index=False)
        
        # 保存绩效指标
        # 处理可能的非序列化对象（如 numpy 类型）
        metrics_serializable = self._make_serializable(self.metrics)
        with open(output_dir / "metrics.json", "w", encoding="utf-8") as f:
            json.dump(metrics_serializable, f, indent=2, ensure_ascii=False)
        
        # 保存运行元数据
        run_meta_serializable = self._make_serializable(self.run_meta)
        with open(output_dir / "run_meta.json", "w", encoding="utf-8") as f:
            json.dump(run_meta_serializable, f, indent=2, ensure_ascii=False)
        
        # 更新 output_path
        self.output_path = output_dir
        
        return output_dir
    
    @staticmethod
    def _make_serializable(obj: Any) -> Any:
        """
        将对象转换为 JSON 可序列化的格式
        
        处理 numpy 类型、datetime 等特殊类型。
        
        参数：
            obj: 待转换对象
            
        返回：
            JSON 可序列化的对象
        """
        if isinstance(obj, dict):
            return {k: BacktestResult._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [BacktestResult._make_serializable(item) for item in obj]
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, (datetime, pd.Timestamp)):
            return obj.isoformat()
        elif isinstance(obj, Path):
            return str(obj)
        elif isinstance(obj, pd.Series):
            return obj.to_dict()
        elif isinstance(obj, pd.DataFrame):
            return obj.to_dict(orient="records")
        else:
            return obj


class BacktestEngine(ABC):
    """
    回测引擎统一接口
    
    所有回测引擎（hikyuu、qlib 等）都应继承此类并实现 run() 方法。
    
    设计理念：
    - 轻量统一接口：最小化接口复杂度
    - 多框架适配：支持不同回测框架的适配器
    - 统一输出：所有引擎返回 BacktestResult 对象
    """
    
    @abstractmethod
    def run(
        self,
        strategy: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs
    ) -> BacktestResult:
        """
        运行回测
        
        参数：
            strategy: 策略对象（格式由具体引擎定义）
            start_date: 回测开始日期
            end_date: 回测结束日期
            initial_capital: 初始资金（默认 100 万）
            **kwargs: 引擎特定参数
            
        返回：
            统一的 BacktestResult 对象
            
        异常：
            NotImplementedError: 子类必须实现此方法
        """
        pass
