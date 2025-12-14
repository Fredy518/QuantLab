"""
行业指数获取器

包含申万行业指数收益、行业宽度等指标。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from data_infra.fetchers.base import BaseFetcher, FetcherRegistry


@FetcherRegistry.register
class IndustryReturnFetcher(BaseFetcher):
    """申万一级行业指数收益获取器"""
    
    name = "industry_return"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取申万一级行业指数收益"""
        # 申万一级行业指数（31个）
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_swdaily
        WHERE trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
          AND ts_code IN (SELECT DISTINCT l1_code FROM tushare.index_swmember)
        ORDER BY trade_date, ts_code
        """
        df = self.query(query)
        
        if df.empty:
            self.logger.warning("No SW industry data found")
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        # 转为宽表
        pivot = df.pivot(index="trade_date", columns="ts_code", values="close")

        # 计算日收益率
        returns = pivot.pct_change()

        # 重命名列
        returns.columns = [f"SW_{c.replace('.SI', '')}" for c in returns.columns]
        
        return returns


@FetcherRegistry.register
class IndustryBreadthFetcher(BaseFetcher):
    """行业宽度获取器
    
    计算上涨行业占比、行业收益分散度等。
    """
    
    name = "industry_breadth"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取行业宽度指标"""
        # 申万一级行业指数
        query = f"""
        SELECT trade_date, ts_code, close
        FROM tushare.index_swdaily
        WHERE trade_date >= '{start_date}'
          AND trade_date <= '{end_date}'
          AND ts_code IN (SELECT DISTINCT l1_code FROM tushare.index_swmember)
        ORDER BY trade_date, ts_code
        """
        df = self.query(query)
        
        if df.empty:
            return pd.DataFrame()
        
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df["close"] = df["close"].astype(float)
        
        pivot = df.pivot(index="trade_date", columns="ts_code", values="close")
        returns = pivot.pct_change()
        
        results = {}
        
        # 上涨行业占比
        results["Industry_Up_Ratio"] = (returns > 0).sum(axis=1) / returns.notna().sum(axis=1)
        
        # 强势行业占比（涨幅 > 1%）
        results["Industry_Strong_Ratio"] = (returns > 0.01).sum(axis=1) / returns.notna().sum(axis=1)
        
        # 弱势行业占比（跌幅 > 1%）
        results["Industry_Weak_Ratio"] = (returns < -0.01).sum(axis=1) / returns.notna().sum(axis=1)
        
        # 行业收益标准差（分散度）
        results["Industry_Return_Std"] = returns.std(axis=1)
        
        # 行业收益偏度（正偏 = 少数行业强势，负偏 = 少数行业弱势）
        results["Industry_Return_Skew"] = returns.apply(
            lambda x: x.dropna().skew() if x.notna().sum() >= 5 else np.nan, axis=1
        )
        
        # 5 日滚动上涨行业占比
        results["Industry_Up_Ratio_5D"] = results["Industry_Up_Ratio"].rolling(5, min_periods=3).mean()
        
        return pd.DataFrame(results)


