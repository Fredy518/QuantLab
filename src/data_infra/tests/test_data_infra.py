"""
data_infra 包单元测试

测试数据基础设施的核心功能：
- transforms: 数据转换函数
- validators: 数据验证
- registry: 数据注册表
- fetchers: 数据获取器注册
"""

import numpy as np
import pandas as pd
import pytest

# ============================================================
# Transforms 测试
# ============================================================

class TestTransforms:
    """数据转换函数测试"""
    
    def test_zscore_normal(self):
        """测试正常 z-score 计算"""
        from data_infra.cleaners import zscore
        
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = zscore(s)
        
        assert abs(result.mean()) < 1e-10  # 均值应为 0
        assert abs(result.std() - 1.0) < 0.1  # 标准差约为 1
    
    def test_zscore_constant_series(self):
        """测试常数序列的 z-score（应返回全 0）"""
        from data_infra.cleaners import zscore
        
        s = pd.Series([5.0, 5.0, 5.0, 5.0])
        result = zscore(s)
        
        assert (result == 0).all()
    
    def test_zscore_with_nan(self):
        """测试包含 NaN 的 z-score"""
        from data_infra.cleaners import zscore
        
        s = pd.Series([1.0, 2.0, np.nan, 4.0, 5.0])
        result = zscore(s)
        
        assert pd.isna(result.iloc[2])  # NaN 位置保持 NaN
        assert not pd.isna(result.iloc[0])
    
    def test_minmax_scale(self):
        """测试 min-max 缩放"""
        from data_infra.cleaners import minmax_scale
        
        s = pd.Series([10.0, 20.0, 30.0, 40.0, 50.0])
        result = minmax_scale(s)
        
        assert result.min() == 0.0
        assert result.max() == 1.0
    
    def test_rolling_zscore(self):
        """测试滚动 z-score"""
        from data_infra.cleaners import rolling_zscore
        
        s = pd.Series(range(100), dtype=float)
        result = rolling_zscore(s, window=20)
        
        # 前面应该有 NaN（窗口不足）
        assert pd.isna(result.iloc[:9]).all()
        # 后面应该有值
        assert not pd.isna(result.iloc[-1])
    
    def test_winsorize(self):
        """测试去极值"""
        from data_infra.cleaners import winsorize
        
        # 创建有足够数据点的序列以使滚动窗口有效
        s = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 1000], dtype=float)
        result = winsorize(s, window=15, n_std=2, min_periods=10)
        
        # 极值 1000 应该被截断（最后几个值应该小于 1000）
        assert result.iloc[-1] < 1000
    
    def test_quantile_bins(self):
        """测试分位数分箱"""
        from data_infra.cleaners import quantile_bins
        
        s = pd.Series(range(100), dtype=float)
        result = quantile_bins(s, quantiles=[0.25, 0.5, 0.75])
        
        # 应该有 4 个分箱 (0, 1, 2, 3)
        assert set(result.dropna().unique()) == {0.0, 1.0, 2.0, 3.0}
    
    def test_rolling_percentile(self):
        """测试滚动百分位"""
        from data_infra.cleaners import rolling_percentile
        
        s = pd.Series(range(50), dtype=float)
        result = rolling_percentile(s, window=20)
        
        # 最后一个值应该是 1.0（最大）
        assert result.iloc[-1] == 1.0
    
    def test_diff_pct(self):
        """测试百分比变化"""
        from data_infra.cleaners import diff_pct
        
        s = pd.Series([100.0, 110.0, 121.0])
        result = diff_pct(s)
        
        assert pd.isna(result.iloc[0])
        assert abs(result.iloc[1] - 0.1) < 1e-10
        assert abs(result.iloc[2] - 0.1) < 1e-10
    
    def test_log_return(self):
        """测试对数收益率"""
        from data_infra.cleaners import log_return
        
        s = pd.Series([100.0, 110.0])
        result = log_return(s)
        
        expected = np.log(1.1)
        assert abs(result.iloc[1] - expected) < 1e-10
    
    def test_ema(self):
        """测试指数移动平均"""
        from data_infra.cleaners import ema
        
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = ema(s, span=3)
        
        assert result.iloc[0] == 1.0  # 第一个值等于原值
        assert result.iloc[-1] > result.iloc[0]  # 应该递增


# ============================================================
# Validators 测试
# ============================================================

