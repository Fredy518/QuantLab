# 设计文档：QuantLab 研究工作区

## 概述

本设计文档描述 QuantLab 研究型 monorepo 的技术实现方案。

**重要说明**：
- 本文档中的代码为**接口草图/伪代码**，用于说明设计思路
- 具体实现时需根据实际 API（如 hikyuu、qlib）调整细节
- 不应被文档中的具体代码细节束缚，重点关注架构和接口设计

核心设计理念：

- **稳定内核小而精**：`src/quantlab` + `data_infra` 提供数据、回测、评估等原语能力
- **研究工作区大而自由**：`research/` 支持快速试错、论文复现、想法验证
- **策略范式不设限**：ML/DL/传统/事件驱动/因子研究都能自然共存
- **数据源职责清晰**：alphadb（研究侧权威）vs hikyuu store（回测侧只读）
- **回测设计**：轻量统一接口 + 多框架适配器 + 复现与评估共享

### 回测设计理念

QuantLab 的回测系统采用"轻量统一接口 + 多框架适配器"的设计：

1. **统一接口**：定义最小的 `BacktestEngine` 接口和 `BacktestResult` 数据结构
2. **多框架适配**：
   - **hikyuu**：默认引擎，适合传统策略和事件驱动回测
   - **qlib**：可选引擎，适合 AI/ML 策略和 prediction-based 回测
   - **自定义**：允许研究者完全绕过框架，直接编写回测逻辑
3. **复现与评估共享**：
   - 所有引擎返回统一的 `BacktestResult` 对象
   - 评估工具（`quantlab/eval/`）基于 `BacktestResult` 工作，与引擎解耦
   - 运行元数据（`run_meta.json`）记录引擎类型、数据源、配置，确保可复现

## 架构

### data_infra 定位与 data/ 关系

- **alphadb（本地 Postgres）是上游权威源**：由外部流程维护；QuantLab 只读访问，不回写。
- **data_infra 是数据产品生产者（Producer）**：只读读取 alphadb，将研究常用数据产品物化到根目录 `data/`，并生成元数据（如 `catalog`/`manifest`/`snapshot_id`）。
- **data/ 是研究侧数据产品库/快照库（Materialized Datasets）**：默认只允许 `data_infra` 写入，研究项目只读消费；多项目通过 `snapshot_id` 共享统一口径并可复现。
- **hikyuu store（E:/stock）是外部闭环维护的回测行情源**：QuantLab 只读访问，不纳入 `data_infra` 的写链路。

### 目标目录结构

```text
QuantLab/
├── src/
│   ├── data_infra/              # 数据产品生产者（只读 alphadb → 物化 data/）
│   │   ├── connection.py
│   │   ├── fetchers/
│   │   ├── cleaners/
│   │   └── pipeline.py
│   └── quantlab/                # 稳定内核
│       ├── core/                # 基础设施
│       │   ├── project_root.py  # 项目根目录定位
│       │   ├── paths.py         # 统一路径管理
│       │   ├── logging.py       # 日志工具
│       │   ├── config.py        # 配置加载
│       │   └── run_metadata.py  # 运行元数据管理
│       ├── data/                # Feature Store 访问层
│       │   ├── providers/       # 数据源适配器
│       │   │   ├── interface.py
│       │   │   ├── postgres.py  # alphadb 提供者
│       │   │   └── hikyuu.py    # hikyuu store 提供者
│       │   ├── loader.py        # 特征加载器
│       │   ├── builder.py       # X/y 组装器
│       │   └── transformer.py   # 特征转换器
│       ├── alphas/              # 可复用因子库
│       │   ├── momentum.py
│       │   ├── value.py
│       │   └── README.md
│       ├── engines/             # 可选引擎工具箱
│       │   ├── backtest/        # 回测引擎
│       │   │   ├── interface.py # 统一接口
│       │   │   ├── hikyuu_adapter.py  # hikyuu 适配器（默认）
│       │   │   └── qlib_adapter/      # qlib 适配器（AI 策略）
│       │   │       ├── postgres_provider.py  # 快速模式
│       │   │       └── store_builder.py      # 冻结模式
│       │   └── ml/              # ML 工具箱
│       ├── portfolio/           # 组合构建（稳定通用层）
│       ├── eval/                # 评估工具集
│       │   ├── factor.py        # 因子评估
│       │   ├── strategy.py      # 策略评估
│       │   └── robustness.py    # 稳健性检验
│       └── strategy_lab/        # 现有框架（可选工具箱）
├── data/                        # 研究侧数据产品库/快照库（默认仅 data_infra 写入）
│   ├── _meta/                   # catalog + current snapshot 指针等
│   ├── base/                    # 跨项目共享基础层（calendar/universe/benchmarks 等）
│   ├── feature_store/           # Feature Store（研究侧加工层）
│   │   ├── daily/
│   │   ├── weekly/
│   │   ├── monthly/
│   │   └── standardized/        # 可选：标准化结果/参数
│   ├── derived/                 # 派生二级存储（可由 alphadb 重建）
│   │   └── qlib_store/          # qlib 冻结模式数据集
│   └── snapshots/               # 不可变快照（推荐，多项目复现）
│       └── <snapshot_id>/
│           ├── manifest.json
│           ├── base/...
│           ├── feature_store/...
│           └── derived/...
├── research/                    # 研究工作区（一等公民）
│   ├── papers/                  # 论文复现
│   ├── ideas/                   # 想法验证
│   ├── playground/              # 快速实验
│   └── _template/               # 项目模板
├── outputs/                     # 运行产物
│   ├── research/                # 研究项目输出
│   ├── experiments/             # 共享实验结果
│   └── models/                  # 模型存储
├── configs/                     # 配置文件
├── docs/                        # 文档
└── archive/                     # 历史归档
```


### 数据流图

