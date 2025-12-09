# QuantLab - 量化实验室

一个综合的量化投资平台，支持市场监控指标计算、多指标择时策略开发和回测分析。

> 📖 **文档中心**：请访问 [`docs/`](docs/) 目录查看完整文档
> 
> 📚 **源码详解**：[`docs/SOURCE_CODE_GUIDE.md`](docs/SOURCE_CODE_GUIDE.md)

---

## 📁 项目结构

```
QuantLab/
├── docs/                    # 📖 文档中心
│   ├── README.md            # 文档索引
│   ├── SOURCE_CODE_GUIDE.md # 源码解析
│   ├── indicators/          # 指标相关文档
│   ├── data_infra/          # 数据基础设施文档
│   ├── strategy_lab/        # 策略框架文档
│   ├── validation/          # 验证报告
│   └── audits/              # 代码审计报告
├── data_infra/              # 数据基础设施包（v2.2.0）
│   ├── connection.py        # 连接池管理
│   ├── cleaners/            # 数据清洗与转换
│   ├── fetchers/            # 40+模块化Fetcher
│   ├── registry.py          # 统一数据访问层
│   └── pipeline.py          # 数据管道编排
├── data/                    # 输出目录
│   ├── monthly/             # 月度层指标（战略仓位）
│   └── weekly/              # 周度层指标（战术节奏）
├── strategy_lab_hky/        # 策略实验室
│   ├── components/          # EV/CN/SG/ST/MM组件
│   ├── strategies/          # 策略模块
│   ├── ml_models/           # ML模型管理
│   ├── validation/          # 验证框架
│   └── tests/               # 测试套件
├── validation_results/      # 验证结果
└── archive/                 # 历史归档文件
```

---

## 🎯 核心功能

### 支持的指标

#### 月度层指标（战略仓位）

| 指标 | 文件 | 使用场景 |
|------|------|----------|
| **股权风险溢价 (ERP)** | `valuation.csv` | 核心指标，决定仓位上限 |
| **PE/PB历史分位数** | `valuation.csv` | 估值冷热判断 |
| **指数加权PE/PB** | `index_fundamental.csv` | 加权估值指标 |
| **融资余额/流通市值** | `margin.csv` | 杠杆情绪与风险偏好 |
| **期权PCR分位数** | `pcr_monthly.csv` | 中长期期权情绪 |
| **指数ROE** | `index_roe.csv` | 盈利质量评估 |
| **指数PEG** | `index_peg.csv` | 成长相对估值 |

#### 周度层指标（战术节奏）

| 指标 | 文件 | 使用场景 |
|------|------|----------|
| **MA50/60/90占比** | `market_breadth.csv` | 市场宽度恐慌/亢奋 |
| **涨跌停比** | `market_breadth.csv` | 短期情绪极端 |
| **主力资金净流入** | `money_flow.csv` | 趋势强化/弱化（含大单/特大单） |
| **股指期货基差** | `futures_basis.csv` | 避险/风险偏好 |
| **52周新高新低比** | `new_high_new_low_diff.csv` | 趋势健康度 |
| **布林带突破** | `index_boll_signals.csv` | 短期超买/超卖 |
| **MA120偏离度** | `index_ma120_distance.csv` | 中期过热/超跌 |
| **两融交易占比** | `margin_turnover_ratio.csv` | 杠杆情绪爆点 |
| **期货会员持仓** | `member_position_*.csv` | 聪明钱多空布局 |
| **指数波动率** | `index_volatility.csv` | 风险度量 |
| **风格指数收益** | `style_index_return.csv` | 风格轮动信号 |
| **行业指数收益** | `industry_return.csv` | 行业轮动分析 |
| **ETF资金流** | `etf_flow.csv` | 机构资金动向 |
| **分析师预期修正** | `analyst_revision.csv` | 盈利预期变化 |
| **期权隐含波动率** | `option_iv.csv` | 市场恐慌情绪 |
| **期货持仓深化** | `futures_position_advanced.csv` | 席位集中度、主力散户分歧 |
| **横截面技术特征** | `market_technical.csv` | 动量、波动、价量背离 |
| **加速度特征** | `*_acceleration.csv` | 趋势拐点识别 |

### 支持的指数

#### 主要宽基指数
- 沪深300 (000300.SH)
- 中证500 (000905.SH)
- 中证1000 (000852.SH)
- 上证50 (000016.SH)
- 创业板指 (399006.SZ)

#### 风格指数
- 中证红利 (000922.CSI)
- 红利低波 (H30269.CSI)
- 300价值 (000919.CSI)
- 300成长 (000918.CSI)
- 中证质量 (931151.CSI)
- 中证1000低波 (931052.CSI)

#### 行业指数
- 申万一级行业指数 (31个)
- 主要ETF跟踪指数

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

# 配置数据库连接（修改 data_infra/connection.py）
```

### 运行数据获取

```bash
# 使用数据基础设施管道（推荐）
python -c "from data_infra import run_pipeline; run_pipeline()"

