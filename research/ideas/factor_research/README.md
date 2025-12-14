# Factor Research

This directory contains factor combination and research experiments from the QuantLab research workspace.

## Overview

Factor research experiments focus on:
- Combining multiple factors to improve signal quality
- Evaluating factor effectiveness and stability
- Testing factor combinations across different market regimes
- Analyzing factor decay and information coefficient (IC)

## Experiments

| Experiment ID | Date | Status | Notes |
|---------------|------|--------|-------|
| factor_combination_20251210_115841 | 2025-12-10 | Archived | - |
| factor_combination_20251210_115856 | 2025-12-10 | Archived | - |
| factor_combination_20251210_115954 | 2025-12-10 | Archived | - |
| factor_combination_20251210_115957 | 2025-12-10 | Archived | - |
| factor_combination_20251210_120138 | 2025-12-10 | Archived | - |

## Structure

Each experiment directory may contain:
- `equity_curve.csv` - Daily equity curve
- `metrics.json` - Performance metrics
- `factor_analysis.json` - Factor-specific analysis
- `ic_analysis.csv` - Information coefficient analysis

## Key Metrics

- **IC (Information Coefficient)**: Correlation between factor and forward returns
- **IR (Information Ratio)**: IC mean / IC std
- **Factor Decay**: How quickly factor predictive power decays over time
- **Layered Returns**: Returns by factor quantile

## Usage

To analyze factor research:
```bash
# Navigate to the experiment directory
cd research/ideas/factor_research/<experiment_id>

# View metrics
cat metrics.json

# Analyze factor performance
python -c "import pandas as pd; df = pd.read_csv('ic_analysis.csv'); print(df.describe())"
```

## Next Steps

- Identify high-IC factors for upstreaming to `src/quantlab/alphas/`
- Document factor definitions and calculation methods
- Create factor documentation with expected IC ranges
- Consider combining successful factors into composite signals
