"""
数据流水线

提供数据获取、清洗、保存的端到端流水线编排。
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

import pandas as pd

from .fetchers import FetcherRegistry, BaseFetcher
from .cleaners import DataValidator, validate_dataframe
from .registry import DataRegistry

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """流水线执行结果"""
    
    name: str
    success: bool
    rows: int = 0
    output_path: Optional[Path] = None
    error: Optional[str] = None
    duration_seconds: float = 0.0
    validation_passed: bool = True
    validation_errors: List[str] = field(default_factory=list)


@dataclass 
class PipelineConfig:
    """流水线配置"""
    
    # 时间范围
    start_date: str = "2007-01-01"
    end_date: str = datetime.now().strftime("%Y-%m-%d")
    
    # 输出目录
    output_dir: Path = field(default_factory=lambda: Path("data"))
    
    # 保存格式
    save_format: str = "csv"  # "csv" or "parquet"
    
    # 并行配置
    parallel: bool = False
    max_workers: int = 4
    
    # 验证配置
    validate: bool = True
    validation_schema_path: Optional[Path] = None
    max_missing_ratio: float = 0.3  # 最大允许缺失率
    allow_nan: bool = True  # 是否允许 NaN
    skip_validation_without_schema: bool = True  # 无 schema 时跳过验证
    
    # 错误处理
    continue_on_error: bool = True
    
    # 日志
    verbose: bool = True


class DataPipeline:
    """数据流水线
    
    编排数据获取、清洗、验证、保存的完整流程。
    
    Examples
    --------
    >>> config = PipelineConfig(
    ...     start_date="2020-01-01",
    ...     end_date="2024-01-01",
    ...     output_dir=Path("data"),
    ...     parallel=True,
    ... )
    >>> pipeline = DataPipeline(config)
    >>> results = pipeline.run_all()
    >>> 
    >>> # 只运行特定 fetcher
    >>> results = pipeline.run(["valuation", "margin"])
    """
    
    def __init__(self, config: Optional[PipelineConfig] = None):
        """
        Parameters
        ----------
        config : PipelineConfig, optional
            流水线配置，默认使用默认配置
        """
        self.config = config or PipelineConfig()
        self.logger = logging.getLogger(__name__)
        
        # 确保输出目录存在
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载验证器
        self.validator: Optional[DataValidator] = None
        if self.config.validate and self.config.validation_schema_path:
            self.validator = DataValidator.from_yaml(self.config.validation_schema_path)
    
    def run_all(self) -> List[PipelineResult]:
        """运行所有已注册的 fetcher"""
        names = FetcherRegistry.list_all()
        return self.run(names)
    
    def run(self, names: Sequence[str]) -> List[PipelineResult]:
        """运行指定的 fetcher
        
        Parameters
        ----------
        names : sequence of str
            要运行的 fetcher 名称列表
        
        Returns
        -------
        list of PipelineResult
            每个 fetcher 的执行结果
        """
        if self.config.verbose:
            self.logger.info(
                f"Starting pipeline: {len(names)} fetchers, "
                f"date range: {self.config.start_date} to {self.config.end_date}"
            )
        
        if self.config.parallel:
            results = self._run_parallel(names)
        else:
            results = self._run_sequential(names)
        
        # 汇总报告
        self._print_summary(results)
        
        return results
    
    def run_single(self, name: str) -> PipelineResult:
        """运行单个 fetcher
        
        Parameters
        ----------
        name : str
            fetcher 名称
        
        Returns
        -------
        PipelineResult
            执行结果
        """
        start_time = time.time()
        
        try:
            # 获取 fetcher
            fetcher = FetcherRegistry.get(name)
            
            # 执行获取
            df = fetcher.fetch(self.config.start_date, self.config.end_date)
            
            if df.empty:
                self.logger.warning(f"[{name}] Fetch returned empty DataFrame")
                return PipelineResult(
                    name=name,
                    success=False,
                    error="Empty data: fetch returned no rows",
                    duration_seconds=time.time() - start_time,
                )
            
            # 清洗
            df = fetcher.clean(df)
            
            # 清洗后再次检查
            if df.empty:
                self.logger.warning(f"[{name}] Data became empty after cleaning")
                return PipelineResult(
                    name=name,
                    success=False,
                    error="Empty data: all rows removed during cleaning",
                    duration_seconds=time.time() - start_time,
                )
            
            # 验证
            validation_passed = True
            validation_errors = []
            
            if self.config.validate:
                validation_passed, validation_errors = self._validate(name, df)
            
            # 保存
            output_path = self._save(fetcher, df)
            
            return PipelineResult(
                name=name,
                success=True,
                rows=len(df),
                output_path=output_path,
                duration_seconds=time.time() - start_time,
                validation_passed=validation_passed,
                validation_errors=validation_errors,
            )
            
        except Exception as e:
            import traceback
            error_msg = f"{type(e).__name__}: {e}"
            self.logger.error(f"[{name}] Failed: {error_msg}")
            if self.config.verbose:
                self.logger.debug(f"[{name}] Traceback:\n{traceback.format_exc()}")
            
            if not self.config.continue_on_error:
                raise
            
            return PipelineResult(
                name=name,
                success=False,
                error=error_msg,
                duration_seconds=time.time() - start_time,
            )
    
    def _run_sequential(self, names: Sequence[str]) -> List[PipelineResult]:
        """顺序执行"""
        results = []
        
        for name in names:
            if self.config.verbose:
                self.logger.info(f"Running {name}...")
            
            result = self.run_single(name)
            results.append(result)
            
            if self.config.verbose:
                status = "✓" if result.success else "✗"
                self.logger.info(
                    f"  {status} {name}: {result.rows} rows in {result.duration_seconds:.2f}s"
                )
        
        return results
    
    def _run_parallel(self, names: Sequence[str]) -> List[PipelineResult]:
        """并行执行"""
        results = []
        
        with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
            future_to_name = {
                executor.submit(self.run_single, name): name
                for name in names
            }
            
            for future in as_completed(future_to_name):
                name = future_to_name[future]
                try:
                    result = future.result()
                    results.append(result)
                    
                    if self.config.verbose:
                        status = "✓" if result.success else "✗"
                        self.logger.info(
                            f"  {status} {name}: {result.rows} rows in {result.duration_seconds:.2f}s"
                        )
                except Exception as e:
                    self.logger.error(f"Parallel execution error for {name}: {e}")
                    results.append(PipelineResult(
                        name=name,
                        success=False,
                        error=str(e),
                    ))
        
        return results
    
    def _validate(self, name: str, df: pd.DataFrame) -> tuple:
        """验证数据
        
        Returns
        -------
        tuple
            (passed: bool, errors: list[str])
        """
        errors = []
        warnings = []
        
        # 如果没有 schema 且配置为跳过，则跳过验证
        if not self.validator and self.config.skip_validation_without_schema:
            self.logger.debug(f"[{name}] Skipping validation (no schema provided)")
            return True, []
        
        # 基本验证（不再用 list(df.columns) 作为 required_cols）
        result = validate_dataframe(
            df,
            name=name,
            required_cols=None,  # 不检查必需列，由 schema 定义
            allow_nan=self.config.allow_nan,
            max_missing_ratio=self.config.max_missing_ratio,
        )
        
        if not result.passed:
            errors.extend(result.errors)
        warnings.extend(result.warnings)
        
        # 使用 schema 验证器
        if self.validator:
            schema_result = self.validator.validate(df, name)
            if not schema_result.passed:
                errors.extend(schema_result.errors)
            warnings.extend(schema_result.warnings)
        
        # 记录警告
        for warn in warnings:
            self.logger.warning(f"[{name}] Validation: {warn}")
        
        return len(errors) == 0, errors
    
    def _save(self, fetcher: BaseFetcher, df: pd.DataFrame) -> Path:
        """保存数据"""
        subdir = self.config.output_dir / fetcher.output_subdir
        subdir.mkdir(parents=True, exist_ok=True)
        
        if self.config.save_format == "parquet":
            path = subdir / f"{fetcher.name}.parquet"
            df.to_parquet(path)
        else:
            path = subdir / f"{fetcher.name}.csv"
            df.to_csv(path, encoding="utf-8-sig")
        
        return path
    
    def _print_summary(self, results: List[PipelineResult]) -> None:
        """打印执行汇总"""
        if not self.config.verbose:
            return
        
        total = len(results)
        success = sum(1 for r in results if r.success)
        failed = total - success
        total_rows = sum(r.rows for r in results)
        total_time = sum(r.duration_seconds for r in results)
        validation_issues = sum(1 for r in results if not r.validation_passed)
        
        self.logger.info("\n" + "=" * 50)
        self.logger.info("Pipeline Summary")
        self.logger.info("=" * 50)
        self.logger.info(f"Total fetchers:    {total}")
        self.logger.info(f"Successful:        {success}")
        self.logger.info(f"Failed:            {failed}")
        self.logger.info(f"Total rows:        {total_rows:,}")
        self.logger.info(f"Total time:        {total_time:.2f}s")
        
        if validation_issues:
            self.logger.warning(f"Validation issues: {validation_issues}")
        
        if failed > 0:
            self.logger.info("\nFailed fetchers:")
            for r in results:
                if not r.success:
                    self.logger.info(f"  - {r.name}: {r.error}")


def run_pipeline(
    names: Optional[Sequence[str]] = None,
    start_date: str = "2007-01-01",
    end_date: Optional[str] = None,
    output_dir: str = "data",
    parallel: bool = False,
    validate: bool = True,
) -> List[PipelineResult]:
    """便捷函数：运行数据流水线
    
    Parameters
    ----------
    names : sequence of str, optional
        要运行的 fetcher 名称，None 表示全部
    start_date : str
        开始日期
    end_date : str, optional
        结束日期，默认今天
    output_dir : str
        输出目录
    parallel : bool
        是否并行执行
    validate : bool
        是否验证数据
    
    Returns
    -------
    list of PipelineResult
        执行结果
    """
    config = PipelineConfig(
        start_date=start_date,
        end_date=end_date or datetime.now().strftime("%Y-%m-%d"),
        output_dir=Path(output_dir),
        parallel=parallel,
        validate=validate,
    )
    
    pipeline = DataPipeline(config)
    
    if names:
        return pipeline.run(names)
    else:
        return pipeline.run_all()
