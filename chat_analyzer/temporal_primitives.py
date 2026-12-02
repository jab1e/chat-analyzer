"""Shared, deterministic UTC-normalized temporal arithmetic for Chat Analyzer v3.

This module provides canonical temporal primitives used across all analysis modules.
It is a standard-library-only leaf module that does not import internal Chat Analyzer modules.

All functions handle naive and aware timestamps explicitly, with fail-closed
behavior for mixed awareness and malformed partial tzinfo.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any, List, Optional, Tuple, Union


def validate_wellformed_datetime(ts: Any) -> datetime:
    """Validate ts is a datetime without partial tzinfo (tzinfo set but utcoffset is None).

    Raises ValueError for malformed partial tzinfo.
    Returns ts unchanged if valid.

    This is the canonical validation function for all temporal primitives.
    Partial tzinfo (tzinfo is not None but utcoffset() is None) fails closed
    with a consistent ValueError.
    """
    if not isinstance(ts, datetime):
        raise ValueError(f"Expected datetime instance, got {type(ts).__name__}")
    if ts.tzinfo is not None and ts.utcoffset() is None:
        raise ValueError("Malformed partial tzinfo: utcoffset() returned None")
    return ts


def is_actually_aware(ts: datetime) -> bool:
    """Derive actual timezone awareness directly from a datetime object.

    Returns True if timestamp.tzinfo is not None and utcoffset() is not None.
    This is the ground-truth check, independent of any stored metadata.
    """
    return ts.tzinfo is not None and ts.utcoffset() is not None


def is_naive(ts: datetime) -> bool:
    """Return True if timestamp.tzinfo is None."""
    return ts.tzinfo is None


def is_utc(ts: datetime) -> bool:
    """Return True if timestamp.tzinfo is UTC (ZoneInfo with utcoffset() == 0)."""
    if not is_actually_aware(ts):
        return False
    offset = ts.utcoffset()
    return offset is not None and offset.total_seconds() == 0


def to_utc_instant(ts: datetime) -> datetime:
    """Convert an aware timestamp to a UTC instant.

    Leaves naive timestamps unchanged.
    Raises ValueError for mixed naive/aware usage or malformed tzinfo.
    """
    validate_wellformed_datetime(ts)
    if is_actually_aware(ts):
        return ts.astimezone(timezone.utc)
    return ts


def compute_compatible_delta(
    prev_ts: datetime, curr_ts: datetime
) -> Optional[float]:
    """Compute (curr_ts - prev_ts) in seconds when awareness matches, else None.

    Naive-naive: direct wall-clock subtraction.
    Aware-aware: convert both to UTC before subtraction.
    Mixed naive-aware: return None (never trigger TypeError).
    Partial tzinfo: fail closed with ValueError (validated first).
    """
    validate_wellformed_datetime(prev_ts)
    validate_wellformed_datetime(curr_ts)

    prev_aware = is_actually_aware(prev_ts)
    curr_aware = is_actually_aware(curr_ts)

    if prev_aware != curr_aware:
        # Mixed awareness: return None, never raise TypeError
        return None

    if curr_aware:
        # Aware-aware: convert both to UTC before subtraction
        return (curr_ts.astimezone(timezone.utc) - prev_ts.astimezone(timezone.utc)).total_seconds()
    else:
        # Naive-naive: direct wall-clock subtraction
        return (curr_ts - prev_ts).total_seconds()


def classify_pair_delta(
    prev_ts: datetime, curr_ts: datetime
) -> Tuple[Optional[float], str]:
    """Compute and classify the delta between two timestamps.

    Returns (delta_seconds, classification) where classification is one of:
    - "positive": delta > 0
    - "zero": delta == 0
    - "negative": delta < 0
    - "incompatible": mixed awareness (delta is None)

    The classification preserves the exact negative value when delta < 0.
    """
    delta = compute_compatible_delta(prev_ts, curr_ts)

    if delta is None:
        return None, "incompatible"

    if delta > 0:
        return delta, "positive"
    elif delta == 0:
        return 0.0, "zero"
    else:
        return delta, "negative"


def compare_compatible_timestamps(
    ts1: datetime, ts2: datetime
) -> Optional[int]:
    """Compare two timestamps and return -1, 0, or 1 when compatible, else None.

    Naive-naive: direct wall-clock comparison.
    Aware-aware: convert both to UTC before comparison.
    Mixed naive-aware: return None (never trigger TypeError).
    """
    validate_wellformed_datetime(ts1)
    validate_wellformed_datetime(ts2)

    ts1_aware = is_actually_aware(ts1)
    ts2_aware = is_actually_aware(ts2)

    if ts1_aware != ts2_aware:
        # Mixed awareness: return None
        return None

    if ts1_aware:
        # Aware-aware: convert both to UTC
        ts1_utc = to_utc_instant(ts1)
        ts2_utc = to_utc_instant(ts2)
        if ts1_utc < ts2_utc:
            return -1
        elif ts1_utc > ts2_utc:
            return 1
        else:
            return 0
    else:
        # Naive-naive: direct comparison
        if ts1 < ts2:
            return -1
        elif ts1 > ts2:
            return 1
        else:
            return 0


def compute_chronological_bounds(
    timestamps: List[datetime],
) -> Tuple[Optional[datetime], Optional[datetime], Optional[int], Optional[int]]:
    """Compute chronological (min, max) bounds from a list of timestamps.

    Returns (min_ts, max_ts, min_index, max_index) where indices are positions
    in the original input list. Returns (None, None, None, None) for empty input.

    Required invariants:
    - Must never depend on input sorting or mutate original timestamps.
    - Mixed-awareness chronological bounds: return unavailable bounds rather than
      inventing a timezone.
    - Original timestamp representation: do not overwrite or normalize the original
      Message timestamp object.
    - Offset precision: preserve exact UTC offset values. Do not round offset metadata.

    For mixed naive/aware input, returns (None, None, None, None) to avoid inventing
    a timezone or making assumptions about offset equivalence.
    """
    if not timestamps:
        return (None, None, None, None)

    # Validate all timestamps first
    validated: List[datetime] = []
    for ts in timestamps:
        validate_wellformed_datetime(ts)
        validated.append(ts)

    # Check for mixed awareness
    has_naive = any(not is_actually_aware(ts) for ts in validated)
    has_aware = any(is_actually_aware(ts) for ts in validated)

    if has_naive and has_aware:
        # Mixed naive/aware: return unavailable bounds
        return (None, None, None, None)

    # All naive or all aware: compute bounds
    # Use to_utc_instant for aware timestamps to preserve offset precision
    if has_aware:
        # Convert all to UTC for comparison, but preserve original references
        utc_timestamps = [to_utc_instant(ts) for ts in validated]
    else:
        utc_timestamps = validated

    # Find min and max without sorting the original list
    min_ts = utc_timestamps[0]
    max_ts = utc_timestamps[0]
    min_idx = 0
    max_idx = 0

    for i, ts in enumerate(utc_timestamps):
        if ts < min_ts:
            min_ts = ts
            min_idx = i
        if ts > max_ts:
            max_ts = ts
            max_idx = i

    # Return the ORIGINAL timestamps (not converted), with their original indices
    return (validated[min_idx], validated[max_idx], min_idx, max_idx)


def detect_chronological_regression(
    messages: List[Any],
) -> Tuple[bool, str]:
    """Detect naive → aware → earlier naive regressions in a message sequence.

    Required invariants:
    - Detects naive → aware → earlier naive regressions.
    - Does not lose previous naive or aware high-water marks (PO-DUR-1).
    - An awareness switch must not erase previous temporal ordering knowledge.

    Returns (True, reason) if a regression is detected, (False, "") otherwise.
    A regression occurs when:
    - A naive message appears after an aware message, AND
    - The naive message's wall-clock timestamp is earlier than the most recent
      aware message's wall-clock timestamp.

    The function maintains separate high-water marks for naive and aware timestamps.
    """
    if not messages:
        return (False, "")

    # Track high-water marks independently - store wall-clock tuples for comparison
    last_naive_wall: Optional[Tuple[int, ...]] = None
    last_naive_ts: Optional[datetime] = None
    last_aware_wall: Optional[Tuple[int, ...]] = None
    last_aware_ts: Optional[datetime] = None
    last_naive_idx: Optional[int] = None
    last_aware_idx: Optional[int] = None

    for i, msg in enumerate(messages):
        # Get the timestamp from the message
        ts = msg.timestamp if hasattr(msg, "timestamp") else msg[0]

        validate_wellformed_datetime(ts)
        actual_aware = is_actually_aware(ts)

        # Extract wall-clock components (year, month, day, hour, minute, second, microsecond)
        wall = (ts.year, ts.month, ts.day, ts.hour, ts.minute, ts.second, ts.microsecond)

        if actual_aware:
            # Update aware high-water mark
            if last_aware_wall is None or wall > last_aware_wall:
                last_aware_wall = wall
                last_aware_ts = ts
                last_aware_idx = i
        else:
            # Naive message
            # Check if there's an aware high-water mark that is later in wall-clock terms
            if last_aware_wall is not None and last_aware_idx is not None and last_aware_idx < i:
                # An aware message was seen earlier, and now a naive message appears after it.
                # Check if the naive message's wall-clock time is earlier than the aware
                # message's wall-clock time.
                if wall < last_aware_wall:
                    return (True, "naive_aware_regression")

            # Update naive high-water mark
            if last_naive_wall is None or wall > last_naive_wall:
                last_naive_wall = wall
                last_naive_ts = ts
                last_naive_idx = i

    return (False, "")


def distinct_utc_offsets(messages: List[Any]) -> List[str]:
    """Return sorted list of distinct UTC offset strings from a list of messages.

    Counts distinct offset values, not time zones. A single ZoneInfo may use
    different offsets because of DST (PO-TZ-1).

    Returns sorted list of offset strings like ["+07:00", "+08:00"].
    Naive messages are excluded from offset counting.
    """
    offsets: set = set()
    for msg in messages:
        ts = msg.timestamp if hasattr(msg, "timestamp") else msg[0]
        if is_actually_aware(ts):
            offset = ts.utcoffset()
            if offset is not None:
                total = offset.total_seconds()
                # Format offset as ±HH:MM
                sign = "+" if total >= 0 else "-"
                total = abs(total)
                hours = int(total // 3600)
                minutes = int((total % 3600) // 60)
                offset_str = f"{sign}{hours:02d}:{minutes:02d}"
                offsets.add(offset_str)
    return sorted(offsets)


def wall_clock_month(ts: datetime) -> int:
    """Return wall_clock_month bucket (1-12) for aware timestamps.

    Preserves T-007 behavior (PO-TZ-1). For naive timestamps, returns 0.
    """
    validate_wellformed_datetime(ts)
    if is_actually_aware(ts):
        return ts.month
    return 0


def detect_mixed_timezone(messages: List[Any]) -> Tuple[bool, str]:
    """Detect if messages have mixed naive/aware timestamps.

    Returns (True, 'mixed_timezone_timestamps') if mixed naive/aware exist.
    Returns (False, "") if all messages have same awareness or all naive.
    """
    has_naive = any(not is_actually_aware(msg.timestamp if hasattr(msg, "timestamp") else msg[0]) for msg in messages)
    has_aware = any(is_actually_aware(msg.timestamp if hasattr(msg, "timestamp") else msg[0]) for msg in messages)

    if has_naive and has_aware:
        return (True, "mixed_timezone_timestamps")
    return (False, "")