"""
qlib_store（冻结模式）- Stable Core 接口

本模块将 qlib_store 的“生成 / 发现 / 更新”能力纳入 stable_core，提供稳定 API：
- build_qlib_store：生成一个新的 qlib_store 版本（时间戳目录）
- update_qlib_store：基于既有 meta 生成新版本（推荐“生成新版本”而不是原地增量）
- resolve_qlib_store_dir：将“base 目录 / store 目录 / meta 文件”解析为可供 qlib 使用的 store 目录
- latest_qlib_store_meta：查找最新的 qlib_store_meta.json

说明：
- 具体的 qlib LocalProvider 目录结构与写入规则仍由 QlibStoreBuilder 实现；
- 本模块不依赖 qlib 本身，仅负责 store 的物化与元数据管理。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd

from data_infra.connection import get_connection_manager
from quantlab.core.paths import PathManager
from quantlab.core.qlib_bin_writer import QlibBinWriter
from quantlab.data.providers import PostgresRawProvider

logger = logging.getLogger(__name__)

QLIB_STORE_META_FILENAME = "qlib_store_meta.json"

DEFAULT_A_SHARE_MARKETS = ["主板", "中小板", "创业板", "科创板", "北交所"]

# Alpha158 在 qlib 的常见数据依赖（冻结 store 侧字段口径）
# - vwap：若无直接字段，可由 amount/volume 计算
# - factor：复权因子（来自 tushare.stock_adjfactor / tushare.fund_adjfactor）
ALPHA158_REQUIRED_FIELDS = ["open", "high", "low", "close", "volume", "vwap", "factor"]
ALPHA158_VWAP_FALLBACK_FIELDS = ["amount"]
DEFAULT_QLIB_STORE_FIELDS = ["open", "high", "low", "close", "volume", "amount", "vwap", "factor"]


@dataclass(frozen=True)
class QlibStoreMeta:
    """qlib_store 元数据（对 qlib_store_meta.json 的轻量封装）。"""

    meta_path: Path
    created_at: Optional[datetime]
    store_path: Path
    alphadb_instruments: List[str]
    date_range: Tuple[str, str]
    fields: List[str]

    @staticmethod
    def load(meta_path: Union[str, Path]) -> "QlibStoreMeta":
        meta_path = Path(meta_path)
        with meta_path.open("r", encoding="utf-8") as f:
            raw = json.load(f)

        created_at = raw.get("created_at")
        created_dt = datetime.fromisoformat(created_at) if created_at else None

        snapshot = raw.get("alphadb_snapshot", {})
        instruments = list(snapshot.get("instruments", []))
        date_range = snapshot.get("date_range", {})
        fields = list(snapshot.get("fields", []))

        store_path = Path(raw.get("store_path", str(meta_path.parent)))

        return QlibStoreMeta(
            meta_path=meta_path,
            created_at=created_dt,
            store_path=store_path,
            alphadb_instruments=instruments,
            date_range=(date_range.get("start", ""), date_range.get("end", "")),
            fields=fields,
        )


def _is_store_dir(path: Path) -> bool:
    """判断 path 是否为 qlib LocalProvider 的 store 根目录。"""
    return (
        path.is_dir()
        and (path / "calendar.txt").exists()
        and (path / "instruments.txt").exists()
        and (path / QLIB_STORE_META_FILENAME).exists()
    )


def latest_qlib_store_meta(base_dir: Union[str, Path] = PathManager.QLIB_STORE) -> Optional[Path]:
    """在 base_dir（默认 data/derived/qlib_store）下查找最新的 qlib_store_meta.json。"""
    base_dir = Path(base_dir)
    if not base_dir.exists():
        return None
    metas = list(base_dir.glob(f"**/{QLIB_STORE_META_FILENAME}"))
    if not metas:
        return None
    return max(metas, key=lambda p: p.stat().st_mtime)


def resolve_qlib_store_dir(path: Union[str, Path]) -> Path:
    """
    将“base 目录 / store 目录 / meta 文件路径”解析为可供 qlib 使用的 store 目录。

    - 如果传入 meta 文件：返回 meta 的父目录
    - 如果传入 store 目录（含 calendar/instruments/meta）：原样返回
    - 如果传入 base 目录（含多个 store_*/meta）：返回最新的 store 目录
    """
    p = Path(path)

    if p.is_file() and p.name == QLIB_STORE_META_FILENAME:
        return p.parent

    if _is_store_dir(p):
        return p

    # 当 p 是 base 目录时：从中挑最新 meta
    meta = latest_qlib_store_meta(p)
    if meta is not None:
        return meta.parent

    raise FileNotFoundError(f"无法解析 qlib_store 目录：{p}")


def list_all_a_share_instruments(
    markets: Optional[List[str]] = None,
    db_config: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """
    从 alphadb 提取全部 A 股代码（默认含主板、中小板、创业板、科创板、北交所）。
    """
    if markets is None:
        markets = DEFAULT_A_SHARE_MARKETS

    markets = [m.strip() for m in markets if m and m.strip()]
    if not markets:
        raise ValueError("markets 列表不能为空")

    placeholders = ", ".join(["%s"] * len(markets))
    query = f"""
        SELECT ts_code
        FROM tushare.stock_basic
        WHERE market IN ({placeholders})
          AND list_status = 'L'
        ORDER BY ts_code
    """

    manager = get_connection_manager(config=db_config)
    try:
        df = manager.query_to_dataframe(query, tuple(markets))
    except Exception as exc:
        logger.error(f"从 alphadb 获取 A 股列表失败：{exc}")
        raise

    if "ts_code" not in df.columns:
        logger.warning("查询结果中缺少 ts_code 列，返回空列表")
        return []

    codes = df["ts_code"].dropna().astype(str).str.strip().tolist()
    unique_codes = sorted(dict.fromkeys(codes))
    logger.info(f"获取到 {len(unique_codes)} 支 A 股（{markets}）")
    return unique_codes


def build_qlib_store(
    instruments: List[str],
    start_date: datetime,
    end_date: datetime,
    fields: Optional[List[str]] = None,
    freq: str = "day",
    output_dir: Optional[Union[str, Path]] = None,
    db_config: Optional[Dict[str, Any]] = None,
    extra_meta: Optional[Dict[str, Any]] = None,
) -> Path:
    """stable_core 入口：构建一个新的 qlib_store 版本，返回 meta 文件路径。"""
    builder = QlibStoreBuilder(output_dir=Path(output_dir) if output_dir else None, db_config=db_config)
    return builder.build(
        instruments=instruments,
        start_date=start_date,
        end_date=end_date,
        fields=fields,
        freq=freq,
        extra_meta=extra_meta,
    )


def update_qlib_store(
    parent_meta_path: Union[str, Path],
    end_date: datetime,
    start_date: Optional[datetime] = None,
    instruments: Optional[List[str]] = None,
    fields: Optional[List[str]] = None,
    freq: str = "day",
    output_dir: Optional[Union[str, Path]] = None,
    db_config: Optional[Dict[str, Any]] = None,
    update_reason: str = "update",
) -> Path:
    """
    stable_core 入口：基于既有 meta 生成一个“新版本” qlib_store（推荐模式）。

    - 默认复用 parent meta 中的 instruments / fields / start_date
    - 通过 extra_meta 记录 parent_meta_path 与 update_reason
    """
    parent_meta_path = Path(parent_meta_path)
    parent_meta = QlibStoreMeta.load(parent_meta_path)

    if start_date is None:
        start_str = parent_meta.date_range[0]
        start_date = datetime.strptime(start_str, "%Y-%m-%d") if start_str else None
    if start_date is None:
        raise ValueError("无法从 parent_meta 推断 start_date，请显式传入 start_date")

    instruments = instruments or parent_meta.alphadb_instruments
    fields = fields or parent_meta.fields

    extra: Dict[str, Any] = {
        "parent_meta_path": str(parent_meta_path),
        "update_reason": update_reason,
    }
    return build_qlib_store(
        instruments=instruments,
        start_date=start_date,
        end_date=end_date,
        fields=fields,
        freq=freq,
        output_dir=output_dir,
        db_config=db_config,
        extra_meta=extra,
    )


class QlibStoreBuilder:
    """
    qlib 冻结模式：从 alphadb 物化生成 qlib LocalProvider 数据集。

    这是稳定内核对外提供的构建器实现；旧导入路径
    `quantlab.engines.backtest.qlib_adapter.store_builder.QlibStoreBuilder`
    会通过 shim 继续可用。
    """

    def __init__(
        self,
        output_dir: Optional[Path] = None,
        db_config: Optional[Dict[str, Any]] = None,
        data_format: str = "bin",
    ):
        if output_dir is None:
            output_dir = PathManager.QLIB_STORE

        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        if data_format not in ("bin", "csv"):
            raise ValueError(f"data_format 必须是 'bin' 或 'csv'，收到: {data_format}")
        self.data_format = data_format

        self.pg_provider = PostgresRawProvider(db_config)
        logger.info(
            f"QlibStoreBuilder 初始化成功，输出目录: {self.output_dir}，格式: {data_format}"
        )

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
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        if freq != "day":
            raise ValueError(f"暂仅支持日度频率，不支持 {freq}")
        if fields is None:
            fields = DEFAULT_QLIB_STORE_FIELDS.copy()
        
        # 如果指定了格式，覆盖初始化时的设置
        if data_format is not None:
            if data_format not in ("bin", "csv"):
                raise ValueError(f"data_format 必须是 'bin' 或 'csv'，收到: {data_format}")
            self.data_format = data_format

        # 规范化字段列表（去重、保持顺序）
        fields = [str(f).strip() for f in fields if f is not None and str(f).strip()]
        fields = list(dict.fromkeys(fields))
        if not fields:
            raise ValueError("fields 不能为空")

        logger.info(
            f"开始构建 qlib store: instruments={len(instruments)}, "
            f"date_range=[{start_date.date()}, {end_date.date()}], fields={fields}"
        )

        # 1) 从 alphadb 提取数据
        # PostgresRawProvider 是研究侧接口：get_bars/get_calendar
        bars = self.pg_provider.get_bars(
            symbols=instruments,
            start_date=start_date,
            end_date=end_date,
            frequency="1d",
        )
        if bars is None or len(bars) == 0:
            raise ValueError("从 alphadb 提取的数据为空，请检查 instruments / date_range / 数据源")
        logger.info(f"  成功提取 {len(bars)} 行行情数据")

        # 为 Alpha158 补齐派生字段（vwap / factor）
        # 注意：此步骤在“转换为 qlib 格式”之前做，便于按 (trade_date, ts_code) 对齐。
        need_factor = "factor" in fields
        need_vwap = "vwap" in fields

        if need_factor or need_vwap:
            if isinstance(bars.index, pd.MultiIndex):
                bars_df = bars.reset_index()
            else:
                bars_df = bars.copy()

            # 兼容：bars 可能以 MultiIndex 或列形式返回
            if "trade_date" not in bars_df.columns or "ts_code" not in bars_df.columns:
                raise ValueError("bars 数据缺少 trade_date/ts_code 字段，无法对齐复权因子或计算 vwap")

            bars_df["trade_date"] = pd.to_datetime(bars_df["trade_date"])

            if need_factor:
                factors = self.pg_provider.get_adjust_factors(
                    symbols=instruments,
                    start_date=start_date,
                    end_date=end_date,
                )
                if isinstance(factors.index, pd.MultiIndex):
                    factors_df = factors.reset_index()
                else:
                    factors_df = factors.copy()

                if factors_df is None or len(factors_df) == 0:
                    logger.warning("未获取到复权因子，将使用 factor=1.0（这会降低复权准确性）")
                    bars_df["factor"] = 1.0
                else:
                    if "trade_date" not in factors_df.columns or "ts_code" not in factors_df.columns:
                        raise ValueError("adjust_factors 数据缺少 trade_date/ts_code，无法合并到 bars")
                    if "adj_factor" not in factors_df.columns:
                        raise ValueError("adjust_factors 数据缺少 adj_factor 列，无法生成 factor 字段")

                    factors_df["trade_date"] = pd.to_datetime(factors_df["trade_date"])
                    factors_df["adj_factor"] = pd.to_numeric(factors_df["adj_factor"], errors="coerce")
                    factors_df = factors_df[["trade_date", "ts_code", "adj_factor"]]

                    bars_df = bars_df.merge(
                        factors_df,
                        on=["trade_date", "ts_code"],
                        how="left",
                        validate="many_to_one",
                    )
                    bars_df = bars_df.sort_values(["ts_code", "trade_date"])
                    bars_df["factor"] = pd.to_numeric(bars_df["adj_factor"], errors="coerce")

                    # 常见口径：adj_factor 大部分日期不变，缺失值可用前值填充
                    bars_df["factor"] = (
                        bars_df.groupby("ts_code")["factor"]
                        .ffill()
                        .fillna(1.0)
                    )
                    bars_df = bars_df.drop(columns=["adj_factor"])

            if need_vwap:
                if "vwap" not in bars_df.columns:
                    # 无直接 vwap：尝试用 amount/volume 推导
                    if "amount" not in bars_df.columns or "volume" not in bars_df.columns:
                        raise ValueError(
                            "缺少 vwap 且无法用 amount/volume 推导。"
                            "请确保 bars 至少包含 amount 与 volume（或数据源直接提供 vwap）。"
                        )
                    vol = pd.to_numeric(bars_df["volume"], errors="coerce")
                    amt = pd.to_numeric(bars_df["amount"], errors="coerce")
                    bars_df["vwap"] = (amt / vol).where(vol > 0)
                else:
                    bars_df["vwap"] = pd.to_numeric(bars_df["vwap"], errors="coerce")

            bars = bars_df

        # 2) 构建代码映射
        code_mapping = self._build_code_mapping(instruments)
        logger.info(f"  代码映射构建完成: {len(code_mapping)} 个证券")

        # 3) 固化交易日历（使用 SSE 口径）
        calendar = self.pg_provider.get_calendar(
            start_date=start_date,
            end_date=end_date,
        )
        logger.info(f"  交易日历固化完成: {len(calendar)} 个交易日")

        # 4) 转换为 qlib 格式
        qlib_data = self._convert_to_qlib_format(bars, fields, code_mapping)
        logger.info("  格式转换完成")

        # 5) 写入 store 目录（版本化）
        store_path = self._write_qlib_store(qlib_data, store_name=store_name)
        self._write_calendar(calendar, store_path)
        self._write_instruments(instruments, code_mapping, store_path)
        logger.info(f"  数据写入完成: {store_path}")

        # 6) 生成元数据
        meta = self._generate_metadata(
            instruments=instruments,
            code_mapping=code_mapping,
            calendar=calendar,
            fields=fields,
            start_date=start_date,
            end_date=end_date,
            store_path=store_path,
        )
        if extra_meta:
            meta.update(extra_meta)

        meta_path = store_path / QLIB_STORE_META_FILENAME
        with meta_path.open("w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

        logger.info(f"  元数据生成完成: {meta_path}")
        logger.info("qlib store 构建成功！")
        return meta_path

    def _build_code_mapping(self, instruments: List[str]) -> Dict[str, str]:
        code_mapping: Dict[str, str] = {}
        for code in instruments:
            if "." in code:
                symbol, exchange = code.split(".")
                qlib_code = f"{exchange}{symbol}"
            else:
                qlib_code = code
            code_mapping[code] = qlib_code
        return code_mapping

    def _convert_to_qlib_format(
        self,
        bars: pd.DataFrame,
        fields: List[str],
        code_mapping: Dict[str, str],
    ) -> pd.DataFrame:
        # 兼容：bars 可能以 MultiIndex 或列形式返回
        if isinstance(bars.index, pd.MultiIndex):
            df = bars.reset_index()
        else:
            df = bars.copy()

        df = df.rename(columns={"trade_date": "date", "ts_code": "instrument"})
        if "date" not in df.columns or "instrument" not in df.columns:
            raise ValueError("bars 数据缺少 date/instrument（trade_date/ts_code）字段，无法转换")

        df["instrument"] = df["instrument"].map(code_mapping)

        available_fields = [f for f in fields if f in df.columns]
        if not available_fields:
            raise ValueError(f"请求的字段在数据中不存在: {fields}")

        df = df[["date", "instrument"] + available_fields]
        df["date"] = pd.to_datetime(df["date"])

        for field in available_fields:
            if field in ["volume"]:
                df[field] = pd.to_numeric(df[field], errors="coerce").fillna(0).astype("int64")
            else:
                df[field] = pd.to_numeric(df[field], errors="coerce")

        df = df.set_index(["date", "instrument"]).sort_index()
        return df

    def _write_qlib_store(self, qlib_data: pd.DataFrame, *, store_name: Optional[str] = None) -> Path:
        if store_name is None:
            store_name = f"store_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        store_path = self.output_dir / store_name
        store_path.mkdir(parents=True, exist_ok=True)

        features_dir = store_path / "features"
        features_dir.mkdir(parents=True, exist_ok=True)

        if self.data_format == "bin":
            # 使用 Qlib 标准列式二进制格式写入
            fields = [c for c in qlib_data.columns]
            writer = QlibBinWriter(store_path) # QlibBinWriter takes store root, appends features/
            
            # 获取全局日历索引 (从 qlib_data 的 date 级别获取，或者需要传入 calendar)
            # 在 sync builder 流程中，我们之前计算了 calendar，但没有传给 _write_qlib_store
            # 我们从 qlib_data 恢复所有涉及的日期范围
            all_dates = qlib_data.index.get_level_values("date").unique().sort_values()
            full_calendar_index = pd.DatetimeIndex(all_dates)
            
            # 按股票分组写入
            # qlib_data is index by (date, instrument)
            # Swap level to (instrument, date) for easier slicing
            df_swapped = qlib_data.swaplevel("date", "instrument").sort_index()
            
            instruments = df_swapped.index.get_level_values("instrument").unique()
            
            logger.info(f"开始写入 {len(instruments)} 个股票的数据 (Sync Mode)...")
            
            for instrument in instruments:
                # 提取单个股票数据
                try:
                    # xs 切片
                    inst_data = df_swapped.loc[instrument]
                    # inst_data index is now just date
                    
                    # 对齐到日历 (reindex)
                    # 必须确保 inst_data 的索引是日期类型
                    aligned_data = inst_data.reindex(full_calendar_index)
                    
                    writer.write_instrument_data(instrument, aligned_data, fields)
                except Exception as e:
                    logger.warning(f"写入股票 {instrument} 失败: {e}")
                    
            logger.info(f"qlib store 数据写入完成（.bin 格式 ⚡）: {store_path}")
        else:
            # CSV 格式（调试用）- 保持原样，或也改为按股票存储？
            # 为了调试方便，CSV 仍保留按日分片可能更好查看截面？
            # 但 Qlib CSV provider 通常也是 compact 模式 (features/inst.csv).
            # 既然用户主要关心 bin，这里暂维持原状或根据需要修改。
            # 为了简单起见，这里暂不改 CSV 逻辑，或者也改为 features/inst.csv
            
            # 修正：为了对应 bin 的物理结构，CSV 也改为 features/<inst>.csv 更合理
            for instrument, group in qlib_data.groupby(level="instrument"):
                inst_data = group.droplevel("instrument")
                file_path = features_dir / f"{instrument}.csv"
                inst_data.to_csv(file_path)
            
            logger.info(f"qlib store 数据写入完成（CSV 格式 🔧）: {store_path}")

        return store_path

    def _write_calendar(self, calendar: List[datetime], store_path: Path) -> None:
        calendar_path = store_path / "calendar.txt"
        with calendar_path.open("w", encoding="utf-8") as f:
            for date in calendar:
                if isinstance(date, pd.Timestamp):
                    date = date.to_pydatetime()
                f.write(date.strftime("%Y%m%d") + "\n")
        logger.info(f"交易日历写入完成: {calendar_path} ({len(calendar)} 个交易日)")

    def _write_instruments(
        self,
        instruments: List[str],
        code_mapping: Dict[str, str],
        store_path: Path,
    ) -> None:
        instruments_path = store_path / "instruments.txt"
        qlib_instruments = [code_mapping[i] for i in instruments if i in code_mapping]
        with instruments_path.open("w", encoding="utf-8") as f:
            for inst in qlib_instruments:
                f.write(inst + "\n")
        logger.info(f"Instruments 写入完成: {instruments_path} ({len(qlib_instruments)} 个证券)")

    def _generate_metadata(
        self,
        instruments: List[str],
        code_mapping: Dict[str, str],
        calendar: List[datetime],
        fields: List[str],
        start_date: datetime,
        end_date: datetime,
        store_path: Path,
    ) -> Dict[str, Any]:
        return {
            "created_at": datetime.now().isoformat(),
            "store_path": str(store_path),
            "alphadb_snapshot": {
                "instruments": instruments,
                "date_range": {
                    "start": start_date.strftime("%Y-%m-%d"),
                    "end": end_date.strftime("%Y-%m-%d"),
                },
                "fields": fields,
            },
            "code_mapping": code_mapping,
            "calendar": {
                "count": len(calendar),
                "start": start_date.strftime("%Y-%m-%d"),
                "end": end_date.strftime("%Y-%m-%d"),
            },
            "instruments": {
                "count": len(instruments),
                "list": [code_mapping[i] for i in instruments if i in code_mapping],
            },
        }


__all__ = [
    "ALPHA158_REQUIRED_FIELDS",
    "ALPHA158_VWAP_FALLBACK_FIELDS",
    "DEFAULT_QLIB_STORE_FIELDS",
    "QLIB_STORE_META_FILENAME",
    "QlibStoreMeta",
    "QlibStoreBuilder",
    "latest_qlib_store_meta",
    "resolve_qlib_store_dir",
    "list_all_a_share_instruments",
    "build_qlib_store",
    "update_qlib_store",
]

