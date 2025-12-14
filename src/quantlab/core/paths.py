"""
统一路径管理模块

提供项目中所有核心目录的统一访问接口，确保路径的一致性和可维护性。
基于 project_root 模块提供的项目根目录，定义所有重要的目录常量和路径操作函数。
"""

from pathlib import Path
from typing import Optional
from .project_root import PROJECT_ROOT


class PathManager:
    """统一路径管理器
    
    提供项目中所有重要目录的访问接口，包括：
    - 核心目录常量（DATA_DIR, OUTPUTS_DIR 等）
    - 路径生成函数（研究项目路径、运行输出路径等）
    - 目录创建工具函数
    """
    
    # === 核心目录常量 ===
    
    # 项目根目录
    PROJECT_ROOT = PROJECT_ROOT
    
    # 一级目录
    DATA_DIR = PROJECT_ROOT / "data"
    OUTPUTS_DIR = PROJECT_ROOT / "outputs"
    CONFIGS_DIR = PROJECT_ROOT / "configs"
    RESEARCH_DIR = PROJECT_ROOT / "research"
    SRC_DIR = PROJECT_ROOT / "src"
    DOCS_DIR = PROJECT_ROOT / "docs"
    ARCHIVE_DIR = PROJECT_ROOT / "archive"
    
    # === 新 data/ 目录结构 ===
    
    # 元数据目录（catalog + current snapshot 指针等）
    META_DIR = DATA_DIR / "_meta"
    
    # 基础层（跨项目共享：calendar/universe/benchmarks 等）
    BASE_DIR = DATA_DIR / "base"
    
    # Feature Store（研究侧加工层）
    FEATURE_STORE_DIR = DATA_DIR / "feature_store"
    
    # 派生二级存储（可由 alphadb 重建）
    DERIVED_DIR = DATA_DIR / "derived"
    
    # 不可变快照（推荐，多项目复现）
    SNAPSHOTS_DIR = DATA_DIR / "snapshots"
    
    # === Feature Store 多频率目录 ===
    
    # 多频率特征存储（指向 feature_store/ 子目录）
    FEATURE_STORE_DAILY = FEATURE_STORE_DIR / "daily"
    FEATURE_STORE_WEEKLY = FEATURE_STORE_DIR / "weekly"
    FEATURE_STORE_MONTHLY = FEATURE_STORE_DIR / "monthly"
    
    # 标准化数据存储
    STANDARDIZED_DATA = FEATURE_STORE_DIR / "standardized"
    
    # === 派生存储 ===
    
    # qlib 冻结模式数据存储
    QLIB_STORE = DERIVED_DIR / "qlib_store"
    
    # === 输出目录 ===
    
    # 研究项目输出（默认集中式）
    RESEARCH_OUTPUTS = OUTPUTS_DIR / "research"
    
    # 共享实验结果（跨项目对比）
    EXPERIMENTS_OUTPUTS = OUTPUTS_DIR / "experiments"
    
    # 模型存储
    MODELS_OUTPUTS = OUTPUTS_DIR / "models"
    
    # === 研究工作区目录 ===
    
    # 研究工作区子目录
    RESEARCH_PAPERS = RESEARCH_DIR / "papers"
    RESEARCH_IDEAS = RESEARCH_DIR / "ideas"
    RESEARCH_PLAYGROUND = RESEARCH_DIR / "playground"
    RESEARCH_TEMPLATE = RESEARCH_DIR / "_template"
    
    # === 配置目录 ===
    
    # 配置子目录
    DATA_CONFIGS = CONFIGS_DIR / "data"
    STRATEGY_CONFIGS = CONFIGS_DIR / "strategy"
    
    @classmethod
    def get_research_project_path(cls, project_name: str) -> Path:
        """
        获取研究项目路径
        
        Args:
            project_name: 项目名称
            
        Returns:
            Path: 研究项目的完整路径
            
        Example:
            >>> path = PathManager.get_research_project_path("momentum_factor")
            >>> str(path)
            '.../research/momentum_factor'
        """
        return cls.RESEARCH_DIR / project_name
    
    @classmethod
    def get_run_output_path(cls, project_name: str, run_id: str) -> Path:
        """
        获取运行输出路径（默认集中式）
        
        Args:
            project_name: 项目名称
            run_id: 运行ID（通常是时间戳）
            
        Returns:
            Path: 运行输出的完整路径
            
        Example:
            >>> path = PathManager.get_run_output_path("momentum_factor", "20231201_143022")
            >>> str(path)
            '.../outputs/research/momentum_factor/20231201_143022'
        """
        return cls.RESEARCH_OUTPUTS / project_name / run_id
    
    @classmethod
    def get_project_local_output_path(cls, project_name: str, run_id: str) -> Path:
        """
        获取项目本地输出路径（项目隔离模式）
        
        Args:
            project_name: 项目名称
            run_id: 运行ID
            
        Returns:
            Path: 项目本地输出的完整路径
            
        Example:
            >>> path = PathManager.get_project_local_output_path("momentum_factor", "20231201_143022")
            >>> str(path)
            '.../research/momentum_factor/outputs/20231201_143022'
        """
        return cls.get_research_project_path(project_name) / "outputs" / run_id
    
    @classmethod
    def get_feature_store_path(cls, frequency: str) -> Path:
        """
        获取指定频率的特征存储路径
        
        Args:
            frequency: 频率类型 ("daily", "weekly", "monthly")
            
        Returns:
            Path: 特征存储路径
            
        Raises:
            ValueError: 如果频率类型不支持
            
        Example:
            >>> path = PathManager.get_feature_store_path("daily")
            >>> str(path)
            '.../data/feature_store/daily'
        """
        frequency_mapping = {
            "daily": cls.FEATURE_STORE_DAILY,
            "weekly": cls.FEATURE_STORE_WEEKLY,
            "monthly": cls.FEATURE_STORE_MONTHLY,
        }
        
        if frequency not in frequency_mapping:
            raise ValueError(
                f"不支持的频率类型: {frequency}. "
                f"支持的频率: {list(frequency_mapping.keys())}"
            )
        
        return frequency_mapping[frequency]
    
    @classmethod
    def ensure_dir(cls, path: Path) -> Path:
        """
        确保目录存在，如果不存在则创建
        
        Args:
            path: 要创建的目录路径
            
        Returns:
            Path: 创建后的目录路径（与输入相同）
            
        Example:
            >>> path = PathManager.ensure_dir(Path("outputs/test"))
            >>> path.exists()
            True
        """
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @classmethod
    def ensure_research_project_structure(cls, project_name: str) -> dict:
        """
        确保研究项目的基本目录结构存在
        
        Args:
            project_name: 项目名称
            
        Returns:
            dict: 创建的目录路径字典
            
        Example:
            >>> paths = PathManager.ensure_research_project_structure("my_project")
            >>> paths["notebooks"].exists()
            True
        """
        project_path = cls.get_research_project_path(project_name)
        
        # 创建推荐的项目目录结构
        directories = {
            "root": cls.ensure_dir(project_path),
            "notebooks": cls.ensure_dir(project_path / "notebooks"),
            "src": cls.ensure_dir(project_path / "src"),
            "configs": cls.ensure_dir(project_path / "configs"),
            "outputs": cls.ensure_dir(project_path / "outputs"),
        }
        
        return directories
    
    @classmethod
    def get_all_core_directories(cls) -> dict:
        """
        获取所有核心目录的字典
        
        Returns:
            dict: 核心目录名称到路径的映射
            
        Example:
            >>> dirs = PathManager.get_all_core_directories()
            >>> "DATA_DIR" in dirs
            True
        """
        return {
            "PROJECT_ROOT": cls.PROJECT_ROOT,
            "DATA_DIR": cls.DATA_DIR,
            "OUTPUTS_DIR": cls.OUTPUTS_DIR,
            "CONFIGS_DIR": cls.CONFIGS_DIR,
            "RESEARCH_DIR": cls.RESEARCH_DIR,
            "SRC_DIR": cls.SRC_DIR,
            "DOCS_DIR": cls.DOCS_DIR,
            "ARCHIVE_DIR": cls.ARCHIVE_DIR,
            "META_DIR": cls.META_DIR,
            "BASE_DIR": cls.BASE_DIR,
            "FEATURE_STORE_DIR": cls.FEATURE_STORE_DIR,
            "DERIVED_DIR": cls.DERIVED_DIR,
            "SNAPSHOTS_DIR": cls.SNAPSHOTS_DIR,
            "FEATURE_STORE_DAILY": cls.FEATURE_STORE_DAILY,
            "FEATURE_STORE_WEEKLY": cls.FEATURE_STORE_WEEKLY,
            "FEATURE_STORE_MONTHLY": cls.FEATURE_STORE_MONTHLY,
            "QLIB_STORE": cls.QLIB_STORE,
        }


# 为了向后兼容，也提供一些常用的模块级别常量
DATA_DIR = PathManager.DATA_DIR
OUTPUTS_DIR = PathManager.OUTPUTS_DIR
RESEARCH_DIR = PathManager.RESEARCH_DIR
PROJECT_ROOT = PathManager.PROJECT_ROOT


__all__ = [
    "PathManager",
    "DATA_DIR",
    "OUTPUTS_DIR", 
    "RESEARCH_DIR",
    "PROJECT_ROOT",
]