"""
qlib 冻结模式 - 数据物化与 Store 构建

从 alphadb 物化生成 qlib LocalProvider 数据集，适合大批跑和严格复现。

关键物化内容：
1. 代码映射：alphadb 代码（如 000001.SZ）→ qlib 代码（如 SZ000001）
2. 交易日历：固化交易日历口径
3. Universe：固化 instruments 列表和有效期
4. OHLCV 数据：固化行情数据

需求: R2-AC2, R2-AC3, 2.3
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

import pandas as pd
import numpy as np

from quantlab.data.providers import PostgresRawProvider
from quantlab.core.paths import PathManager

logger = logging.getLogger(__name__)


class QlibStoreBuilder:
    """
    qlib 冻结模式：从 alphadb 物化生成 qlib LocalProvider 数据集
    
    设计说明：
    - 冻结模式：从 alphadb 物化生成 qlib LocalProvider 数据集
    - 高性能：预先物化数据，回测时无需数据库查询
    - 可复现：固化交易日历、instruments、代码映射等，确保结果可复现
    - 版本追踪：生成 qlib_store_meta.json 记录物化信息
    
    与快速模式对比：
    - 快速模式：实时、灵活、性能低
    - 冻结模式：高性能、可复现、需要预先物化
    
    需求: R2-AC2, R2-AC3, 2.3
    
    示例:
        >>> builder = QlibStoreBuilder()
        >>> meta_path = builder.build(
        ...     instruments=['000001.SZ', '600000.SH'],
        ...     start_date=datetime(2020, 1, 1),
        ...     end_date=datetime(2020, 12, 31),
        ...     fields=['open', 'high', 'low', 'close', 'volume', 'amount']
        ... )
        >>> print(f"qlib store created at {meta_path}")
    """
    
    def __init__(
        self,
        output_dir: Optional[Path] = None,
        db_config: Optional[Dict[str, Any]] = None
    ):
        """
        初始化 QlibStoreBuilder
        
        参数:
            output_dir: 输出目录，默认为 data/derived/qlib_store/
            db_config: 数据库配置字典，如果为 None 则使用默认配置
        """
        if output_dir is None:
            output_dir = PathManager.QLIB_STORE

        self.output_dir = Path(output_dir)
        self.pg_provider = PostgresRawProvider(db_config)
        
        logger.info(f"QlibStoreBuilder 初始化成功，输出目录: {self.output_dir}")
    
    def build(
        self,
        instruments: List[str],
        start_date: datetime,
        end_date: datetime,
        fields: Optional[List[str]] = None,
        freq: str = "day"
    ) -> Path:
        """
        构建 qlib store
        
        从 alphadb 提取数据，进行代码映射、日历固化、instruments 固化，
        最后生成 qlib LocalProvider 格式的数据集。
        
        参数:
            instruments: 证券代码列表（alphadb 格式，如 ['000001.SZ', '600000.SH']）
            start_date: 开始日期
            end_date: 结束日期
            fields: 特征字段列表，默认为 ['open', 'high', 'low', 'close', 'volume', 'amount']
            freq: 频率，目前仅支持 'day'（日度）
            
        返回:
            qlib_store_meta.json 路径
            
        异常:
            ValueError: 如果参数无效
            DatabaseQueryError: 如果数据库查询失败
        """
        if not instruments:
            raise ValueError("instruments 列表不能为空")
        
        if start_date >= end_date:
            raise ValueError("start_date 必须小于 end_date")
        
        if freq != "day":
            raise ValueError(f"暂仅支持日度频率，不支持 {freq}")
        
        if fields is None:
            fields = ['open', 'high', 'low', 'close', 'volume', 'amount']
        
        logger.info(
            f"开始构建 qlib store: "
            f"instruments={len(instruments)}, "
            f"date_range=[{start_date.date()}, {end_date.date()}], "
            f"fields={fields}"
        )
        
        try:
            # 1. 从 alphadb 提取数据
            logger.info("步骤 1: 从 alphadb 提取数据...")
            bars = self.pg_provider.get_bars(instruments, start_date, end_date, frequency="1d")
            
            if bars.empty:
                raise ValueError(
                    f"未获取到行情数据: instruments={instruments}, "
                    f"date_range=[{start_date.date()}, {end_date.date()}]"
                )
            
            logger.info(f"  成功获取 {len(bars)} 行行情数据")
            
            # 2. 构建代码映射
            logger.info("步骤 2: 构建代码映射...")
            code_mapping = self._build_code_mapping(instruments)
            logger.info(f"  代码映射完成: {len(code_mapping)} 个代码")
            
            # 3. 固化交易日历
            logger.info("步骤 3: 固化交易日历...")
            calendar = self.pg_provider.get_calendar(start_date, end_date)
            logger.info(f"  交易日历固化完成: {len(calendar)} 个交易日")
            
            # 4. 转换为 qlib LocalProvider 格式
            logger.info("步骤 4: 转换为 qlib 格式...")
            qlib_data = self._convert_to_qlib_format(bars, fields, code_mapping)
            logger.info(f"  格式转换完成")
            
            # 5. 写入 qlib store 目录
            logger.info("步骤 5: 写入 qlib store 目录...")
            store_path = self._write_qlib_store(qlib_data, start_date, end_date)
            self._write_calendar(calendar, store_path)
            self._write_instruments(instruments, code_mapping, store_path)
            logger.info(f"  数据写入完成: {store_path}")
            
            # 6. 生成元数据
            logger.info("步骤 6: 生成元数据...")
            meta = self._generate_metadata(
                instruments=instruments,
                code_mapping=code_mapping,
                calendar=calendar,
                fields=fields,
                start_date=start_date,
                end_date=end_date,
                store_path=store_path
            )
            
            meta_path = store_path / "qlib_store_meta.json"
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)
            
            logger.info(f"  元数据生成完成: {meta_path}")
            logger.info(f"qlib store 构建成功！")
            
            return meta_path
            
        except Exception as e:
            logger.error(f"构建 qlib store 失败: {e}")
            raise
    
    def _build_code_mapping(self, instruments: List[str]) -> Dict[str, str]:
        """
        构建代码映射：alphadb 格式 → qlib 格式
        
        映射规则：
        - alphadb 格式：000001.SZ（代码.交易所）
        - qlib 格式：SZ000001（交易所代码）
        
        参数:
            instruments: alphadb 格式的证券代码列表
            
        返回:
            代码映射字典 {alphadb_code: qlib_code}
            
        说明:
            - 支持的交易所：SZ（深交所）、SH（上交所）、BJ（北交所）
            - 国际指数：直接使用原代码（如 SPX）
        """
        code_mapping = {}
        
        for code in instruments:
            if '.' in code:
                # 国内代码：000001.SZ → SZ000001
                symbol, exchange = code.split('.')
                qlib_code = f"{exchange}{symbol}"
            else:
                # 国际指数：直接使用原代码
                qlib_code = code
            
            code_mapping[code] = qlib_code
        
        return code_mapping
    
    def _convert_to_qlib_format(
        self,
        bars: pd.DataFrame,
        fields: List[str],
        code_mapping: Dict[str, str]
    ) -> pd.DataFrame:
        """
        转换数据格式为 qlib LocalProvider 格式
        
        qlib LocalProvider 期望的格式：
        - 索引：MultiIndex (date, instrument)，其中 instrument 为 qlib 格式代码
        - 列：open, high, low, close, volume, amount 等
        - 数据类型：float64（价格）、int64（成交量）
        
        参数:
            bars: 从 alphadb 获取的行情数据（MultiIndex: (trade_date, ts_code)）
            fields: 需要的字段列表
            code_mapping: 代码映射字典
            
        返回:
            qlib 格式的 DataFrame
        """
        # 重置索引，便于处理
        df = bars.reset_index()
        
        # 重命名列
        df = df.rename(columns={
            'trade_date': 'date',
            'ts_code': 'instrument'
        })
        
        # 应用代码映射
        df['instrument'] = df['instrument'].map(code_mapping)
        
        # 选择需要的字段
        available_fields = [f for f in fields if f in df.columns]
        if not available_fields:
            raise ValueError(f"请求的字段在数据中不存在: {fields}")
        
        # 保留 date, instrument 和需要的字段
        df = df[['date', 'instrument'] + available_fields]
        
        # 确保数据类型正确
        df['date'] = pd.to_datetime(df['date'])
        for field in available_fields:
            if field in ['volume']:
                df[field] = pd.to_numeric(df[field], errors='coerce').fillna(0).astype('int64')
            else:
                df[field] = pd.to_numeric(df[field], errors='coerce')
        
        # 设置 MultiIndex
        df = df.set_index(['date', 'instrument'])
        
        # 按日期和 instrument 排序
        df = df.sort_index()
        
        return df
    
    def _write_qlib_store(
        self,
        qlib_data: pd.DataFrame,
        start_date: datetime,
        end_date: datetime
    ) -> Path:
        """
        写入 qlib store 目录
        
        qlib LocalProvider 期望的目录结构：
        ```
        qlib_store/
        ├── features/
        │   ├── <date>/
        │   │   └── <instrument>.pkl  (或 .csv)
        │   └── ...
        ├── calendar.txt
        ├── instruments.txt
        └── qlib_store_meta.json
        ```
        
        参数:
            qlib_data: qlib 格式的数据
            start_date: 开始日期
            end_date: 结束日期
            
        返回:
            qlib store 目录路径
        """
        # 创建 store 目录
        store_path = self.output_dir / f"store_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        store_path.mkdir(parents=True, exist_ok=True)
        
        features_dir = store_path / "features"
        features_dir.mkdir(parents=True, exist_ok=True)
        
        # 按日期组织数据
        for date, group in qlib_data.groupby(level='date'):
            date_str = date.strftime('%Y%m%d')
            date_dir = features_dir / date_str
            date_dir.mkdir(parents=True, exist_ok=True)
            
            # 为每个 instrument 写入数据
            for instrument in group.index.get_level_values('instrument').unique():
                inst_data = group.loc[(group.index.get_level_values('instrument') == instrument)]
                
                # 去掉 instrument 索引，只保留数据
                inst_data = inst_data.droplevel('instrument')
                
                # 写入 CSV 文件（qlib 支持 CSV 格式）
                file_path = date_dir / f"{instrument}.csv"
                inst_data.to_csv(file_path)
        
        logger.info(f"qlib store 数据写入完成: {store_path}")
        
        return store_path
    
    def _write_calendar(self, calendar: List[datetime], store_path: Path) -> None:
        """
        固化交易日历
        
        qlib LocalProvider 期望的格式：
        - 文件：calendar.txt
        - 内容：每行一个日期（YYYYMMDD 格式）
        
        参数:
            calendar: 交易日期列表
            store_path: qlib store 目录路径
        """
        calendar_path = store_path / "calendar.txt"
        
        with open(calendar_path, "w", encoding="utf-8") as f:
            for date in calendar:
                if isinstance(date, pd.Timestamp):
                    date = date.to_pydatetime()
                f.write(date.strftime("%Y%m%d") + "\n")
        
        logger.info(f"交易日历写入完成: {calendar_path} ({len(calendar)} 个交易日)")
    
    def _write_instruments(
        self,
        instruments: List[str],
        code_mapping: Dict[str, str],
        store_path: Path
    ) -> None:
        """
        固化 Universe（instruments 列表）
        
        qlib LocalProvider 期望的格式：
        - 文件：instruments.txt
        - 内容：每行一个 qlib 格式的证券代码
        
        参数:
            instruments: alphadb 格式的证券代码列表
            code_mapping: 代码映射字典
            store_path: qlib store 目录路径
        """
        instruments_path = store_path / "instruments.txt"
        
        # 获取 qlib 格式的代码
        qlib_codes = [code_mapping[code] for code in instruments]
        
        with open(instruments_path, "w", encoding="utf-8") as f:
            for code in sorted(qlib_codes):
                f.write(code + "\n")
        
        logger.info(f"Instruments 写入完成: {instruments_path} ({len(qlib_codes)} 个证券)")
    
    def _generate_metadata(
        self,
        instruments: List[str],
        code_mapping: Dict[str, str],
        calendar: List[datetime],
        fields: List[str],
        start_date: datetime,
        end_date: datetime,
        store_path: Path
    ) -> Dict[str, Any]:
        """
        生成元数据
        
        包含 alphadb 快照、代码映射、日历、instruments 等信息，
        用于版本追踪和复现。
        
        参数:
            instruments: alphadb 格式的证券代码列表
            code_mapping: 代码映射字典
            calendar: 交易日期列表
            fields: 特征字段列表
            start_date: 开始日期
            end_date: 结束日期
            store_path: qlib store 目录路径
            
        返回:
            元数据字典
        """
        meta = {
            "created_at": datetime.now().isoformat(),
            "store_path": str(store_path),
            "alphadb_snapshot": {
                "instruments": instruments,
                "date_range": {
                    "start": start_date.strftime("%Y-%m-%d"),
                    "end": end_date.strftime("%Y-%m-%d")
                },
                "fields": fields
            },
            "code_mapping": code_mapping,
            "calendar": {
                "count": len(calendar),
                "start": calendar[0].strftime("%Y-%m-%d") if calendar else None,
                "end": calendar[-1].strftime("%Y-%m-%d") if calendar else None
            },
            "instruments": {
                "count": len(instruments),
                "list": sorted([code_mapping[code] for code in instruments])
            }
        }
        
        return meta