```mermaid
flowchart TB
    subgraph DataSources["数据源"]
        AlphaDB[(alphadb<br/>Postgres)]
        HikyuuStore[(hikyuu store<br/>E:/stock)]
    end
    
    subgraph DataInfra["data_infra"]
        Publisher[Materialize Pipeline<br/>read-only alphadb]
    end
    
    subgraph DataDirectory["data/ (Data Products + Snapshots)"]
        Meta[_meta/<br/>catalog/current]
        Base[base/<br/>calendar/universe]
        subgraph FeatureStore["feature_store/"]
            Daily[daily/]
            Weekly[weekly/]
            Monthly[monthly/]
        end
        subgraph Derived["derived/"]
            QlibStore[qlib_store/<br/>freeze mode]
        end
        Snapshots[snapshots/<snapshot_id>/...]
    end
    
    subgraph StableCore["稳定内核 (src/quantlab)"]
        DataLayer[data/<br/>FeatureLoader/Builder]
        Alphas[alphas/<br/>因子库]
        BacktestEngine[engines/backtest/<br/>hikyuu/qlib]
        Eval[eval/<br/>评估工具]
    end
    
    subgraph Research["研究工作区"]
        Papers[papers/]
        Ideas[ideas/]
        Playground[playground/]
    end
    
    subgraph Outputs["outputs/"]
        ResearchOut[research/<project>/<run_id>/]
    end
    
    AlphaDB -->|read| Publisher
    Publisher -->|materialize| Daily
    Publisher -->|materialize| Weekly
    Publisher -->|materialize| Monthly
    Publisher -->|materialize| Base
    Publisher -->|update| Meta
    Publisher -->|optional snapshot| Snapshots
    
    AlphaDB -->|冻结模式| QlibStore
    AlphaDB -.->|快速模式| BacktestEngine
    
    Daily --> DataLayer
    Weekly --> DataLayer
    Monthly --> DataLayer
    
    DataLayer --> Alphas
    DataLayer --> Research
    
    HikyuuStore -->|只读| BacktestEngine
    QlibStore --> BacktestEngine
    
    Alphas --> Research
    BacktestEngine --> Research
    Eval --> Research
    
    Research --> ResearchOut
```

## 组件与接口

### 1. 数据源提供者接口 (需求 1)

数据源抽象层，分为研究侧和回测侧两类接口。

#### 1.1 研究侧数据提供者

```python
# src/quantlab/data/providers/interface.py

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, List
import pandas as pd

class ResearchDataProvider(ABC):
    """研究侧数据提供者接口 - 返回 DataFrame"""
    
    @abstractmethod
    def get_bars(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        frequency: str = "1d"
    ) -> pd.DataFrame:
        """
        获取行情数据
        
        Args:
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            frequency: 频率（1d, 1w, 1m）
            
        Returns:
            MultiIndex DataFrame (date, symbol) with OHLCV columns
        """
        pass
    
    @abstractmethod
    def get_calendar(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[datetime]:
        """获取交易日历"""
        pass
    
    def get_adjust_factors(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> pd.DataFrame:
        """
        获取复权因子（可选能力）
        
        默认抛出 NotImplementedError，子类可选择实现
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support adjust factors"
        )
```

#### 1.2 回测侧数据提供者

```python
# src/quantlab/data/providers/interface.py

class BacktestDataProvider(ABC):
    """回测侧数据提供者接口 - 返回引擎原生对象"""
    
    @abstractmethod
    def get_calendar(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[datetime]:
        """获取交易日历"""
        pass
    
    # 具体数据获取方法由子类根据引擎定义
    # 例如 HikyuuProvider 提供 get_kdata(), get_indicator()
    # 不强制统一返回类型，以保持最佳性能
```

### 2. PostgresRawProvider (需求 1)

研究侧数据提供者，从 alphadb 读取数据。

```python
# src/quantlab/data/providers/postgres.py

from .interface import ResearchDataProvider
from data_infra.connection import get_connection

class PostgresRawProvider(ResearchDataProvider):
    """alphadb 数据提供者（研究侧）"""
    
    def __init__(self, db_config: Optional[dict] = None):
        self.conn = get_connection(db_config)
    
    def get_bars(self, symbols, start_date, end_date, frequency="1d"):
        """从 alphadb 读取行情数据，返回 DataFrame"""
        # 实现细节：查询 alphadb 相应表
        # 返回标准化的 MultiIndex DataFrame
        pass
    
    def get_calendar(self, start_date, end_date):
        """从 alphadb 读取交易日历"""
        pass
    
    def get_adjust_factors(self, symbols, start_date, end_date):
        """从 alphadb 读取复权因子（alphadb 支持此能力）"""
        pass
```

### 3. HikyuuProvider (需求 1)

回测侧数据提供者，从 hikyuu store 只读访问。

```python
# src/quantlab/data/providers/hikyuu.py

from .interface import BacktestDataProvider
import hikyuu as hku

class HikyuuProvider(BacktestDataProvider):
    """hikyuu store 数据提供者（回测侧，只读）
    
    设计说明：
    - 优先提供 hikyuu 原生对象（KData/Indicator）以保持最佳性能
    - 可选提供 DataFrame 转换方法用于研究侧
    """
    
    def __init__(self, store_path: str = "E:/stock"):
        # 只读模式打开 hikyuu store
        self.store_path = store_path
        self._ensure_readonly()
        # 伪代码：self.hku_context = hku.init(store_path, readonly=True)
    
    def _ensure_readonly(self):
        """
        确保只读访问，尝试写入时报错
        
        实现策略（伪代码）：
        1. 使用 hikyuu 的只读模式（如果支持）
        2. 或检查文件权限并发出警告
        3. 或在尝试写入时捕获异常并报错
        """
        # 具体实现需根据 hikyuu 实际 API 调整
        pass
    
    def get_kdata(self, symbol, start_date, end_date, ktype="DAY"):
        """
        获取 hikyuu 原生 KData 对象（回测侧优先使用）
        
        Returns:
            hikyuu KData 对象（最高效率）
        """
        # 伪代码：return hku.Stock(symbol).getKData(start_date, end_date, ktype)
        pass
    
    def get_indicator(self, symbol, indicator_name, *args):
        """
        获取 hikyuu 原生 Indicator 对象
        
        Returns:
            hikyuu Indicator 对象
        """
        # 伪代码：return hku.Indicator(indicator_name, *args)
        pass
    
    def get_calendar(self, start_date, end_date):
        """从 hikyuu 获取交易日历"""
        pass
    
    # 可选：提供 DataFrame 转换方法用于研究侧
    def get_bars_as_dataframe(self, symbols, start_date, end_date, frequency="1d"):
        """
        获取行情并转换为 DataFrame（研究侧使用）
        
        注意：此方法会有转换开销，回测侧应优先使用 get_kdata()
        """
        # 实现细节：调用 get_kdata() 然后转换为 DataFrame
        pass
```


