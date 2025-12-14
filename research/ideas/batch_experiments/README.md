# Batch Experiments

This directory contains batch experiment runs from the QuantLab research workspace.

## Overview

Batch experiments are systematic runs of multiple strategies or configurations in parallel. These experiments help validate strategy performance across different market conditions and parameter settings.

## Experiments

| Experiment ID | Date | Status | Notes |
|---------------|------|--------|-------|
| batch_20251210_115841 | 2025-12-10 | Archived | - |
| batch_20251210_115855 | 2025-12-10 | Archived | - |
| batch_20251210_115856 | 2025-12-10 | Archived | - |
| batch_20251210_115953 | 2025-12-10 | Archived | - |
| batch_20251210_115954 | 2025-12-10 | Archived | - |
| batch_20251210_120049 | 2025-12-10 | Archived | - |
| batch_20251210_120218 | 2025-12-10 | Archived | - |
| batch_20251210_120247 | 2025-12-10 | Archived | - |

## Structure

Each experiment directory contains:
- `equity_curve.csv` - Daily equity curve
- `metrics.json` - Performance metrics
- `trades.json` - Trade records (if available)

## Usage

To review an experiment:
```bash
# Navigate to the experiment directory
cd research/ideas/batch_experiments/<experiment_id>

# View metrics
cat metrics.json

# Analyze equity curve
python -c "import pandas as pd; df = pd.read_csv('equity_curve.csv'); print(df.describe())"
```

## Next Steps

- Review promising experiments and move to `research/papers/` with proper documentation
- Extract reusable strategies and factors to `src/quantlab/alphas/`
- Document findings and lessons learned
