"""
指数层面基本面指标 Fetcher

数据来源：
- tushare.index_weight (指数成分股权重)
- tushare.stock_dailybasic (个股PE/PB)
- tushare.fina_indicator (财务指标ROE等)

产出指标：
- 指数加权PE/PB
- 指数加权ROE
- 指数加权PEG
- 指数盈利增速
"""

import pandas as pd
import numpy as np
from typing import Optional, List
from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class IndexFundamentalFetcher(BaseFetcher):
    """
    指数层面基本面指标（PE/PB）
    
    计算逻辑：
    1. 获取指数成分股权重
    2. 获取成分股PE/PB
    3. 按权重加权计算指数层面指标（使用倒数加权法）
    
    注意：
    - 内部窗口限制为 60 天权重 + 30 天估值，但会与 start_date/end_date 取交集
    - 输出按 trade_date 索引
    """
    
    name = 'index_fundamental'
    frequency = 'daily'
    output_subdir = 'daily'
    
    # 目标指数
    TARGET_INDICES = [
        '000300.SH',  # 沪深300
        '000905.SH',  # 中证500
        '000852.SH',  # 中证1000
        '000016.SH',  # 上证50
    ]
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取成分股数据
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
            
        Notes
        -----
        **PIT处理**: 对于每个交易日，只使用该日期之前最近一次公布的权重数据，
        避免使用未来才公布的权重信息。
        """
        indices_str = "','".join(self.TARGET_INDICES)
        
        # 获取成分股权重（PIT处理：每个交易日使用该日之前最近的权重）
        query = f"""
        WITH trade_dates AS (
            -- 获取所有交易日
            SELECT DISTINCT trade_date
            FROM tushare.stock_dailybasic
            WHERE trade_date >= '{start_date}' AND trade_date <= '{end_date}'
        ),
        weight_dates AS (
            -- 获取所有权重公布日期
            SELECT DISTINCT index_code, trade_date as weight_date
            FROM tushare.index_weight
            WHERE index_code IN ('{indices_str}')
              AND trade_date >= GREATEST('{start_date}'::date - INTERVAL '90 days', '2010-01-01'::date)
              AND trade_date <= '{end_date}'
        ),
        pit_weight_mapping AS (
            -- 对每个交易日，找到该日之前最近的权重公布日期（PIT）
            SELECT 
                t.trade_date,
                w.index_code,
                MAX(w.weight_date) as effective_weight_date
            FROM trade_dates t
            CROSS JOIN (SELECT DISTINCT index_code FROM weight_dates) idx
            LEFT JOIN weight_dates w 
                ON w.index_code = idx.index_code 
                AND w.weight_date <= t.trade_date  -- PIT: 只用该日之前的权重
            GROUP BY t.trade_date, w.index_code
        ),
        pit_weights AS (
            -- 获取PIT权重数据
            SELECT 
                m.trade_date,
                iw.index_code,
                iw.con_code,
                iw.weight
            FROM pit_weight_mapping m
            JOIN tushare.index_weight iw 
                ON iw.index_code = m.index_code 
                AND iw.trade_date = m.effective_weight_date
            WHERE m.effective_weight_date IS NOT NULL
        ),
        stock_data AS (
            SELECT 
                sd.ts_code,
                sd.trade_date,
                sd.pe_ttm,
                sd.pb,
                sd.total_mv
            FROM tushare.stock_dailybasic sd
            WHERE sd.trade_date >= '{start_date}'
              AND sd.trade_date <= '{end_date}'
              AND sd.pe_ttm IS NOT NULL
              AND sd.pe_ttm > 0
              AND sd.pe_ttm < 500  -- 排除异常值
        )
        SELECT 
            w.index_code,
            sd.trade_date,
            w.con_code,
            w.weight,
            sd.pe_ttm,
            sd.pb,
            sd.total_mv
        FROM pit_weights w
        JOIN stock_data sd 
            ON w.con_code = sd.ts_code 
            AND w.trade_date = sd.trade_date
        ORDER BY sd.trade_date, w.index_code, w.weight DESC
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算指数层面基本面指标"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        
        # 转换 Decimal 类型为 float，避免运算错误
        for col in ['weight', 'pe_ttm', 'pb', 'total_mv']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        results = []
        
        for date in df['trade_date'].unique():
            day_df = df[df['trade_date'] == date]
            day_results = {'trade_date': date}
            
            for idx in self.TARGET_INDICES:
                idx_df = day_df[day_df['index_code'] == idx].copy()
                
                if idx_df.empty or len(idx_df) < 10:
                    continue
                
                # 权重归一化
                total_weight = idx_df['weight'].sum()
                if total_weight <= 0:
                    continue
                idx_df['weight_norm'] = idx_df['weight'] / total_weight
                
                # 加权PE (倒数加权后再取倒数 = 更准确的加权)
                # E/P 加权 -> 再倒数
                idx_df['ep'] = 1 / idx_df['pe_ttm']
                weighted_ep = (idx_df['ep'] * idx_df['weight_norm']).sum()
                weighted_pe = 1 / weighted_ep if weighted_ep > 0 else np.nan
                
                # 加权PB（处理 pb <= 0 的情况）
                valid_pb = idx_df[idx_df['pb'] > 0].copy()
                if len(valid_pb) > 10:
                    valid_pb['weight_norm_pb'] = valid_pb['weight'] / valid_pb['weight'].sum()
                    valid_pb['bp'] = 1 / valid_pb['pb']
                    weighted_bp = (valid_pb['bp'] * valid_pb['weight_norm_pb']).sum()
                    weighted_pb = 1 / weighted_bp if weighted_bp > 0 else np.nan
                else:
                    weighted_pb = np.nan
                
                # 简单加权 (用于对比)
                simple_pe = (idx_df['pe_ttm'] * idx_df['weight_norm']).sum()
                simple_pb = (valid_pb['pb'] * valid_pb['weight_norm_pb']).sum() if len(valid_pb) > 10 else np.nan
                
                # PE分布统计
                pe_median = idx_df['pe_ttm'].median()
                pe_std = idx_df['pe_ttm'].std()
                
                # 覆盖率
                coverage = len(idx_df)
                
                idx_name = idx.split('.')[0]
                day_results.update({
                    f'{idx_name}_Weighted_PE': weighted_pe,
                    f'{idx_name}_Weighted_PB': weighted_pb,
                    f'{idx_name}_Simple_PE': simple_pe,
                    f'{idx_name}_PE_Median': pe_median,
                    f'{idx_name}_PE_Std': pe_std,
                    f'{idx_name}_Coverage': coverage,
                })
            
            if len(day_results) > 1:  # 至少有一个指数的数据
                results.append(day_results)
        
        if not results:
            return pd.DataFrame()
        
        result_df = pd.DataFrame(results)
        result_df = result_df.sort_values('trade_date').reset_index(drop=True)
        
        # 计算PE变化
        for idx in self.TARGET_INDICES:
            idx_name = idx.split('.')[0]
            col = f'{idx_name}_Weighted_PE'
            if col in result_df.columns:
                result_df[f'{col}_Change_5D'] = result_df[col].pct_change(5) * 100
                result_df[f'{col}_Percentile_1Y'] = result_df[col].rolling(252, min_periods=20).apply(
                    lambda x: (x.iloc[-1] <= x).mean() * 100 if len(x) > 0 else np.nan,
                    raw=False
                )
        
        # 设置索引
        result_df = result_df.set_index('trade_date')
        
        return result_df


