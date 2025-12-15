# Implementation Plan

## Phase 1: Output Directory Unification (High Priority)

- [x] 1. Create core infrastructure for path resolution





  - [x] 1.1 Implement `core/project_root.py` module


    - Create `get_project_root()` function with pyproject.toml/.git detection
    - Export `PROJECT_ROOT` constant
    - _Requirements: 5.1, 5.2, 5.3_
  - [x] 1.2 Implement `core/output_paths.py` module


    - Create `OutputType` enum (EXPERIMENTS, MODELS, TESTS)
    - Implement `OutputPathResolver` class with `get_base_path()`, `get_timestamped_path()`, `ensure_directory()`
    - Support both `OutputType` enum and string input
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_
  - [x] 1.3 Implement `OutputPath` dataclass

    - Add `serialize()` and `deserialize()` methods
    - Add `path` property for generating full path
    - _Requirements: 5.6, 5.7_
  - [x] 1.4 Write property tests for OutputPathResolver


    - **Property 1: Path Serialization Round-Trip**
    - **Validates: Requirements 5.6, 5.7**
  - [x] 1.5 Write property tests for timestamp format

    - **Property 2: Timestamp Format Consistency**
    - **Validates: Requirements 5.5**
  - [x] 1.6 Write property tests for invalid output type handling

    - **Property 3: Invalid Output Type Error Handling**
    - **Validates: Requirements 5.4**

- [x] 2. Create output directory structure






  - [x] 2.1 Create `outputs/experiments/`, `outputs/models/`, `outputs/tests/` directories

    - Add `.gitkeep` files to preserve empty directories
    - _Requirements: 1.1_

  - [x] 2.2 Create `outputs/models/AutogluonModels/` directory

    - _Requirements: 1.3_

- [x] 3. Implement standardized path migration





  - [x] 3.1 Implement `core/standardized_paths.py` module


    - Create `StandardizedPathResolver` class with `get_path()` and `is_migration_complete()`
    - Emit `DeprecationWarning` when using legacy path
    - _Requirements: 2.1, 2.3, 2.4_

  - [x] 3.2 Migrate content from `standardized/` to `data/feature_store/standardized/`

    - Copy all files preserving directory structure
    - Verify data integrity after migration
    - _Requirements: 2.2_

  - [x] 3.3 Write tests for StandardizedPathResolver

    - Test new path priority
    - Test deprecation warning emission
    - **Property 8: Deprecated Path Warning Emission**
    - **Validates: Requirements 2.4**

  - [x] 3.4 Remove old `standardized/` directory after migration verification

    - Verify all data migrated successfully
    - Delete `standardized/` directory
    - _Requirements: 2.5_

- [x] 4. Update .gitignore and mark legacy directories







  - [x] 4.1 Update `.gitignore` to ignore output directories

    - Add `outputs/` to ignore list
    - Add root `AutogluonModels/` to ignore list
    - Add `strategy_lab_hky/AutogluonModels/` to ignore list

    - _Requirements: 3.1, 3.2, 3.3_
  - [x] 4.2 Add legacy directory documentation

    - Create `docs/LEGACY_DIRECTORIES.md` explaining `results/`, `test_outputs/` status
    - _Requirements: 3.4_

- [x] 5. Update Runner and Pipeline default output paths




  - [x] 5.1 Update `BaseRunner` to use new default output path


    - Import `OutputPathResolver`
    - Set default `output_dir` to `outputs/experiments/`
    - _Requirements: 4.1_
  - [x] 5.2 Update experiment Pipelines to use new default output path


    - Update `MultiIndexTimingPipeline` default output
    - Update `FactorCombinationPipeline` default output
    - _Requirements: 4.2_
  - [x] 5.3 Verify DataPipeline continues to use `data/` as default


    - Ensure no changes to DataPipeline output path
    - _Requirements: 4.3_
  - [x] 5.4 Write property tests for default output path segregation


    - **Property 5: Default Output Path Segregation**
    - **Validates: Requirements 4.1, 4.2**
  - [x] 5.5 Write property tests for configuration override


    - **Property 4: Configuration Override Precedence**
    - **Validates: Requirements 4.4, 4.5**

