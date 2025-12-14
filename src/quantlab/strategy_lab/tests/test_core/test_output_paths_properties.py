"""
Property-based tests for output_paths module.

Tests correctness properties using Hypothesis for property-based testing.
Each test is annotated with the property and requirements it validates.
"""

import re
from datetime import datetime

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck

from quantlab.strategy_lab.core.output_paths import (
    OutputType,
    OutputPathResolver,
    OutputPath,
)


# =============================================================================
# **Feature: quantlab-architecture-refactor, Property 1: Path Serialization Round-Trip**
# **Validates: Requirements 5.6, 5.7**
# =============================================================================

@settings(
    max_examples=100,
    suppress_health_check=[HealthCheck.too_slow]
)
@given(
    base_type=st.sampled_from([t.value for t in OutputType]),
    timestamp=st.datetimes(
        min_value=datetime(2020, 1, 1),
        max_value=datetime(2030, 12, 31)
    ),
    prefix=st.one_of(
        st.none(),
        st.text(
            min_size=1,
            max_size=20,
            alphabet='abcdefghijklmnopqrstuvwxyz0123456789_'
        )
    )
)
def test_output_path_round_trip(base_type, timestamp, prefix):
    """
    Property 1: Path Serialization Round-Trip
    
    For any valid OutputPath object, serializing it to a dictionary and then
    deserializing back SHALL produce an equivalent OutputPath object with
    the same base_type, timestamp, and prefix.
    
    **Feature: quantlab-architecture-refactor, Property 1: Path Serialization Round-Trip**
    **Validates: Requirements 5.6, 5.7**
    """
    original = OutputPath(base_type=base_type, timestamp=timestamp, prefix=prefix)
    serialized = original.serialize()
    deserialized = OutputPath.deserialize(serialized)
    
    assert deserialized.base_type == original.base_type
    assert deserialized.timestamp == original.timestamp
    assert deserialized.prefix == original.prefix


# =============================================================================
# **Feature: quantlab-architecture-refactor, Property 2: Timestamp Format Consistency**
# **Validates: Requirements 5.5**
# =============================================================================

@settings(max_examples=100)
@given(
    timestamp=st.datetimes(
        min_value=datetime(2020, 1, 1),
        max_value=datetime(2030, 12, 31)
    )
)
def test_timestamp_format_consistency(timestamp):
    """
    Property 2: Timestamp Format Consistency
    
    For any datetime value, when the path resolver generates a timestamped path,
    the timestamp portion of the path name SHALL match the pattern YYYYMMDD_HHMMSS.
    
    **Feature: quantlab-architecture-refactor, Property 2: Timestamp Format Consistency**
    **Validates: Requirements 5.5**
    """
    path = OutputPathResolver.get_timestamped_path(
        OutputType.EXPERIMENTS,
        prefix="test",
        timestamp=timestamp
    )
    path_name = path.name
    
    # Extract timestamp portion (after prefix_)
    match = re.search(r'(\d{8}_\d{6})$', path_name)
    assert match is not None, f"Path name '{path_name}' does not end with timestamp format"
    
    ts_str = match.group(1)
    # Verify it matches the input timestamp
    expected_ts_str = timestamp.strftime("%Y%m%d_%H%M%S")
    assert ts_str == expected_ts_str, f"Expected {expected_ts_str}, got {ts_str}"


# =============================================================================
# **Feature: quantlab-architecture-refactor, Property 3: Invalid Output Type Error Handling**
# **Validates: Requirements 5.4**
# =============================================================================

@settings(max_examples=100)
@given(
    invalid_type=st.text(min_size=1, max_size=50).filter(
        lambda x: x not in ["experiments", "models", "tests"]
    )
)
def test_invalid_output_type_raises_error(invalid_type):
    """
    Property 3: Invalid Output Type Error Handling
    
    For any string that is not a valid OutputType enum value
    ("experiments", "models", "tests"), calling get_base_path()
    SHALL raise a ValueError with a descriptive message listing valid types.
    
    **Feature: quantlab-architecture-refactor, Property 3: Invalid Output Type Error Handling**
    **Validates: Requirements 5.4**
    """
    with pytest.raises(ValueError) as exc_info:
        OutputPathResolver.get_base_path(invalid_type)
    
    error_msg = str(exc_info.value)
    assert "Invalid output type" in error_msg
    # Error message should contain valid types list
    assert "experiments" in error_msg or "Valid types" in error_msg
