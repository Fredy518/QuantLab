"""
Hikyuu 数据提供者 - 回测侧数据访问

从 hikyuu store 只读访问行情数据和交易日历。
支持分钟级（>= 5 分钟）和日线级 K 线数据。
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Any

import pandas as pd

from .interface import BacktestDataProvider

logger = logging.getLogger(__name__)

# 导入 hikyuu（如果未安装则直接抛出 ImportError，不吞掉异常）
# 这样调用者可以明确区分"模块不可用"和"模块可用但数据不存在"
import hikyuu as hku
from hikyuu import Stock, KData, Query, Datetime, DatetimeList


_HKYUU_INITIALIZED: bool = False
_HKYUU_INITIALIZED_STORE_PATH: Optional[Path] = None


# hikyuu 的 K 线周期类型以 KQuery 常量表示。这里允许字符串入参，并映射到官方常量。
# 参考：hikyuu 文档 KQuery 静态成员（MIN/MIN5/MIN15/MIN30/MIN60/HOUR2/DAY/WEEK/...）
_KTYPE_NAME_TO_HKU = {
    # minute-level (1m MIN intentionally not supported)
    "MIN5": Query.MIN5,
    "MIN15": Query.MIN15,
    "MIN30": Query.MIN30,
    "MIN60": Query.MIN60,
    # common alias: historically some code used "HOUR" to indicate 1h bars
    "HOUR": Query.MIN60,
    # day-level
    "DAY": Query.DAY,
    "WEEK": Query.WEEK,
    "MONTH": Query.MONTH,
    "QUARTER": Query.QUARTER,
    "YEAR": Query.YEAR,
}


def _normalize_ktype(ktype: object) -> int:
    """Normalize user-provided ktype into hikyuu KQuery constant."""
    if isinstance(ktype, int):
        # assume caller provided a hikyuu KQuery constant
        return ktype
    if isinstance(ktype, str):
        key = ktype.strip().upper()
        if key in _KTYPE_NAME_TO_HKU:
            return _KTYPE_NAME_TO_HKU[key]
        raise ValueError(
            f"不支持的 K 线类型: {ktype}。支持的类型: {sorted(_KTYPE_NAME_TO_HKU.keys())}"
        )
    raise ValueError(f"不支持的 K 线类型: {ktype!r}（类型: {type(ktype).__name__}）")


def _ensure_hikyuu_initialized(store_path: Path) -> None:
    """确保 hikyuu 已完成初始化（加载配置、StockManager、驱动等）。

    说明：根据官方文档，交互式入口 `hikyuu.interactive` 会依赖 `load_hikyuu()`
    完成完整初始化。若只 `import hikyuu` 但未执行初始化，后续访问底层 C++
    对象可能处于未就绪状态，在 Windows 上更容易表现为进程级崩溃。

    这里采取策略：
    - 优先使用 `load_hikyuu()`（官方文档推荐）
    - 通过环境变量 `HIKYUU_DATA_DIR` 指定 store 目录
    - 若初始化失败，直接抛错（不要吞掉异常继续运行）
    """
    global _HKYUU_INITIALIZED, _HKYUU_INITIALIZED_STORE_PATH

    # hikyuu 的初始化是进程级的，但其 `load_hikyuu()` 允许在同一进程中多次调用，
    # 并可通过环境变量 `HIKYUU_DATA_DIR` 切换 store 目录。
    #
    # 这里做一次轻量的幂等控制：
    # - 已初始化且 store_path 未变化：直接返回
    # - 已初始化但 store_path 变化：尝试重新加载（不直接报错）
    if _HKYUU_INITIALIZED and _HKYUU_INITIALIZED_STORE_PATH == store_path:
        return

    if _HKYUU_INITIALIZED and _HKYUU_INITIALIZED_STORE_PATH is not None and _HKYUU_INITIALIZED_STORE_PATH != store_path:
        logger.info(
            "检测到 hikyuu store_path 变更，尝试重新加载。"
            f" current={_HKYUU_INITIALIZED_STORE_PATH}, requested={store_path}"
        )

    os.environ["HIKYUU_DATA_DIR"] = str(store_path)

    init_error: Exception | None = None
    try:
        if hasattr(hku, "load_hikyuu"):
            hku.load_hikyuu()
        elif hasattr(hku, "init_hikyuu"):
            hku.init_hikyuu(str(store_path))
        else:
            raise RuntimeError("hikyuu 未提供 load_hikyuu/init_hikyuu 初始化入口")

        _HKYUU_INITIALIZED = True
        _HKYUU_INITIALIZED_STORE_PATH = store_path
        logger.info(f"hikyuu 初始化成功: store_path={store_path}")
        return
    except Exception as e:
        init_error = e

    raise RuntimeError(
        "hikyuu 初始化失败。建议优先使用 `from hikyuu.interactive import *` 或调用 `hikyuu.load_hikyuu()`，"
        "并确认 HIKYUU_DATA_DIR / 配置文件指向正确的 store 目录。"
    ) from init_error


class HikyuuProvider(BacktestDataProvider):
    """
    hikyuu store 数据提供者（回测侧，只读）

    从 hikyuu store 只读访问行情数据和交易日历，支持分钟级（>= 5 分钟）和日线级数据。

    设计说明：
    - 优先提供 hikyuu 原生对象（KData/Indicator）以保持最佳性能
    - 支持分钟级K线数据，适用于高频策略研究和日内分析
    - 可选提供 DataFrame 转换方法用于研究侧
    - 严格只读模式，防止意外修改 hikyuu store

    需求: 1.2, 1.3

    示例:
        >>> provider = HikyuuProvider(store_path="/path/to/hikyuu/store")
        >>> # 获取日线数据
        >>> kdata_daily = provider.get_kdata("000001.SZ", datetime(2020, 1, 1), datetime(2020, 12, 31))
        >>> # 获取 5 分钟线数据
        >>> kdata_5min = provider.get_kdata("000001.SZ", datetime(2020, 1, 1), datetime(2020, 12, 31), ktype="MIN5")
        >>> # 获取分钟级 DataFrame（>= 5 分钟）
        >>> df_5min = provider.get_bars_as_dataframe(["000001.SZ"], start, end, frequency="5m")
        >>> calendar = provider.get_calendar(datetime(2020, 1, 1), datetime(2020, 12, 31))
    """
    
    def __init__(self, store_path: Optional[str] = None):
        """
        初始化 HikyuuProvider
        
        参数:
            store_path: hikyuu store 路径。若不传入，则从环境变量 `HIKYUU_DATA_DIR` 读取。
                       为避免“静默使用默认路径”导致的误配置，不再提供硬编码默认值。
            
        异常:
            ImportError: 如果 hikyuu 未安装
            FileNotFoundError: 如果 store_path 不存在
            PermissionError: 如果 store_path 不可读
        """
        # 如果未指定 store_path，从环境变量读取
        if store_path is None:
            store_path = os.environ.get("HIKYUU_DATA_DIR")
            if not store_path:
                raise ValueError(
                    "未指定 hikyuu store_path。请显式传入 `store_path=...`，"
                    "或设置环境变量 `HIKYUU_DATA_DIR` 指向 hikyuu store 目录。"
                )
        
        self.store_path = Path(store_path)
        
        # 检查路径是否存在
        if not self.store_path.exists():
            raise FileNotFoundError(
                f"hikyuu store path does not exist: {self.store_path}"
            )
        
        # 检查路径是否可读
        if not os.access(self.store_path, os.R_OK):
            raise PermissionError(
                f"hikyuu store path is not readable: {self.store_path}"
            )
        
        # 初始化 hikyuu（失败则直接报错，不要吞掉异常）
        _ensure_hikyuu_initialized(self.store_path)
        
        # 确保只读访问
        self._ensure_readonly()
        
        logger.info(f"HikyuuProvider 初始化成功，store_path={self.store_path}")
    
    def _ensure_readonly(self):
        """
        确保只读访问，尝试写入时报错
        
        实现策略：
        1. 检查 store_path 是否可写
        2. 如果可写，发出警告（可能是开发环境）
        3. 在尝试写入时捕获异常并报错
        
        注意：此方法仅作为防护措施，不能完全阻止写入。
        真正的只读保护应该由操作系统文件权限提供。
        """
        # 检查目录是否可写
        if os.access(self.store_path, os.W_OK):
            logger.warning(
                f"hikyuu store path is writable: {self.store_path}. "
                f"This may lead to accidental data corruption. "
                f"It is recommended to set the directory as read-only."
            )
        
        # 记录只读模式已启用
        logger.debug("HikyuuProvider 只读模式已启用")
    
    def get_kdata(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        ktype: str = "DAY"
    ) -> KData:
        """
        获取 hikyuu 原生 KData 对象（回测侧优先使用）
        
        此方法返回 hikyuu 原生 KData 对象，性能最优，推荐在回测中使用。
        
        参数:
            symbol: 股票代码，例如 '000001.SZ' 或 'SZ000001'
            start_date: 开始日期
            end_date: 结束日期
            ktype: K 线类型，默认为 'DAY'（日线）
                   支持的类型：
                   - 分钟级别: 'MIN5', 'MIN15', 'MIN30', 'MIN60'（'HOUR' 作为 60 分钟别名）
                   - 日线级别: 'DAY', 'WEEK', 'MONTH', 'QUARTER', 'YEAR'
            
        返回:
            hikyuu KData 对象
            
        异常:
            ValueError: 如果参数无效
            RuntimeError: 如果无法获取数据
            
        示例:
            >>> provider = HikyuuProvider()
            >>> kdata = provider.get_kdata(
            ...     "000001.SZ",
            ...     datetime(2020, 1, 1),
            ...     datetime(2020, 12, 31)
            ... )
            >>> print(len(kdata))  # K 线数量
        """
        if not symbol:
            raise ValueError("symbol 不能为空")
        
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        
        # 规范化/校验 ktype（同时支持字符串与 hikyuu KQuery 常量）
        ktype_hku = _normalize_ktype(ktype)
        
        try:
            # 获取 StockManager（优先使用全局 sm，行为与交互式入口一致）
            sm = getattr(hku, "sm", None) or hku.StockManager.instance()
            
            # 规范化 symbol 格式（支持 '000001.SZ' 和 'SZ000001' 两种格式）
            if '.' in symbol:
                # 格式：000001.SZ -> SZ000001
                code, market = symbol.split('.')
                normalized_symbol = f"{market}{code}"
            else:
                normalized_symbol = symbol
            
            # 获取股票对象
            stock = sm.get_stock(normalized_symbol)
            
            # 检查股票对象是否有效
            if stock is None or not stock.valid:
                raise RuntimeError(f"无法获取股票数据: {symbol} (normalized: {normalized_symbol})")
            
            # 转换日期为 hikyuu Datetime
            start_hku = Datetime(start_date.year, start_date.month, start_date.day)
            end_hku = Datetime(end_date.year, end_date.month, end_date.day)
            
            # 构建查询条件
            query = Query(start_hku, end_hku, ktype=ktype_hku)
            
            # 获取 K 线数据
            kdata = stock.get_kdata(query)
            
            if kdata.empty():
                logger.warning(
                    f"未获取到 K 线数据: symbol={symbol}, "
                    f"date_range=[{start_date}, {end_date}], ktype={ktype}"
                )
            else:
                logger.info(
                    f"成功获取 K 线数据: symbol={symbol}, "
                    f"count={len(kdata)}, ktype={ktype}"
                )
            
            return kdata
            
        except Exception as e:
            logger.error(
                f"获取 K 线数据失败: symbol={symbol}, "
                f"date_range=[{start_date}, {end_date}], error={e}"
            )
            raise RuntimeError(
                f"Failed to get KData for {symbol}: {e}"
            ) from e
    
    def get_indicator(
        self,
        symbol: str,
        indicator_name: str,
        *args,
        **kwargs
    ) -> Any:
        """
        获取 hikyuu 原生 Indicator 对象

        注意：此方法主要用于研究探索。在生产环境中，建议直接使用
        hikyuu 的指标函数（如 MA(), MACD() 等）或预计算的指标数据。

        参数:
            symbol: 股票代码，例如 '000001.SZ'
            indicator_name: 指标名称，例如 'MA', 'MACD', 'RSI'
            *args: 指标参数
            **kwargs: 指标关键字参数

        返回:
            hikyuu Indicator 对象

        异常:
            ValueError: 如果参数无效
            RuntimeError: 如果无法获取指标

        示例:
            >>> provider = HikyuuProvider()
            >>> ma = provider.get_indicator("000001.SZ", "MA", 20)  # 20日均线
            >>> macd = provider.get_indicator("000001.SZ", "MACD")  # MACD指标
        """
        """
        获取 hikyuu 原生 Indicator 对象
        
        此方法返回 hikyuu 原生 Indicator 对象，用于技术指标计算。
        
        参数:
            symbol: 股票代码，例如 '000001.SZ'
            indicator_name: 指标名称，例如 'MA', 'MACD'
            *args: 指标参数
            **kwargs: 指标关键字参数
            
        返回:
            hikyuu Indicator 对象
            
        异常:
            ValueError: 如果参数无效
            RuntimeError: 如果无法获取指标
            
        示例:
            >>> provider = HikyuuProvider()
            >>> ma = provider.get_indicator("000001.SZ", "MA", 20)
        """
        if not symbol:
            raise ValueError("symbol 不能为空")
        
        if not indicator_name:
            raise ValueError("indicator_name 不能为空")
        
        try:
            # 获取 StockManager（优先使用全局 sm，行为与交互式入口一致）
            sm = getattr(hku, "sm", None) or hku.StockManager.instance()

            # 规范化 symbol 格式
            if '.' in symbol:
                code, market = symbol.split('.')
                normalized_symbol = f"{market}{code}"
            else:
                normalized_symbol = symbol

            # 获取股票对象
            stock = sm.get_stock(normalized_symbol)

            if stock is None or not stock.valid:
                raise RuntimeError(f"无法获取股票数据: {symbol} (normalized: {normalized_symbol})")
            
            # 获取指标
            # hikyuu 中指标通常通过专门的函数获取，如 MA(), MACD() 等
            # 这里提供一个通用的接口，但可能需要根据具体指标调整
            try:
                # 尝试使用 hikyuu 的指标函数
                indicator_func = getattr(hku, indicator_name, None)
                if indicator_func is None:
                    raise AttributeError(f"未知的指标名称: {indicator_name}")

                indicator = indicator_func(*args, **kwargs)
            except AttributeError:
                # 如果找不到对应的指标函数，尝试通用构造
                indicator = hku.Indicator(indicator_name, *args, **kwargs)
            
            logger.info(
                f"成功获取指标: symbol={symbol}, "
                f"indicator={indicator_name}, args={args}"
            )
            
            return indicator
            
        except Exception as e:
            logger.error(
                f"获取指标失败: symbol={symbol}, "
                f"indicator={indicator_name}, error={e}"
            )
            raise RuntimeError(
                f"Failed to get indicator {indicator_name} for {symbol}: {e}"
            ) from e
    
    def get_calendar(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[datetime]:
        """
        从 hikyuu 获取交易日历
        
        参数:
            start_date: 开始日期
            end_date: 结束日期
            
        返回:
            交易日期列表，按升序排列，类型为 datetime
            
        异常:
            ValueError: 如果参数无效
            RuntimeError: 如果无法获取日历
            
        示例:
            >>> provider = HikyuuProvider()
            >>> calendar = provider.get_calendar(
            ...     datetime(2020, 1, 1),
            ...     datetime(2020, 12, 31)
            ... )
            >>> print(len(calendar))  # 交易日数量
        """
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        
        try:
            # 获取 StockManager 实例（优先使用 hku.sm，这与交互式入口一致）
            if hasattr(hku, "sm"):
                sm = hku.sm
            else:
                sm = hku.StockManager.instance()

            # 转换日期为 hikyuu Datetime
            start_hku = Datetime(start_date.year, start_date.month, start_date.day)
            end_hku = Datetime(end_date.year, end_date.month, end_date.day)

            # 构建查询条件
            query = Query(start_hku, end_hku)

            # 获取交易日历
            calendar_list = sm.get_trading_calendar(query, "SH")
            
            if not calendar_list:
                logger.warning(
                    f"未获取到交易日历: date_range=[{start_date}, {end_date}]"
                )
                return []
            
            # 转换 hikyuu Datetime 列表为 Python datetime 列表
            calendar = []
            for dt in calendar_list:
                py_datetime = datetime(dt.year, dt.month, dt.day)
                calendar.append(py_datetime)
            
            logger.info(
                f"成功获取交易日历: {len(calendar)} 个交易日, "
                f"date_range=[{start_date}, {end_date}]"
            )
            
            return calendar
            
        except Exception as e:
            logger.error(
                f"获取交易日历失败: date_range=[{start_date}, {end_date}], error={e}"
            )
            raise RuntimeError(
                f"Failed to get calendar: {e}"
            ) from e
    
    def get_bars_as_dataframe(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        frequency: str = "1d"
    ) -> pd.DataFrame:
        """
        获取行情并转换为 DataFrame（研究侧使用）
        
        此方法将 hikyuu 原生 KData 转换为 pandas DataFrame。
        
        注意：此方法会有转换开销，回测侧应优先使用 get_kdata()。
        
        参数:
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            frequency: 频率，默认为 '1d'（日线）
                     支持的频率: '5m', '15m', '30m', '60m', '1h', '1d'
            
        返回:
            MultiIndex DataFrame，索引为 (date, symbol)，包含 OHLCV 列
            列名约定: open, high, low, close, volume, amount
            
        异常:
            ValueError: 如果参数无效
            RuntimeError: 如果无法获取数据
            
        示例:
            >>> provider = HikyuuProvider()
            >>> df = provider.get_bars_as_dataframe(
            ...     ["000001.SZ", "600000.SH"],
            ...     datetime(2020, 1, 1),
            ...     datetime(2020, 12, 31)
            ... )
            >>> print(df.head())
        """
        if not symbols:
            raise ValueError("symbols 列表不能为空")
        
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        
        # 支持的频率映射到K线类型
        freq_to_ktype = {
            '5m': 'MIN5', '15m': 'MIN15',
            '30m': 'MIN30', '60m': 'MIN60', '1h': 'MIN60',
            '1d': 'DAY'
        }

        if frequency not in freq_to_ktype:
            raise ValueError(
                f"不支持的频率 {frequency}。"
                f"支持的频率: {list(freq_to_ktype.keys())}"
            )
        
        try:
            # 收集所有股票的数据
            data_list = []
            
            for symbol in symbols:
                try:
                    # 获取 KData，使用对应的K线类型
                    ktype = freq_to_ktype[frequency]
                    kdata = self.get_kdata(symbol, start_date, end_date, ktype)
                    
                    if kdata.empty():
                        logger.warning(f"未获取到 {symbol} 的数据")
                        continue
                    
                    # 转换为 DataFrame
                    for i in range(len(kdata)):
                        record = kdata[i]
                        dt = record.datetime
                        # 对于分钟级数据，包含时分秒；对于日线级别，只用日期
                        if frequency in ['5m', '15m', '30m', '60m', '1h']:
                            py_datetime = datetime(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
                        else:
                            py_datetime = datetime(dt.year, dt.month, dt.day)

                        data_list.append({
                            'date': py_datetime,
                            'symbol': symbol,
                            'open': record.open,
                            'high': record.high,
                            'low': record.low,
                            'close': record.close,
                            'volume': record.volume,
                            'amount': record.amount if hasattr(record, 'amount') else 0,
                        })
                
                except Exception as e:
                    logger.warning(f"获取 {symbol} 数据失败: {e}")
                    continue
            
            if not data_list:
                logger.warning(
                    f"未获取到任何数据: symbols={symbols}, "
                    f"date_range=[{start_date}, {end_date}]"
                )
                # 返回空 DataFrame，保持结构一致
                return pd.DataFrame(
                    columns=['open', 'high', 'low', 'close', 'volume', 'amount']
                )
            
            # 转换为 DataFrame
            df = pd.DataFrame(data_list)
            
            # 设置 MultiIndex (date, symbol)
            df = df.set_index(['date', 'symbol'])
            
            # 确保数值列的数据类型正确
            numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            
            logger.info(
                f"成功转换行情数据为 DataFrame: {len(df)} 行, "
                f"symbols={len(symbols)}, date_range=[{start_date}, {end_date}]"
            )
            
            return df
            
        except Exception as e:
            logger.error(
                f"转换行情数据失败: symbols={symbols}, "
                f"date_range=[{start_date}, {end_date}], error={e}"
            )
            raise RuntimeError(
                f"Failed to convert bars to DataFrame: {e}"
            ) from e