class TestValidators:
    """数据验证器测试"""
    
    def test_validate_dataframe_pass(self):
        """测试正常数据验证通过"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({
            "a": [1.0, 2.0, 3.0],
            "b": [4.0, 5.0, 6.0],
        })
        
        result = validate_dataframe(df, required_cols=["a", "b"])
        
        assert result.passed
        assert len(result.errors) == 0
    
    def test_validate_dataframe_missing_column(self):
        """测试缺失列验证失败"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({"a": [1.0, 2.0, 3.0]})
        
        result = validate_dataframe(df, required_cols=["a", "b"])
        
        assert not result.passed
        assert any("缺失必需列" in e for e in result.errors)
    
    def test_validate_dataframe_infinite_values(self):
        """测试无穷值验证失败"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({"a": [1.0, np.inf, 3.0]})
        
        result = validate_dataframe(df)
        
        assert not result.passed
        assert any("无穷值" in e for e in result.errors)
    
    def test_validate_dataframe_high_missing(self):
        """测试高缺失率警告"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({"a": [1.0, np.nan, np.nan, np.nan, 5.0]})
        
        result = validate_dataframe(df, max_missing_ratio=0.5)
        
        assert result.passed  # 默认允许 NaN，只是警告
        assert len(result.warnings) > 0


# ============================================================
# Registry 测试
# ============================================================

class TestRegistry:
    """数据注册表测试"""
    
    def test_registry_singleton(self):
        """测试单例模式"""
        from data_infra import DataRegistry
        
        DataRegistry.reset_instance()
        r1 = DataRegistry.get_instance("data")
        r2 = DataRegistry.get_instance("data")
        
        assert r1 is r2
    
    def test_registry_list_datasets(self):
        """测试列出数据集"""
        from data_infra import DataRegistry
        
        registry = DataRegistry("data")
        datasets = registry.list_datasets()
        
        assert isinstance(datasets, list)
        # 应该有一些数据集（假设 data 目录存在）
        assert len(datasets) > 0
    
    def test_registry_get_with_filter(self):
        """测试带过滤条件获取数据"""
        from data_infra import DataRegistry
        
        registry = DataRegistry("data")
        
        # 获取 valuation 数据并过滤
        df = registry.get("valuation", start_date="2023-01-01")
        
        assert df.index.min() >= pd.Timestamp("2023-01-01")
    
    def test_registry_cache(self):
        """测试缓存功能"""
        from data_infra import DataRegistry
        
        registry = DataRegistry("data", cache_enabled=True)
        
        # 第一次加载
        df1 = registry.get("valuation")
        # 第二次应该从缓存
        df2 = registry.get("valuation")
        
        pd.testing.assert_frame_equal(df1, df2)


# ============================================================
# Fetchers 测试
# ============================================================

class TestFetchers:
    """数据获取器测试"""
    
    def test_fetcher_registry_list(self):
        """测试 FetcherRegistry 列表"""
        from data_infra.fetchers import FetcherRegistry
        
        fetchers = FetcherRegistry.list_all()
        
        assert isinstance(fetchers, list)
        assert len(fetchers) > 0
        assert "valuation" in fetchers
        assert "margin" in fetchers
    
    def test_fetcher_registry_get(self):
        """测试 FetcherRegistry 获取实例"""
        from data_infra.fetchers import FetcherRegistry
        
        fetcher = FetcherRegistry.get("valuation")
        
        assert fetcher.name == "valuation"
        assert fetcher.frequency == "daily"
    
    def test_fetcher_registry_unknown(self):
        """测试获取未知 fetcher 抛异常"""
        from data_infra.fetchers import FetcherRegistry
        
        with pytest.raises(KeyError):
            FetcherRegistry.get("unknown_fetcher")
    
    def test_base_fetcher_clean(self):
        """测试 BaseFetcher.clean 方法"""
        from data_infra.fetchers import FetcherRegistry
        
        fetcher = FetcherRegistry.get("valuation")
        
        # 创建测试数据（包含一行全空）
        df = pd.DataFrame({
            "a": [3.0, 1.0, 2.0, np.nan],
            "b": [np.nan, np.nan, np.nan, np.nan],  # 全空行
        }, index=pd.to_datetime(["2023-01-03", "2023-01-01", "2023-01-02", "2023-01-04"]))
        
        cleaned = fetcher.clean(df)
        
        # 应该排序
        assert cleaned.index.is_monotonic_increasing
        # 全空行应该被删除（第 4 行 a=NaN, b=NaN）
        assert len(cleaned) == 3


