# QuantLab - 量化实验室

一个综合的量化投资平台，支持市场监控指标计算、多指标择时策略开发和回测分析。

> 📖 **源码详解**：请参阅 [`SOURCE_CODE_GUIDE.md`](SOURCE_CODE_GUIDE.md) 获取完整的源码解析文档

---

## 📁 项目结构

```
QuantLab/
├── data_fetcher.py          # 核心数据获取模块（11个Fetcher方法）
├── database_reader.py       # PostgreSQL数据库连接管理
├── SOURCE_CODE_GUIDE.md     # 📖 源码解析文档
├── data_infra/              # 数据基础设施包
│   ├── connection.py        # 连接池管理
│   ├── cleaners/            # 数据清洗模块
│   ├── fetchers/            # 模块化Fetcher
│   ├── registry.py          # 统一数据访问层
│   └── pipeline.py          # 数据管道编排
├── data/                    # 输出目录
│   ├── monthly/             # 月度层指标
│   └── weekly/              # 周度层指标
├── strategy_lab_hky/        # 策略实验室
│   ├── components/          # EV/CN/SG/ST/MM组件
│   ├── strategies/          # 策略模块
│   └── validation/          # 验证框架
└── analysis/                # 分析脚本
```

---

## 🎯 核心功能

### 支持的指标

#### 月度层指标（战略仓位）

| 指标 | 文件 | 使用场景 |
|------|------|----------|
| **股权风险溢价 (ERP)** | `valuation.csv` | 核心指标，决定仓位上限 |
| **PE/PB历史分位数** | `valuation.csv` | 估值冷热判断 |
| **融资余额/流通市值** | `margin.csv` | 杠杆情绪与风险偏好 |
| **期权PCR分位数** | `pcr_monthly.csv` | 中长期期权情绪 |

#### 周度层指标（战术节奏）

| 指标 | 文件 | 使用场景 |
|------|------|----------|
| **MA50/60/90占比** | `market_breadth.csv` | 市场宽度恐慌/亢奋 |
| **涨跌停比** | `market_breadth.csv` | 短期情绪极端 |
| **主力资金净流入** | `money_flow.csv` | 趋势强化/弱化 |
| **股指期货基差** | `futures_basis.csv` | 避险/风险偏好 |
| **52周新高新低比** | `new_high_new_low_diff.csv` | 趋势健康度 |
| **布林带突破** | `index_boll_signals.csv` | 短期超买/超卖 |
| **MA120偏离度** | `index_ma120_distance.csv` | 中期过热/超跌 |
| **两融交易占比** | `margin_turnover_ratio.csv` | 杠杆情绪爆点 |
| **期货会员持仓** | `member_position_*.csv` | 聪明钱多空布局 |

### 支持的指数

- 沪深300 (000300.SH)
- 中证500 (000905.SH)
- 创业板指 (399006.SZ)

---

## 🚀 快速开始

### 环境要求

- Python 3.9+
- PostgreSQL 数据库
- 依赖包：pandas, numpy, psycopg2

### 安装

```bash
# 克隆项目
git clone https://github.com/your-repo/QuantLab.git
cd QuantLab

# 安装依赖
pip install pandas numpy psycopg2-binary PyYAML

# 配置数据库连接（修改 database_reader.py）
```

### 运行数据获取

```bash
# 获取所有指标
python data_fetcher.py

# 使用数据基础设施管道
python -c "from data_infra import DataPipeline; DataPipeline().run()"
```

### 输出文件

```
data/
├── monthly/
│   ├── valuation.csv      # PE/PB/ERP
│   ├── margin.csv         # 融资余额占比
│   └── pcr_monthly.csv    # 期权PCR
└── weekly/
    ├── market_breadth.csv # MA占比/涨跌停
    ├── money_flow.csv     # 主力资金
    ├── futures_basis.csv  # 期货基差
    └── ...
```

---

## 📊 指标计算说明

### 股权风险溢价 (ERP)

```
ERP = 1/PE - 10年国债收益率
```

