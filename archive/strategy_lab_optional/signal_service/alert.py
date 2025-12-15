# -*- coding: utf-8 -*-
"""
信号提醒服务

支持多种提醒渠道：
- 微信推送（PushPlus/Server酱）
- 邮件提醒
- 钉钉机器人
- 企业微信机器人

使用前需配置相应的 Token/密钥。
"""

import json
import smtplib
import hashlib
import hmac
import base64
import time
import urllib.parse
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

from .daily_signal import DailySignal
from ..core.logging import get_logger

logger = get_logger('alert')


__all__ = [
    'AlertConfig',
    'AlertService',
    'PushPlusAlert',
    'ServerChanAlert',
    'EmailAlert',
    'DingTalkAlert',
    'WeChatWorkAlert',
    'CompositeAlert',
    'create_alert_service',
]


@dataclass
class AlertConfig:
    """提醒服务配置"""
    
    # PushPlus 配置
    pushplus_token: str = ''
    pushplus_topic: str = ''  # 群组编码（可选）
    
    # Server酱 配置
    serverchan_key: str = ''
    
    # 邮件配置
    smtp_server: str = 'smtp.qq.com'
    smtp_port: int = 465
    smtp_user: str = ''
    smtp_password: str = ''  # 授权码
    email_to: List[str] = field(default_factory=list)
    
    # 钉钉机器人配置
    dingtalk_webhook: str = ''
    dingtalk_secret: str = ''  # 加签密钥（可选）
    
    # 企业微信机器人配置
    wechat_work_webhook: str = ''
    
    @classmethod
    def from_env(cls) -> 'AlertConfig':
        """从环境变量加载配置"""
        import os
        return cls(
            pushplus_token=os.getenv('PUSHPLUS_TOKEN', ''),
            pushplus_topic=os.getenv('PUSHPLUS_TOPIC', ''),
            serverchan_key=os.getenv('SERVERCHAN_KEY', ''),
            smtp_server=os.getenv('SMTP_SERVER', 'smtp.qq.com'),
            smtp_port=int(os.getenv('SMTP_PORT', '465')),
            smtp_user=os.getenv('SMTP_USER', ''),
            smtp_password=os.getenv('SMTP_PASSWORD', ''),
            email_to=os.getenv('EMAIL_TO', '').split(',') if os.getenv('EMAIL_TO') else [],
            dingtalk_webhook=os.getenv('DINGTALK_WEBHOOK', ''),
            dingtalk_secret=os.getenv('DINGTALK_SECRET', ''),
            wechat_work_webhook=os.getenv('WECHAT_WORK_WEBHOOK', ''),
        )
    
    @classmethod
    def from_json(cls, json_path: str) -> 'AlertConfig':
        """从 JSON 文件加载配置"""
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
    
    def to_json(self, json_path: str):
        """保存配置到 JSON 文件"""
        data = {
            'pushplus_token': self.pushplus_token,
            'pushplus_topic': self.pushplus_topic,
            'serverchan_key': self.serverchan_key,
            'smtp_server': self.smtp_server,
            'smtp_port': self.smtp_port,
            'smtp_user': self.smtp_user,
            'smtp_password': '***',  # 不保存密码
            'email_to': self.email_to,
            'dingtalk_webhook': self.dingtalk_webhook,
            'dingtalk_secret': '***',  # 不保存密钥
            'wechat_work_webhook': self.wechat_work_webhook,
        }
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


class AlertServiceBase(ABC):
    """提醒服务基类"""
    
    @abstractmethod
    def send(self, title: str, content: str) -> bool:
        """发送提醒
        
        Parameters
        ----------
        title : str
            标题
        content : str
            内容
        
        Returns
        -------
        bool
            是否发送成功
        """
        pass
    
    def send_signal(self, signal: DailySignal) -> bool:
        """发送信号提醒
        
        Parameters
        ----------
        signal : DailySignal
            每日信号
        
        Returns
        -------
        bool
            是否发送成功
        """
        title = f"📊 {signal.strategy_name} 择时信号 - {signal.date}"
        content = self._format_signal(signal)
        return self.send(title, content)
    
    def _format_signal(self, signal: DailySignal) -> str:
        """格式化信号内容"""
        action_map = {
            'hold': '📌 持仓不变',
            'increase': '📈 加仓',
            'decrease': '📉 减仓',
            'full': '🚀 满仓',
            'empty': '🛑 清仓',
        }
        
        lines = [
            f"## {signal.strategy_name} 择时信号",
            f"",
            f"**日期**: {signal.date}",
            f"**操作建议**: {action_map.get(signal.action, signal.action)}",
            f"**目标仓位**: {signal.position_ratio:.0%}",
            f"**置信度**: {signal.confidence:.0%}",
            f"",
        ]
        
        if signal.triggers:
            lines.append("**触发因素**:")
            for trigger in signal.triggers:
                lines.append(f"- {trigger}")
            lines.append("")
        
        if signal.indicator_values:
            lines.append("**指标值**:")
            for name, value in signal.indicator_values.items():
                lines.append(f"- {name}: {value:.4f}")
            lines.append("")
        
        lines.extend([
            f"---",
            f"生成时间: {signal.generated_at}",
        ])
        
        return "\n".join(lines)


