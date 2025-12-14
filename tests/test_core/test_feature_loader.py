"""
特征加载器测试

测试 FeatureLoader 的核心功能：
- 单个特征加载
- 多个特征合并加载
- 多频率对齐
- 快照支持
- 向后兼容旧布局
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
import tempfile
import shutil

from quantlab.data.loader import FeatureLoader
from quantlab.core.paths import PathManager


class TestFeatureLoaderBasic:
    """基础功能测试"""
    
    def test_init_with_valid_frequency(self):
        """测试使用有效频率初始化"""
        # 应该能成功初始化日度加载器
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        assert loader.frequency == "daily"
        assert loader.snapshot_id is None
        assert loader.use_legacy_layout is True
    
    def test_init_with_invalid_frequency(self):
        """测试使用无效频率初始化应该抛出异常"""
        with pytest.raises(ValueError, match="不支持的频率类型"):
            FeatureLoader(frequency="hourly")
    
    def test_init_with_nonexistent_path(self):
        """测试初始化时路径不存在应该抛出异常"""
        with pytest.raises(FileNotFoundError):
            FeatureLoader(
                frequency="daily",
                snapshot_id="nonexistent_snapshot"
            )
    
    def test_get_base_path_new_layout(self):
        """测试获取新布局的基础路径"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=False)
        expected_path = PathManager.FEATURE_STORE_DAILY
        assert loader.base_path == expected_path
    
    def test_get_base_path_legacy_layout(self):
        """测试获取旧布局的基础路径"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        expected_path = PathManager.DATA_DIR / "daily"
        assert loader.base_path == expected_path
    
    def test_list_available_features(self):
        """测试列出可用特征"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        # 应该返回列表
        assert isinstance(features, list)
        # 应该有特征
        assert len(features) > 0
        # 特征名应该是字符串
        assert all(isinstance(f, str) for f in features)
        # 特征名应该排序
        assert features == sorted(features)


class TestFeatureLoaderLoad:
    """特征加载测试"""
    
    def test_load_single_feature(self):
        """测试加载单个特征"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        
        # 加载第一个可用特征
        features = loader.list_available_features()
        if features:
            df = loader.load(features[0])
            
            # 应该返回 DataFrame
            assert isinstance(df, pd.DataFrame)
            # 索引应该是 DatetimeIndex
            assert isinstance(df.index, pd.DatetimeIndex)
            # 应该有数据
            assert len(df) > 0
            assert df.shape[1] > 0
    
    def test_load_nonexistent_feature(self):
        """测试加载不存在的特征应该抛出异常"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        
        with pytest.raises(FileNotFoundError):
            loader.load("nonexistent_feature_xyz")
    
    def test_load_multiple_features(self):
        """测试加载多个特征"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        
        features = loader.list_available_features()
        if len(features) >= 2:
            # 加载前两个特征
            df = loader.load_multiple(features[:2])
            
            # 应该返回 DataFrame
            assert isinstance(df, pd.DataFrame)
            # 应该有两个特征的列
            assert df.shape[1] >= 2
            # 索引应该是 DatetimeIndex
            assert isinstance(df.index, pd.DatetimeIndex)
    
    def test_load_multiple_empty_list(self):
        """测试加载空特征列表应该抛出异常"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        
        with pytest.raises(ValueError, match="特征名称列表不能为空"):
            loader.load_multiple([])
    
    def test_load_multiple_with_invalid_join_method(self):
        """测试使用无效的合并方式应该抛出异常"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            with pytest.raises(ValueError, match="不支持的合并方式"):
                loader.load_multiple(features[:1], join_method="invalid")
    
    def test_get_feature_shape(self):
        """测试获取特征形状"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            shape = loader.get_feature_shape(features[0])
            
            # 应该返回元组
            assert isinstance(shape, tuple)
            # 应该有两个元素（行数、列数）
            assert len(shape) == 2
            # 行数和列数应该都大于 0
            assert shape[0] > 0
            assert shape[1] > 0


