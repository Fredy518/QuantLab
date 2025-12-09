# 配置更新总结

## 🔍 问题诊断

**根本原因**：只有 `PCR_OI_Weekly` 配置了 `thresholds` 和 `positions` 参数，其他所有指标仍然使用旧的二元信号逻辑（`buy_threshold`/`sell_threshold`），而不是多阈值仓位管理。

这导致：
- 其他指标使用简单的二元信号（全进全出）
- 采用多阈值渐进式仓位管理
- 两种逻辑完全不同，导致回测结果差异巨大

## ✅ 已更新的配置

### 月度指标
1. **ERP_HS300**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
2. **ERP_ZZ500**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
3. **ERP_CYB**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
4. **Margin_Ratio**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.3, 0.5, 0.6, 0.8]`
5. **PCR_OI_Monthly**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.8, 0.6, 0.4, 0.3]`

### 周度指标
6. **MA50_Ratio**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.3, 0.5, 0.6, 0.8]`
7. **MA60_Ratio**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.3, 0.5, 0.6, 0.8]`
8. **MA90_Ratio**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.3, 0.5, 0.6, 0.8]`
9. **LimitUpDown_Ratio**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.3, 0.5, 0.6, 0.8]`
10. **MoneyFlow_Weekly**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
11. **MarginTurnover_Ratio**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.3, 0.5, 0.6, 0.8]`
12. **PCR_OI_Weekly**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.8, 0.6, 0.4, 0.3]` ✅ (已配置)
13. **PCR_Turnover_Weekly**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.8, 0.6, 0.4, 0.3]`
14. **IF_Basis**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
15. **IC_Basis**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
16. **IM_Basis**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
17. **IF_MemberPos_NetLong**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
18. **IF_MemberPos_NetChg**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
19. **IF_MemberPos_Ratio**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
20. **MA120_Distance_HS300**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.3, 0.5, 0.6, 0.8]`
21. **MA120_Distance_ZZ500**: `thresholds=[1.5, 0.5, -0.5]`, `positions=[0.3, 0.5, 0.6, 0.8]`
22. **NewHighLow_Diff**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
23. **NewHighLow_Ratio**: `thresholds=[1.0, 0.0, -1.0]`, `positions=[0.8, 0.6, 0.4, 0.2]`
24. **Boll_Upper_HS300**: `thresholds=[10, 5, 2]`, `positions=[0.2, 0.4, 0.6, 0.8]`
25. **Boll_Lower_HS300**: `thresholds=[10, 5, 2]`, `positions=[0.8, 0.6, 0.4, 0.2]`
26. **Boll_Upper_ZZ500**: `thresholds=[10, 5, 2]`, `positions=[0.2, 0.4, 0.6, 0.8]`
27. **Boll_Lower_ZZ500**: `thresholds=[10, 5, 2]`, `positions=[0.8, 0.6, 0.4, 0.2]`
28. **Boll_Upper_CYB**: `thresholds=[10, 5, 2]`, `positions=[0.2, 0.4, 0.6, 0.8]`
29. **Boll_Lower_CYB**: `thresholds=[10, 5, 2]`, `positions=[0.8, 0.6, 0.4, 0.2]`

## 📝 说明

所有配置现在都使用 `thresholds` 和 `positions` 参数，采用标准的多阈值仓位管理方式。这将确保：

1. **多阈值渐进式仓位管理**：根据指标值落在不同区间，使用不同的目标仓位
2. **逻辑一致性**：统一的仓位管理策略
3. **预期结果**：所有指标的回测结果稳定且可重现

## 🎯 下一步

请重新运行回归测试：

```bash
pytest strategy_lab_hky/tests/ -v
```

预期所有指标的回测结果应该稳定且可重现。

---

*文档生成时间: 2025-11-27*