- [x] 6. Checkpoint - Phase 1 Complete





  - Ensure all tests pass, ask the user if questions arise.


## Phase 2: Usability Enhancement (Medium Priority)

- [x] 7. Implement CLI entry point





  - [x] 7.1 Create `quantlab_cli.py` at project root


    - Implement `TASKS` dictionary with task configurations
    - Implement `main()` function with argparse
    - Add `--task`, `--output-dir`, `--help` arguments
    - Add `inspect.signature` check for output_dir support
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.7_
  - [x] 7.2 Write tests for CLI entry point


    - Test `--help` displays all tasks
    - Test invalid task shows error
    - **Property 6: CLI Invalid Task Error Handling**
    - **Validates: Requirements 6.6**
  - [x] 7.3 Write property tests for CLI output directory override


    - **Property 7: CLI Output Directory Override**
    - **Validates: Requirements 6.7**

- [x] 8. Reorganize scripts directory





  - [x] 8.1 Create `scripts/data_infra/` directory


    - Move data-related scripts from root `scripts/`
    - _Requirements: 7.1, 7.3_
  - [x] 8.2 Create `scripts/strategy_lab/` directory


    - Move strategy-related scripts
    - Preserve original functionality
    - _Requirements: 7.2, 7.4, 7.5_

- [x] 9. Centralize configurations





  - [x] 9.1 Create `configs/` directory structure


    - Create `configs/strategy/` directory
    - Create `configs/data/` directory
    - _Requirements: 8.1, 8.2_
  - [x] 9.2 Implement `core/config_paths.py` module


    - Create `ConfigPathResolver` class
    - Support new and legacy paths with deprecation warnings
    - _Requirements: 8.3, 8.4, 8.6_
  - [x] 9.3 Migrate strategy configurations



    - Copy `strategy_lab_hky/configs/` to `configs/strategy/`
    - Update code references to use `ConfigPathResolver`
    - _Requirements: 8.5_

  - [x] 9.4 Migrate data schema

    - Copy `data/schema.yaml` to `configs/data/schema.yaml`
    - _Requirements: 8.4_
  - [x] 9.5 Implement `core/config_manager.py` module


    - Create unified config loading interface
    - Wrap existing loaders (multi_index_timing, factor_combination configs)
    - New code should access configs through config_manager
    - _Requirements: 8.5, 8.8_
  - [x] 9.6 Remove old config paths after migration


    - Delete `strategy_lab_hky/configs/` after verifying migration
    - Remove deprecated config path support from ConfigPathResolver
    - _Requirements: 8.7_

- [x] 10. Organize miscellaneous files






  - [x] 10.1 Move `方向1.md` to `docs/roadmap/`

    - Create `docs/roadmap/` directory if not exists
    - _Requirements: 9.1_

  - [x] 10.2 Consolidate IDE configurations

    - Merge `strategy_lab_hky/.vscode/` into root `.vscode/`
    - Remove duplicate settings
    - _Requirements: 9.2, 9.3_

- [x] 11. Update documentation





  - [x] 11.1 Update `README.md`


    - Add "Output Directory Structure" section
    - Add "CLI Usage" section with examples
    - Add "Legacy Directories" section
    - _Requirements: 10.1, 10.2, 10.3_

  - [x] 11.2 Update `docs/SOURCE_CODE_GUIDE.md`

    - Reflect new script locations
    - Reflect new config locations
    - _Requirements: 10.4_

- [x] 12. Checkpoint - Phase 2 Complete





  - Ensure all tests pass, ask the user if questions arise.


## Phase 3: Directory and Package Modernization (Low Priority)