# 或分模块运行
python -c "from data_infra import run_pipeline; run_pipeline(names=['valuation', 'volatility', 'style'])"
```

### 输出文件

```
data/
├── monthly/
│   ├── valuation.csv          # PE/PB/ERP估值指标
│   ├── index_fundamental.csv  # 指数加权PE/PB
│   ├── margin.csv             # 融资余额占比
│   ├── pcr_monthly.csv        # 期权PCR
│   ├── index_roe.csv          # 指数ROE
│   └── index_peg.csv          # 指数PEG
└── weekly/
    ├── market_breadth.csv     # MA占比/涨跌停
    ├── money_flow.csv         # 主力资金
    ├── futures_basis.csv      # 期货基差
    ├── index_volatility.csv   # 指数波动率
    ├── style_index_return.csv # 风格指数收益
    ├── industry_return.csv    # 行业指数收益
    ├── etf_flow.csv          # ETF资金流
    ├── analyst_revision.csv  # 分析师预期修正
    ├── option_iv.csv         # 期权隐含波动率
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

## ✨ 新增功能 (v2.2.0)

### 波动率与风险指标

```python
from data_infra import DataRegistry

registry = DataRegistry()
vol_data = registry.get("volatility")

# 沪深300波动率指标
hs300_vol_20d = vol_data["HS300_波动率_20日"]
hs300_vol_60d = vol_data["HS300_波动率_60日"]

# 波动率风险溢价（VRP）
erp = registry.get("valuation")["HS300_ERP"]
vrp = hs300_vol_20d - (1 / hs300_vol_20d)  # 近似计算
```

### 风格指数分析

```python
style_data = registry.get("style")

# 规模风格
large_cap = style_data["HS300_收益"]      # 大盘
small_cap = style_data["ZZ1000_收益"]     # 小盘

# 价值vs成长
value_index = style_data["HS300_价值收益"]
growth_index = style_data["HS300_成长收益"]
value_premium = value_index - growth_index

# 红利与低波
div_index = style_data["中证红利收益"]
low_vol = style_data["红利低波100收益"]
```

### 行业指数分析

```python
industry_data = registry.get("industry_return")

# 核心行业跟踪
banking = industry_data["银行"]
tech = industry_data["计算机"]
medicine = industry_data["医药生物"]

# 行业集中度
industry_concentration = (industry_data.std(axis=1) / industry_data.mean(axis=1))
```

### ETF资金流分析

```python
etf_data = registry.get("etf_flow")

# 宽基ETF资金流
hs300_etf = etf_data["ETF_HS300_资金流"]
zz500_etf = etf_data["ETF_ZZ500_资金流"]

# 行业主题ETF
bank_etf = etf_data["ETF_BANK_资金流"]
tech_etf = etf_data["ETF_TECH_资金流"]
```

### 分析师预期分析

```python
analyst_data = registry.get("analyst_expectation")

# EPS修正方向
eps_upgrade_ratio = analyst_data["EPS_上调下调_比率"]

# 评级变化
rating_upgrades = analyst_data["评级_上调_家数"]
rating_downgrades = analyst_data["评级_下调_家数"]
```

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

## 🔧 数据基础设施 (v2.5.0)

`data_infra/` 包提供统一的数据访问层，支持 **58个模块化数据获取器**：

```python
from data_infra import DataRegistry, run_pipeline

# 获取单个数据集
registry = DataRegistry()
valuation_df = registry.get('valuation')
volatility_df = registry.get('volatility')

# 获取特定指标
pe_indicator = registry.get_indicator("HS300_PE_Percentile_10Y")
vol_indicator = registry.get_indicator("HS300_波动率_20日")

# 运行完整数据管道
results = run_pipeline()

# 或运行特定模块
results = run_pipeline(names=['valuation', 'volatility', 'style', 'industry_return'])
```

特性：
- 🔹 **58个模块化Fetcher**：覆盖估值、波动率、风格、行业、ETF、分析师、期货持仓深化、横截面技术、加速度特征、龙虎榜、大宗交易、股东增减持等维度
- 🔹 **统一数据访问**：DataRegistry提供一致的数据获取接口
- 🔹 **连接池管理**：高效的数据库连接复用
- 🔹 **数据验证与清洗**：内置质量检查和标准化处理
- 🔹 **多频率数据对齐**：自动处理月度/周度数据同步
- 🔹 **LRU缓存**：智能数据缓存提升性能
- 🔹 **并行执行**：支持多进程加速数据获取

详见 [`data_infra/README.md`](data_infra/README.md)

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

- **模块化设计**：20个独立Fetcher，支持灵活组合
- **配置化指数**：轻松添加新指数和风格因子
- **插件式架构**：继承 BaseFetcher 快速扩展新指标
- **统一接口**：DataRegistry提供一致的数据访问体验
- **管道编排**：DataPipeline支持自定义执行流程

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

修改 `data_infra/fetchers/` 中相应的 Fetcher 配置：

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
