"""
Pytest configuration for tests.

Adds src/ to Python path to enable importing from quantlab package.
"""

import os
import sys
from pathlib import Path

import pytest

# Add src/ to Python path
src_path = Path(__file__).parent.parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))


@pytest.fixture(autouse=True)
def _isolate_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """隔离本机环境变量，避免本地 ALPHADB_* 污染单元测试。"""
    for key in list(os.environ.keys()):
        if key.startswith("ALPHADB_") or key in {"QUANTLAB_DEV_MODE"}:
            monkeypatch.delenv(key, raising=False)
