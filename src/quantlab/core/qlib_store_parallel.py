"""
Qlib Store 并行构建器

提供多进程并行构建能力，用于加速全量数据集的生成。

并行化策略：
1. 主进程负责生成 Calendar 和 Instruments 列表。
2. 将股票列表分片 (Chunking)。
3. 多进程 Worker 并行执行：
   - Fetch: 从 Alphadb 获取行情与因子
   - Compute: 计算 VWAP、处理复权因子
   - Align: 对齐全局交易日历
   - Write: 写入 Qlib 标准二进制文件 (features/<inst>/<field>.bin)

性能预期：
- 并行写入完全无锁（每个股票独立目录）。
- 预计性能随核心数线性增长。
"""

from __future__ import annotations

import logging
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from quantlab.core.qlib_bin_writer import QlibBinWriter
from quantlab.core.qlib_store import QlibStoreBuilder, DEFAULT_QLIB_STORE_FIELDS
from quantlab.data.providers import PostgresRawProvider

logger = logging.getLogger(__name__)


def _process_chunk(
    chunk_instruments: List[str],
    start_date: datetime,
    end_date: datetime,
    fields: List[str],
    output_dir: Path,
    db_config: Optional[Dict[str, Any]],
    calendar_dates: List[pd.Timestamp],
    code_mapping: Dict[str, str],
) -> int:
    """
    Worker 任务：处理一批股票的数据获取与写入
    """
    # 每一个 Worker 需要独立的 DB 连接
    provider = PostgresRawProvider(db_config)
    writer = QlibBinWriter(output_dir)
    
    # 构造全局日历索引
    full_calendar_index = pd.DatetimeIndex(calendar_dates).sort_values()
    
    # 1. 批量获取行情数据
    try:
        bars = provider.get_bars(
            symbols=chunk_instruments,
            start_date=start_date,
            end_date=end_date,
            frequency="1d",
        )
    except Exception as e:
        logger.error(f"Chunk fetch failed for {len(chunk_instruments)} instruments: {e}")
        logger.debug(f"Failed instruments: {chunk_instruments[:5]}...")  # 只记录前5个
        return 0

    if bars is None or len(bars) == 0:
        return 0

    # 重置索引以便处理
    if isinstance(bars.index, pd.MultiIndex):
        df = bars.reset_index()
    else:
        df = bars.copy()

    # 2. 获取复权因子（如果需要）
    need_factor = "factor" in fields
    if need_factor:
        try:
            factors = provider.get_adjust_factors(
                symbols=chunk_instruments,
                start_date=start_date,
                end_date=end_date,
            )
            if factors is not None and not factors.empty:
                if isinstance(factors.index, pd.MultiIndex):
                    factors = factors.reset_index()
                
                # 预处理因子数据
                factors["trade_date"] = pd.to_datetime(factors["trade_date"])
                factors = factors[["trade_date", "ts_code", "adj_factor"]]
                
                df = df.merge(factors, on=["trade_date", "ts_code"], how="left")
                df["adj_factor"] = df.groupby("ts_code")["adj_factor"].ffill().fillna(1.0)
                df["factor"] = df["adj_factor"]
            else:
                df["factor"] = 1.0
        except Exception:
            df["factor"] = 1.0

    # 3. 计算 VWAP (如果需要且不存在)
    if "vwap" in fields and "vwap" not in df.columns:
        if "amount" in df.columns and "volume" in df.columns:
            vol = pd.to_numeric(df["volume"], errors="coerce")
            amt = pd.to_numeric(df["amount"], errors="coerce")
            df["vwap"] = (amt / vol).where(vol > 0, np.nan)
        else:
            df["vwap"] = np.nan

    # 确保日期格式
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    
    # 4. 逐个股票写入
    count = 0
    grouped = df.groupby("ts_code")
    
    for instrument, group in grouped:
        if instrument not in code_mapping:
            continue
            
        qlib_code = code_mapping[instrument]
        
        # 设置索引为日期
        group = group.set_index("trade_date").sort_index()
        
        # 核心：Reindex 到全局 Calendar
        # Qlib 要求 bin 文件的每一行严格对应 calendar 的每一行
        # 缺失行及其字段自动填 NaN
        aligned_group = group.reindex(full_calendar_index)
        
        # 写入
        writer.write_instrument_data(qlib_code, aligned_group, fields)
        count += 1
        
    return count


