# -*- coding: utf-8 -*-
"""
实盘信号服务

包含：
- DailySignalService: 每日信号生成 + 写入文件
- AlertService: 多渠道信号提醒（微信/邮件/钉钉/企业微信）
- ScheduledAlertRunner: 定时任务运行器

TODO:
- dashboard.py: 监控面板
"""

from .daily_signal import DailySignalService, DailySignal
from .alert import (
    AlertConfig,
    AlertService,
    PushPlusAlert,
    ServerChanAlert,
    EmailAlert,
    DingTalkAlert,
    WeChatWorkAlert,
    CompositeAlert,
    ScheduledAlertRunner,
    create_alert_service,
)

__all__ = [
    # 信号服务
    'DailySignalService',
    'DailySignal',
    # 提醒服务
    'AlertConfig',
    'AlertService',
    'PushPlusAlert',
    'ServerChanAlert',
    'EmailAlert',
    'DingTalkAlert',
    'WeChatWorkAlert',
    'CompositeAlert',
    'ScheduledAlertRunner',
    'create_alert_service',
]