### 4. qlib 数据适配器 (需求 2)

qlib 对数据格式有严格要求，提供两种模式：

#### 4.1 快速模式 - QlibPostgresProvider

直连 alphadb，适合小规模试错和调参。

```python
# src/quantlab/engines/backtest/qlib_adapter/postgres_provider.py

from qlib.data import BaseProvider
from quantlab.data.providers import PostgresRawProvider

class QlibPostgresProvider(BaseProvider):
    """qlib 快速模式：直连 alphadb"""
    
    def __init__(self, db_config=None):
        self.pg_provider = PostgresRawProvider(db_config)
    
    def calendar(self, start_time=None, end_time=None, freq="day"):
        """适配 qlib 日历接口"""
        dates = self.pg_provider.get_calendar(start_time, end_time)
        return self._convert_to_qlib_calendar(dates)
    
    def features(self, instruments, fields, start_time=None, end_time=None, freq="day"):
        """适配 qlib 特征接口"""
        df = self.pg_provider.get_bars(instruments, start_time, end_time)
        return self._convert_to_qlib_format(df, fields)
```

#### 4.2 冻结模式 - QlibStoreBuilder

从 alphadb 物化生成 qlib LocalProvider 数据集，适合大批跑和严格复现。

**关键物化内容**：
1. **代码映射**：alphadb 代码（如 000001.SZ）→ qlib 代码（如 SZ000001）
2. **交易日历**：固化交易日历口径
3. **Universe**：固化 instruments 列表和有效期

```python
# src/quantlab/engines/backtest/qlib_adapter/store_builder.py

from pathlib import Path
import json
from datetime import datetime
from quantlab.data.providers import PostgresRawProvider

class QlibStoreBuilder:
    """qlib 冻结模式：从 alphadb 物化生成 qlib LocalProvider 数据集
    
    物化内容：
    - 代码映射（alphadb → qlib 格式）
    - 交易日历口径
    - Universe/instruments 文件
    - OHLCV 数据
    """
    
    def __init__(self, output_dir: Path = Path("data/derived/qlib_store")):
        self.output_dir = output_dir
        self.pg_provider = PostgresRawProvider()
    
    def build(
        self,
        instruments: List[str],
        start_date: datetime,
        end_date: datetime,
        fields: List[str],
        freq: str = "day"
    ) -> Path:
        """
        构建 qlib store
        
        Returns:
            qlib_store_meta.json 路径
        """
        # 1. 从 alphadb 提取数据
        data = self.pg_provider.get_bars(instruments, start_date, end_date)
        
        # 2. 代码映射：alphadb → qlib 格式
        code_mapping = self._build_code_mapping(instruments)
        
        # 3. 固化交易日历
        calendar = self.pg_provider.get_calendar(start_date, end_date)
        
        # 4. 转换为 qlib LocalProvider 格式
        qlib_data = self._convert_to_qlib_format(data, fields, code_mapping)
        
        # 5. 写入 qlib store 目录
        store_path = self.output_dir / f"store_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self._write_qlib_store(qlib_data, store_path)
        self._write_calendar(calendar, store_path)
        self._write_instruments(instruments, code_mapping, store_path)
        
        # 6. 生成元数据
        meta = {
            "created_at": datetime.now().isoformat(),
            "alphadb_snapshot": self._get_alphadb_version(),
            "instruments": instruments,
            "code_mapping": code_mapping,
            "calendar_dates": len(calendar),
            "date_range": [start_date.isoformat(), end_date.isoformat()],
            "fields": fields,
            "freq": freq,
            "store_path": str(store_path)
        }
        
        meta_path = store_path / "qlib_store_meta.json"
        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2)
        
        return meta_path
    
    def _build_code_mapping(self, instruments: List[str]) -> dict:
        """
        构建代码映射
        
        例如：
        - 000001.SZ → SZ000001
        - 600000.SH → SH600000
        """
        # 实现细节：根据 qlib 代码规范转换
        pass
```

### 5. 核心基础设施 (需求 3)

#### 5.1 项目根目录定位

```python
# src/quantlab/core/project_root.py

from pathlib import Path
from functools import lru_cache

@lru_cache(maxsize=1)
def get_project_root() -> Path:
    """
    获取项目根目录
    
    定位策略：
    1. 向上查找直到找到 .git 或 pyproject.toml
    2. 支持从任意子目录调用
    3. 支持研究脚本和 Notebook 无需安装即可导入
    """
    current = Path(__file__).resolve().parent
    
    for _ in range(10):  # 最多向上 10 层
        if (current / ".git").exists() or (current / "pyproject.toml").exists():
            return current
        if current.parent == current:
            break
        current = current.parent
    
    raise RuntimeError("Cannot find project root (no .git or pyproject.toml found)")

PROJECT_ROOT = get_project_root()
```

#### 5.2 统一路径管理

