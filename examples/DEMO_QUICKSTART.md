# HikyuuProvider 分钟级行情演示 - 快速开始

## 5 分钟快速开始

### 1. 安装依赖
```bash
pip install hikyuu pandas jupyter
```

### 2. 配置 hikyuu store 路径
```bash
# Windows
set HIKYUU_DATA_DIR=E:/stock

# Linux/Mac
export HIKYUU_DATA_DIR=/path/to/hikyuu/store
```

### 3. 启动 Jupyter
```bash
jupyter notebook examples/hikyuu_provider_demo.ipynb
```

### 4. 运行演示
在 Jupyter 中按 `Shift+Enter` 逐个运行单元格。

## 核心代码片段

### 初始化
```python
from quantlab.data.providers import HikyuuProvider
from datetime import datetime

provider = HikyuuProvider()
```

### 获取日线数据
```python
kdata = provider.get_kdata(
    "000001.SZ",
    datetime(2023, 1, 1),
    datetime(2023, 12, 31),
    ktype="DAY"
)
print(f"获取 {len(kdata)} 条日线数据")
```

### 获取分钟级数据（新功能）
```python
# 5 分钟线
df_5min = provider.get_bars_as_dataframe(
    ["000001.SZ"],
    datetime(2023, 1, 1),
    datetime(2023, 12, 31),
    frequency="5m"
)
print(f"获取 {len(df_5min)} 条 5 分钟线数据")
```

### 数据分析
```python
# 计算收益率
df_5min['returns'] = df_5min['close'].pct_change()

# 统计
print(f"平均收益率: {df_5min['returns'].mean():.4f}")
print(f"标准差: {df_5min['returns'].std():.4f}")
```

## 支持的 K 线类型

| 类型 | 描述 | 频率 |
|------|------|------|
| MIN | 1 分钟线 | 分钟级 |
| MIN5 | 5 分钟线 | 分钟级 |
| MIN15 | 15 分钟线 | 分钟级 |
| MIN30 | 30 分钟线 | 分钟级 |
| MIN60 | 60 分钟线 | 分钟级 |
| HOUR | 小时线 | 分钟级 |
| DAY | 日线 | 日线级 |
| WEEK | 周线 | 日线级 |
| MONTH | 月线 | 日线级 |

## 常见问题

**Q: 演示中使用的股票代码是什么？**
A: 000001.SZ（平安银行）、600000.SH（浦发银行）、000858.SZ（五粮液）

**Q: 如果没有这些股票的数据怎么办？**
A: 修改代码中的股票代码为你的 hikyuu store 中存在的股票。

**Q: 演示需要多长时间运行？**
A: 通常 5-10 分钟，取决于数据量和系统性能。

**Q: 如何处理 ImportError？**
A: 确保已安装 hikyuu：`pip install hikyuu`

## 演示文件

- **hikyuu_provider_demo.ipynb** - 完整的交互式演示（20+ 个单元格）
- **README_HIKYUU_DEMO.md** - 详细使用指南
- **HIKYUU_DEMO_SUMMARY.md** - 功能总结

## 下一步

1. 运行演示 notebook
2. 修改代码尝试不同的股票和时间范围
3. 参考 README_HIKYUU_DEMO.md 了解更多功能
4. 查看 HikyuuProvider 源代码了解 API 细节

## 相关资源

- [HikyuuProvider 源代码](../src/quantlab/data/providers/hikyuu.py)
- [QuantLab 数据访问文档](../docs/data_access.md)
- [hikyuu 官方文档](https://github.com/fasiondog/hikyuu)
- [pandas 教程](https://pandas.pydata.org/docs/)

---

**提示**：如果遇到问题，请检查：
1. ✓ hikyuu 是否已安装
2. ✓ hikyuu store 路径是否正确
3. ✓ store 中是否有演示中使用的股票数据
4. ✓ Python 版本是否为 3.8+
