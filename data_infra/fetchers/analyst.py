"""
分析师盈利预测指标 Fetcher

数据来源：tushare.stock_report_rc (分析师研报预测)
产出指标：
- 市场盈利预期修正（上调/下调家数比）
- 一致预期EPS变化
- 评级分布变化
"""

import pandas as pd
import numpy as np
from typing import Optional
from .base import BaseFetcher, FetcherRegistry


# ==================== 评级标准化映射（统一定义） ====================
# 用于所有分析师相关 Fetcher 的评级标准化

RATING_TO_CATEGORY = {
    # 正面评级 -> 'buy'
    '买入': 'buy',
    'Buy': 'buy',
    'BUY': 'buy',
    '强烈推荐': 'buy',
    '强推': 'buy',
    # 偏正面评级 -> 'overweight'
    '增持': 'overweight',
    '推荐': 'overweight',
    'Overweight': 'overweight',
    'OVERWEIGHT': 'overweight',
    '谨慎推荐': 'overweight',
    '优于大市': 'overweight',
    # 中性评级 -> 'neutral'
    '中性': 'neutral',
    'Neutral': 'neutral',
    'NEUTRAL': 'neutral',
    '持有': 'neutral',
    'Hold': 'neutral',
    'HOLD': 'neutral',
    '观望': 'neutral',
    # 负面评级 -> 'underweight'/'sell'
    '减持': 'underweight',
    'Underweight': 'underweight',
    'UNDERWEIGHT': 'underweight',
    '回避': 'underweight',
    '卖出': 'sell',
    'Sell': 'sell',
    'SELL': 'sell',
}

# 评级数值化（用于 RatingMomentumFetcher）
RATING_TO_SCORE = {
    'buy': 2,
    'overweight': 1,
    'neutral': 0,
    'underweight': -1,
    'sell': -2,
}


def standardize_rating(rating: str) -> str:
    """标准化评级到统一类别"""
    return RATING_TO_CATEGORY.get(rating, 'other')


def rating_to_score(rating: str) -> int:
    """将原始评级转换为数值分数"""
    category = standardize_rating(rating)
    return RATING_TO_SCORE.get(category, 0)