@FetcherRegistry.register
class IndexROEFetcher(BaseFetcher):
    """
    指数层面ROE指标
    
    计算逻辑：
    1. 获取成分股最新ROE (TTM或最近季报)
    2. 按市值/权重加权
    
    注意：
    - 这是点时间快照指标，通常月度更新
    - 输出按 trade_date 索引
    - **PIT处理**: 使用 ann_date（公告日期）过滤，避免未来信息
    """
    
    name = 'index_roe'
    frequency = 'monthly'
    output_subdir = 'monthly'
    
    TARGET_INDICES = ['000300.SH', '000905.SH', '000852.SH', '000016.SH']
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取成分股ROE数据（PIT处理）
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
            
        Notes
        -----
        使用 ann_date <= end_date 确保只使用已公告的财报数据，避免未来信息泄露。
        """
        indices_str = "','".join(self.TARGET_INDICES)
        
        query = f"""
        WITH latest_weight_date AS (
            -- 先找到每个指数的最新权重日期
            SELECT 
                index_code,
                MAX(trade_date) as max_date
            FROM tushare.index_weight
            WHERE index_code IN ('{indices_str}')
              AND trade_date <= '{end_date}'
            GROUP BY index_code
        ),
        weights AS (
            -- 获取最新日期的所有成分股权重
            SELECT w.index_code, w.con_code, w.weight
            FROM tushare.index_weight w
            JOIN latest_weight_date lwd 
              ON w.index_code = lwd.index_code 
              AND w.trade_date = lwd.max_date
        ),
        latest_roe AS (
            SELECT 
                ts_code, ann_date, end_date, roe, roe_dt, netprofit_yoy,
                ROW_NUMBER() OVER (PARTITION BY ts_code ORDER BY end_date DESC) as rn
            FROM tushare.fina_indicator
            WHERE ann_date <= '{end_date}'  -- PIT: 只使用已公告的数据
              AND end_date >= GREATEST('{start_date}'::date - INTERVAL '1 year', '2010-01-01'::date)
              AND roe IS NOT NULL
        ),
        roe_data AS (
            SELECT ts_code, ann_date, end_date, roe, roe_dt, netprofit_yoy
            FROM latest_roe WHERE rn = 1
        )
        SELECT 
            w.index_code,
            w.con_code,
            w.weight,
            r.ann_date,
            r.end_date,
            r.roe,
            r.roe_dt,
            r.netprofit_yoy
        FROM weights w
        LEFT JOIN roe_data r ON w.con_code = r.ts_code
        ORDER BY w.index_code, w.weight DESC
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算指数层面ROE"""
        if df.empty:
            return pd.DataFrame()
        
        # 转换 Decimal 类型为 float
        for col in ['weight', 'roe', 'roe_dt', 'netprofit_yoy']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        results = []
        # 使用数据中最新的财报日期作为基准（而非运行时间，便于历史回溯）
        if 'end_date' in df.columns and df['end_date'].notna().any():
            current_date = pd.to_datetime(df['end_date'].dropna().max()).date()
        else:
            current_date = pd.Timestamp.now().date()
        
        for idx in self.TARGET_INDICES:
            idx_df = df[df['index_code'] == idx].copy()
            idx_df = idx_df.dropna(subset=['roe'])
            
            if idx_df.empty or len(idx_df) < 10:
                continue
            
            # 权重归一化
            total_weight = idx_df['weight'].sum()
            if total_weight <= 0:
                continue
            idx_df['weight_norm'] = idx_df['weight'] / total_weight
            
            # 加权ROE
            weighted_roe = (idx_df['roe'] * idx_df['weight_norm']).sum()
            
            # 加权扣非ROE
            roe_dt_valid = idx_df.dropna(subset=['roe_dt'])
            if len(roe_dt_valid) > 10:
                roe_dt_valid['weight_norm2'] = roe_dt_valid['weight'] / roe_dt_valid['weight'].sum()
                weighted_roe_dt = (roe_dt_valid['roe_dt'] * roe_dt_valid['weight_norm2']).sum()
            else:
                weighted_roe_dt = np.nan
            
            # 加权盈利增速
            profit_growth_df = idx_df.dropna(subset=['netprofit_yoy'])
            if len(profit_growth_df) > 10:
                profit_growth_df['weight_norm3'] = profit_growth_df['weight'] / profit_growth_df['weight'].sum()
                weighted_growth = (profit_growth_df['netprofit_yoy'] * profit_growth_df['weight_norm3']).sum()
            else:
                weighted_growth = np.nan
            
            # ROE分布
            roe_median = idx_df['roe'].median()
            roe_q25 = idx_df['roe'].quantile(0.25)
            roe_q75 = idx_df['roe'].quantile(0.75)
            
            idx_name = idx.split('.')[0]
            results.append({
                'trade_date': current_date,
                f'{idx_name}_Weighted_ROE': weighted_roe,
                f'{idx_name}_Weighted_ROE_DT': weighted_roe_dt,
                f'{idx_name}_Weighted_Profit_Growth': weighted_growth,
                f'{idx_name}_ROE_Median': roe_median,
                f'{idx_name}_ROE_Q25': roe_q25,
                f'{idx_name}_ROE_Q75': roe_q75,
                f'{idx_name}_ROE_Coverage': len(idx_df),
            })
        
        if not results:
            return pd.DataFrame()
        
        # 合并结果
        result_df = pd.DataFrame(results)
        result_df = result_df.groupby('trade_date').first().reset_index()
        result_df['trade_date'] = pd.to_datetime(result_df['trade_date'])
        result_df = result_df.set_index('trade_date')
        
        return result_df


@FetcherRegistry.register
class IndexPEGFetcher(BaseFetcher):
    """
    指数层面PEG指标
    
    计算逻辑：
    PEG = PE / 盈利增速 (盈利增速 > 0 时)
    
    注意：
    - 这是点时间快照指标，通常月度更新
    - 输出按 trade_date 索引
    - **PIT处理**: 盈利增速使用 ann_date 过滤，避免未来信息
    """
    
    name = 'index_peg'
    frequency = 'monthly'
    output_subdir = 'monthly'
    
    TARGET_INDICES = ['000300.SH', '000905.SH', '000852.SH', '000016.SH']
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取PE和盈利增速数据（PIT处理）
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
            
        Notes
        -----
        - PE来自 stock_dailybasic，无未来信息问题
        - 盈利增速来自 fina_indicator，使用 ann_date 过滤确保 PIT
        """
        indices_str = "','".join(self.TARGET_INDICES)
        
        query = f"""
        WITH latest_weight_date AS (
            -- 先找到每个指数的最新权重日期
            SELECT 
                index_code,
                MAX(trade_date) as max_date
            FROM tushare.index_weight
            WHERE index_code IN ('{indices_str}')
              AND trade_date <= '{end_date}'
            GROUP BY index_code
        ),
        weights AS (
            -- 获取最新日期的所有成分股权重
            SELECT w.index_code, w.con_code, w.weight
            FROM tushare.index_weight w
            JOIN latest_weight_date lwd 
              ON w.index_code = lwd.index_code 
              AND w.trade_date = lwd.max_date
        ),
        latest_valuation AS (
            SELECT 
                ts_code, trade_date, pe_ttm, total_mv,
                ROW_NUMBER() OVER (PARTITION BY ts_code ORDER BY trade_date DESC) as rn
            FROM tushare.stock_dailybasic
            WHERE trade_date >= GREATEST('{start_date}'::date, CURRENT_DATE - INTERVAL '7 days')
              AND trade_date <= '{end_date}'
              AND pe_ttm > 0 AND pe_ttm < 500
        ),
        valuation AS (
            SELECT ts_code, pe_ttm, total_mv
            FROM latest_valuation WHERE rn = 1
        ),
        latest_growth AS (
            SELECT 
                ts_code, netprofit_yoy,
                ROW_NUMBER() OVER (PARTITION BY ts_code ORDER BY end_date DESC) as rn
            FROM tushare.fina_indicator
            WHERE ann_date <= '{end_date}'  -- PIT: 只使用已公告的数据
              AND end_date >= GREATEST('{start_date}'::date - INTERVAL '1 year', '2010-01-01'::date)
              AND netprofit_yoy IS NOT NULL
        ),
        growth AS (
            SELECT ts_code, netprofit_yoy
            FROM latest_growth WHERE rn = 1
        )
        SELECT 
            w.index_code,
            w.con_code,
            w.weight,
            v.pe_ttm,
            v.total_mv,
            g.netprofit_yoy
        FROM weights w
        LEFT JOIN valuation v ON w.con_code = v.ts_code
        LEFT JOIN growth g ON w.con_code = g.ts_code
        ORDER BY w.index_code, w.weight DESC
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算指数层面PEG"""
        if df.empty:
            return pd.DataFrame()
        
        # 转换 Decimal 类型为 float
        for col in ['weight', 'pe_ttm', 'total_mv', 'netprofit_yoy']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        results = []
        # 使用数据中最新的估值日期作为基准（而非运行时间，便于历史回溯）
        # 由于 PEG 依赖估值数据，优先用 stock_dailybasic 的日期
        current_date = pd.Timestamp.now().date()  # fallback
        # 注：此 fetcher 的 SQL 未返回 trade_date，保持 now() 作为快照标记
        
        for idx in self.TARGET_INDICES:
            idx_df = df[df['index_code'] == idx].copy()
            
            # 有效数据：PE和增速都存在
            valid_df = idx_df.dropna(subset=['pe_ttm', 'netprofit_yoy'])
            # 过滤异常增速
            valid_df = valid_df[(valid_df['netprofit_yoy'] > -90) & (valid_df['netprofit_yoy'] < 500)]
            
            if valid_df.empty or len(valid_df) < 10:
                continue
            
            # 权重归一化
            total_weight = valid_df['weight'].sum()
            if total_weight <= 0:
                continue
            valid_df = valid_df.copy()
            valid_df['weight_norm'] = valid_df['weight'] / total_weight
            
            # 加权PE
            valid_df['ep'] = 1 / valid_df['pe_ttm']
            weighted_ep = (valid_df['ep'] * valid_df['weight_norm']).sum()
            weighted_pe = 1 / weighted_ep if weighted_ep > 0 else np.nan
            
            # 加权盈利增速
            weighted_growth = (valid_df['netprofit_yoy'] * valid_df['weight_norm']).sum()
            
            # PEG（只有增速为正时才有意义）
            peg = weighted_pe / weighted_growth if weighted_growth > 0 else np.nan
            
            # 个股PEG分布（clip 增速下限为 1 避免除零）
            valid_df['peg'] = valid_df['pe_ttm'] / valid_df['netprofit_yoy'].clip(lower=1)
            peg_median = valid_df['peg'].median()
            peg_q25 = valid_df['peg'].quantile(0.25)
            
            idx_name = idx.split('.')[0]
            results.append({
                'trade_date': current_date,
                f'{idx_name}_Weighted_PEG': peg,
                f'{idx_name}_PEG_Median': peg_median,
                f'{idx_name}_PEG_Q25': peg_q25,
                f'{idx_name}_Weighted_PE_for_PEG': weighted_pe,
                f'{idx_name}_Weighted_Growth_for_PEG': weighted_growth,
                f'{idx_name}_PEG_Coverage': len(valid_df),
            })
        
        if not results:
            return pd.DataFrame()
        
        result_df = pd.DataFrame(results)
        result_df = result_df.groupby('trade_date').first().reset_index()
        result_df['trade_date'] = pd.to_datetime(result_df['trade_date'])
        result_df = result_df.set_index('trade_date')
        
        return result_df