```python
# src/quantlab/core/paths.py

from pathlib import Path
from .project_root import PROJECT_ROOT

class PathManager:
    """统一路径管理"""
    
    # 核心目录
    DATA_DIR = PROJECT_ROOT / "data"
    OUTPUTS_DIR = PROJECT_ROOT / "outputs"
    CONFIGS_DIR = PROJECT_ROOT / "configs"
    RESEARCH_DIR = PROJECT_ROOT / "research"
    
    # data/ 目录结构（建议）
    META_DIR = DATA_DIR / "_meta"
    BASE_DIR = DATA_DIR / "base"
    FEATURE_STORE_DIR = DATA_DIR / "feature_store"
    DERIVED_DIR = DATA_DIR / "derived"
    SNAPSHOTS_DIR = DATA_DIR / "snapshots"
    
    # Feature Store（建议路径；兼容旧布局可在实现中回退到 DATA_DIR/daily 等）
    FEATURE_STORE_DAILY = FEATURE_STORE_DIR / "daily"
    FEATURE_STORE_WEEKLY = FEATURE_STORE_DIR / "weekly"
    FEATURE_STORE_MONTHLY = FEATURE_STORE_DIR / "monthly"

    # qlib 冻结模式数据（派生二级存储）
    QLIB_STORE_DIR = DERIVED_DIR / "qlib_store"
    
    # 输出目录
    RESEARCH_OUTPUTS = OUTPUTS_DIR / "research"
    EXPERIMENTS_OUTPUTS = OUTPUTS_DIR / "experiments"
    MODELS_OUTPUTS = OUTPUTS_DIR / "models"
    
    @classmethod
    def get_research_project_path(cls, project_name: str) -> Path:
        """获取研究项目路径"""
        return cls.RESEARCH_DIR / project_name
    
    @classmethod
    def get_run_output_path(cls, project_name: str, run_id: str) -> Path:
        """获取运行输出路径"""
        return cls.RESEARCH_OUTPUTS / project_name / run_id
    
    @classmethod
    def ensure_dir(cls, path: Path) -> Path:
        """确保目录存在"""
        path.mkdir(parents=True, exist_ok=True)
        return path
```


### 6. Feature Store 访问层 (需求 3)

#### 6.1 特征加载器

```python
# src/quantlab/data/loader.py

import pandas as pd
from pathlib import Path
from quantlab.core.paths import PathManager

class FeatureLoader:
    """Feature Store 数据加载器 - 负责频率对齐和样本切分
    
    注意：多频率对齐时只能使用当期及之前信息（forward fill），
    不得跨期泄漏未来信息，否则因子/ML 评估会虚高。
    """
    
    def __init__(self, frequency: str = "daily"):
        """
        Args:
            frequency: daily, weekly, monthly
        """
        self.frequency = frequency
        self.base_path = self._get_base_path(frequency)
    
    def _get_base_path(self, frequency: str) -> Path:
        mapping = {
            "daily": PathManager.FEATURE_STORE_DAILY,
            "weekly": PathManager.FEATURE_STORE_WEEKLY,
            "monthly": PathManager.FEATURE_STORE_MONTHLY,
        }
        return mapping[frequency]
    
    def load(self, feature_name: str) -> pd.DataFrame:
        """加载特征数据"""
        file_path = self.base_path / f"{feature_name}.csv"
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        return df
    
    def load_multiple(self, feature_names: List[str]) -> pd.DataFrame:
        """加载多个特征并合并"""
        dfs = [self.load(name) for name in feature_names]
        return pd.concat(dfs, axis=1)
    
    def align_frequencies(
        self,
        daily_features: List[str] = None,
        weekly_features: List[str] = None,
        monthly_features: List[str] = None,
        target_freq: str = "daily"
    ) -> pd.DataFrame:
        """
        多频率对齐
        
        使用 forward fill 对齐到目标频率。
        
        重要约束：只能使用当期及之前信息对齐，不得跨期泄漏未来信息。
        例如：周度特征对齐到日度时，周五的值可以用于下周一到周五，
        但不能提前使用下周的值。
        """
        # 实现细节：加载各频率数据，使用 ffill 对齐，确保无 lookahead
        pass
```

#### 6.2 特征构建器

```python
# src/quantlab/data/builder.py

import pandas as pd
from typing import Callable, Optional

class FeatureBuilder:
    """特征构建器 - 负责 X/y 组装与标签构建"""
    
    def __init__(self, loader: FeatureLoader):
        self.loader = loader
    
    def build_xy(
        self,
        feature_names: List[str],
        label_fn: Callable[[pd.DataFrame], pd.Series],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> tuple[pd.DataFrame, pd.Series]:
        """
        构建 X 和 y
        
        Args:
            feature_names: 特征列表
            label_fn: 标签构建函数，接收 DataFrame 返回 Series
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            (X, y) tuple
        """
        # 1. 加载特征
        X = self.loader.load_multiple(feature_names)
        
        # 2. 日期过滤
        if start_date:
            X = X[X.index >= start_date]
        if end_date:
            X = X[X.index <= end_date]
        
        # 3. 构建标签
        y = label_fn(X)
        
        # 4. 对齐（去除 NaN）
        valid_idx = X.notna().all(axis=1) & y.notna()
        X = X[valid_idx]
        y = y[valid_idx]
        
        return X, y
    
    def build_label_forward_return(
        self,
        price_col: str = "close",
        periods: int = 5
    ) -> Callable:
        """构建前向收益率标签"""
        def label_fn(df: pd.DataFrame) -> pd.Series:
            prices = df[price_col]
            returns = prices.pct_change(periods).shift(-periods)
            return returns
        
        return label_fn
```

### 7. 回测引擎统一接口 (需求 4)

#### 7.1 回测结果对象

