"""
PostgreSQL 数据提供者 - 研究侧数据访问

从 alphadb 读取行情数据、交易日历和复权因子。
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

import pandas as pd

from data_infra.connection import get_connection_manager, DatabaseQueryError
from .interface import ResearchDataProvider

logger = logging.getLogger(__name__)


class PostgresRawProvider(ResearchDataProvider):
    """
    alphadb 数据提供者（研究侧）
    
    从 PostgreSQL 数据库（alphadb）读取行情数据、交易日历和复权因子。
    返回标准化的 pandas DataFrame，便于研究和特征工程。
    
    需求: 1.1, 1.2
    
    示例:
        >>> provider = PostgresRawProvider()
        >>> bars = provider.get_bars(
        ...     symbols=['000001.SZ', '600000.SH'],
        ...     start_date=datetime(2020, 1, 1),
        ...     end_date=datetime(2020, 12, 31)
        ... )
        >>> calendar = provider.get_calendar(
        ...     start_date=datetime(2020, 1, 1),
        ...     end_date=datetime(2020, 12, 31)
        ... )
    """
    
    def __init__(self, db_config: Optional[Dict[str, Any]] = None):
        """
        初始化 PostgresRawProvider
        
        参数:
            db_config: 数据库配置字典，如果为 None 则使用默认配置
        """
        self.conn_manager = get_connection_manager(db_config)
        logger.info("PostgresRawProvider 初始化成功")
    
    def get_bars(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        frequency: str = "1d"
    ) -> pd.DataFrame:
        """
        获取基础行情数据（OHLCV）

        从 alphadb（tushare schema）读取基础 OHLCV 数据，不包含预计算指标。

        重要说明（边界与口径）：
        - 本方法面向**研究侧临时直连**使用，提供最小的 OHLCV 原语能力。
        - **不返回预计算技术指标**（如MACD、RSI等），这些应由 data_infra 重新计算以保证版本控制。
        - **不返回复权价格**，复权逻辑应在 data_infra 层统一处理。
        - 对于"研究常用的数据产品"，应由 data_infra 物化到 data/ 中消费。

        数据源路由（按优先级）：
        1. 股票：stock_daily（基础OHLCV）
        2. 基金：fund_daily（基础OHLCV）
        3. 国内指数：index_factor_pro（仅取OHLCV字段）
        4. 国际指数：index_global（基础OHLCV）

        注意：港股数据存在于tushare.hk_daily，但缺少复权因子表，暂时不支持。

        参数:
            symbols: 证券代码列表，例如 ['000001.SZ', '600000.SH', '000300.SH', 'SPX']
            start_date: 开始日期
            end_date: 结束日期
            frequency: 频率，目前仅支持 '1d'（日度）

        返回:
            MultiIndex DataFrame，索引为 (trade_date, ts_code)，包含以下列:
            - open: 开盘价
            - high: 最高价
            - low: 最低价
            - close: 收盘价
            - volume: 成交量
            - amount: 成交额

        异常:
            ValueError: 如果参数无效
            DatabaseQueryError: 如果数据库查询失败
        """
        if not symbols:
            raise ValueError("symbols 列表不能为空")

        if frequency != "1d":
            raise ValueError(f"暂不支持频率 {frequency}，仅支持 '1d'")

        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")

        # alphadb 中 trade_date 为 date 类型，直接用 date 参数更稳妥
        start_d = start_date.date()
        end_d = end_date.date()

        try:
            all_data = []

            # 按资产类型分组查询（避免复杂的联合查询）
            asset_groups = self._classify_symbols(symbols)

            # 在查询前验证数据是否存在（安全检查）
            verified_groups = self._verify_data_availability(asset_groups, start_d, end_d)

            # 1. 股票（优先级最高）
            if verified_groups['stocks']:
                stock_data = self._query_stock_daily(verified_groups['stocks'], start_d, end_d)
                all_data.append(stock_data)

            # 2. 基金
            if verified_groups['funds']:
                fund_data = self._query_fund_daily(verified_groups['funds'], start_d, end_d)
                all_data.append(fund_data)

            # 3. 国内指数
            if verified_groups['indices']:
                index_data = self._query_index_factor_pro(verified_groups['indices'], start_d, end_d)
                all_data.append(index_data)

            # 4. 国际指数
            if verified_groups['global_indices']:
                global_data = self._query_index_global(verified_groups['global_indices'], start_d, end_d)
                all_data.append(global_data)

            # 合并所有数据
            if not all_data:
                logger.warning(
                    f"未获取到任何数据: symbols={symbols}, date_range=[{start_d}, {end_d}]"
                )
                return pd.DataFrame(
                    columns=['open', 'high', 'low', 'close', 'volume', 'amount']
                )

            df = pd.concat(all_data, ignore_index=True)

            # trade_date 在 alphadb 中通常是 date 类型；统一转成 pandas datetime64[ns]
            df['trade_date'] = pd.to_datetime(df['trade_date'])

            # 设置 MultiIndex (trade_date, ts_code)
            df = df.set_index(['trade_date', 'ts_code'])

            # 确保数值列的数据类型正确
            numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            logger.info(
                f"成功获取基础行情数据: {len(df)} 行, "
                f"symbols={len(symbols)}, date_range=[{start_d}, {end_d}]"
            )

            return df

        except DatabaseQueryError as e:
            logger.error(f"数据库查询失败: {e}")
            raise
        except Exception as e:
            logger.error(f"获取行情数据失败: {e}")
            raise

    def _classify_symbols(self, symbols: List[str]) -> Dict[str, List[str]]:
        """
        根据基础信息表智能分类证券类型

        分类策略：
        1. 国际指数：使用硬编码列表（数量有限，变化少）
        2. 其他资产：优先查询basic表获取完整分类信息
        3. 港股由于缺少复权因子表，暂时不支持

        Returns:
            分类后的代码字典
        """
        if not symbols:
            return {'stocks': [], 'funds': [], 'indices': [], 'global_indices': []}

        # 国际指数硬编码列表（基于tushare.index_global表）
        GLOBAL_INDICES = {
            'AS51', 'CKLSE', 'CSX5P', 'DJI', 'FCHI', 'FTSE', 'GDAXI',
            'HKAH', 'HKTECH', 'HSI', 'IXIC', 'KS11', 'N225', 'RTS',
            'RUT', 'SENSEX', 'SPTSX', 'SPX', 'TWII', 'XIN9'
        }

        stocks = []
        funds = []
        indices = []
        global_indices = []

        # 首先识别国际指数（硬编码，性能最优）
        remaining_symbols = []
        for symbol in symbols:
            if symbol in GLOBAL_INDICES:
                global_indices.append(symbol)
            else:
                remaining_symbols.append(symbol)

        # 对剩余代码一次性查询basic表进行分类（移到循环外，避免重复查询）
        if remaining_symbols:
            basic_classifications = self._classify_from_basic_tables(remaining_symbols)

            stocks.extend(basic_classifications['stocks'])
            funds.extend(basic_classifications['funds'])
            indices.extend(basic_classifications['indices'])

            # 记录不支持的代码
            if basic_classifications['unsupported']:
                logger.warning(f"暂不支持以下证券类型: {basic_classifications['unsupported']}")

        return {
            'stocks': stocks,
            'funds': funds,
            'indices': indices,
            'global_indices': global_indices
        }

    def _classify_from_basic_tables(self, symbols: List[str]) -> Dict[str, List[str]]:
        """
        从basic表查询证券类型分类

        优先使用basic表获取准确的资产类型信息。

        Returns:
            各类型代码的列表
        """
        classifications = {
            'stocks': [],
            'funds': [],
            'indices': [],
            'unsupported': []
        }

        if not symbols:
            return classifications

        try:
            # 查询stock_basic表（股票信息）
            stock_sql = f"""
            SELECT ts_code, market
            FROM tushare.stock_basic
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            stock_df = self.conn_manager.query_to_dataframe(stock_sql, tuple(symbols))

            if not stock_df.empty:
                for _, row in stock_df.iterrows():
                    ts_code = row['ts_code']
                    market = row['market']
                    if market in ['主板', '创业板', '科创板', '北交所']:
                        classifications['stocks'].append(ts_code)

            # 查询hk_basic表（港股信息）
            hk_sql = f"""
            SELECT ts_code
            FROM tushare.hk_basic
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            hk_df = self.conn_manager.query_to_dataframe(hk_sql, tuple(symbols))

            if not hk_df.empty:
                # 港股暂时不支持（缺少复权因子表）
                classifications['unsupported'].extend(hk_df['ts_code'].tolist())

            # 查询fund_basic表（基金信息）
            fund_sql = f"""
            SELECT ts_code
            FROM tushare.fund_basic
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            fund_df = self.conn_manager.query_to_dataframe(fund_sql, tuple(symbols))

            if not fund_df.empty:
                classifications['funds'].extend(fund_df['ts_code'].tolist())

            # 查询index_basic表（指数信息）
            index_sql = f"""
            SELECT ts_code
            FROM tushare.index_basic
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            index_df = self.conn_manager.query_to_dataframe(index_sql, tuple(symbols))

            if not index_df.empty:
                classifications['indices'].extend(index_df['ts_code'].tolist())

            # 剩余未分类的代码（可能是不存在的或新类型）
            classified_codes = set(
                classifications['stocks'] +
                classifications['funds'] +
                classifications['indices'] +
                classifications['unsupported']
            )

            unclassified = [s for s in symbols if s not in classified_codes]

            # 对未分类的代码进行启发式判断
            for symbol in unclassified:
                if '.' in symbol:
                    code, exchange = symbol.split('.')
                    if exchange == 'HK':
                        classifications['unsupported'].append(symbol)
                    elif exchange in ['SZ', 'SH', 'BJ']:
                        # 根据代码模式判断
                        if len(code) == 6 and code[0] in ['5', '1', '2', '15', '16']:
                            classifications['funds'].append(symbol)
                        else:
                            classifications['stocks'].append(symbol)
                    else:
                        classifications['stocks'].append(symbol)
                else:
                    # 无后缀，可能是国内指数
                    if len(symbol) == 6 and symbol.isdigit():
                        classifications['indices'].append(symbol)
                    else:
                        classifications['stocks'].append(symbol)

        except Exception as e:
            logger.warning(f"从basic表查询分类信息时出错，使用启发式分类: {e}")
            # 回退到启发式分类
            for symbol in symbols:
                if '.' in symbol:
                    code, exchange = symbol.split('.')
                    if exchange == 'HK':
                        classifications['unsupported'].append(symbol)
                    elif exchange in ['SZ', 'SH', 'BJ']:
                        if len(code) == 6 and code[0] in ['5', '1', '2', '15', '16']:
                            classifications['funds'].append(symbol)
                        else:
                            classifications['stocks'].append(symbol)
                    else:
                        classifications['stocks'].append(symbol)
                else:
                    if len(symbol) == 6 and symbol.isdigit():
                        classifications['indices'].append(symbol)
                    else:
                        classifications['stocks'].append(symbol)

        return classifications

    def _verify_data_availability(self, asset_groups: Dict[str, List[str]], start_d, end_d) -> Dict[str, List[str]]:
        """
        验证指定时间范围内数据是否实际存在

        在最终查询前进行安全检查，确保只查询有数据的代码。

        Returns:
            验证后确认有数据的代码分组
        """
        verified_groups = {'stocks': [], 'funds': [], 'indices': [], 'global_indices': []}

        try:
            # 验证股票数据
            if asset_groups['stocks']:
                available_stocks = self._check_data_availability(
                    asset_groups['stocks'], 'tushare.stock_daily', start_d, end_d
                )
                verified_groups['stocks'] = available_stocks

            # 验证基金数据
            if asset_groups['funds']:
                available_funds = self._check_data_availability(
                    asset_groups['funds'], 'tushare.fund_daily', start_d, end_d
                )
                verified_groups['funds'] = available_funds

            # 验证国内指数数据
            if asset_groups['indices']:
                available_indices = self._check_data_availability(
                    asset_groups['indices'], 'tushare.index_factor_pro', start_d, end_d
                )
                verified_groups['indices'] = available_indices

            # 验证国际指数数据
            if asset_groups['global_indices']:
                available_global = self._check_data_availability(
                    asset_groups['global_indices'], 'tushare.index_global', start_d, end_d
                )
                verified_groups['global_indices'] = available_global

        except Exception as e:
            logger.warning(f"数据可用性验证失败，将使用原始分组: {e}")
            return asset_groups

        return verified_groups

    def _check_data_availability(self, symbols: List[str], table_name: str, start_d, end_d) -> List[str]:
        """
        检查指定表中代码在时间范围内是否有数据

        Returns:
            有数据的代码列表
            
        Raises:
            DatabaseQueryError: 如果数据库查询失败（真实错误会上抛）
        """
        if not symbols:
            return []

        try:
            sql = f"""
            SELECT DISTINCT ts_code
            FROM {table_name}
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
              AND trade_date >= %s AND trade_date <= %s
            """
            df = self.conn_manager.query_to_dataframe(sql, tuple(symbols) + (start_d, end_d))
            return df['ts_code'].tolist() if not df.empty else []
        except DatabaseQueryError:
            # 真实数据库错误上抛，让调用者决定是否 fallback
            raise
        except Exception as e:
            # 仅捕获预期的异常（如表不存在）
            logger.warning(f"检查{table_name}数据可用性时出错（表可能不存在）: {e}")
            return []

    def _verify_adjfactor_availability(self, asset_groups: Dict[str, List[str]], start_d, end_d) -> Dict[str, List[str]]:
        """
        验证指定时间范围内复权因子数据是否实际存在

        Returns:
            验证后确认有复权因子的代码分组
        """
        verified_groups = {'stocks': [], 'funds': [], 'indices': [], 'global_indices': []}

        try:
            # 验证股票复权因子
            if asset_groups['stocks']:
                available_stocks = self._check_data_availability(
                    asset_groups['stocks'], 'tushare.stock_adjfactor', start_d, end_d
                )
                verified_groups['stocks'] = available_stocks

            # 验证基金复权因子
            if asset_groups['funds']:
                available_funds = self._check_data_availability(
                    asset_groups['funds'], 'tushare.fund_adjfactor', start_d, end_d
                )
                verified_groups['funds'] = available_funds

        except Exception as e:
            logger.warning(f"复权因子可用性验证失败，将使用原始分组: {e}")
            return asset_groups

        return verified_groups

    def _get_known_codes(self, symbols: List[str]) -> Dict[str, set]:
        """
        从实际数据表验证代码是否存在（安全检查）

        虽然使用basic表进行分类，但在实际查询前仍然验证数据是否存在。

        Returns:
            各类型实际有数据的代码集合
        """
        known_codes = {
            'stocks': set(),
            'funds': set(),
            'indices': set(),
            'global_indices': set()
        }

        if not symbols:
            return known_codes

        try:
            # 国际指数：从index_global表验证
            global_sql = f"""
            SELECT DISTINCT ts_code
            FROM tushare.index_global
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            global_df = self.conn_manager.query_to_dataframe(global_sql, tuple(symbols))
            known_codes['global_indices'] = set(global_df['ts_code'].tolist()) if not global_df.empty else set()

            # 基金：从fund_adjfactor表验证（有复权因子的基金）
            fund_sql = f"""
            SELECT DISTINCT ts_code
            FROM tushare.fund_adjfactor
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            fund_df = self.conn_manager.query_to_dataframe(fund_sql, tuple(symbols))
            known_codes['funds'] = set(fund_df['ts_code'].tolist()) if not fund_df.empty else set()

            # 股票：从stock_adjfactor表验证（有复权因子的股票）
            stock_sql = f"""
            SELECT DISTINCT ts_code
            FROM tushare.stock_adjfactor
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            stock_df = self.conn_manager.query_to_dataframe(stock_sql, tuple(symbols))
            known_codes['stocks'] = set(stock_df['ts_code'].tolist()) if not stock_df.empty else set()

            # 国内指数：从index_factor_pro表验证
            index_sql = f"""
            SELECT DISTINCT ts_code
            FROM tushare.index_factor_pro
            WHERE ts_code IN ({",".join(["%s"] * len(symbols))})
            """
            index_df = self.conn_manager.query_to_dataframe(index_sql, tuple(symbols))
            known_codes['indices'] = set(index_df['ts_code'].tolist()) if not index_df.empty else set()

        except Exception as e:
            logger.warning(f"验证已知代码集合时出错，将跳过数据存在性检查: {e}")

        return known_codes

    def _query_stock_daily(self, symbols: List[str], start_d, end_d) -> pd.DataFrame:
        """查询股票日线数据"""
        if not symbols:
            return pd.DataFrame()

        placeholder = ",".join(["%s"] * len(symbols))
        sql = f"""
        SELECT
            trade_date, ts_code, open, high, low, close, volume, amount
        FROM tushare.stock_daily
        WHERE ts_code IN ({placeholder})
          AND trade_date >= %s AND trade_date <= %s
        """
        params = tuple(symbols) + (start_d, end_d)
        return self.conn_manager.query_to_dataframe(sql, params)

    def _query_fund_daily(self, symbols: List[str], start_d, end_d) -> pd.DataFrame:
        """查询基金日线数据"""
        if not symbols:
            return pd.DataFrame()

        placeholder = ",".join(["%s"] * len(symbols))
        sql = f"""
        SELECT
            trade_date, ts_code, open, high, low, close, volume, amount
        FROM tushare.fund_daily
        WHERE ts_code IN ({placeholder})
          AND trade_date >= %s AND trade_date <= %s
        """
        params = tuple(symbols) + (start_d, end_d)
        return self.conn_manager.query_to_dataframe(sql, params)

    def _query_index_factor_pro(self, symbols: List[str], start_d, end_d) -> pd.DataFrame:
        """查询国内指数日线数据（仅取OHLCV，不取预计算指标）"""
        if not symbols:
            return pd.DataFrame()

        placeholder = ",".join(["%s"] * len(symbols))
        sql = f"""
        SELECT
            trade_date, ts_code, open, high, low, close, volume, amount
        FROM tushare.index_factor_pro
        WHERE ts_code IN ({placeholder})
          AND trade_date >= %s AND trade_date <= %s
        """
        params = tuple(symbols) + (start_d, end_d)
        return self.conn_manager.query_to_dataframe(sql, params)

    def _query_index_global(self, symbols: List[str], start_d, end_d) -> pd.DataFrame:
        """查询国际指数日线数据"""
        if not symbols:
            return pd.DataFrame()

        placeholder = ",".join(["%s"] * len(symbols))
        sql = f"""
        SELECT
            trade_date, ts_code, open, high, low, close, volume, amount
        FROM tushare.index_global
        WHERE ts_code IN ({placeholder})
          AND trade_date >= %s AND trade_date <= %s
        """
        params = tuple(symbols) + (start_d, end_d)
        return self.conn_manager.query_to_dataframe(sql, params)
    
    def get_calendar(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[datetime]:
        """
        获取交易日历
        
        从 tushare.others_calendar 读取交易日历（权威日历表）。

        说明：
        - others_calendar 含多交易所（exchange）。A 股日历上交所 SSE 与深交所 SZSE 在交易日层面一致。
        - 本实现默认使用 SSE 口径；如未来需要其他市场/交易所日历，再扩展接口或新增 Provider。
        
        参数:
            start_date: 开始日期
            end_date: 结束日期
            
        返回:
            交易日期列表，按升序排列，类型为 datetime
            
        异常:
            DatabaseQueryError: 如果数据库查询失败
        """
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        
        start_d = start_date.date()
        end_d = end_date.date()

        # 构建 SQL 查询：利用 (exchange, cal_date) 索引走 Bitmap/Index Scan，避免全表扫描
        query = """
        SELECT cal_date
        FROM tushare.others_calendar
        WHERE exchange = %s
          AND is_open = 1
          AND cal_date >= %s
          AND cal_date <= %s
        ORDER BY cal_date
        """
        
        try:
            params = ("SSE", start_d, end_d)
            df = self.conn_manager.query_to_dataframe(query, params)
            
            if df.empty:
                logger.warning(
                    f"未获取到交易日历: exchange=SSE, date_range=[{start_d}, {end_d}]"
                )
                return []
            
            # others_calendar.cal_date 是 date 类型；统一转为 datetime（零点）返回
            calendar = pd.to_datetime(df['cal_date']).tolist()
            
            logger.info(
                f"成功获取交易日历: {len(calendar)} 个交易日, "
                f"exchange=SSE, date_range=[{start_d}, {end_d}]"
            )
            
            return calendar
            
        except DatabaseQueryError as e:
            logger.error(f"数据库查询失败: {e}")
            raise
        except Exception as e:
            logger.error(f"获取交易日历失败: {e}")
            raise
    
    def get_adjust_factors(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> pd.DataFrame:
        """
        获取复权因子

        从股票和基金复权因子表读取数据：
        - tushare.stock_adjfactor：股票复权因子
        - tushare.fund_adjfactor：基金复权因子

        注意：港股缺少复权因子表，暂时不支持。

        参数:
            symbols: 证券代码列表
            start_date: 开始日期
            end_date: 结束日期

        返回:
            MultiIndex DataFrame，索引为 (trade_date, ts_code)，包含以下列:
            - adj_factor: 复权因子

            如果表不存在或无数据，返回空 DataFrame。

        异常:
            ValueError: 如果参数无效
        """
        if not symbols:
            raise ValueError("symbols 列表不能为空")

        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")

        start_d = start_date.date()
        end_d = end_date.date()

        try:
            all_factors = []

            # 按证券类型分组查询
            asset_groups = self._classify_symbols(symbols)

            # 在查询前验证复权因子数据是否存在
            verified_groups = self._verify_adjfactor_availability(asset_groups, start_d, end_d)

            # 股票复权因子
            if verified_groups['stocks']:
                stock_factors = self._query_stock_adjfactor(verified_groups['stocks'], start_d, end_d)
                all_factors.append(stock_factors)

            # 基金复权因子
            if verified_groups['funds']:
                fund_factors = self._query_fund_adjfactor(verified_groups['funds'], start_d, end_d)
                all_factors.append(fund_factors)

            # 合并所有复权因子数据
            if not all_factors:
                logger.warning(
                    f"未获取到任何复权因子: symbols={symbols}, "
                    f"date_range=[{start_d}, {end_d}]"
                )
                return pd.DataFrame(columns=['adj_factor'])

            df = pd.concat(all_factors, ignore_index=True)

            # 转换日期并设置索引
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            df = df.set_index(['trade_date', 'ts_code'])

            # 确保数值列的数据类型正确
            df['adj_factor'] = pd.to_numeric(df['adj_factor'], errors='coerce')

            logger.info(
                f"成功获取复权因子: {len(df)} 行, "
                f"symbols={len(symbols)}, date_range=[{start_d}, {end_d}]"
            )

            return df

        except DatabaseQueryError as e:
            logger.error(f"数据库查询失败: {e}")
            raise
        except Exception as e:
            logger.error(f"获取复权因子失败: {e}")
            raise

    def _query_stock_adjfactor(self, symbols: List[str], start_d, end_d) -> pd.DataFrame:
        """查询股票复权因子"""
        if not symbols:
            return pd.DataFrame()

        placeholder = ",".join(["%s"] * len(symbols))
        sql = f"""
        SELECT trade_date, ts_code, adj_factor
        FROM tushare.stock_adjfactor
        WHERE ts_code IN ({placeholder})
          AND trade_date >= %s AND trade_date <= %s
        """
        params = tuple(symbols) + (start_d, end_d)
        return self.conn_manager.query_to_dataframe(sql, params)

    def _query_fund_adjfactor(self, symbols: List[str], start_d, end_d) -> pd.DataFrame:
        """查询基金复权因子"""
        if not symbols:
            return pd.DataFrame()

        placeholder = ",".join(["%s"] * len(symbols))
        sql = f"""
        SELECT trade_date, ts_code, adj_factor
        FROM tushare.fund_adjfactor
        WHERE ts_code IN ({placeholder})
          AND trade_date >= %s AND trade_date <= %s
        """
        params = tuple(symbols) + (start_d, end_d)
        return self.conn_manager.query_to_dataframe(sql, params)
