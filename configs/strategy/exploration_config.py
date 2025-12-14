"""
特征探索共享配置
================

所有拆分后的 notebook 共用的配置参数和工具函数。
"""

from pathlib import Path
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

# =============================================================================
# 路径配置
# =============================================================================
PROJECT_ROOT = Path(r"E:\QuantLab")
DATA_DIR = PROJECT_ROOT / "data"
STANDARDIZED_DIR = PROJECT_ROOT / "standardized"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "experiments"
CACHE_DIR = OUTPUT_DIR / "cache"

# 确保缓存目录存在
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# =============================================================================
# 全局参数
# =============================================================================
RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

# 回测时间范围
START_DATE = "2015-01-01"
END_DATE = "2024-12-31"

# 预测周期（交易日）
HORIZONS = {
    '1W': 5,      # 1周
    '2W': 10,     # 2周  
    '1M': 20,     # 1个月
    '3M': 60      # 3个月
}

# 推荐的目标列
TARGET_COLS_FOR_ANALYSIS = ['fwd_ret_1W', 'fwd_ret_2W', 'fwd_ret_1M', 'fwd_ret_3M']

# 目标周期配置
TARGET_HORIZONS = {
    '1W': {'days': 5, 'name': '1周', 'freq': 'weekly'},
    '2W': {'days': 10, 'name': '2周', 'freq': 'weekly'},
    '1M': {'days': 20, 'name': '1月', 'freq': 'monthly'},
    '3M': {'days': 60, 'name': '3月', 'freq': 'monthly'},
}

# 目标基准配置
TARGET_BENCHMARKS = {
    'CSI985': {'name': '中证全指', 'proxy_col': 'weekly_market_breadth_index_close'},
    'HS300': {'name': '沪深300', 'proxy_col': None},
    'ZZ500': {'name': '中证500', 'proxy_col': None},
    'ZZ1000': {'name': '中证1000', 'proxy_col': None},
}

# 分桶配置
BUCKET_CONFIG = {
    'binary': {'n_buckets': 2, 'labels': ['下跌', '上涨']},
    'ternary': {'n_buckets': 3, 'labels': ['下跌', '震荡', '上涨']},
    'quintile': {'n_buckets': 5, 'labels': ['Q1', 'Q2', 'Q3', 'Q4', 'Q5']},
}

# =============================================================================
# 缓存工具函数
# =============================================================================

def save_to_cache(df: pd.DataFrame, name: str) -> Path:
    """保存 DataFrame 到缓存"""
    path = CACHE_DIR / f"{name}.parquet"
    df.to_parquet(path)
    print(f"💾 已缓存: {path}")
    return path


def load_from_cache(name: str) -> pd.DataFrame:
    """从缓存加载 DataFrame"""
    path = CACHE_DIR / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"缓存不存在: {path}")
    df = pd.read_parquet(path)
    print(f"📂 已加载缓存: {path} ({len(df)} 行)")
    return df


def cache_exists(name: str) -> bool:
    """检查缓存是否存在"""
    return (CACHE_DIR / f"{name}.parquet").exists()


# =============================================================================
# 通用打印函数
# =============================================================================

def print_section(title: str, char: str = "=", width: int = 70):
    """打印分节标题"""
    print(f"\n{char * width}")
    print(f"  {title}")
    print(f"{char * width}")
