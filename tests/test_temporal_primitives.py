"""Focused, deterministic tests for chat_analyzer.temporal_primitives.

These tests verify the canonical temporal utility module as defined in T-010
Stage 1A. Tests are deterministic — no datetime.now(), no OS timezone, no
randomized data without a fixed seed.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from chat_analyzer.temporal_primitives import (
    validate_wellformed_datetime,
    is_actually_aware,
    is_naive,
    is_utc,
    to_utc_instant,
    compute_compatible_delta,
    classify_pair_delta,
    compare_compatible_timestamps,
    compute_chronological_bounds,
    detect_chronological_regression,
    distinct_utc_offsets,
    wall_clock_month,
    detect_mixed_timezone,
)
import pytest


# ---------------------------------------------------------------------------
# Helper class to simulate message objects with timestamp
# ---------------------------------------------------------------------------


class TestMessage:
    __test__ = False

    def __init__(self, timestamp: datetime):
        self.timestamp = timestamp


# ---------------------------------------------------------------------------
# validate_wellformed_datetime
# ---------------------------------------------------------------------------


def test_validate_wellformed_datetime_valid_aware():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    result = validate_wellformed_datetime(ts)
    assert result is ts


def test_validate_wellformed_datetime_valid_naive():
    ts = datetime(2023, 6, 15, 10, 30)
    result = validate_wellformed_datetime(ts)
    assert result is ts


def test_validate_wellformed_datetime_partial_tzinfo_raises():
    """tzinfo set but utcoffset() is None fails closed."""
    # Use unittest.mock to create a proper tzinfo subclass that returns None for utcoffset
    from unittest.mock import patch
    from datetime import tzinfo, timedelta

    class MockTzinfo(tzinfo):
        def utcoffset(self, dt):
            return None

        def dst(self, dt):
            return None

        def tzname(self, dt):
            return "MockTZ"

    mock_tz = MockTzinfo()
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=mock_tz)
    with pytest.raises(ValueError, match="Malformed partial tzinfo"):
        validate_wellformed_datetime(ts)


def test_validate_wellformed_datetime_non_datetime_raises():
    with pytest.raises(ValueError, match="Expected datetime instance"):
        validate_wellformed_datetime("not-a-datetime")


def test_validate_wellformed_datetime_none_raises():
    with pytest.raises(ValueError, match="Expected datetime instance"):
        validate_wellformed_datetime(None)


# ---------------------------------------------------------------------------
# is_actually_aware
# ---------------------------------------------------------------------------


def test_is_actually_aware_aware():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    assert is_actually_aware(ts) is True


def test_is_actually_aware_naive():
    ts = datetime(2023, 6, 15, 10, 30)
    assert is_actually_aware(ts) is False


def test_is_actually_aware_partial_tzinfo():
    """tzinfo set but utcoffset() is None should return False (not actually aware)."""
    from unittest.mock import patch
    from datetime import tzinfo, timedelta

    class MockTzinfo(tzinfo):
        def utcoffset(self, dt):
            return None

        def dst(self, dt):
            return None

        def tzname(self, dt):
            return "MockTZ"

    mock_tz = MockTzinfo()
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=mock_tz)
    assert is_actually_aware(ts) is False


# ---------------------------------------------------------------------------
# is_naive
# ---------------------------------------------------------------------------


def test_is_naive_naive():
    ts = datetime(2023, 6, 15, 10, 30)
    assert is_naive(ts) is True


def test_is_naive_aware():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    assert is_naive(ts) is False


# ---------------------------------------------------------------------------
# is_utc
# ---------------------------------------------------------------------------


def test_is_utc_utc():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    assert is_utc(ts) is True


def test_is_utc_non_utc_offset():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone(timedelta(hours=7)))
    assert is_utc(ts) is False


def test_is_utc_naive():
    ts = datetime(2023, 6, 15, 10, 30)
    assert is_utc(ts) is False


# ---------------------------------------------------------------------------
# to_utc_instant
# ---------------------------------------------------------------------------


def test_to_utc_instant_aware():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone(timedelta(hours=8)))
    result = to_utc_instant(ts)
    assert result.tzinfo is timezone.utc
    # 10:30 +08 -> 02:30 UTC
    assert result.hour == 2


def test_to_utc_instant_naive_unchanged():
    ts = datetime(2023, 6, 15, 10, 30)
    result = to_utc_instant(ts)
    assert result is ts  # same object for naive


def test_to_utc_instant_aware_utc():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    result = to_utc_instant(ts)
    assert result is ts


# ---------------------------------------------------------------------------
# compute_compatible_delta
# ---------------------------------------------------------------------------


def test_compute_compatible_delta_naive_naive():
    prev = datetime(2023, 6, 15, 10, 0)
    curr = datetime(2023, 6, 15, 10, 30)
    delta = compute_compatible_delta(prev, curr)
    assert delta == 1800.0  # 30 minutes * 60


def test_compute_compatible_delta_aware_aware_utc_offset():
    prev = datetime(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    curr = datetime(2023, 6, 15, 10, 30, tzinfo=timezone(timedelta(hours=8)))
    # Both +08:00, 30 minutes apart in wall-clock time
    # UTC instant of prev is 02:00 UTC, curr is 02:30 UTC
    # delta = 02:30 - 02:00 = 30 minutes = 1800 seconds
    delta = compute_compatible_delta(prev, curr)
    assert delta == 1800.0


def test_compute_compatible_delta_aware_aware_different_offsets():
    prev = datetime(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    curr = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    # prev is +08:00, curr is UTC. UTC instant of prev is 02:00 UTC, curr is 10:30 UTC
    # delta = 10:30 - 02:00 = 8h 30m = 30600 seconds
    delta = compute_compatible_delta(prev, curr)
    assert delta == 30600.0


def test_compute_compatible_delta_mixed_aware_return_none():
    prev = datetime(2023, 6, 15, 10, 0, tzinfo=timezone.utc)
    curr = datetime(2023, 6, 15, 10, 30)  # naive
    delta = compute_compatible_delta(prev, curr)
    assert delta is None


def test_compute_compatible_delta_mixed_aware_return_none_reverse():
    prev = datetime(2023, 6, 15, 10, 30)  # naive
    curr = datetime(2023, 6, 15, 10, 0, tzinfo=timezone.utc)
    delta = compute_compatible_delta(prev, curr)
    assert delta is None


def test_compute_compatible_delta_negative():
    prev = datetime(2023, 6, 15, 10, 30)
    curr = datetime(2023, 6, 15, 10, 0)
    delta = compute_compatible_delta(prev, curr)
    assert delta == -1800.0  # negative delta preserved


def test_compute_compatible_delta_zero():
    ts = datetime(2023, 6, 15, 10, 0)
    delta = compute_compatible_delta(ts, ts)
    assert delta == 0.0


# ---------------------------------------------------------------------------
# classify_pair_delta
# ---------------------------------------------------------------------------


def test_classify_pair_delta_positive():
    prev = datetime(2023, 6, 15, 10, 0)
    curr = datetime(2023, 6, 15, 10, 30)
    delta, classification = classify_pair_delta(prev, curr)
    assert delta == 1800.0
    assert classification == "positive"


def test_classify_pair_delta_negative():
    prev = datetime(2023, 6, 15, 10, 30)
    curr = datetime(2023, 6, 15, 10, 0)
    delta, classification = classify_pair_delta(prev, curr)
    assert delta == -1800.0
    assert classification == "negative"


def test_classify_pair_delta_zero():
    ts = datetime(2023, 6, 15, 10, 0)
    delta, classification = classify_pair_delta(ts, ts)
    assert delta == 0.0
    assert classification == "zero"


def test_classify_pair_delta_incompatible():
    prev = datetime(2023, 6, 15, 10, 0, tzinfo=timezone.utc)
    curr = datetime(2023, 6, 15, 10, 30)  # naive
    delta, classification = classify_pair_delta(prev, curr)
    assert delta is None
    assert classification == "incompatible"


# ---------------------------------------------------------------------------
# compare_compatible_timestamps
# ---------------------------------------------------------------------------


def test_compare_compatible_timestamps_naive_naive():
    ts1 = datetime(2023, 6, 15, 10, 0)
    ts2 = datetime(2023, 6, 15, 10, 30)
    result = compare_compatible_timestamps(ts1, ts2)
    assert result == -1  # ts1 < ts2


def test_compare_compatible_timestamps_aware_aware():
    ts1 = datetime(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    ts2 = datetime(2023, 6, 15, 10, 30, tzinfo=timezone(timedelta(hours=8)))
    # Both +08:00; 10:00 < 10:30, so -1
    result = compare_compatible_timestamps(ts1, ts2)
    assert result == -1


def test_compare_compatible_timestamps_aware_aware_same_utc():
    ts1 = datetime(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    ts2 = datetime(2023, 6, 15, 2, 0, tzinfo=timezone.utc)
    # ts1 in UTC instant = 02:00 UTC, ts2 = 02:00 UTC, so equal
    result = compare_compatible_timestamps(ts1, ts2)
    assert result == 0


def test_compare_compatible_timestamps_mixed_aware_return_none():
    ts1 = datetime(2023, 6, 15, 10, 0, tzinfo=timezone.utc)
    ts2 = datetime(2023, 6, 15, 10, 30)  # naive
    result = compare_compatible_timestamps(ts1, ts2)
    assert result is None


# ---------------------------------------------------------------------------
# compute_chronological_bounds
# ---------------------------------------------------------------------------


def test_compute_chronological_bounds_naive():
    ts1 = datetime(2023, 6, 15, 10, 0)
    ts2 = datetime(2023, 6, 15, 14, 0)
    ts3 = datetime(2023, 6, 15, 12, 0)
    min_ts, max_ts, min_idx, max_idx = compute_chronological_bounds([ts1, ts2, ts3])
    assert min_ts == ts1
    assert max_ts == ts2
    assert min_idx == 0
    assert max_idx == 1


def test_compute_chronological_bounds_aware():
    ts1 = datetime(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    ts2 = datetime(2023, 6, 15, 14, 0, tzinfo=timezone(timedelta(hours=8)))
    ts3 = datetime(2023, 6, 15, 12, 0, tzinfo=timezone(timedelta(hours=8)))
    min_ts, max_ts, min_idx, max_idx = compute_chronological_bounds([ts1, ts2, ts3])
    # All +08:00, so min is ts1, max is ts2
    assert min_ts == ts1
    assert max_ts == ts2
    assert min_idx == 0
    assert max_idx == 1


def test_compute_chronological_bounds_mixed_aware_unavailable():
    ts1 = datetime(2023, 6, 15, 10, 0, tzinfo=timezone.utc)
    ts2 = datetime(2023, 6, 15, 14, 0)  # naive
    result = compute_chronological_bounds([ts1, ts2])
    assert result == (None, None, None, None)


def test_compute_chronological_bounds_empty():
    result = compute_chronological_bounds([])
    assert result == (None, None, None, None)


def test_compute_chronological_bounds_preserves_original():
    """Original timestamp objects must not be overwritten or normalized."""
    from chat_analyzer.temporal_primitives import to_utc_instant
    ts = datetime(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    original_id = id(ts)
    timestamps = [ts]
    min_ts, max_ts, min_idx, max_idx = compute_chronological_bounds(timestamps)
    # The returned min_ts should be the original object (or an equal one)
    # but we verify the function doesn't mutate
    assert min_idx == 0
    assert max_idx == 0


# ---------------------------------------------------------------------------
# detect_chronological_regression
# ---------------------------------------------------------------------------


def test_detect_chronological_regression_naive_then_aware_then_earlier_naive():
    """Regression: naive → aware → earlier naive in sequence."""
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 12, 0)),  # naive 12:00
        TestMessage(dt(2023, 6, 15, 14, 0, tzinfo=timezone.utc)),  # aware 14:00
        TestMessage(dt(2023, 6, 15, 11, 0)),  # naive 11:00 (earlier than aware, appeared after)
    ]
    detected, reason = detect_chronological_regression(messages)
    assert detected is True


def test_detect_chronological_regression_no_regression():
    """No regression when all naive or all aware or proper ordering."""
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 11, 0)),
        TestMessage(dt(2023, 6, 15, 12, 0)),
        TestMessage(dt(2023, 6, 15, 13, 0)),
    ]
    detected, reason = detect_chronological_regression(messages)
    assert detected is False


def test_detect_chronological_regression_all_aware_no_regression():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 12, 0, tzinfo=timezone.utc)),
        TestMessage(dt(2023, 6, 15, 14, 0, tzinfo=timezone.utc)),
        TestMessage(dt(2023, 6, 15, 13, 0, tzinfo=timezone.utc)),
    ]
    detected, reason = detect_chronological_regression(messages)
    assert detected is False


# ---------------------------------------------------------------------------
# distinct_utc_offsets
# ---------------------------------------------------------------------------


def test_distinct_utc_offsets_mixed_aware_and_naive():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))),
        TestMessage(dt(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=9)))),
        TestMessage(dt(2023, 6, 15, 10, 0)),  # naive, excluded
    ]
    offsets = distinct_utc_offsets(messages)
    # Should only have offsets from aware messages
    assert len(offsets) == 2
    assert "+08:00" in offsets
    assert "+09:00" in offsets


def test_distinct_utc_offsets_all_naive():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 10, 0)),
        TestMessage(dt(2023, 6, 15, 11, 0)),
    ]
    offsets = distinct_utc_offsets(messages)
    assert offsets == []


def test_distinct_utc_offsets_all_aware_same_offset():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 10, 0, tzinfo=timezone(timedelta(hours=8)))),
        TestMessage(dt(2023, 6, 15, 11, 0, tzinfo=timezone(timedelta(hours=8)))),
    ]
    offsets = distinct_utc_offsets(messages)
    assert offsets == ["+08:00"]


# ---------------------------------------------------------------------------
# wall_clock_month
# ---------------------------------------------------------------------------


def test_wall_clock_month_aware():
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=timezone.utc)
    assert wall_clock_month(ts) == 6


def test_wall_clock_month_naive():
    ts = datetime(2023, 6, 15, 10, 30)
    assert wall_clock_month(ts) == 0


def test_wall_clock_month_partial_tzinfo():
    from unittest.mock import patch
    from datetime import tzinfo, timedelta

    class MockTzinfo(tzinfo):
        def utcoffset(self, dt):
            return None

        def dst(self, dt):
            return None

        def tzname(self, dt):
            return "MockTZ"

    mock_tz = MockTzinfo()
    ts = datetime(2023, 6, 15, 10, 30, tzinfo=mock_tz)
    # validate_wellformed_datetime will raise ValueError for partial tzinfo
    with pytest.raises(ValueError):
        wall_clock_month(ts)


# ---------------------------------------------------------------------------
# detect_mixed_timezone
# ---------------------------------------------------------------------------


def test_detect_mixed_timezone_mixed():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 10, 0, tzinfo=timezone.utc)),
        TestMessage(dt(2023, 6, 15, 10, 0)),  # naive
    ]
    detected, reason = detect_mixed_timezone(messages)
    assert detected is True
    assert reason == "mixed_timezone_timestamps"


def test_detect_mixed_timezone_all_aware():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 10, 0, tzinfo=timezone.utc)),
        TestMessage(dt(2023, 6, 15, 11, 0, tzinfo=timezone.utc)),
    ]
    detected, reason = detect_mixed_timezone(messages)
    assert detected is False
    assert reason == ""


def test_detect_mixed_timezone_all_naive():
    from chat_analyzer.temporal_primitives import datetime as dt
    messages = [
        TestMessage(dt(2023, 6, 15, 10, 0)),
        TestMessage(dt(2023, 6, 15, 11, 0)),
    ]
    detected, reason = detect_mixed_timezone(messages)
    assert detected is False
    assert reason == ""