```python
# src/quantlab/engines/backtest/interface.py

from dataclasses import dataclass
from datetime import datetime
import pandas as pd
from pathlib import Path

@dataclass
class BacktestResult:
    """统一的回测结果对象 - 所有引擎返回此格式"""
    
    # 核心结果
    equity_curve: pd.Series          # 权益曲线（DatetimeIndex）
    trades: pd.DataFrame             # 交易记录
    positions: pd.DataFrame          # 持仓记录
    
    # 绩效指标
    metrics: dict                    # 包含 total_return, sharpe, max_drawdown 等
    
    # 元数据
    logs: List[str]                  # 运行日志
    output_path: Optional[Path]      # 输出路径（初始为 None，save() 时设置）
    run_meta: dict                   # 运行元数据
    
    def save(self, output_dir: Path):
        """保存结果到磁盘"""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存权益曲线
        self.equity_curve.to_csv(output_dir / "equity_curve.csv")
        
        # 保存交易记录
        self.trades.to_csv(output_dir / "trades.csv", index=False)
        
        # 保存持仓记录
        self.positions.to_csv(output_dir / "positions.csv", index=False)
        
        # 保存指标
        import json
        with open(output_dir / "metrics.json", "w") as f:
            json.dump(self.metrics, f, indent=2)
        
        # 保存元数据
        with open(output_dir / "run_meta.json", "w") as f:
            json.dump(self.run_meta, f, indent=2)
```

#### 7.2 回测引擎接口

```python
# src/quantlab/engines/backtest/interface.py

from abc import ABC, abstractmethod
from typing import Any

class BacktestEngine(ABC):
    """回测引擎统一接口"""
    
    @abstractmethod
    def run(
        self,
        strategy: Any,
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs
    ) -> BacktestResult:
        """
        运行回测
        
        Args:
            strategy: 策略对象（格式由具体引擎定义）
            start_date: 开始日期
            end_date: 结束日期
            initial_capital: 初始资金
            **kwargs: 引擎特定参数
            
        Returns:
            统一的 BacktestResult 对象
        """
        pass
```

#### 7.3 hikyuu 回测引擎适配器

```python
# src/quantlab/engines/backtest/hikyuu_adapter.py

import hikyuu as hku
from .interface import BacktestEngine, BacktestResult
from quantlab.data.providers import HikyuuProvider

class HikyuuBacktestEngine(BacktestEngine):
    """hikyuu 回测引擎适配器（默认引擎）"""
    
    def __init__(self, store_path: str = "E:/stock"):
        self.provider = HikyuuProvider(store_path)
        self.hku_context = self.provider.hku_context
    
    def run(
        self,
        strategy: hku.System,  # hikyuu 策略系统
        start_date: datetime,
        end_date: datetime,
        initial_capital: float = 1000000,
        **kwargs
    ) -> BacktestResult:
        """
        运行 hikyuu 回测
        
        Args:
            strategy: hikyuu System 对象
            
        Returns:
            统一的 BacktestResult
        """
        # 1. 配置 hikyuu 回测参数（伪代码，实际 API 可能不同）
        # tm = hku.crtTM(start_date, initial_capital)
        
        # 2. 运行回测（伪代码）
        # portfolio = strategy.run(tm, start_date, end_date)
        
        # 3. 提取结果并转换为统一格式
        # equity_curve = self._extract_equity_curve(portfolio)
        # trades = self._extract_trades(portfolio)
        # positions = self._extract_positions(portfolio)
        # metrics = self._calculate_metrics(equity_curve, trades)
        
        # 实际实现需根据 hikyuu 真实 API 调整
        pass
        
        # 4. 构建统一结果
        # 注意：output_path 在保存时才确定，初始为 None
        result = BacktestResult(
            equity_curve=equity_curve,
            trades=trades,
            positions=positions,
            metrics=metrics,
            logs=[],
            output_path=None,  # 将在 save() 时设置
            run_meta=self._build_run_meta(start_date, end_date, initial_capital)
        )
        
        return result
    
    def _build_run_meta(self, start_date, end_date, initial_capital) -> dict:
        """构建运行元数据"""
        return {
            "engine": "hikyuu",
            "price_source": "hikyuu",
            "hikyuu_store_path": self.provider.store_path,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "initial_capital": initial_capital,
        }
```


### 8. 运行元数据管理 (需求 7)

**价格来源选择约定**：

每个项目/每次 run 必须显式声明 `price_source`：
- **"alphadb"**：研究特征和回测行情都来自 alphadb
- **"hikyuu"**：回测行情来自 hikyuu store
- **"mixed"**：研究特征来自 alphadb，回测行情来自 hikyuu
  - 此时必须在 `price_source_note` 中说明
  - 必须在 `run_meta.json` 中同时记录两边版本
  - 系统应提示潜在口径差异

**重要**：不同数据源可能存在微小口径差异（复权方式、停牌处理等），
使用 "mixed" 模式时需特别注意，避免被"框架差异导致的收益差异"悄悄坑到。

