"""
运行元数据管理模块

提供实验运行的完整元数据记录，确保实验可复现。
包含代码版本、数据版本、配置快照、随机种子等信息。
"""

from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
import json
import subprocess
import os
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


@dataclass
class RunMetadata:
    """运行元数据 - 确保实验可复现
    
    包含运行实验所需的所有元数据信息：
    - 基本信息：run_id, 项目名称, 创建时间
    - 代码版本：git hash, branch, dirty 状态
    - 数据版本：价格来源声明，各数据源版本信息
    - 配置快照：完整配置参数
    - 随机种子：确保随机过程可复现
    """
    
    # 基本信息
    run_id: str
    project_name: str
    created_at: str
    
    # 代码版本
    git_hash: Optional[str]
    git_branch: Optional[str]
    git_dirty: bool
    
    # 数据版本（每次实验必须显式选择价格权威来源）
    price_source: str  # "alphadb" | "hikyuu" | "mixed"
    data_snapshot_id: Optional[str]  # 从 data/_meta/current.json 读取的快照 ID
    data_manifest_path: Optional[str]  # 指向 manifest.json 的路径
    alphadb_snapshot: Optional[Dict[str, Any]]
    hikyuu_store_version: Optional[str]
    qlib_store_meta_path: Optional[str]
    
    # 如果 price_source = "mixed"，需记录两边版本并提示潜在口径差异
    price_source_note: Optional[str]  # 例如："研究特征来自 alphadb，回测行情来自 hikyuu"
    
    # 配置快照
    config: Dict[str, Any]
    
    # 随机种子
    random_seed: Optional[int]
    
    # 输出路径
    output_dir: str
    
    @classmethod
    def create(
        cls,
        project_name: str,
        config: Dict[str, Any],
        price_source: str = "alphadb",  # "alphadb" | "hikyuu" | "mixed"
        price_source_note: Optional[str] = None,
        random_seed: Optional[int] = None,
        output_dir: Optional[Path] = None
    ) -> "RunMetadata":
        """创建运行元数据
        
        Args:
            project_name: 项目名称
            config: 配置字典
            price_source: 价格来源 ("alphadb" | "hikyuu" | "mixed")
            price_source_note: 价格来源说明（mixed 模式时建议填写）
            random_seed: 随机种子
            output_dir: 输出目录（None 时使用默认路径）
            
        Returns:
            RunMetadata 实例
        """
        # 生成 run_id
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 获取 git 信息
        git_info = cls._get_git_info()
        
        # 获取数据版本信息
        data_version = cls._get_data_version(price_source)
        
        # 确定输出目录
        if output_dir is None:
            from quantlab.core.paths import PathManager
            output_dir = PathManager.get_run_output_path(project_name, run_id)
        
        # 如果是 mixed 模式但没有提供说明，给出默认说明
        if price_source == "mixed" and price_source_note is None:
            price_source_note = "研究特征来自 alphadb，回测行情来自 hikyuu（注意潜在口径差异）"
        
        return cls(
            run_id=run_id,
            project_name=project_name,
            created_at=datetime.now().isoformat(),
            git_hash=git_info.get("hash"),
            git_branch=git_info.get("branch"),
            git_dirty=git_info.get("dirty", False),
            price_source=price_source,
            data_snapshot_id=data_version.get("data_snapshot_id"),
            data_manifest_path=data_version.get("data_manifest_path"),
            alphadb_snapshot=data_version.get("alphadb"),
            hikyuu_store_version=data_version.get("hikyuu"),
            qlib_store_meta_path=data_version.get("qlib_store"),
            price_source_note=price_source_note,
            config=config,
            random_seed=random_seed,
            output_dir=str(output_dir)
        )
    
    def save(self, output_dir: Optional[Path] = None) -> Path:
        """保存元数据到 run_meta.json
        
        Args:
            output_dir: 输出目录（None 时使用 self.output_dir）
            
        Returns:
            保存的元数据文件路径
        """
        if output_dir is None:
            output_dir = Path(self.output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        meta_path = output_dir / "run_meta.json"
        
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)
        
        logger.info(f"运行元数据已保存到: {meta_path}")
        return meta_path
    
    @staticmethod
    def _get_git_info() -> Dict[str, Any]:
        """获取 git 信息
        
        Returns:
            包含 hash, branch, dirty 的字典
        """
        git_info = {
            "hash": None,
            "branch": None,
            "dirty": False
        }
        
        try:
            # 获取 git hash
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                git_info["hash"] = result.stdout.strip()
            
            # 获取 git branch
            result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                git_info["branch"] = result.stdout.strip()
            
            # 检查是否有未提交的更改
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                git_info["dirty"] = bool(result.stdout.strip())
                
        except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError) as e:
            logger.warning(f"无法获取 git 信息: {e}")
        
        return git_info
    
    @staticmethod
    def _get_data_version(price_source: str) -> Dict[str, Any]:
        """获取数据版本信息
        
        根据价格来源获取相应的数据版本信息，包括：
        - data_snapshot_id：从 data/_meta/current.json 读取的快照 ID
        - data_manifest_path：指向 manifest.json 的路径
        - alphadb 快照信息
        - hikyuu store 版本
        - qlib store 元数据路径
        
        Args:
            price_source: 价格来源 ("alphadb" | "hikyuu" | "mixed")
            
        Returns:
            包含各数据源版本信息的字典，包含以下键：
            - data_snapshot_id: 快照 ID（如果存在）
            - data_manifest_path: manifest.json 路径（如果存在）
            - alphadb: alphadb 快照信息（如果 price_source 包含 alphadb）
            - hikyuu: hikyuu store 版本（如果 price_source 包含 hikyuu）
            - qlib_store: qlib store 元数据路径（如果存在）
        """
        data_version = {
            "data_snapshot_id": None,
            "data_manifest_path": None,
            "alphadb": None,
            "hikyuu": None,
            "qlib_store": None
        }
        
        # 获取数据快照 ID 和 manifest 路径
        snapshot_info = RunMetadata._get_data_snapshot_info()
        if snapshot_info:
            data_version["data_snapshot_id"] = snapshot_info.get("snapshot_id")
            data_version["data_manifest_path"] = snapshot_info.get("manifest_path")
        
        # 根据 price_source 获取相应的数据版本信息
        if price_source in ["alphadb", "mixed"]:
            data_version["alphadb"] = RunMetadata._get_alphadb_snapshot()
        
        if price_source in ["hikyuu", "mixed"]:
            data_version["hikyuu"] = RunMetadata._get_hikyuu_store_version()
        
        # 检查是否使用了 qlib store
        qlib_store_path = RunMetadata._find_qlib_store_meta()
        if qlib_store_path:
            data_version["qlib_store"] = str(qlib_store_path)
        
        return data_version
    
    @staticmethod
    def _get_data_snapshot_info() -> Optional[Dict[str, Any]]:
        """获取数据快照信息
        
        从 data/_meta/current.json 读取当前快照指针，获取快照 ID 和 manifest 路径。
        
        Returns:
            包含 snapshot_id 和 manifest_path 的字典，获取失败时返回 None
        """
        try:
            from quantlab.core.paths import PathManager
            
            # 检查 data/_meta/current.json 是否存在
            meta_dir = PathManager.META_DIR
            current_file = meta_dir / "current.json"
            
            if not current_file.exists():
                logger.debug(f"数据快照指针文件不存在: {current_file}")
                return None
            
            # 读取 current.json
            with open(current_file, "r", encoding="utf-8") as f:
                current_data = json.load(f)
            
            snapshot_id = current_data.get("snapshot_id")
            if not snapshot_id:
                logger.debug("current.json 中未找到 snapshot_id")
                return None
            
            # 构建 manifest.json 路径
            # 支持两种路径结构：
            # 1. 快照模式：data/snapshots/<snapshot_id>/manifest.json
            # 2. 默认模式：data/_meta/manifest.json
            
            snapshot_path = PathManager.SNAPSHOTS_DIR / snapshot_id / "manifest.json"
            if snapshot_path.exists():
                manifest_path = str(snapshot_path)
            else:
                # 尝试默认位置
                default_manifest = PathManager.META_DIR / "manifest.json"
                if default_manifest.exists():
                    manifest_path = str(default_manifest)
                else:
                    logger.debug(f"manifest.json 文件不存在: {snapshot_path} 或 {default_manifest}")
                    manifest_path = None
            
            return {
                "snapshot_id": snapshot_id,
                "manifest_path": manifest_path
            }
            
        except Exception as e:
            logger.debug(f"获取数据快照信息时出错: {e}")
            return None
    
    @staticmethod
    def _get_alphadb_snapshot() -> Optional[Dict[str, Any]]:
        """获取 alphadb 快照信息
        
        Returns:
            alphadb 快照信息字典，获取失败时返回 None
        """
        try:
            # 尝试连接 alphadb 并获取基本信息
            # 这里是示例实现，实际需要根据 data_infra 的 API 调整
            
            # 首先检查 data_infra.connection 模块是否可用
            try:
                from data_infra.connection import get_connection_manager
            except ImportError as import_err:
                logger.debug(f"data_infra.connection 模块不可用: {import_err}")
                return None
            
            # 获取连接管理器
            conn_mgr = get_connection_manager()
            if conn_mgr is None:
                logger.debug("无法获取 alphadb 连接管理器")
                return None
            
            # 获取数据库基本信息
            snapshot = {
                "timestamp": datetime.now().isoformat(),
                "database_name": "alphadb",  # 可以从连接信息获取
                "connection_status": "connected",
                "config": {
                    "host": conn_mgr.config.get("host"),
                    "port": conn_mgr.config.get("port"),
                    "database": conn_mgr.config.get("database"),
                }
            }
            
            # 可以添加更多信息，如表的最后更新时间等
            # 这里简化处理
            
            return snapshot
            
        except Exception as e:
            logger.debug(f"无法获取 alphadb 快照信息: {e}")
            return None
    
    @staticmethod
    def _get_hikyuu_store_version() -> Optional[str]:
        """获取 hikyuu store 版本信息
        
        从环境变量或配置中读取 hikyuu store 路径，避免硬编码。
        
        Returns:
            hikyuu store 版本字符串，获取失败时返回 None
        """
        try:
            hikyuu_store_path_str = os.environ.get("HIKYUU_DATA_DIR")
            if not hikyuu_store_path_str:
                logger.debug("HIKYUU_DATA_DIR 未设置，跳过 hikyuu store 版本信息采集")
                return None

            hikyuu_store_path = Path(hikyuu_store_path_str)
            
            if not hikyuu_store_path.exists():
                logger.warning(f"hikyuu store 路径不存在: {hikyuu_store_path}")
                return None
            
            # 获取目录的最后修改时间作为版本信息
            mtime = hikyuu_store_path.stat().st_mtime
            version_info = f"mtime_{int(mtime)}"
            
            # 也可以检查特定的版本文件或配置文件
            # 这里简化处理
            
            return version_info
            
        except Exception as e:
            logger.warning(f"无法获取 hikyuu store 版本信息: {e}")
            return None
    
    @staticmethod
    def _find_qlib_store_meta() -> Optional[Path]:
        """查找 qlib store 元数据文件
        
        Returns:
            qlib_store_meta.json 文件路径，未找到时返回 None
        """
        try:
            from quantlab.core.paths import PathManager
            
            qlib_store_dir = PathManager.QLIB_STORE
            if not qlib_store_dir.exists():
                return None
            
            # 查找最新的 qlib_store_meta.json
            meta_files = list(qlib_store_dir.glob("**/qlib_store_meta.json"))
            if not meta_files:
                return None
            
            # 返回最新的元数据文件
            latest_meta = max(meta_files, key=lambda p: p.stat().st_mtime)
            return latest_meta
            
        except Exception as e:
            logger.warning(f"查找 qlib store 元数据时出错: {e}")
            return None