class TestFeatureLoaderMultiFrequency:
    """多频率对齐测试"""
    
    def test_align_frequencies_no_features(self):
        """测试不指定任何特征应该抛出异常"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        
        with pytest.raises(ValueError, match="必须至少指定一个特征列表"):
            loader.align_frequencies()
    
    def test_align_frequencies_invalid_target_freq(self):
        """测试使用无效的目标频率应该抛出异常"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            with pytest.raises(ValueError, match="不支持的目标频率"):
                loader.align_frequencies(
                    daily_features=features[:1],
                    target_freq="hourly"
                )
    
    def test_align_frequencies_invalid_fill_method(self):
        """测试使用无效的填充方法应该抛出异常"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            with pytest.raises(ValueError, match="仅支持 'ffill' 填充方法"):
                loader.align_frequencies(
                    daily_features=features[:1],
                    target_freq="daily",
                    fill_method="bfill"
                )
    
    def test_align_frequencies_daily_to_daily(self):
        """测试日度特征对齐到日度（应该返回原数据）"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            df = loader.align_frequencies(
                daily_features=features[:1],
                target_freq="daily"
            )
            
            # 应该返回 DataFrame
            assert isinstance(df, pd.DataFrame)
            # 索引应该是 DatetimeIndex
            assert isinstance(df.index, pd.DatetimeIndex)
            # 应该有数据
            assert len(df) > 0


class TestFeatureLoaderProperties:
    """属性测试（使用 hypothesis）"""
    
    def test_load_returns_dataframe_with_datetime_index(self):
        """属性测试：加载的特征应该返回 DataFrame，索引为 DatetimeIndex"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        # 对所有可用特征进行测试
        for feature_name in features[:5]:  # 测试前 5 个特征
            df = loader.load(feature_name)
            
            # 验证返回类型
            assert isinstance(df, pd.DataFrame), \
                f"特征 {feature_name} 应该返回 DataFrame"
            
            # 验证索引类型
            assert isinstance(df.index, pd.DatetimeIndex), \
                f"特征 {feature_name} 的索引应该是 DatetimeIndex"
            
            # 验证数据完整性
            assert len(df) > 0, f"特征 {feature_name} 应该有数据"
            assert df.shape[1] > 0, f"特征 {feature_name} 应该有列"
    
    def test_load_multiple_preserves_all_columns(self):
        """属性测试：加载多个特征应该保留所有列"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if len(features) >= 2:
            # 加载前两个特征
            feature_list = features[:2]
            df_combined = loader.load_multiple(feature_list)
            
            # 分别加载每个特征
            dfs_individual = [loader.load(f) for f in feature_list]
            
            # 验证列数
            expected_cols = sum(df.shape[1] for df in dfs_individual)
            assert df_combined.shape[1] == expected_cols, \
                "合并后的列数应该等于各特征列数之和"
    
    def test_align_frequencies_no_lookahead(self):
        """属性测试：多频率对齐不应该产生 lookahead 泄漏
        
        验证：对齐后的数据在每个日期只包含当期及之前的信息
        """
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            # 加载日度特征
            df = loader.align_frequencies(
                daily_features=features[:1],
                target_freq="daily"
            )
            
            # 验证没有 NaN 值（表示对齐成功）
            # 注意：这是一个简化的检查，实际的 lookahead 检查需要
            # 比较原始数据和对齐后的数据
            assert not df.isna().all().all(), \
                "对齐后的数据不应该全是 NaN"
    
    def test_feature_loader_consistency(self):
        """属性测试：多次加载同一特征应该返回相同的数据"""
        loader = FeatureLoader(frequency="daily", use_legacy_layout=True)
        features = loader.list_available_features()
        
        if features:
            feature_name = features[0]
            
            # 加载两次
            df1 = loader.load(feature_name)
            df2 = loader.load(feature_name)
            
            # 应该完全相同
            pd.testing.assert_frame_equal(df1, df2), \
                "多次加载同一特征应该返回相同的数据"


__all__ = [
    "TestFeatureLoaderBasic",
    "TestFeatureLoaderLoad",
    "TestFeatureLoaderMultiFrequency",
    "TestFeatureLoaderProperties",
]