```python
# src/quantlab/core/run_metadata.py

from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
import json
import subprocess
from typing import Optional

@dataclass
class RunMetadata:
    """运行元数据 - 确保实验可复现"""
    
    # 基本信息
    run_id: str
    project_name: str
    created_at: str
    
    # 代码版本
    git_hash: Optional[str]
    git_branch: Optional[str]
    git_dirty: bool
    
    # 数据版本（每次实验必须显式选择价格权威来源；并记录 data/ 快照以支持多项目复现）
    price_source: str  # "alphadb" | "hikyuu" | "mixed"
    data_snapshot_id: Optional[str]          # 推荐：data/snapshots/<snapshot_id>/
    data_manifest_path: Optional[str]        # 推荐：manifest.json 路径或引用
    alphadb_snapshot: Optional[dict]
    hikyuu_store_version: Optional[str]
    qlib_store_meta_path: Optional[str]
    
    # 如果 price_source = "mixed"，需记录两边版本并提示潜在口径差异
    price_source_note: Optional[str]  # 例如："研究特征来自 alphadb，回测行情来自 hikyuu"
    
    # 配置快照
    config: dict
    
    # 随机种子
    random_seed: Optional[int]
    
    # 输出路径
    output_dir: str
    
    @classmethod
    def create(
        cls,
        project_name: str,
        config: dict,
        price_source: str = "alphadb",  # "alphadb" | "hikyuu" | "mixed"
        price_source_note: Optional[str] = None,
        random_seed: Optional[int] = None,
        output_dir: Optional[Path] = None
    ) -> "RunMetadata":
        """创建运行元数据"""
        
        # 生成 run_id
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 获取 git 信息
        git_info = cls._get_git_info()
        
        # 获取数据版本信息
        data_version = cls._get_data_version(price_source)
        
        # 确定输出目录
        if output_dir is None:
            from quantlab.core.paths import PathManager
            output_dir = PathManager.get_run_output_path(project_name, run_id)
        
        return cls(
            run_id=run_id,
            project_name=project_name,
            created_at=datetime.now().isoformat(),
            git_hash=git_info.get("hash"),
            git_branch=git_info.get("branch"),
            git_dirty=git_info.get("dirty", False),
            price_source=price_source,
            data_snapshot_id=data_version.get("data_snapshot_id"),
            data_manifest_path=data_version.get("data_manifest_path"),
            alphadb_snapshot=data_version.get("alphadb"),
            hikyuu_store_version=data_version.get("hikyuu"),
            qlib_store_meta_path=data_version.get("qlib_store"),
            price_source_note=price_source_note,
            config=config,
            random_seed=random_seed,
            output_dir=str(output_dir)
        )
    
    def save(self, output_dir: Optional[Path] = None):
        """保存元数据到 run_meta.json"""
        if output_dir is None:
            output_dir = Path(self.output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        meta_path = output_dir / "run_meta.json"
        
        with open(meta_path, "w") as f:
            json.dump(asdict(self), f, indent=2)
        
        return meta_path
```

### 9. 研究项目模板 (需求 6)

#### 9.1 项目结构模板

```text
research/_template/
├── README.md                    # 项目说明模板
├── notebooks/
│   └── 01_exploration.ipynb     # 探索性分析
├── src/
│   ├── __init__.py
│   ├── strategy.py              # 策略逻辑
│   └── utils.py                 # 项目私有工具
├── configs/
│   └── default.yaml             # 配置文件
├── requirements.txt             # 项目依赖
└── outputs/                     # 项目本地输出（可选）
```

#### 9.2 README.md 模板

```markdown
# [项目名称]

## 概述

简要描述项目目标、研究问题或论文信息。

## 论文信息（如适用）

- **标题**: 
- **作者**: 
- **年份**: 
- **链接**: 
- **关键假设**: 
- **与原文偏差**: 

## 数据需求

- 数据源: alphadb / hikyuu
- 时间范围: 
- 频率: daily / weekly / monthly
- 特征列表: 

## 运行方式

```bash
# 批跑
python src/strategy.py --config configs/default.yaml

# Notebook 探索
jupyter notebook notebooks/01_exploration.ipynb
```

## 结果

- 最新运行: outputs/<run_id>/
- 关键发现: 

## 上收计划

- [ ] 可复用因子 → quantlab/alphas/
- [ ] 通用工具 → quantlab/utils/
```

### 10. 评估工具集 (需求 5)

#### 10.1 因子评估

```python
# src/quantlab/eval/factor.py

import pandas as pd
import numpy as np
from dataclasses import dataclass

@dataclass
class FactorReport:
    """因子评估报告"""
    ic: pd.Series              # IC 时间序列
    ic_mean: float             # IC 均值
    ic_std: float              # IC 标准差
    ir: float                  # IR = IC_mean / IC_std
    ic_decay: pd.Series        # IC 衰减
    layered_returns: pd.DataFrame  # 分层回测收益
    significance: dict         # 显著性检验结果

def evaluate_factor(
    factor: pd.Series,
    returns: pd.Series,
    periods: int = 1,
    n_quantiles: int = 5,
    **kwargs
) -> FactorReport:
    """
    评估因子有效性
    
    Args:
        factor: 因子值序列（DatetimeIndex）
        returns: 收益率序列（DatetimeIndex）
        periods: 前向收益周期
        n_quantiles: 分层数量
        
    Returns:
        FactorReport 对象
    """
    # 1. 计算 IC
    ic = _calculate_ic(factor, returns, periods)
    
    # 2. 计算 IR
    ic_mean = ic.mean()
    ic_std = ic.std()
    ir = ic_mean / ic_std if ic_std > 0 else 0
    
    # 3. IC 衰减分析
    ic_decay = _calculate_ic_decay(factor, returns, max_periods=10)
    
    # 4. 分层回测
    layered_returns = _layered_backtest(factor, returns, n_quantiles)
    
    # 5. 显著性检验
    significance = _significance_test(ic)
    
    return FactorReport(
        ic=ic,
        ic_mean=ic_mean,
        ic_std=ic_std,
        ir=ir,
        ic_decay=ic_decay,
        layered_returns=layered_returns,
        significance=significance
    )
```

#### 10.2 策略评估