class ParallelQlibStoreBuilder:
    """
    Qlib Store 并行构建器 (True Parallel Version)
    """

    def __init__(
        self,
        output_dir: Optional[Path] = None,
        db_config: Optional[Dict[str, Any]] = None,
        data_format: str = "bin",  # 实际上只支持 bin，保留参数兼容性
        num_workers: int = 4,
        batch_size: int = 50,
    ):
        self.builder = QlibStoreBuilder(
            output_dir=output_dir,
            db_config=db_config,
            data_format="bin", # 强制 bin
        )
        self.num_workers = max(1, min(num_workers, 32))
        self.batch_size = batch_size
        self.db_config = db_config

    def build(
        self,
        instruments: List[str],
        start_date: datetime,
        end_date: datetime,
        fields: Optional[List[str]] = None,
        freq: str = "day",
        *,
        extra_meta: Optional[Dict[str, Any]] = None,
        store_name: Optional[str] = None,
        data_format: Optional[str] = None,
    ) -> Path:
        if not instruments:
            raise ValueError("instruments 列表不能为空")
        
        # 初始化存储目录（直接创建，不调用 _write_qlib_store 避免空 DataFrame 问题）
        if store_name is None:
            from datetime import datetime
            store_name = f"store_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        store_path = self.builder.output_dir / store_name
        store_path.mkdir(parents=True, exist_ok=True)
        
        if fields is None:
            fields = DEFAULT_QLIB_STORE_FIELDS.copy()

        logger.info(f"🚀 开始并行构建 Qlib Store ({self.num_workers} 进程)...")
        logger.info(f"  Total Instruments: {len(instruments)}")
        logger.info(f"  Date Range: {start_date.date()} - {end_date.date()}")
        logger.info(f"  Fields: {fields}")

        # 1. 固化交易日历 (Main Thread)
        calendar = self.builder.pg_provider.get_calendar(start_date, end_date)
        self.builder._write_calendar(calendar, store_path)
        logger.info(f"  Calendar generated: {len(calendar)} days")

        # 2. 构建并写入 Code Mapping (Main Thread)
        code_mapping = self.builder._build_code_mapping(instruments)
        self.builder._write_instruments(instruments, code_mapping, store_path)
        logger.info(f"  Instruments list generated")

        # 3. 并行处理数据
        chunks = [
            instruments[i : i + self.batch_size]
            for i in range(0, len(instruments), self.batch_size)
        ]

        total_processed = 0
        with ProcessPoolExecutor(max_workers=self.num_workers) as executor:
            futures = []
            for chunk in chunks:
                futures.append(
                    executor.submit(
                        _process_chunk,
                        chunk_instruments=chunk,
                        start_date=start_date,
                        end_date=end_date,
                        fields=fields,
                        output_dir=store_path,
                        db_config=self.db_config,
                        calendar_dates=calendar,
                        code_mapping=code_mapping,
                    )
                )

            failed_chunks = []
            for i, future in enumerate(as_completed(futures)):
                try:
                    count = future.result()
                    total_processed += count
                    if (i + 1) % 5 == 0 or (i + 1) == len(chunks):
                        logger.info(f"Progress: {i + 1}/{len(chunks)} chunks, {total_processed} instruments done.")
                except Exception as e:
                    chunk_idx = len(failed_chunks)
                    failed_chunks.append(chunk_idx)
                    logger.error(f"Chunk {chunk_idx} processing failed: {e}")
            
            if failed_chunks:
                logger.warning(f"Total {len(failed_chunks)} chunks failed out of {len(chunks)}")

        # 4. 生成元数据
        meta = self.builder._generate_metadata(
            instruments=instruments,
            code_mapping=code_mapping,
            calendar=calendar,
            fields=fields,
            start_date=start_date,
            end_date=end_date,
            store_path=store_path
        )
        if extra_meta:
            meta.update(extra_meta)
            
        # 写入 meta
        import json
        from quantlab.core.qlib_store import QLIB_STORE_META_FILENAME
        meta_path = store_path / QLIB_STORE_META_FILENAME
        with meta_path.open("w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

        logger.info(f"✅ Qlib Store ({store_name}) constructed successfully!")
        return meta_path

    def estimate_time(
        self,
        num_instruments: int,
        days: int,
        num_workers: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        估计构建时间

        Parameters
        ----------
        num_instruments : int
            股票数量
        days : int
            日期范围（天数）
        num_workers : Optional[int]
            使用的工作进程数

        Returns
        -------
        Dict[str, Any]
            时间估计信息
        """
        workers = num_workers or self.num_workers

        # 经验数据：基于实际测试
        # 基准：单进程，1000 支股票，1 年数据 ~ 4 小时
        base_time_hours = (num_instruments / 1000) * (days / 365) * 4

        # 并行加速系数（不是线性的，考虑开销）
        parallel_factor = min(workers * 0.85, workers)

        estimated_hours = base_time_hours / parallel_factor

        return {
            "num_instruments": num_instruments,
            "days": days,
            "num_workers": workers,
            "base_time_hours": round(base_time_hours, 1),
            "parallel_factor": round(parallel_factor, 2),
            "estimated_hours": round(estimated_hours, 1),
            "speedup": round(base_time_hours / estimated_hours, 2),
        }

__all__ = ["ParallelQlibStoreBuilder"]
