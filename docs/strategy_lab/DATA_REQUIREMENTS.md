# Strategy Lab 数据要求与准备指南

本文档说明 `quantlab.strategy_lab` 运行所需的数据格式、存储位置和准备流程。

---

## 数据架构概览

Strategy Lab 的数据依赖分为两部分：

```
QuantLab/
├── data/                          # Feature Store（只读）
│   ├── daily/                     # 日频数据
│   │   ├── index_price.csv        # 指数价格（OHLCV）
│   │   ├── margin.csv             # 融资融券
│   │   ├── basis.csv              # 期现基差
│   │   ├── option_data.csv        # 期权数据（PCR等）
│   │   └── sentiment.csv          # 市场情绪指标
│   ├── weekly/                    # 周频数据
│   │   └── market_breadth.csv     # 市场宽度指标
│   └── monthly/                   # 月频数据
│       └── valuation.csv          # 估值指标（ERP等）
│
└── outputs/                       # 运行产物（strategy_lab生成）
    └── research/
        └── <project_name>/
            └── <run_id>/
                ├── metrics.json
                ├── equity_curve.csv
                └── trades.json
```

---

## 数据文件格式规范

### 通用要求

所有数据文件必须满足：

1. **文件格式**: CSV
2. **编码**: UTF-8 或 UTF-8 with BOM
3. **索引列**: 第一列为日期，名称为 `date`
4. **日期格式**: `YYYY-MM-DD`（如 `2020-01-15`）
5. **排序**: 按日期升序排列
6. **缺失值**: 允许 NaN，组件会自动处理

### 示例文件头

```csv
date,column1,column2,column3
2015-01-05,0.0342,0.852,1.23
2015-01-06,0.0338,0.847,1.25
```

---

## 必需数据文件清单

### 1. 指数价格数据（必需）

**文件**: `data/daily/index_price.csv`

**用途**: 回测计算收益、波动率等指标

**列要求**:
- `date`: 日期（索引）
- `open`: 开盘价
- `high`: 最高价
- `low`: 最低价
- `close`: 收盘价
- `volume`: 成交量（可选）

**示例**:
```csv
date,open,high,low,close,volume
2020-01-02,3950.23,3998.56,3945.12,3996.45,125000000
2020-01-03,4000.12,4025.67,3985.34,4010.23,132000000
```

**数据来源**: 
- Tushare: `pro.index_daily(ts_code='000300.SH')`
- AkShare: `ak.index_zh_a_hist(symbol='000300')`
- 数据库: `data_infra` 管道自动生成

---

### 2. 估值指标数据（月频）

**文件**: `data/monthly/valuation.csv`

**用途**: ERP策略、估值判断

**列要求**:
- `date`: 日期（月末）
- `<index>_ERP`: 股权风险溢价（如 `HS300_ERP`）
- `<index>_PE`: 市盈率（可选）
- `<index>_PB`: 市净率（可选）

**示例**:
```csv
date,HS300_ERP,ZZ500_ERP,CYB_ERP,HS300_PE,HS300_PB
2020-01-31,0.0342,0.0389,0.0412,12.5,1.45
2020-02-29,0.0298,0.0351,0.0376,13.2,1.52
```

**计算公式**:
```
ERP = 1/PE - 无风险利率
```

**数据来源**: 
- 自行计算（PE 数据 + 国债收益率）
- `data_infra.fetchers.valuation_fetcher`

---

### 3. 市场宽度指标（周频）

**文件**: `data/weekly/market_breadth.csv`

**用途**: MA50策略、市场趋势判断

**列要求**:
- `date`: 日期（周五）
- `Above_MA50_Ratio`: 破50日均线股票占比
- `Above_MA200_Ratio`: 破200日均线股票占比（可选）
- `Advancing_Ratio`: 上涨股票占比（可选）

**示例**:
```csv
date,Above_MA50_Ratio,Above_MA200_Ratio,Advancing_Ratio
2020-01-10,0.42,0.38,0.55
2020-01-17,0.48,0.41,0.58
```

**计算逻辑**:
```python
# 统计全市场股票
total_stocks = len(stock_list)
above_ma50 = sum(close > ma50 for stock in stock_list)
ratio = above_ma50 / total_stocks
```

**数据来源**: 
- 自行计算（需要全市场日线数据）
- `data_infra.fetchers.market_breadth_fetcher`

---

## 可选数据文件

### 4. 融资融券数据（日频）

**文件**: `data/daily/margin.csv`

**用途**: 情绪判断、环境过滤

**列要求**:
- `date`: 日期
- `Margin_Balance`: 融资余额（亿元）
- `Margin_Ratio`: 融资余额占流通市值比例
- `Short_Balance`: 融券余额（可选）

**示例**:
```csv
date,Margin_Balance,Margin_Ratio,Short_Balance
2020-01-02,10252.5,0.0285,125.3
2020-01-03,10348.2,0.0289,128.7
```

