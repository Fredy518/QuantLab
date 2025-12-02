"""
期权隐含波动率指标 Fetcher

数据来源：tushare.option_daily, tushare.option_basic
产出指标：
- 50ETF/300ETF期权隐含波动率 (BS反推)
- VIX类似指标
- 波动率期限结构
"""

import pandas as pd
import numpy as np
from typing import Optional
from scipy.stats import norm
from scipy.optimize import brentq
from .base import BaseFetcher, FetcherRegistry


def bs_call_price(S, K, T, r, sigma):
    """Black-Scholes 看涨期权定价"""
    if T <= 0 or sigma <= 0:
        return max(S - K, 0)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)


def bs_put_price(S, K, T, r, sigma):
    """Black-Scholes 看跌期权定价"""
    if T <= 0 or sigma <= 0:
        return max(K - S, 0)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)


def implied_volatility(price, S, K, T, r, option_type='C', max_iter=100):
    """
    反推隐含波动率
    
    使用Brent方法求解
    """
    if T <= 0:
        return np.nan
    
    # 内在价值检查
    if option_type == 'C':
        intrinsic = max(S - K, 0)
        if price <= intrinsic:
            return np.nan
    else:
        intrinsic = max(K - S, 0)
        if price <= intrinsic:
            return np.nan
    
    def objective(sigma):
        if option_type == 'C':
            return bs_call_price(S, K, T, r, sigma) - price
        else:
            return bs_put_price(S, K, T, r, sigma) - price
    
    try:
        iv = brentq(objective, 0.001, 5.0, maxiter=max_iter)
        return iv
    except (ValueError, RuntimeError):
        return np.nan


