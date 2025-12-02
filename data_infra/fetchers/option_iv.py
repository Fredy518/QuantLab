"""
期权隐含波动率指标 Fetcher

数据来源：tushare.option_daily, tushare.option_basic
产出指标：
- 50ETF/300ETF期权隐含波动率 (BS反推)
- VIX类似指标
- 波动率期限结构

依赖：scipy (用于 BS 公式反推 IV)
- 如果 scipy 未安装，会跳过 IV 计算并记录警告
"""

import pandas as pd
import numpy as np
from typing import Optional
import logging

from .base import BaseFetcher, FetcherRegistry

logger = logging.getLogger(__name__)

# 尝试导入 scipy，不可用时优雅降级
try:
    from scipy.stats import norm
    from scipy.optimize import brentq
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    logger.warning(
        "scipy not available. OptionIVFetcher will use IV proxy instead of BS model. "
        "Install scipy for accurate IV calculation: pip install scipy"
    )


def bs_call_price(S, K, T, r, sigma):
    """Black-Scholes 看涨期权定价"""
    if not SCIPY_AVAILABLE:
        return np.nan
    if T <= 0 or sigma <= 0:
        return max(S - K, 0)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)


def bs_put_price(S, K, T, r, sigma):
    """Black-Scholes 看跌期权定价"""
    if not SCIPY_AVAILABLE:
        return np.nan
    if T <= 0 or sigma <= 0:
        return max(K - S, 0)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)