---

### 5. 期现基差数据（日频）

**文件**: `data/daily/basis.csv`

**用途**: 基差策略、套利判断

**列要求**:
- `date`: 日期
- `IF_Basis`: 沪深300期货基差（主力合约）
- `IC_Basis`: 中证500期货基差（可选）
- `IM_Basis`: 中证1000期货基差（可选）

**计算公式**:
```
Basis = (期货价格 - 现货价格) / 现货价格
```

**示例**:
```csv
date,IF_Basis,IC_Basis,IM_Basis
2020-01-02,-0.0015,0.0012,-0.0008
2020-01-03,-0.0022,0.0008,-0.0013
```

---

### 6. 期权数据（日频）

**文件**: `data/daily/option_data.csv`

**用途**: PCR策略、情绪判断

**列要求**:
- `date`: 日期
- `PCR`: Put/Call Ratio（认沽/认购比）
- `Put_Volume`: 认沽期权成交量（可选）
- `Call_Volume`: 认购期权成交量（可选）

**示例**:
```csv
date,PCR,Put_Volume,Call_Volume
2020-01-02,0.85,125000,147000
2020-01-03,0.92,138000,150000
```

---

### 7. 市场情绪指标（日频）

**文件**: `data/daily/sentiment.csv`

**用途**: 极值策略、情绪判断

**列要求**:
- `date`: 日期
- `Fear_Greed_Index`: 恐慌贪婪指数（0-100）
- `VIX`: 波动率指数（可选）
- `Turnover_Rate`: 换手率（可选）

**示例**:
```csv
date,Fear_Greed_Index,VIX,Turnover_Rate
2020-01-02,45,18.5,0.82
2020-01-03,48,17.8,0.79
```

---

## 数据准备流程

### 方式 1: 使用 data_infra 管道（推荐）

`data_infra` 提供了自动化的数据获取和处理管道。

#### 1.1 配置数据源

编辑 `.env` 文件：
```bash
# 数据库配置
ALPHADB_URL=postgresql://user:password@localhost:5432/alphadb

# Tushare Token（可选）
TUSHARE_TOKEN=your_token_here
```

#### 1.2 运行数据管道

```bash
# 通过 CLI
quantlab --task data-pipeline

# 或编程方式
python -c "
from data_infra.pipeline import run_pipeline
results = run_pipeline()
"
```

#### 1.3 查看生成的数据

数据会自动保存到 `data/` 目录，按频率分类。

---

### 方式 2: 手动准备数据

#### 2.1 从 Tushare 获取

```python
import tushare as ts
import pandas as pd

# 初始化
pro = ts.pro_api('your_token')

# 获取指数日线
df = pro.index_daily(
    ts_code='000300.SH',
    start_date='20150101',
    end_date='20231231'
)

# 格式转换
df['date'] = pd.to_datetime(df['trade_date'])
df = df.set_index('date').sort_index()
df = df[['open', 'high', 'low', 'close', 'vol']]
df.columns = ['open', 'high', 'low', 'close', 'volume']

# 保存
df.to_csv('data/daily/index_price.csv')
```

#### 2.2 计算市场宽度

```python
import akshare as ak
import pandas as pd
from pathlib import Path

def calculate_ma50_ratio(date):
    """计算指定日期的MA50占比"""
    stocks = ak.stock_zh_a_spot_em()  # 获取全市场股票
    
    count_above = 0
    total = 0
    
    for ts_code in stocks['代码']:
        try:
            # 获取个股数据
            df = ak.stock_zh_a_hist(
                symbol=ts_code,
                start_date=date - timedelta(days=100),
                end_date=date
            )
            
            # 计算MA50
            df['MA50'] = df['收盘'].rolling(50).mean()
            
            # 判断是否破MA50
            if df.iloc[-1]['收盘'] > df.iloc[-1]['MA50']:
                count_above += 1
            total += 1
        except:
            continue
    
    return count_above / total if total > 0 else 0

# 批量计算周频数据
# ...保存到 data/weekly/market_breadth.csv
```

#### 2.3 计算 ERP

```python
import pandas as pd

def calculate_erp(pe_series, risk_free_rate=0.03):
    """
    计算股权风险溢价
    
    Parameters
    ----------
    pe_series : pd.Series
        市盈率序列
    risk_free_rate : float
        无风险利率（年化）
    
    Returns
    -------
    pd.Series
        ERP序列
    """
    earnings_yield = 1 / pe_series
    erp = earnings_yield - risk_free_rate
    return erp

# 示例
pe_data = pd.read_csv('data/monthly/pe.csv', index_col=0, parse_dates=True)
erp = calculate_erp(pe_data['HS300_PE'])
erp.to_csv('data/monthly/valuation.csv')
```

---

