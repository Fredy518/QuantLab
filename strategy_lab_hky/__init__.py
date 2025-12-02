"""
Hikyuu 策略测试平台 (Strategy Lab HKY)

基于 hikyuu 框架的策略测试平台，支持：
- 多指标联合择时（AND/OR 逻辑）
- 多时间尺度分层（月度 EV + 周度 CN + 日度 SG）
- 入场/出场解耦（SG 入场，ST/TP/PG 出场）
- 归因分析（TradeRecord.part 记录触发来源）
- 贝叶斯优化
- 风险管理
- HMM 市场状态检测
- Web 监控仪表盘
"""

__version__ = "2.0.0"

from .core import *
from .components import *
from .strategies import *
from .runners import *
from .analyzers import *
from .ml_models import *
from .ml_pipeline import *
from .features import *

# 可选导入 dashboard（避免强制依赖 streamlit）
try:
    from .dashboard import run_dashboard
except ImportError:
    run_dashboard = None

