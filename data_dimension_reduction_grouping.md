# QuantLab 数据降维过程中的指标分组与组内PK逻辑详解

## 概述

QuantLab的数据降维过程采用**分层分组PK策略**，首先按经济主题（theme）将特征分组，然后在每组内进行PK（Primary Key）选择代表性特征。本文档详细说明分组逻辑和PK选择机制。

## 特征分组体系

### 1. 主题分组 (Theme Grouping)

#### 1.1 七大经济主题

**1. valuation (估值主题)**
- **核心逻辑**: contrarian (反转)
- **交易理念**: 低估值买入，高估值卖出
- **代表指标**:
  - ERP (股债溢价) - 高值看多
  - PE/PB (市盈率/市净率) - 低值看多
  - 历史分位数 - 极端值反转

**2. trend (趋势主题)**
- **核心逻辑**: trend (趋势)
- **交易理念**: 跟随市场趋势
- **代表指标**:
  - MA120_Distance (相对均线距离)
  - 价格动量指标
  - 趋势强度指标

**3. sentiment (情绪主题)**
- **核心逻辑**: trend/contrarian 双重
- **交易理念**: 情绪过热时反转，正常时跟随
- **代表指标**:
  - Above_MA60_Ratio (站上均线比例)
  - limit_up_down_ratio (涨跌停比)
  - new_high_new_low_ratio (新高新低比)

**4. futures (期货主题)**
- **核心逻辑**: trend
- **交易理念**: 跟随主力资金动向
- **代表指标**:
  - MEMBER_POSITION_RATIO (会员多空比)
  - Basis (基差) - 反转逻辑
  - 持仓变化指标

**5. leverage (杠杆主题)**
- **核心逻辑**: contrarian
- **交易理念**: 高杠杆时风险，适度反转
- **代表指标**:
  - Margin_CircMV_Ratio (融资占比)
  - 两融交易活跃度
  - 券源紧张度

**6. option (期权主题)**
- **核心逻辑**: contrarian
- **交易理念**: 期权恐慌指数，逆向操作
- **代表指标**:
  - PCR_OI (持仓PCR)
  - PCR_Turnover (成交PCR)
  - 隐含波动率偏斜

**7. flow (资金流主题)**
- **核心逻辑**: trend
- **交易理念**: 跟随资金流向
- **代表指标**:
  - total_net_mf_amount (主力净流入)
  - ETF份额变化
  - 资金流Z分数

### 2. 特征自动分组逻辑

#### 2.1 模式匹配规则

```python
INDICATOR_GROUPS = {
    'valuation': {
        'patterns': ['ERP', 'PE', 'PB', 'valuation'],
    },
    'trend': {
        'patterns': ['MA120', 'MA60', 'MA50', 'Distance', 'Boll'],
    },
    'sentiment': {
        'patterns': ['Above_MA', 'breadth', 'limit_up', 'new_high'],
    },
    'futures': {
        'patterns': ['MEMBER_POSITION', 'Basis', 'futures'],
    },
    'leverage': {
        'patterns': ['Margin', 'margin', 'leverage'],
    },
}

def classify_feature_to_group(feature_name: str) -> str:
    """将特征分类到组"""
    for group_name, config in INDICATOR_GROUPS.items():
        for pattern in config['patterns']:
            if pattern.lower() in feature_name.lower():
                return group_name
    return 'other'
```

#### 2.2 自动标注机制

每个特征自动标注元数据：
```python
def annotate_feature_metadata(feature_name: str) -> dict:
    result = {
        'feature': feature_name,
        'theme': 'unknown',
        'logic': 'neutral',
        'direction': 'adaptive',
    }
    
    # 检测变换类型
    if 'ZScore' in core_name:
        result['transform'] = 'zscore'
    elif 'Percentile' in core_name:
        result['transform'] = 'percentile'
    
    # 匹配主题和逻辑
    for theme_key, theme_config in schema.items():
        for indicator_pattern, indicator_meta in indicators.items():
            if indicator_pattern in core_name:
                result['theme'] = theme_config.get('theme')
                result['logic'] = indicator_meta.get('logic')
                result['direction'] = indicator_meta.get('direction')
                return result
    
    return result
```

## 组内PK选择机制

