"""
qlib PostgreSQL 数据提供者 - 快速模式

直连 alphadb，为 qlib 提供实时数据访问。
适合小规模试错和调参，性能较低但灵活性高。

需求: 2.1
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Union

import pandas as pd
import numpy as np

try:
    from qlib.data import BaseProvider
except ImportError:
    BaseProvider = object  # type: ignore[assignment]
    _HAS_QLIB = False
else:
    _HAS_QLIB = True

from quantlab.data.providers import PostgresRawProvider

logger = logging.getLogger(__name__)


class QlibPostgresProvider(BaseProvider):
    """
    qlib PostgreSQL 数据提供者（快速模式）
    
    直连 alphadb，为 qlib 提供实时数据访问。
    
    设计说明：
    - 快速模式：直连 alphadb，适合小规模试错和调参
    - 灵活性高：可实时访问最新数据，无需预先物化
    - 性能较低：每次查询都需要访问数据库，不适合大规模回测
    
    与冻结模式对比：
    - 快速模式：实时、灵活、性能低
    - 冻结模式：高性能、可复现、需要预先物化
    
    需求: 2.1
    
    示例:
        >>> provider = QlibPostgresProvider()
        >>> # 获取日历
        >>> calendar = provider.calendar(start_time='2020-01-01', end_time='2020-12-31')
        >>> # 获取特征数据
        >>> features = provider.features(
        ...     instruments=['000001.SZ', '600000.SH'],
        ...     fields=['$open', '$close', '$volume'],
        ...     start_time='2020-01-01',
        ...     end_time='2020-12-31'
        ... )
    """
    
    def __init__(self, db_config: Optional[Dict[str, Any]] = None):
        """
        初始化 QlibPostgresProvider
        
        参数:
            db_config: 数据库配置字典，如果为 None 则使用默认配置
        """
        if not _HAS_QLIB:
            raise ImportError("请先安装 qlib: pip install qlib-ai")
        super().__init__()
        self.pg_provider = PostgresRawProvider(db_config)
        logger.info("QlibPostgresProvider 初始化成功（快速模式）")
    
    def calendar(
        self,
        start_time: Optional[Union[str, datetime]] = None,
        end_time: Optional[Union[str, datetime]] = None,
        freq: str = "day",
        future: bool = False
    ) -> List[pd.Timestamp]:
        """
        获取交易日历
        
        适配 qlib 日历接口，从 alphadb 读取交易日期。
        
        参数:
            start_time: 开始时间（字符串或 datetime）
            end_time: 结束时间（字符串或 datetime）
            freq: 频率（目前仅支持 'day'）
            future: 是否包含未来日期（暂不支持）
            
        返回:
            交易日期列表，类型为 pd.Timestamp
            
        异常:
            ValueError: 如果参数无效
            
        说明:
            - 仅支持日度频率（freq='day'）
            - 不支持未来日期（future=False）
            - 返回的日期为 pd.Timestamp 类型，与 qlib 兼容
        """
        # 参数验证
        if freq != "day":
            raise ValueError(f"快速模式仅支持日度频率，不支持 {freq}")
        
        if future:
            logger.warning("快速模式不支持未来日期，将忽略 future=True")
        
        # 转换时间格式
        start_dt = self._parse_datetime(start_time)
        end_dt = self._parse_datetime(end_time)
        
        if start_dt is None or end_dt is None:
            raise ValueError("start_time 和 end_time 不能为空")
        
        try:
            # 从 PostgresRawProvider 获取交易日历
            calendar = self.pg_provider.get_calendar(start_dt, end_dt)
            
            # 转换为 pd.Timestamp 列表（qlib 期望的格式）
            timestamps = [pd.Timestamp(d) for d in calendar]
            
            logger.info(
                f"成功获取交易日历: {len(timestamps)} 个交易日, "
                f"时间范围 [{start_dt.date()}, {end_dt.date()}]"
            )
            
            return timestamps
            
        except Exception as e:
            logger.error(f"获取交易日历失败: {e}")
            raise
    
    def features(
        self,
        instruments: Union[str, List[str]],
        fields: List[str],
        start_time: Optional[Union[str, datetime]] = None,
        end_time: Optional[Union[str, datetime]] = None,
        freq: str = "day",
        disk_cache: Optional[int] = None,
        inst_processors: Optional[List] = None,
    ) -> pd.DataFrame:
        """
        获取特征数据
        
        适配 qlib 特征接口，从 alphadb 读取行情数据并转换为 qlib 格式。
        
        参数:
            instruments: 证券代码或代码列表（例如 '000001.SZ' 或 ['000001.SZ', '600000.SH']）
            fields: 特征字段列表（例如 ['$open', '$close', '$volume']）
                   支持的字段：
                   - $open: 开盘价
                   - $high: 最高价
                   - $low: 最低价
                   - $close: 收盘价
                   - $volume: 成交量
                   - $amount: 成交额
            start_time: 开始时间（字符串或 datetime）
            end_time: 结束时间（字符串或 datetime）
            freq: 频率（目前仅支持 'day'）
            disk_cache: 磁盘缓存选项（暂不支持）
            inst_processors: 证券处理器列表（暂不支持）
            
        返回:
            MultiIndex DataFrame，索引为 (date, instrument)，列为指定的特征字段
            
        异常:
            ValueError: 如果参数无效
            
        说明:
            - 仅支持日度频率（freq='day'）
            - 字段名称需要以 '$' 开头（qlib 约定）
            - 返回的 DataFrame 索引为 (date, instrument)，与 qlib 兼容
            - 缺失数据会被填充为 NaN
        """
        # 参数验证
        if freq != "day":
            raise ValueError(f"快速模式仅支持日度频率，不支持 {freq}")
        
        # 转换证券代码为列表
        if isinstance(instruments, str):
            symbols = [instruments]
        else:
            symbols = list(instruments)
        
        if not symbols:
            raise ValueError("instruments 不能为空")
        
        # 转换时间格式
        start_dt = self._parse_datetime(start_time)
        end_dt = self._parse_datetime(end_time)
        
        if start_dt is None or end_dt is None:
            raise ValueError("start_time 和 end_time 不能为空")
        
        try:
            # 从 PostgresRawProvider 获取行情数据
            bars = self.pg_provider.get_bars(symbols, start_dt, end_dt, frequency="1d")
            
            if bars.empty:
                logger.warning(
                    f"未获取到行情数据: symbols={symbols}, "
                    f"时间范围 [{start_dt.date()}, {end_dt.date()}]"
                )
                # 返回空 DataFrame，保持 qlib 兼容性
                return pd.DataFrame()
            
            # 转换字段名称：qlib 格式 ($open) -> alphadb 格式 (open)
            qlib_fields = fields
            alphadb_fields = self._convert_field_names(fields)
            
            # 选择需要的列
            available_fields = [f for f in alphadb_fields if f in bars.columns]
            if not available_fields:
                raise ValueError(f"请求的字段在数据中不存在: {alphadb_fields}")
            
            result = bars[available_fields].copy()
            
            # 重命名列为 qlib 格式
            rename_map = {alphadb_fields[i]: qlib_fields[i] for i in range(len(alphadb_fields))}
            result = result.rename(columns=rename_map)
            
            # 重置索引，使其为 (date, instrument)
            result = result.reset_index()
            result = result.rename(columns={'trade_date': 'date', 'ts_code': 'instrument'})
            result = result.set_index(['date', 'instrument'])
            
            logger.info(
                f"成功获取特征数据: {len(result)} 行, "
                f"symbols={len(symbols)}, fields={len(available_fields)}, "
                f"时间范围 [{start_dt.date()}, {end_dt.date()}]"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"获取特征数据失败: {e}")
            raise
    
    def instruments(
        self,
        market: str = "all",
        filter_pipe: Optional[List] = None,
        start_time: Optional[Union[str, datetime]] = None,
        end_time: Optional[Union[str, datetime]] = None
    ) -> pd.DataFrame:
        """
        获取证券列表
        
        适配 qlib instruments 接口。
        
        注意：快速模式不支持此接口，建议使用冻结模式或手动指定证券列表。
        
        参数:
            market: 市场代码（暂不支持）
            filter_pipe: 过滤管道（暂不支持）
            start_time: 开始时间（暂不支持）
            end_time: 结束时间（暂不支持）
            
        返回:
            证券列表 DataFrame
            
        异常:
            NotImplementedError: 快速模式不支持此接口
        """
        raise NotImplementedError(
            "快速模式不支持 instruments 接口。"
            "建议使用冻结模式（QlibStoreBuilder）或手动指定证券列表。"
        )
    
    def list_instruments(
        self,
        instruments: Union[str, List[str]],
        start_time: Optional[Union[str, datetime]] = None,
        end_time: Optional[Union[str, datetime]] = None,
        freq: str = "day",
        as_list: bool = False
    ) -> Union[pd.DataFrame, List[str]]:
        """
        列出证券
        
        适配 qlib list_instruments 接口。
        
        注意：快速模式不支持此接口，建议使用冻结模式或手动指定证券列表。
        
        参数:
            instruments: 证券代码或列表
            start_time: 开始时间（暂不支持）
            end_time: 结束时间（暂不支持）
            freq: 频率（暂不支持）
            as_list: 是否返回列表格式
            
        返回:
            证券列表
            
        异常:
            NotImplementedError: 快速模式不支持此接口
        """
        raise NotImplementedError(
            "快速模式不支持 list_instruments 接口。"
            "建议使用冻结模式（QlibStoreBuilder）或手动指定证券列表。"
        )
    
    @staticmethod
    def _parse_datetime(dt: Optional[Union[str, datetime]]) -> Optional[datetime]:
        """
        解析日期时间参数
        
        支持多种格式：
        - datetime 对象：直接返回
        - 字符串：尝试解析为 'YYYY-MM-DD' 或 'YYYY-MM-DD HH:MM:SS'
        - None：返回 None
        
        参数:
            dt: 日期时间参数
            
        返回:
            datetime 对象或 None
            
        异常:
            ValueError: 如果字符串格式无效
        """
        if dt is None:
            return None
        
        if isinstance(dt, datetime):
            return dt
        
        if isinstance(dt, str):
            # 尝试多种格式
            formats = [
                '%Y-%m-%d',
                '%Y-%m-%d %H:%M:%S',
                '%Y/%m/%d',
                '%Y/%m/%d %H:%M:%S',
            ]
            
            for fmt in formats:
                try:
                    return datetime.strptime(dt, fmt)
                except ValueError:
                    continue
            
            raise ValueError(f"无法解析日期时间: {dt}")
        
        raise ValueError(f"不支持的日期时间类型: {type(dt)}")
    
    @staticmethod
    def _convert_field_names(qlib_fields: List[str]) -> List[str]:
        """
        转换 qlib 字段名称为 alphadb 字段名称
        
        qlib 约定字段名称以 '$' 开头，例如 '$open', '$close'。
        alphadb 中字段名称不带 '$'，例如 'open', 'close'。
        
        参数:
            qlib_fields: qlib 格式的字段列表
            
        返回:
            alphadb 格式的字段列表
            
        说明:
            - 支持的字段映射：
              - $open -> open
              - $high -> high
              - $low -> low
              - $close -> close
              - $volume -> volume
              - $amount -> amount
        """
        field_mapping = {
            '$open': 'open',
            '$high': 'high',
            '$low': 'low',
            '$close': 'close',
            '$volume': 'volume',
            '$amount': 'amount',
        }
        
        converted = []
        for field in qlib_fields:
            if field in field_mapping:
                converted.append(field_mapping[field])
            else:
                # 如果字段不在映射中，尝试去掉 '$' 前缀
                if field.startswith('$'):
                    converted.append(field[1:])
                else:
                    converted.append(field)
        
        return converted