@FetcherRegistry.register
class AnalystRevisionFetcher(BaseFetcher):
    """
    分析师盈利预期修正指标
    
    计算逻辑：
    1. 统计近N日内分析师对下一财年EPS预测的修正方向
    2. 上调/下调比例反映市场盈利预期变化
    
    注意：
    - 内部使用 2 年滚动窗口，但会与 pipeline 传入的 start_date/end_date 取交集
    - 输出按 trade_date 索引
    """
    
    name = 'analyst_revision'
    frequency = 'weekly'
    output_subdir = 'weekly'
    
    # 只关注当年和下一年预测
    TARGET_QUARTERS = ['Q4']  # 年度预测
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取分析师预测数据
        
        Parameters
        ----------
        start_date : str
            开始日期，格式 YYYY-MM-DD
        end_date : str
            结束日期，格式 YYYY-MM-DD
        """
        # 内部使用 2 年窗口，同时约束到配置的日期范围
        query = f"""
        SELECT 
            report_date::date as trade_date,
            ts_code,
            org_name,
            quarter,
            np,      -- 净利润预测(万元)
            eps,     -- EPS预测
            pe,      -- PE预测
            roe,     -- ROE预测
            rating   -- 评级
        FROM tushare.stock_report_rc
        WHERE report_date >= GREATEST('{start_date}'::date, CURRENT_DATE - INTERVAL '2 years')
          AND report_date <= '{end_date}'
          AND quarter LIKE '%Q4'  -- 年度预测
          AND eps IS NOT NULL
        ORDER BY report_date, ts_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算盈利预期修正指标"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        
        # 提取预测年份
        df['forecast_year'] = df['quarter'].str.extract(r'(\d{4})').astype(float)
        df['report_year'] = df['trade_date'].dt.year
        
        # 只保留对下一年的预测 (FY+1)
        df = df[df['forecast_year'] == df['report_year'] + 1].copy()
        
        if df.empty:
            return pd.DataFrame()
        
        # 按日期聚合统计
        daily_stats = []
        
        for date in df['trade_date'].unique():
            day_df = df[df['trade_date'] == date].copy()
            
            # 使用统一的评级标准化
            day_df['rating_std'] = day_df['rating'].apply(standardize_rating)
            
            rating_counts = day_df['rating_std'].value_counts()
            total_reports = len(day_df)
            
            stats = {
                'trade_date': date,
                'Total_Reports': total_reports,
                'Unique_Stocks': day_df['ts_code'].nunique(),
                'Unique_Analysts': day_df['org_name'].nunique(),
                'Buy_Count': rating_counts.get('buy', 0),
                'Overweight_Count': rating_counts.get('overweight', 0),
                'Neutral_Count': rating_counts.get('neutral', 0),
                'Underweight_Count': rating_counts.get('underweight', 0) + rating_counts.get('sell', 0),
                'Avg_EPS_Forecast': day_df['eps'].mean(),
                'Avg_PE_Forecast': day_df['pe'].mean(),
                'Avg_ROE_Forecast': day_df['roe'].mean(),
            }
            
            # 正面评级占比
            positive = stats['Buy_Count'] + stats['Overweight_Count']
            negative = stats['Underweight_Count']
            stats['Positive_Rating_Ratio'] = positive / total_reports if total_reports > 0 else None
            stats['Negative_Rating_Ratio'] = negative / total_reports if total_reports > 0 else None
            stats['Rating_Sentiment'] = (positive - negative) / total_reports if total_reports > 0 else None
            
            daily_stats.append(stats)
        
        result = pd.DataFrame(daily_stats)
        result = result.sort_values('trade_date').reset_index(drop=True)
        
        # 计算滚动变化
        result['Reports_MA5'] = result['Total_Reports'].rolling(5, min_periods=1).mean()
        result['Sentiment_MA5'] = result['Rating_Sentiment'].rolling(5, min_periods=1).mean()
        result['Sentiment_MA20'] = result['Rating_Sentiment'].rolling(20, min_periods=5).mean()
        
        # 情绪变化
        result['Sentiment_Change_5D'] = result['Sentiment_MA5'] - result['Sentiment_MA5'].shift(5)
        
        # 设置索引
        result = result.set_index('trade_date')
        
        return result


@FetcherRegistry.register
class ConsensusEPSFetcher(BaseFetcher):
    """
    一致预期EPS变化指标
    
    计算逻辑：
    1. 对每只股票取最近N日分析师EPS预测的中位数作为一致预期
    2. 计算一致预期的周度/月度变化
    3. 聚合为全市场一致预期变化指标
    """
    
    name = 'consensus_eps'
    frequency = 'weekly'
    output_subdir = 'weekly'
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取一致预期数据
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
        """
        query = f"""
        WITH recent_forecasts AS (
            SELECT 
                report_date::date as trade_date,
                ts_code,
                quarter,
                eps,
                np,
                -- 为每个股票每个日期取最新预测
                ROW_NUMBER() OVER (
                    PARTITION BY ts_code, report_date::date, quarter 
                    ORDER BY report_date DESC
                ) as rn
            FROM tushare.stock_report_rc
            WHERE report_date >= GREATEST('{start_date}'::date, CURRENT_DATE - INTERVAL '1 year')
              AND report_date <= '{end_date}'
              AND quarter LIKE '%Q4'
              AND eps IS NOT NULL
              AND eps > 0  -- 正EPS
        )
        SELECT trade_date, ts_code, quarter, eps, np
        FROM recent_forecasts
        WHERE rn = 1
        ORDER BY trade_date, ts_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算一致预期变化"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df['forecast_year'] = df['quarter'].str.extract(r'(\d{4})').astype(float)
        df['report_year'] = df['trade_date'].dt.year
        
        # 只保留FY+1预测
        df = df[df['forecast_year'] == df['report_year'] + 1].copy()
        
        if df.empty:
            return pd.DataFrame()
        
        # 按日期计算全市场一致预期统计
        daily_stats = df.groupby('trade_date').agg({
            'eps': ['median', 'mean', 'std', 'count'],
            'np': ['median', 'mean']
        }).reset_index()
        
        daily_stats.columns = [
            'trade_date', 
            'Consensus_EPS_Median', 'Consensus_EPS_Mean', 'Consensus_EPS_Std', 'Coverage_Count',
            'Consensus_NP_Median', 'Consensus_NP_Mean'
        ]
        
        daily_stats = daily_stats.sort_values('trade_date').reset_index(drop=True)
        
        # 计算变化
        daily_stats['Consensus_EPS_Change_5D'] = daily_stats['Consensus_EPS_Median'].pct_change(5) * 100
        daily_stats['Consensus_EPS_Change_20D'] = daily_stats['Consensus_EPS_Median'].pct_change(20) * 100
        daily_stats['Coverage_Change_5D'] = daily_stats['Coverage_Count'].diff(5)
        
        # EPS变化方向计数
        daily_stats['EPS_Up_Signal'] = (daily_stats['Consensus_EPS_Change_5D'] > 0).astype(int)
        daily_stats['EPS_Up_Streak'] = daily_stats['EPS_Up_Signal'].groupby(
            (daily_stats['EPS_Up_Signal'] != daily_stats['EPS_Up_Signal'].shift()).cumsum()
        ).cumsum()
        
        # 设置索引
        daily_stats = daily_stats.set_index('trade_date')
        
        return daily_stats