### 1. 评分体系

#### 1.1 三维评分框架

**IC评分 (40%权重)**:
- 基于Spearman等级相关系数
- 归一化处理：`ic_score = min(|IC| / 0.30, 1.0)`
- 满分阈值：|IC| ≥ 0.30

**稳定性评分 (30%权重)**:
- 基于ICIR (Information Coefficient Information Ratio)
- ICIR = IC均值 / IC标准差
- 归一化处理：`stability_score = min(ICIR / 5.0, 1.0)`
- 满分阈值：ICIR ≥ 5.0

**显著性评分 (30%权重)**:
- 基于p值分层：
  - p ≤ 0.01: 1.0分 (强显著)
  - p ≤ 0.05: 0.7分 (一般显著)
  - p ≤ 0.10: 0.4分 (边缘显著)
  - p > 0.10: 0.0分 (不显著)

#### 1.2 复合评分公式

```
total_score = w_ic × ic_score + w_stability × stability_score + w_significance × significance_score

默认权重: w_ic=0.40, w_stability=0.30, w_significance=0.30
```

### 2. 组内排名与选择

#### 2.1 组内排序

```python
def _rank_within_groups(self):
    """计算组内排名"""
    groups = {}
    for score in self.scores:
        if score.theme not in groups:
            groups[score.theme] = []
        groups[score.theme].append(score)
    
    # 每组按总分倒序排名
    for theme, group in groups.items():
        sorted_group = sorted(group, key=lambda x: x.total_score, reverse=True)
        for i, score in enumerate(sorted_group):
            score.rank_in_group = i + 1
```

#### 2.2 Top-K选择策略

```python
def select_top_k(self, k=2, min_score=0.15):
    """每组选择Top-K"""
    selected = []
    for score in self.scores:
        if score.rank_in_group <= k and score.total_score >= min_score:
            score.selected = True
            selected.append(score.feature)
    
    return selected
```

### 3. PK选择流程

#### 3.1 完整流程图

```
原始特征 (146个)
    ↓ IC分析预处理
有效特征 (137个)
    ↓ OOS验证筛选
稳定特征 (28个)
    ↓ 组内评分排序
分组特征 (按theme分组)
    ↓ Top-K选择
最终特征 (2个/组 × 组数)
```

#### 3.2 实际执行示例

```python
# 1. IC分析
analyzer = ICAnalyzer(df, feature_cols, ['fwd_ret_1M'])
ic_results = analyzer.run()

# 2. OOS验证
validator = OOSValidator(df, effective_features, 'fwd_ret_1M')
oos_passed = validator.get_passed_features()

# 3. 组内PK
selector = FeatureSelector(ic_results, metadata)
selector.compute_scores('fwd_ret_1M')
selected = selector.select_top_k(k=2, min_score=0.15)
```

## 主题分组统计

### 1. 原始特征分布

基于实际运行结果：

| 主题 | 特征数量 | 占比 | 代表指标 |
|------|----------|------|----------|
| futures | 30 | 20.5% | MEMBER_POSITION_RATIO, Basis |
| valuation | 24 | 16.4% | ERP, PE, PB |
| option | 18 | 12.3% | PCR_OI, PCR_Turnover |
| sentiment | 16 | 11.0% | Above_MA60_Ratio, limit_up_down_ratio |
| leverage | 9 | 6.2% | Margin_CircMV_Ratio |
| trend | 9 | 6.2% | MA120_Distance |
| flow | 2 | 1.4% | total_net_mf_amount |
| unknown/other | 38 | 26.0% | 未分类特征 |

### 2. 最终选择结果

基于实验结果：

| 主题 | 选中特征 | IC均值 | 逻辑类型 |
|------|----------|--------|----------|
| leverage | monthly_margin_total_margin_balance | 0.4675 | contrarian |
| unknown | cross_leverage_diff_0 | 0.6192 | neutral |

## 评分配置详解

### 1. 权重配置

```yaml
scoring_config:
  weights:
    ic: 0.40          # IC均值权重
    stability: 0.30   # 稳定性权重
    significance: 0.30 # 显著性权重
```

### 2. 阈值配置

