"""
Tests for standardized_paths module.

Tests include unit tests for path resolution and property-based tests
for deprecation warning emission.

Requirements: 2.1, 2.3, 2.4
"""

import warnings
from pathlib import Path

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck

from quantlab.strategy_lab.core.standardized_paths import StandardizedPathResolver
from quantlab.strategy_lab.core.project_root import PROJECT_ROOT


# =============================================================================
# Unit Tests
# =============================================================================

class TestStandardizedPathResolver:
    """Unit tests for StandardizedPathResolver."""
    
    def test_new_path_is_under_data(self):
        """Verify NEW_PATH is under data/ directory."""
        assert StandardizedPathResolver.NEW_PATH.parent.name == "data"
        assert StandardizedPathResolver.NEW_PATH.name == "standardized"
    
    def test_old_path_is_at_root(self):
        """Verify OLD_PATH is at project root."""
        assert StandardizedPathResolver.OLD_PATH.parent == PROJECT_ROOT
        assert StandardizedPathResolver.OLD_PATH.name == "standardized"
    
    def test_get_new_path_returns_new_location(self):
        """get_new_path() should always return the new path."""
        path = StandardizedPathResolver.get_new_path()
        assert path == StandardizedPathResolver.NEW_PATH
        assert path == PROJECT_ROOT / "data" / "standardized"
    
    def test_get_old_path_returns_old_location(self):
        """get_old_path() should always return the old path."""
        path = StandardizedPathResolver.get_old_path()
        assert path == StandardizedPathResolver.OLD_PATH
        assert path == PROJECT_ROOT / "standardized"
    
    def test_get_subpath_appends_parts(self):
        """get_subpath() should append path parts to base path."""
        path = StandardizedPathResolver.get_subpath("monthly", "data.csv")
        assert path.name == "data.csv"
        assert path.parent.name == "monthly"


class TestPathPriority:
    """Tests for path resolution priority."""
    
    def test_new_path_priority_when_both_exist(self):
        """When both paths exist, new path should be returned without warning."""
        # Both paths currently exist in the test environment
        if StandardizedPathResolver.NEW_PATH.exists() and StandardizedPathResolver.OLD_PATH.exists():
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                path = StandardizedPathResolver.get_path()
                
                # Should return new path
                assert path == StandardizedPathResolver.NEW_PATH
                # Should NOT emit deprecation warning
                deprecation_warnings = [
                    warning for warning in w 
                    if issubclass(warning.category, DeprecationWarning)
                ]
                assert len(deprecation_warnings) == 0
    
    def test_migration_not_complete_when_both_exist(self):
        """Migration is not complete when both paths exist."""
        if StandardizedPathResolver.NEW_PATH.exists() and StandardizedPathResolver.OLD_PATH.exists():
            assert StandardizedPathResolver.is_migration_complete() is False


class TestDeprecationWarning:
    """Tests for deprecation warning emission."""
    
    def test_deprecation_warning_when_only_old_path_exists(self):
        """When only old path exists, deprecation warning should be emitted."""
        # Store original paths
        original_new_path = StandardizedPathResolver.NEW_PATH
        original_old_path = StandardizedPathResolver.OLD_PATH
        
        try:
            # Simulate scenario where only old path exists
            StandardizedPathResolver.NEW_PATH = Path('/nonexistent/new/standardized')
            
            # Only run test if old path actually exists
            if original_old_path.exists():
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    
                    path = StandardizedPathResolver.get_path()
                    
                    # Should return old path
                    assert path == original_old_path
                    
                    # Should emit deprecation warning
                    deprecation_warnings = [
                        warning for warning in w 
                        if issubclass(warning.category, DeprecationWarning)
                    ]
                    assert len(deprecation_warnings) == 1
                    assert "legacy path" in str(deprecation_warnings[0].message).lower()
        finally:
            # Restore original paths
            StandardizedPathResolver.NEW_PATH = original_new_path
            StandardizedPathResolver.OLD_PATH = original_old_path
    
    def test_returns_new_path_when_neither_exists(self):
        """When neither path exists, should return new path without warning."""
        # Store original paths
        original_new_path = StandardizedPathResolver.NEW_PATH
        original_old_path = StandardizedPathResolver.OLD_PATH
        
        try:
            # Simulate scenario where neither path exists
            StandardizedPathResolver.NEW_PATH = Path('/nonexistent/new/standardized')
            StandardizedPathResolver.OLD_PATH = Path('/nonexistent/old/standardized')
            
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                
                path = StandardizedPathResolver.get_path()
                
                # Should return new path (for creation)
                assert path == Path('/nonexistent/new/standardized')
                
                # Should NOT emit deprecation warning
                deprecation_warnings = [
                    warning for warning in w 
                    if issubclass(warning.category, DeprecationWarning)
                ]
                assert len(deprecation_warnings) == 0
        finally:
            # Restore original paths
            StandardizedPathResolver.NEW_PATH = original_new_path
            StandardizedPathResolver.OLD_PATH = original_old_path


