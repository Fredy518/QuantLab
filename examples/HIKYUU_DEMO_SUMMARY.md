# HikyuuProvider 分钟级行情演示总结

## 概述

已创建完整的 Jupyter notebook 演示，展示增强的 HikyuuProvider 的分钟级行情数据访问功能。

## 创建的文件

### 1. hikyuu_provider_demo.ipynb
完整的交互式演示 notebook，包含 10 个实际示例。

**文件大小**：约 15KB
**单元格数**：20+ 个代码单元格
**预计运行时间**：5-10 分钟（取决于数据量）

### 2. README_HIKYUU_DEMO.md
详细的使用指南和常见问题解答。

## 演示内容

### 核心功能演示

| 序号 | 功能 | 说明 |
|------|------|------|
| 1 | 初始化 | 演示 HikyuuProvider 的初始化和配置 |
| 2 | 交易日历 | 获取指定日期范围的交易日 |
| 3 | 日线数据 | 获取日线 K 线数据（hikyuu 原生） |
| 4 | 分钟级数据 | **新功能**：获取 5 分钟线数据 |
| 5 | DataFrame 转换 | 将分钟级数据转换为 pandas DataFrame |
| 6 | 多股票数据 | 批量获取多个股票的数据 |
| 7 | K 线类型 | 列出所有支持的 K 线类型 |
| 8 | 收益率分析 | 基于日线数据计算收益率 |
| 9 | 成交量分析 | 基于分钟级数据分析成交量 |
| 10 | 性能对比 | 对比不同数据格式的性能 |

### 支持的 K 线类型

**分钟级**（新增）：
- MIN（1 分钟）
- MIN5（5 分钟）
- MIN15（15 分钟）
- MIN30（30 分钟）
- MIN60（60 分钟）
- HOUR（小时）

**日线级**（已有）：
- DAY（日线）
- WEEK（周线）
- MONTH（月线）
- QUARTER（季度线）
- YEAR（年线）

## 主要特性

### 1. 多频率数据支持
```python
# 日线数据
kdata_daily = provider.get_kdata(symbol, start, end, ktype="DAY")

# 5 分钟线数据（新功能）
kdata_5min = provider.get_kdata(symbol, start, end, ktype="MIN5")

# 1 分钟线数据（新功能）
kdata_1min = provider.get_kdata(symbol, start, end, ktype="MIN")
```

### 2. 灵活的数据格式
```python
# hikyuu 原生 KData（高性能）
kdata = provider.get_kdata(symbol, start, end)

# pandas DataFrame（易用）
df = provider.get_bars_as_dataframe([symbol], start, end, frequency="5m")
```

### 3. 批量数据获取
```python
# 获取多个股票的数据
df = provider.get_bars_as_dataframe(
    ["000001.SZ", "600000.SH", "000858.SZ"],
    start_date,
    end_date,
    frequency="1d"
)
```

### 4. 只读保护
```python
# 自动检查 store 路径权限
# 防止意外修改 hikyuu store
provider = HikyuuProvider()  # 只读模式
```

## 使用场景

### 场景 1：日内交易策略研究
```python
# 获取 5 分钟线数据进行日内策略研究
df_5min = provider.get_bars_as_dataframe(
    ["000001.SZ"],
    datetime(2023, 1, 1),
    datetime(2023, 12, 31),
    frequency="5m"
)

# 分析日内成交量特征
daily_volume = df_5min.groupby(df_5min.index.get_level_values('date'))['volume'].sum()
```

### 场景 2：高频回测
```python
# 获取 1 分钟线数据进行高频回测
kdata_1min = provider.get_kdata(
    "000001.SZ",
    datetime(2023, 1, 1),
    datetime(2023, 12, 31),
    ktype="MIN"
)

# 遍历 K 线进行回测
for i in range(len(kdata_1min)):
    record = kdata_1min[i]
    # 高频策略逻辑
    ...
```

