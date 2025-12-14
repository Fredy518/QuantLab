# -*- coding: utf-8 -*-
"""
验证报告生成器

封装现有 run_full_robustness_test，生成结构化报告。
"""

from typing import Any, Callable, Dict, List, Optional
from datetime import datetime
from pathlib import Path
import pandas as pd

from ..runner.run_robustness import (
    RobustnessRunner,
    RobustnessTestResult,
)
from ..core.logging import get_logger

logger = get_logger('report')


class ValidationReport:
    """验证报告生成器
    
    封装 RobustnessRunner，提供：
    - 结构化报告输出
    - Markdown/文本格式导出
    - 简单的统计显著性检验
    
    Examples
    --------
    >>> report = ValidationReport(strategy_type='erp', strategy_params={'buy_threshold': 0.03})
    >>> report.run(ts_code='000300.SH', start_date='2010-01-01')
    >>> report.save_markdown('report.md')
    >>> print(report.summary())
    """
    
    def __init__(
        self,
        strategy_type: str = 'erp',
        strategy_params: Dict[str, float] = None,
    ):
        """
        Parameters
        ----------
        strategy_type : str
            策略类型（如 'erp', 'ma50'）
        strategy_params : Dict, optional
            策略参数
        """
        self.strategy_type = strategy_type
        self.strategy_params = strategy_params or {'buy_threshold': 0.03, 'sell_threshold': 0.01}
        self.result: Optional[RobustnessTestResult] = None
        self.created_at: Optional[datetime] = None
    
    def run(
        self,
        ts_code: str = '000300.SH',
        start_date: str = '2010-01-01',
        end_date: Optional[str] = None,
        data_dir: str = 'data',
        split_ratio: float = 0.7,
        verbose: bool = True,
    ) -> RobustnessTestResult:
        """运行验证测试
        
        Parameters
        ----------
        ts_code : str
            标的代码
        start_date : str
            开始日期
        end_date : str, optional
            结束日期
        data_dir : str
            数据目录
        split_ratio : float
            样本分割比例
        verbose : bool
            是否打印进度
        
        Returns
        -------
        RobustnessTestResult
            验证结果
        """
        config = {
            'strategy_type': self.strategy_type,
            'strategy_params': self.strategy_params,
            'ts_code': ts_code,
            'start_date': start_date,
            'end_date': end_date,
            'data_dir': data_dir,
            'split_ratio': split_ratio,
            'output_dir': 'outputs/validation',
        }
        
        runner = RobustnessRunner(config)
        run_result = runner.run()
        
        # Extract RobustnessTestResult from runner
        self.result = runner._robustness_result
        self.created_at = datetime.now()
        
        if verbose:
            logger.info(f"Validation completed: {'ROBUST' if self.result.is_robust() else 'NOT ROBUST'}")
        
        return self.result
    
    def summary(self) -> str:
        """生成摘要"""
        if self.result is None:
            return "请先运行 run() 方法"
        
        r = self.result
        lines = [
            "=" * 60,
            "稳健性测试报告",
            "=" * 60,
            "",
            "1. 样本切分测试",
            f"   样本内收益率:    {r.in_sample_return:>10.2f}%",
            f"   样本内夏普比率:  {r.in_sample_sharpe:>10.2f}",
            f"   样本外收益率:    {r.out_sample_return:>10.2f}%",
            f"   样本外夏普比率:  {r.out_sample_sharpe:>10.2f}",
            f"   OOS/IS 比率:     {r.is_oos_ratio:>10.2f}",
            "",
            "2. 参数扰动测试",
            f"   收益率均值:      {r.param_perturbation_mean:>10.2f}%",
            f"   收益率标准差:    {r.param_perturbation_std:>10.2f}%",
            f"   收益率范围:      [{r.param_perturbation_min:.2f}%, {r.param_perturbation_max:.2f}%]",
            "",
            "3. 交易成本敏感性",
        ]
        
        for cost, ret in sorted(r.cost_sensitivity.items()):
            lines.append(f"   成本 {cost*100:.2f}%:      {ret:>10.2f}%")
        
        lines.extend([
            "",
            "=" * 60,
            f"综合评估: {'✅ 策略稳健' if r.is_robust() else '❌ 策略不稳健'}",
            "=" * 60,
        ])
        
        return "\n".join(lines)
    
    def is_robust(self) -> bool:
        """判断策略是否稳健"""
        if self.result is None:
            return False
        return self.result.is_robust()
    
    def to_markdown(self) -> str:
        """生成 Markdown 格式报告"""
        if self.result is None:
            return "# 验证报告\n\n请先运行 run() 方法"
        
        r = self.result
        
        md = f"""# 策略验证报告

**生成时间**: {self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else 'N/A'}

## 综合评估

**策略稳健性**: {'✅ 稳健' if r.is_robust() else '❌ 不稳健'}

## 1. 样本切分测试

| 指标 | 样本内 | 样本外 |
|------|--------|--------|
| 收益率 | {r.in_sample_return:.2f}% | {r.out_sample_return:.2f}% |
| Sharpe | {r.in_sample_sharpe:.2f} | {r.out_sample_sharpe:.2f} |

**OOS/IS 比率**: {r.is_oos_ratio:.2f}

## 2. 参数扰动测试

| 统计量 | 值 |
|--------|-----|
| 均值 | {r.param_perturbation_mean:.2f}% |
| 标准差 | {r.param_perturbation_std:.2f}% |
| 范围 | [{r.param_perturbation_min:.2f}%, {r.param_perturbation_max:.2f}%] |

## 3. 交易成本敏感性

| 成本 | 收益率 |
|------|--------|
"""
        for cost, ret in sorted(r.cost_sensitivity.items()):
            md += f"| {cost*100:.2f}% | {ret:.2f}% |\n"
        
        return md
    
    def save_markdown(self, filepath: str):
        """保存为 Markdown 文件"""
        content = self.to_markdown()
        Path(filepath).write_text(content, encoding='utf-8')
        logger.info(f"报告已保存至: {filepath}")
    
    def run_significance_test(
        self,
        benchmark_returns: pd.Series = None,
        n_bootstrap: int = 1000,
    ) -> Dict[str, Any]:
        """简单的统计显著性检验
        
        使用 Bootstrap 方法检验策略收益是否显著优于 0。
        
        Parameters
        ----------
        benchmark_returns : pd.Series, optional
            基准收益率序列（暂不使用）
        n_bootstrap : int
            Bootstrap 采样次数
        
        Returns
        -------
        Dict
            包含 p_value, is_significant 等
        """
        if self.result is None or 'out_sample_result' not in self.result.details:
            return {'error': '请先运行验证测试'}
        
        import numpy as np
        
        # 获取策略收益率序列
        out_result = self.result.details['out_sample_result']
        if not hasattr(out_result, 'equity_curve'):
            return {'error': '无法获取收益率序列'}
        
        equity = out_result.equity_curve
        returns = equity.pct_change().dropna()
        
        if len(returns) < 10:
            return {'error': '收益率序列过短'}
        
        # Bootstrap 检验：策略收益是否显著大于 0
        observed_mean = returns.mean()
        
        # 生成 Bootstrap 样本
        bootstrap_means = []
        for _ in range(n_bootstrap):
            sample = np.random.choice(returns, size=len(returns), replace=True)
            bootstrap_means.append(np.mean(sample))
        
        # 计算 p-value（单侧检验：收益 > 0）
        p_value = np.mean([m <= 0 for m in bootstrap_means])
        
        # 计算置信区间
        ci_lower = np.percentile(bootstrap_means, 2.5)
        ci_upper = np.percentile(bootstrap_means, 97.5)
        
        return {
            'observed_mean_daily_return': observed_mean,
            'bootstrap_std': np.std(bootstrap_means),
            'ci_95': (ci_lower, ci_upper),
            'p_value': p_value,
            'is_significant': p_value < 0.05,
        }