@FetcherRegistry.register
class RatingMomentumFetcher(BaseFetcher):
    """
    评级动量指标
    
    计算逻辑：
    1. 统计评级上调/下调的股票数量
    2. 计算净上调比例作为市场情绪指标
    
    评级数值化（使用统一的 RATING_TO_SCORE 映射）：
    - buy: 2
    - overweight: 1
    - neutral: 0
    - underweight: -1
    - sell: -2
    """
    
    name = 'rating_momentum'
    frequency = 'weekly'
    output_subdir = 'weekly'
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取评级数据
        
        Parameters
        ----------
        start_date : str
            开始日期
        end_date : str
            结束日期
        """
        query = f"""
        SELECT 
            report_date::date as trade_date,
            ts_code,
            org_name,
            rating
        FROM tushare.stock_report_rc
        WHERE report_date >= GREATEST('{start_date}'::date, CURRENT_DATE - INTERVAL '1 year')
          AND report_date <= '{end_date}'
          AND rating IS NOT NULL
        ORDER BY report_date, ts_code, org_name
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算评级动量"""
        if df.empty:
            return pd.DataFrame()
        
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        
        # 使用统一的评级数值化函数
        df['rating_score'] = df['rating'].apply(rating_to_score)
        
        # 按日期聚合
        daily_stats = df.groupby('trade_date').agg({
            'rating_score': ['sum', 'mean', 'count'],
            'ts_code': 'nunique'
        }).reset_index()
        
        daily_stats.columns = [
            'trade_date',
            'Rating_Score_Sum', 'Rating_Score_Mean', 'Rating_Count',
            'Rated_Stocks'
        ]
        
        daily_stats = daily_stats.sort_values('trade_date').reset_index(drop=True)
        
        # 标准化（防止除零）
        daily_stats['Rating_Score_Normalized'] = np.where(
            daily_stats['Rating_Count'] > 0,
            daily_stats['Rating_Score_Sum'] / daily_stats['Rating_Count'],
            np.nan
        )
        
        # 动量
        daily_stats['Rating_MOM_5D'] = daily_stats['Rating_Score_Mean'].rolling(5).mean()
        daily_stats['Rating_MOM_20D'] = daily_stats['Rating_Score_Mean'].rolling(20).mean()
        daily_stats['Rating_MOM_Spread'] = daily_stats['Rating_MOM_5D'] - daily_stats['Rating_MOM_20D']
        
        # 评级活跃度
        daily_stats['Rating_Activity_MA5'] = daily_stats['Rating_Count'].rolling(5).mean()
        daily_stats['Rating_Activity_Change'] = daily_stats['Rating_Activity_MA5'].pct_change(5) * 100
        
        # 设置索引
        daily_stats = daily_stats.set_index('trade_date')
        
        return daily_stats
