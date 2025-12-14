"""
测试项目根目录定位功能
"""

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

# 设置导入路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from quantlab.core.project_root import get_project_root, PROJECT_ROOT


class TestProjectRoot:
    """项目根目录定位测试"""
    
    def test_get_project_root_finds_git_directory(self):
        """测试通过 .git 目录找到项目根"""
        # 当前项目应该有 .git 目录
        root = get_project_root()
        assert isinstance(root, Path)
        assert root.is_absolute()
        assert (root / ".git").exists() or (root / "pyproject.toml").exists()
    
    def test_get_project_root_finds_pyproject_toml(self):
        """测试通过 pyproject.toml 找到项目根"""
        root = get_project_root()
        # 至少应该找到其中一个标识符
        has_git = (root / ".git").exists()
        has_pyproject = (root / "pyproject.toml").exists()
        assert has_git or has_pyproject
    
    def test_project_root_constant_is_cached(self):
        """测试 PROJECT_ROOT 常量是缓存的"""
        # PROJECT_ROOT 应该与 get_project_root() 返回相同值
        assert PROJECT_ROOT == get_project_root()
        
        # 多次调用应该返回相同对象（由于 lru_cache）
        root1 = get_project_root()
        root2 = get_project_root()
        assert root1 is root2
    
    def test_project_root_structure_exists(self):
        """测试项目根目录包含预期的目录结构"""
        root = get_project_root()
        
        # 检查关键目录是否存在
        assert (root / "src").exists()
        assert (root / "src" / "quantlab").exists()
        
        # 可选目录（可能不存在）
        expected_dirs = ["data", "configs", "outputs", "research"]
        for dir_name in expected_dirs:
            dir_path = root / dir_name
            # 不强制要求存在，但如果存在应该是目录
            if dir_path.exists():
                assert dir_path.is_dir()
    
    @patch('quantlab.core.project_root.Path')
    def test_get_project_root_raises_when_not_found(self, mock_path):
        """测试找不到项目根时抛出异常"""
        # 模拟找不到项目根的情况
        mock_file_path = MagicMock()
        mock_file_path.resolve.return_value.parent = Path("/some/deep/path")
        mock_path.__file__ = "/some/deep/path/project_root.py"
        mock_path.return_value = mock_file_path
        
        # 模拟向上查找都找不到标识符
        def mock_exists_false():
            return False
        
        with patch.object(Path, 'exists', mock_exists_false):
            with patch.object(Path, '__truediv__') as mock_div:
                mock_div.return_value.exists.return_value = False
                
                # 清除缓存
                get_project_root.cache_clear()
                
                with pytest.raises(RuntimeError, match="无法找到项目根目录"):
                    get_project_root()
    
    def test_get_project_root_from_different_depths(self):
        """测试从不同深度的目录都能找到项目根"""
        root = get_project_root()
        
        # 从 src 目录模拟调用
        with patch('quantlab.core.project_root.Path') as mock_path:
            # 模拟从 src/quantlab/core/ 调用
            mock_file = MagicMock()
            mock_file.resolve.return_value.parent = root / "src" / "quantlab" / "core"
            mock_path.__file__ = str(root / "src" / "quantlab" / "core" / "project_root.py")
            mock_path.return_value = mock_file
            
            # 清除缓存以重新计算
            get_project_root.cache_clear()
            
            # 应该仍然能找到正确的根目录
            found_root = get_project_root()
            assert found_root == root
    
    def teardown_method(self):
        """每个测试后清理缓存"""
        get_project_root.cache_clear()