# ============================================================
# Alignment 测试
# ============================================================

class TestAlignment:
    """日期对齐测试"""
    
    def test_align_to_trading_days(self):
        """测试对齐到交易日"""
        from data_infra.cleaners import align_to_trading_days
        
        # 月度数据
        monthly = pd.DataFrame({
            "value": [100, 200, 300]
        }, index=pd.to_datetime(["2023-01-31", "2023-02-28", "2023-03-31"]))
        
        # 日度交易日历
        trading_days = pd.bdate_range("2023-01-01", "2023-03-31")
        
        aligned = align_to_trading_days(monthly, trading_days, method="ffill")
        
        assert len(aligned) == len(trading_days)
        # 2 月的数据应该前向填充到 3 月的开始
        assert aligned.loc["2023-03-01", "value"] == 200
    
    def test_align_to_trading_days_nearest(self):
        """测试 nearest 模式对齐"""
        from data_infra.cleaners import align_to_trading_days
        
        # 稀疏数据
        sparse = pd.DataFrame({
            "value": [100, 200]
        }, index=pd.to_datetime(["2023-01-05", "2023-01-20"]))
        
        trading_days = pd.bdate_range("2023-01-01", "2023-01-31")
        
        # limit=1 表示最大容忍 1 天
        aligned = align_to_trading_days(sparse, trading_days, method="nearest", limit=1)
        
        # 1月2日距离1月5日超过1天，应该是 NaN
        assert pd.isna(aligned.loc["2023-01-02", "value"])
        # 1月6日距离1月5日只有1天，应该能匹配到
        assert aligned.loc["2023-01-06", "value"] == 100
    
    def test_resample_to_frequency(self):
        """测试频率重采样"""
        from data_infra.cleaners import resample_to_frequency
        
        # 日度数据
        daily = pd.DataFrame({
            "value": range(30)
        }, index=pd.bdate_range("2023-01-01", periods=30))
        
        weekly = resample_to_frequency(daily, "W", agg_method="last")
        
        assert len(weekly) < len(daily)
    
    def test_merge_multi_frequency(self):
        """测试多频率合并"""
        from data_infra.cleaners import merge_multi_frequency
        
        target_index = pd.bdate_range("2023-01-01", periods=10)
        
        df1 = pd.DataFrame({"a": [1, 2]}, index=pd.to_datetime(["2023-01-02", "2023-01-09"]))
        df2 = pd.DataFrame({"b": [10, 20, 30]}, index=pd.to_datetime(["2023-01-03", "2023-01-06", "2023-01-10"]))
        
        merged = merge_multi_frequency([df1, df2], target_index)
        
        assert "a" in merged.columns
        assert "b" in merged.columns
        assert len(merged) == 10
    
    def test_merge_multi_frequency_conflict_keep_first(self):
        """测试列冲突 keep_first 模式"""
        from data_infra.cleaners import merge_multi_frequency
        import logging
        
        target_index = pd.bdate_range("2023-01-01", periods=5)
        
        df1 = pd.DataFrame({"a": [1, 2]}, index=pd.to_datetime(["2023-01-02", "2023-01-04"]))
        df2 = pd.DataFrame({"a": [100, 200]}, index=pd.to_datetime(["2023-01-03", "2023-01-05"]))  # 同名列
        
        # 默认 keep_first，应该保留 df1 的值
        merged = merge_multi_frequency([df1, df2], target_index, on_conflict="keep_first")
        
        assert "a" in merged.columns
        # df1 的值应该被保留
        assert merged.loc["2023-01-04", "a"] == 2
    
    def test_merge_multi_frequency_conflict_keep_last(self):
        """测试列冲突 keep_last 模式"""
        from data_infra.cleaners import merge_multi_frequency
        
        target_index = pd.bdate_range("2023-01-01", periods=5)
        
        df1 = pd.DataFrame({"a": [1, 2]}, index=pd.to_datetime(["2023-01-02", "2023-01-04"]))
        df2 = pd.DataFrame({"a": [100, 200]}, index=pd.to_datetime(["2023-01-03", "2023-01-05"]))
        
        merged = merge_multi_frequency([df1, df2], target_index, on_conflict="keep_last")
        
        # df2 的值应该覆盖 df1
        assert merged.loc["2023-01-05", "a"] == 200
    
    def test_merge_multi_frequency_conflict_raise(self):
        """测试列冲突 raise 模式"""
        from data_infra.cleaners import merge_multi_frequency
        
        target_index = pd.bdate_range("2023-01-01", periods=5)
        
        df1 = pd.DataFrame({"a": [1]}, index=pd.to_datetime(["2023-01-02"]))
        df2 = pd.DataFrame({"a": [100]}, index=pd.to_datetime(["2023-01-03"]))
        
        with pytest.raises(ValueError, match="列名冲突"):
            merge_multi_frequency([df1, df2], target_index, on_conflict="raise")


