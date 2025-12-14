"""Standalone data validation helper.

The script reads ``data/schema.yaml`` (or a user-specified schema) and performs
lightweight checks on each dataset: presence, index ordering, duplicates,
missing ratios, and value ranges for critical columns.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Tuple, Any

import pandas as pd
import yaml

from quantlab.strategy_lab.core.bootstrap import bootstrap_runtime


@dataclass
class ValidationResult:
    dataset: str
    status: str  # PASS, WARN, FAIL
    issues: List[str]
    rows: int = 0
    columns: int = 0
    file: str = ""

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["issues"] = list(self.issues)
        return data


def load_schema(schema_path: Path) -> Dict[str, Any]:
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    with schema_path.open("r", encoding="utf-8") as f:
        schema = yaml.safe_load(f) or {}
    if "datasets" not in schema:
        raise ValueError("Schema must define a 'datasets' list")
    return schema


def read_dataset(file_path: Path, fmt: str) -> pd.DataFrame:
    if fmt.lower() == "csv":
        return pd.read_csv(file_path, index_col=0, parse_dates=True)
    if fmt.lower() == "parquet":
        return pd.read_parquet(file_path)
    raise ValueError(f"Unsupported format '{fmt}' for {file_path}")


def validate_dataset(dataset: Dict[str, Any], data_root: Path) -> ValidationResult:
    name = dataset.get("name", dataset.get("path", "unknown"))
    file_path = data_root / dataset.get("path", "")
    fmt = dataset.get("format", "csv")
    result = ValidationResult(dataset=name, status="PASS", issues=[], file=str(file_path))

    if not file_path.exists():
        result.status = "FAIL"
        result.issues.append("file_missing")
        return result

    df = read_dataset(file_path, fmt)
    result.rows = len(df)
    result.columns = len(df.columns)

    checks = dataset.get("checks", {})

    # Missing ratio check
    max_missing = checks.get("max_missing_ratio")
    if max_missing is not None and len(df) > 0:
        missing_ratio = df.isna().sum().sum() / (len(df) * max(len(df.columns), 1))
        if missing_ratio > max_missing:
            result.status = "FAIL"
            result.issues.append(f"missing_ratio>{max_missing}")

    # Duplicate index check
    if not checks.get("allow_duplicates", False) and df.index.duplicated().any():
        result.status = "FAIL"
        result.issues.append("duplicate_index")

    # Monotonic index check
    if checks.get("enforce_monotonic_index", False) and not df.index.is_monotonic_increasing:
        result.status = "FAIL"
        result.issues.append("index_not_sorted")

    # Range checks
    ranges: Dict[str, Tuple[float, float]] = dataset.get("ranges", {})
    for column, bounds in ranges.items():
        if column not in df.columns:
            result.status = "WARN" if result.status == "PASS" else result.status
            result.issues.append(f"missing_column:{column}")
            continue
        low, high = bounds
        values = df[column].astype(float)
        violations = values[(values < low) | (values > high)]
        if violations.notna().any():
            result.status = "FAIL"
            result.issues.append(f"range_violation:{column}")

    # Required columns
    required_cols = dataset.get("required_columns", [])
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        result.status = "FAIL"
        result.issues.append(f"required_missing:{','.join(missing_cols)}")

    return result


def main(argv: List[str] | None = None) -> int:
    config = bootstrap_runtime()
    default_data_root = Path(config.get("data_root", "data"))
    default_schema = Path("data/schema.yaml")

    parser = argparse.ArgumentParser(description="Validate downloaded indicator data")
    parser.add_argument("--data-root", type=Path, default=default_data_root,
                        help="Directory containing validated datasets")
    parser.add_argument("--schema", type=Path, default=default_schema,
                        help="Schema YAML describing datasets")
    parser.add_argument("--report", type=Path, default=None,
                        help="Optional JSON path to store validation summary")
    parser.add_argument("--fail-on-warn", action="store_true",
                        help="Return non-zero exit when warnings are present")

    args = parser.parse_args(argv)

    schema = load_schema(args.schema)
    data_root = args.data_root
    datasets = schema.get("datasets", [])

    results: List[ValidationResult] = []
    has_fail = False
    has_warn = False

    for dataset in datasets:
        res = validate_dataset(dataset, data_root)
        results.append(res)
        if res.status == "FAIL":
            has_fail = True
        elif res.status == "WARN":
            has_warn = True

    # Pretty print summary
    print("\nData Validation Summary")
    print("=" * 60)
    for res in results:
        issue_text = ", ".join(res.issues) if res.issues else "-"
        print(f"{res.dataset:25s} | {res.status:4s} | rows={res.rows:6d} cols={res.columns:3d} | {issue_text}")

    if args.report:
        report_payload = {
            "schema_version": schema.get("version"),
            "data_version": schema.get("data_version"),
            "results": [r.to_dict() for r in results],
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
        print(f"\nReport saved to {args.report}")

    if has_fail or (args.fail_on_warn and has_warn):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
