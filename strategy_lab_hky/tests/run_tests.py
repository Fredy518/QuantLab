#!/usr/bin/env python
"""
快速运行回测回归测试

用法:
    python run_tests.py              # 运行所有测试
    python run_tests.py --strategy erp    # 只运行 ERP 策略测试
    python run_tests.py --verbose         # 显示详细输出
"""

import sys
import subprocess
import argparse
from pathlib import Path

# 添加项目根目录
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))


def run_tests(strategy=None, verbose=False, coverage=False):
    """运行测试"""
    test_file = Path(__file__).parent / 'test_backtest_regression.py'
    
    cmd = ['pytest', str(test_file)]
    
    if strategy:
        # 运行特定策略测试
        if strategy == 'erp':
            cmd.extend(['-k', 'erp'])
        elif strategy == 'ma50':
            cmd.extend(['-k', 'ma50'])
        elif strategy == 'combined':
            cmd.extend(['-k', 'combined'])
    
    if verbose:
        cmd.append('-v')
        cmd.append('-s')
    else:
        cmd.append('-v')
    
    if coverage:
        cmd.extend(['--cov=strategy_lab_hky', '--cov-report=html'])
    
    print(f"运行命令: {' '.join(cmd)}")
    print("=" * 60)
    
    result = subprocess.run(cmd, cwd=ROOT_DIR)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description='运行回测回归测试')
    parser.add_argument('--strategy', type=str, choices=['erp', 'ma50', 'combined'],
                       help='只运行特定策略测试')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='显示详细输出')
    parser.add_argument('--coverage', action='store_true',
                       help='生成覆盖率报告')
    
    args = parser.parse_args()
    
    exit_code = run_tests(
        strategy=args.strategy,
        verbose=args.verbose,
        coverage=args.coverage
    )
    
    sys.exit(exit_code)


if __name__ == '__main__':
    main()