```python
# src/quantlab/eval/strategy.py

import pandas as pd
from dataclasses import dataclass
from quantlab.engines.backtest import BacktestResult

@dataclass
class StrategyReport:
    """策略评估报告"""
    total_return: float
    annual_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    calmar_ratio: float
    
    # 归因分析
    attribution: dict
    
    # 风险调整收益
    risk_adjusted_metrics: dict

def evaluate_strategy(
    backtest_result: BacktestResult,
    benchmark: pd.Series = None,
    **kwargs
) -> StrategyReport:
    """
    评估策略表现
    
    Args:
        backtest_result: 回测结果对象
        benchmark: 基准收益序列
        
    Returns:
        StrategyReport 对象
    """
    equity = backtest_result.equity_curve
    trades = backtest_result.trades
    
    # 1. 基础指标
    total_return = (equity.iloc[-1] / equity.iloc[0]) - 1
    annual_return = _calculate_annual_return(equity)
    sharpe = _calculate_sharpe(equity)
    max_dd = _calculate_max_drawdown(equity)
    
    # 2. 交易指标
    win_rate = _calculate_win_rate(trades)
    profit_factor = _calculate_profit_factor(trades)
    
    # 3. 风险调整指标
    calmar = annual_return / abs(max_dd) if max_dd != 0 else 0
    
    # 4. 归因分析
    attribution = _perform_attribution(equity, trades, benchmark)
    
    # 5. 风险调整收益
    risk_adjusted = _calculate_risk_adjusted_metrics(equity, benchmark)
    
    return StrategyReport(
        total_return=total_return,
        annual_return=annual_return,
        sharpe_ratio=sharpe,
        max_drawdown=max_dd,
        win_rate=win_rate,
        profit_factor=profit_factor,
        calmar_ratio=calmar,
        attribution=attribution,
        risk_adjusted_metrics=risk_adjusted
    )
```


## Upstreaming 流程 (需求 8)

### 准入标准

研究代码上收到稳定内核前，必须满足以下标准：

1. **通用性重构**：
   - 移除硬编码路径和项目特定配置
   - 参数化所有可配置项
   - 使用 PathManager 而非绝对路径

2. **最小测试覆盖**（建议）：
   - 核心功能有单元测试
   - 关键路径有集成测试
   - 建议测试覆盖率 > 60%（非强制）

3. **API 文档**：
   - 所有公共函数/类有 docstring
   - 模块有 README.md
   - 包含使用示例

4. **版本/接口说明**（建议）：
   - 建议标记版本号（如 v1.0.0）
   - 记录破坏性变更
   - 提供迁移说明（如需要）

### Upstreaming 流程

```text
1. 研究项目验证
   ├── 在 research/<project>/src/ 中开发
   ├── 通过实验验证有效性
   └── 确认可复用性

2. 准入检查
   ├── 运行 upstreaming 检查清单
   ├── 重构为通用代码
   └── 编写测试和文档

3. 移动到稳定内核
   ├── 因子 → quantlab/alphas/
   ├── 工具 → quantlab/utils/ 或其他合适子包
   └── 引擎 → quantlab/engines/

4. 更新研究项目
   ├── 修改导入路径
   ├── 从稳定内核导入
   └── 删除本地副本

5. 记录变更
   ├── 更新 CHANGELOG.md
   ├── 标记版本号
   └── 提供迁移说明（如需要）
```

### 示例：因子上收

```python
# 研究项目中的因子（research/momentum_study/src/factors.py）
def my_momentum_factor(prices, window=20):
    """计算动量因子"""
    return prices.pct_change(window)

# 上收后（src/quantlab/alphas/momentum.py）
def momentum_factor(
    prices: pd.Series,
    window: int = 20,
    min_periods: Optional[int] = None
) -> pd.Series:
    """
    计算动量因子
    
    Args:
        prices: 价格序列
        window: 回看窗口
        min_periods: 最小有效期数
        
    Returns:
        动量因子值
        
    Metadata:
        - 预期 IC 范围: 0.02 - 0.05
        - 适用频率: daily, weekly
        - 参考文献: [论文链接]
    """
    if min_periods is None:
        min_periods = window
    
    return prices.pct_change(window, fill_method=None)
```

## 迁移策略 (需求 9)

### 迁移映射表

| 旧路径（实际） | 旧路径（别名） | 新路径 | 说明 |
|---------------|---------------|--------|------|
| `src/quantlab/strategy_lab/runner/` | `strategy_lab_hky/runner/` | `quantlab/engines/backtest/` | 回测引擎 |
| `src/quantlab/strategy_lab/analysis/` | `strategy_lab_hky/analysis/` | `quantlab/eval/` | 评估工具 |
| `src/quantlab/strategy_lab/validation/` | `strategy_lab_hky/validation/` | `quantlab/eval/` | 合并到评估 |
| `results/` | - | `research/papers/` 或 `archive/` | 按项目迁移或归档 |
| `src/quantlab/strategy_lab/` | `strategy_lab_hky/` | 保留为可选工具箱 | 逐步降级 |

### 迁移步骤

#### 阶段 1：保留核心，创建新结构

```bash
# 1. 保持 data/ 和 data_infra/ 不变
# 2. 创建新目录结构
mkdir -p src/quantlab/{core,data,alphas,engines,eval}
mkdir -p research/{papers,ideas,playground,_template}
mkdir -p outputs/{research,experiments,models}

# 3. 创建基础设施模块
# 实现 project_root.py, paths.py, run_metadata.py
```

#### 阶段 2：提取可复用组件

```bash
# 1. 从 strategy_lab 提取回测引擎
# src/quantlab/strategy_lab/runner/ → quantlab/engines/backtest/

# 2. 从 strategy_lab 提取评估工具
# src/quantlab/strategy_lab/analysis/ → quantlab/eval/
# src/quantlab/strategy_lab/validation/ → quantlab/eval/

# 3. 保留 strategy_lab 作为可选工具箱
# 不强制废弃，允许研究者继续使用
```

#### 阶段 3：迁移现有实验

```bash
# 1. 整理 results/ 中的历史实验
# 按项目分类移动到 research/papers/ 或 research/ideas/

# 2. 保留原始结构
# 不强制重构历史代码

# 3. 归档不再使用的代码
# 移动到 archive/
```

#### 阶段 4：文档更新

```bash
# 1. 更新 README.md
# 反映新的目录结构和使用方式

# 2. 创建迁移指南
# docs/MIGRATION_GUIDE.md

# 3. 更新示例代码
# 使用新的导入路径和 API
```

## 错误处理

### 数据源错误

