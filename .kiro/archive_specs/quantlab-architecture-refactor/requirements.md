# Requirements Document

## Introduction

本需求文档定义了 QuantLab 项目完整的架构调整方案，分三阶段实施：第一阶段统一输出目录结构解决最大痛点；第二阶段通过 CLI 入口、脚本整理和配置统一提升可用性；第三阶段引入 `src/` 布局和现代化包管理，为未来发布与复用做好准备。

## Glossary

- **Output_Directory_System**: 统一管理所有运行产物的目录结构系统，包含 `outputs/experiments/`、`outputs/models/`、`outputs/tests/` 三个子目录
- **Feature_Store**: 特征仓库，即 `data/` 目录，作为 data_infra 的结构化输出和 strategy_lab 的标准化输入
- **Legacy_Directory**: 历史遗留目录，如 `results/`、`test_outputs/`，标记为只读不写
- **CLI_Entry**: 命令行入口脚本，提供统一的任务调用接口
- **Runner**: 策略实验室中负责执行实验任务的组件
- **Pipeline**: 数据处理或实验执行的流水线组件
- **Facade**: 外观模式，提供简化的接口转发到内部实现
- **src_Layout**: Python 项目标准源码布局，将源码放在 `src/` 目录下

---

## Phase 1: Output Directory Unification (High Priority)

### Requirement 1

**User Story:** As a developer, I want a unified output directory structure, so that I can easily locate experiment results, models, and test outputs.

#### Acceptance Criteria

1. WHEN the Output_Directory_System is initialized THEN the system SHALL create the directory structure `outputs/experiments/`, `outputs/models/`, and `outputs/tests/`
2. WHEN a Runner or Pipeline generates experiment results THEN the Output_Directory_System SHALL write results to `outputs/experiments/` with a timestamped subdirectory
3. WHEN a training task produces ML models THEN the Output_Directory_System SHALL store models in `outputs/models/AutogluonModels/`
4. WHEN test or debug outputs are generated THEN the Output_Directory_System SHALL write them to `outputs/tests/`

### Requirement 2

**User Story:** As a developer, I want the standardized feature data consolidated into the Feature_Store, so that I have a single source of truth for feature data.

#### Acceptance Criteria

1. WHEN the Feature_Store is accessed THEN the system SHALL provide feature data from `data/feature_store/standardized/` directory
2. WHEN the migration is complete THEN the system SHALL have moved all content from root `standardized/` to `data/feature_store/standardized/`
3. WHEN code references standardized features THEN the system SHALL resolve paths to `data/feature_store/standardized/` location
4. WHILE the migration is in progress THEN the system SHALL provide a compatibility layer (path resolver or symlink) ensuring old path `standardized/` remains readable
5. WHEN Phase 2 is complete THEN the system SHALL remove the old `standardized/` path and compatibility layer

### Requirement 3

**User Story:** As a developer, I want legacy output directories clearly marked and excluded from version control, so that I can distinguish between current and historical outputs.

#### Acceptance Criteria

1. WHEN the `.gitignore` file is updated THEN the system SHALL ignore `outputs/` directory contents
2. WHEN the `.gitignore` file is updated THEN the system SHALL ignore root-level `AutogluonModels/` directory
3. WHEN the `.gitignore` file is updated THEN the system SHALL ignore `strategy_lab_hky/AutogluonModels/` directory
4. WHEN documentation is updated THEN the system SHALL mark `results/` and `test_outputs/` as Legacy_Directory with read-only status

### Requirement 4

**User Story:** As a developer, I want Runner and Pipeline components to use the new output paths by default, so that new experiments automatically follow the unified structure.

#### Scope

- **Affected components**: All strategy experiment Runners (SingleStrategyRunner, BatchRunner) and experiment Pipelines (MultiIndexTimingPipeline, FactorCombinationPipeline)
- **Excluded components**: DataPipeline in data_infra SHALL continue defaulting to `data/` as it produces Feature_Store content, not experiment results
- **Distinction**: Feature_Store (`data/`) holds reusable feature data; `outputs/experiments/` holds experiment-specific results

#### Acceptance Criteria

1. WHEN a new strategy Runner instance is created THEN the Runner SHALL default its output path to `outputs/experiments/`
2. WHEN a new experiment Pipeline instance is created THEN the Pipeline SHALL default its output path to `outputs/experiments/`
3. WHEN DataPipeline generates feature data THEN the DataPipeline SHALL default its output path to `data/` (Feature_Store)
4. WHEN output path configuration is provided THEN the Runner SHALL use the configured path instead of the default
5. WHEN output path configuration is provided THEN the Pipeline SHALL use the configured path instead of the default

### Requirement 5

**User Story:** As a developer, I want a utility module to resolve output paths, so that code can consistently determine the correct output location.

