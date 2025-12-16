"""qlib_store 工具函数测试"""

import pandas as pd

from quantlab.core import qlib_store


def test_list_all_a_share_instruments(monkeypatch):
    captured = {}

    class DummyConnectionManager:
        def query_to_dataframe(self, query, params=None):
            captured['query'] = query
            captured['params'] = params
            return pd.DataFrame({'ts_code': ['600000.SH', '000001.SZ']})

    monkeypatch.setattr(
        qlib_store,
        'get_connection_manager',
        lambda config=None: DummyConnectionManager(),
    )

    result = qlib_store.list_all_a_share_instruments(markets=['主板', '创业板'])

    assert result == ['000001.SZ', '600000.SH']
    assert 'tushare.stock_basic' in captured['query']
    assert captured['params'] == ('主板', '创业板')