# ============================================================
# Pipeline 测试
# ============================================================

class TestPipeline:
    """流水线测试"""
    
    def test_pipeline_config_defaults(self):
        """测试 PipelineConfig 默认值"""
        from data_infra import PipelineConfig
        
        config = PipelineConfig()
        
        assert config.start_date == "2007-01-01"
        assert config.save_format == "csv"
        assert config.validate is True
        assert config.max_missing_ratio == 0.3
        assert config.allow_nan is True
    
    def test_pipeline_config_validation_params(self):
        """测试 PipelineConfig 验证参数"""
        from data_infra import PipelineConfig
        
        config = PipelineConfig(
            max_missing_ratio=0.1,
            allow_nan=False,
            skip_validation_without_schema=False,
        )
        
        assert config.max_missing_ratio == 0.1
        assert config.allow_nan is False
        assert config.skip_validation_without_schema is False
    
    def test_pipeline_result_dataclass(self):
        """测试 PipelineResult 数据类"""
        from data_infra import PipelineResult
        from pathlib import Path
        
        result = PipelineResult(
            name="test",
            success=True,
            rows=100,
            output_path=Path("test.csv"),
        )
        
        assert result.name == "test"
        assert result.success
        assert result.rows == 100
    
    def test_pipeline_result_empty_data_error(self):
        """测试 PipelineResult 空数据错误消息"""
        from data_infra import PipelineResult
        
        result = PipelineResult(
            name="test",
            success=False,
            error="Empty data: fetch returned no rows",
        )
        
        assert not result.success
        assert "Empty data" in result.error


# ============================================================
# BaseFetcher.run 空数据测试
# ============================================================

class TestBaseFetcherRun:
    """BaseFetcher.run 方法测试"""
    
    def test_run_returns_none_for_empty_data(self):
        """测试空数据时返回 None"""
        from data_infra.fetchers import BaseFetcher, FetcherRegistry
        from pathlib import Path
        import tempfile
        
        # 创建一个返回空 DataFrame 的 mock fetcher
        class EmptyFetcher(BaseFetcher):
            name = "_test_empty"
            frequency = "daily"
            output_subdir = "test"
            
            def fetch(self, start_date, end_date):
                return pd.DataFrame()
        
        fetcher = EmptyFetcher()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            result = fetcher.run("2023-01-01", "2023-12-31", Path(tmpdir))
            assert result is None


# ============================================================
# DataValidator 高级测试
# ============================================================

class TestDataValidatorAdvanced:
    """DataValidator 高级测试"""
    
    def test_validate_dataframe_no_required_cols(self):
        """测试不检查必需列时的验证"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({
            "a": [1.0, 2.0, 3.0],
            "b": [4.0, 5.0, 6.0],
        })
        
        # 不指定 required_cols
        result = validate_dataframe(df, required_cols=None)
        
        assert result.passed
    
    def test_validate_dataframe_high_missing_with_allow_nan_false(self):
        """测试 allow_nan=False 时高缺失率失败"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({
            "a": [1.0, np.nan, np.nan, np.nan, 5.0],  # 60% 缺失
        })
        
        result = validate_dataframe(df, max_missing_ratio=0.5, allow_nan=False)
        
        # allow_nan=False 且超过阈值应该失败
        assert not result.passed
        assert any("缺失率" in e for e in result.errors)
    
    def test_validate_dataframe_high_missing_with_allow_nan_true(self):
        """测试 allow_nan=True 时高缺失率只是警告"""
        from data_infra.cleaners import validate_dataframe
        
        df = pd.DataFrame({
            "a": [1.0, np.nan, np.nan, np.nan, 5.0],  # 60% 缺失
        })
        
        result = validate_dataframe(df, max_missing_ratio=0.5, allow_nan=True)
        
        # allow_nan=True 应该通过，但有警告
        assert result.passed
        assert len(result.warnings) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
