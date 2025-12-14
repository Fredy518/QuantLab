# -*- coding: utf-8 -*-
"""
稳健性检验模块简化测试

测试 quantlab.eval.robustness 模块的核心功能，不依赖 hikyuu。
"""

import numpy as np
import pandas as pd
import pytest
from pathlib import Path
import tempfile

from quantlab.eval.robustness import (
    RobustnessReport,
    ParameterSensitivityResult,
    StabilityAnalysisResult,
    _auto_split_periods,
)


# ============================================================================
# 单元测试
# ============================================================================

class TestParameterSensitivityResult:
    """参数敏感性结果单元测试"""
    
    def test_param_sensitivity_creation(self):
        """测试参数敏感性结果创建"""
        param_grid = {'buy_threshold': [0.02, 0.03], 'sell_threshold': [0.01, 0.02]}
        results = [
            {'buy_threshold': 0.02, 'sell_threshold': 0.01, 'score': 0.5},
            {'buy_threshold': 0.02, 'sell_threshold': 0.02, 'score': 0.6},
            {'buy_threshold': 0.03, 'sell_threshold': 0.01, 'score': 0.7},
            {'buy_threshold': 0.03, 'sell_threshold': 0.02, 'score': 0.65},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        
        assert result.best_score == 0.7
        assert result.worst_score == 0.5
        assert result.avg_score == 0.625
        assert result.best_params['buy_threshold'] == 0.03
        assert result.best_params['sell_threshold'] == 0.01
    
    def test_param_sensitivity_importance(self):
        """测试参数重要性计算"""
        param_grid = {'param_a': [1, 2], 'param_b': [10, 20]}
        results = [
            {'param_a': 1, 'param_b': 10, 'score': 0.5},
            {'param_a': 1, 'param_b': 20, 'score': 0.6},
            {'param_a': 2, 'param_b': 10, 'score': 0.8},
            {'param_a': 2, 'param_b': 20, 'score': 0.9},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        
        # param_a 的重要性应该更高（从 0.55 到 0.85）
        assert 'param_a' in result.param_importance
        assert 'param_b' in result.param_importance
        assert result.param_importance['param_a'] > result.param_importance['param_b']
    
    def test_param_sensitivity_to_dataframe(self):
        """测试转换为 DataFrame"""
        param_grid = {'param_a': [1, 2]}
        results = [
            {'param_a': 1, 'score': 0.5},
            {'param_a': 2, 'score': 0.6},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        df = result.to_dataframe()
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert 'param_a' in df.columns
        assert 'score' in df.columns
    
    def test_param_sensitivity_summary(self):
        """测试摘要生成"""
        param_grid = {'param_a': [1, 2]}
        results = [
            {'param_a': 1, 'score': 0.5},
            {'param_a': 2, 'score': 0.6},
        ]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        summary = result.summary()
        
        assert isinstance(summary, str)
        assert '最优得分' in summary
        assert '0.6' in summary


class TestStabilityAnalysisResult:
    """稳定性分析结果单元测试"""
    
    def test_stability_creation(self):
        """测试稳定性分析结果创建"""
        period_results = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.5},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.6},
            {'period_start': '2020-07-01', 'period_end': '2020-09-30', 'score': 0.55},
            {'period_start': '2020-10-01', 'period_end': '2020-12-31', 'score': 0.58},
        ]
        
        result = StabilityAnalysisResult(period_results=period_results)
        
        assert result.avg_score == pytest.approx(0.5575)
        assert result.min_score == 0.5
        assert result.max_score == 0.6
    
    def test_stability_score_calculation(self):
        """测试稳定性分数计算"""
        # 高稳定性：所有值都接近
        period_results_stable = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.50},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.51},
            {'period_start': '2020-07-01', 'period_end': '2020-09-30', 'score': 0.50},
            {'period_start': '2020-10-01', 'period_end': '2020-12-31', 'score': 0.51},
        ]
        
        result_stable = StabilityAnalysisResult(period_results=period_results_stable)
        
        # 低稳定性：值差异大
        period_results_unstable = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.1},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.9},
            {'period_start': '2020-07-01', 'period_end': '2020-09-30', 'score': 0.2},
            {'period_start': '2020-10-01', 'period_end': '2020-12-31', 'score': 0.8},
        ]
        
        result_unstable = StabilityAnalysisResult(period_results=period_results_unstable)
        
        # 稳定的结果应该有更高的稳定性分数
        assert result_stable.stability_score > result_unstable.stability_score
    
    def test_stability_to_dataframe(self):
        """测试转换为 DataFrame"""
        period_results = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.5},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.6},
        ]
        
        result = StabilityAnalysisResult(period_results=period_results)
        df = result.to_dataframe()
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert 'period_start' in df.columns
        assert 'score' in df.columns


