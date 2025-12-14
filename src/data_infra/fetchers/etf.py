"""
ETF 资金流获取器

动态从 fund_etf_basic 获取跟踪各宽基指数的 ETF，
计算净申赎资金流 = Δ份额 × NAV（每只ETF分别计算再汇总）。

设计说明：
- 通过 fund_etf_basic.index_code 动态枚举跟踪目标指数的所有 ETF
- 资金流 = 每只 ETF 的 (今日份额 - 昨日份额) × 今日NAV，再按指数汇总
- 这代表真正的"净申赎资金流"，不包含价格波动导致的AUM变化
- 合并基础资金流和动量指标到一个 Fetcher，避免重复查询

单位说明：
- fd_share：万份（Tushare fund_share 表的原始单位）
- unit_nav：元/份
- 资金流：亿元（万份 × 元/份 = 万元，再 /1e4 = 亿元）
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry
from data_infra.cleaners.transforms import (
    rolling_zscore, rolling_percentile, rolling_slope, ema, winsorize,
)


# 需要跟踪的宽基指数（自动获取所有跟踪这些指数的 ETF）
TRACKED_INDICES = {
    '000016.SH': 'SZ50',      # 上证50
    '000300.SH': 'HS300',     # 沪深300
    '399300.SZ': 'HS300',     # 沪深300（深交所代码）
    '000905.SH': 'ZZ500',     # 中证500
    '399905.SZ': 'ZZ500',     # 中证500（深交所代码）
    '399006.SZ': 'CYB',       # 创业板指
    '399102.SZ': 'CYB',       # 创业板综
    '399673.SZ': 'CYB',       # 创业板50
    '000852.SH': 'ZZ1000',    # 中证1000
    '399852.SZ': 'ZZ1000',    # 中证1000（深交所代码）
    '000688.SH': 'KC50',      # 科创50
}

# 去重后的指数名称列表（用于遍历）
UNIQUE_INDEX_NAMES = list(set(TRACKED_INDICES.values()))


@FetcherRegistry.register
class ETFFlowFetcher(BaseFetcher):
    """ETF 资金流综合获取器
    
    动态获取跟踪各宽基指数的所有 ETF，计算：
    1. 净申赎资金流 = Δ份额 × NAV（亿元）
    2. 动量指标（Z-Score、累计流入、分位数等）
    
    合并了原 ETFFlowFetcher 和 ETFFlowMomentumFetcher 的功能，
    避免重复查询 fund_share 和 fund_nav。
    
    关键修正：
    - 资金流是每只 ETF 分别算 (Δ份额 × NAV) 再汇总，而非 Δ(AUM)
    - Δ(AUM) 会混入价格波动导致的市值变化，不是真正的资金流
    """
    
    name = "etf_flow"
    frequency = "daily"
    output_subdir = "daily"
    
    def _get_etf_list(self) -> pd.DataFrame:
        """从 fund_etf_basic 动态获取跟踪各指数的 ETF 列表
        
        注意：
        - fund_etf_basic 表无 delist_date 字段
        - 使用 status 字段判断存续状态（L=上市，D=退市）
        - 返回所有ETF，在后续处理中根据 status 和 list_date 过滤
        """
        index_codes = list(TRACKED_INDICES.keys())
        codes_str = "', '".join(index_codes)
        
        query = f"""
        SELECT ts_code, index_code, name, list_date, status
        FROM tushare.fund_etf_basic
        WHERE index_code IN ('{codes_str}')
        """
        return self.query(query)
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 ETF 份额和 NAV 数据，返回合并后的 DataFrame
        
        返回列：trade_date, ts_code, index_code, index_name, fd_share, unit_nav
        """
        # 1. 动态获取 ETF 列表
        etf_list = self._get_etf_list()
        if etf_list.empty:
            self.logger.warning("No ETF found in fund_etf_basic")
            return pd.DataFrame()
        
        self.logger.info(f"Found {len(etf_list)} ETFs tracking {len(UNIQUE_INDEX_NAMES)} indices")
        
        etf_codes = etf_list['ts_code'].tolist()
        codes_str = "', '".join(etf_codes)
        
        # 2. 获取份额数据
        share_query = f"""
        SELECT trade_date, ts_code, fd_share
        FROM tushare.fund_share
        WHERE ts_code IN ('{codes_str}')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        ORDER BY trade_date, ts_code
        """
        share_df = self.query(share_query)
        
        # 3. 获取 NAV 数据
        nav_query = f"""
        SELECT nav_date as trade_date, ts_code, unit_nav
        FROM tushare.fund_nav
        WHERE ts_code IN ('{codes_str}')
          AND nav_date >= '{start_date}'
          AND nav_date <= '{end_date}'
        ORDER BY nav_date, ts_code
        """
        nav_df = self.query(nav_query)
        
        if share_df.empty:
            self.logger.warning("No ETF share data found")
            return pd.DataFrame()
        
        # 4. 合并 ETF 列表信息（包含上市日期和状态）
        share_df = share_df.merge(
            etf_list[['ts_code', 'index_code', 'list_date', 'status']], 
            on='ts_code', 
            how='left'
        )
        
        # 5. 过滤：只保留该日期ETF在市的记录
        # list_date: 上市日期，status: L=上市，D=退市
        share_df['list_date'] = pd.to_datetime(share_df['list_date'])
        
        # 过滤条件：trade_date >= list_date AND status = 'L'（或 status 为空视为在市）
        mask = (share_df['trade_date'] >= share_df['list_date']) & \
               (share_df['status'].isna() | (share_df['status'] == 'L'))
        
        filtered_count = len(share_df) - mask.sum()
        if filtered_count > 0:
            self.logger.info(f"Filtered {filtered_count} records for ETFs not listed on trade_date")
        
        share_df = share_df[mask].copy()
        share_df = share_df.drop(columns=['list_date', 'status'])
        
        # 6. 添加指数名称映射
        share_df['index_name'] = share_df['index_code'].map(TRACKED_INDICES)
        
        # 6. 合并 NAV（先按 ts_code 前向填充，再 merge）
        share_df['trade_date'] = pd.to_datetime(share_df['trade_date'])
        share_df['fd_share'] = share_df['fd_share'].astype(float)
        
        if not nav_df.empty:
            nav_df['trade_date'] = pd.to_datetime(nav_df['trade_date'])
            nav_df['unit_nav'] = nav_df['unit_nav'].astype(float)
            
            # 按 ts_code 排序后前向填充 NAV（处理缺失日期）
            nav_df = nav_df.sort_values(['ts_code', 'trade_date'])
            nav_df['unit_nav'] = nav_df.groupby('ts_code')['unit_nav'].ffill()
            
            # 合并 NAV 到 share_df
            share_df = share_df.merge(
                nav_df[['trade_date', 'ts_code', 'unit_nav']],
                on=['trade_date', 'ts_code'],
                how='left'
            )
            
            # 对于 merge 后仍缺失的 NAV，按 ts_code 前向填充
            share_df = share_df.sort_values(['ts_code', 'trade_date'])
            share_df['unit_nav'] = share_df.groupby('ts_code')['unit_nav'].ffill()
            
            # 仍有缺失的（如该 ETF 完全无 NAV 数据），用 1.0 兜底并警告
            missing_nav = share_df['unit_nav'].isna().sum()
            if missing_nav > 0:
                self.logger.warning(f"{missing_nav} records have no NAV, using 1.0 as fallback")
                share_df['unit_nav'] = share_df['unit_nav'].fillna(1.0)
        else:
            self.logger.warning("No NAV data found, using fd_share only")
            share_df['unit_nav'] = 1.0
        
        return share_df
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算净申赎资金流和动量指标
        
        核心逻辑：
        1. 每只 ETF 分别计算 Δ份额
        2. 资金流 = Δ份额 × 当日 NAV（不是 Δ(份额×NAV)）
        3. 按指数汇总
        """
        if df.empty:
            return pd.DataFrame()
        
        # 确保排序正确
        df = df.sort_values(['ts_code', 'trade_date'])
        
        # ========== 核心修正：每只 ETF 分别计算 Δ份额，再乘 NAV ==========
        # fd_share 单位：万份
        # unit_nav 单位：元/份
        # 资金流 = Δ份额(万份) × NAV(元/份) = 万元，再 /1e4 = 亿元
        
        df['share_change'] = df.groupby('ts_code')['fd_share'].diff()  # 万份
        df['flow_amount'] = df['share_change'] * df['unit_nav'] / 1e4  # 亿元
        
        # ========== Part 1: 按指数分组汇总 ==========
        daily_by_index = df.groupby(['trade_date', 'index_name']).agg({
            'fd_share': 'sum',           # 总份额（万份）
            'share_change': 'sum',       # 份额变化（万份）
            'flow_amount': 'sum',        # 资金流（亿元）
        }).reset_index()
        
        # 透视为宽表
        share_pivot = daily_by_index.pivot(
            index='trade_date', columns='index_name', values='fd_share'
        )
        share_chg_pivot = daily_by_index.pivot(
            index='trade_date', columns='index_name', values='share_change'
        )
        flow_pivot = daily_by_index.pivot(
            index='trade_date', columns='index_name', values='flow_amount'
        )
        
        final_results = {}
        
        for idx_name in UNIQUE_INDEX_NAMES:
            if idx_name not in share_pivot.columns:
                continue
            
            share_series = share_pivot[idx_name]
            share_chg = share_chg_pivot[idx_name] if idx_name in share_chg_pivot.columns else share_series.diff()
            flow = flow_pivot[idx_name] if idx_name in flow_pivot.columns else share_chg
            
            # 份额变化（万份）
            final_results[f'{idx_name}_Share_Chg'] = share_chg
            
            # 资金流（亿元）
            final_results[f'{idx_name}_Flow_Amount'] = flow
            
            # 份额变化率
            final_results[f'{idx_name}_Share_ChgPct'] = share_series.pct_change()
            
            # 5日累计份额变化（万份）
            final_results[f'{idx_name}_Share_Chg_5D'] = share_chg.rolling(5).sum()
            
            # 5日累计资金流（亿元）
            final_results[f'{idx_name}_Flow_5D'] = flow.rolling(5).sum()
        
        # ========== Part 2: 全市场宽基汇总 ==========
        daily_total = df.groupby('trade_date').agg({
            'fd_share': 'sum',
            'share_change': 'sum',
            'flow_amount': 'sum',
        }).sort_index()
        
        total_share = daily_total['fd_share']         # 万份
        total_share_chg = daily_total['share_change'] # 万份
        total_flow = daily_total['flow_amount']       # 亿元
        
        # 宽基汇总指标
        final_results['Broad_ETF_Share_Chg'] = total_share_chg            # 万份
        final_results['Broad_ETF_Share_ChgPct'] = total_share.pct_change()
        final_results['Broad_ETF_Flow_Amount'] = total_flow               # 亿元
        
        # ========== Part 3: 动量指标（基于全市场资金流） ==========
        flow = total_flow
        share_chg = total_share_chg
        
        # 资金流 Z-Score
        final_results['ETF_Flow_ZScore'] = rolling_zscore(flow, 60)
        
        # 份额变化 Z-Score
        final_results['ETF_Share_ZScore'] = rolling_zscore(share_chg, 60)
        
        # 5日/20日累计资金流（亿元）
        final_results['ETF_Flow_5D_Sum'] = flow.rolling(5).sum()
        final_results['ETF_Flow_20D_Sum'] = flow.rolling(20).sum()
        
        # 资金流动量（5日均值 / 20日均值）
        ma5 = flow.rolling(5).mean()
        ma20 = flow.rolling(20).mean()
        final_results['ETF_Flow_Momentum'] = ma5 / ma20.replace(0, np.nan)
        
        # 资金流历史分位
        final_results['ETF_Flow_Percentile'] = rolling_percentile(flow, 252)
        
        # ========== Part 4: 新增特征（使用更多 transforms 函数） ==========
        # 资金流 EMA 平滑（减少噪音）
        final_results['ETF_Flow_EMA_10'] = ema(flow, span=10)
        final_results['ETF_Flow_EMA_20'] = ema(flow, span=20)
        
        # 资金流去极值后的 Z-Score（更稳健）
        flow_winsorized = winsorize(flow, window=60, n_std=3.0)
        final_results['ETF_Flow_Winsorized_ZScore'] = rolling_zscore(flow_winsorized, 60)
        
        # 资金流斜率（趋势方向）
        final_results['ETF_Flow_Slope_20D'] = rolling_slope(flow, window=20, method="ols")
        final_results['ETF_Flow_Slope_60D'] = rolling_slope(flow, window=60, method="ols")
        
        # 资金流加速度（斜率变化）
        slope_20 = final_results['ETF_Flow_Slope_20D']
        slope_60 = final_results['ETF_Flow_Slope_60D']
        final_results['ETF_Flow_Acceleration'] = slope_20 - slope_60
        
        # 构建输出 DataFrame，索引为交易日期
        output_df = pd.DataFrame(final_results, index=share_pivot.index)
        output_df.index = pd.to_datetime(output_df.index)
        output_df.index.name = "trade_date"
        return output_df


# 保留别名以兼容旧代码
ETFFlowMomentumFetcher = ETFFlowFetcher
