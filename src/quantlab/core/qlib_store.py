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

from quantlab.core.paths import PathManager
from quantlab.data.providers import PostgresRawProvider

logger = logging.getLogger(__name__)

QLIB_STORE_META_FILENAME = "qlib_store_meta.json"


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
    ):
        if output_dir is None:
            output_dir = PathManager.QLIB_STORE

        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.pg_provider = PostgresRawProvider(db_config)
        logger.info(f"QlibStoreBuilder 初始化成功，输出目录: {self.output_dir}")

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
    ) -> Path:
        if not instruments:
            raise ValueError("instruments 列表不能为空")
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        if freq != "day":
            raise ValueError(f"暂仅支持日度频率，不支持 {freq}")
        if fields is None:
            fields = ["open", "high", "low", "close", "volume", "amount"]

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

        for date, group in qlib_data.groupby(level="date"):
            date_str = date.strftime("%Y%m%d")
            date_dir = features_dir / date_str
            date_dir.mkdir(parents=True, exist_ok=True)

            for instrument in group.index.get_level_values("instrument").unique():
                inst_data = group.loc[(group.index.get_level_values("instrument") == instrument)]
                inst_data = inst_data.droplevel("instrument")
                file_path = date_dir / f"{instrument}.csv"
                inst_data.to_csv(file_path)

        logger.info(f"qlib store 数据写入完成: {store_path}")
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
    "QLIB_STORE_META_FILENAME",
    "QlibStoreMeta",
    "QlibStoreBuilder",
    "latest_qlib_store_meta",
    "resolve_qlib_store_dir",
    "build_qlib_store",
    "update_qlib_store",
]

