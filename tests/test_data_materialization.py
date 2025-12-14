"""
数据物化和快照管理的测试

测试 DataMaterializer、SnapshotManager 和 CatalogManager 的核心功能。
"""

import json
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from data_infra.materialization import (
    DataMaterializer,
    SnapshotManager,
    CatalogManager,
    ManifestMetadata,
)


class TestDataMaterializer:
    """测试 DataMaterializer 类"""
    
    def test_materialize_creates_directories(self):
        """测试物化器创建必要的目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            materializer = DataMaterializer(data_dir)
            
            # Check directories exist
            assert (data_dir / "_meta").exists()
            assert (data_dir / "feature_store").exists()
    
    def test_materialize_with_csv_files(self):
        """测试物化 CSV 文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建源目录和测试数据
            source_dir = Path(tmpdir) / "source"
            source_dir.mkdir()
            
            # 创建测试 CSV 文件
            df = pd.DataFrame({
                "date": pd.date_range("2024-01-01", periods=10),
                "value": range(10),
            })
            df.set_index("date", inplace=True)
            csv_path = source_dir / "test_data.csv"
            df.to_csv(csv_path)
            
            # 执行物化
            data_dir = Path(tmpdir) / "data"
            materializer = DataMaterializer(data_dir)
            manifest = materializer.materialize(source_dir, frequency="daily")
            
            # 验证结果
            assert manifest.snapshot_id is not None
            assert "test_data" in manifest.datasets
            assert (data_dir / "feature_store" / "daily" / "test_data.csv").exists()
            
            # 检查 manifest.json 是否被创建
            manifest_path = data_dir / "_meta" / "manifest.json"
            assert manifest_path.exists()
            
            with open(manifest_path) as f:
                manifest_data = json.load(f)
            assert manifest_data["snapshot_id"] == manifest.snapshot_id
    
    def test_compute_file_hash(self):
        """测试文件哈希计算"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            materializer = DataMaterializer(data_dir)
            
            # Create test file
            test_file = Path(tmpdir) / "test.txt"
            test_file.write_text("test content")
            
            # Compute hash
            hash1 = materializer._compute_file_hash(test_file)
            hash2 = materializer._compute_file_hash(test_file)
            
            # Same file should have same hash
            assert hash1 == hash2
            assert len(hash1) == 64  # SHA256 hex length


class TestSnapshotManager:
    """测试 SnapshotManager 类"""
    
    def test_create_snapshot(self):
        """测试创建快照"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            data_dir.mkdir()
            
            # 创建 feature_store 目录结构
            (data_dir / "feature_store" / "daily").mkdir(parents=True)
            
            # 创建测试数据
            df = pd.DataFrame({"value": [1, 2, 3]})
            df.to_csv(data_dir / "feature_store" / "daily" / "test.csv")
            
            # 创建 manifest 文件
            manifest_data = {
                "snapshot_id": "test_snapshot",
                "created_at": "2024-01-01T00:00:00",
                "datasets": {},
            }
            (data_dir / "_meta").mkdir(parents=True)
            with open(data_dir / "_meta" / "manifest.json", "w") as f:
                json.dump(manifest_data, f)
            
            # 创建快照
            manager = SnapshotManager(data_dir)
            snapshot_path = manager.create_snapshot("test_snapshot")
            
            # 验证快照结构
            assert snapshot_path.exists()
            assert (snapshot_path / "manifest.json").exists()
            assert (snapshot_path / "snapshot_meta.json").exists()
            assert (snapshot_path / "feature_store" / "daily" / "test.csv").exists()
    
    def test_list_snapshots(self):
        """测试列出所有快照"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            manager = SnapshotManager(data_dir)
            
            # 创建测试快照
            (data_dir / "snapshots" / "snap1").mkdir(parents=True)
            (data_dir / "snapshots" / "snap2").mkdir(parents=True)
            
            # 列出快照
            snapshots = manager.list_snapshots()
            assert "snap1" in snapshots
            assert "snap2" in snapshots
    
    def test_get_snapshot_path(self):
        """测试获取快照路径"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            manager = SnapshotManager(data_dir)
            
            path = manager.get_snapshot_path("test_snap")
            assert path == data_dir / "snapshots" / "test_snap"


class TestCatalogManager:
    """测试 CatalogManager 类"""
    
    def test_generate_catalog(self):
        """测试生成数据集目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            
            # 创建 feature_store 目录结构
            (data_dir / "feature_store" / "daily").mkdir(parents=True)
            
            # 创建测试数据
            df = pd.DataFrame({
                "date": pd.date_range("2024-01-01", periods=5),
                "value": range(5),
            })
            df.set_index("date", inplace=True)
            df.to_csv(data_dir / "feature_store" / "daily" / "test_feature.csv")
            
            # 生成目录
            manager = CatalogManager(data_dir)
            catalog = manager.generate_catalog()
            
            # 验证结果
            assert "test_feature" in catalog
            assert catalog["test_feature"]["frequency"] == "daily"
            assert catalog["test_feature"]["format"] == "csv"
    
    def test_save_and_load_catalog(self):
        """测试保存和加载目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            manager = CatalogManager(data_dir)
            
            # 创建测试目录
            catalog = {
                "feature1": {
                    "path": "feature_store/daily/feature1.csv",
                    "format": "csv",
                    "frequency": "daily",
                },
                "feature2": {
                    "path": "feature_store/weekly/feature2.csv",
                    "format": "csv",
                    "frequency": "weekly",
                },
            }
            
            # 保存目录
            manager.save_catalog(catalog)
            
            # 加载目录
            loaded = manager.load_catalog()
            
            # 验证结果
            assert loaded == catalog


class TestManifestMetadata:
    """测试 ManifestMetadata 类"""
    
    def test_to_dict(self):
        """测试将 manifest 转换为字典"""
        manifest = ManifestMetadata(
            snapshot_id="test_snap",
            created_at="2024-01-01T00:00:00",
            alphadb_version="v1.0",
        )
        
        manifest_dict = manifest.to_dict()
        
        assert manifest_dict["snapshot_id"] == "test_snap"
        assert manifest_dict["created_at"] == "2024-01-01T00:00:00"
        assert manifest_dict["alphadb_version"] == "v1.0"
        assert isinstance(manifest_dict["datasets"], dict)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
