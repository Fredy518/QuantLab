"""
特征探索共享配置
================

所有拆分后的 notebook 共用的配置参数和工具函数。

使用说明：
    在使用本模块前，需要调用 setup_exploration_env() 初始化环境：
    
    >>> from quantlab.strategy_lab.configs.exploration_config import setup_exploration_env
    >>> setup_exploration_env()
"""

from pathlib import Path
import logging
import pandas as pd
import numpy as np
import warnings

from quantlab.core.paths import PathManager

logger = logging.getLogger(__name__)

# =============================================================================
# 路径配置（使用 PathManager）
# =============================================================================
PROJECT_ROOT = PathManager.PROJECT_ROOT
DATA_DIR = PathManager.DATA_DIR
STANDARDIZED_DIR = PathManager.FEATURE_STORE_DIR / "standardized"
OUTPUT_DIR = PathManager.EXPERIMENTS_OUTPUTS
CACHE_DIR = OUTPUT_DIR / "cache"

# =============================================================================
# 全局参数（默认值，可通过 setup_exploration_env() 修改）
# =============================================================================
RANDOM_SEED = 42
_EXPLORATION_ENV_INITIALIZED = False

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
# 环境初始化函数
# =============================================================================

def setup_exploration_env(seed: int = 42, suppress_warnings: bool = True) -> None:
    """
    初始化探索环境
    
    此函数应在使用本模块前调用，用于：
    1. 创建必要的缓存目录
    2. 设置随机种子
    3. 配置警告过滤
    
    Args:
        seed: 随机种子（默认 42）
        suppress_warnings: 是否抑制警告（默认 True）
        
    Example:
        >>> setup_exploration_env(seed=42)
        >>> # 现在可以安全使用本模块的其他函数
        
    Note:
        此函数应在导入本模块后立即调用，以确保环境正确初始化。
    """
    global _EXPLORATION_ENV_INITIALIZED, RANDOM_SEED
    
    # 创建缓存目录
    PathManager.ensure_dir(CACHE_DIR)
    logger.debug(f"Created cache directory: {CACHE_DIR}")
    
    # 设置随机种子
    RANDOM_SEED = seed
    np.random.seed(seed)
    logger.debug(f"Set random seed to {seed}")
    
    # 配置警告过滤
    if suppress_warnings:
        warnings.filterwarnings('ignore')
        logger.debug("Suppressed warnings")
    
    _EXPLORATION_ENV_INITIALIZED = True
    logger.info("Exploration environment initialized")


# =============================================================================
# 缓存工具函数
# =============================================================================

def save_to_cache(df: pd.DataFrame, name: str) -> Path:
    """
    保存 DataFrame 到缓存
    
    Args:
        df: 要保存的 DataFrame
        name: 缓存名称（不包含扩展名）
        
    Returns:
        Path: 保存的文件路径
        
    Example:
        >>> df = pd.DataFrame({'a': [1, 2, 3]})
        >>> path = save_to_cache(df, 'my_data')
    """
    path = CACHE_DIR / f"{name}.parquet"
    df.to_parquet(path)
    logger.info(f"Cached: {path}")
    return path


def load_from_cache(name: str) -> pd.DataFrame:
    """
    从缓存加载 DataFrame
    
    Args:
        name: 缓存名称（不包含扩展名）
        
    Returns:
        pd.DataFrame: 加载的数据
        
    Raises:
        FileNotFoundError: 如果缓存不存在
        
    Example:
        >>> df = load_from_cache('my_data')
    """
    path = CACHE_DIR / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Cache not found: {path}")
    df = pd.read_parquet(path)
    logger.info(f"Loaded cache: {path} ({len(df)} rows)")
    return df


def cache_exists(name: str) -> bool:
    """
    检查缓存是否存在
    
    Args:
        name: 缓存名称（不包含扩展名）
        
    Returns:
        bool: 缓存是否存在
        
    Example:
        >>> if cache_exists('my_data'):
        ...     df = load_from_cache('my_data')
    """
    return (CACHE_DIR / f"{name}.parquet").exists()


# =============================================================================
# 通用打印函数
# =============================================================================

def print_section(title: str, char: str = "=", width: int = 70):
    """
    打印分节标题
    
    Args:
        title: 标题文本
        char: 分隔符字符（默认 "="）
        width: 总宽度（默认 70）
        
    Example:
        >>> print_section("Data Analysis")
    """
    print(f"\n{char * width}")
    print(f"  {title}")
    print(f"{char * width}")