### 方式 3: 从数据库读取

如果已有 PostgreSQL 数据库（alphadb），可直接从数据库读取：

```python
from data_infra.connection import get_db_connection
import pandas as pd

with get_db_connection() as conn:
    # 读取指数数据
    df = pd.read_sql("""
        SELECT trade_date as date, open, high, low, close, vol as volume
        FROM index_daily
        WHERE ts_code = '000300.SH'
        ORDER BY trade_date
    """, conn, index_col='date', parse_dates=['date'])
    
    df.to_csv('data/daily/index_price.csv')
```

---

## 数据质量检查

### 自动检查脚本

使用 `scripts/data_infra/validate_data.py`：

```bash
cd E:\QuantLab
python scripts/data_infra/validate_data.py
```

**检查内容**:
- 文件是否存在
- 日期是否连续
- 是否有缺失值
- 数据范围是否合理

### 手动检查

```python
import pandas as pd
from pathlib import Path

def check_data_file(file_path):
    """检查数据文件质量"""
    df = pd.read_csv(file_path, index_col=0, parse_dates=True)
    
    print(f"文件: {file_path}")
    print(f"  - 行数: {len(df)}")
    print(f"  - 列数: {len(df.columns)}")
    print(f"  - 日期范围: {df.index.min()} 至 {df.index.max()}")
    print(f"  - 缺失值:")
    print(df.isnull().sum())
    print(f"  - 数据预览:")
    print(df.head())
    print()

# 检查所有数据文件
data_dir = Path('data')
for csv_file in data_dir.rglob('*.csv'):
    check_data_file(csv_file)
```

---

## 数据更新策略

### 定期更新

建议每周/每月更新一次数据：

```bash
# 添加到 Windows 计划任务
# 或使用 cron（Linux/Mac）

# 更新脚本 update_data.bat
cd E:\QuantLab
call .venv\Scripts\activate.bat
quantlab --task data-pipeline
```

### 增量更新

只更新最新数据，避免重复下载：

```python
from data_infra.pipeline import run_pipeline

# 只更新最近30天
run_pipeline(start_date='2024-11-01', end_date='2024-12-01')
```

---

## 数据存储建议

### 本地存储

- **优点**: 快速访问，离线可用
- **缺点**: 占用磁盘空间
- **适用**: 单机研究，数据量 < 10GB

### 数据库存储

- **优点**: 多项目共享，易于维护
- **缺点**: 需要配置数据库
- **适用**: 多人协作，数据量 > 10GB

推荐配置见 [`docs/data_infra/README.md`](../data_infra/README.md)

---

## 常见问题

### Q1: 数据文件不存在怎么办？

**错误信息**: `FileNotFoundError: data/monthly/valuation.csv`

**解决方案**:
1. 检查文件路径是否正确
2. 运行 `quantlab --task data-pipeline` 生成数据
3. 或手动准备数据文件

### Q2: 日期不连续怎么办？

**问题**: 策略运行时跳过某些日期

**原因**: 非交易日没有数据

**解决方案**: 
- 组件会自动处理，使用最近的有效数据
- 或使用 `ffill()` 填充

### Q3: 数据和策略频率不匹配？

**问题**: 月频策略使用日频数据

**解决方案**:
- Strategy Lab 会自动对齐频率
- 月频数据在整月内保持不变

### Q4: 如何添加自定义指标？

在现有文件中添加新列：

```python
import pandas as pd

# 读取现有数据
df = pd.read_csv('data/monthly/valuation.csv', index_col=0, parse_dates=True)

# 添加新列
df['Custom_Indicator'] = calculate_my_indicator()

# 保存
df.to_csv('data/monthly/valuation.csv')
```

### Q5: 数据量太大怎么办？

**策略**:
1. 只保留需要的列
2. 压缩历史数据（如使用 Parquet 格式）
3. 使用数据库存储，CSV 只保留最近1年

```python
# 转换为 Parquet（更小，更快）
df = pd.read_csv('data/daily/index_price.csv', index_col=0, parse_dates=True)
df.to_parquet('data/daily/index_price.parquet')
```

---

## 数据安全与备份

### 版本控制

使用 Git 管理数据元信息（不提交大文件）：

```gitignore
# .gitignore
data/**/*.csv
data/**/*.parquet
!data/_meta/
```

### 备份策略

```bash
# 定期备份数据
robocopy E:\QuantLab\data E:\Backup\quantlab_data /MIR /Z

# 或使用 7-Zip 压缩
7z a -t7z data_backup_2024-12-16.7z data/
```

---

## 参考资料

- [数据基础设施文档](../data_infra/README.md)
- [Feature Store 设计](../STABLE_CORE_ARCHITECTURE.md#feature-store)
- [数据版本追踪](../DATA_VERSION_TRACKING.md)
- [data_infra 管道](../../src/data_infra/pipeline.py)
