#!/usr/bin/env python3
"""
市场监控指标计算器

基于PostgreSQL数据库中的tushare数据，计算各种市场监控指标。
支持2010年以来的历史数据计算，并输出为CSV格式。

作者: AI Assistant
创建时间: 2025-09-29
"""

import logging
import sys
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Union
from datetime import datetime, date
import os
import argparse

# 添加项目根目录到路径
sys.path.append('.')

from database_reader import DatabaseReader

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('market_indicators_calculator.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


class MarketIndicatorsCalculator:
    """
    市场监控指标计算器

    从PostgreSQL数据库读取tushare数据，计算各种市场监控指标。
    """

    def __init__(self, output_dir: str = 'indicators_output'):
        """初始化计算器"""
        self.reader = None
        self.start_date = '2010-01-01'
        self.end_date = datetime.now().strftime('%Y-%m-%d')

        # 定义要计算的指数列表
        self.indexes = {
            '000300.SH': '沪深300',
            '000905.SH': '中证500',
            '399006.SZ': '创业板指'
        }

        # 输出目录
        self.output_dir = output_dir
        self._ensure_output_dir()

    def _ensure_output_dir(self):
        """确保输出目录存在"""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            logger.info(f"创建输出目录: {self.output_dir}")

    def connect_database(self) -> bool:
        """连接数据库"""
        try:
            self.reader = DatabaseReader()
            logger.info("数据库连接成功")
            return True
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return False

    def execute_query_fixed(self, query: str, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """
        执行查询，使用修复后的schema.table引用格式

        Args:
            query: SQL查询语句
            params: 查询参数

        Returns:
            查询结果列表
        """
        if self.reader is None:
            raise Exception("数据库未连接")

        return self.reader.execute_query(query, params)

    def get_table_data(self, schema: str, table: str, columns: List[str],
                      where_clause: Optional[str] = None, limit: Optional[int] = None) -> pd.DataFrame:
        """
        获取表数据并返回DataFrame

        Args:
            schema: 模式名
            table: 表名
            columns: 列名列表
            where_clause: WHERE条件
            limit: 限制行数

        Returns:
            pandas DataFrame
        """
        try:
            # 构建正确的查询
            columns_str = ", ".join([f'"{col}"' for col in columns])
            query = f'SELECT {columns_str} FROM "{schema}"."{table}"'

            if where_clause:
                query += f" WHERE {where_clause}"

            if limit:
                query += f" LIMIT {limit}"

            logger.info(f"执行查询: {query[:100]}...")
            data = self.execute_query_fixed(query)

            df = pd.DataFrame(data)
            logger.info(f"获取到 {len(df)} 行数据从 {schema}.{table}")
            return df

        except Exception as e:
            logger.error(f"获取表数据失败 {schema}.{table}: {e}")
            return pd.DataFrame()

    def calculate_equity_risk_premium(self, ts_code: str) -> pd.Series:
        """
        计算指定指数的股权风险溢价: ERP = 1/pe_ttm - yield_10y

        Args:
            ts_code: 指数代码，如 '000300.SH'

        Returns:
            包含日期索引和ERP值的Series
        """
        logger.info(f"开始计算 {ts_code} 股权风险溢价...")

        try:
            # 获取PE数据
            pe_data = self.get_table_data(
                'tushare', 'index_dailybasic',
                ['trade_date', 'pe_ttm'],
                f"trade_date >= '{self.start_date}' AND ts_code = '{ts_code}'"
            )

            if pe_data.empty:
                logger.warning(f"未获取到 {ts_code} 的PE数据")
                return pd.Series(dtype=float)

            # 过滤掉无效的PE值，并转换数据类型
            pe_data = pe_data[pe_data['pe_ttm'] > 0].copy()
            pe_data['pe_ttm'] = pe_data['pe_ttm'].astype(float)
            pe_data['inverse_pe'] = 1.0 / pe_data['pe_ttm']

            # 获取10年期国债收益率数据
            yield_data = self.get_table_data(
                'tushare', 'macro_yieldcurve',
                ['trade_date', 'yield'],
                f"trade_date >= '{self.start_date}' AND curve_type = '0' AND curve_term = '10'"
            )

            if yield_data.empty:
                logger.warning("未获取到国债收益率数据")
                return pd.Series(dtype=float)

            # 转换收益率数据类型
            yield_data['yield'] = yield_data['yield'].astype(float)

            # 去除重复的日期记录（保留每日的最后一个记录）
            yield_data = yield_data.drop_duplicates(subset=['trade_date'], keep='last')

            # 合并数据
            merged_data = pd.merge(
                pe_data[['trade_date', 'inverse_pe']],
                yield_data[['trade_date', 'yield']],
                on='trade_date',
                how='inner'
            )

            if merged_data.empty:
                logger.warning(f"{ts_code} PE和收益率数据合并后为空")
                return pd.Series(dtype=float)

            # 计算ERP
            merged_data['erp'] = merged_data['inverse_pe'] - (merged_data['yield'] / 100.0)  # 收益率通常以百分比存储

            # 设置日期索引，确保没有重复
            merged_data['trade_date'] = pd.to_datetime(merged_data['trade_date'])
            merged_data = merged_data.drop_duplicates(subset=['trade_date'], keep='last')
            result = merged_data.set_index('trade_date')['erp']

            logger.info(f"{ts_code} 股权风险溢价计算完成，共 {len(result)} 个数据点")
            return result

        except Exception as e:
            logger.error(f"{ts_code} 股权风险溢价计算失败: {e}")
            return pd.Series(dtype=float)

    def calculate_pe_hist_quantile(self, ts_code: str) -> pd.Series:
        """
        计算指定指数的PE历史分位数（反向）: historical_quantile(1/pe_ttm)

        Args:
            ts_code: 指数代码，如 '000300.SH'

        Returns:
            包含日期索引和分位数值的Series
        """
        logger.info(f"开始计算 {ts_code} PE历史分位数...")

        try:
            # 获取PE数据
            pe_data = self.get_table_data(
                'tushare', 'index_dailybasic',
                ['trade_date', 'pe_ttm'],
                f"trade_date >= '{self.start_date}' AND ts_code = '{ts_code}'"
            )

            if pe_data.empty:
                logger.warning(f"未获取到 {ts_code} 的PE数据")
                return pd.Series(dtype=float)

            # 计算反向PE
            pe_data = pe_data[pe_data['pe_ttm'] > 0].copy()
            pe_data['pe_ttm'] = pe_data['pe_ttm'].astype(float)
            pe_data['inverse_pe'] = 1.0 / pe_data['pe_ttm']
            pe_data['trade_date'] = pd.to_datetime(pe_data['trade_date'])

            # 去除重复日期的记录（保留每日的最后一个记录）
            pe_data = pe_data.drop_duplicates(subset=['trade_date'], keep='last')
            pe_data = pe_data.sort_values('trade_date')

            # 计算10年历史分位数
            quantiles = []
            dates = []

            for i, row in pe_data.iterrows():
                current_date = row['trade_date']
                current_value = row['inverse_pe']

                # 获取截至当前日期的过去10年数据
                start_date = current_date - pd.DateOffset(years=10)
                historical_data = pe_data[
                    (pe_data['trade_date'] >= start_date) &
                    (pe_data['trade_date'] <= current_date)
                ]['inverse_pe']

                if len(historical_data) >= 252:  # 至少需要1年的交易日数据（约252个交易日）
                    quantile = (historical_data <= current_value).sum() / len(historical_data)
                    quantiles.append(quantile)
                    dates.append(current_date)

            # 创建Series，确保没有重复索引
            result = pd.Series(quantiles, index=dates, name=f'pe_hist_quantile_{ts_code}')

            # 如果有重复索引，只保留最后一个
            if result.index.duplicated().any():
                logger.warning(f"发现 {result.index.duplicated().sum()} 个重复索引，正在去重")
                result = result[~result.index.duplicated(keep='last')]

            logger.info(f"{ts_code} PE历史分位数计算完成，共 {len(result)} 个数据点")
            return result

        except Exception as e:
            logger.error(f"{ts_code} PE历史分位数计算失败: {e}")
            return pd.Series(dtype=float)

    def calculate_pb_hist_quantile(self, ts_code: str) -> pd.Series:
        """
        计算指定指数的PB历史分位数（反向）: historical_quantile(1/pb)

        Args:
            ts_code: 指数代码，如 '000300.SH'

        Returns:
            包含日期索引和分位数值的Series
        """
        logger.info(f"开始计算 {ts_code} PB历史分位数...")

        try:
            # 获取PB数据
            pb_data = self.get_table_data(
                'tushare', 'index_dailybasic',
                ['trade_date', 'pb'],
                f"trade_date >= '{self.start_date}' AND ts_code = '{ts_code}'"
            )

            if pb_data.empty:
                logger.warning(f"未获取到 {ts_code} 的PB数据")
                return pd.Series(dtype=float)

            # 计算反向PB
            pb_data = pb_data[pb_data['pb'] > 0].copy()
            pb_data['pb'] = pb_data['pb'].astype(float)
            pb_data['inverse_pb'] = 1.0 / pb_data['pb']
            pb_data['trade_date'] = pd.to_datetime(pb_data['trade_date'])

            # 去除重复日期的记录（保留每日的最后一个记录）
            pb_data = pb_data.drop_duplicates(subset=['trade_date'], keep='last')
            pb_data = pb_data.sort_values('trade_date')

            # 计算10年历史分位数
            quantiles = []
            dates = []

            for i, row in pb_data.iterrows():
                current_date = row['trade_date']
                current_value = row['inverse_pb']

                # 获取截至当前日期的过去10年数据
                start_date = current_date - pd.DateOffset(years=10)
                historical_data = pb_data[
                    (pb_data['trade_date'] >= start_date) &
                    (pb_data['trade_date'] <= current_date)
                ]['inverse_pb']

                if len(historical_data) >= 252:  # 至少需要1年的交易日数据（约252个交易日）
                    quantile = (historical_data <= current_value).sum() / len(historical_data)
                    quantiles.append(quantile)
                    dates.append(current_date)

            # 创建Series，确保没有重复索引
            result = pd.Series(quantiles, index=dates, name=f'pb_hist_quantile_{ts_code}')

            # 如果有重复索引，只保留最后一个
            if result.index.duplicated().any():
                logger.warning(f"发现 {result.index.duplicated().sum()} 个重复索引，正在去重")
                result = result[~result.index.duplicated(keep='last')]

            logger.info(f"{ts_code} PB历史分位数计算完成，共 {len(result)} 个数据点")
            return result

        except Exception as e:
            logger.error(f"{ts_code} PB历史分位数计算失败: {e}")
            return pd.Series(dtype=float)

    def calculate_main_net_buy(self) -> pd.Series:
        """
        计算主力资金净流入: SUM(net_mf_amount)

        Returns:
            包含日期索引和主力资金净流入值的Series
        """
        logger.info("开始计算主力资金净流入...")

        try:
            # 获取资金流向数据
            moneyflow_data = self.get_table_data(
                'tushare', 'stock_moneyflow',
                ['trade_date', 'net_mf_amount'],
                f"trade_date >= '{self.start_date}'"
            )

            if moneyflow_data.empty:
                logger.warning("未获取到资金流向数据")
                return pd.Series(dtype=float)

            # 转换数据类型
            moneyflow_data['net_mf_amount'] = moneyflow_data['net_mf_amount'].astype(float)

            # 按日期聚合求和
            daily_sums = moneyflow_data.groupby('trade_date')['net_mf_amount'].sum()

            # 转换为Series
            result = pd.Series(daily_sums.values, index=daily_sums.index, name='main_net_buy')
            result.index = pd.to_datetime(result.index)

            # 去除重复索引
            if result.index.duplicated().any():
                logger.warning(f"发现 {result.index.duplicated().sum()} 个重复索引，正在去重")
                result = result[~result.index.duplicated(keep='last')]

            logger.info(f"主力资金净流入计算完成，共 {len(result)} 个数据点")
            return result

        except Exception as e:
            logger.error(f"主力资金净流入计算失败: {e}")
            return pd.Series(dtype=float)

    def calculate_margin_buy(self) -> tuple[pd.Series, pd.Series]:
        """
        计算融资买入额指标

        Returns:
            (margin_buy, margin_net_buy) 的元组
            - margin_buy: 融资余额
            - margin_net_buy: 过去10个交易日的累计净流入
        """
        logger.info("开始计算融资买入额指标...")

        try:
            # 获取融资融券数据
            margin_data = self.get_table_data(
                'tushare', 'stock_margin',
                ['trade_date', 'rzye', 'rzmre', 'rzche'],
                f"trade_date >= '{self.start_date}'"
            )

            if margin_data.empty:
                logger.warning("未获取到融资融券数据")
                return pd.Series(dtype=float), pd.Series(dtype=float)

            # 转换数据类型
            margin_data['rzye'] = margin_data['rzye'].astype(float)
            margin_data['rzmre'] = margin_data['rzmre'].astype(float)
            margin_data['rzche'] = margin_data['rzche'].astype(float)

            # 按日期聚合数据（不同交易所的数据求和）
            daily_margin = margin_data.groupby('trade_date').agg({
                'rzye': 'sum',
                'rzmre': 'sum',
                'rzche': 'sum'
            }).reset_index()

            # 计算每日净流入
            daily_margin['net_margin_flow'] = daily_margin['rzmre'] - daily_margin['rzche']

            # 设置日期索引
            daily_margin['trade_date'] = pd.to_datetime(daily_margin['trade_date'])
            daily_margin = daily_margin.set_index('trade_date').sort_index()

            # 计算融资余额
            margin_buy = daily_margin['rzye'].rename('margin_buy')

            # 计算过去10个交易日的累计净流入
            margin_net_buy = daily_margin['net_margin_flow'].rolling(window=10, min_periods=1).sum()
            margin_net_buy = margin_net_buy.rename('margin_net_buy')

            logger.info(f"融资买入额指标计算完成，融资余额: {len(margin_buy)} 个数据点，净流入: {len(margin_net_buy)} 个数据点")
            return margin_buy, margin_net_buy

        except Exception as e:
            logger.error(f"融资买入额指标计算失败: {e}")
            return pd.Series(dtype=float), pd.Series(dtype=float)

    def calculate_upper_ma90_ratio(self) -> pd.Series:
        """
        计算90日均线上个股占比: COUNT(close_hfq > ma_hfq_90) / COUNT(close_hfq > 0)

        Returns:
            包含日期索引和占比值的Series
        """
        logger.info("开始计算90日均线上个股占比...")

        try:
            # 获取股票因子数据
            factor_data = self.get_table_data(
                'tushare', 'stock_factor_pro',
                ['trade_date', 'close_hfq', 'ma_hfq_90'],
                f"trade_date >= '{self.start_date}'"
            )

            if factor_data.empty:
                logger.warning("未获取到股票因子数据")
                return pd.Series(dtype=float)

            # 过滤有效数据
            factor_data = factor_data.dropna(subset=['close_hfq', 'ma_hfq_90'])
            factor_data['close_hfq'] = factor_data['close_hfq'].astype(float)
            factor_data['ma_hfq_90'] = factor_data['ma_hfq_90'].astype(float)

            # 按日期计算占比
            daily_ratios = []
            dates = []

            for date, group in factor_data.groupby('trade_date'):
                total_stocks = len(group)
                above_ma = (group['close_hfq'] > group['ma_hfq_90']).sum()

                if total_stocks > 0:
                    ratio = above_ma / total_stocks
                    daily_ratios.append(ratio)
                    dates.append(date)

            # 创建Series
            result = pd.Series(daily_ratios, index=pd.to_datetime(dates), name='upper_ma90_ratio')
            result = result.sort_index()

            logger.info(f"90日均线上个股占比计算完成，共 {len(result)} 个数据点")
            return result

        except Exception as e:
            logger.error(f"90日均线上个股占比计算失败: {e}")
            return pd.Series(dtype=float)

    def calculate_boll_index_signals(self, index_code: str) -> tuple[pd.Series, pd.Series]:
        """
        计算布林带突破信号

        Args:
            index_code: 指数代码，如 '000300.SH'

        Returns:
            (上轨突破信号, 下轨突破信号) 的元组
        """
        logger.info(f"开始计算 {index_code} 布林带突破信号...")

        try:
            # 获取指数因子数据
            factor_data = self.get_table_data(
                'tushare', 'index_factor_pro',
                ['trade_date', 'close', 'boll_upper_bfq', 'boll_lower_bfq'],
                f"trade_date >= '{self.start_date}' AND ts_code = '{index_code}'"
            )

            if factor_data.empty:
                logger.warning(f"未获取到 {index_code} 的指数因子数据")
                return pd.Series(dtype=float), pd.Series(dtype=float)

            # 转换数据类型
            factor_data['close'] = factor_data['close'].astype(float)
            factor_data['boll_upper_bfq'] = factor_data['boll_upper_bfq'].astype(float)
            factor_data['boll_lower_bfq'] = factor_data['boll_lower_bfq'].astype(float)

            # 计算突破信号
            factor_data['upper_break'] = (factor_data['close'] > factor_data['boll_upper_bfq']).astype(int)
            factor_data['lower_break'] = (factor_data['close'] < factor_data['boll_lower_bfq']).astype(int)

            # 设置日期索引
            factor_data['trade_date'] = pd.to_datetime(factor_data['trade_date'])
            factor_data = factor_data.drop_duplicates(subset=['trade_date'], keep='last')
            factor_data = factor_data.set_index('trade_date')

            upper_signal = factor_data['upper_break'].rename(f'upper_boll_index_{index_code}')
            lower_signal = factor_data['lower_break'].rename(f'lower_boll_index_{index_code}')

            logger.info(f"{index_code} 布林带突破信号计算完成")
            return upper_signal, lower_signal

        except Exception as e:
            logger.error(f"{index_code} 布林带突破信号计算失败: {e}")
            return pd.Series(dtype=float), pd.Series(dtype=float)

    def calculate_new_high_new_low_diff(self) -> pd.Series:
        """
        计算新高新低差值: 新高股票数量 - 新低股票数量

        使用矩阵计算优化性能：
        1. 将数据重塑为宽格式（股票代码为列，日期为行）
        2. 使用滚动窗口计算每只股票的240日最高价和最低价
        3. 向量化比较当前价格与历史高低点

        Returns:
            包含日期索引和新高新低差值的Series
        """
        logger.info("开始计算新高新低差值（优化版本）...")

        try:
            # 获取股票因子数据
            factor_data = self.get_table_data(
                'tushare', 'stock_factor_pro',
                ['ts_code', 'trade_date', 'close_hfq'],
                f"trade_date >= '{self.start_date}'"
            )

            if factor_data.empty:
                logger.warning("未获取到股票因子数据")
                return pd.Series(dtype=float)

            # 数据预处理
            factor_data['close_hfq'] = factor_data['close_hfq'].astype(float)
            factor_data['trade_date'] = pd.to_datetime(factor_data['trade_date'])
            factor_data = factor_data.sort_values(['ts_code', 'trade_date'])

            # 去除重复数据
            factor_data = factor_data.drop_duplicates(subset=['ts_code', 'trade_date'], keep='last')

            # 将数据重塑为宽格式：股票代码为列，日期为行
            pivot_data = factor_data.pivot(index='trade_date', columns='ts_code', values='close_hfq')
            pivot_data = pivot_data.sort_index()

            # 只保留有足够历史数据的日期（至少需要241个交易日的数据）
            min_start_date = pivot_data.index[240] if len(pivot_data) > 240 else pivot_data.index[0]
            pivot_data = pivot_data[pivot_data.index >= min_start_date]

            if pivot_data.empty:
                logger.warning("没有足够的股票数据用于计算新高新低")
                return pd.Series(dtype=float)

            logger.info(f"处理 {len(pivot_data.columns)} 只股票在 {len(pivot_data)} 个交易日的数据")

            # 计算每只股票的240日滚动最高价和最低价
            rolling_max = pivot_data.rolling(window=240, min_periods=240).max()
            rolling_min = pivot_data.rolling(window=240, min_periods=240).min()

            # 计算新高和新低
            # 新高：当前价格 > 过去240日的最高价
            new_highs = (pivot_data > rolling_max.shift(1)).sum(axis=1)
            # 新低：当前价格 < 过去240日的最低价
            new_lows = (pivot_data < rolling_min.shift(1)).sum(axis=1)

            # 计算差值：新高股票数量 - 新低股票数量
            diff_series = new_highs - new_lows
            diff_series = diff_series.dropna()
            diff_series.name = 'new_high_new_low_diff'

            logger.info(f"新高新低差值计算完成，共 {len(diff_series)} 个数据点")
            return diff_series

        except Exception as e:
            logger.error(f"新高新低差值计算失败: {e}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return pd.Series(dtype=float)

    def calculate_call_put_ratio(self, window: int = 20) -> Dict[str, pd.DataFrame]:
        """
        计算期权认沽购比 (CALL_PUT_RATIO)

        公式：CALL_AMOUNT / PUT_AMOUNT

        计算方法：
        1. 从tushare.option_basic获取所有期权基本信息
        2. 通过opt_type字段区分ETF期权('ETF期权')和指数期权('指数期权')
        3. 从name列提取指数名称并分类为ETF或指数期权
        4. 从tushare.option_daily获取期权每日成交数据
        5. 根据call_put列分别计算认购(C)和认沽(P)期权的成交额总和
        6. 计算每个指数的ETF和指数期权分别的日度CPR = CALL_AMOUNT / PUT_AMOUNT
        7. 对每个指标应用window日滚动平均以减少噪声

        Returns:
            包含两个DataFrame的字典：
            - 'AMT_CALL_PUT_RATIO': 基于成交额的认沽购比DataFrame，包含各指数ETF和指数期权列
            - 'OI_CALL_PUT_RATIO': 基于持仓量的认沽购比DataFrame，包含各指数ETF和指数期权列

            列名格式：
            - '*ETF_AMT_CPR': ETF期权基于成交额的认沽购比
            - '*IDX_AMT_CPR': 指数期权基于成交额的认沽购比
            - '*ETF_OI_CPR': ETF期权基于持仓量的认沽购比
            - '*IDX_OI_CPR': 指数期权基于持仓量的认沽购比
        """
        logger.info("开始计算期权认沽购比...")

        try:
            # 定义指数名称映射，区分ETF和指数期权
            index_mappings = {
                'SZ50': {
                    'name_patterns': ['上证50'],
                    'etf_amt_code': 'SZ50ETF_AMT_CPR',
                    'idx_amt_code': 'SZ50IDX_AMT_CPR',
                    'etf_oi_code': 'SZ50ETF_OI_CPR',
                    'idx_oi_code': 'SZ50IDX_OI_CPR'
                },
                'ZZ500': {
                    'name_patterns': ['中证500'],
                    'etf_amt_code': 'ZZ500ETF_AMT_CPR',
                    'idx_amt_code': 'ZZ500IDX_AMT_CPR',
                    'etf_oi_code': 'ZZ500ETF_OI_CPR',
                    'idx_oi_code': 'ZZ500IDX_OI_CPR'
                },
                'HS300': {
                    'name_patterns': ['沪深300'],
                    'etf_amt_code': 'HS300ETF_AMT_CPR',
                    'idx_amt_code': 'HS300IDX_AMT_CPR',
                    'etf_oi_code': 'HS300ETF_OI_CPR',
                    'idx_oi_code': 'HS300IDX_OI_CPR'
                },
                'ZZ1000': {
                    'name_patterns': ['中证1000'],
                    'etf_amt_code': 'ZZ1000ETF_AMT_CPR',
                    'idx_amt_code': 'ZZ1000IDX_AMT_CPR',
                    'etf_oi_code': 'ZZ1000ETF_OI_CPR',
                    'idx_oi_code': 'ZZ1000IDX_OI_CPR'
                },
                'KCB50': {
                    'name_patterns': ['科创板50', '科创50'],
                    'etf_amt_code': 'KCB50ETF_AMT_CPR',
                    'idx_amt_code': 'KCB50IDX_AMT_CPR',
                    'etf_oi_code': 'KCB50ETF_OI_CPR',
                    'idx_oi_code': 'KCB50IDX_OI_CPR'
                },
                'CYB': {
                    'name_patterns': ['创业板'],
                    'etf_amt_code': 'CYBETF_AMT_CPR',
                    'idx_amt_code': 'CYBIDX_AMT_CPR',
                    'etf_oi_code': 'CYBETF_OI_CPR',
                    'idx_oi_code': 'CYBIDX_OI_CPR'
                },
                'SZ100': {
                    'name_patterns': ['深证100'],
                    'etf_amt_code': 'SZ100ETF_AMT_CPR',
                    'idx_amt_code': 'SZ100IDX_AMT_CPR',
                    'etf_oi_code': 'SZ100ETF_OI_CPR',
                    'idx_oi_code': 'SZ100IDX_OI_CPR'
                }
            }

            # 获取期权基本信息，建立ts_code到index_name和opt_type的映射
            logger.info("从option_basic获取期权基本信息...")
            basic_query = '''
            SELECT ts_code, name, opt_type
            FROM "tushare"."option_basic"
            WHERE exchange IN ('SSE', 'SZSE', 'CFFEX')  -- 上海、深圳和中国金融期货交易所期权
            '''
            basic_data = self.execute_query_fixed(basic_query)

            if not basic_data:
                logger.warning("未获取到期权基本信息")
                return pd.DataFrame()

            # 创建ts_code到(index_name, opt_type)的映射
            ts_code_to_info = {}
            for item in basic_data:
                ts_code = item['ts_code']
                name = item['name']
                opt_type = item['opt_type']

                # 从name中提取指数名称
                index_key = None
                for idx_key, mapping in index_mappings.items():
                    if any(pattern in name for pattern in mapping['name_patterns']):
                        index_key = idx_key
                        break

                if index_key:
                    ts_code_to_info[ts_code] = (index_key, opt_type)

            logger.info(f"成功识别 {len(ts_code_to_info)} 个期权合约")

            # 统计各类型期权的数量
            etf_count = sum(1 for _, opt_type in ts_code_to_info.values() if opt_type == 'ETF期权')
            idx_count = sum(1 for _, opt_type in ts_code_to_info.values() if opt_type == '指数期权')
            logger.info(f"ETF期权: {etf_count} 个合约，指数期权: {idx_count} 个合约")

            # 获取期权每日成交数据
            logger.info("获取期权每日成交数据...")
            daily_query = f'''
            SELECT
                od.ts_code,
                od.trade_date,
                od.amount,
                od.oi,
                ob.call_put,
                ob.opt_type
            FROM "tushare"."option_daily" od
            JOIN "tushare"."option_basic" ob ON od.ts_code = ob.ts_code
            WHERE od.trade_date >= '{self.start_date}'
            AND (od.amount > 0 OR od.oi > 0)  -- 成交额或持仓量至少有一个大于0
            AND od.ts_code IN ({','.join(f"'{code}'" for code in ts_code_to_info.keys())})
            ORDER BY od.trade_date, od.ts_code
            '''
            daily_data = self.execute_query_fixed(daily_query)

            if not daily_data:
                logger.warning("未获取到期权每日成交数据")
                return pd.DataFrame()

            # 转换为DataFrame
            daily_df = pd.DataFrame(daily_data)
            daily_df['trade_date'] = pd.to_datetime(daily_df['trade_date'])
            daily_df['amount'] = daily_df['amount'].astype(float)
            daily_df['oi'] = daily_df['oi'].astype(float)

            # 添加index_key和opt_type列
            daily_df['index_key'] = daily_df['ts_code'].apply(lambda x: ts_code_to_info.get(x, (None, None))[0])
            daily_df['opt_type'] = daily_df['ts_code'].apply(lambda x: ts_code_to_info.get(x, (None, None))[1])

            # 过滤掉无法识别的期权
            daily_df = daily_df.dropna(subset=['index_key'])

            logger.info(f"期权每日成交数据: {len(daily_df)} 行，日期范围: {daily_df['trade_date'].min()} 到 {daily_df['trade_date'].max()}")

            # 计算基于成交额的认沽购比
            logger.info("计算基于成交额的认沽购比...")

            # 按日期、指数和期权类型分组，计算成交额
            amt_summary = daily_df.groupby(['trade_date', 'index_key', 'opt_type', 'call_put'])['amount'].sum().reset_index()

            # 透视表：基于成交额的C和P
            amt_pivot = amt_summary.pivot_table(
                values='amount',
                index=['trade_date', 'index_key', 'opt_type'],
                columns='call_put',
                aggfunc='sum',
                fill_value=0
            ).reset_index()

            # 重命名列
            amt_pivot = amt_pivot.rename(columns={'C': 'call_amount', 'P': 'put_amount'})

            # 计算基于成交额的认沽购比
            amt_pivot['amt_cpr'] = amt_pivot.apply(
                lambda row: row['call_amount'] / row['put_amount'] if row['put_amount'] > 0 else None,
                axis=1
            )

            # 计算基于持仓量的认沽购比
            logger.info("计算基于持仓量的认沽购比...")

            # 按日期、指数和期权类型分组，计算持仓量
            oi_summary = daily_df.groupby(['trade_date', 'index_key', 'opt_type', 'call_put'])['oi'].sum().reset_index()

            # 透视表：基于持仓量的C和P
            oi_pivot = oi_summary.pivot_table(
                values='oi',
                index=['trade_date', 'index_key', 'opt_type'],
                columns='call_put',
                aggfunc='sum',
                fill_value=0
            ).reset_index()

            # 重命名列
            oi_pivot = oi_pivot.rename(columns={'C': 'call_oi', 'P': 'put_oi'})

            # 计算基于持仓量的认沽购比
            oi_pivot['oi_cpr'] = oi_pivot.apply(
                lambda row: row['call_oi'] / row['put_oi'] if row['put_oi'] > 0 else None,
                axis=1
            )

            logger.info(f"计算得到基于成交额的 {len(amt_pivot)} 个交易日的CPR数据")
            logger.info(f"计算得到基于持仓量的 {len(oi_pivot)} 个交易日的CPR数据")

            # 创建基于成交额的DataFrame
            amt_columns = []
            for mapping in index_mappings.values():
                amt_columns.extend([mapping['etf_amt_code'], mapping['idx_amt_code']])

            amt_result_data = {col: [] for col in amt_columns}
            oi_columns = []
            for mapping in index_mappings.values():
                oi_columns.extend([mapping['etf_oi_code'], mapping['idx_oi_code']])

            oi_result_data = {col: [] for col in oi_columns}

            # 获取所有日期（基于成交额数据，因为它更完整）
            all_dates = amt_pivot['trade_date'].unique()
            all_dates = sorted(all_dates)

            for date in all_dates:
                # 处理基于成交额的数据
                amt_date_data = amt_pivot[amt_pivot['trade_date'] == date]

                for idx_key, mapping in index_mappings.items():
                    # ETF期权 - 成交额
                    etf_amt_data = amt_date_data[(amt_date_data['index_key'] == idx_key) & (amt_date_data['opt_type'] == 'ETF期权')]
                    if not etf_amt_data.empty:
                        amt_cpr = etf_amt_data['amt_cpr'].iloc[0]
                        amt_result_data[mapping['etf_amt_code']].append(amt_cpr)
                    else:
                        amt_result_data[mapping['etf_amt_code']].append(None)

                    # 指数期权 - 成交额
                    idx_amt_data = amt_date_data[(amt_date_data['index_key'] == idx_key) & (amt_date_data['opt_type'] == '指数期权')]
                    if not idx_amt_data.empty:
                        amt_cpr = idx_amt_data['amt_cpr'].iloc[0]
                        amt_result_data[mapping['idx_amt_code']].append(amt_cpr)
                    else:
                        amt_result_data[mapping['idx_amt_code']].append(None)

                # 处理基于持仓量的数据
                oi_date_data = oi_pivot[oi_pivot['trade_date'] == date]

                for idx_key, mapping in index_mappings.items():
                    # ETF期权 - 持仓量
                    etf_oi_data = oi_date_data[(oi_date_data['index_key'] == idx_key) & (oi_date_data['opt_type'] == 'ETF期权')]
                    if not etf_oi_data.empty:
                        oi_cpr = etf_oi_data['oi_cpr'].iloc[0]
                        oi_result_data[mapping['etf_oi_code']].append(oi_cpr)
                    else:
                        oi_result_data[mapping['etf_oi_code']].append(None)

                    # 指数期权 - 持仓量
                    idx_oi_data = oi_date_data[(oi_date_data['index_key'] == idx_key) & (oi_date_data['opt_type'] == '指数期权')]
                    if not idx_oi_data.empty:
                        oi_cpr = idx_oi_data['oi_cpr'].iloc[0]
                        oi_result_data[mapping['idx_oi_code']].append(oi_cpr)
                    else:
                        oi_result_data[mapping['idx_oi_code']].append(None)

            # 创建DataFrame
            amt_df = pd.DataFrame(amt_result_data, index=all_dates)
            amt_df.index.name = 'trade_date'

            oi_df = pd.DataFrame(oi_result_data, index=all_dates)
            oi_df.index.name = 'trade_date'

            # 对每个指标应用滚动平均以减少噪声
            logger.info(f"应用{window}日滚动平均以减少噪声...")

            smoothed_amt_df = amt_df.copy()
            for col in amt_columns:
                smoothed_amt_df[col] = amt_df[col].rolling(window=window, min_periods=1).mean()

            smoothed_oi_df = oi_df.copy()
            for col in oi_columns:
                smoothed_oi_df[col] = oi_df[col].rolling(window=window, min_periods=1).mean()

            logger.info(f"期权认沽购比计算完成，共 {len(smoothed_amt_df)} 个数据点")
            logger.info("基于成交额的指标:")
            for col in amt_columns:
                valid_count = smoothed_amt_df[col].notna().sum()
                logger.info(f"  {col}: {valid_count} 个数据点")

            logger.info("基于持仓量的指标:")
            for col in oi_columns:
                valid_count = smoothed_oi_df[col].notna().sum()
                logger.info(f"  {col}: {valid_count} 个数据点")

            return {
                'AMT_CALL_PUT_RATIO': smoothed_amt_df,
                'OI_CALL_PUT_RATIO': smoothed_oi_df
            }

        except Exception as e:
            logger.error(f"期权认沽购比计算失败: {e}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def calculate_basis(self) -> pd.DataFrame:
        """
        计算股指基差 (BASIS)

        公式：weighted_mean(close_index - close_future | weight = oi_future)

        计算方法：
        1. 从tushare.future_basic获取期货合约信息，建立fut_code与ts_code的对应关系
        2. 从tushare.future_daily获取IF/IC/IH/IM期货的收盘价(close)和持仓量(oi)数据
        3. 从tushare.index_factor_pro获取对应指数(000300.SH/000905.SH/000016.SH/000852.SH)的收盘价数据
        4. 计算每只期货合约的基差：指数收盘价 - 期货收盘价（现货-期货，中国市场习惯）
        5. 以期货持仓量为权重，按交易日和期货类型(IF/IC/IH/IM)分别计算加权平均基差

        Returns:
            包含四个期货类型基差列的DataFrame：
            - 'IF_BASIS': IF期货与沪深300指数的基差
            - 'IC_BASIS': IC期货与中证500指数的基差
            - 'IH_BASIS': IH期货与上证50指数的基差
            - 'IM_BASIS': IM期货与中证1000指数的基差
        """
        logger.info("开始计算股指基差...")

        try:
            # 定义期货类型与指数的对应关系
            future_to_index = {
                'IF': '000300.SH',  # 沪深300期货 -> 沪深300指数
                'IC': '000905.SH',  # 中证500期货 -> 中证500指数
                'IH': '000016.SH',  # 上证50期货 -> 上证50指数
                'IM': '000852.SH',  # 中证1000期货 -> 中证1000指数
            }

            # 首先从future_basic获取期货合约信息
            logger.info("从future_basic获取期货合约信息...")
            future_basic_query = '''
            SELECT ts_code, fut_code
            FROM "tushare"."future_basic"
            WHERE fut_code IN ('IF', 'IC', 'IH', 'IM')
            '''
            future_basic_data = self.execute_query_fixed(future_basic_query)

            if not future_basic_data:
                logger.warning("未获取到期货基本信息")
                return pd.DataFrame()

            # 建立fut_code到ts_code列表的映射
            fut_code_to_ts_codes = {}
            for item in future_basic_data:
                fut_code = item['fut_code']
                ts_code = item['ts_code']
                if fut_code not in fut_code_to_ts_codes:
                    fut_code_to_ts_codes[fut_code] = []
                fut_code_to_ts_codes[fut_code].append(ts_code)

            logger.info(f"获取到期货合约信息: {fut_code_to_ts_codes}")

            # 存储每日基差结果 - 为每个期货类型分别存储
            daily_basis_by_type = {
                'IF': {},
                'IC': {},
                'IH': {},
                'IM': {}
            }

            # 对于每个期货品种，计算基差
            for fut_code, index_code in future_to_index.items():
                logger.info(f"处理 {fut_code} 期货对应 {index_code} 指数的基差...")

                # 检查是否有对应的合约
                if fut_code not in fut_code_to_ts_codes:
                    logger.warning(f"未找到 {fut_code} 期货合约信息")
                    continue

                ts_codes = fut_code_to_ts_codes[fut_code]
                logger.info(f"{fut_code} 对应的合约数量: {len(ts_codes)}")

                try:
                    # 构建期货数据查询 - 获取所有活跃合约的数据
                    ts_codes_str = "', '".join(ts_codes)
                    future_query = f'''
                    SELECT
                        trade_date,
                        ts_code,
                        close as future_close,
                        oi as future_oi,
                        volume as future_volume
                    FROM "tushare"."future_daily"
                    WHERE ts_code IN ('{ts_codes_str}')
                    AND trade_date >= '{self.start_date}'
                    AND oi > 0  -- 只选择有持仓的合约
                    ORDER BY trade_date, ts_code
                    '''
                    future_data = self.execute_query_fixed(future_query)

                    if not future_data:
                        logger.warning(f"未获取到 {fut_code} 期货每日数据")
                        continue

                    # 转换为DataFrame
                    future_df = pd.DataFrame(future_data)
                    future_df['trade_date'] = pd.to_datetime(future_df['trade_date'])
                    future_df['future_close'] = future_df['future_close'].astype(float)
                    future_df['future_oi'] = future_df['future_oi'].astype(float)
                    future_df['future_volume'] = future_df['future_volume'].astype(float)

                    logger.info(f"{fut_code} 期货数据: {len(future_df)} 行，日期范围: {future_df['trade_date'].min()} 到 {future_df['trade_date'].max()}")

                    # 获取指数数据
                    index_query = f'''
                    SELECT
                        trade_date,
                        close as index_close
                    FROM "tushare"."index_factor_pro"
                    WHERE ts_code = '{index_code}'
                    AND trade_date >= '{self.start_date}'
                    '''
                    index_data = self.execute_query_fixed(index_query)

                    if not index_data:
                        logger.warning(f"未获取到 {index_code} 指数数据")
                        continue

                    index_df = pd.DataFrame(index_data)
                    index_df['trade_date'] = pd.to_datetime(index_df['trade_date'])
                    index_df['index_close'] = index_df['index_close'].astype(float)

                    logger.info(f"{index_code} 指数数据: {len(index_df)} 行，日期范围: {index_df['trade_date'].min()} 到 {index_df['trade_date'].max()}")

                    # 合并期货和指数数据
                    merged_data = pd.merge(
                        future_df[['trade_date', 'ts_code', 'future_close', 'future_oi', 'future_volume']],
                        index_df[['trade_date', 'index_close']],
                        on='trade_date',
                        how='inner'
                    )

                    if merged_data.empty:
                        logger.warning(f"{fut_code} 期货和 {index_code} 指数数据合并为空")
                        continue

                    logger.info(f"{fut_code} 合并后数据: {len(merged_data)} 行")

                    # 计算基差：现货价格 - 期货价格（中国市场习惯）
                    merged_data['basis'] = merged_data['index_close'] - merged_data['future_close']

                    # 按日期聚合，计算加权平均基差
                    for date, group in merged_data.groupby('trade_date'):
                        if not group.empty:
                            # 使用持仓量作为权重计算加权平均基差
                            total_oi = group['future_oi'].sum()
                            if total_oi > 0:
                                weighted_basis = (group['basis'] * group['future_oi']).sum() / total_oi

                                # 存储到对应的期货类型
                                if date not in daily_basis_by_type[fut_code]:
                                    daily_basis_by_type[fut_code][date] = weighted_basis

                except Exception as e:
                    logger.error(f"处理 {fut_code} 期货基差时出错: {e}")
                    import traceback
                    logger.error(f"详细错误信息: {traceback.format_exc()}")
                    continue

            # 创建包含所有期货类型的DataFrame
            results = {}

            # 获取所有日期的并集
            all_dates = set()
            for fut_type in future_to_index.keys():
                all_dates.update(daily_basis_by_type[fut_type].keys())

            if not all_dates:
                logger.warning("没有有效的基差数据")
                return pd.DataFrame()

            all_dates = sorted(all_dates)

            # 创建基差DataFrame
            basis_data = {f'{fut_type}_BASIS': [] for fut_type in future_to_index.keys()}
            for date in all_dates:
                for fut_type in future_to_index.keys():
                    value = daily_basis_by_type[fut_type].get(date, None)
                    basis_data[f'{fut_type}_BASIS'].append(value)

            basis_df = pd.DataFrame(basis_data, index=all_dates)
            basis_df.index.name = 'trade_date'

            logger.info(f"股指基差计算完成，共 {len(basis_df)} 个数据点")
            logger.info(f"IF基差: {basis_df['IF_BASIS'].notna().sum()} 个数据点")
            logger.info(f"IC基差: {basis_df['IC_BASIS'].notna().sum()} 个数据点")
            logger.info(f"IH基差: {basis_df['IH_BASIS'].notna().sum()} 个数据点")
            logger.info(f"IM基差: {basis_df['IM_BASIS'].notna().sum()} 个数据点")

            return basis_df

        except Exception as e:
            logger.error(f"股指基差计算失败: {e}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return pd.DataFrame()

    def calculate_member_position(self) -> Dict[str, pd.DataFrame]:
        """
        计算股指期货会员持仓指标

        计算方法：
        1. 从tushare.future_holding获取IF/IC/IH/IM期货的会员持仓数据
        2. 按交易日和期货类型直接聚合所有Broker的持仓数据
        3. 计算净多头持仓：总long_hld - 总short_hld
        4. 计算净多头持仓变化：总long_chg - 总short_chg
        5. 计算多空力量对比：总long_hld / 总short_hld（当short_hld>0时）

        Returns:
            包含三个DataFrame的字典，每个DataFrame包含四个期货类型的列：
            - 'MEMBER_POSITION_NET_LONG': 包含IF/IC/IH/IM四列的净多头持仓DataFrame
            - 'MEMBER_POSITION_NET_CHG': 包含IF/IC/IH/IM四列的净多头持仓变化DataFrame
            - 'MEMBER_POSITION_RATIO': 包含IF/IC/IH/IM四列的多空力量对比DataFrame
        """
        logger.info("开始计算股指期货会员持仓指标...")

        try:
            # 定义期货类型列表
            future_types = ['IF', 'IC', 'IH', 'IM']

            # 存储每个期货类型的每日结果
            future_net_long = {fut_type: {} for fut_type in future_types}
            future_net_chg = {fut_type: {} for fut_type in future_types}
            future_ratio = {fut_type: {} for fut_type in future_types}

            # 对于每个期货类型，计算会员持仓
            for fut_type in future_types:
                logger.info(f"处理 {fut_type} 期货会员持仓...")

                try:
                    # 获取该期货类型的所有合约的持仓数据
                    holding_query = f'''
                    SELECT
                        trade_date,
                        symbol,
                        SUM(COALESCE(long_hld, 0)) as total_long_hld,
                        SUM(COALESCE(short_hld, 0)) as total_short_hld,
                        SUM(COALESCE(long_chg, 0)) as total_long_chg,
                        SUM(COALESCE(short_chg, 0)) as total_short_chg
                    FROM "tushare"."future_holding"
                    WHERE symbol LIKE '{fut_type}%'
                    AND trade_date >= '{self.start_date}'
                    GROUP BY trade_date, symbol
                    ORDER BY trade_date, symbol
                    '''
                    holding_data = self.execute_query_fixed(holding_query)

                    if not holding_data:
                        logger.warning(f"未获取到 {fut_type} 期货会员持仓数据")
                        continue

                    # 转换为DataFrame
                    holding_df = pd.DataFrame(holding_data)
                    holding_df['trade_date'] = pd.to_datetime(holding_df['trade_date'])

                    # 将持仓字段转换为数值类型
                    for col in ['total_long_hld', 'total_short_hld', 'total_long_chg', 'total_short_chg']:
                        holding_df[col] = holding_df[col].astype(float)

                    logger.info(f"{fut_type} 持仓数据: {len(holding_df)} 行")

                    # 按交易日聚合所有合约的数据
                    daily_agg = holding_df.groupby('trade_date').agg({
                        'total_long_hld': 'sum',
                        'total_short_hld': 'sum',
                        'total_long_chg': 'sum',
                        'total_short_chg': 'sum'
                    }).reset_index()

                    # 计算该期货类型的指标
                    for _, row in daily_agg.iterrows():
                        date = row['trade_date']
                        total_long_hld = row['total_long_hld']
                        total_short_hld = row['total_short_hld']
                        total_long_chg = row['total_long_chg']
                        total_short_chg = row['total_short_chg']

                        # 净多头持仓
                        net_long = total_long_hld - total_short_hld
                        future_net_long[fut_type][date] = net_long

                        # 净多头持仓变化
                        net_chg = total_long_chg - total_short_chg
                        future_net_chg[fut_type][date] = net_chg

                        # 多空力量对比
                        ratio = total_long_hld / total_short_hld if total_short_hld > 0 else None
                        future_ratio[fut_type][date] = ratio

                except Exception as e:
                    logger.error(f"处理 {fut_type} 期货会员持仓时出错: {e}")
                    import traceback
                    logger.error(f"详细错误信息: {traceback.format_exc()}")
                    continue

            # 创建包含所有期货类型的DataFrame
            results = {}

            # 获取所有日期的并集
            all_dates = set()
            for fut_type in future_types:
                all_dates.update(future_net_long[fut_type].keys())
                all_dates.update(future_net_chg[fut_type].keys())
                all_dates.update(future_ratio[fut_type].keys())

            if not all_dates:
                logger.warning("没有有效的会员持仓数据")
                return {}

            all_dates = sorted(all_dates)

            # 创建净多头持仓DataFrame
            net_long_data = {f'{fut_type}_MEMBER_POSITION_NET_LONG': [] for fut_type in future_types}
            for date in all_dates:
                for fut_type in future_types:
                    value = future_net_long[fut_type].get(date, None)
                    net_long_data[f'{fut_type}_MEMBER_POSITION_NET_LONG'].append(value)

            net_long_df = pd.DataFrame(net_long_data, index=all_dates)
            net_long_df.index.name = 'trade_date'
            results['MEMBER_POSITION_NET_LONG'] = net_long_df
            logger.info(f"净多头持仓计算完成，共 {len(net_long_df)} 个数据点")

            # 创建净多头持仓变化DataFrame
            net_chg_data = {f'{fut_type}_MEMBER_POSITION_NET_CHG': [] for fut_type in future_types}
            for date in all_dates:
                for fut_type in future_types:
                    value = future_net_chg[fut_type].get(date, None)
                    net_chg_data[f'{fut_type}_MEMBER_POSITION_NET_CHG'].append(value)

            net_chg_df = pd.DataFrame(net_chg_data, index=all_dates)
            net_chg_df.index.name = 'trade_date'
            results['MEMBER_POSITION_NET_CHG'] = net_chg_df
            logger.info(f"净多头持仓变化计算完成，共 {len(net_chg_df)} 个数据点")

            # 创建多空力量对比DataFrame
            ratio_data = {f'{fut_type}_MEMBER_POSITION_RATIO': [] for fut_type in future_types}
            for date in all_dates:
                for fut_type in future_types:
                    value = future_ratio[fut_type].get(date, None)
                    ratio_data[f'{fut_type}_MEMBER_POSITION_RATIO'].append(value)

            ratio_df = pd.DataFrame(ratio_data, index=all_dates)
            ratio_df.index.name = 'trade_date'
            results['MEMBER_POSITION_RATIO'] = ratio_df
            logger.info(f"多空力量对比计算完成，共 {len(ratio_df)} 个数据点")

            logger.info("股指期货会员持仓指标计算完成")
            return results

        except Exception as e:
            logger.error(f"股指期货会员持仓计算失败: {e}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def calculate_all_indicators(self) -> pd.DataFrame:
        """
        计算所有指数的所有指标

        包括：
        - 估值: 股权风险溢价 (EQUITY_RISK_PREMIUM) - 按指数分别计算
        - 估值: PE历史分位数 (PE_HIST) - 10年窗口，反向，按指数分别计算
        - 估值: PB历史分位数 (PB_HIST) - 10年窗口，反向，按指数分别计算
        - 资金: 主力资金净流入 (MAIN_NET_BUY) - 全市场
        - 资金: 融资余额 (MARGIN_BUY) - 全市场
        - 资金: 融资净买入 (MARGIN_NET_BUY) - 10日滚动累计，全市场
        - 技术: 90日均线上个股占比 (UPPER_MA90_RATIO) - 全市场
        - 技术: 布林带突破信号 (UPPER_BOLL_INDEX/LOWER_BOLL_INDEX) - 按指数分别计算
        - 技术: 新高新低差值 (NEW_HIGH_NEW_LOW_DIFF) - 全市场，矩阵优化计算
        - 情绪: 股指基差 (BASIS) - 包含IF/IC/IH/IM期货与对应指数的加权平均价差（四列）
        - 情绪: 期权认沽购比 (AMT_CALL_PUT_RATIO) - 基于成交额的认沽购比（十四列）
        - 情绪: 期权认沽购比 (OI_CALL_PUT_RATIO) - 基于持仓量的认沽购比（十四列）
        - 情绪: 会员净多头持仓 (MEMBER_POSITION_NET_LONG) - IF/IC/IH/IM期货会员净多头持仓（四列）
        - 情绪: 会员净多头持仓变化 (MEMBER_POSITION_NET_CHG) - IF/IC/IH/IM期货会员净多头持仓变化（四列）
        - 情绪: 会员多空力量对比 (MEMBER_POSITION_RATIO) - IF/IC/IH/IM期货会员多头/空头持仓比例（四列）

        Returns:
            包含所有指数所有指标的DataFrame
        """
        logger.info("开始计算所有指数的市场监控指标...")

        # 确保数据库连接
        if not self.connect_database():
            logger.error("无法连接数据库")
            return pd.DataFrame()

        results = {}

        # 为每个指数分别计算指标
        for ts_code, index_name in self.indexes.items():
            logger.info(f"开始计算 {index_name} ({ts_code}) 的指标...")

            # 计算股权风险溢价
            erp = self.calculate_equity_risk_premium(ts_code)
            if not erp.empty:
                results[f'EQUITY_RISK_PREMIUM_{ts_code}'] = erp

            # 计算PE历史分位数
            pe_hist = self.calculate_pe_hist_quantile(ts_code)
            if not pe_hist.empty:
                results[f'PE_HIST_{ts_code}'] = pe_hist

                # 计算PB历史分位数
            pb_hist = self.calculate_pb_hist_quantile(ts_code)
            if not pb_hist.empty:
                results[f'PB_HIST_{ts_code}'] = pb_hist

        # 计算全市场的资金指标
        logger.info("开始计算全市场资金指标...")

        # 计算主力资金净流入
        main_net_buy = self.calculate_main_net_buy()
        if not main_net_buy.empty:
            results['MAIN_NET_BUY'] = main_net_buy

        # 计算融资买入额指标
        margin_buy, margin_net_buy = self.calculate_margin_buy()
        if not margin_buy.empty:
            results['MARGIN_BUY'] = margin_buy
        if not margin_net_buy.empty:
            results['MARGIN_NET_BUY'] = margin_net_buy

        # 计算技术指标
        logger.info("开始计算技术指标...")

        # 计算90日均线上个股占比
        upper_ma90_ratio = self.calculate_upper_ma90_ratio()
        if not upper_ma90_ratio.empty:
            results['UPPER_MA90_RATIO'] = upper_ma90_ratio

        # 为每个指数计算布林带突破信号
        for ts_code in self.indexes.keys():
            upper_boll, lower_boll = self.calculate_boll_index_signals(ts_code)
            if not upper_boll.empty:
                results[f'UPPER_BOLL_INDEX_{ts_code}'] = upper_boll
            if not lower_boll.empty:
                results[f'LOWER_BOLL_INDEX_{ts_code}'] = lower_boll

        # 计算新高新低差值
        new_high_low_diff = self.calculate_new_high_new_low_diff()
        if not new_high_low_diff.empty:
            results['NEW_HIGH_NEW_LOW_DIFF'] = new_high_low_diff

        # 计算股指基差 - 现在返回包含四个列的DataFrame
        basis_df = self.calculate_basis()
        if not basis_df.empty:
            results['BASIS'] = basis_df

        # 计算期权认沽购比 - 返回包含两个DataFrame的字典
        cpr_results = self.calculate_call_put_ratio()
        if cpr_results:
            results['AMT_CALL_PUT_RATIO'] = cpr_results['AMT_CALL_PUT_RATIO']
            results['OI_CALL_PUT_RATIO'] = cpr_results['OI_CALL_PUT_RATIO']

        # 计算股指期货会员持仓 - 现在返回三个DataFrame，每个包含四个期货类型的列
        member_position_results = self.calculate_member_position()
        for mp_key, mp_df in member_position_results.items():
            if not mp_df.empty:
                results[mp_key] = mp_df

        # 保存每个指标到单独的CSV文件
        if results:
            self.save_individual_indicators(results)

            try:
                # 调试信息
                logger.info(f"准备合并 {len(results)} 个指标")
                for name, series in results.items():
                    logger.info(f"  {name}: {len(series)} 行, 索引类型: {type(series.index)}, 重复索引: {series.index.duplicated().sum()}")

                # 简化合并策略：直接concat所有Series
                result_df = pd.concat(results.values(), axis=1, keys=results.keys(), sort=True)
                result_df.index.name = 'trade_date'

                # 去除完全重复的行（所有指标都为NaN的行）
                result_df = result_df.dropna(how='all')

                logger.info(f"所有指数指标计算完成，最终结果包含 {len(result_df)} 行数据，{len(result_df.columns)} 个指标")
                return result_df

            except Exception as e:
                logger.error(f"合并指标数据失败: {e}")
                import traceback
                logger.error(f"详细错误信息: {traceback.format_exc()}")
                return pd.DataFrame()
        else:
            logger.warning("没有成功计算任何指标")
            return pd.DataFrame()

    def save_to_csv(self, df: pd.DataFrame, output_file: str = 'market_indicators.csv'):
        """
        保存结果到CSV文件

        Args:
            df: 结果DataFrame
            output_file: 输出文件名（会自动放到输出目录中）
        """
        try:
            full_path = os.path.join(self.output_dir, output_file)
            df.to_csv(full_path, encoding='utf-8-sig')
            logger.info(f"结果已保存到 {full_path}，包含 {len(df)} 行数据")
        except Exception as e:
            logger.error(f"保存CSV文件失败: {e}")

    def save_individual_indicators(self, results: Dict[str, Union[pd.Series, pd.DataFrame]]):
        """
        将每个指标单独保存为CSV文件

        Args:
            results: 指标名称到Series或DataFrame的映射字典
        """
        logger.info(f"开始保存 {len(results)} 个单独的指标文件...")

        saved_count = 0
        for indicator_name, data in results.items():
            if not data.empty:
                try:
                    # 处理Series或DataFrame
                    if isinstance(data, pd.Series):
                        # 为Series创建DataFrame格式
                        df = data.to_frame(name=indicator_name)
                        df.index.name = 'trade_date'
                    else:
                        # DataFrame直接使用
                        df = data

                    # 保存文件名
                    filename = f"{indicator_name}.csv"
                    self.save_to_csv(df, filename)
                    saved_count += 1
                except Exception as e:
                    logger.error(f"保存指标 {indicator_name} 失败: {e}")

        logger.info(f"成功保存 {saved_count} 个指标文件到 {self.output_dir} 目录")

    def calculate_single_indicator(self, indicator_name: str, **kwargs) -> pd.Series:
        """
        计算单个指标

        Args:
            indicator_name: 指标名称
            **kwargs: 额外的参数（如指数代码等）

        Returns:
            计算结果Series
        """
        logger.info(f"开始计算单个指标: {indicator_name}")

        try:
            # 连接数据库
            if not self.connect_database():
                raise Exception("数据库连接失败")

            # 根据指标名称调用相应的计算方法
            if indicator_name.startswith('EQUITY_RISK_PREMIUM_'):
                ts_code = indicator_name.replace('EQUITY_RISK_PREMIUM_', '')
                if ts_code in self.indexes:
                    result = self.calculate_equity_risk_premium(ts_code)
                else:
                    raise ValueError(f"不支持的指数代码: {ts_code}")

            elif indicator_name.startswith('PE_HIST_'):
                ts_code = indicator_name.replace('PE_HIST_', '')
                if ts_code in self.indexes:
                    result = self.calculate_pe_hist_quantile(ts_code)
                else:
                    raise ValueError(f"不支持的指数代码: {ts_code}")

            elif indicator_name.startswith('PB_HIST_'):
                ts_code = indicator_name.replace('PB_HIST_', '')
                if ts_code in self.indexes:
                    result = self.calculate_pb_hist_quantile(ts_code)
                else:
                    raise ValueError(f"不支持的指数代码: {ts_code}")

            elif indicator_name == 'MAIN_NET_BUY':
                result = self.calculate_main_net_buy()

            elif indicator_name in ['MARGIN_BUY', 'MARGIN_NET_BUY']:
                margin_buy, margin_net_buy = self.calculate_margin_buy()
                if indicator_name == 'MARGIN_BUY':
                    result = margin_buy
                else:
                    result = margin_net_buy

            elif indicator_name == 'UPPER_MA90_RATIO':
                result = self.calculate_upper_ma90_ratio()

            elif indicator_name.startswith('UPPER_BOLL_INDEX_'):
                ts_code = indicator_name.replace('UPPER_BOLL_INDEX_', '')
                if ts_code in self.indexes:
                    upper_boll, _ = self.calculate_boll_index_signals(ts_code)
                    result = upper_boll
                else:
                    raise ValueError(f"不支持的指数代码: {ts_code}")

            elif indicator_name.startswith('LOWER_BOLL_INDEX_'):
                ts_code = indicator_name.replace('LOWER_BOLL_INDEX_', '')
                if ts_code in self.indexes:
                    _, lower_boll = self.calculate_boll_index_signals(ts_code)
                    result = lower_boll
                else:
                    raise ValueError(f"不支持的指数代码: {ts_code}")

            elif indicator_name == 'NEW_HIGH_NEW_LOW_DIFF':
                result = self.calculate_new_high_new_low_diff()

            elif indicator_name == 'BASIS':
                # BASIS现在返回包含四个列的DataFrame，直接计算并保存
                basis_df = self.calculate_basis()
                if not basis_df.empty:
                    # 保存包含四个列的基差DataFrame
                    self.save_to_csv(basis_df, "BASIS.csv")
                    print(f"已保存 BASIS.csv ({len(basis_df)} 个数据点)")
                # 返回一个空的Series，因为已经保存了文件
                return pd.Series(dtype=float)

            elif indicator_name == 'CALL_PUT_RATIO':
                # CALL_PUT_RATIO返回包含两个DataFrame的字典，直接计算并保存
                cpr_results = self.calculate_call_put_ratio()
                if cpr_results:
                    # 保存基于成交额的CPR
                    amt_df = cpr_results['AMT_CALL_PUT_RATIO']
                    if not amt_df.empty:
                        self.save_to_csv(amt_df, "AMT_CALL_PUT_RATIO.csv")
                        print(f"已保存 AMT_CALL_PUT_RATIO.csv ({len(amt_df)} 个数据点)")

                    # 保存基于持仓量的CPR
                    oi_df = cpr_results['OI_CALL_PUT_RATIO']
                    if not oi_df.empty:
                        self.save_to_csv(oi_df, "OI_CALL_PUT_RATIO.csv")
                        print(f"已保存 OI_CALL_PUT_RATIO.csv ({len(oi_df)} 个数据点)")
                # 返回一个空的Series，因为已经保存了文件
                return pd.Series(dtype=float)

            elif indicator_name == 'MEMBER_POSITION':
                # MEMBER_POSITION返回三个会员持仓DataFrame，直接计算并保存所有三个指标
                mp_results = self.calculate_member_position()
                for mp_key, mp_df in mp_results.items():
                    if not mp_df.empty:
                        # 保存每个会员持仓指标DataFrame
                        self.save_to_csv(mp_df, f"{mp_key}.csv")
                        print(f"已保存 {mp_key}.csv ({len(mp_df)} 个数据点)")
                # 返回一个空的Series，因为已经保存了所有文件
                return pd.Series(dtype=float)

            elif indicator_name in ['IF_BASIS', 'IC_BASIS', 'IH_BASIS', 'IM_BASIS']:
                # 计算所有基差DataFrame，然后返回指定的列作为Series
                basis_df = self.calculate_basis()
                if not basis_df.empty and indicator_name in basis_df.columns:
                    result = basis_df[indicator_name]
                else:
                    raise ValueError(f"未找到基差指标: {indicator_name}")

            elif indicator_name in ['MEMBER_POSITION_NET_LONG', 'MEMBER_POSITION_NET_CHG', 'MEMBER_POSITION_RATIO']:
                # 计算所有会员持仓指标，然后返回指定的一个DataFrame
                mp_results = self.calculate_member_position()
                if indicator_name in mp_results:
                    result = mp_results[indicator_name]
                else:
                    raise ValueError(f"未找到会员持仓指标: {indicator_name}")

            else:
                raise ValueError(f"不支持的指标名称: {indicator_name}")

            if result.empty:
                logger.warning(f"指标 {indicator_name} 计算结果为空")
            else:
                logger.info(f"指标 {indicator_name} 计算完成，共 {len(result)} 个数据点")

            return result

        except Exception as e:
            logger.error(f"计算单个指标 {indicator_name} 失败: {e}")
            return pd.Series(dtype=float)

    def close(self):
        """关闭数据库连接"""
        if self.reader:
            self.reader.close()
            logger.info("数据库连接已关闭")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='市场监控指标计算器')
    parser.add_argument('--mode', choices=['all', 'single'], default='all',
                       help='计算模式：all（计算所有指标）或 single（计算单个指标）')
    parser.add_argument('--indicator', type=str,
                       help='要计算的单个指标名称（当mode=single时需要）')
    parser.add_argument('--output-dir', type=str, default='indicators_output',
                       help='输出目录名称')

    args = parser.parse_args()

    logger.info(f"市场监控指标计算器启动 - 模式: {args.mode}")

    calculator = MarketIndicatorsCalculator(output_dir=args.output_dir)

    try:
        if args.mode == 'single':
            # 计算单个指标
            if not args.indicator:
                print("错误: 当使用--mode single时，必须指定--indicator参数")
                print("\n支持的指标名称:")
                print("估值指标:")
                for ts_code in calculator.indexes.keys():
                    print(f"  - EQUITY_RISK_PREMIUM_{ts_code} (股权风险溢价)")
                    print(f"  - PE_HIST_{ts_code} (PE历史分位数)")
                    print(f"  - PB_HIST_{ts_code} (PB历史分位数)")
                print("资金指标:")
                print("  - MAIN_NET_BUY (主力资金净流入)")
                print("  - MARGIN_BUY (融资余额)")
                print("  - MARGIN_NET_BUY (融资净买入)")
                print("技术指标:")
                print("  - UPPER_MA90_RATIO (90日均线上个股占比)")
                print("  - NEW_HIGH_NEW_LOW_DIFF (新高新低差值)")
                for ts_code in calculator.indexes.keys():
                    print(f"  - UPPER_BOLL_INDEX_{ts_code} (布林带上轨突破)")
                    print(f"  - LOWER_BOLL_INDEX_{ts_code} (布林带下轨突破)")
                print("情绪指标:")
                print("  - BASIS (股指基差 - 输出一个CSV文件，四列: IF_BASIS, IC_BASIS, IH_BASIS, IM_BASIS)")
                print("  - CALL_PUT_RATIO (期权认沽购比 - 输出两个CSV文件: AMT_CALL_PUT_RATIO.csv和OI_CALL_PUT_RATIO.csv)")
                print("  - IF_BASIS (IF期货基差)")
                print("  - IC_BASIS (IC期货基差)")
                print("  - IH_BASIS (IH期货基差)")
                print("  - IM_BASIS (IM期货基差)")
                print("  - MEMBER_POSITION (期货会员持仓 - 输出三个CSV文件，每文件四列: IF/IC/IH/IM数据)")
                print("  - MEMBER_POSITION_NET_LONG (会员净多头持仓 - 四列: IF/IC/IH/IM)")
                print("  - MEMBER_POSITION_NET_CHG (会员净多头持仓变化 - 四列: IF/IC/IH/IM)")
                print("  - MEMBER_POSITION_RATIO (会员多空力量对比 - 四列: IF/IC/IH/IM)")
                return

            print(f"计算单个指标: {args.indicator}")
            result = calculator.calculate_single_indicator(args.indicator)

            if not result.empty:
                # 保存单个指标
                if isinstance(result, pd.DataFrame):
                    df = result
                else:
                    df = result.to_frame(name=args.indicator)
                    df.index.name = 'trade_date'
                calculator.save_to_csv(df, f"{args.indicator}.csv")

                print(f"\n指标 {args.indicator} 计算完成:")
                print(f"数据点数量: {len(result)}")
                print(f"时间范围: {result.index.min()} 到 {result.index.max()}")
                if len(result) > 0:
                    if isinstance(result, pd.DataFrame):
                        print(f"列数: {len(result.columns)}")
                        print(f"最新值示例 ({result.index[-1].strftime('%Y-%m-%d')}):")
                        for col in result.columns[:4]:  # 只显示前4列的值
                            value = result.loc[result.index[-1], col]
                            if pd.notna(value):
                                print(f"  {col}: {value:.4f}")
                    else:
                        print(f"最新值 ({result.index[-1].strftime('%Y-%m-%d')}): {result.iloc[-1]:.4f}")
            else:
                print(f"指标 {args.indicator} 计算失败或结果为空")

        else:
            # 计算所有指标
            results = calculator.calculate_all_indicators()

            if not results.empty:
                # 保存合并结果
                calculator.save_to_csv(results, 'market_indicators_combined.csv')

                # 显示结果摘要
                print("\n计算结果摘要:")
                print(f"数据时间范围: {results.index.min()} 到 {results.index.max()}")
                print(f"总数据行数: {len(results)}")
                print(f"指标数量: {len(results.columns)}")
                print(f"计算的指数: {list(calculator.indexes.keys())}")
                print(f"输出目录: {calculator.output_dir}")
                print(f"单个指标文件已保存到: {calculator.output_dir}/")

                # 按指数分组显示指标
                for ts_code, index_name in calculator.indexes.items():
                    index_columns = [col for col in results.columns if ts_code in col]
                    if index_columns:
                        print(f"\n{index_name} ({ts_code}) 指标:")
                        for col in index_columns:
                            print(f"  - {col}")

                # 显示最新的数据
                latest_data = results.iloc[-1] if len(results) > 0 else None
                if latest_data is not None:
                    print(f"\n最新数据 ({results.index[-1].strftime('%Y-%m-%d')}):")
                    for col in results.columns:
                        value = latest_data[col]
                        if not pd.isna(value):
                            print(f"  {col}: {value:.4f}")
                        else:
                            print(f"  {col}: N/A")
            else:
                logger.warning("没有生成任何结果")

    except Exception as e:
        logger.error(f"程序执行出错: {e}")
        print(f"程序执行出错: {e}")
    finally:
        calculator.close()

    logger.info("程序执行完成")


if __name__ == "__main__":
    main()
