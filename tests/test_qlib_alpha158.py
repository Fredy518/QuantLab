"""
Alpha158 因子模块测试

测试 quantlab.alphas.qlib_alpha158 模块的基本功能
"""

import pytest
import sys
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def test_import_alpha158_module():
    """测试 Alpha158 模块导入"""
    from quantlab.alphas import qlib_alpha158
    
    assert qlib_alpha158 is not None
    assert hasattr(qlib_alpha158, 'Alpha158Provider')
    assert hasattr(qlib_alpha158, 'get_alpha158_factors')
    assert hasattr(qlib_alpha158, 'METADATA')


def test_metadata():
    """测试 Alpha158 元数据"""
    from quantlab.alphas.qlib_alpha158 import METADATA
    
    assert METADATA.name == "Alpha158"
    assert len(METADATA.parameters) > 0
    assert "instruments" in METADATA.parameters
    assert "daily" in METADATA.applicable_frequencies
    assert "qlib" in METADATA.tags


def test_alpha158_provider_init_without_qlib():
    """测试在没有 qlib 的情况下初始化 Alpha158Provider"""
    try:
        import qlib
        pytest.skip("qlib 已安装，跳过此测试")
    except ImportError:
        from quantlab.alphas.qlib_alpha158 import Alpha158Provider
        
        # 应该抛出 ImportError
        with pytest.raises(ImportError, match="qlib 未安装"):
            Alpha158Provider()


@pytest.mark.skipif(
    not Path("e:/QuantLab/data/derived/qlib_store").exists(),
    reason="qlib_store 不存在，跳过集成测试"
)
def test_alpha158_provider_with_store():
    """测试使用已有 qlib_store 初始化 Alpha158Provider"""
    try:
        import qlib
    except ImportError:
        pytest.skip("qlib 未安装，跳过此测试")
    
    from quantlab.alphas.qlib_alpha158 import Alpha158Provider
    from quantlab.core.paths import PathManager
    
    # 初始化应该成功
    provider = Alpha158Provider(qlib_store_path=PathManager.QLIB_STORE)
    assert provider.qlib_store_path.exists()


def test_convenient_function_signature():
    """测试便捷函数签名"""
    from quantlab.alphas.qlib_alpha158 import get_alpha158_factors
    import inspect
    
    sig = inspect.signature(get_alpha158_factors)
    params = list(sig.parameters.keys())
    
    assert "instruments" in params
    assert "start_time" in params
    assert "end_time" in params
    assert "qlib_store_path" in params
    assert "auto_build_store" in params


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
