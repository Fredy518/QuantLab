"""
生成对比测试报告

从测试结果生成详细的对比分析报告
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))


def generate_report():
    """生成对比报告"""
    
    results_path = PROJECT_ROOT / 'validation_results' / 'platform_comparison_results.csv'
    if not results_path.exists():
        print(f"Error: Results file not found at {results_path}")
        return
    
    df = pd.read_csv(results_path)
    
    if df.empty:
        print("Error: No comparison data available")
        return
    
    # 过滤出有对比数据的行
    comparison_df = df[df['bt_total_return_pct'].notna()].copy()
    
    if comparison_df.empty:
        print("Warning: No comparison data available")
        return
    
    # 生成统计报告
    report_lines = []
    report_lines.append("# 平台对比测试完整报告\n")
    report_lines.append("## 测试概览\n")
    report_lines.append(f"- 总测试指标数: {len(df)}")
    report_lines.append(f"- 成功对比指标数: {len(comparison_df)}")
    report_lines.append(f"- 仅 HKY 结果数: {len(df) - len(comparison_df)}\n")
    
    # 统计指标
    report_lines.append("## 统计摘要\n")
    
    # 收益对比
    return_diff = comparison_df['return_diff_pct']
    report_lines.append("### 收益差异统计\n")
    report_lines.append(f"- 平均差异: {return_diff.mean():.2f}%")
    report_lines.append(f"- 中位数差异: {return_diff.median():.2f}%")
    report_lines.append(f"- 标准差: {return_diff.std():.2f}%")
    report_lines.append(f"- 最小差异: {return_diff.min():.2f}%")
    report_lines.append(f"- 最大差异: {return_diff.max():.2f}%")
    
    # 计算接近度（差异 < 5% 的指标数）
    close_matches = (abs(return_diff) < 5).sum()
    report_lines.append(f"- 差异 < 5% 的指标数: {close_matches} ({close_matches/len(comparison_df)*100:.1f}%)\n")
    
    # Sharpe 对比
    sharpe_diff = comparison_df['sharpe_diff'].dropna()
    if len(sharpe_diff) > 0:
        report_lines.append("### Sharpe 比率差异统计\n")
        report_lines.append(f"- 平均差异: {sharpe_diff.mean():.3f}")
        report_lines.append(f"- 中位数差异: {sharpe_diff.median():.3f}")
        report_lines.append(f"- 标准差: {sharpe_diff.std():.3f}\n")
    
    # 回撤对比
    dd_diff = comparison_df['dd_diff_pct'].dropna()
    if len(dd_diff) > 0:
        report_lines.append("### 最大回撤差异统计\n")
        report_lines.append(f"- 平均差异: {dd_diff.mean():.2f}%")
        report_lines.append(f"- 中位数差异: {dd_diff.median():.2f}%")
        report_lines.append(f"- 标准差: {dd_diff.std():.2f}%\n")
    
    # 详细对比表
    report_lines.append("## 详细对比结果\n")
    report_lines.append("| 指标 | HKY 总收益 | BT 总收益 | 差异 | HKY Sharpe | BT Sharpe | HKY 回撤 | BT 回撤 | HKY 交易 | BT 交易 |\n")
    report_lines.append("|------|-----------|----------|------|-----------|----------|---------|---------|---------|---------|\n")
    
    for _, row in comparison_df.iterrows():
        report_lines.append(
            f"| {row['indicator']} | "
            f"{row['total_return_pct']:.2f}% | "
            f"{row['bt_total_return_pct']:.2f}% | "
            f"{row['return_diff_pct']:.2f}% | "
            f"{row['sharpe_ratio']:.3f} | "
            f"{row['bt_sharpe_ratio']:.3f} | "
            f"{row['max_drawdown_pct']:.2f}% | "
            f"{row['bt_max_drawdown_pct']:.2f}% | "
            f"{row['total_trades']} | "
            f"{row['bt_total_trades']} |\n"
        )
    
    # 最佳/最差匹配
    report_lines.append("\n## 最佳匹配指标（差异 < 5%）\n")
    best_matches = comparison_df[abs(comparison_df['return_diff_pct']) < 5].sort_values('return_diff_pct', key=abs)
    for _, row in best_matches.head(10).iterrows():
        report_lines.append(f"- **{row['indicator']}**: 差异 {row['return_diff_pct']:.2f}%\n")
    
    report_lines.append("\n## 差异较大的指标（差异 > 20%）\n")
    large_diff = comparison_df[abs(comparison_df['return_diff_pct']) > 20].sort_values('return_diff_pct', key=abs, ascending=False)
    for _, row in large_diff.iterrows():
        report_lines.append(f"- **{row['indicator']}**: 差异 {row['return_diff_pct']:.2f}% "
                          f"(HKY: {row['total_return_pct']:.2f}%, BT: {row['bt_total_return_pct']:.2f}%)\n")
    
    # 保存报告
    report_path = PROJECT_ROOT / 'validation_results' / 'comprehensive_comparison_report.md'
    with open(report_path, 'w', encoding='utf-8') as f:
        f.writelines(report_lines)
    
    print(f"Report generated: {report_path}")
    print(f"\nSummary:")
    print(f"  Total indicators: {len(df)}")
    print(f"  Compared: {len(comparison_df)}")
    print(f"  Close matches (<5% diff): {close_matches}")
    print(f"  Average return diff: {return_diff.mean():.2f}%")


if __name__ == '__main__':
    generate_report()

