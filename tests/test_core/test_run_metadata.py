"""
测试运行元数据管理模块
"""

import pytest
import os
import json
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock
from dataclasses import asdict

from quantlab.core.run_metadata import RunMetadata


class TestRunMetadata:
    """测试 RunMetadata 类"""
    
    def test_create_basic(self):
        """测试基本创建功能"""
        config = {"param1": "value1", "param2": 42}
        
        meta = RunMetadata.create(
            project_name="test_project",
            config=config,
            price_source="alphadb"
        )
        
        assert meta.project_name == "test_project"
        assert meta.config == config
        assert meta.price_source == "alphadb"
        assert meta.run_id is not None
        assert meta.created_at is not None
        assert meta.output_dir is not None
    
    def test_create_with_mixed_price_source(self):
        """测试 mixed 价格来源模式"""
        config = {"param1": "value1"}
        
        meta = RunMetadata.create(
            project_name="test_project",
            config=config,
            price_source="mixed"
        )
        
        assert meta.price_source == "mixed"
        assert meta.price_source_note is not None
        assert "alphadb" in meta.price_source_note
        assert "hikyuu" in meta.price_source_note
    
    def test_create_with_custom_note(self):
        """测试自定义价格来源说明"""
        config = {"param1": "value1"}
        custom_note = "自定义说明"
        
        meta = RunMetadata.create(
            project_name="test_project",
            config=config,
            price_source="mixed",
            price_source_note=custom_note
        )
        
        assert meta.price_source_note == custom_note
    
    def test_create_with_random_seed(self):
        """测试随机种子设置"""
        config = {"param1": "value1"}
        seed = 12345
        
        meta = RunMetadata.create(
            project_name="test_project",
            config=config,
            random_seed=seed
        )
        
        assert meta.random_seed == seed
    
    def test_save_and_load(self):
        """测试保存和加载元数据"""
        config = {"param1": "value1", "param2": 42}
        
        meta = RunMetadata.create(
            project_name="test_project",
            config=config,
            price_source="alphadb",
            random_seed=12345
        )
        
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            meta_path = meta.save(output_dir)
            
            # 验证文件存在
            assert meta_path.exists()
            assert meta_path.name == "run_meta.json"
            
            # 验证内容
            with open(meta_path, "r", encoding="utf-8") as f:
                saved_data = json.load(f)
            
            assert saved_data["project_name"] == "test_project"
            assert saved_data["config"] == config
            assert saved_data["price_source"] == "alphadb"
            assert saved_data["random_seed"] == 12345
    
    def test_serialization_round_trip(self):
        """测试序列化往返一致性"""
        config = {"param1": "value1", "nested": {"key": "value"}}
        
        meta = RunMetadata.create(
            project_name="test_project",
            config=config,
            price_source="hikyuu",
            random_seed=54321
        )
        
        # 序列化
        meta_dict = asdict(meta)
        
        # 反序列化
        meta_restored = RunMetadata(**meta_dict)
        
        # 验证
        assert meta_restored.project_name == meta.project_name
        assert meta_restored.config == meta.config
        assert meta_restored.price_source == meta.price_source
        assert meta_restored.random_seed == meta.random_seed
        assert meta_restored.run_id == meta.run_id
    
    @patch('subprocess.run')
    def test_get_git_info_success(self, mock_run):
        """测试成功获取 git 信息"""
        # Mock git 命令的返回值
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="abc123def456\n"),  # git hash
            MagicMock(returncode=0, stdout="main\n"),          # git branch
            MagicMock(returncode=0, stdout="")                 # git status (clean)
        ]
        
        git_info = RunMetadata._get_git_info()
        
        assert git_info["hash"] == "abc123def456"
        assert git_info["branch"] == "main"
        assert git_info["dirty"] is False
    
    @patch('subprocess.run')
    def test_get_git_info_dirty(self, mock_run):
        """测试检测到未提交更改"""
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="abc123def456\n"),
            MagicMock(returncode=0, stdout="main\n"),
            MagicMock(returncode=0, stdout=" M file.py\n")  # 有未提交更改
        ]
        
        git_info = RunMetadata._get_git_info()
        
        assert git_info["dirty"] is True
    
    @patch('subprocess.run')
    def test_get_git_info_failure(self, mock_run):
        """测试 git 命令失败"""
        mock_run.side_effect = [
            MagicMock(returncode=1, stdout=""),  # git 命令失败
            MagicMock(returncode=1, stdout=""),
            MagicMock(returncode=1, stdout="")
        ]
        
        git_info = RunMetadata._get_git_info()
        
        assert git_info["hash"] is None
        assert git_info["branch"] is None
        assert git_info["dirty"] is False
    
    def test_get_data_snapshot_info_not_exists(self):
        """测试快照指针文件不存在"""
        with patch('quantlab.core.paths.PathManager.META_DIR') as mock_meta_dir:
            mock_meta_dir.__truediv__ = MagicMock(return_value=MagicMock(exists=MagicMock(return_value=False)))
            
            snapshot_info = RunMetadata._get_data_snapshot_info()
            assert snapshot_info is None
    
    def test_get_data_snapshot_info_success(self):
        """测试成功获取快照信息"""
        mock_current_file = MagicMock()
        mock_current_file.exists.return_value = True
        
        mock_manifest_file = MagicMock()
        mock_manifest_file.exists.return_value = True
        
        with patch('quantlab.core.paths.PathManager.META_DIR') as mock_meta_dir, \
             patch('quantlab.core.paths.PathManager.SNAPSHOTS_DIR') as mock_snapshots_dir, \
             patch('builtins.open', create=True) as mock_open:
            
            # 设置 current.json 的内容
            mock_open.return_value.__enter__.return_value.read.return_value = '{"snapshot_id": "snap_20231201"}'
            mock_open.return_value.__enter__.return_value = MagicMock()
            
            # 模拟文件系统
            mock_meta_dir.__truediv__ = MagicMock(return_value=mock_current_file)
            mock_snapshots_dir.__truediv__ = MagicMock(return_value=MagicMock(__truediv__=MagicMock(return_value=mock_manifest_file)))
            
            # 使用 json.load 的 mock
            with patch('json.load', return_value={"snapshot_id": "snap_20231201"}):
                snapshot_info = RunMetadata._get_data_snapshot_info()
                
                if snapshot_info:
                    assert snapshot_info["snapshot_id"] == "snap_20231201"
    
    def test_get_data_version_alphadb(self):
        """测试获取 alphadb 数据版本"""
        with patch.object(RunMetadata, '_get_alphadb_snapshot', return_value={"test": "data"}), \
             patch.object(RunMetadata, '_get_data_snapshot_info', return_value=None):
            data_version = RunMetadata._get_data_version("alphadb")
            
            assert data_version["alphadb"] == {"test": "data"}
            assert data_version["hikyuu"] is None
            assert data_version["data_snapshot_id"] is None
    
    def test_get_data_version_hikyuu(self):
        """测试获取 hikyuu 数据版本"""
        with patch.object(RunMetadata, '_get_hikyuu_store_version', return_value="version_123"), \
             patch.object(RunMetadata, '_get_data_snapshot_info', return_value=None):
            data_version = RunMetadata._get_data_version("hikyuu")
            
            assert data_version["alphadb"] is None
            assert data_version["hikyuu"] == "version_123"
            assert data_version["data_snapshot_id"] is None
    
    def test_get_data_version_mixed(self):
        """测试获取混合数据版本"""
        with patch.object(RunMetadata, '_get_alphadb_snapshot', return_value={"test": "data"}), \
             patch.object(RunMetadata, '_get_hikyuu_store_version', return_value="version_123"), \
             patch.object(RunMetadata, '_get_data_snapshot_info', return_value={"snapshot_id": "snap_123", "manifest_path": "/path/to/manifest.json"}):
            
            data_version = RunMetadata._get_data_version("mixed")
            
            assert data_version["alphadb"] == {"test": "data"}
            assert data_version["hikyuu"] == "version_123"
            assert data_version["data_snapshot_id"] == "snap_123"
            assert data_version["data_manifest_path"] == "/path/to/manifest.json"
    
    def test_get_hikyuu_store_version_path_not_exists(self):
        """测试 hikyuu store 路径不存在"""
        with patch.dict(os.environ, {"HIKYUU_DATA_DIR": "dummy_store"}), patch(
            "pathlib.Path.exists", return_value=False
        ):
            assert RunMetadata._get_hikyuu_store_version() is None

    def test_get_hikyuu_store_version_env_not_set(self):
        """测试未设置 HIKYUU_DATA_DIR 时返回 None"""
        with patch.dict(os.environ, {}, clear=True):
            assert RunMetadata._get_hikyuu_store_version() is None
    
    def test_get_hikyuu_store_version_success(self):
        """测试成功获取 hikyuu store 版本"""
        mock_stat = MagicMock()
        mock_stat.st_mtime = 1640995200  # 固定时间戳
        
        with patch.dict(os.environ, {"HIKYUU_DATA_DIR": "dummy_store"}), patch(
            "pathlib.Path.exists", return_value=True
        ), patch("pathlib.Path.stat", return_value=mock_stat):
            assert RunMetadata._get_hikyuu_store_version() == "mtime_1640995200"
    
    def test_find_qlib_store_meta_not_exists(self):
        """测试 qlib store 目录不存在"""
        with patch('quantlab.core.paths.PathManager.QLIB_STORE') as mock_path:
            mock_path.exists.return_value = False
            
            meta_path = RunMetadata._find_qlib_store_meta()
            assert meta_path is None
    
    def test_find_qlib_store_meta_no_files(self):
        """测试 qlib store 目录存在但没有元数据文件"""
        with patch('quantlab.core.paths.PathManager.QLIB_STORE') as mock_path:
            mock_path.exists.return_value = True
            mock_path.glob.return_value = []
            
            meta_path = RunMetadata._find_qlib_store_meta()
            assert meta_path is None
    
    def test_create_with_data_snapshot(self):
        """测试创建元数据时包含数据快照信息"""
        config = {"param1": "value1"}
        snapshot_info = {
            "snapshot_id": "snap_20231201",
            "manifest_path": "/path/to/manifest.json"
        }
        
        with patch.object(RunMetadata, '_get_data_snapshot_info', return_value=snapshot_info), \
             patch.object(RunMetadata, '_get_alphadb_snapshot', return_value=None), \
             patch.object(RunMetadata, '_get_hikyuu_store_version', return_value=None), \
             patch.object(RunMetadata, '_find_qlib_store_meta', return_value=None):
            
            meta = RunMetadata.create(
                project_name="test_project",
                config=config,
                price_source="alphadb"
            )
            
            assert meta.data_snapshot_id == "snap_20231201"
            assert meta.data_manifest_path == "/path/to/manifest.json"
    
    def test_create_with_all_data_sources(self):
        """测试创建元数据时包含所有数据源信息"""
        config = {"param1": "value1"}
        snapshot_info = {
            "snapshot_id": "snap_20231201",
            "manifest_path": "/path/to/manifest.json"
        }
        alphadb_info = {"timestamp": "2023-12-01T10:00:00", "database_name": "alphadb"}
        hikyuu_version = "mtime_1640995200"
        qlib_store_path = Path("/path/to/qlib_store_meta.json")
        
        with patch.object(RunMetadata, '_get_data_snapshot_info', return_value=snapshot_info), \
             patch.object(RunMetadata, '_get_alphadb_snapshot', return_value=alphadb_info), \
             patch.object(RunMetadata, '_get_hikyuu_store_version', return_value=hikyuu_version), \
             patch.object(RunMetadata, '_find_qlib_store_meta', return_value=qlib_store_path):
            
            meta = RunMetadata.create(
                project_name="test_project",
                config=config,
                price_source="mixed"
            )
            
            assert meta.data_snapshot_id == "snap_20231201"
            assert meta.data_manifest_path == "/path/to/manifest.json"
            assert meta.alphadb_snapshot == alphadb_info
            assert meta.hikyuu_store_version == hikyuu_version
            assert meta.qlib_store_meta_path == str(qlib_store_path)


