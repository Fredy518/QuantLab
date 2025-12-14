"""
数据物化与快照管理

负责将 data_infra 产出的数据产品物化到 data/ 目录，
生成元数据（catalog、manifest、snapshot）以支持多项目复现。

主要类：
- DataMaterializer: 数据物化器，负责将源数据物化到 data/ 目录
- SnapshotManager: 快照管理器，支持创建和读取不可变快照
- CatalogManager: 目录管理器，生成和维护 catalog.yaml
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

import pandas as pd
import yaml

logger = logging.getLogger(__name__)


@dataclass
class DatasetMetadata:
    """数据集元数据
    
    记录单个数据集的完整信息，包括路径、格式、schema、行数、哈希等。
    """
    
    name: str                          # 数据集名称
    path: str                          # 相对于 data/ 的路径
    format: str                        # 格式：csv, parquet
    schema: Dict[str, str]             # 列名 -> 数据类型映射
    rows: int                          # 行数
    columns: int                       # 列数
    created_at: str                    # 创建时间（ISO 格式）
    frequency: str                     # 频率：daily, weekly, monthly
    date_range: Dict[str, str]         # 日期范围 {"start": "2007-01-01", "end": "2024-01-01"}
    hash: str                          # 文件 SHA256 哈希（用于版本追踪）


@dataclass
class ManifestMetadata:
    """manifest.json 元数据
    
    记录数据物化的完整信息，包括快照 ID、创建时间、alphadb 版本、
    所有数据集的元数据和整体数据哈希。
    """
    
    snapshot_id: str                   # 快照 ID（时间戳格式：YYYYMMDD_HHMMSS）
    created_at: str                    # 创建时间（ISO 格式）
    alphadb_version: Optional[str]     # alphadb 版本/快照信息
    datasets: Dict[str, DatasetMetadata] = field(default_factory=dict)  # 数据集元数据字典
    data_hash: str = ""                # 整体数据哈希（所有数据集哈希的组合）
    
    def to_dict(self) -> Dict[str, Any]:
        """将元数据转换为字典格式，用于 JSON 序列化"""
        return {
            "snapshot_id": self.snapshot_id,
            "created_at": self.created_at,
            "alphadb_version": self.alphadb_version,
            "datasets": {
                name: asdict(meta) for name, meta in self.datasets.items()
            },
            "data_hash": self.data_hash,
        }


class DataMaterializer:
    """数据物化器
    
    负责将 data_infra 产出的数据产品物化到 data/ 目录，
    生成元数据（manifest、catalog）以支持版本追踪和多项目复现。
    """
    
    def __init__(self, data_dir: Path = Path("data")):
        """初始化数据物化器
        
        参数
        ----
        data_dir : Path
            data/ 目录路径，默认为 "data"
        """
        self.data_dir = Path(data_dir)
        self.meta_dir = self.data_dir / "_meta"
        self.feature_store_dir = self.data_dir / "feature_store"
        
        # 确保必要的目录存在
        self.meta_dir.mkdir(parents=True, exist_ok=True)
        self.feature_store_dir.mkdir(parents=True, exist_ok=True)
    
    def materialize(
        self,
        source_dir: Path,
        frequency: str = "daily",
        alphadb_version: Optional[str] = None,
    ) -> ManifestMetadata:
        """物化数据产品到 data/ 目录
        
        将源目录中的所有 CSV/Parquet 文件复制到 data/feature_store/<frequency>/，
        并生成完整的元数据（manifest.json、current.json）。
        
        参数
        ----
        source_dir : Path
            源数据目录（通常是 data_infra 的输出目录）
        frequency : str
            数据频率：daily（日度）、weekly（周度）、monthly（月度），默认为 daily
        alphadb_version : str, optional
            alphadb 版本信息，用于版本追踪
        
        返回
        ----
        ManifestMetadata
            生成的 manifest 元数据对象
        """
        logger.info(f"Materializing data from {source_dir} to {self.data_dir}")
        
        # 生成快照 ID
        snapshot_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 创建 manifest
        manifest = ManifestMetadata(
            snapshot_id=snapshot_id,
            created_at=datetime.now().isoformat(),
            alphadb_version=alphadb_version,
        )
        
        # 目标目录
        target_freq_dir = self.feature_store_dir / frequency
        target_freq_dir.mkdir(parents=True, exist_ok=True)
        
        # 遍历源目录中的所有 CSV/Parquet 文件
        for source_file in source_dir.glob("*"):
            if source_file.is_file() and source_file.suffix in [".csv", ".parquet"]:
                try:
                    # 读取源文件（parse_dates 确保日期列正确解析）
                    if source_file.suffix == ".csv":
                        df = pd.read_csv(source_file, index_col=0, parse_dates=True)
                    else:
                        df = pd.read_parquet(source_file)
                    
                    # 复制到目标目录
                    target_file = target_freq_dir / source_file.name
                    if source_file.suffix == ".csv":
                        df.to_csv(target_file, encoding="utf-8")
                    else:
                        df.to_parquet(target_file)
                    
                    # 生成数据集元数据
                    dataset_meta = self._create_dataset_metadata(
                        name=source_file.stem,
                        path=str(target_file.relative_to(self.data_dir)),
                        df=df,
                        frequency=frequency,
                        file_format=source_file.suffix[1:],  # 去掉 .
                    )
                    
                    manifest.datasets[source_file.stem] = dataset_meta
                    logger.info(f"  Materialized {source_file.stem}: {len(df)} rows")
                    
                except Exception as e:
                    logger.error(f"Failed to materialize {source_file.name}: {e}")
                    raise
        
        # 计算整体数据哈希
        manifest.data_hash = self._compute_manifest_hash(manifest)
        
        # 保存 manifest.json
        manifest_path = self.meta_dir / "manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest.to_dict(), f, indent=2, ensure_ascii=False)
        
        logger.info(f"Manifest saved to {manifest_path}")
        
        # 更新 current.json（默认快照指针）
        self._update_current_pointer(snapshot_id)
        
        return manifest
    
    def _create_dataset_metadata(
        self,
        name: str,
        path: str,
        df: pd.DataFrame,
        frequency: str,
        file_format: str,
    ) -> DatasetMetadata:
        """创建数据集元数据"""
        
        # 推断日期范围
        date_range = {}
        if isinstance(df.index, pd.DatetimeIndex):
            date_range = {
                "start": df.index.min().strftime("%Y-%m-%d"),
                "end": df.index.max().strftime("%Y-%m-%d"),
            }
        
        # 计算文件哈希
        file_path = self.data_dir / path
        file_hash = self._compute_file_hash(file_path)
        
        return DatasetMetadata(
            name=name,
            path=path,
            format=file_format,
            schema={col: str(dtype) for col, dtype in df.dtypes.items()},
            rows=len(df),
            columns=len(df.columns),
            created_at=datetime.now().isoformat(),
            frequency=frequency,
            date_range=date_range,
            hash=file_hash,
        )
    
    def _compute_file_hash(self, file_path: Path, chunk_size: int = 8192) -> str:
        """计算文件哈希"""
        hasher = hashlib.sha256()
        
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                hasher.update(chunk)
        
        return hasher.hexdigest()
    
    def _compute_manifest_hash(self, manifest: ManifestMetadata) -> str:
        """计算 manifest 哈希（基于所有数据集哈希）"""
        hashes = [meta.hash for meta in manifest.datasets.values()]
        combined = "".join(sorted(hashes))
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def _update_current_pointer(self, snapshot_id: str) -> None:
        """更新 current.json（默认快照指针）"""
        current_path = self.meta_dir / "current.json"
        
        current_data = {
            "snapshot_id": snapshot_id,
            "updated_at": datetime.now().isoformat(),
        }
        
        with open(current_path, "w", encoding="utf-8") as f:
            json.dump(current_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Updated current snapshot pointer to {snapshot_id}")


class SnapshotManager:
    """快照管理器
    
    支持创建和读取不可变快照，用于多项目数据共享和复现。
    采用轻快照设计：manifest.json + 指针 + 特征数据副本。
    
    快照一旦创建即为不可变，防止意外修改。
    """
    
    def __init__(self, data_dir: Path = Path("data")):
        """初始化快照管理器
        
        参数
        ----
        data_dir : Path
            data/ 目录路径，默认为 "data"
        """
        self.data_dir = Path(data_dir)
        self.snapshots_dir = self.data_dir / "snapshots"
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
    
    def create_snapshot(
        self,
        snapshot_id: str,
        frequencies: List[str] = None,
    ) -> Path:
        """创建不可变快照
        
        在 data/snapshots/<snapshot_id>/ 下创建快照，包含：
        - manifest.json：数据版本和哈希
        - snapshot_meta.json：快照元数据
        - feature_store/：特征数据副本
        
        快照一旦创建即为不可变，若目录已存在则报错（防止意外覆盖）。
        
        参数
        ----
        snapshot_id : str
            快照 ID（通常为时间戳格式）
        frequencies : list of str, optional
            要包含的频率列表，默认为 ["daily", "weekly", "monthly"]
        
        返回
        ----
        Path
            快照目录路径
            
        异常
        ----
        FileExistsError
            如果快照目录已存在（不可变快照语义）
        """
        if frequencies is None:
            frequencies = ["daily", "weekly", "monthly"]
        
        snapshot_dir = self.snapshots_dir / snapshot_id
        
        # 快照不可变：目录已存在则报错，防止意外覆盖
        if snapshot_dir.exists():
            raise FileExistsError(
                f"快照已存在，不可覆盖（不可变快照语义）: {snapshot_dir}"
            )
        
        snapshot_dir.mkdir(parents=True, exist_ok=False)
        
        logger.info(f"Creating snapshot {snapshot_id} at {snapshot_dir}")
        
        # 复制 manifest.json
        manifest_src = self.data_dir / "_meta" / "manifest.json"
        if manifest_src.exists():
            manifest_dst = snapshot_dir / "manifest.json"
            with open(manifest_src, encoding="utf-8") as f:
                manifest_data = json.load(f)
            with open(manifest_dst, "w", encoding="utf-8") as f:
                json.dump(manifest_data, f, indent=2, ensure_ascii=False)
            logger.info(f"  Copied manifest.json")
        
        # 创建 feature_store 目录结构
        for freq in frequencies:
            freq_src = self.data_dir / "feature_store" / freq
            freq_dst = snapshot_dir / "feature_store" / freq
            
            if freq_src.exists():
                freq_dst.mkdir(parents=True, exist_ok=True)
                
                # 复制频率目录下的所有文件
                for file in freq_src.glob("*"):
                    if file.is_file():
                        import shutil
                        shutil.copy2(file, freq_dst / file.name)
                
                logger.info(f"  Copied feature_store/{freq}")
        
        # 创建快照元数据
        snapshot_meta = {
            "snapshot_id": snapshot_id,
            "created_at": datetime.now().isoformat(),
            "frequencies": frequencies,
        }
        
        meta_path = snapshot_dir / "snapshot_meta.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(snapshot_meta, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Snapshot {snapshot_id} created successfully")
        
        return snapshot_dir
    
    def get_snapshot_path(self, snapshot_id: str) -> Path:
        """获取快照目录路径"""
        return self.snapshots_dir / snapshot_id
    
    def list_snapshots(self) -> List[str]:
        """列出所有快照"""
        if not self.snapshots_dir.exists():
            return []
        
        return [d.name for d in self.snapshots_dir.iterdir() if d.is_dir()]
    
    def load_snapshot_manifest(self, snapshot_id: str) -> Optional[Dict]:
        """加载快照的 manifest.json"""
        manifest_path = self.snapshots_dir / snapshot_id / "manifest.json"
        
        if not manifest_path.exists():
            logger.warning(f"Manifest not found for snapshot {snapshot_id}")
            return None
        
        with open(manifest_path) as f:
            return json.load(f)


class CatalogManager:
    """目录管理器
    
    生成和维护 catalog.yaml，提供数据集发现和元数据查询功能。
    """
    
    def __init__(self, data_dir: Path = Path("data")):
        """初始化目录管理器
        
        参数
        ----
        data_dir : Path
            data/ 目录路径，默认为 "data"
        """
        self.data_dir = Path(data_dir)
        self.meta_dir = self.data_dir / "_meta"
        self.meta_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_catalog(self) -> Dict[str, Any]:
        """生成数据集目录
        
        扫描 feature_store 目录，为每个数据集生成元数据条目，
        包括路径、格式、频率和 schema 信息。
        
        返回
        ----
        dict
            目录数据，格式为 {数据集名: {路径, 格式, 频率, schema}}
        """
        catalog = {}
        
        # 扫描 feature_store 目录
        feature_store_dir = self.data_dir / "feature_store"
        if feature_store_dir.exists():
            for freq_dir in feature_store_dir.iterdir():
                if freq_dir.is_dir():
                    freq = freq_dir.name
                    
                    for file in freq_dir.glob("*"):
                        if file.is_file() and file.suffix in [".csv", ".parquet"]:
                            dataset_name = file.stem
                            
                            # 读取文件获取 schema
                            try:
                                if file.suffix == ".csv":
                                    df = pd.read_csv(file, nrows=0)
                                else:
                                    df = pd.read_parquet(file)
                                
                                catalog[dataset_name] = {
                                    "path": str(file.relative_to(self.data_dir)),
                                    "format": file.suffix[1:],
                                    "frequency": freq,
                                    "schema": {col: str(dtype) for col, dtype in df.dtypes.items()},
                                }
                            except Exception as e:
                                logger.warning(f"Failed to read {file}: {e}")
        
        return catalog
    
    def save_catalog(self, catalog: Dict[str, Any]) -> Path:
        """保存 catalog.yaml"""
        catalog_path = self.meta_dir / "catalog.yaml"
        
        with open(catalog_path, "w", encoding="utf-8") as f:
            yaml.dump(catalog, f, default_flow_style=False, allow_unicode=True)
        
        logger.info(f"Catalog saved to {catalog_path}")
        
        return catalog_path
    
    def load_catalog(self) -> Dict[str, Any]:
        """加载 catalog.yaml"""
        catalog_path = self.meta_dir / "catalog.yaml"
        
        if not catalog_path.exists():
            logger.warning(f"Catalog not found at {catalog_path}")
            return {}
        
        with open(catalog_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
