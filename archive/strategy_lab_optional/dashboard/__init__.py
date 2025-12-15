# -*- coding: utf-8 -*-
"""
Web 监控仪表盘

基于 Streamlit 的策略监控界面。

启动方式：
    streamlit run src/quantlab/strategy_lab/dashboard/app.py

或在代码中：
    from quantlab.strategy_lab.dashboard import run_dashboard
    run_dashboard()
"""

from .app import main, run_dashboard

__all__ = [
    'main',
    'run_dashboard',
]
