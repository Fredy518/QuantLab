# Timing Strategies

This directory contains market timing strategy experiments from the QuantLab research workspace.

## Overview

Timing strategy experiments focus on:
- Multi-index timing models (combining multiple market indicators)
- Market regime detection and switching
- Entry/exit signal generation
- Tactical asset allocation

## Experiments

| Experiment ID | Date | Status | Notes |
|---------------|------|--------|-------|
| multi_index_timing_20251210_115841 | 2025-12-10 | Archived | - |
| multi_index_timing_20251210_115856 | 2025-12-10 | Archived | - |
| multi_index_timing_20251210_115954 | 2025-12-10 | Archived | - |
| multi_index_timing_20251210_120218 | 2025-12-10 | Archived | - |
| multi_index_timing_20251210_120256 | 2025-12-10 | Archived | - |

## Structure

Each experiment directory contains:
- `equity_curve.csv` - Daily equity curve
- `metrics.json` - Performance metrics
- `trades.json` - Trade records
- `signals.csv` - Timing signals (if available)

## Key Metrics

- **Sharpe Ratio**: Risk-adjusted returns
- **Maximum Drawdown**: Largest peak-to-trough decline
- **Win Rate**: Percentage of profitable trades
- **Profit Factor**: Gross profit / Gross loss

## Usage

To analyze timing strategies:
```bash
# Navigate to the experiment directory
cd research/ideas/timing_strategies/<experiment_id>

# View metrics
cat metrics.json

# Analyze equity curve
python -c "import pandas as pd; df = pd.read_csv('equity_curve.csv'); print(f'Total Return: {(df.iloc[-1] / df.iloc[0] - 1) * 100:.2f}%')"
```

## Next Steps

- Identify successful timing models for further refinement
- Document timing signal definitions and logic
- Test robustness across different market periods
- Consider combining with factor-based strategies
