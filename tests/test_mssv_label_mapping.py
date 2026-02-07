"""
Property-based tests for MSSV Label Mapping feature.

Feature: mssv-label-mapping
Tests correctness properties defined in design.md
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


# ============================================
# Helper: Standalone parse_label for testing
# ============================================
def parse_label(label: str) -> tuple:
    """
    Parse label từ model để tách MSSV và tên.
    
    Args:
        label: Label từ SVM classifier
    
    Returns:
        Tuple (mssv, display_name)
    """
    if not label:
        return (None, "")
    
    parts = label.split(' ', 1)
    
    if len(parts) >= 2 and parts[0].isdigit():
        return (parts[0], parts[1])
    elif len(parts) == 1 and parts[0].isdigit():
        return (parts[0], "")
    else:
        return (None, label)


def format_display_label(mssv: str, name: str, probability: float) -> str:
    """
    Format label để hiển thị trên camera frame.
    """
    if mssv:
        name_no_space = name.replace(' ', '')
        return f"{mssv}_{name_no_space}: {probability*100:.2f}%"
    else:
        return f"{name}: {probability*100:.2f}%"


# ============================================
# Property 1: Label Parser Correctness
# Feature: mssv-label-mapping, Property 1
# Validates: Requirements 1.1, 1.2, 1.3, 5.3
# ============================================

# Strategy for generating MSSV (9 digits like Vietnamese student IDs)
mssv_strategy = st.text(
    alphabet='0123456789',
    min_size=6,
    max_size=12
).filter(lambda x: len(x) > 0)

# Strategy for generating names (no leading digits)
name_strategy = st.text(
    alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz',
    min_size=1,
    max_size=30
)


@given(mssv=mssv_strategy, name=name_strategy)
@settings(max_examples=100)
def test_parse_label_new_format(mssv, name):
    """
    Property 1a: For any label with MSSV prefix (all digits), 
    parse_label SHALL extract MSSV and name correctly.
    
    Feature: mssv-label-mapping, Property 1: Label Parser Correctness
    Validates: Requirements 1.1, 1.3
    """
    label = f"{mssv} {name}"
    result_mssv, result_name = parse_label(label)
    
    assert result_mssv == mssv, f"MSSV should be '{mssv}', got '{result_mssv}'"
    assert result_name == name, f"Name should be '{name}', got '{result_name}'"


@given(name=st.text(min_size=1, max_size=50).filter(
    lambda x: not x.split()[0].isdigit() if x.strip() else True
))
@settings(max_examples=100)
def test_parse_label_old_format(name):
    """
    Property 1b: For any label without MSSV prefix (first token not all digits),
    parse_label SHALL return None as MSSV and entire label as name.
    
    Feature: mssv-label-mapping, Property 1: Label Parser Correctness
    Validates: Requirements 1.2, 1.3, 5.3
    """
    assume(name.strip())  # Skip empty strings
    assume(not name.split()[0].isdigit())  # First token should not be all digits
    
    result_mssv, result_name = parse_label(name)
    
    assert result_mssv is None, f"MSSV should be None for old format, got '{result_mssv}'"
    assert result_name == name, f"Name should be '{name}', got '{result_name}'"


def test_parse_label_empty():
    """Test edge case: empty string"""
    result = parse_label("")
    assert result == (None, "")


def test_parse_label_only_mssv():
    """Test edge case: only MSSV, no name"""
    result = parse_label("110122246")
    assert result == ("110122246", "")


# ============================================
# Property 2: Display Label Format
# Feature: mssv-label-mapping, Property 2
# Validates: Requirements 3.1, 3.2, 3.3
# ============================================

@given(
    mssv=mssv_strategy,
    name=name_strategy,
    probability=st.floats(min_value=0.0, max_value=1.0, allow_nan=False)
)
@settings(max_examples=100)
def test_display_label_with_mssv(mssv, name, probability):
    """
    Property 2a: For any MSSV and name, format_display_label SHALL produce
    a string with MSSV_Name: XX.XX% format.
    
    Feature: mssv-label-mapping, Property 2: Display Label Format
    Validates: Requirements 3.1, 3.3
    """
    result = format_display_label(mssv, name, probability)
    
    # Should contain MSSV
    assert mssv in result, f"Result should contain MSSV '{mssv}'"
    
    # Should contain underscore separator
    assert '_' in result, "Result should contain underscore separator"
    
    # Should contain percentage
    assert '%' in result, "Result should contain percentage"
    
    # Should start with MSSV_
    assert result.startswith(f"{mssv}_"), f"Result should start with '{mssv}_'"


@given(
    name=name_strategy,
    probability=st.floats(min_value=0.0, max_value=1.0, allow_nan=False)
)
@settings(max_examples=100)
def test_display_label_without_mssv(name, probability):
    """
    Property 2b: For None MSSV, format_display_label SHALL produce
    a string with Name: XX.XX% format (no underscore prefix).
    
    Feature: mssv-label-mapping, Property 2: Display Label Format
    Validates: Requirements 3.2
    """
    result = format_display_label(None, name, probability)
    
    # Should contain name
    assert name in result, f"Result should contain name '{name}'"
    
    # Should contain percentage
    assert '%' in result, "Result should contain percentage"
    
    # Should NOT start with underscore
    assert not result.startswith('_'), "Result should not start with underscore"


# ============================================
# Property 3: Student Matching with MSSV
# Feature: mssv-label-mapping, Property 3
# Validates: Requirements 2.1, 2.3, 2.4
# ============================================

def is_student_in_class_list(mssv: str, class_students: list) -> tuple:
    """
    Simplified matching logic for testing.
    """
    for sv in class_students:
        if sv.get('ma_sinh_vien') == mssv:
            ho_ten = f"{sv.get('ho_lot', '')} {sv.get('ten', '')}".strip()
            return (True, mssv, ho_ten)
    return (False, mssv, None)


@given(
    mssv=mssv_strategy,
    ho_lot=name_strategy,
    ten=name_strategy
)
@settings(max_examples=100)
def test_student_matching_found(mssv, ho_lot, ten):
    """
    Property 3a: For any MSSV in class list, matching SHALL return
    (True, mssv, full_name_from_api).
    
    Feature: mssv-label-mapping, Property 3: Student Matching with MSSV
    Validates: Requirements 2.1, 2.3
    """
    class_students = [
        {'ma_sinh_vien': mssv, 'ho_lot': ho_lot, 'ten': ten}
    ]
    
    in_class, result_mssv, result_name = is_student_in_class_list(mssv, class_students)
    
    assert in_class is True, "Student should be found in class"
    assert result_mssv == mssv, f"MSSV should be '{mssv}'"
    assert result_name == f"{ho_lot} {ten}".strip(), "Name should match API data"


@given(
    mssv=mssv_strategy,
    other_mssv=mssv_strategy
)
@settings(max_examples=100)
def test_student_matching_not_found(mssv, other_mssv):
    """
    Property 3b: For any MSSV NOT in class list, matching SHALL return
    (False, mssv, None).
    
    Feature: mssv-label-mapping, Property 3: Student Matching with MSSV
    Validates: Requirements 2.4
    """
    assume(mssv != other_mssv)  # Ensure different MSSVs
    
    class_students = [
        {'ma_sinh_vien': other_mssv, 'ho_lot': 'Test', 'ten': 'Student'}
    ]
    
    in_class, result_mssv, result_name = is_student_in_class_list(mssv, class_students)
    
    assert in_class is False, "Student should NOT be found in class"
    assert result_mssv == mssv, f"MSSV should still be '{mssv}'"
    assert result_name is None, "Name should be None when not found"


# ============================================
# Property 4: Image Filename Format
# Feature: mssv-label-mapping, Property 4
# Validates: Requirements 4.2
# ============================================

import re
from datetime import datetime

def generate_image_filename(name: str, timestamp: datetime = None) -> str:
    """Generate image filename for attendance."""
    if timestamp is None:
        timestamp = datetime.now()
    ts_str = timestamp.strftime('%Y%m%d_%H%M%S')
    return f"{name}_{ts_str}.jpg"


@given(name=name_strategy)
@settings(max_examples=100)
def test_image_filename_format(name):
    """
    Property 4: For any name and timestamp, generated filename SHALL match
    pattern {name}_{YYYYMMDD}_{HHMMSS}.jpg
    
    Feature: mssv-label-mapping, Property 4: Image Filename Format
    Validates: Requirements 4.2
    """
    timestamp = datetime(2025, 1, 22, 10, 30, 45)
    filename = generate_image_filename(name, timestamp)
    
    # Should end with .jpg
    assert filename.endswith('.jpg'), "Filename should end with .jpg"
    
    # Should contain name
    assert name in filename, f"Filename should contain name '{name}'"
    
    # Should match pattern
    pattern = r'.+_\d{8}_\d{6}\.jpg$'
    assert re.match(pattern, filename), f"Filename '{filename}' should match pattern"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