class TestRobustnessReport:
    """稳健性检验报告单元测试"""
    
    def test_robustness_report_creation(self):
        """测试稳健性报告创建"""
        report = RobustnessReport()
        
        assert report.param_sensitivity is None
        assert report.stability is None
        assert report.walk_forward is None
        assert report.created_at is not None
    
    def test_robustness_report_save(self):
        """测试稳健性报告保存"""
        param_grid = {'param_a': [1, 2]}
        results = [
            {'param_a': 1, 'score': 0.5},
            {'param_a': 2, 'score': 0.6},
        ]
        
        param_sensitivity = ParameterSensitivityResult(
            param_grid=param_grid,
            results=results
        )
        
        report = RobustnessReport(param_sensitivity=param_sensitivity)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            report.save(Path(tmpdir))
            
            # 检查文件是否被创建
            assert (Path(tmpdir) / "param_sensitivity.csv").exists()
            assert (Path(tmpdir) / "param_sensitivity_summary.json").exists()
            assert (Path(tmpdir) / "robustness_report.txt").exists()


class TestAutoSplitPeriods:
    """自动分割时间段单元测试"""
    
    def test_auto_split_periods_basic(self):
        """测试基本时间段分割"""
        dates = pd.date_range('2020-01-01', periods=100)
        data = pd.DataFrame({'value': range(100)}, index=dates)
        
        periods = _auto_split_periods(data, n_periods=5)
        
        assert len(periods) == 5
        # 每个时间段应该是 (start_date, end_date) 元组
        for start, end in periods:
            assert isinstance(start, str)
            assert isinstance(end, str)
    
    def test_auto_split_periods_coverage(self):
        """测试时间段覆盖完整数据"""
        dates = pd.date_range('2020-01-01', periods=100)
        data = pd.DataFrame({'value': range(100)}, index=dates)
        
        periods = _auto_split_periods(data, n_periods=5)
        
        # 第一个时间段应该从数据开始
        assert periods[0][0] == '2020-01-01'
        # 最后一个时间段应该到数据结束
        assert periods[-1][1] == str(dates[-1].date())
    
    def test_auto_split_periods_different_sizes(self):
        """测试不同大小的数据分割"""
        for n_days in [50, 100, 200, 500]:
            dates = pd.date_range('2020-01-01', periods=n_days)
            data = pd.DataFrame({'value': range(n_days)}, index=dates)
            
            for n_periods in [3, 5, 10]:
                periods = _auto_split_periods(data, n_periods=n_periods)
                assert len(periods) == n_periods


# ============================================================================
# 参数敏感性分析单元测试
# ============================================================================

class TestParameterSensitivityAnalysis:
    """参数敏感性分析单元测试"""
    
    def test_param_sensitivity_empty_results(self):
        """测试空结果处理"""
        param_grid = {'param_a': [1, 2]}
        results = []
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        
        assert result.best_score == 0.0
        assert result.avg_score == 0.0
        assert result.std_score == 0.0
    
    def test_param_sensitivity_single_result(self):
        """测试单个结果"""
        param_grid = {'param_a': [1]}
        results = [{'param_a': 1, 'score': 0.5}]
        
        result = ParameterSensitivityResult(param_grid=param_grid, results=results)
        
        assert result.best_score == 0.5
        assert result.worst_score == 0.5
        assert result.avg_score == 0.5
        assert result.std_score == 0.0


# ============================================================================
# 稳定性分析单元测试
# ============================================================================

class TestStabilityAnalysis:
    """稳定性分析单元测试"""
    
    def test_stability_empty_results(self):
        """测试空结果处理"""
        result = StabilityAnalysisResult(period_results=[])
        
        assert result.avg_score == 0.0
        assert result.std_score == 0.0
        assert result.stability_score == 0.0
    
    def test_stability_single_period(self):
        """测试单个时间段"""
        period_results = [
            {'period_start': '2020-01-01', 'period_end': '2020-12-31', 'score': 0.5},
        ]
        
        result = StabilityAnalysisResult(period_results=period_results)
        
        assert result.avg_score == 0.5
        assert result.min_score == 0.5
        assert result.max_score == 0.5
        assert result.std_score == 0.0
    
    def test_stability_threshold(self):
        """测试稳定性阈值"""
        # 高稳定性
        period_results_stable = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.50},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.51},
        ]
        
        result_stable = StabilityAnalysisResult(
            period_results=period_results_stable,
            stability_threshold=0.7
        )
        
        assert result_stable.is_stable is True
        
        # 低稳定性
        period_results_unstable = [
            {'period_start': '2020-01-01', 'period_end': '2020-03-31', 'score': 0.1},
            {'period_start': '2020-04-01', 'period_end': '2020-06-30', 'score': 0.9},
        ]
        
        result_unstable = StabilityAnalysisResult(
            period_results=period_results_unstable,
            stability_threshold=0.7
        )
        
        assert result_unstable.is_stable is False


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