- [x] 13. Implement src layout







  - [x] 13.1 Create `src/` directory structure

    - Create `src/data_infra/` directory
    - Create `src/quantlab/strategy_lab/` directory

    - _Requirements: 11.1, 11.2_
  - [x] 13.2 Move source code to src layout

    - Move `data_infra/` to `src/data_infra/`
    - Keep `strategy_lab_hky/` in place initially (facade will handle)
    - _Requirements: 11.1_

  - [x] 13.3 Update import paths

    - Convert relative imports to absolute imports
    - Update `project_root.py` to handle new layout
    - _Requirements: 11.3, 11.4_

- [x] 14. Create compatibility facade




  - [x] 14.1 Create `src/quantlab/strategy_lab/__init__.py` facade


    - Re-export public interfaces from `strategy_lab_hky`
    - Define explicit `__all__` list
    - _Requirements: 12.1, 12.2_
  - [x] 14.2 Update documentation to recommend new import path


    - Update all docs to use `quantlab.strategy_lab`
    - _Requirements: 12.4_
  - [x] 14.3 Write property tests for facade import equivalence


    - **Property 9: Facade Import Equivalence**
    - **Validates: Requirements 12.1, 12.2**

- [x] 15. Create pyproject.toml





  - [x] 15.1 Create `pyproject.toml` with project metadata


    - Define name, version, description
    - Define Python version requirements
    - _Requirements: 13.1_
  - [x] 15.2 Define optional dependency groups

    - Create `[project.optional-dependencies]` section
    - Define `data`, `strategy`, `full` groups
    - _Requirements: 13.2, 13.3, 13.4, 13.5_
  - [x] 15.3 Declare CLI entry point

    - Add `[project.scripts]` section
    - Define `quantlab = "quantlab_cli:main"`
    - _Requirements: 13.6_

- [-] 16. Complete physical package rename



  - [x] 16.1 Rename `strategy_lab_hky/` to `src/quantlab/strategy_lab/`


    - Move all source files
    - Update internal imports
    - _Requirements: 14.1, 14.2_
  - [x] 16.2 Create deprecated facade at old path


    - Create `strategy_lab_hky/__init__.py` with deprecation warning
    - Forward imports to new location
    - _Requirements: 14.3, 14.4_
  - [x] 16.3 Write tests for deprecated import warning



    - Verify DeprecationWarning is emitted
    - **Validates: Requirements 12.3, 14.4**
  - [x] 16.4 Remove deprecated `strategy_lab_hky` facade (future major version)





    - Delete `strategy_lab_hky/` directory completely
    - Update all remaining references
    - _Requirements: Phase 3 Step 5_

- [x] 17. Update test structure




  - [x] 17.1 Update `pytest.ini` configuration


    - Set `testpaths` to include `tests` and `src`
    - Configure coverage output to `outputs/tests/coverage/`
    - _Requirements: 15.1, 15.2, 15.3, 15.4_
  - [x] 17.2 Update documentation for test output paths


    - Explain `test_outputs/` is legacy
    - Document `outputs/tests/` as current location
    - _Requirements: 15.5_

- [x] 18. Clean up legacy directories





  - [x] 18.1 Archive and remove `results/` directory


    - Move valuable content to `archive/results/`
    - Delete `results/` directory
  - [x] 18.2 Archive and remove `test_outputs/` directory


    - Move valuable content to `archive/test_outputs/`
    - Delete `test_outputs/` directory
  - [x] 18.3 Archive and remove root `AutogluonModels/` directory


    - Move models to `outputs/models/AutogluonModels/` or `archive/`
    - Delete root `AutogluonModels/` directory
  - [x] 18.4 Remove `strategy_lab_hky/AutogluonModels/` directory


    - Migrate or archive models
    - Delete the directory
  - [x] 18.5 Clean up any remaining legacy files


    - Remove unused scripts
    - Remove orphaned configuration files

- [x] 19. Final Checkpoint - Phase 3 Complete





  - Ensure all tests pass, ask the user if questions arise.