| 错误条件 | 异常类型 | 处理方式 |
|---------|---------|---------|
| alphadb 连接失败 | `ConnectionError` | 重试 3 次，失败后抛出异常 |
| hikyuu store 不存在 | `FileNotFoundError` | 提示检查路径配置 |
| hikyuu store 写入尝试 | `PermissionError` | 立即报错，提示只读约束 |
| 数据缺失 | `DataNotFoundError` | 记录警告，返回空 DataFrame |

### 回测引擎错误

| 错误条件 | 异常类型 | 处理方式 |
|---------|---------|---------|
| 策略对象类型错误 | `TypeError` | 提示正确的策略格式 |
| 日期范围无效 | `ValueError` | 检查并提示有效日期范围 |
| 资金不足 | `InsufficientCapitalError` | 记录警告，停止交易 |
| 引擎初始化失败 | `EngineInitError` | 检查依赖和配置 |

### 运行元数据错误

| 错误条件 | 异常类型 | 处理方式 |
|---------|---------|---------|
| git 信息获取失败 | `GitError` | 记录警告，继续运行 |
| 输出目录权限不足 | `PermissionError` | 提示检查目录权限 |
| 元数据序列化失败 | `SerializationError` | 记录错误，保存部分数据 |

## 测试策略

### 测试框架

- **单元测试**: pytest
- **属性测试**: hypothesis（Python PBT 库）
- **最小迭代次数**: 100 次/属性测试

### 测试组织

```text
tests/
├── test_core/
│   ├── test_project_root.py
│   ├── test_paths.py
│   └── test_run_metadata.py
├── test_data/
│   ├── test_providers.py
│   ├── test_loader.py
│   └── test_builder.py
├── test_engines/
│   ├── test_backtest_interface.py
│   ├── test_hikyuu_adapter.py
│   └── test_qlib_adapter.py
├── test_eval/
│   ├── test_factor.py
│   └── test_strategy.py
└── test_integration/
    ├── test_end_to_end.py
    └── test_migration.py
```

### 测试策略

1. **单元测试**（核心，必须）：
   - 测试 Stable Core 原语（core/, data/, eval/）
   - 测试边界条件和错误处理
   - 使用 mock 隔离外部依赖

2. **属性测试**（核心，必须）：
   - 路径序列化/反序列化 round-trip
   - 数据加载器的频率对齐正确性
   - 回测结果的一致性

3. **集成测试**（可选，用环境变量/pytest marker 控制）：
   - hikyuu/qlib 相关测试标记为可选
   - 端到端工作流（数据加载 → 回测 → 评估）
   - 多引擎结果一致性
   - 运行元数据完整性

**测试分层原则**：
- 核心单元测试覆盖 Stable Core，无外部依赖
- 集成测试依赖 hikyuu/qlib/alphadb，可跳过
- 使用 `pytest -m "not integration"` 只运行核心测试

### 测试示例

```python
# tests/test_core/test_run_metadata.py

from hypothesis import given, strategies as st
from datetime import datetime
from quantlab.core.run_metadata import RunMetadata

# 属性测试：元数据序列化 round-trip
@given(
    project_name=st.text(min_size=1, max_size=50),
    price_source=st.sampled_from(["alphadb", "hikyuu"]),
    random_seed=st.one_of(st.none(), st.integers(min_value=0, max_value=2**32-1))
)
def test_run_metadata_round_trip(project_name, price_source, random_seed):
    """元数据序列化后反序列化应保持一致"""
    config = {"param1": "value1"}
    
    # 创建元数据
    meta = RunMetadata.create(
        project_name=project_name,
        config=config,
        price_source=price_source,
        random_seed=random_seed
    )
    
    # 序列化
    meta_dict = asdict(meta)
    
    # 反序列化
    meta_restored = RunMetadata(**meta_dict)
    
    # 验证
    assert meta_restored.project_name == meta.project_name
    assert meta_restored.price_source == meta.price_source
    assert meta_restored.random_seed == meta.random_seed
    assert meta_restored.config == meta.config
```

## 数据模型

### OutputPath

```python
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime

@dataclass
class OutputPath:
    """输出路径数据模型"""
    project_name: str
    run_id: str
    base_dir: Path  # outputs/research/ 或 outputs/experiments/
    
    @property
    def path(self) -> Path:
        """完整路径"""
        return self.base_dir / self.project_name / self.run_id
    
    def ensure_exists(self) -> Path:
        """确保目录存在"""
        self.path.mkdir(parents=True, exist_ok=True)
        return self.path
```

### FeatureMetadata

```python
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class FeatureMetadata:
    """特征元数据"""
    name: str
    frequency: str  # daily, weekly, monthly
    source: str     # alphadb, hikyuu, computed
    description: str
    dependencies: List[str]  # 依赖的其他特征
    last_updated: str
    data_range: tuple[str, str]  # (start_date, end_date)
```

### AlphaMetadata

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class AlphaMetadata:
    """Alpha 因子元数据"""
    name: str
    description: str
    parameters: dict
    expected_ic_range: tuple[float, float]
    applicable_frequencies: List[str]  # 适用频率
    reference: Optional[str]  # 论文链接或参考文献
    author: str
    created_at: str
```

## 总结

本设计文档描述了 QuantLab 研究型 monorepo 的完整技术方案：

1. **数据层**：清晰的数据源职责（alphadb vs hikyuu）+ 统一的 Provider 接口
2. **回测层**：轻量统一接口 + 多框架适配器（hikyuu/qlib）+ 统一结果格式
3. **评估层**：以研究问题为中心的 API + 与引擎解耦
4. **研究层**：一等公民地位 + 灵活的项目结构 + 完整的复现支持
5. **基础设施**：项目根定位 + 路径管理 + 运行元数据 + 配置加载

核心设计理念：**稳定内核小而精，研究工作区大而自由，策略范式不设限**。