#### Acceptance Criteria

1. WHEN the path resolver is called with output type "experiments" THEN the resolver SHALL return the path `outputs/experiments/`
2. WHEN the path resolver is called with output type "models" THEN the resolver SHALL return the path `outputs/models/`
3. WHEN the path resolver is called with output type "tests" THEN the resolver SHALL return the path `outputs/tests/`
4. WHEN the path resolver is called with an invalid output type THEN the resolver SHALL raise a descriptive error
5. WHEN the path resolver generates a timestamped path THEN the resolver SHALL format the timestamp as `YYYYMMDD_HHMMSS`
6. WHEN the path resolver serializes a path THEN the resolver SHALL produce a valid string representation
7. WHEN the path resolver deserializes a path string THEN the resolver SHALL reconstruct the original path object

---

## Phase 2: Usability Enhancement (Medium Priority)

### Requirement 6

**User Story:** As a developer, I want a unified CLI entry point, so that I can run common tasks without remembering module-specific commands.

#### CLI Naming Convention

- **Implementation module**: `quantlab_cli.py` (or `cli.py`) at project root, containing `main()` function
- **Installed command**: After `pip install`, the CLI command is `quantlab` (declared in pyproject.toml as `quantlab = "quantlab_cli:main"`)
- **Development usage**: `python quantlab_cli.py --task <task_name>` or `python -m quantlab_cli --task <task_name>`

#### Acceptance Criteria

1. WHEN the CLI_Entry is invoked with `--task data-pipeline` THEN the system SHALL execute the data_infra pipeline
2. WHEN the CLI_Entry is invoked with `--task multi-index` THEN the system SHALL execute the MultiIndexTimingPipeline
3. WHEN the CLI_Entry is invoked with `--task factor-combo` THEN the system SHALL execute the FactorCombinationPipeline
4. WHEN the CLI_Entry is invoked with `--task single` THEN the system SHALL execute the SingleStrategyRunner
5. WHEN the CLI_Entry is invoked with `--help` THEN the system SHALL display available tasks and their descriptions
6. WHEN the CLI_Entry is invoked with an invalid task THEN the system SHALL display an error message listing valid tasks
7. WHEN the CLI_Entry is invoked with `--output-dir` THEN the system SHALL override the default output directory for the task

### Requirement 7

**User Story:** As a developer, I want scripts organized by subsystem, so that I can easily find and maintain utility scripts.

#### Acceptance Criteria

1. WHEN the scripts directory is reorganized THEN the system SHALL have `scripts/data_infra/` for data-related scripts
2. WHEN the scripts directory is reorganized THEN the system SHALL have `scripts/strategy_lab/` for strategy-related scripts
3. WHEN data audit scripts are accessed THEN the system SHALL locate them in `scripts/data_infra/`
4. WHEN strategy experiment scripts are accessed THEN the system SHALL locate them in `scripts/strategy_lab/`
5. WHEN scripts are migrated THEN the system SHALL preserve original functionality without breaking existing workflows

### Requirement 8

**User Story:** As a developer, I want business configurations centralized in a single location, so that I can manage settings without searching multiple directories.

#### Migration Scope

- **Must migrate**: `strategy_lab_hky/configs/` (multi_index_timing, factor_combination configs), `data/schema.yaml`
- **May remain as legacy**: Experiment-specific configs embedded in result directories
- **Transition period**: Old paths SHALL emit deprecation warnings but remain readable until Phase 3


#### Acceptance Criteria

1. WHEN the configs directory is created THEN the system SHALL have `configs/strategy/` for strategy configurations
2. WHEN the configs directory is created THEN the system SHALL have `configs/data/` for data schema and related configurations
3. WHEN strategy configurations are accessed THEN the system SHALL resolve paths to `configs/strategy/`
4. WHEN data schema is accessed THEN the system SHALL resolve paths to `configs/data/schema.yaml`
5. WHEN configurations are migrated THEN the system SHALL update all code references to use new paths
6. WHILE old config paths exist THEN the system SHALL emit a deprecation warning when reading from `strategy_lab_hky/configs/`
7. WHEN Phase 3 begins THEN the system SHALL remove deprecated config path support

### Requirement 9

**User Story:** As a developer, I want miscellaneous files properly organized, so that the root directory remains clean and navigable.

#### Acceptance Criteria

1. WHEN documentation files are reorganized THEN the system SHALL move `方向1.md` to `docs/roadmap/`
2. WHEN IDE configurations are consolidated THEN the system SHALL merge `strategy_lab_hky/.vscode/` settings into root `.vscode/`
3. WHEN the root directory is cleaned THEN the system SHALL contain only essential project files and directories

### Requirement 10

**User Story:** As a developer, I want comprehensive documentation reflecting all structural changes, so that team members can navigate the updated project.

