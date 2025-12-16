"""
qlib 冻结模式 - Store 构建（兼容 shim）

说明：
- qlib_store 的生成/更新能力已纳入 stable_core：`quantlab.core.qlib_store`
- 本模块保留为兼容入口，继续提供旧导入路径：
  `quantlab.engines.backtest.qlib_adapter.store_builder.QlibStoreBuilder`

推荐新用法：
- `from quantlab.core.qlib_store import QlibStoreBuilder, build_qlib_store, update_qlib_store`
"""

from __future__ import annotations

from quantlab.core.qlib_store import QlibStoreBuilder as QlibStoreBuilder

__all__ = [
    "QlibStoreBuilder",
]
