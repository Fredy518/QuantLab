# Strategy Lab HKY 适度重构 - 完整规范

## 📋 规范概览

本规范定义了 `strategy_lab_hky` 的适度重构方案，通过建立清晰的分层架构、统一的接口规范和模块化的组织方式，解决当前的混乱问题。

### 核心目标

- ✅ 建立 7 层清晰的分层架构
- ✅ 统一配置管理、模型训练、评估验证等接口
- ✅ 模块化的实验框架（multi_index_timing、factor_combination）
- ✅ 充分的文档和示例
- ✅ 分阶段实施，风险可控

## 📚 文档结构

### 1. **requirements.md** - 需求文档
- 8 个需求，涵盖所有方面
- 每个需求包含用户故事和验收标准
- 遵循 EARS 和 INCOSE 规范

**何时阅读**：了解重构的目标和验收标准

### 2. **design.md** - 设计文档
- 7 层分层架构的详细设计
- 关键设计模式（ConfigManager、BaseTrainer、TrainerFactory 等）
- 21 个正确性属性
- 实现注意事项

**何时阅读**：理解系统架构和设计决策

### 3. **tasks.md** - 实施计划
- 13 个阶段，31 个任务
- 每个任务都有明确的目标、输入、输出
- 按照依赖关系排序，可以逐步执行

**何时阅读**：开始实施时，按照任务列表逐步执行

### 4. **RESTRUCTURING_SUMMARY.md** - 方案总结
- 问题诊断
- 解决方案概览
- 预期收益
- 实施建议

**何时阅读**：快速了解重构方案的全貌

### 5. **ARCHITECTURE_COMPARISON.md** - 架构对比
- 当前架构的问题
- 重构后架构的改进
- 详细的对比表格

**何时阅读**：理解重构前后的差异

### 6. **QUICK_REFERENCE.md** - 快速参考
- 一页纸总结
- 关键改进清单
- 文件迁移清单
- 时间表和风险

**何时阅读**：需要快速查阅时

### 7. **IMPLEMENTATION_NOTES.md** - 实现注意事项
- 工厂模式的正确实现方式
- BaseRunner 的配置参数处理
- 目录清理的分阶段策略
- CLI 调用路径的兼容性
- 常见陷阱和解决方案

**何时阅读**：开始编码前，避免常见陷阱

## 🚀 快速开始

### 第 1 步：理解架构

1. 阅读 `RESTRUCTURING_SUMMARY.md` 了解整体方案
2. 阅读 `ARCHITECTURE_COMPARISON.md` 理解改进
3. 阅读 `design.md` 的"Architecture"部分理解 7 层架构

### 第 2 步：准备实施

1. 阅读 `requirements.md` 理解验收标准
2. 阅读 `IMPLEMENTATION_NOTES.md` 避免常见陷阱
3. 准备开发环境和测试框架

### 第 3 步：按计划执行

1. 打开 `tasks.md`
2. 按照 Phase 1 开始执行任务
3. 每个 Phase 完成后进行 Checkpoint 验证
4. 遇到问题时参考 `IMPLEMENTATION_NOTES.md`

## 📊 关键数据

| 指标 | 数值 |
|------|------|
| 总阶段数 | 13 |
| 总任务数 | 31 |
| 核心任务 | 20 |
| 可选任务 | 11 |
| 预计时间 | 5-6 周 |
| 风险等级 | 低 |

## 🎯 7 层分层架构

```
Layer 7: Runner Layer
    ↓
Layer 6: Experiment Layer (multi_index_timing, factor_combination)
    ↓
Layer 5: Analysis Layer (performance, attribution, feature_evaluator)
    ↓
Layer 4: Validation Layer (metrics, validators, walk_forward)
    ↓
Layer 3: Model Layer (trainers, model_manager)
    ↓
Layer 2: Data Layer (feature_loader, feature_builder)
    ↓
Layer 1: Core Layer (config, logging, randomness)
```

## 🔑 关键改进

### 1. 统一的配置管理
```python
from strategy_lab_hky.core import ConfigManager

config = ConfigManager.load_config('configs/global.yaml')
validated = ConfigManager.validate_config(config, schema)
merged = ConfigManager.merge_configs(base, override)
```

### 2. 统一的模型训练
```python
from strategy_lab_hky.model import TrainerFactory

trainer = TrainerFactory.create_trainer('lightgbm', config)
result = trainer.train(X, y)
```

### 3. 统一的运行器
```python
from strategy_lab_hky.runner import RunnerFactory

runner = RunnerFactory.create_runner('multi_index_timing', config)
result = runner.run()
```

### 4. 统一的管道接口
```python
from strategy_lab_hky.experiment import MultiIndexTimingPipeline

pipeline = MultiIndexTimingPipeline(config)
results = pipeline.run()
```

## ⚠️ 重要注意事项

### 向后兼容性
- 所有旧的导入路径都通过 facade 保持兼容
- 旧的 CLI 调用方式仍然工作（但会显示 deprecation warning）
- 建议逐步迁移到新的导入路径

### 分阶段实施
- 不要一次性重构所有代码
- 按照 Phase 1-13 逐步实施
- 每个 Phase 完成后进行充分的测试

### 避免常见陷阱
- 工厂类中不要使用字符串映射，使用注册模式
- BaseRunner 的 `_load_config()` 要支持两种输入类型
- 删除目录时要保留 facade 文件
- 始终使用绝对导入，包含完整包名

## 📖 阅读顺序建议

### 对于项目经理
1. RESTRUCTURING_SUMMARY.md
2. QUICK_REFERENCE.md
3. tasks.md（了解时间表）

### 对于架构师
1. RESTRUCTURING_SUMMARY.md
2. design.md
3. ARCHITECTURE_COMPARISON.md

### 对于开发者
1. QUICK_REFERENCE.md
2. IMPLEMENTATION_NOTES.md
3. tasks.md（按顺序执行）
4. design.md（遇到问题时参考）

### 对于测试工程师
1. requirements.md（理解验收标准）
2. design.md（理解正确性属性）
3. tasks.md（了解测试任务）

## ✅ 验收标准

重构完成后，应满足以下标准：

- [ ] 所有测试通过（单元测试、集成测试、属性测试）
- [ ] 没有循环依赖
- [ ] 没有跨层依赖
- [ ] 所有导入都使用新的路径
- [ ] 新旧 CLI 调用方式都能工作
- [ ] 文档完整
- [ ] 示例代码可运行

## 🤝 支持

如果在实施过程中遇到问题：

1. 首先查看 `IMPLEMENTATION_NOTES.md` 的"常见陷阱"部分
2. 查看相关的 design.md 部分
3. 查看相关的 requirements.md 部分
4. 如果仍未解决，请记录问题并反馈

## 📝 版本历史

- **v1.0** (2025-12-09)：初始版本
  - 8 个需求
  - 7 层架构设计
  - 31 个实施任务
  - 7 个规范文档

## 📄 许可证

本规范文档遵循项目的许可证。

---

**准备好开始了吗？打开 `tasks.md` 开始执行 Phase 1！**