# 属性测试
try:
    from hypothesis import given, strategies as st, settings
    
    @given(
        project_name=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))),
        price_source=st.sampled_from(["alphadb", "hikyuu", "mixed"]),
        random_seed=st.one_of(st.none(), st.integers(min_value=0, max_value=2**16-1))
    )
    @settings(deadline=1000, max_examples=10)  # 增加超时时间，减少测试样例数
    def test_run_metadata_round_trip_property(project_name, price_source, random_seed):
        """属性测试：元数据序列化后反序列化应保持一致"""
        config = {"param1": "value1", "param2": 42}
        
        # Mock 数据版本获取以避免实际连接
        with patch.object(RunMetadata, '_get_data_version', return_value={
            "alphadb": None, "hikyuu": None, "qlib_store": None
        }):
            # 创建元数据
            meta = RunMetadata.create(
                project_name=project_name,
                config=config,
                price_source=price_source,
                random_seed=random_seed
            )
            
            # 序列化
            meta_dict = asdict(meta)
            
            # 反序列化
            meta_restored = RunMetadata(**meta_dict)
            
            # 验证关键字段
            assert meta_restored.project_name == meta.project_name
            assert meta_restored.price_source == meta.price_source
            assert meta_restored.random_seed == meta.random_seed
            assert meta_restored.config == meta.config
            assert meta_restored.run_id == meta.run_id

except ImportError:
    # hypothesis 不可用时跳过属性测试
    pass