@FetcherRegistry.register
class MarketIndustryFlowFetcher(BaseFetcher):
    """行业维度成交与涨跌结构获取器（申万二级）
    
    基于 stock_factor_pro 与 index_swmember，按申万二级行业聚合：
    - 行业内上涨/下跌个股数量与比例
    - 行业内成交额、上涨/下跌成交额及其在行业内的占比
    - 行业成交额占全市场成交额的比例
    - 上涨/下跌个股的平均涨跌幅（衡量涨跌“质量”）
    
    说明：
    - 行业分类使用 tushare.index_swmember 中的 l2_code
    - 通过 in_date/out_date 区间与每日 ts_code 做关联
    """
    
    name = "market_industry_flow"
    frequency = "daily"
    output_subdir = "daily"
    
    def fetch(self, start_date: str, end_date: str) -> pd.DataFrame:
        """获取行业维度成交与涨跌结构的原始聚合数据"""
        query = f"""
        WITH sw_map AS (
            SELECT 
                ts_code,
                l2_code,
                in_date,
                out_date
            FROM tushare.index_swmember
            WHERE l2_code IS NOT NULL
        ),
        factor AS (
            SELECT 
                trade_date,
                ts_code,
                pct_chg,
                amount
            FROM tushare.stock_factor_pro
            WHERE trade_date >= '{start_date}'
              AND trade_date <= '{end_date}'
              AND amount IS NOT NULL
        ),
        joined AS (
            SELECT
                f.trade_date,
                m.l2_code,
                f.pct_chg,
                f.amount
            FROM factor f
            JOIN sw_map m
              ON f.ts_code = m.ts_code
             AND f.trade_date >= m.in_date
             AND (m.out_date IS NULL OR f.trade_date <= m.out_date)
        ),
        agg AS (
            SELECT
                trade_date,
                l2_code,
                COUNT(*) AS total_count,
                SUM(CASE WHEN pct_chg > 0 THEN 1 ELSE 0 END) AS up_count,
                SUM(CASE WHEN pct_chg < 0 THEN 1 ELSE 0 END) AS down_count,
                SUM(amount) / 100000000.0 AS industry_amount_billion,
                SUM(amount) FILTER (WHERE pct_chg > 0) / 100000000.0 AS up_amount_billion,
                SUM(amount) FILTER (WHERE pct_chg < 0) / 100000000.0 AS down_amount_billion,
                AVG(pct_chg) FILTER (WHERE pct_chg > 0) AS avg_up_return,
                AVG(pct_chg) FILTER (WHERE pct_chg < 0) AS avg_down_return
            FROM joined
            GROUP BY trade_date, l2_code
        ),
        market AS (
            SELECT
                trade_date,
                SUM(industry_amount_billion) AS market_amount_billion
            FROM agg
            GROUP BY trade_date
        )
        SELECT
            a.trade_date,
            a.l2_code,
            a.total_count,
            a.up_count,
            a.down_count,
            a.industry_amount_billion,
            a.up_amount_billion,
            a.down_amount_billion,
            a.avg_up_return,
            a.avg_down_return,
            m.market_amount_billion
        FROM agg a
        JOIN market m USING (trade_date)
        ORDER BY a.trade_date, a.l2_code
        """
        return self.query(query)
    
    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """将行业聚合结果整理为宽表格式"""
        if df.empty:
            return pd.DataFrame()
        
        df = df.copy()
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        
        # 基础比率与结构指标
        total = df["total_count"].replace(0, np.nan)
        df["up_ratio"] = df["up_count"] / total
        df["up_down_ratio"] = df["up_count"] / (df["down_count"] + 1)
        
        # 行业内成交额结构
        ind_amount = df["industry_amount_billion"].replace(0, np.nan)
        df["up_amount_ratio_in_industry"] = df["up_amount_billion"] / ind_amount
        df["down_amount_ratio_in_industry"] = df["down_amount_billion"] / ind_amount
        
        # 行业成交额占全市场比例
        market_amount = df["market_amount_billion"].replace(0, np.nan)
        df["industry_amount_ratio_market"] = df["industry_amount_billion"] / market_amount
        
        # 需要透视的指标列表
        metrics = [
            "up_ratio",
            "up_down_ratio",
            "industry_amount_billion",
            "industry_amount_ratio_market",
            "up_amount_billion",
            "down_amount_billion",
            "up_amount_ratio_in_industry",
            "down_amount_ratio_in_industry",
            "avg_up_return",
            "avg_down_return",
        ]
        
        result_frames = []
        for metric in metrics:
            pivot = df.pivot(index="trade_date", columns="l2_code", values=metric)
            # 列名编码：<L2代码>_<指标名>
            pivot.columns = [f"{code}_{metric}" for code in pivot.columns]
            result_frames.append(pivot)
        
        result = pd.concat(result_frames, axis=1).sort_index()
        result.index.name = "trade_date"
        
        return result