@FetcherRegistry.register
class OptionIVFetcher(BaseFetcher):
    """
    期权隐含波动率指标
    
    计算逻辑：
    1. 获取平值/近平值期权价格
    2. BS公式反推隐含波动率
    3. 计算VIX类似指标（近月+次近月加权）
    """
    
    name = 'option_iv'
    frequency = 'weekly'
    
    # 标的ETF代码
    UNDERLYING_MAP = {
        'SSE': {
            'etf_code': '510050.SH',  # 50ETF
            'index_code': '000016.SH'
        },
        'SZSE': {
            'etf_code': '159919.SZ',  # 300ETF
            'index_code': '000300.SH'
        }
    }
    
    # 无风险利率（假设）
    RISK_FREE_RATE = 0.02
    
    def fetch(self) -> pd.DataFrame:
        """获取期权数据"""
        query = """
        WITH option_prices AS (
            SELECT 
                od.trade_date,
                od.ts_code,
                od.close as opt_price,
                od.settle,
                od.oi,
                ob.exchange,
                ob.call_put,
                ob.exercise_price,
                ob.maturity_date,
                -- 计算剩余天数
                (ob.maturity_date - od.trade_date) as days_to_expiry
            FROM tushare.option_daily od
            JOIN tushare.option_basic ob ON od.ts_code = ob.ts_code
            WHERE od.trade_date >= CURRENT_DATE - INTERVAL '1 year'
              AND ob.exchange IN ('SSE', 'SZSE')
              AND od.close > 0
              AND od.oi > 0
        )
        SELECT *
        FROM option_prices
        WHERE days_to_expiry BETWEEN 7 AND 90  -- 7-90天到期
        ORDER BY trade_date, exchange, maturity_date, exercise_price
        """
        return self._execute_query(query)
    
    def _get_underlying_prices(self, dates) -> pd.DataFrame:
        """获取标的ETF价格"""
        dates_str = "','".join(d.strftime('%Y-%m-%d') for d in dates)
        query = f"""
        SELECT trade_date, ts_code, close_bfq as close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('000016.SH', '000300.SH')
          AND trade_date IN ('{dates_str}')
        """
        return self._execute_query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算隐含波动率"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df['maturity_date'] = pd.to_datetime(df['maturity_date'])
        
        # 获取标的价格
        underlying_df = self._get_underlying_prices(df['trade_date'].unique())
        if underlying_df.empty:
            return pd.DataFrame()
        
        underlying_df['trade_date'] = pd.to_datetime(underlying_df['trade_date'])
        
        # 50ETF使用上证50指数价格近似（实际应用需要ETF价格）
        # 这里用指数价格 / 1000 近似ETF价格
        underlying_prices = underlying_df.pivot(
            index='trade_date', columns='ts_code', values='close'
        )
        
        results = []
        
        for date in df['trade_date'].unique():
            day_df = df[df['trade_date'] == date].copy()
            
            for exchange in day_df['exchange'].unique():
                exch_df = day_df[day_df['exchange'] == exchange].copy()
                
                # 获取标的价格
                if exchange == 'SSE':
                    idx_code = '000016.SH'
                    # 50ETF约等于指数/1000
                    S = underlying_prices.loc[date, idx_code] / 1000 if date in underlying_prices.index else None
                else:
                    idx_code = '000300.SH'
                    # 300ETF约等于指数/1000
                    S = underlying_prices.loc[date, idx_code] / 1000 if date in underlying_prices.index else None
                
                if S is None or pd.isna(S):
                    continue
                
                # 找平值期权 (ATM)
                exch_df['moneyness'] = abs(exch_df['exercise_price'] - S) / S
                
                # 只保留近平值期权 (moneyness < 5%)
                atm_df = exch_df[exch_df['moneyness'] < 0.05].copy()
                
                if atm_df.empty:
                    continue
                
                # 计算每个期权的IV
                ivs = []
                for _, row in atm_df.iterrows():
                    T = row['days_to_expiry'] / 365.0
                    K = row['exercise_price']
                    price = row['opt_price']
                    opt_type = row['call_put']
                    
                    iv = implied_volatility(
                        price, S, K, T, self.RISK_FREE_RATE, opt_type
                    )
                    if not pd.isna(iv):
                        ivs.append({
                            'iv': iv,
                            'T': T,
                            'oi': row['oi'],
                            'call_put': opt_type
                        })
                
                if not ivs:
                    continue
                
                iv_df = pd.DataFrame(ivs)
                
                # 计算加权平均IV（按持仓量加权）
                weighted_iv = (iv_df['iv'] * iv_df['oi']).sum() / iv_df['oi'].sum()
                
                # 分别计算Call和Put的IV
                call_ivs = iv_df[iv_df['call_put'] == 'C']
                put_ivs = iv_df[iv_df['call_put'] == 'P']
                
                call_iv = (call_ivs['iv'] * call_ivs['oi']).sum() / call_ivs['oi'].sum() if len(call_ivs) > 0 else np.nan
                put_iv = (put_ivs['iv'] * put_ivs['oi']).sum() / put_ivs['oi'].sum() if len(put_ivs) > 0 else np.nan
                
                # 波动率偏斜 (Put IV - Call IV)
                iv_skew = put_iv - call_iv if not pd.isna(put_iv) and not pd.isna(call_iv) else np.nan
                
                results.append({
                    'trade_date': date,
                    f'{exchange}_ATM_IV': weighted_iv * 100,  # 转为百分比
                    f'{exchange}_Call_IV': call_iv * 100 if not pd.isna(call_iv) else np.nan,
                    f'{exchange}_Put_IV': put_iv * 100 if not pd.isna(put_iv) else np.nan,
                    f'{exchange}_IV_Skew': iv_skew * 100 if not pd.isna(iv_skew) else np.nan,
                    f'{exchange}_Option_Count': len(atm_df),
                })
        
        if not results:
            return pd.DataFrame()
        
        # 合并结果
        result_df = pd.DataFrame(results)
        result_df = result_df.groupby('trade_date').first().reset_index()
        result_df = result_df.sort_values('trade_date').reset_index(drop=True)
        
        # 计算变化和动量
        for exchange in ['SSE', 'SZSE']:
            col = f'{exchange}_ATM_IV'
            if col in result_df.columns:
                result_df[f'{col}_Change_5D'] = result_df[col].diff(5)
                result_df[f'{col}_MA20'] = result_df[col].rolling(20, min_periods=5).mean()
                result_df[f'{col}_Percentile_60D'] = result_df[col].rolling(60).apply(
                    lambda x: (x.iloc[-1] <= x).mean() * 100 if len(x) > 0 else np.nan,
                    raw=False
                )
        
        return result_df


