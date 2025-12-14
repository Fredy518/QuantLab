"""
测试路径管理功能
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch

# 设置导入路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from quantlab.core.paths import PathManager, DATA_DIR, OUTPUTS_DIR, RESEARCH_DIR


class TestPathManager:
    """路径管理器测试"""
    
    def test_core_directory_constants(self):
        """测试核心目录常量定义正确"""
        # 检查所有核心目录都是 Path 对象
        assert isinstance(PathManager.PROJECT_ROOT, Path)
        assert isinstance(PathManager.DATA_DIR, Path)
        assert isinstance(PathManager.OUTPUTS_DIR, Path)
        assert isinstance(PathManager.CONFIGS_DIR, Path)
        assert isinstance(PathManager.RESEARCH_DIR, Path)
        
        # 检查路径是绝对路径
        assert PathManager.PROJECT_ROOT.is_absolute()
        assert PathManager.DATA_DIR.is_absolute()
        
        # 检查目录关系正确
        assert PathManager.DATA_DIR.parent == PathManager.PROJECT_ROOT
        assert PathManager.OUTPUTS_DIR.parent == PathManager.PROJECT_ROOT
    
    def test_new_data_structure_paths(self):
        """测试新 data/ 目录结构常量"""
        # 检查元数据目录
        assert PathManager.META_DIR == PathManager.DATA_DIR / "_meta"
        
        # 检查基础层目录
        assert PathManager.BASE_DIR == PathManager.DATA_DIR / "base"
        
        # 检查 Feature Store 目录
        assert PathManager.FEATURE_STORE_DIR == PathManager.DATA_DIR / "feature_store"
        
        # 检查派生存储目录
        assert PathManager.DERIVED_DIR == PathManager.DATA_DIR / "derived"
        
        # 检查快照目录
        assert PathManager.SNAPSHOTS_DIR == PathManager.DATA_DIR / "snapshots"
    
    def test_feature_store_paths(self):
        """测试特征存储路径"""
        # 检查特征存储路径指向 feature_store/ 子目录
        assert PathManager.FEATURE_STORE_DAILY == PathManager.FEATURE_STORE_DIR / "daily"
        assert PathManager.FEATURE_STORE_WEEKLY == PathManager.FEATURE_STORE_DIR / "weekly"
        assert PathManager.FEATURE_STORE_MONTHLY == PathManager.FEATURE_STORE_DIR / "monthly"
        
        # 检查标准化数据存储
        assert PathManager.STANDARDIZED_DATA == PathManager.FEATURE_STORE_DIR / "standardized"
        
        # 检查 qlib 存储路径指向 derived/ 子目录
        assert PathManager.QLIB_STORE == PathManager.DERIVED_DIR / "qlib_store"
    
    def test_research_workspace_paths(self):
        """测试研究工作区路径"""
        assert PathManager.RESEARCH_PAPERS == PathManager.RESEARCH_DIR / "papers"
        assert PathManager.RESEARCH_IDEAS == PathManager.RESEARCH_DIR / "ideas"
        assert PathManager.RESEARCH_PLAYGROUND == PathManager.RESEARCH_DIR / "playground"
        assert PathManager.RESEARCH_TEMPLATE == PathManager.RESEARCH_DIR / "_template"
    
    def test_get_research_project_path(self):
        """测试获取研究项目路径"""
        project_name = "test_project"
        path = PathManager.get_research_project_path(project_name)
        
        assert isinstance(path, Path)
        assert path == PathManager.RESEARCH_DIR / project_name
        assert path.name == project_name
    
    def test_get_run_output_path(self):
        """测试获取运行输出路径"""
        project_name = "test_project"
        run_id = "20231201_143022"
        path = PathManager.get_run_output_path(project_name, run_id)
        
        assert isinstance(path, Path)
        assert path == PathManager.RESEARCH_OUTPUTS / project_name / run_id
        assert path.name == run_id
        assert path.parent.name == project_name
    
    def test_get_project_local_output_path(self):
        """测试获取项目本地输出路径"""
        project_name = "test_project"
        run_id = "20231201_143022"
        path = PathManager.get_project_local_output_path(project_name, run_id)
        
        expected = PathManager.RESEARCH_DIR / project_name / "outputs" / run_id
        assert path == expected
    
    def test_get_feature_store_path(self):
        """测试获取特征存储路径"""
        # 测试有效频率
        daily_path = PathManager.get_feature_store_path("daily")
        assert daily_path == PathManager.FEATURE_STORE_DAILY
        
        weekly_path = PathManager.get_feature_store_path("weekly")
        assert weekly_path == PathManager.FEATURE_STORE_WEEKLY
        
        monthly_path = PathManager.get_feature_store_path("monthly")
        assert monthly_path == PathManager.FEATURE_STORE_MONTHLY
        
        # 测试无效频率
        with pytest.raises(ValueError, match="不支持的频率类型"):
            PathManager.get_feature_store_path("invalid")
    
    def test_ensure_dir(self):
        """测试目录创建功能"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # 测试创建新目录
            new_dir = temp_path / "new_directory"
            assert not new_dir.exists()
            
            result = PathManager.ensure_dir(new_dir)
            assert result == new_dir
            assert new_dir.exists()
            assert new_dir.is_dir()
            
            # 测试已存在的目录
            result2 = PathManager.ensure_dir(new_dir)
            assert result2 == new_dir
            assert new_dir.exists()
            
            # 测试创建嵌套目录
            nested_dir = temp_path / "level1" / "level2" / "level3"
            result3 = PathManager.ensure_dir(nested_dir)
            assert result3 == nested_dir
            assert nested_dir.exists()
            assert nested_dir.is_dir()
    
    def test_ensure_research_project_structure(self):
        """测试确保研究项目结构"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # 临时替换 RESEARCH_DIR
            with patch.object(PathManager, 'RESEARCH_DIR', temp_path):
                project_name = "test_project"
                directories = PathManager.ensure_research_project_structure(project_name)
                
                # 检查返回的目录字典
                assert "root" in directories
                assert "notebooks" in directories
                assert "src" in directories
                assert "configs" in directories
                assert "outputs" in directories
                
                # 检查所有目录都被创建
                project_path = temp_path / project_name
                assert project_path.exists()
                assert (project_path / "notebooks").exists()
                assert (project_path / "src").exists()
                assert (project_path / "configs").exists()
                assert (project_path / "outputs").exists()
                
                # 检查返回的路径正确
                assert directories["root"] == project_path
                assert directories["notebooks"] == project_path / "notebooks"
    
    def test_get_all_core_directories(self):
        """测试获取所有核心目录"""
        dirs = PathManager.get_all_core_directories()
        
        # 检查返回字典包含所有预期键
        expected_keys = {
            "PROJECT_ROOT", "DATA_DIR", "OUTPUTS_DIR", 
            "CONFIGS_DIR", "RESEARCH_DIR", "SRC_DIR", 
            "DOCS_DIR", "ARCHIVE_DIR",
            "META_DIR", "BASE_DIR", "FEATURE_STORE_DIR",
            "DERIVED_DIR", "SNAPSHOTS_DIR",
            "FEATURE_STORE_DAILY", "FEATURE_STORE_WEEKLY", "FEATURE_STORE_MONTHLY",
            "QLIB_STORE"
        }
        assert set(dirs.keys()) == expected_keys
        
        # 检查所有值都是 Path 对象
        for key, path in dirs.items():
            assert isinstance(path, Path), f"{key} 应该是 Path 对象"
    
    def test_module_level_constants(self):
        """测试模块级别的常量"""
        # 检查模块级别常量与 PathManager 常量一致
        assert DATA_DIR == PathManager.DATA_DIR
        assert OUTPUTS_DIR == PathManager.OUTPUTS_DIR
        assert RESEARCH_DIR == PathManager.RESEARCH_DIR