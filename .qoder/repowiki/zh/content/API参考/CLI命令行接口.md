# CLI命令行接口

<cite>
**本文档引用的文件**   
- [quantlab_cli.py](file://quantlab_cli.py)
- [src\quantlab\cli.py](file://src\quantlab\cli.py)
- [src\quantlab\strategy_lab\scripts\run_data_pipeline.py](file://src\quantlab\strategy_lab\scripts\run_data_pipeline.py)
- [src\quantlab\strategy_lab\runner\run_single.py](file://src\quantlab\strategy_lab\runner\run_single.py)
- [src\quantlab\strategy_lab\runner\run_multi_index_timing.py](file://src\quantlab\strategy_lab\runner\run_multi_index_timing.py)
- [src\quantlab\strategy_lab\runner\run_factor_combination.py](file://src\quantlab\strategy_lab\runner\run_factor_combination.py)
- [src\quantlab\strategy_lab\runner\base_runner.py](file://src\quantlab\strategy_lab\runner\base_runner.py)
- [src\quantlab\strategy_lab\runner\runner_factory.py](file://src\quantlab\strategy_lab\runner\runner_factory.py)
- [configs\strategy\data_pipeline.yaml](file://configs\strategy\data_pipeline.yaml)
- [configs\strategy\multi_index_timing\config.yaml](file://configs\strategy\multi_index_timing\config.yaml)
- [configs\strategy\factor_combination\config.yaml](file://configs\strategy\factor_combination\config.yaml)
- [docs\strategy_lab\API_REFERENCE.md](file://docs\strategy_lab\API_REFERENCE.md)
- [tests\test_cli\test_quantlab_cli.py](file://tests\test_cli\test_quantlab_cli.py)
</cite>

## 目录
1. [简介](#简介)
2. [可用命令](#可用命令)
3. [核心参数](#核心参数)
4. [命令行调用示例](#命令行调用示例)
5. [CLI与编程接口的对应关系](#cli与编程接口的对应关系)
6. [错误处理与日志输出](#错误处理与日志输出)
7. [常见问题排查指南](#常见问题排查指南)

## 简介

QuantLab提供了一个统一的命令行接口（CLI），用于执行各种量化研究任务。该CLI支持多种任务类型，包括单次回测、多指数择时实验、因子组合实验和数据流水线执行。用户可以通过命令行参数指定任务类型、配置文件、输出目录等选项，从而灵活地运行不同的实验和数据处理流程。

**本文档引用的文件**
- [quantlab_cli.py](file://quantlab_cli.py#L1-L153)
- [src\quantlab\cli.py](file://src\quantlab\cli.py#L1-L220)

## 可用命令

QuantLab CLI支持以下几种主要命令：

- **data-pipeline**: 运行数据流水线以生成特征数据
- **multi-index**: 运行多指数择时实验
- **factor-combo**: 运行因子组合实验
- **single**: 运行单策略回测

这些命令通过`--task`参数指定，每个命令都有其特定的功能和用途。

**本文档引用的文件**
- [quantlab_cli.py](file://quantlab_cli.py#L20-L42)
- [src\quantlab\cli.py](file://src\quantlab\cli.py#L24-L45)

## 核心参数

### --task

`--task`参数用于指定要执行的任务类型。它是一个必需参数，必须从预定义的任务列表中选择一个值。支持的任务包括`data-pipeline`、`multi-index`、`factor-combo`和`single`。

### --config

`--config`参数用于指定配置文件的路径。配置文件通常是一个YAML文件，包含了任务执行所需的各种参数和设置。例如，在运行因子组合实验时，可以使用`--config configs/factor_combination/config.yaml`来指定配置文件。

### --start-date 和 --end-date

`--start-date`和`--end-date`参数用于指定数据的时间范围。这两个参数允许用户限定数据获取或回测的时间区间。如果未指定，则使用配置文件中的默认值或系统的默认时间范围。

### --output-dir

`--output-dir`参数用于覆盖默认的输出目录。用户可以指定一个自定义的输出路径，以便将结果保存到特定位置。如果任务不支持此参数，则会显示警告信息并忽略该参数。

**本文档引用的文件**
- [src\quantlab\strategy_lab\scripts\run_data_pipeline.py](file://src\quantlab\strategy_lab\scripts\run_data_pipeline.py#L168-L221)
- [src\quantlab\strategy_lab\runner\run_single.py](file://src\quantlab\strategy_lab\runner\run_single.py#L70-L74)
- [src\quantlab\strategy_lab\runner\run_multi_index_timing.py](file://src\quantlab\strategy_lab\runner\run_multi_index_timing.py#L82-L87)
- [src\quantlab\strategy_lab\runner\run_factor_combination.py](file://src\quantlab\strategy_lab\runner\run_factor_combination.py#L78-L87)

## 命令行调用示例

### 单次回测

```bash
python -m quantlab.cli --task single --config configs/strategy.yaml
```

### 批量实验

```bash
python -m quantlab.cli --task batch --config configs/batch.yaml
```

### 多指数择时

```bash
python -m quantlab.cli --task multi-index --config configs/multi_index_timing/config.yaml
```

### 因子组合

```bash
python -m quantlab.cli --task factor-combo --config configs/factor_combination/config.yaml
```

### 数据流水线执行

```bash
python -m quantlab.cli --task data-pipeline --config configs/data_pipeline.yaml
```

**本文档引用的文件**
- [docs\strategy_lab\API_REFERENCE.md](file://docs\strategy_lab\API_REFERENCE.md#L147-L154)
- [src\quantlab\strategy_lab\examples\runner_layer\example_runner_factory.py](file://src\quantlab\strategy_lab\examples\runner_layer\example_runner_factory.py#L232-L255)

## CLI与编程接口的对应关系

CLI命令行接口与编程接口之间存在直接的映射关系。每个CLI命令都对应于一个Runner或Pipeline类，这些类负责执行具体的任务。用户可以通过构造配置字典或传入配置文件路径来实例化这些类，从而实现与CLI相同的功能。

例如，`--task single`命令对应于`SingleRunner`类，`--task multi-index`命令对应于`MultiIndexTimingRunner`类。通过这种方式，用户可以在编程环境中灵活地调用这些类，进行更复杂的实验设计和数据分析。

**本文档引用的文件**
- [src\quantlab\strategy_lab\runner\runner_factory.py](file://src\quantlab\strategy_lab\runner\runner_factory.py#L49-L260)
- [src\quantlab\strategy_lab\runner\base_runner.py](file://src\quantlab\strategy_lab\runner\base_runner.py#L182-L525)

## 错误处理与日志输出

CLI提供了完善的错误处理机制和日志输出格式。当任务执行失败时，CLI会捕获异常并输出详细的错误信息，帮助用户快速定位问题。此外，CLI还支持不同级别的日志输出，用户可以通过`--log-level`参数指定日志级别，如`DEBUG`、`INFO`、`WARNING`和`ERROR`。

日志输出格式遵循标准的日志格式，包含时间戳、模块名、日志级别和消息内容。这有助于用户追踪任务的执行过程，并进行后续的分析和调试。

**本文档引用的文件**
- [quantlab_cli.py](file://quantlab_cli.py#L80-L88)
- [src\quantlab\strategy_lab\scripts\run_data_pipeline.py](file://src\quantlab\strategy_lab\scripts\run_data_pipeline.py#L54-L63)
- [src\quantlab\strategy_lab\runner\base_runner.py](file://src\quantlab\strategy_lab\runner\base_runner.py#L26-L27)

## 常见问题排查指南

### 任务名称无效

如果输入了无效的任务名称，CLI会显示错误信息并列出所有有效的任务名称。请确保输入的任务名称是正确的，并且属于支持的任务列表。

### 配置文件缺失

如果指定的配置文件不存在，CLI会发出警告并使用默认配置。建议检查配置文件路径是否正确，并确保文件存在。

### 输出目录不支持

某些任务可能不支持`--output-dir`参数。在这种情况下，CLI会显示警告信息并忽略该参数。请查阅相关任务的文档，确认是否支持输出目录覆盖。

### 导入错误

如果任务模块无法导入，CLI会捕获`ImportError`并输出详细的错误信息。请检查模块路径是否正确，并确保所有依赖项已安装。

**本文档引用的文件**
- [tests\test_cli\test_quantlab_cli.py](file://tests\test_cli\test_quantlab_cli.py#L69-L114)
- [quantlab_cli.py](file://quantlab_cli.py#L80-L88)
- [src\quantlab\strategy_lab\scripts\run_data_pipeline.py](file://src\quantlab\strategy_lab\scripts\run_data_pipeline.py#L225-L230)