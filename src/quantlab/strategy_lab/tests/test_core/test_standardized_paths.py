"""
Tests for standardized_paths module.

QuantLab 以 `data/feature_store/` 为准，不再支持旧路径兼容。

Requirements: 2.1, 2.3, 2.4
"""

from quantlab.strategy_lab.core.standardized_paths import StandardizedPathResolver
from quantlab.strategy_lab.core.project_root import PROJECT_ROOT


class TestStandardizedPathResolver:
    def test_new_path_is_canonical(self):
        assert StandardizedPathResolver.NEW_PATH == (
            PROJECT_ROOT / "data" / "feature_store" / "standardized"
        )

    def test_get_path_returns_canonical(self):
        assert StandardizedPathResolver.get_path() == StandardizedPathResolver.NEW_PATH

    def test_get_new_path_returns_canonical(self):
        assert StandardizedPathResolver.get_new_path() == StandardizedPathResolver.NEW_PATH

    def test_get_subpath_appends_parts(self):
        path = StandardizedPathResolver.get_subpath("weekly", "pcr_weekly.csv")
        assert path.name == "pcr_weekly.csv"
        assert path.parent.name == "weekly"

    def test_is_migration_complete_reflects_path_exists(self):
        assert (
            StandardizedPathResolver.is_migration_complete()
            == StandardizedPathResolver.NEW_PATH.exists()
        )