def implied_volatility(price, S, K, T, r, option_type='C', max_iter=100):
    """
    反推隐含波动率
    
    使用Brent方法求解。对于极端情况会返回 NaN。
    
    Parameters
    ----------
    price : float
        期权市场价格
    S : float
        标的资产价格
    K : float
        行权价
    T : float
        剩余期限（年）
    r : float
        无风险利率
    option_type : str
        'C' 或 'P'
    max_iter : int
        最大迭代次数
    
    Returns
    -------
    float
        隐含波动率，求解失败返回 NaN
    """
    if not SCIPY_AVAILABLE:
        return np.nan
    
    if T <= 0 or price <= 0:
        return np.nan
    
    # 内在价值检查 - 期权价格必须大于内在价值
    if option_type == 'C':
        intrinsic = max(S - K, 0)
        if price <= intrinsic * 0.99:  # 允许小误差
            return np.nan
    else:
        intrinsic = max(K - S, 0)
        if price <= intrinsic * 0.99:
            return np.nan
    
    # 过滤极端虚值期权（moneyness > 20% 且价格很低）
    moneyness = abs(S - K) / S
    if moneyness > 0.20 and price < 0.01 * S:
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
    
    注意：
    - 需要 scipy 库。如果不可用，会使用价格/行权价比作为 IV 代理
    - 内部窗口限制为 1 年，但会与 start_date/end_date 取交集
    """
    
    name = 'option_iv'
    frequency = 'weekly'
    output_subdir = 'weekly'
    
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
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取期权数据
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
        """
        query = f"""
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
            WHERE od.trade_date >= GREATEST('{start_date}'::date, CURRENT_DATE - INTERVAL '1 year')
              AND od.trade_date <= '{end_date}'
              AND ob.exchange IN ('SSE', 'SZSE')
              AND od.close > 0
              AND od.oi > 0
        )
        SELECT *
        FROM option_prices
        WHERE days_to_expiry BETWEEN 7 AND 90  -- 7-90天到期
        ORDER BY trade_date, exchange, maturity_date, exercise_price
        """
        return self.query(query)
    
    def _get_underlying_prices(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取标的指数价格"""
        query = f"""
        SELECT trade_date, ts_code, close_bfq as close
        FROM tushare.index_factor_pro
        WHERE ts_code IN ('000016.SH', '000300.SH')
          AND trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算隐含波动率"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df['maturity_date'] = pd.to_datetime(df['maturity_date'])
        
        # 获取标的价格
        date_min = df['trade_date'].min().strftime('%Y-%m-%d')
        date_max = df['trade_date'].max().strftime('%Y-%m-%d')
        underlying_df = self._get_underlying_prices(date_min, date_max)
        
        if underlying_df.empty:
            self.logger.warning("No underlying price data found")
            return pd.DataFrame()
        
        underlying_df['trade_date'] = pd.to_datetime(underlying_df['trade_date'])
        
        # 构建价格透视表
        underlying_prices = underlying_df.pivot(
            index='trade_date', columns='ts_code', values='close'
        )
        
        results = []
        iv_stats = {'total': 0, 'success': 0, 'failed': 0}
        
        for date in df['trade_date'].unique():
            day_df = df[df['trade_date'] == date].copy()
            
            for exchange in day_df['exchange'].unique():
                exch_df = day_df[day_df['exchange'] == exchange].copy()
                
                # 获取标的价格
                if exchange == 'SSE':
                    idx_code = '000016.SH'
                else:
                    idx_code = '000300.SH'
                
                if date not in underlying_prices.index or idx_code not in underlying_prices.columns:
                    continue
                    
                # ETF 约等于指数/1000
                S = underlying_prices.loc[date, idx_code] / 1000
                
                if pd.isna(S) or S <= 0:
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
                    iv_stats['total'] += 1
                    T = row['days_to_expiry'] / 365.0
                    K = row['exercise_price']
                    price = row['opt_price']
                    opt_type = row['call_put']
                    
                    if SCIPY_AVAILABLE:
                        iv = implied_volatility(
                            price, S, K, T, self.RISK_FREE_RATE, opt_type
                        )
                    else:
                        # 使用价格/行权价比作为 IV 代理（非真实 BS IV）
                        iv = price / K * np.sqrt(252 / row['days_to_expiry']) if row['days_to_expiry'] > 0 else np.nan
                    
                    if not pd.isna(iv) and 0.01 < iv < 3.0:  # 合理范围 1%-300%
                        iv_stats['success'] += 1
                        ivs.append({
                            'iv': iv,
                            'T': T,
                            'oi': row['oi'],
                            'call_put': opt_type
                        })
                    else:
                        iv_stats['failed'] += 1
                
                if not ivs:
                    continue
                
                iv_df = pd.DataFrame(ivs)
                
                # 计算加权平均IV（按持仓量加权）
                total_oi = iv_df['oi'].sum()
                weighted_iv = (iv_df['iv'] * iv_df['oi']).sum() / total_oi if total_oi > 0 else np.nan
                
                # 分别计算Call和Put的IV
                call_ivs = iv_df[iv_df['call_put'] == 'C']
                put_ivs = iv_df[iv_df['call_put'] == 'P']
                
                call_oi = call_ivs['oi'].sum()
                put_oi = put_ivs['oi'].sum()
                
                call_iv = (call_ivs['iv'] * call_ivs['oi']).sum() / call_oi if call_oi > 0 else np.nan
                put_iv = (put_ivs['iv'] * put_ivs['oi']).sum() / put_oi if put_oi > 0 else np.nan
                
                # 波动率偏斜 (Put IV - Call IV)
                iv_skew = put_iv - call_iv if not pd.isna(put_iv) and not pd.isna(call_iv) else np.nan
                
                results.append({
                    'trade_date': date,
                    f'{exchange}_ATM_IV': weighted_iv * 100 if not pd.isna(weighted_iv) else np.nan,
                    f'{exchange}_Call_IV': call_iv * 100 if not pd.isna(call_iv) else np.nan,
                    f'{exchange}_Put_IV': put_iv * 100 if not pd.isna(put_iv) else np.nan,
                    f'{exchange}_IV_Skew': iv_skew * 100 if not pd.isna(iv_skew) else np.nan,
                    f'{exchange}_Option_Count': len(atm_df),
                })
        
        # 记录 IV 求解统计
        if iv_stats['total'] > 0:
            success_rate = iv_stats['success'] / iv_stats['total'] * 100
            mode_str = "BS model" if SCIPY_AVAILABLE else "PROXY mode (scipy not available)"
            self.logger.info(
                f"IV calculation [{mode_str}]: {iv_stats['success']}/{iv_stats['total']} "
                f"({success_rate:.1f}% success rate)"
            )
        
        if not results:
            return pd.DataFrame()
        
        # 合并结果
        result_df = pd.DataFrame(results)
        result_df = result_df.groupby('trade_date').first().reset_index()
        result_df = result_df.sort_values('trade_date').reset_index(drop=True)
        
        # 标记是否为 proxy 模式
        result_df['IV_Is_Proxy'] = 0 if SCIPY_AVAILABLE else 1
        
        # 计算变化和动量
        for exchange in ['SSE', 'SZSE']:
            col = f'{exchange}_ATM_IV'
            if col in result_df.columns:
                result_df[f'{col}_Change_5D'] = result_df[col].diff(5)
                result_df[f'{col}_MA20'] = result_df[col].rolling(20, min_periods=5).mean()
                result_df[f'{col}_Percentile_60D'] = result_df[col].rolling(60, min_periods=20).apply(
                    lambda x: (x.iloc[-1] <= x).mean() * 100 if len(x) > 0 else np.nan,
                    raw=False
                )
        
        # 设置索引
        result_df = result_df.set_index('trade_date')
        
        return result_df


@FetcherRegistry.register
class IVTermStructureFetcher(BaseFetcher):
    """
    波动率期限结构指标
    
    计算逻辑：
    1. 计算不同到期月份的隐含波动率代理
    2. 计算期限结构斜率（远月-近月）
    
    注意：使用价格/行权价比作为 IV 代理，不依赖 scipy
    """
    
    name = 'iv_term_structure'
    frequency = 'weekly'
    output_subdir = 'weekly'
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取不同到期月份的期权数据
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
        """
        query = f"""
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
            WHERE od.trade_date >= GREATEST('{start_date}'::date, CURRENT_DATE - INTERVAL '6 months')
              AND od.trade_date <= '{end_date}'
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
        return self.query(query)
    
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
            
            # 使用价格/行权价比作为IV代理（防止除零）
            near_strike = near_month['avg_strike']
            far_strike = far_month['avg_strike']
            
            near_iv_proxy = (near_month['avg_price'] / near_strike * 100) if near_strike > 0 else np.nan
            far_iv_proxy = (far_month['avg_price'] / far_strike * 100) if far_strike > 0 else np.nan
            
            results.append({
                'trade_date': date,
                'Near_Month_Days': near_month['avg_days_to_expiry'],
                'Far_Month_Days': far_month['avg_days_to_expiry'],
                'Near_IV_Proxy': near_iv_proxy,
                'Far_IV_Proxy': far_iv_proxy,
                'Term_Structure_Slope': (far_iv_proxy - near_iv_proxy) if not pd.isna(far_iv_proxy) and not pd.isna(near_iv_proxy) else np.nan,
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
        
        # 设置索引
        result_df = result_df.set_index('trade_date')
        
        return result_df
