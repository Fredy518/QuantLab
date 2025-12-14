"""
测试 bootstrap 导入支持功能
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# 设置导入路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from quantlab.core.bootstrap import (
    setup_import_path, is_import_path_setup, get_src_path,
    auto_setup_import_path, create_bootstrap_snippet, create_notebook_bootstrap
)


class TestBootstrap:
    """Bootstrap 功能测试"""
    
    def setup_method(self):
        """每个测试前的设置"""
        # 保存原始 sys.path
        self.original_path = sys.path.copy()
    
    def teardown_method(self):
        """每个测试后的清理"""
        # 恢复原始 sys.path
        sys.path[:] = self.original_path
    
    def test_get_src_path(self):
        """测试获取 src 路径"""
        src_path = get_src_path()
        
        assert isinstance(src_path, Path)
        assert src_path.is_absolute()
        assert src_path.name == "src"
        assert src_path.exists()  # 在实际项目中应该存在
    
    def test_is_import_path_setup(self):
        """测试检查导入路径是否已设置"""
        src_path = str(get_src_path())
        
        # 移除所有 src 路径实例
        while src_path in sys.path:
            sys.path.remove(src_path)
        
        assert not is_import_path_setup()
        
        # 添加 src 路径
        sys.path.insert(0, src_path)
        assert is_import_path_setup()
    
    def test_setup_import_path_success(self):
        """测试成功设置导入路径"""
        src_path = str(get_src_path())
        
        # 移除所有 src 路径实例
        while src_path in sys.path:
            sys.path.remove(src_path)
        
        # 设置导入路径
        result = setup_import_path()
        
        assert result is True
        assert src_path in sys.path
        assert sys.path[0] == src_path  # 应该在最前面
    
    def test_setup_import_path_already_exists(self):
        """测试路径已存在时的行为"""
        src_path = str(get_src_path())
        
        # 清理并添加一次路径
        while src_path in sys.path:
            sys.path.remove(src_path)
        sys.path.insert(0, src_path)
        
        # 再次设置应该成功但不重复添加
        result = setup_import_path()
        
        assert result is True
        # 路径应该只出现一次
        assert sys.path.count(src_path) == 1
    
    def test_setup_import_path_force_readd(self):
        """测试强制重新添加路径"""
        src_path = str(get_src_path())
        
        # 清理并添加路径到中间位置
        while src_path in sys.path:
            sys.path.remove(src_path)
        sys.path.insert(5, src_path)
        
        # 强制重新添加
        result = setup_import_path(force=True)
        
        assert result is True
        assert sys.path[0] == src_path  # 应该移到最前面
        assert sys.path.count(src_path) == 1  # 只出现一次
    
    @patch('quantlab.core.bootstrap.get_src_path')
    def test_setup_import_path_src_not_exists(self, mock_get_src_path):
        """测试 src 目录不存在时的错误处理"""
        # 模拟 src 目录不存在
        mock_path = MagicMock()
        mock_path.exists.return_value = False
        mock_get_src_path.return_value = mock_path
        
        with pytest.raises(RuntimeError, match="src 目录不存在"):
            setup_import_path()
    
    @patch('quantlab.core.bootstrap.get_project_root')
    def test_setup_import_path_project_root_error(self, mock_get_project_root):
        """测试项目根目录找不到时的错误处理"""
        # 模拟项目根目录找不到
        mock_get_project_root.side_effect = RuntimeError("找不到项目根")
        
        with pytest.raises(RuntimeError, match="无法设置导入路径"):
            setup_import_path()
    
    def test_auto_setup_import_path_success(self):
        """测试自动设置导入路径成功"""
        src_path = str(get_src_path())
        
        # 确保路径不存在
        while src_path in sys.path:
            sys.path.remove(src_path)
        
        result = auto_setup_import_path()
        
        assert result is True
        assert src_path in sys.path
    
    def test_auto_setup_import_path_already_setup(self):
        """测试路径已设置时的自动设置"""
        src_path = str(get_src_path())
        
        # 清理并确保路径存在
        while src_path in sys.path:
            sys.path.remove(src_path)
        sys.path.insert(0, src_path)
        
        result = auto_setup_import_path()
        
        assert result is True
    
    @patch('quantlab.core.bootstrap.setup_import_path')
    def test_auto_setup_import_path_silent_failure(self, mock_setup):
        """测试自动设置时的静默失败"""
        # 先确保路径不存在，这样 is_import_path_setup 返回 False
        src_path = str(get_src_path())
        while src_path in sys.path:
            sys.path.remove(src_path)
        
        # 模拟 setup_import_path 失败
        mock_setup.side_effect = RuntimeError("设置失败")
        
        # 自动设置应该静默失败
        result = auto_setup_import_path()
        
        assert result is False
    
    def test_create_bootstrap_snippet(self):
        """测试创建 bootstrap 代码片段"""
        snippet = create_bootstrap_snippet()
        
        assert isinstance(snippet, str)
        assert "QuantLab Bootstrap" in snippet
        assert "sys.path.insert" in snippet
        assert "from quantlab.core import" in snippet
    
    def test_create_notebook_bootstrap(self):
        """测试创建 Notebook bootstrap 代码"""
        code = create_notebook_bootstrap()
        
        assert isinstance(code, str)
        assert "QuantLab Notebook Bootstrap" in code
        assert "def setup_quantlab_imports" in code
        assert "sys.path.insert" in code
    
    def test_import_after_setup(self):
        """测试设置后能够正常导入"""
        # 设置导入路径
        setup_import_path()
        
        # 尝试导入 quantlab 模块
        try:
            from quantlab.core import PathManager
            from quantlab.core.project_root import get_project_root
            
            # 验证导入成功
            assert PathManager is not None
            assert callable(get_project_root)
            
        except ImportError as e:
            pytest.fail(f"导入失败: {e}")


class TestBootstrapIntegration:
    """Bootstrap 集成测试"""
    
    def test_bootstrap_enables_quantlab_import(self):
        """测试 bootstrap 使能 quantlab 导入"""
        # 简化测试：只验证 setup_import_path 能正确设置路径
        src_path = str(get_src_path())
        
        # 移除所有 src 路径实例
        while src_path in sys.path:
            sys.path.remove(src_path)
        
        # 验证路径不存在
        assert src_path not in sys.path
        
        # 设置 bootstrap
        setup_import_path()
        
        # 验证路径已添加
        assert src_path in sys.path
        assert sys.path[0] == src_path  # 应该在最前面
        
        # 验证可以导入（模块可能已缓存，但路径设置正确）
        try:
            from quantlab.core import PathManager
            assert PathManager is not None
        except ImportError:
            pytest.fail("设置路径后仍无法导入 quantlab.core")