class PushPlusAlert(AlertServiceBase):
    """PushPlus 微信推送
    
    官网: https://www.pushplus.plus/
    免费版每天限200条
    
    Examples
    --------
    >>> alert = PushPlusAlert(token='your_token')
    >>> alert.send('测试标题', '测试内容')
    """
    
    API_URL = 'http://www.pushplus.plus/send'
    
    def __init__(self, token: str, topic: str = ''):
        """
        Parameters
        ----------
        token : str
            PushPlus Token
        topic : str, optional
            群组编码（一对多推送时使用）
        """
        if not HAS_REQUESTS:
            raise ImportError("需要安装 requests: pip install requests")
        
        self.token = token
        self.topic = topic
    
    def send(self, title: str, content: str) -> bool:
        """发送推送"""
        payload = {
            'token': self.token,
            'title': title,
            'content': content,
            'template': 'markdown',  # 使用 Markdown 模板
        }
        
        if self.topic:
            payload['topic'] = self.topic
        
        try:
            response = requests.post(self.API_URL, json=payload, timeout=10)
            result = response.json()
            
            if result.get('code') == 200:
                logger.info(f"PushPlus 推送成功: {title}")
                return True
            else:
                logger.warning(f"PushPlus 推送失败: {result.get('msg')}")
                return False
                
        except Exception as e:
            logger.error(f"PushPlus 推送异常: {e}")
            return False


class ServerChanAlert(AlertServiceBase):
    """Server酱 微信推送
    
    官网: https://sct.ftqq.com/
    免费版每天限5条
    
    Examples
    --------
    >>> alert = ServerChanAlert(key='your_sendkey')
    >>> alert.send('测试标题', '测试内容')
    """
    
    API_URL = 'https://sctapi.ftqq.com/{key}.send'
    
    def __init__(self, key: str):
        """
        Parameters
        ----------
        key : str
            Server酱 SendKey
        """
        if not HAS_REQUESTS:
            raise ImportError("需要安装 requests: pip install requests")
        
        self.key = key
    
    def send(self, title: str, content: str) -> bool:
        """发送推送"""
        url = self.API_URL.format(key=self.key)
        payload = {
            'title': title,
            'desp': content,  # Markdown 格式内容
        }
        
        try:
            response = requests.post(url, data=payload, timeout=10)
            result = response.json()
            
            if result.get('code') == 0:
                logger.info(f"Server酱 推送成功: {title}")
                return True
            else:
                logger.warning(f"Server酱 推送失败: {result.get('message')}")
                return False
                
        except Exception as e:
            logger.error(f"Server酱 推送异常: {e}")
            return False


