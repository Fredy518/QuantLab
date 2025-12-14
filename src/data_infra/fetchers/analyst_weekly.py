"""
分析师盈利预测指标 - 周频版本

数据来源：tushare.stock_report_rc (分析师研报预测)

周频设计理念：
- 以自然周为聚合单位，直接统计周内所有研报
- 周累计样本量更大，统计更稳定
- 关注周度情绪变化和周环比
- 适合周度调仓的择时策略

周定义说明：
- 使用 DATE_TRUNC('week') 按 ISO 周（周一起始）聚合
- week_start 为该周周一日期
- 若需对齐至周五，下游可用 week_start + 4 days
"""

import pandas as pd
import numpy as np
from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


# ==================== 评级标准化映射 ====================

RATING_TO_CATEGORY = {
    '买入': 'buy', 'Buy': 'buy', 'BUY': 'buy', '强烈推荐': 'buy', '强推': 'buy',
    '增持': 'overweight', '推荐': 'overweight', 'Overweight': 'overweight',
    '谨慎推荐': 'overweight', '优于大市': 'overweight',
    '中性': 'neutral', 'Neutral': 'neutral', '持有': 'neutral', 'Hold': 'neutral',
    '减持': 'underweight', 'Underweight': 'underweight', '回避': 'underweight',
    '卖出': 'sell', 'Sell': 'sell',
}

RATING_TO_SCORE = {'buy': 2, 'overweight': 1, 'neutral': 0, 'underweight': -1, 'sell': -2}


def standardize_rating(rating: str) -> str:
    return RATING_TO_CATEGORY.get(rating, 'other')


def rating_to_score(rating: str) -> int:
    return RATING_TO_SCORE.get(standardize_rating(rating), 0)


@FetcherRegistry.register
class AnalystRevisionWeeklyFetcher(BaseFetcher):
    """
    分析师盈利预期修正 - 周频版本
    
    周频特有指标：
    - 周累计研报数、覆盖股票数
    - 周度评级情绪（正面/负面比例）
    - 周内活跃度分布（周一vs周五）
    - 周环比变化
    """
    
    name = 'analyst_revision_weekly'
    frequency = 'weekly'
    output_subdir = 'weekly'
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周度聚合的分析师预测数据"""
        query = f"""
        WITH weekly_data AS (
            SELECT 
                DATE_TRUNC('week', report_date::date)::date as week_start,
                report_date::date as trade_date,
                ts_code,
                org_name,
                quarter,
                eps,
                pe,
                roe,
                rating,
                EXTRACT(DOW FROM report_date::date) as day_of_week
            FROM tushare.stock_report_rc
            WHERE report_date >= '{start_date}'
              AND report_date <= '{end_date}'
              AND quarter LIKE '%%Q4'
              AND eps IS NOT NULL
        )
        SELECT * FROM weekly_data
        ORDER BY week_start, trade_date
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算周度盈利预期指标"""
        if df.empty:
            return pd.DataFrame()
        
        df['week_start'] = pd.to_datetime(df['week_start'])
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        
        # 提取预测年份，只保留FY+1预测
        df['forecast_year'] = df['quarter'].str.extract(r'(\d{4})').astype(float)
        df['report_year'] = df['trade_date'].dt.year
        df = df[df['forecast_year'] == df['report_year'] + 1].copy()
        
        if df.empty:
            return pd.DataFrame()
        
        # 标准化评级
        df['rating_std'] = df['rating'].apply(standardize_rating)
        df['rating_score'] = df['rating'].apply(rating_to_score)
        
        # 按周聚合
        weekly_stats = []
        for week in df['week_start'].unique():
            week_df = df[df['week_start'] == week]
            
            # 基础统计
            stats = {
                'week_start': week,
                'total_reports': len(week_df),
                'unique_stocks': week_df['ts_code'].nunique(),
                'unique_analysts': week_df['org_name'].nunique(),
                'trading_days': week_df['trade_date'].nunique(),
            }
            
            # 评级分布
            rating_counts = week_df['rating_std'].value_counts()
            stats['buy_count'] = rating_counts.get('buy', 0)
            stats['overweight_count'] = rating_counts.get('overweight', 0)
            stats['neutral_count'] = rating_counts.get('neutral', 0)
            stats['underweight_count'] = rating_counts.get('underweight', 0) + rating_counts.get('sell', 0)
            
            # 情绪指标
            positive = stats['buy_count'] + stats['overweight_count']
            negative = stats['underweight_count']
            total = stats['total_reports']
            stats['positive_ratio'] = positive / total if total > 0 else None
            stats['negative_ratio'] = negative / total if total > 0 else None
            stats['sentiment'] = (positive - negative) / total if total > 0 else None
            stats['rating_score_mean'] = week_df['rating_score'].mean()
            
            # EPS/PE/ROE 预测均值
            stats['eps_forecast_mean'] = week_df['eps'].mean()
            stats['eps_forecast_median'] = week_df['eps'].median()
            stats['pe_forecast_mean'] = week_df['pe'].mean()
            stats['roe_forecast_mean'] = week_df['roe'].mean()
            
            # 周内分布（周一=1, 周五=5）
            day_counts = week_df['day_of_week'].value_counts()
            stats['monday_ratio'] = day_counts.get(1, 0) / total if total > 0 else 0
            stats['friday_ratio'] = day_counts.get(5, 0) / total if total > 0 else 0
            stats['early_week_ratio'] = (day_counts.get(1, 0) + day_counts.get(2, 0)) / total if total > 0 else 0
            
            weekly_stats.append(stats)
        
        result = pd.DataFrame(weekly_stats)
        result = result.sort_values('week_start').reset_index(drop=True)
        
        # 周环比变化
        result['reports_wow'] = result['total_reports'].pct_change() * 100
        result['sentiment_wow'] = result['sentiment'].diff()
        result['stocks_wow'] = result['unique_stocks'].pct_change() * 100
        
        # 4周移动平均（月度趋势）
        result['sentiment_ma4w'] = result['sentiment'].rolling(4, min_periods=2).mean()
        result['reports_ma4w'] = result['total_reports'].rolling(4, min_periods=2).mean()
        
        # 情绪动量
        result['sentiment_momentum'] = result['sentiment'] - result['sentiment_ma4w']
        
        # 覆盖率和覆盖率加权
        TOTAL_STOCKS_APPROX = 5000
        result['coverage_ratio'] = result['unique_stocks'] / TOTAL_STOCKS_APPROX
        result['coverage_weight'] = np.clip(result['coverage_ratio'] / 0.05, 0, 1)  # 5%为满权重
        result['weighted_sentiment'] = result['sentiment'] * result['coverage_weight']
        result['weighted_sentiment_ma4w'] = result['weighted_sentiment'].rolling(4, min_periods=2).mean()
        
        # 数据质量标志
        result['data_quality'] = 'normal'
        result.loc[result['total_reports'] < 50, 'data_quality'] = 'low_sample'
        result.loc[result['total_reports'] < 20, 'data_quality'] = 'unreliable'
        
        result = result.set_index('week_start')
        return result