@FetcherRegistry.register
class IVTermStructureFetcher(BaseFetcher):
    """
    波动率期限结构指标
    
    计算逻辑：
    1. 计算不同到期月份的隐含波动率
    2. 计算期限结构斜率（远月-近月）
    """
    
    name = 'iv_term_structure'
    frequency = 'weekly'
    
    def fetch(self) -> pd.DataFrame:
        """获取不同到期月份的期权数据"""
        query = """
        WITH option_by_month AS (
            SELECT 
                od.trade_date,
                ob.exchange,
                DATE_TRUNC('month', ob.maturity_date) as expiry_month,
                AVG(od.close) as avg_price,
                AVG(ob.exercise_price) as avg_strike,
                SUM(od.oi) as total_oi,
                COUNT(*) as option_count,
                AVG((ob.maturity_date - od.trade_date)) as avg_days_to_expiry
            FROM tushare.option_daily od
            JOIN tushare.option_basic ob ON od.ts_code = ob.ts_code
            WHERE od.trade_date >= CURRENT_DATE - INTERVAL '6 months'
              AND ob.exchange = 'SSE'
              AND od.close > 0
              AND od.oi > 100
              AND ob.call_put = 'C'  -- 只用看涨期权
              AND (ob.maturity_date - od.trade_date) BETWEEN 14 AND 180
            GROUP BY od.trade_date, ob.exchange, DATE_TRUNC('month', ob.maturity_date)
            HAVING COUNT(*) >= 3
        )
        SELECT *
        FROM option_by_month
        ORDER BY trade_date, expiry_month
        """
        return self._execute_query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算期限结构"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df['expiry_month'] = pd.to_datetime(df['expiry_month'])
        
        results = []
        
        for date in df['trade_date'].unique():
            day_df = df[df['trade_date'] == date].sort_values('avg_days_to_expiry')
            
            if len(day_df) < 2:
                continue
            
            # 近月和远月
            near_month = day_df.iloc[0]
            far_month = day_df.iloc[-1] if len(day_df) > 1 else near_month
            
            # 简化：使用价格/行权价比作为IV代理
            near_iv_proxy = near_month['avg_price'] / near_month['avg_strike'] * 100
            far_iv_proxy = far_month['avg_price'] / far_month['avg_strike'] * 100
            
            results.append({
                'trade_date': date,
                'Near_Month_Days': near_month['avg_days_to_expiry'],
                'Far_Month_Days': far_month['avg_days_to_expiry'],
                'Near_IV_Proxy': near_iv_proxy,
                'Far_IV_Proxy': far_iv_proxy,
                'Term_Structure_Slope': far_iv_proxy - near_iv_proxy,
                'Term_Months_Available': len(day_df),
            })
        
        if not results:
            return pd.DataFrame()
        
        result_df = pd.DataFrame(results)
        result_df = result_df.sort_values('trade_date').reset_index(drop=True)
        
        # 期限结构斜率变化
        result_df['Slope_Change_5D'] = result_df['Term_Structure_Slope'].diff(5)
        result_df['Slope_MA10'] = result_df['Term_Structure_Slope'].rolling(10, min_periods=3).mean()
        
        # 斜率方向（正=Contango，负=Backwardation）
        result_df['Is_Contango'] = (result_df['Term_Structure_Slope'] > 0).astype(int)
        
        return result_df
