# HikyuuProvider 演示

本目录包含 HikyuuProvider 的完整演示 Jupyter notebook。

## 文件说明

- **hikyuu_provider_demo.ipynb** - 完整的演示 notebook，包含 10 个示例

## 功能演示

### 1. 初始化 HikyuuProvider
演示如何初始化 HikyuuProvider，包括路径配置和错误处理。

### 2. 获取交易日历
演示如何获取指定日期范围内的交易日列表。

### 3. 获取日线数据
演示如何获取日线 K 线数据（hikyuu 原生 KData 对象）。

### 4. 获取分钟级数据（新功能）
演示如何获取 5 分钟线数据，展示新增的分钟级数据支持。

### 5. 获取分钟级数据为 DataFrame
演示如何将分钟级数据转换为 pandas DataFrame，便于分析。

### 6. 获取多个股票的日线数据
演示如何批量获取多个股票的数据。

### 7. 支持的 K 线类型
列出所有支持的 K 线类型及其数据量。

### 8. 数据分析示例：计算日线收益率
演示如何基于日线数据计算收益率统计。

### 9. 高频数据分析示例：5 分钟线的成交量分析
演示如何分析分钟级数据的成交量特征。

### 10. 性能对比
对比 hikyuu 原生 KData 和 DataFrame 的性能差异。

## 前置条件

### 1. 安装依赖

```bash
# 安装 hikyuu
pip install hikyuu

# 安装其他依赖
pip install pandas jupyter
```

### 2. 配置 hikyuu store 路径

有三种方式配置 hikyuu store 路径：

**方式 1：环境变量（推荐）**
```bash
# Windows
set HIKYUU_DATA_DIR=PATH_TO_HIKYUU_STORE

# Linux/Mac
export HIKYUU_DATA_DIR=/path/to/hikyuu/store
```

**方式 2：在代码中指定**
```python
from quantlab.data.providers import HikyuuProvider

provider = HikyuuProvider(store_path="/path/to/hikyuu/store")
```

**注意：不提供默认路径**

为避免误配置，若未传入 `store_path` 且未设置 `HIKYUU_DATA_DIR`，`HikyuuProvider()` 会抛出 `ValueError`。

### 3. 确保 hikyuu store 中有数据

演示中使用的股票代码：
- `000001.SZ` - 平安银行
- `600000.SH` - 浦发银行
- `000858.SZ` - 五粮液

如果 store 中没有这些数据，请修改代码中的股票代码。

## 运行演示

### 方式 1：使用 Jupyter Lab

```bash
jupyter lab examples/hikyuu_provider_demo.ipynb
```

### 方式 2：使用 Jupyter Notebook

```bash
jupyter notebook examples/hikyuu_provider_demo.ipynb
```

### 方式 3：在 Python 中运行

```python
import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

# 读取 notebook
with open('examples/hikyuu_provider_demo.ipynb') as f:
    nb = nbformat.read(f, as_version=4)

# 执行 notebook
ep = ExecutePreprocessor(timeout=600)
ep.preprocess(nb, {'metadata': {'path': 'examples'}})
```

## 主要特性演示

### 多频率数据支持

演示支持的 K 线类型：

| 类型 | 描述 | 适用场景 |
|------|------|---------|
| MIN5 | 5 分钟线 | 日内交易 |
| MIN15 | 15 分钟线 | 日内交易 |
| MIN30 | 30 分钟线 | 日内交易 |
| MIN60 | 60 分钟线（`60m` / `1h`） | 日内交易 |
| DAY | 日线 | 中期策略 |
| WEEK | 周线 | 长期策略 |
| MONTH | 月线 | 长期策略 |

### 数据格式

**hikyuu 原生 KData**
- 优点：性能最优，适合回测
- 缺点：需要了解 hikyuu API
- 使用场景：高频回测、实时交易

**pandas DataFrame**
- 优点：易用，便于分析
- 缺点：转换有开销
- 使用场景：数据分析、研究探索

### 只读保护

演示 HikyuuProvider 的只读保护机制：
- 检查 store 路径是否可读
- 发出警告如果路径可写
- 防止意外修改 hikyuu store

## 常见问题

### Q: 如何处理数据缺失？

A: 使用 pandas 的数据处理方法：

```python
# 删除缺失值
df = df.dropna()

# 填充缺失值
df = df.fillna(method='ffill')  # 向前填充
df = df.fillna(method='bfill')  # 向后填充
```

### Q: 如何进行多股票对比分析？

A: 使用 MultiIndex DataFrame：

```python
df = provider.get_bars_as_dataframe(
    ["000001.SZ", "600000.SH"],
    start_date,
    end_date
)

# 按股票分组
for symbol in df.index.get_level_values('symbol').unique():
    symbol_data = df.loc[symbol]
    print(f"{symbol}: {len(symbol_data)} 条数据")
```

### Q: 如何计算技术指标？

A: 使用 pandas 或 talib：

```python
# 简单移动平均
df['MA20'] = df['close'].rolling(window=20).mean()

# 相对强弱指数（需要 talib）
import talib
df['RSI'] = talib.RSI(df['close'].values, timeperiod=14)
```

### Q: 如何进行回测？

A: 使用 hikyuu 原生 KData 进行高效回测：

```python
kdata = provider.get_kdata(
    "000001.SZ",
    start_date,
    end_date,
    ktype="DAY"
)

# 遍历 K 线进行回测
for i in range(len(kdata)):
    record = kdata[i]
    # 策略逻辑
    ...
```

## 性能建议

1. **回测场景**：使用 `get_kdata()` 获取 hikyuu 原生 KData
   - 性能最优
   - 适合大规模回测

2. **研究分析**：使用 `get_bars_as_dataframe()` 获取 DataFrame
   - 易于分析
   - 适合数据探索

3. **批量数据**：一次性获取所有需要的数据
   - 避免重复调用
   - 减少 I/O 开销

4. **缓存策略**：将获取的数据缓存到本地
   - 加快后续访问
   - 减少 hikyuu store 压力

## 扩展阅读

- [HikyuuProvider API 文档](../src/quantlab/data/providers/hikyuu.py)
- [hikyuu 官方文档](https://github.com/fasiondog/hikyuu)
- [pandas 数据分析教程](https://pandas.pydata.org/docs/)
- [QuantLab 数据访问指南](../docs/data_infra/README.md)

## 反馈和改进

如有问题或建议，欢迎提交 issue 或 pull request。

## 许可证

本演示代码遵循 QuantLab 项目的许可证。
