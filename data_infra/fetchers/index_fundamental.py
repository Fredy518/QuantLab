"""
指数层面基本面指标 Fetcher

数据来源：
- tushare.index_weight (指数成分股权重)
- tushare.stock_dailybasic (个股PE/PB)
- tushare.fina_indicator (财务指标ROE等)

产出指标：
- 指数加权ROE
- 指数加权PEG
- 指数盈利增速
"""

import pandas as pd
import numpy as np
from typing import Optional, List
from .base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class IndexFundamentalFetcher(BaseFetcher):
    """
    指数层面基本面指标
    
    计算逻辑：
    1. 获取指数成分股权重
    2. 获取成分股PE/PB/ROE等
    3. 按权重加权计算指数层面指标
    """
    
    name = 'index_fundamental'
    frequency = 'weekly'
    
    # 目标指数
    TARGET_INDICES = [
        '000300.SH',  # 沪深300
        '000905.SH',  # 中证500
        '000852.SH',  # 中证1000
        '000016.SH',  # 上证50
    ]
    
    def fetch(self) -> pd.DataFrame:
        """获取成分股数据"""
        indices_str = "','".join(self.TARGET_INDICES)
        
        # 获取最近的成分股权重（月度更新）
        query = f"""
        WITH latest_weights AS (
            SELECT 
                index_code,
                con_code,
                weight,
                trade_date,
                ROW_NUMBER() OVER (
                    PARTITION BY index_code, con_code 
                    ORDER BY trade_date DESC
                ) as rn
            FROM tushare.index_weight
            WHERE index_code IN ('{indices_str}')
              AND trade_date >= CURRENT_DATE - INTERVAL '60 days'
        ),
        weights AS (
            SELECT index_code, con_code, weight, trade_date
            FROM latest_weights
            WHERE rn = 1
        ),
        stock_data AS (
            SELECT 
                sd.ts_code,
                sd.trade_date,
                sd.pe_ttm,
                sd.pb,
                sd.total_mv
            FROM tushare.stock_dailybasic sd
            WHERE sd.trade_date >= CURRENT_DATE - INTERVAL '30 days'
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
        FROM weights w
        JOIN stock_data sd ON w.con_code = sd.ts_code
        ORDER BY sd.trade_date, w.index_code, w.weight DESC
        """
        return self._execute_query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算指数层面基本面指标"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        
        results = []
        
        for date in df['trade_date'].unique():
            day_df = df[df['trade_date'] == date]
            
            for idx in self.TARGET_INDICES:
                idx_df = day_df[day_df['index_code'] == idx].copy()
                
                if idx_df.empty or len(idx_df) < 10:
                    continue
                
                # 权重归一化
                total_weight = idx_df['weight'].sum()
                idx_df['weight_norm'] = idx_df['weight'] / total_weight
                
                # 加权PE (倒数加权后再取倒数 = 更准确的加权)
                # E/P 加权 -> 再倒数
                idx_df['ep'] = 1 / idx_df['pe_ttm']
                weighted_ep = (idx_df['ep'] * idx_df['weight_norm']).sum()
                weighted_pe = 1 / weighted_ep if weighted_ep > 0 else np.nan
                
                # 加权PB
                idx_df['bp'] = 1 / idx_df['pb']
                weighted_bp = (idx_df['bp'] * idx_df['weight_norm']).sum()
                weighted_pb = 1 / weighted_bp if weighted_bp > 0 else np.nan
                
                # 简单加权 (用于对比)
                simple_pe = (idx_df['pe_ttm'] * idx_df['weight_norm']).sum()
                simple_pb = (idx_df['pb'] * idx_df['weight_norm']).sum()
                
                # PE分布统计
                pe_median = idx_df['pe_ttm'].median()
                pe_std = idx_df['pe_ttm'].std()
                
                # 覆盖率
                coverage = len(idx_df)
                
                idx_name = idx.split('.')[0]
                results.append({
                    'trade_date': date,
                    f'{idx_name}_Weighted_PE': weighted_pe,
                    f'{idx_name}_Weighted_PB': weighted_pb,
                    f'{idx_name}_Simple_PE': simple_pe,
                    f'{idx_name}_PE_Median': pe_median,
                    f'{idx_name}_PE_Std': pe_std,
                    f'{idx_name}_Coverage': coverage,
                })
        
        if not results:
            return pd.DataFrame()
        
        # 合并同一天的不同指数数据
        result_df = pd.DataFrame(results)
        result_df = result_df.groupby('trade_date').first().reset_index()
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
        
        return result_df