### 场景 3：多周期分析
```python
# 同时获取多个周期的数据
df_daily = provider.get_bars_as_dataframe([symbol], start, end, frequency="1d")
df_5min = provider.get_bars_as_dataframe([symbol], start, end, frequency="5m")

# 进行多周期策略设计
# 日线确定趋势，5 分钟线确定入场点
```

### 场景 4：数据分析和研究
```python
# 获取 DataFrame 格式的数据
df = provider.get_bars_as_dataframe([symbol], start, end)

# 计算技术指标
df['MA20'] = df['close'].rolling(window=20).mean()
df['RSI'] = talib.RSI(df['close'].values, timeperiod=14)

# 进行数据分析
print(df.describe())
```

## 性能特性

### hikyuu 原生 KData
- **优点**：性能最优，适合大规模回测
- **缺点**：需要了解 hikyuu API
- **适用**：回测、实时交易

### pandas DataFrame
- **优点**：易用，便于分析
- **缺点**：转换有开销
- **适用**：数据分析、研究探索

## 运行演示

### 前置条件
```bash
# 安装依赖
pip install hikyuu pandas jupyter

# 配置环境变量（可选）
export HIKYUU_DATA_DIR=/path/to/hikyuu/store
```

### 运行方式
```bash
# 使用 Jupyter Lab
jupyter lab examples/hikyuu_provider_demo.ipynb

# 使用 Jupyter Notebook
jupyter notebook examples/hikyuu_provider_demo.ipynb
```

## 代码示例

### 基础使用
```python
from quantlab.data.providers import HikyuuProvider
from datetime import datetime

# 初始化
provider = HikyuuProvider()

# 获取交易日历
calendar = provider.get_calendar(
    datetime(2023, 1, 1),
    datetime(2023, 12, 31)
)

# 获取日线数据
kdata = provider.get_kdata(
    "000001.SZ",
    datetime(2023, 1, 1),
    datetime(2023, 12, 31),
    ktype="DAY"
)

# 获取分钟级数据
df_5min = provider.get_bars_as_dataframe(
    ["000001.SZ"],
    datetime(2023, 1, 1),
    datetime(2023, 12, 31),
    frequency="5m"
)
```

### 数据分析
```python
# 计算收益率
df['returns'] = df['close'].pct_change()

# 统计分析
print(f"平均收益率: {df['returns'].mean():.4f}")
print(f"标准差: {df['returns'].std():.4f}")
print(f"最大收益: {df['returns'].max():.4f}")
print(f"最小收益: {df['returns'].min():.4f}")

# 按日期统计
daily_stats = df.groupby(df.index.get_level_values('date')).agg({
    'volume': 'sum',
    'close': 'last',
    'returns': 'mean'
})
```

## 常见问题

### Q: 如何处理数据缺失？
A: 使用 pandas 的数据处理方法：
```python
df = df.dropna()  # 删除缺失值
df = df.fillna(method='ffill')  # 向前填充
```

### Q: 如何进行多股票对比？
A: 使用 MultiIndex DataFrame：
```python
df = provider.get_bars_as_dataframe(
    ["000001.SZ", "600000.SH"],
    start_date,
    end_date
)

for symbol in df.index.get_level_values('symbol').unique():
    symbol_data = df.loc[symbol]
    print(f"{symbol}: {len(symbol_data)} 条数据")
```

### Q: 如何进行回测？
A: 使用 hikyuu 原生 KData：
```python
kdata = provider.get_kdata(symbol, start, end, ktype="DAY")

for i in range(len(kdata)):
    record = kdata[i]
    # 策略逻辑
    ...
```

## 文件清单

```
examples/
├── hikyuu_provider_demo.ipynb      # 完整演示 notebook
├── README_HIKYUU_DEMO.md           # 使用指南
└── HIKYUU_DEMO_SUMMARY.md          # 本文件
```

## 总结

本演示完整展示了增强的 HikyuuProvider 的功能：

✅ **多频率支持**：从 1 分钟到年线
✅ **高性能**：hikyuu 原生 KData 对象
✅ **易用性**：pandas DataFrame 格式
✅ **只读保护**：防止意外修改
✅ **完整示例**：10 个实际使用场景

演示代码可直接运行，适合学习和参考。