- **ERP > 3%**：高仓区间（权益相对债券有吸引力）
- **ERP < 1%**：低仓区间（股市被抬得很贵）

### 融资余额 Z-Score

```
Z = (当前值 - 252日均值) / 252日标准差
```

- **Z > 2**：杠杆过热，减仓信号
- **Z < -1**：杠杆去化充分，可考虑加仓

### MA50占比

```
Above_MA50_Ratio = 站上MA50的股票数 / 总股票数
```

- **< 25%**：偏恐慌
- **< 12%**：地狱级恐慌，反弹概率大
- **> 80%**：偏亢奋，短期风险加大

> 📖 更多指标计算详解请参阅 [`SOURCE_CODE_GUIDE.md`](SOURCE_CODE_GUIDE.md)

---

## 🧪 策略实验室

`strategy_lab_hky/` 目录包含基于 hikyuu 设计理念的策略测试平台：

```python
from strategy_lab_hky.strategies.timing_strategy import TimingStrategy
from strategy_lab_hky.components.signals.sg_indicator import SG_ERP

# 创建 ERP 择时策略
signal = SG_ERP(buy_threshold=0.03, sell_threshold=0.01)
strategy = TimingStrategy(name='ERP策略', signal=signal)
```

详见 [`strategy_lab_hky/README.md`](strategy_lab_hky/README.md)

---

## 🔧 数据基础设施

`data_infra/` 包提供统一的数据访问层：

```python
from data_infra import DataRegistry, DataPipeline

# 使用数据注册表
registry = DataRegistry()
df = registry.get('valuation', start_date='2020-01-01')

# 运行数据管道
pipeline = DataPipeline()
results = pipeline.run()
```

特性：
- 连接池管理
- 数据验证与清洗
- 多频率数据对齐
- LRU 缓存
- 并行执行

---

## 📈 技术特点

### 性能优化

- **矩阵计算优化**：新高新低使用向量化操作
- **SQL 聚合**：MA60/MA90 占比在数据库层聚合
- **分批查询**：大数据表分批获取避免内存溢出
- **连接池复用**：避免频繁创建数据库连接

### 数据质量保证

- **去极值处理**：3σ Winsorize 方法
- **缺失值检测**：自动检测并警告高缺失率
- **无穷值检查**：防止除零等异常
- **数据一致性**：自动处理单位转换

### 扩展性

- **模块化设计**：易于添加新指标
- **配置化指数**：轻松添加新指数支持
- **插件式 Fetcher**：继承 BaseFetcher 即可扩展

---

## 📝 配置

### 数据库配置

修改 `database_reader.py`：

```python
def create_database_reader() -> DatabaseReader:
    return DatabaseReader(
        host="127.0.0.1",
        port=5432,
        user="postgres",
        password="your_password",
        database="alphadb"
    )
```

### 指数配置

修改 `data_fetcher.py` 中的 `indexes` 字典：

```python
self.indexes = {
    '000300.SH': 'HS300',
    '000905.SH': 'ZZ500',
    '399006.SZ': 'CYB',
    '000001.SH': 'SHINDEX'  # 添加新指数
}
```

---

## 🐛 故障排除

### 常见问题

1. **数据库连接失败**
   - 检查 PostgreSQL 服务是否运行
   - 验证连接参数
   - 确认防火墙设置

2. **指标计算结果为空**
   - 检查数据库中是否有数据
   - 确认时间范围设置
   - 查看日志中的警告信息

3. **内存不足**
   - 使用 SQL 聚合减少数据量
   - 分批处理大数据集
   - 增加系统交换空间

---

## 📚 相关文档

- [源码解析文档](SOURCE_CODE_GUIDE.md) - 完整的代码结构和计算逻辑详解
- [策略实验室文档](strategy_lab_hky/README.md) - 策略开发和回测指南
- [数据基础设施](data_infra/README.md) - 数据访问层使用说明

---

## 📄 许可证

本项目仅供学习和研究使用。