@FetcherRegistry.register
class IndexROEFetcher(BaseFetcher):
    """
    指数层面ROE指标
    
    计算逻辑：
    1. 获取成分股最新ROE (TTM或最近季报)
    2. 按市值/权重加权
    """
    
    name = 'index_roe'
    frequency = 'monthly'
    
    TARGET_INDICES = ['000300.SH', '000905.SH', '000852.SH', '000016.SH']
    
    def fetch(self) -> pd.DataFrame:
        """获取成分股ROE数据"""
        indices_str = "','".join(self.TARGET_INDICES)
        
        query = f"""
        WITH latest_weights AS (
            SELECT 
                index_code, con_code, weight, trade_date,
                ROW_NUMBER() OVER (PARTITION BY index_code ORDER BY trade_date DESC) as rn
            FROM tushare.index_weight
            WHERE index_code IN ('{indices_str}')
        ),
        weights AS (
            SELECT index_code, con_code, weight
            FROM latest_weights WHERE rn = 1
        ),
        latest_roe AS (
            SELECT 
                ts_code, end_date, roe, roe_dt, netprofit_yoy,
                ROW_NUMBER() OVER (PARTITION BY ts_code ORDER BY end_date DESC) as rn
            FROM tushare.fina_indicator
            WHERE end_date >= CURRENT_DATE - INTERVAL '1 year'
              AND roe IS NOT NULL
        ),
        roe_data AS (
            SELECT ts_code, end_date, roe, roe_dt, netprofit_yoy
            FROM latest_roe WHERE rn = 1
        )
        SELECT 
            w.index_code,
            w.con_code,
            w.weight,
            r.end_date,
            r.roe,
            r.roe_dt,
            r.netprofit_yoy
        FROM weights w
        LEFT JOIN roe_data r ON w.con_code = r.ts_code
        ORDER BY w.index_code, w.weight DESC
        """
        return self._execute_query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算指数层面ROE"""
        if df.empty:
            return pd.DataFrame()
        
        results = []
        current_date = pd.Timestamp.now().date()
        
        for idx in self.TARGET_INDICES:
            idx_df = df[df['index_code'] == idx].copy()
            idx_df = idx_df.dropna(subset=['roe'])
            
            if idx_df.empty or len(idx_df) < 10:
                continue
            
            # 权重归一化
            total_weight = idx_df['weight'].sum()
            idx_df['weight_norm'] = idx_df['weight'] / total_weight
            
            # 加权ROE
            weighted_roe = (idx_df['roe'] * idx_df['weight_norm']).sum()
            
            # 加权扣非ROE
            if idx_df['roe_dt'].notna().sum() > 10:
                weighted_roe_dt = (idx_df['roe_dt'].fillna(idx_df['roe']) * idx_df['weight_norm']).sum()
            else:
                weighted_roe_dt = np.nan
            
            # 加权盈利增速
            profit_growth_df = idx_df.dropna(subset=['netprofit_yoy'])
            if len(profit_growth_df) > 10:
                profit_growth_df['weight_norm2'] = profit_growth_df['weight'] / profit_growth_df['weight'].sum()
                weighted_growth = (profit_growth_df['netprofit_yoy'] * profit_growth_df['weight_norm2']).sum()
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
        
        return result_df


@FetcherRegistry.register
class IndexPEGFetcher(BaseFetcher):
    """
    指数层面PEG指标
    
    计算逻辑：
    PEG = PE / 盈利增速
    """
    
    name = 'index_peg'
    frequency = 'monthly'
    
    TARGET_INDICES = ['000300.SH', '000905.SH', '000852.SH', '000016.SH']
    
    def fetch(self) -> pd.DataFrame:
        """获取PE和盈利增速数据"""
        indices_str = "','".join(self.TARGET_INDICES)
        
        query = f"""
        WITH latest_weights AS (
            SELECT 
                index_code, con_code, weight,
                ROW_NUMBER() OVER (PARTITION BY index_code ORDER BY trade_date DESC) as rn
            FROM tushare.index_weight
            WHERE index_code IN ('{indices_str}')
        ),
        weights AS (
            SELECT index_code, con_code, weight
            FROM latest_weights WHERE rn = 1
        ),
        latest_valuation AS (
            SELECT 
                ts_code, trade_date, pe_ttm, total_mv,
                ROW_NUMBER() OVER (PARTITION BY ts_code ORDER BY trade_date DESC) as rn
            FROM tushare.stock_dailybasic
            WHERE trade_date >= CURRENT_DATE - INTERVAL '7 days'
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
            WHERE end_date >= CURRENT_DATE - INTERVAL '1 year'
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
        return self._execute_query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算指数层面PEG"""
        if df.empty:
            return pd.DataFrame()
        
        results = []
        current_date = pd.Timestamp.now().date()
        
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
            valid_df['weight_norm'] = valid_df['weight'] / total_weight
            
            # 加权PE
            valid_df['ep'] = 1 / valid_df['pe_ttm']
            weighted_ep = (valid_df['ep'] * valid_df['weight_norm']).sum()
            weighted_pe = 1 / weighted_ep if weighted_ep > 0 else np.nan
            
            # 加权盈利增速
            weighted_growth = (valid_df['netprofit_yoy'] * valid_df['weight_norm']).sum()
            
            # PEG
            peg = weighted_pe / weighted_growth if weighted_growth > 0 else np.nan
            
            # 个股PEG分布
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
        
        return result_df
