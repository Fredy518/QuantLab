"""
qlib Alpha158 因子集成

本模块封装 qlib 的 Alpha158 因子集，提供与 QuantLab 兼容的接口。
Alpha158 是 qlib 内置的 158 个技术因子集合，广泛用于量化研究。

运行方式：
python -m quantlab.alphas.qlib_alpha158

参考：
- qlib Alpha158: https://qlib.readthedocs.io/en/latest/component/data.html#alpha158
- 原始论文: Chen et al. (2020) - IJCAI
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union, Tuple

import pandas as pd
import numpy as np

from .metadata import AlphaMetadata

logger = logging.getLogger(__name__)

# 检查 qlib 是否可用
try:
    import qlib
    from qlib.contrib.data.handler import Alpha158
    from qlib.data.dataset import DatasetH
    _HAS_QLIB = True
except ImportError:
    _HAS_QLIB = False
    logger.warning("qlib 未安装，Alpha158 功能不可用。请安装: pip install qlib-ai")


# 元数据定义
METADATA = AlphaMetadata(
    name="Alpha158",
    description="qlib 内置的 158 个技术因子集合。包括价格变化、成交量、波动率等多维度因子。"
                "这些因子经过大规模实证验证,在 A 股市场表现稳定。",
    parameters={
        "instruments": {
            "type": "Union[str, List[str]]",
            "default": "csi300",
            "description": "股票池。可以是预定义池（如 'csi300'）或股票列表"
        },
        "start_time": {
            "type": "str",
            "default": "2015-01-01",
            "description": "数据起始时间（YYYY-MM-DD）"
        },
        "end_time": {
            "type": "str",
            "default": "2024-12-31",
            "description": "数据结束时间（YYYY-MM-DD）"
        },
        "fit_start_time": {
            "type": "str",
            "default": "2015-01-01",
            "description": "预处理拟合起始时间（用于标准化等）"
        },
        "fit_end_time": {
            "type": "str",
            "default": "2023-12-31",
            "description": "预处理拟合结束时间"
        },
        "freq": {
            "type": "str",
            "default": "day",
            "description": "数据频率：day（日度）"
        },
    },
    expected_ic_range=(0.02, 0.10),
    applicable_frequencies=["daily"],
    reference="qlib Alpha158: https://qlib.readthedocs.io/en/latest/component/data.html#alpha158",
    author="Microsoft Qlib Team / QuantLab Integration",
    created_at="2024-12-16",
    tags=["qlib", "technical", "multi-factor", "ml-ready"],
    notes="需要先安装 qlib: pip install qlib-ai\n"
          "建议使用 QlibStoreBuilder 预先构建 qlib_store 以获得最佳性能。\n"
          "Alpha158 包含 158 个因子，适合作为机器学习模型的特征输入。"
)


class Alpha158Provider:
    """
    Alpha158 因子提供者
    
    封装 qlib 的 Alpha158Handler，提供与 QuantLab 兼容的接口。
    
    使用方式 1（推荐）：基于已有 qlib_store
        >>> from quantlab.alphas.qlib_alpha158 import Alpha158Provider
        >>> provider = Alpha158Provider(qlib_store_path="data/derived/qlib_store")
        >>> factors = provider.get_factors(
        ...     instruments=["000001.SZ", "600000.SH"],
        ...     start_time="2023-01-01",
        ...     end_time="2023-12-31"
        ... )
    
    使用方式 2：自动构建 qlib_store
        >>> from quantlab.alphas.qlib_alpha158 import Alpha158Provider
        >>> provider = Alpha158Provider(auto_build_store=True)
        >>> factors = provider.get_factors(
        ...     instruments=["000001.SZ", "600000.SH"],
        ...     start_time="2023-01-01",
        ...     end_time="2023-12-31"
        ... )
    """
    
    def __init__(
        self,
        qlib_store_path: Optional[Union[str, Path]] = None,
        auto_build_store: bool = False,
        region: str = "cn"
    ):
        """
        初始化 Alpha158Provider
        
        Args:
            qlib_store_path: qlib store 路径。如果为 None 且 auto_build_store=False，
                           则使用默认路径 data/derived/qlib_store
            auto_build_store: 是否自动构建 qlib_store（如果不存在）
            region: 市场区域，默认 "cn"（中国 A 股）
        
        Raises:
            ImportError: 如果 qlib 未安装
            ValueError: 如果 qlib_store_path 不存在且 auto_build_store=False
        """
        if not _HAS_QLIB:
            raise ImportError(
                "qlib 未安装，Alpha158 功能不可用。\n"
                "请安装: pip install qlib-ai"
            )
        
        # 确定 qlib_store 路径（允许传入 base 目录 / store 目录 / meta 文件）
        if qlib_store_path is None:
            from quantlab.core.paths import PathManager
            qlib_store_path = PathManager.QLIB_STORE

        # 用户传入的“根路径”（可能是 base 目录）
        self.qlib_store_root = Path(qlib_store_path)
        self.auto_build_store = auto_build_store
        self.region = region
        self._qlib_initialized = False
        self._resolved_store_dir: Optional[Path] = None
        
        # 检查 qlib_store 是否存在（若传入 base 目录，则需要进一步解析）
        if not self.qlib_store_root.exists():
            if auto_build_store:
                logger.warning(
                    f"qlib_store 不存在: {self.qlib_store_root}\n"
                    f"将在首次调用 get_factors 时自动构建"
                )
            else:
                raise ValueError(
                    f"qlib_store 不存在: {self.qlib_store_root}\n"
                    f"请先使用 QlibStoreBuilder 构建 qlib_store，或设置 auto_build_store=True"
                )

        # 若目录存在，尝试解析到“可供 qlib 使用的 store 目录”
        if self.qlib_store_root.exists():
            try:
                from quantlab.core.qlib_store import resolve_qlib_store_dir
                self._resolved_store_dir = resolve_qlib_store_dir(self.qlib_store_root)
            except Exception:
                # 允许 base 目录为空（后续 auto_build_store 会构建）
                self._resolved_store_dir = None

        logger.info(f"Alpha158Provider 初始化成功，qlib_store_root: {self.qlib_store_root}")
    
    def _ensure_qlib_initialized(self):
        """确保 qlib 已初始化"""
        if self._qlib_initialized:
            return

        # 确保已解析到 store 目录
        if self._resolved_store_dir is None:
            raise ValueError(
                f"未解析到可用的 qlib store 目录: {self.qlib_store_root}\n"
                f"请先构建 qlib_store，或设置 auto_build_store=True 并调用 get_factors() 触发构建。"
            )

        logger.info(f"初始化 qlib，provider_uri={self._resolved_store_dir}, region={self.region}")
        qlib.init(
            provider_uri=str(self._resolved_store_dir),
            region=self.region,
        )
        self._qlib_initialized = True
        logger.info("qlib 初始化完成")
    
    def _ensure_qlib_store(
        self,
        instruments: List[str],
        start_time: str,
        end_time: str
    ):
        """
        确保 qlib_store 存在
        
        如果 auto_build_store=True 且 store 不存在，则自动构建
        """
        # 已解析到 store 目录且存在，则直接返回
        if self._resolved_store_dir is not None and self._resolved_store_dir.exists():
            return
        
        if not self.auto_build_store:
            raise ValueError(
                f"qlib_store 不存在: {self.qlib_store_root}\n"
                f"请先使用 QlibStoreBuilder 构建，或设置 auto_build_store=True"
            )
        
        logger.info("自动构建 qlib_store...")
        from quantlab.core.qlib_store import (
            DEFAULT_QLIB_STORE_FIELDS,
            build_qlib_store,
            resolve_qlib_store_dir,
        )

        meta_path = build_qlib_store(
            instruments=instruments,
            start_date=datetime.strptime(start_time, "%Y-%m-%d"),
            end_date=datetime.strptime(end_time, "%Y-%m-%d"),
            # Alpha158 所需：open/high/low/close/volume/vwap/factor；vwap 可由 amount/volume 计算
            fields=DEFAULT_QLIB_STORE_FIELDS,
            freq="day",
            output_dir=self.qlib_store_root,  # 允许用户传入 base 目录
        )
        self._resolved_store_dir = resolve_qlib_store_dir(meta_path)
        logger.info(f"qlib_store 构建完成: {meta_path} (store_dir={self._resolved_store_dir})")
    
    def get_factors(
        self,
        instruments: Union[str, List[str]] = "csi300",
        start_time: str = "2023-01-01",
        end_time: str = "2023-12-31",
        fit_start_time: Optional[str] = None,
        fit_end_time: Optional[str] = None,
        freq: str = "day"
    ) -> pd.DataFrame:
        """
        获取 Alpha158 因子
        
        Args:
            instruments: 股票池或股票列表
                - 预定义池: "csi300", "csi500" 等（需要 qlib_store 中包含）
                - 股票列表: ["000001.SZ", "600000.SH"]
            start_time: 数据起始时间（YYYY-MM-DD）
            end_time: 数据结束时间（YYYY-MM-DD）
            fit_start_time: 预处理拟合起始时间（用于标准化等），默认与 start_time 相同
            fit_end_time: 预处理拟合结束时间，默认与 end_time 相同
            freq: 数据频率，默认 "day"
        
        Returns:
            Alpha158 因子 DataFrame
            - Index: MultiIndex (datetime, instrument)
            - Columns: 158 个因子列（KLEN, KMID, KLOW, ..., WVMA60 等）
        
        Example:
            >>> provider = Alpha158Provider()
            >>> factors = provider.get_factors(
            ...     instruments=["000001.SZ", "600000.SH"],
            ...     start_time="2023-01-01",
            ...     end_time="2023-12-31"
            ... )
            >>> print(factors.shape)  # (交易日数 * 股票数, 158)
            >>> print(factors.columns[:5])  # ['KLEN', 'KMID', 'KLOW', 'KLOW2', 'KSFT']
        """
        # 参数处理
        if fit_start_time is None:
            fit_start_time = start_time
        if fit_end_time is None:
            fit_end_time = end_time
        
        # 如果是股票列表，确保 qlib_store 存在
        if isinstance(instruments, list):
            self._ensure_qlib_store(instruments, start_time, end_time)
        
        # 初始化 qlib
        self._ensure_qlib_initialized()
        
        # 创建 Alpha158 handler
        logger.info(
            f"创建 Alpha158 handler: instruments={instruments}, "
            f"time_range=[{start_time}, {end_time}]"
        )
        
        handler = Alpha158(
            instruments=instruments,
            start_time=start_time,
            end_time=end_time,
            fit_start_time=fit_start_time,
            fit_end_time=fit_end_time,
            freq=freq,
        )
        
        # 获取因子数据
        logger.info("加载 Alpha158 因子...")
        df = handler.fetch()
        
        logger.info(f"Alpha158 因子加载完成: shape={df.shape}")
        return df
    
    def get_dataset(
        self,
        instruments: Union[str, List[str]] = "csi300",
        start_time: str = "2015-01-01",
        end_time: str = "2024-12-31",
        fit_start_time: Optional[str] = None,
        fit_end_time: Optional[str] = None,
        segments: Optional[Dict[str, Tuple[str, str]]] = None,
        freq: str = "day"
    ) -> "DatasetH":
        """
        获取 Alpha158 数据集（用于机器学习）
        
        返回 qlib 的 DatasetH 对象，包含训练/验证/测试集切分。
        适合直接用于 qlib 模型训练。
        
        Args:
            instruments: 股票池或股票列表
            start_time: 数据起始时间
            end_time: 数据结束时间
            fit_start_time: 预处理拟合起始时间
            fit_end_time: 预处理拟合结束时间
            segments: 数据集切分，格式为 {"train": ("2015-01-01", "2020-12-31"), ...}
                     如果为 None，使用默认切分
            freq: 数据频率
        
        Returns:
            qlib DatasetH 对象，可用于模型训练
        
        Example:
            >>> provider = Alpha158Provider()
            >>> dataset = provider.get_dataset(
            ...     instruments=["000001.SZ", "600000.SH"],
            ...     segments={
            ...         "train": ("2015-01-01", "2020-12-31"),
            ...         "valid": ("2021-01-01", "2021-12-31"),
            ...         "test":  ("2022-01-01", "2023-12-31")
            ...     }
            ... )
            >>> # 直接用于 qlib 模型
            >>> from qlib.contrib.model.gbdt import LGBModel
            >>> model = LGBModel()
            >>> model.fit(dataset)
        """
        # 参数处理
        if fit_start_time is None:
            fit_start_time = start_time
        if fit_end_time is None:
            fit_end_time = end_time
        
        if segments is None:
            # 默认切分：60% train, 20% valid, 20% test
            segments = {
                "train": ("2015-01-01", "2020-12-31"),
                "valid": ("2021-01-01", "2021-12-31"),
                "test":  ("2022-01-01", "2023-12-31"),
            }
        
        # 如果是股票列表，确保 qlib_store 存在
        if isinstance(instruments, list):
            # 使用 segments 中最早和最晚的时间来构建 store
            all_times = [t for seg in segments.values() for t in seg]
            store_start = min(all_times)
            store_end = max(all_times)
            self._ensure_qlib_store(instruments, store_start, store_end)
        
        # 初始化 qlib
        self._ensure_qlib_initialized()
        
        # 创建 Alpha158 handler
        logger.info(
            f"创建 Alpha158 dataset: instruments={instruments}, "
            f"segments={segments}"
        )
        
        handler = Alpha158(
            instruments=instruments,
            start_time=start_time,
            end_time=end_time,
            fit_start_time=fit_start_time,
            fit_end_time=fit_end_time,
            freq=freq,
        )
        
        # 创建 DatasetH
        dataset = DatasetH(handler, segments=segments)
        
        logger.info("Alpha158 dataset 创建完成")
        return dataset


# 便捷函数
def get_alpha158_factors(
    instruments: Union[str, List[str]] = "csi300",
    start_time: str = "2023-01-01",
    end_time: str = "2023-12-31",
    qlib_store_path: Optional[Union[str, Path]] = None,
    auto_build_store: bool = False
) -> pd.DataFrame:
    """
    获取 Alpha158 因子（便捷函数）
    
    这是 Alpha158Provider.get_factors 的快捷方式，适合快速使用。
    
    Args:
        instruments: 股票池或股票列表
        start_time: 数据起始时间（YYYY-MM-DD）
        end_time: 数据结束时间（YYYY-MM-DD）
        qlib_store_path: qlib store 路径，默认使用 data/derived/qlib_store
        auto_build_store: 是否自动构建 qlib_store（如果不存在）
    
    Returns:
        Alpha158 因子 DataFrame
    
    Example:
        >>> from quantlab.alphas.qlib_alpha158 import get_alpha158_factors
        >>> factors = get_alpha158_factors(
        ...     instruments=["000001.SZ", "600000.SH"],
        ...     start_time="2023-01-01",
        ...     end_time="2023-12-31",
        ...     auto_build_store=True
        ... )
    """
    provider = Alpha158Provider(
        qlib_store_path=qlib_store_path,
        auto_build_store=auto_build_store
    )
    return provider.get_factors(
        instruments=instruments,
        start_time=start_time,
        end_time=end_time
    )


# 使用示例
if __name__ == "__main__":
    print("=" * 80)
    print("Alpha158 因子提供者 - 使用示例")
    print("=" * 80)
    
    # 示例 1：基于已有 qlib_store
    print("\n示例 1：基于已有 qlib_store 获取因子")
    print("-" * 80)
    
    try:
        from quantlab.core.paths import PathManager
        
        # 检查 qlib_store 是否存在
        if PathManager.QLIB_STORE.exists():
            provider = Alpha158Provider()
            
            # 获取少量股票的因子（示例）
            factors = provider.get_factors(
                instruments=["000001.SZ", "600000.SH"],
                start_time="2023-01-01",
                end_time="2023-01-31",  # 只获取 1 月份的数据，减少输出
            )
            
            print(f"\n因子数据形状: {factors.shape}")
            print(f"因子列数: {len(factors.columns)}")
            print(f"因子列名（前 10 个）: {list(factors.columns[:10])}")
            print(f"\n因子数据（前 5 行）:")
            print(factors.head())
            
        else:
            print(f"qlib_store 不存在: {PathManager.QLIB_STORE}")
            print("请先运行 QlibStoreBuilder 构建 qlib_store，或使用 auto_build_store=True")
    
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        print("\n请先安装 qlib: pip install qlib-ai")
    except Exception as e:
        print(f"❌ 运行错误: {e}")
        import traceback
        traceback.print_exc()
    
    # 示例 2：自动构建 qlib_store
    print("\n" + "=" * 80)
    print("示例 2：自动构建 qlib_store（需要 alphadb 连接）")
    print("-" * 80)
    print("提示：如果需要自动构建 qlib_store，请设置 auto_build_store=True")
    print("      这需要配置好 alphadb 数据库连接（.env 文件）")
    
    # 元数据
    print("\n" + "=" * 80)
    print("Alpha158 元数据")
    print("=" * 80)
    print(METADATA)
