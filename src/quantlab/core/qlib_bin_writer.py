"""
Qlib 原生二进制格式（.bin）写入器

实现 Qlib 标准的列式存储格式（Column-Oriented Storage），完全兼容 Qlib 的 ExpressionEngine。

存储结构：
    features/
        <instrument_id>/
            open.bin
            close.bin
            volume.bin
            ...

文件格式：
    - 无文件头（无 Magic/Version）
    - 纯 float32 数组（Little Endian）
    - 索引严格对齐全局 Calendar（calendars/day.txt）
    - 缺失值使用 np.nan 填充

使用方式：
    writer = QlibBinWriter(output_dir)
    writer.write_instrument_data("sh600000", data_df)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Union

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class QlibBinWriter:
    """
    Qlib 标准二进制格式写入器
    
    负责将 DataFrame 数据写入为 Qlib 要求的列式二进制文件。
    """

    def __init__(self, output_dir: Union[str, Path]):
        """
        初始化写入器

        Parameters
        ----------
        output_dir : Union[str, Path]
            输出根目录（通常为 store_path）
            会自动在其下创建 features/ 目录
        """
        self.output_dir = Path(output_dir)
        self.features_dir = self.output_dir / "features"
        self.features_dir.mkdir(parents=True, exist_ok=True)

    def write_instrument_data(
        self, 
        instrument: str, 
        data: pd.DataFrame, 
        fields: List[str]
    ) -> None:
        """
        写入单个股票的数据

        Parameters
        ----------
        instrument : str
            Qlib 格式的股票代码（如 sh600000），将作为目录名
        data : pd.DataFrame
            股票数据，索引必须已经与全局 Calendar 对齐。
            缺失日期应该是 NaN。
            必须包含 fields 中指定的所有列。
        fields : List[str]
            需要写入的字段列表
        """
        # 创建股票专用目录: features/<instrument>/
        # Qlib 使用小写文件名
        inst_dir = self.features_dir / instrument.lower()
        inst_dir.mkdir(parents=True, exist_ok=True)

        for field in fields:
            if field not in data.columns:
                # 如果缺少字段，全填 NaN
                logger.debug(f"股票 {instrument} 缺少字段 {field}，填充 NaN")
                series = np.full(len(data), np.nan, dtype=np.float32)
            else:
                s = data[field]
                # 转换数据类型
                if np.issubdtype(s.dtype, np.number):
                    # 数值类型：转 float32
                    series = s.astype(np.float32).values
                else:
                    # 非数值类型：强制转数值（coerce），无法转换的变为 NaN
                    series = pd.to_numeric(s, errors='coerce').astype(np.float32).values
            
            # Qlib 的 Day 格式使用 float32，即使是 volume/amount
            # 文件格式：features/<instrument>/<field>.bin
            # 注意：numpy.tofile() 会将 NaN 写入为 IEEE 754 标准的 NaN 表示
            # Qlib 可以正确读取这些 NaN 值
            file_path = inst_dir / f"{field.lower()}.bin"
            
            # 直接写入 raw bytes（float32 Little Endian）
            # NaN 值会被正确写入为 0x7FC00000 (IEEE 754 NaN)
            series.tofile(file_path)

    @staticmethod
    def cleanup(output_dir: Union[str, Path]):
        """如果需要清理写入失败的目录"""
        pass


__all__ = [
    "QlibBinWriter",
]