```yaml
thresholds:
  ic_max_score: 0.30      # IC达到此值得满分
  stability_max_score: 5.0 # 稳定性评分达到此值得满分
  p_value_strong: 0.01    # 强显著阈值
  p_value_weak: 0.05      # 一般显著阈值
  p_value_marginal: 0.10  # 边缘显著阈值
selection:
  min_score: 0.15         # 最低入选评分
  corr_threshold: 0.85    # 高相关去重阈值
  top_k_per_group: 2      # 每组最多选K个代表
```

## 组内PK的优势

### 1. 保持多样性

- **不同主题并存**: 确保估值、趋势、情绪等多维度覆盖
- **不同逻辑共存**: trend + contrarian 双重保障
- **避免单维度过拟合**: 单一主题特征过多可能导致共线性

### 2. 质量优先选择

- **统计显著性**: 优先选择IC显著的特征
- **时序稳定性**: 确保特征在不同时期表现稳定
- **OOS验证**: 样本外验证防止过度优化

### 3. 可解释性保持

- **主题标签**: 每个特征都有明确的经济学含义
- **逻辑标注**: 明确trend还是contrarian逻辑
- **方向指引**: 知道特征值大时应该做多还是做空

## 实际应用案例

### 案例1: 杠杆主题PK

```
原始特征 (leverage组):
- monthly_margin_total_margin_balance
- cross_leverage_diff_0
- Margin_CircMV_Ratio
- Margin_Turnover_Ratio

评分结果:
1. monthly_margin_total_margin_balance: score=0.85, rank=1 ✓
2. cross_leverage_diff_0: score=0.82, rank=2 ✓
3. Margin_CircMV_Ratio: score=0.45, rank=3
4. Margin_Turnover_Ratio: score=0.32, rank=4

选择: 前2名进入最终特征集
```

### 案例2: 多主题平衡

最终选择结果显示了多主题平衡：
- **leverage主题**: 1个特征 (融资余额)
- **unknown主题**: 1个特征 (跨组交互特征)

这种平衡确保了：
- 杠杆维度的风险控制
- 特征间的非线性交互关系

## 技术实现细节

### 1. FeatureSelector类核心方法

```python
class FeatureSelector:
    def compute_scores(self, target: str = 'fwd_ret_1M'):
        """计算评分"""
        for ic_result in self.ic_results:
            # IC评分
            ic_score = min(abs(ic_result.ic_mean) / 0.30, 1.0)
            
            # 稳定性评分
            stability_score = min(abs(ic_result.icir) / 5.0, 1.0)
            
            # 显著性评分
            if ic_result.p_value <= 0.01:
                significance_score = 1.0
            elif ic_result.p_value <= 0.05:
                significance_score = 0.7
            # ... 其他分层
            
            # 加权总分
            total_score = (0.4 * ic_score + 
                          0.3 * stability_score + 
                          0.3 * significance_score)
```

### 2. 组内排序逻辑

```python
def _rank_within_groups(self):
    """组内排名"""
    # 按theme分组
    groups = defaultdict(list)
    for score in self.scores:
        groups[score.theme].append(score)
    
    # 每组内部排序
    for theme, group_scores in groups.items():
        sorted_scores = sorted(group_scores, 
                             key=lambda x: x.total_score, 
                             reverse=True)
        for rank, score in enumerate(sorted_scores, 1):
            score.rank_in_group = rank
```

### 3. Top-K选择算法

```python
def select_top_k(self, k: int = 2, min_score: float = 0.15):
    """选择逻辑"""
    selected = []
    for score in self.scores:
        # 满足排名和分数条件
        if (score.rank_in_group <= k and 
            score.total_score >= min_score):
            score.selected = True
            selected.append(score.feature)
    
    return selected
```

## 总结

QuantLab的数据降维采用**主题分组 + 组内PK**的策略：

1. **主题分组**: 按经济学含义将特征分为7大主题
2. **元数据标注**: 自动标注每个特征的逻辑类型和使用方向
3. **质量评分**: 三维评分体系（IC/稳定性/显著性）
4. **组内PK**: 每组选择Top-K个高质量代表
5. **多样性保证**: 确保不同主题和逻辑的特征都被保留

这种设计既保证了特征的质量，又保持了策略的多样性和可解释性。
