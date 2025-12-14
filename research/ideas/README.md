# Research Ideas

This directory contains idea validation and experimental research projects for QuantLab.

## Overview

The `ideas/` directory is organized by research type and contains:
- Exploratory experiments and proof-of-concepts
- Factor research and validation
- Strategy testing and optimization
- Robustness analysis and validation

## Directory Structure

```
ideas/
├── batch_experiments/          # Batch runs of multiple strategies
├── factor_research/            # Factor combination and analysis
├── timing_strategies/          # Market timing models
├── robustness_validation/      # Robustness and stability testing
├── single_strategy_tests/      # Individual strategy tests
└── README.md                   # This file
```

## Migrated Experiments Summary

| Category | Count | Purpose |
|----------|-------|---------|
| Batch Experiments | 8 | Systematic multi-strategy runs |
| Factor Research | 5 | Factor combination and validation |
| Timing Strategies | 5 | Market timing models |
| Robustness Validation | 6 | Stability and parameter sensitivity |
| Single Strategy Tests | 8 | Individual strategy validation |
| **Total** | **32** | **Historical experiments** |

## Workflow

### 1. Explore Experiments
```bash
# Navigate to a category
cd research/ideas/batch_experiments/

# Review README for category overview
cat README.md

# Examine specific experiment
cd batch_20251210_115841/
cat metrics.json
```

### 2. Analyze Results
```bash
# View equity curve
python -c "import pandas as pd; df = pd.read_csv('equity_curve.csv'); print(df.describe())"

# Analyze trades
python -c "import json; print(json.load(open('trades.json')))"
```

### 3. Promote to Papers
Once an idea is validated and documented:
```bash
# Move to papers/ with proper documentation
mv research/ideas/<category>/<experiment_id> research/papers/<project_name>/
```

### 4. Upstream to Core
For reusable components:
```bash
# Extract factors to quantlab/alphas/
# Extract utilities to quantlab/utils/
# Update imports in research projects
```

## Best Practices

1. **Document Findings**: Add notes to experiment directories explaining key insights
2. **Link to Papers**: If based on academic papers, include citations and links
3. **Preserve Structure**: Keep original experiment structure for reproducibility
4. **Version Control**: Commit experiment metadata and results
5. **Cleanup**: Archive old experiments that are no longer relevant

## Next Steps

1. Review each category's README for detailed information
2. Identify promising experiments for further development
3. Extract reusable components to `src/quantlab/`
4. Document successful strategies in `research/papers/`
5. Consider combining successful ideas into production strategies

## Related Directories

- `research/papers/` - Documented research projects and paper reproductions
- `research/playground/` - Quick experiments and prototypes
- `research/_template/` - Project template for new research
- `src/quantlab/alphas/` - Reusable factors and alpha signals
- `src/quantlab/eval/` - Evaluation and analysis tools