# =============================================================================
# **Feature: quantlab-architecture-refactor, Property 8: Deprecated Path Warning Emission**
# **Validates: Requirements 2.4**
# =============================================================================

@settings(
    max_examples=100,
    suppress_health_check=[HealthCheck.too_slow]
)
@given(
    access_count=st.integers(min_value=1, max_value=5)
)
def test_deprecated_path_warning_emission(access_count):
    """
    Property 8: Deprecated Path Warning Emission
    
    For any access to standardized data through legacy paths (when only the
    old path exists), the system SHALL emit a DeprecationWarning indicating
    the new path to use.
    
    **Feature: quantlab-architecture-refactor, Property 8: Deprecated Path Warning Emission**
    **Validates: Requirements 2.4**
    """
    # Store original paths
    original_new_path = StandardizedPathResolver.NEW_PATH
    original_old_path = StandardizedPathResolver.OLD_PATH
    
    try:
        # Simulate scenario where only old path exists
        StandardizedPathResolver.NEW_PATH = Path('/nonexistent/new/standardized')
        
        # Only run test if old path actually exists
        if original_old_path.exists():
            for _ in range(access_count):
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    
                    # Call get_path which should emit warning
                    path = StandardizedPathResolver.get_path()
                    
                    # Verify warning was emitted
                    deprecation_warnings = [
                        warning for warning in w 
                        if issubclass(warning.category, DeprecationWarning)
                    ]
                    
                    # Should emit exactly one deprecation warning per call
                    assert len(deprecation_warnings) == 1, (
                        f"Expected 1 DeprecationWarning, got {len(deprecation_warnings)}"
                    )
                    
                    # Warning message should mention legacy path
                    warning_msg = str(deprecation_warnings[0].message)
                    assert "legacy" in warning_msg.lower(), (
                        f"Warning should mention 'legacy', got: {warning_msg}"
                    )
                    
                    # Returned path should be the old path
                    assert path == original_old_path, (
                        f"Expected old path {original_old_path}, got {path}"
                    )
    finally:
        # Restore original paths
        StandardizedPathResolver.NEW_PATH = original_new_path
        StandardizedPathResolver.OLD_PATH = original_old_path


@settings(max_examples=100)
@given(
    new_path_exists=st.booleans(),
    old_path_exists=st.booleans()
)
def test_migration_complete_logic(new_path_exists, old_path_exists):
    """
    Test that is_migration_complete() returns True only when
    new path exists AND old path does not exist.
    
    **Feature: quantlab-architecture-refactor, Property 8: Deprecated Path Warning Emission**
    **Validates: Requirements 2.4, 2.5**
    """
    # Store original paths
    original_new_path = StandardizedPathResolver.NEW_PATH
    original_old_path = StandardizedPathResolver.OLD_PATH
    
    try:
        # Create mock paths based on test parameters
        if new_path_exists:
            StandardizedPathResolver.NEW_PATH = original_new_path  # Use real existing path
        else:
            StandardizedPathResolver.NEW_PATH = Path('/nonexistent/new/path')
        
        if old_path_exists:
            StandardizedPathResolver.OLD_PATH = original_old_path  # Use real existing path
        else:
            StandardizedPathResolver.OLD_PATH = Path('/nonexistent/old/path')
        
        result = StandardizedPathResolver.is_migration_complete()
        
        # Determine expected result based on actual path existence
        actual_new_exists = StandardizedPathResolver.NEW_PATH.exists()
        actual_old_exists = StandardizedPathResolver.OLD_PATH.exists()
        expected = actual_new_exists and not actual_old_exists
        
        assert result == expected, (
            f"is_migration_complete() should be {expected} "
            f"when new_path_exists={actual_new_exists}, old_path_exists={actual_old_exists}"
        )
    finally:
        # Restore original paths
        StandardizedPathResolver.NEW_PATH = original_new_path
        StandardizedPathResolver.OLD_PATH = original_old_path
