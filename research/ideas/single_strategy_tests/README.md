# Single Strategy Tests

This directory contains individual strategy test runs from the QuantLab research workspace.

## Overview

Single strategy tests are focused runs of individual strategies to:
- Validate strategy logic and implementation
- Benchmark performance against baselines
- Test edge cases and market conditions
- Generate detailed performance reports

## Experiments

| Experiment ID | Date | Status | Notes |
|---------------|------|--------|-------|
| single_20251210_115955 | 2025-12-10 | Archived | - |
| single_20251210_120009 | 2025-12-10 | Archived | - |
| single_20251210_120010 | 2025-12-10 | Archived | - |
| single_20251210_120112 | 2025-12-10 | Archived | - |
| single_20251210_120139 | 2025-12-10 | Archived | - |
| single_20251210_120200 | 2025-12-10 | Archived | - |
| single_20251210_120247 | 2025-12-10 | Archived | - |
| single_20251210_120256 | 2025-12-10 | Archived | - |

## Structure

Each experiment directory contains:
- `equity_curve.csv` - Daily equity curve
- `metrics.json` - Performance metrics
- `trades.json` - Trade records (if available)

## Key Metrics

- **Total Return**: Cumulative return over the period
- **Annual Return**: Annualized return
- **Sharpe Ratio**: Risk-adjusted return metric
- **Maximum Drawdown**: Largest peak-to-trough decline
- **Win Rate**: Percentage of profitable trades
- **Profit Factor**: Gross profit / Gross loss

## Usage

To analyze a single strategy test:
```bash
# Navigate to the experiment directory
cd research/ideas/single_strategy_tests/<experiment_id>

# View metrics
cat metrics.json

# Analyze equity curve
python -c "import pandas as pd; df = pd.read_csv('equity_curve.csv'); print(df.describe())"

# View trades
cat trades.json | python -m json.tool
```

## Next Steps

- Identify successful strategies for further development
- Document strategy logic and parameters
- Perform robustness testing on successful strategies
- Consider combining successful strategies into a portfolio
