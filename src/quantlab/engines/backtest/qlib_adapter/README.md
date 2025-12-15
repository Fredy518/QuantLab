# qlib 适配器

为 qlib 回测引擎提供数据访问接口。

## 概述

qlib 适配器提供两种数据访问模式：

### 1. 快速模式 (QlibPostgresProvider)

**特点：**
- 直连 alphadb，实时获取数据
- 灵活性高，适合小规模试错和调参
- 性能较低，不适合大规模回测

**适用场景：**
- 策略开发和调试
- 参数优化和敏感性分析
- 快速验证想法

**使用示例：**

```python
from quantlab.engines.backtest.qlib_adapter import QlibPostgresProvider

# 创建提供者
provider = QlibPostgresProvider()

# 获取交易日历
calendar = provider.calendar(
    start_time='2023-01-01',
    end_time='2023-12-31',
    freq='day'
)

# 获取特征数据
features = provider.features(
    instruments=['000001.SZ', '600000.SH'],
    fields=['$open', '$close', '$volume'],
    start_time='2023-01-01',
    end_time='2023-12-31',
    freq='day'
)
```

### 2. 冻结模式 (QlibStoreBuilder)

**特点：**
- 从 alphadb 物化生成 qlib LocalProvider 数据集
- 高性能，适合大规模回测
- 可复现，支持版本管理

**适用场景：**
- 大规模回测和参数扫描
- 论文复现和结果验证
- 生产环境部署

**使用示例：**

```python
from quantlab.engines.backtest.qlib_adapter.store_builder import QlibStoreBuilder

# 创建构建器
builder = QlibStoreBuilder()

# 构建 qlib store
meta_path = builder.build(
    instruments=['000001.SZ', '600000.SH'],
    start_date=datetime(2023, 1, 1),
    end_date=datetime(2023, 12, 31),
    fields=['open', 'high', 'low', 'close', 'volume'],
    freq='day'
)

# 使用生成的 store
from qlib.data import LocalProvider
store_path = meta_path.parent
provider = LocalProvider(uri=str(store_path))
```

## 支持的字段

快速模式支持以下 qlib 格式的字段：

| qlib 字段 | alphadb 字段 | 说明 |
|----------|-------------|------|
| `$open` | `open` | 开盘价 |
| `$high` | `high` | 最高价 |
| `$low` | `low` | 最低价 |
| `$close` | `close` | 收盘价 |
| `$volume` | `volume` | 成交量 |
| `$amount` | `amount` | 成交额 |

## 数据格式

### 日历数据

返回 `List[pd.Timestamp]`，表示交易日期列表。

```python
calendar = provider.calendar(
    start_time='2023-01-01',
    end_time='2023-12-31'
)
# [Timestamp('2023-01-02 00:00:00'), Timestamp('2023-01-03 00:00:00'), ...]
```

### 特征数据

返回 MultiIndex DataFrame，索引为 `(date, instrument)`。

```python
features = provider.features(
    instruments=['000001.SZ', '600000.SH'],
    fields=['$open', '$close']
)

# 数据结构：
#                          $open  $close
# date       instrument
# 2023-01-02 000001.SZ    10.50   10.60
#            600000.SH    15.20   15.30
# 2023-01-03 000001.SZ    10.60   10.70
#            600000.SH    15.30   15.40
```

## 日期格式

支持多种日期格式：

```python
# 字符串格式 (YYYY-MM-DD)
provider.calendar(start_time='2023-01-01', end_time='2023-12-31')

# 字符串格式 (YYYY-MM-DD HH:MM:SS)
provider.calendar(start_time='2023-01-01 09:30:00', end_time='2023-12-31 15:00:00')

# datetime 对象
from datetime import datetime
provider.calendar(
    start_time=datetime(2023, 1, 1),
    end_time=datetime(2023, 12, 31)
)
```

## 限制和注意事项

### 快速模式限制

1. **仅支持日度频率**
   - 不支持周度、月度等其他频率
   - 如需其他频率，请使用冻结模式

2. **不支持 instruments 接口**
   - 快速模式无法列出所有可用证券
   - 需要手动指定证券代码

3. **性能较低**
   - 每次查询都需要访问数据库
   - 不适合大规模回测

### 数据质量

1. **缺失数据处理**
   - 缺失数据会被填充为 NaN
   - 需要在后续处理中进行处理

2. **数据口径**
   - 快速模式返回的是基础 OHLCV 数据
   - 不包含预计算的技术指标
   - 复权逻辑应在 data_infra 层统一处理

## 错误处理

### 常见错误

```python
# 错误 1: 不支持的频率
try:
    provider.calendar(
        start_time='2023-01-01',
        end_time='2023-12-31',
        freq='week'  # 不支持
    )
except ValueError as e:
    print(f"错误: {e}")

# 错误 2: 缺失日期参数
try:
    provider.features(
        instruments='000001.SZ',
        fields=['$open', '$close'],
        start_time=None,  # 缺失
        end_time='2023-12-31'
    )
except ValueError as e:
    print(f"错误: {e}")

# 错误 3: 不支持的接口
try:
    provider.instruments()  # 快速模式不支持
except NotImplementedError as e:
    print(f"错误: {e}")
```

## 与冻结模式的对比

| 特性 | 快速模式 | 冻结模式 |
|------|---------|---------|
| 数据源 | alphadb | qlib LocalProvider |
| 初始化时间 | 快速 | 较慢（需要物化） |
| 查询性能 | 低 | 高 |
| 灵活性 | 高 | 低 |
| 可复现性 | 中 | 高 |
| 适用场景 | 试错、调参 | 大规模回测、生产 |

## 集成测试

运行集成测试：

```bash
pytest tests/test_qlib_postgres_provider.py -v -m integration
```

## 相关文档

- [需求文档](../../../../../.kiro/specs/quantlab-research-workspace/requirements.md) - 需求 2.1
- [设计文档](../../../../../.kiro/specs/quantlab-research-workspace/design.md) - qlib 适配器设计
- [PostgresRawProvider](../../../data/providers/postgres.py) - 底层数据提供者
