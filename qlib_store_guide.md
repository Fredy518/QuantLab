# qlib_store 构建和使用指南

## 当前状态

根据测试，**qlib_store 之前是空的**，现在已经成功构建完成！

## 构建结果

```
qlib_store 路径: E:\QuantLab\data\derived\qlib_store
[OK] qlib_store 目录已存在

生成的文件结构:
qlib_store/store_20251216_150239/
├── calendar.txt (2440 bytes)      # 交易日历
├── instruments.txt (50 bytes)     # 证券列表
├── qlib_store_meta.json (926 bytes) # 元数据
└── features/                      # 特征数据
    ├── 20241216/                  # 按日期组织
    │   ├── SH600000.csv
    │   ├── SH600036.csv
    │   ├── SZ000001.csv
    │   ├── SZ000002.csv
    │   └── SZ000858.csv
    └── ... (后续日期)
```

## 如何构建 qlib_store

### 方法1：使用提供的脚本

```bash
cd E:\QuantLab
python build_qlib_store_example.py
```

### 方法2：手动构建

```python
from quantlab.engines.backtest.qlib_adapter.store_builder import QlibStoreBuilder
from datetime import datetime

# 创建构建器
builder = QlibStoreBuilder()

# 构建 qlib_store
meta_path = builder.build(
    instruments=['000001.SZ', '600000.SH', '000002.SZ', '600036.SH', '000858.SZ'],
    start_date=datetime(2024, 12, 16),
    end_date=datetime(2025, 12, 16),
    fields=['open', 'high', 'low', 'close', 'volume', 'amount']
)

print(f"qlib_store 构建完成: {meta_path}")
```

## 如何使用 qlib_store

### 在 Alpha158Provider 中使用

```python
from quantlab.alphas.qlib_alpha158 import Alpha158Provider

# 方法1：自动构建（如果不存在）
provider = Alpha158Provider(auto_build_store=True)

# 方法2：使用现有 qlib_store
provider = Alpha158Provider(
    qlib_store_path="data/derived/qlib_store"
)
```

### 直接使用 Qlib LocalProvider

```python
from qlib.data import LocalProvider

# 使用构建的 qlib_store
store_path = "E:/QuantLab/data/derived/qlib_store/store_20251216_150239"
provider = LocalProvider(uri=store_path)

# 获取数据
features = provider.features(
    instruments=['SZ000001', 'SH600000'],  # 注意：qlib格式的代码
    fields=['$open', '$close', '$volume'],
    start_time='2024-12-16',
    end_time='2025-12-16'
)
```

## 配置参数说明

### 构建参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `instruments` | 证券代码列表（alphadb格式） | 必需 |
| `start_date` | 开始日期 | 必需 |
| `end_date` | 结束日期 | 必需 |
| `fields` | 数据字段 | `['open', 'high', 'low', 'close', 'volume', 'amount']` |
| `freq` | 频率 | `'day'` |

### 示例证券代码

```python
instruments = [
    '000001.SZ',  # 平安银行
    '600000.SH',  # 浦发银行
    '000002.SZ',  # 万科A
    '600036.SH',  # 招商银行
    '000858.SZ',  # 五粮液
]
```

## 注意事项

1. **数据库连接**：确保 alphadb 数据库可访问
2. **证券代码格式**：输入使用 alphadb 格式（000001.SZ），输出为 qlib 格式（SZ000001）
3. **时间范围**：建议选择有交易数据的日期范围
4. **存储空间**：大量数据时注意磁盘空间
5. **版本管理**：每次构建会生成新的时间戳目录

## 故障排除

### 常见错误

1. **数据库连接失败**
   ```
   检查 alphadb 配置和网络连接
   ```

2. **证券代码不存在**
   ```
   确认代码格式：000001.SZ (深市), 600000.SH (沪市)
   ```

3. **权限问题**
   ```
   检查数据库访问权限
   ```

4. **目录不存在**
   ```
   qlib_store 会自动创建必要的目录
   ```

## 性能对比

| 特性 | 快速模式 | qlib_store（冻结模式） |
|------|----------|----------------------|
| 初始化时间 | 快 | 慢（需要物化） |
| 查询性能 | 低 | 高 |
| 灵活性 | 高 | 低（预定义数据） |
| 可复现性 | 中 | 高 |
| 适用场景 | 开发调试 | 大规模回测 |

## 下一步

qlib_store 现在已经准备就绪，可以用于：
- Alpha158 因子计算
- 大规模回测实验
- 策略性能评估
- 论文结果复现