class EmailAlert(AlertServiceBase):
    """邮件提醒
    
    支持 QQ邮箱、163邮箱、Gmail 等
    
    Examples
    --------
    >>> alert = EmailAlert(
    ...     smtp_server='smtp.qq.com',
    ...     smtp_port=465,
    ...     user='your_email@qq.com',
    ...     password='your_auth_code',  # QQ邮箱使用授权码
    ...     to_addrs=['recipient@example.com']
    ... )
    >>> alert.send('测试标题', '测试内容')
    """
    
    def __init__(
        self,
        smtp_server: str,
        smtp_port: int,
        user: str,
        password: str,
        to_addrs: List[str],
        use_ssl: bool = True,
    ):
        """
        Parameters
        ----------
        smtp_server : str
            SMTP 服务器地址
        smtp_port : int
            SMTP 端口
        user : str
            发件人邮箱
        password : str
            邮箱密码/授权码
        to_addrs : List[str]
            收件人邮箱列表
        use_ssl : bool
            是否使用 SSL
        """
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.user = user
        self.password = password
        self.to_addrs = to_addrs
        self.use_ssl = use_ssl
    
    def send(self, title: str, content: str) -> bool:
        """发送邮件"""
        try:
            # 创建邮件
            msg = MIMEMultipart('alternative')
            msg['Subject'] = title
            msg['From'] = self.user
            msg['To'] = ', '.join(self.to_addrs)
            
            # 将 Markdown 转换为 HTML（简单处理）
            html_content = self._markdown_to_html(content)
            
            # 添加纯文本和 HTML 版本
            msg.attach(MIMEText(content, 'plain', 'utf-8'))
            msg.attach(MIMEText(html_content, 'html', 'utf-8'))
            
            # 发送邮件
            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, timeout=10)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=10)
                server.starttls()
            
            server.login(self.user, self.password)
            server.sendmail(self.user, self.to_addrs, msg.as_string())
            server.quit()
            
            logger.info(f"邮件发送成功: {title}")
            return True
            
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")
            return False
    
    def _markdown_to_html(self, markdown_text: str) -> str:
        """简单的 Markdown 转 HTML"""
        html = markdown_text
        
        # 标题
        html = html.replace('## ', '<h2>').replace('\n', '</h2>\n', 1) if '## ' in html else html
        
        # 粗体
        import re
        html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
        
        # 列表
        html = re.sub(r'^- (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)
        
        # 分隔线
        html = html.replace('---', '<hr>')
        
        # 换行
        html = html.replace('\n', '<br>\n')
        
        return f'<html><body>{html}</body></html>'


class DingTalkAlert(AlertServiceBase):
    """钉钉机器人提醒
    
    官方文档: https://open.dingtalk.com/document/robots/custom-robot-access
    
    Examples
    --------
    >>> alert = DingTalkAlert(
    ...     webhook='https://oapi.dingtalk.com/robot/send?access_token=xxx',
    ...     secret='SECxxx'  # 可选，加签密钥
    ... )
    >>> alert.send('测试标题', '测试内容')
    """
    
    def __init__(self, webhook: str, secret: str = ''):
        """
        Parameters
        ----------
        webhook : str
            Webhook 地址
        secret : str, optional
            加签密钥
        """
        if not HAS_REQUESTS:
            raise ImportError("需要安装 requests: pip install requests")
        
        self.webhook = webhook
        self.secret = secret
    
    def _get_sign_url(self) -> str:
        """获取带签名的 URL"""
        if not self.secret:
            return self.webhook
        
        timestamp = str(round(time.time() * 1000))
        secret_enc = self.secret.encode('utf-8')
        string_to_sign = f'{timestamp}\n{self.secret}'
        string_to_sign_enc = string_to_sign.encode('utf-8')
        hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
        sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
        
        return f"{self.webhook}&timestamp={timestamp}&sign={sign}"
    
    def send(self, title: str, content: str) -> bool:
        """发送钉钉消息"""
        url = self._get_sign_url()
        
        payload = {
            'msgtype': 'markdown',
            'markdown': {
                'title': title,
                'text': content,
            }
        }
        
        try:
            headers = {'Content-Type': 'application/json'}
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"钉钉推送成功: {title}")
                return True
            else:
                logger.warning(f"钉钉推送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"钉钉推送异常: {e}")
            return False


class WeChatWorkAlert(AlertServiceBase):
    """企业微信机器人提醒
    
    官方文档: https://developer.work.weixin.qq.com/document/path/91770
    
    Examples
    --------
    >>> alert = WeChatWorkAlert(
    ...     webhook='https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx'
    ... )
    >>> alert.send('测试标题', '测试内容')
    """
    
    def __init__(self, webhook: str):
        """
        Parameters
        ----------
        webhook : str
            Webhook 地址
        """
        if not HAS_REQUESTS:
            raise ImportError("需要安装 requests: pip install requests")
        
        self.webhook = webhook
    
    def send(self, title: str, content: str) -> bool:
        """发送企业微信消息"""
        payload = {
            'msgtype': 'markdown',
            'markdown': {
                'content': f"### {title}\n\n{content}",
            }
        }
        
        try:
            headers = {'Content-Type': 'application/json'}
            response = requests.post(self.webhook, json=payload, headers=headers, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"企业微信推送成功: {title}")
                return True
            else:
                logger.warning(f"企业微信推送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"企业微信推送异常: {e}")
            return False


class CompositeAlert(AlertServiceBase):
    """组合提醒服务
    
    同时通过多个渠道发送提醒
    
    Examples
    --------
    >>> alert = CompositeAlert([
    ...     PushPlusAlert(token='xxx'),
    ...     EmailAlert(...),
    ... ])
    >>> alert.send('测试标题', '测试内容')
    """
    
    def __init__(self, services: List[AlertServiceBase]):
        """
        Parameters
        ----------
        services : List[AlertServiceBase]
            提醒服务列表
        """
        self.services = services
    
    def send(self, title: str, content: str) -> bool:
        """发送到所有渠道"""
        success_count = 0
        
        for service in self.services:
            try:
                if service.send(title, content):
                    success_count += 1
            except Exception as e:
                logger.error(f"{type(service).__name__} 发送失败: {e}")
        
        return success_count > 0
    
    def add_service(self, service: AlertServiceBase):
        """添加服务"""
        self.services.append(service)


class AlertService:
    """统一的提醒服务接口
    
    自动根据配置创建可用的提醒服务
    
    Examples
    --------
    >>> config = AlertConfig(pushplus_token='xxx')
    >>> service = AlertService(config)
    >>> service.send_signal(signal)
    """
    
    def __init__(self, config: AlertConfig = None):
        """
        Parameters
        ----------
        config : AlertConfig, optional
            配置，如果为 None 则从环境变量加载
        """
        self.config = config or AlertConfig.from_env()
        self._services: List[AlertServiceBase] = []
        self._init_services()
    
    def _init_services(self):
        """初始化可用的服务"""
        # PushPlus
        if self.config.pushplus_token:
            try:
                self._services.append(
                    PushPlusAlert(self.config.pushplus_token, self.config.pushplus_topic)
                )
            except Exception as e:
                logger.warning(f"PushPlus 初始化失败: {e}")
        
        # Server酱
        if self.config.serverchan_key:
            try:
                self._services.append(
                    ServerChanAlert(self.config.serverchan_key)
                )
            except Exception as e:
                logger.warning(f"Server酱 初始化失败: {e}")
        
        # 邮件
        if self.config.smtp_user and self.config.smtp_password and self.config.email_to:
            try:
                self._services.append(
                    EmailAlert(
                        smtp_server=self.config.smtp_server,
                        smtp_port=self.config.smtp_port,
                        user=self.config.smtp_user,
                        password=self.config.smtp_password,
                        to_addrs=self.config.email_to,
                    )
                )
            except Exception as e:
                logger.warning(f"Email 初始化失败: {e}")
        
        # 钉钉
        if self.config.dingtalk_webhook:
            try:
                self._services.append(
                    DingTalkAlert(self.config.dingtalk_webhook, self.config.dingtalk_secret)
                )
            except Exception as e:
                logger.warning(f"DingTalk 初始化失败: {e}")
        
        # 企业微信
        if self.config.wechat_work_webhook:
            try:
                self._services.append(
                    WeChatWorkAlert(self.config.wechat_work_webhook)
                )
            except Exception as e:
                logger.warning(f"WeChatWork 初始化失败: {e}")
        
        if not self._services:
            logger.warning("没有配置任何提醒服务")
    
    @property
    def available_services(self) -> List[str]:
        """获取可用的服务列表"""
        return [type(s).__name__ for s in self._services]
    
    def send(self, title: str, content: str) -> bool:
        """发送提醒"""
        if not self._services:
            logger.warning("没有可用的提醒服务")
            return False
        
        success_count = 0
        for service in self._services:
            try:
                if service.send(title, content):
                    success_count += 1
            except Exception as e:
                logger.error(f"{type(service).__name__} 发送失败: {e}")
        
        return success_count > 0
    
    def send_signal(self, signal: DailySignal) -> bool:
        """发送信号提醒"""
        if not self._services:
            logger.warning("没有可用的提醒服务")
            return False
        
        success_count = 0
        for service in self._services:
            try:
                if service.send_signal(signal):
                    success_count += 1
            except Exception as e:
                logger.error(f"{type(service).__name__} 发送失败: {e}")
        
        return success_count > 0
    
    def test(self) -> Dict[str, bool]:
        """测试所有服务
        
        Returns
        -------
        Dict[str, bool]
            服务名称到测试结果的映射
        """
        results = {}
        
        for service in self._services:
            name = type(service).__name__
            try:
                success = service.send(
                    "🔔 测试消息",
                    "这是一条测试消息，请忽略。\n\n生成时间: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                )
                results[name] = success
            except Exception as e:
                logger.error(f"{name} 测试失败: {e}")
                results[name] = False
        
        return results


def create_alert_service(
    pushplus_token: str = None,
    serverchan_key: str = None,
    email_config: Dict = None,
    dingtalk_webhook: str = None,
    wechat_work_webhook: str = None,
) -> AlertService:
    """便捷函数：创建提醒服务
    
    Parameters
    ----------
    pushplus_token : str, optional
        PushPlus Token
    serverchan_key : str, optional
        Server酱 Key
    email_config : Dict, optional
        邮件配置 {'smtp_server', 'smtp_port', 'user', 'password', 'to'}
    dingtalk_webhook : str, optional
        钉钉 Webhook
    wechat_work_webhook : str, optional
        企业微信 Webhook
    
    Returns
    -------
    AlertService
    
    Examples
    --------
    >>> service = create_alert_service(pushplus_token='your_token')
    >>> service.send('标题', '内容')
    """
    config = AlertConfig(
        pushplus_token=pushplus_token or '',
        serverchan_key=serverchan_key or '',
        dingtalk_webhook=dingtalk_webhook or '',
        wechat_work_webhook=wechat_work_webhook or '',
    )
    
    if email_config:
        config.smtp_server = email_config.get('smtp_server', 'smtp.qq.com')
        config.smtp_port = email_config.get('smtp_port', 465)
        config.smtp_user = email_config.get('user', '')
        config.smtp_password = email_config.get('password', '')
        config.email_to = email_config.get('to', [])
    
    return AlertService(config)


# ============ 定时任务集成 ============

class ScheduledAlertRunner:
    """定时提醒运行器
    
    集成 schedule 库实现定时发送信号
    
    Examples
    --------
    >>> from quantlab.strategy_lab.signal_service import DailySignalService
    >>> from quantlab.strategy_lab.signal_service.alert import ScheduledAlertRunner
    >>> 
    >>> runner = ScheduledAlertRunner(
    ...     signal_service=signal_service,
    ...     alert_service=alert_service,
    ...     schedule_time='18:00'
    ... )
    >>> runner.start()
    """
    
    def __init__(
        self,
        signal_service,
        alert_service: AlertService,
        schedule_time: str = '18:00',
    ):
        """
        Parameters
        ----------
        signal_service : DailySignalService
            信号生成服务
        alert_service : AlertService
            提醒服务
        schedule_time : str
            每日执行时间（HH:MM 格式）
        """
        self.signal_service = signal_service
        self.alert_service = alert_service
        self.schedule_time = schedule_time
        self._running = False
    
    def _job(self):
        """定时任务"""
        try:
            logger.info("开始生成信号...")
            signal = self.signal_service.generate()
            self.signal_service.save(signal)
            
            logger.info("发送提醒...")
            self.alert_service.send_signal(signal)
            
            logger.info("定时任务完成")
            
        except Exception as e:
            logger.error(f"任务执行失败: {e}")
            # 发送错误提醒
            self.alert_service.send(
                "⚠️ 信号生成失败",
                f"错误信息: {str(e)}\n\n时间: {datetime.now()}"
            )
    
    def run_once(self):
        """手动执行一次"""
        self._job()
    
    def start(self):
        """启动定时任务
        
        注意：需要安装 schedule 库
        pip install schedule
        """
        try:
            import schedule
        except ImportError:
            raise ImportError("需要安装 schedule: pip install schedule")
        
        # 设置定时任务
        schedule.every().day.at(self.schedule_time).do(self._job)
        
        logger.info(f"定时任务已启动，每日 {self.schedule_time} 执行")
        logger.info("按 Ctrl+C 停止")
        
        self._running = True
        while self._running:
            schedule.run_pending()
            time.sleep(60)  # 每分钟检查一次
    
    def stop(self):
        """停止定时任务"""
        self._running = False
        logger.info("定时任务已停止")