#### Acceptance Criteria

1. WHEN the README.md is updated THEN the documentation SHALL include an "Output Directory Structure" section
2. WHEN the README.md is updated THEN the documentation SHALL include a "CLI Usage" section with command examples
3. WHEN the README.md is updated THEN the documentation SHALL list legacy directories and their status
4. WHEN docs/SOURCE_CODE_GUIDE.md is updated THEN the documentation SHALL reflect new script and config locations

---

## Phase 3: Directory and Package Modernization (Low Priority)

### Implementation Order for Phase 3

The following sequence SHALL be followed to minimize breaking changes:

1. **Step 1**: Implement `src/` layout and create `quantlab.strategy_lab` Facade that re-exports from `strategy_lab_hky`
2. **Step 2**: Update all documentation and new code to use `quantlab.strategy_lab` imports
3. **Step 3**: Physically rename `strategy_lab_hky/` → `strategy_lab/` (or `src/quantlab/strategy_lab/`)
4. **Step 4**: Create deprecated Facade at old `strategy_lab_hky` path that forwards to new location with warning
5. **Step 5**: In future major version, remove the deprecated `strategy_lab_hky` Facade

### Requirement 11

**User Story:** As a developer, I want the project to follow standard Python src layout, so that the codebase is ready for packaging and distribution.

#### Acceptance Criteria

1. WHEN the src layout is implemented THEN the system SHALL have source code under `src/data_infra/`
2. WHEN the src layout is implemented THEN the system SHALL have source code under `src/quantlab/strategy_lab/`
3. WHEN imports are updated THEN the system SHALL use absolute import paths throughout the codebase
4. WHEN file operations use relative paths THEN the system SHALL resolve paths relative to project root correctly

### Requirement 12

**User Story:** As a developer, I want a compatibility facade for the package rename, so that existing code continues to work during the transition.

#### Acceptance Criteria

1. WHEN the Facade is created THEN the system SHALL re-export public interfaces from `strategy_lab_hky` via `quantlab.strategy_lab`
2. WHEN code imports from `quantlab.strategy_lab` THEN the system SHALL resolve to the underlying `strategy_lab_hky` implementation
3. WHEN the old import path `strategy_lab_hky` is used THEN the system SHALL emit a deprecation warning
4. WHEN documentation references strategy_lab THEN the documentation SHALL recommend `quantlab.strategy_lab` import path

### Requirement 13

**User Story:** As a developer, I want modern Python packaging with pyproject.toml, so that dependencies are clearly declared and the project can be installed as a package.

#### Acceptance Criteria

1. WHEN pyproject.toml is created THEN the system SHALL declare project metadata including name, version, and description
2. WHEN pyproject.toml is created THEN the system SHALL define optional dependency groups: `data`, `strategy`, and `full`
3. WHEN `quantlab[data]` is installed THEN the system SHALL install only data_infra dependencies
4. WHEN `quantlab[strategy]` is installed THEN the system SHALL install strategy_lab dependencies including sklearn, lightgbm, and autogluon
5. WHEN `quantlab[full]` is installed THEN the system SHALL install all project dependencies
6. WHEN pyproject.toml is created THEN the system SHALL declare CLI entry point as `quantlab = "quantlab_cli:main"`

### Requirement 14

**User Story:** As a developer, I want the physical package rename completed, so that the codebase uses consistent naming without personal identifiers.

#### Acceptance Criteria

1. WHEN the rename is complete THEN the system SHALL have `strategy_lab/` directory instead of `strategy_lab_hky/`
2. WHEN the rename is complete THEN the system SHALL update all internal imports to use `strategy_lab`
3. WHEN the rename is complete THEN the system SHALL provide a lightweight deprecated Facade at old path for backward compatibility
4. WHEN the deprecated Facade is imported THEN the system SHALL log a warning recommending the new import path

### Requirement 15

**User Story:** As a developer, I want a unified test structure, so that all tests can be discovered and run consistently.

#### Test Output Path Transition

- **New path**: `outputs/tests/` for all test artifacts including coverage reports
- **Legacy path**: `test_outputs/` marked as read-only historical reference
- **Configuration**: pytest.ini and CI scripts SHALL be updated to use new paths

#### Acceptance Criteria

1. WHEN tests are organized THEN the system SHALL support running all tests via `pytest` from project root
2. WHEN pytest.ini is configured THEN the system SHALL discover tests in both `src/` subpackages and root `tests/` directory
3. WHEN tests are run THEN the system SHALL generate coverage reports to `outputs/tests/coverage/`
4. WHEN pytest.ini is updated THEN the system SHALL configure `--cov-report` to output to `outputs/tests/coverage/`
5. WHEN documentation is updated THEN the system SHALL explain that `test_outputs/` is legacy and `outputs/tests/` is the current location
