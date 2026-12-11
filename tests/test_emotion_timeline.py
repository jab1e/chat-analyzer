"""Comprehensive unit and integration tests for T-007 Emotion Timeline (BUG-005)."""

from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from typing import List, Optional

import pytest

from chat_analyzer.analysis.analyzer import (
    ChatAnalyzer,
    MIN_MONTHLY_MESSAGES,
    _extract_lexical_signals,
    _normalize_text_for_lexicon,
)
from chat_analyzer.cli import main as main_cli
from chat_analyzer.cli import privacy_cli
from chat_analyzer.models import AnalysisKey, AnalysisResult, Message, MessageType
from chat_analyzer.parsers import ChatParser
from chat_analyzer.reporting.markdown import ReportGenerator


def _make_msg(
    ts: datetime,
    sender: str,
    content: str,
    msg_type: MessageType = MessageType.TEXT,
) -> Message:
    return Message(
        timestamp=ts,
        sender=sender,
        content=content,
        raw_line=f"[{ts.strftime('%d/%m/%y, %H.%M.%S')}] {sender}: {content}",
        is_question="?" in content,
        word_count=len(content.split()),
        char_count=len(content),
        message_type=msg_type,
    )


def _make_month_msgs(
    year: int,
    month: int,
    total: int,
    pos_count: int = 0,
    neg_count: int = 0,
    sender_a: str = "Alice",
    sender_b: str = "Bob",
) -> List[Message]:
    """Build `total` TEXT messages in (year, month) with exact pos/neg message counts."""
    assert pos_count + neg_count <= total
    msgs: List[Message] = []
    base = datetime(year, month, 1, 9, 0, 0)
    for i in range(total):
        sender = sender_a if i % 2 == 0 else sender_b
        if i < pos_count:
            content = "senang sekali hari ini"
        elif i < pos_count + neg_count:
            content = "sedih banget hari ini"
        else:
            content = "biasa saja laporan harian"
        msgs.append(_make_msg(base + timedelta(hours=i), sender, content))
    return msgs


def _make_dummy_parser(messages: List[Message]) -> ChatParser:
    parser = ChatParser()
    parser.messages = list(messages)
    parser.all_messages = list(messages)
    parser.participants = sorted({m.sender for m in messages})
    parser.format_detected = "test_fixture"
    return parser


def _render_report(
    results: List[AnalysisResult],
    messages: Optional[List[Message]] = None,
) -> str:
    parser = _make_dummy_parser(messages or [])
    return ReportGenerator(results, parser).generate()


# ---------------------------------------------------------------------------
# 1. Core Denominators, Empty Input & Small-Sample Behavior (BUG-005 / FR-4)
# ---------------------------------------------------------------------------


def test_empty_messages_clean_output_and_no_trailing_space():
    analyzer = ChatAnalyzer([], set())
    res = analyzer.analyze_emotion_timeline()
    f = res.findings

    assert res.key == AnalysisKey.EMOTION_TIMELINE
    assert res.name == "Tren Emosi (Heuristik Leksikal)"
    assert f["timeline"] == []
    assert f["trend"] == "Data tidak cukup untuk tren bulanan"
    assert f["trend_direction"] is None
    assert f["trend_available"] is False
    assert f["trend_unavailable_reason"] == "insufficient_qualifying_months"
    assert f["min_monthly_messages"] == MIN_MONTHLY_MESSAGES == 5
    assert f["total_months"] == 0
    assert f["qualifying_months"] == 0
    assert f["low_sample_months"] == 0
    assert f["qualifying_span_months"] == 0
    assert f["metric_definition"] == "per_message_presence_rate"
    assert f["trend_weighting_method"] == "equal_month_weight"
    assert f["pos_slope_per_month"] == 0.0
    assert f["neg_slope_per_month"] == 0.0
    assert f["net_slope_per_month"] == 0.0
    assert f["pos_fitted_change"] == 0.0
    assert f["neg_fitted_change"] == 0.0
    assert f["net_fitted_change"] == 0.0
    assert f["mixed_timezone_timestamps"] is False
    assert f["timestamp_bucketing_policy"] == "wall_clock_month"
    assert not res.insight.endswith(" ")
    assert res.insight.endswith(".")


def test_single_message_and_single_qualifying_month():
    # 1 message total
    one_msg = [_make_msg(datetime(2026, 1, 10, 10, 0), "Alice", "senang")]
    res1 = ChatAnalyzer(one_msg, {"Alice"}).analyze_emotion_timeline()
    assert res1.findings["trend_available"] is False
    assert res1.findings["trend_direction"] is None
    assert res1.findings["qualifying_months"] == 0
    assert res1.findings["low_sample_months"] == 1
    assert res1.findings["qualifying_span_months"] == 0

    # 1 qualifying month (>= 5 messages)
    one_month = _make_month_msgs(2026, 1, total=6, pos_count=3)
    res2 = ChatAnalyzer(one_month, {"Alice", "Bob"}).analyze_emotion_timeline()
    assert res2.findings["trend_available"] is False
    assert res2.findings["trend_direction"] is None
    assert res2.findings["qualifying_months"] == 1
    assert res2.findings["qualifying_span_months"] == 0


def test_denominator_consistency_overall_and_senders():
    base = datetime(2026, 1, 5, 9, 0)
    msgs = [
        # Alice: 4 messages -> 2 pos, 1 neg, 1 neutral
        _make_msg(base + timedelta(hours=0), "Alice", "senang banget"),
        _make_msg(base + timedelta(hours=1), "Alice", "bahagia sekali"),
        _make_msg(base + timedelta(hours=2), "Alice", "sedih banget"),
        _make_msg(base + timedelta(hours=3), "Alice", "rapat jam tiga"),
        # Bob: 2 neutral messages -> 0 pos, 0 neg (must STILL be retained in senders!)
        _make_msg(base + timedelta(hours=4), "Bob", "oke siap"),
        _make_msg(base + timedelta(hours=5), "Bob", "sudah dikirim"),
    ]
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    row = res.findings["timeline"][0]

    assert row["total_messages"] == 6
    assert row["pos_messages"] == 2
    assert row["neg_messages"] == 1
    assert row["pos_ratio"] == round(2 / 6, 2)
    assert row["neg_ratio"] == round(1 / 6, 2)
    assert row["net_ratio"] == round((2 - 1) / 6, 2)
    assert 0.0 <= row["pos_ratio"] <= 1.0
    assert 0.0 <= row["neg_ratio"] <= 1.0
    assert -1.0 <= row["net_ratio"] <= 1.0

    # Alice per-sender ratios use the exact same per-message presence rate formula
    alice = row["senders"]["Alice"]
    assert alice["total_messages"] == 4
    assert alice["pos_messages"] == 2
    assert alice["neg_messages"] == 1
    assert alice["pos_ratio"] == 0.5
    assert alice["neg_ratio"] == 0.25
    assert alice["net_ratio"] == 0.25

    # Bob 0-hit TEXT sender is retained with 0.0 ratios
    assert "Bob" in row["senders"]
    bob = row["senders"]["Bob"]
    assert bob["total_messages"] == 2
    assert bob["pos_messages"] == 0
    assert bob["neg_messages"] == 0
    assert bob["pos_hits"] == 0
    assert bob["neg_hits"] == 0
    assert bob["pos_ratio"] == 0.0
    assert bob["neg_ratio"] == 0.0
    assert bob["net_ratio"] == 0.0


def test_multiple_hits_single_message_bounded_to_one():
    base = datetime(2026, 2, 1, 10, 0)
    msgs = [
        _make_msg(base, "Alice", "senang bahagia cinta love happy 😊❤️"),
        _make_msg(base + timedelta(hours=1), "Bob", "senang tapi sedih 😭"),
    ]
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    row = res.findings["timeline"][0]

    assert row["pos_hits"] == 8  # 7 from Alice + 1 from Bob
    assert row["neg_hits"] == 2  # 2 from Bob (sedih + 😭)
    assert row["pos_messages"] == 2
    assert row["neg_messages"] == 1
    assert row["pos_ratio"] == 1.0  # bounded to <= 1.0 despite 8 hits in 2 messages
    assert row["neg_ratio"] == 0.5
    assert row["net_ratio"] == 0.5

    assert row["senders"]["Alice"]["pos_hits"] == 7
    assert row["senders"]["Alice"]["pos_messages"] == 1
    assert row["senders"]["Alice"]["pos_ratio"] == 1.0
    assert row["senders"]["Bob"]["pos_ratio"] == 1.0
    assert row["senders"]["Bob"]["neg_ratio"] == 1.0
    assert row["senders"]["Bob"]["net_ratio"] == 0.0


# ---------------------------------------------------------------------------
# 2. B1 — Single-Metric Net Classification & Accurate Framing
# ---------------------------------------------------------------------------


def test_b1_net_balance_single_basis_pos_drop_only():
    # pos_ratio drops 0.50 -> 0.10 while neg_ratio stays flat at 0.0
    msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=5, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=3, neg_count=0)
        + _make_month_msgs(2026, 3, total=10, pos_count=1, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert f["trend_available"] is True
    assert f["trend_direction"] == "negative"
    assert f["trend"] == "Keseimbangan leksikal bersih bergeser ke arah sinyal negatif seiring waktu"
    assert f["neg_fitted_change"] == 0.0
    assert f["pos_fitted_change"] == -0.4
    assert f["net_fitted_change"] == -0.4


def test_b1_positive_shift_and_threshold_boundaries():
    # Exact +0.10 boundary: 0.20 -> 0.30
    msgs_boundary = (
        _make_month_msgs(2026, 1, total=10, pos_count=2, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=3, neg_count=0)
    )
    res_pos = ChatAnalyzer(msgs_boundary, {"Alice", "Bob"}).analyze_emotion_timeline()
    assert res_pos.findings["net_fitted_change"] == 0.1
    assert res_pos.findings["trend_direction"] == "positive"
    assert res_pos.findings["trend"] == (
        "Keseimbangan leksikal bersih bergeser ke arah sinyal positif seiring waktu"
    )

    # Below threshold (+0.05): 1/20 -> 2/20
    msgs_flat = (
        _make_month_msgs(2026, 1, total=20, pos_count=1, neg_count=0)
        + _make_month_msgs(2026, 2, total=20, pos_count=2, neg_count=0)
    )
    res_flat = ChatAnalyzer(msgs_flat, {"Alice", "Bob"}).analyze_emotion_timeline()
    assert res_flat.findings["net_fitted_change"] == 0.05
    assert res_flat.findings["trend_direction"] == "no_clear_linear_trend"
    assert res_flat.findings["trend"] == "Tidak ada tren linear yang jelas"

    # Exact -0.10 negative boundary: 0.30 -> 0.20
    msgs_neg_boundary = (
        _make_month_msgs(2026, 1, total=10, pos_count=3, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=2, neg_count=0)
    )
    res_neg = ChatAnalyzer(msgs_neg_boundary, {"Alice", "Bob"}).analyze_emotion_timeline()
    assert res_neg.findings["net_fitted_change"] == -0.1
    assert res_neg.findings["trend_direction"] == "negative"


def test_b1_equal_pos_and_neg_rise_no_clear_trend():
    # Both pos and neg rise by +0.30 (0.10 -> 0.40) => net stays 0.0
    msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=1, neg_count=1)
        + _make_month_msgs(2026, 2, total=10, pos_count=4, neg_count=4)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert f["pos_fitted_change"] == 0.3
    assert f["neg_fitted_change"] == 0.3
    assert f["net_fitted_change"] == 0.0
    assert f["trend_direction"] == "no_clear_linear_trend"
    assert f["trend"] == "Tidak ada tren linear yang jelas"


def test_b1_report_never_claims_neg_frequency_rose_when_only_net_fell():
    msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=5, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=1, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    md = _render_report([res], msgs)

    assert "Keseimbangan leksikal bersih (timeline):" in md
    assert "berkurangnya sinyal positif, meningkatnya sinyal negatif, atau keduanya" in md
    assert "biasanya titik balik hubungan" not in md
    assert "Tren emosi menurun" not in md


# ---------------------------------------------------------------------------
# 3. B2 — Calendar-Month OLS & Non-Contiguous Months
# ---------------------------------------------------------------------------


def test_b2_non_contiguous_jan_april_calendar_ols():
    msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=0, neg_count=0)
        + _make_month_msgs(2026, 4, total=10, pos_count=3, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert f["qualifying_months"] == 2
    assert f["qualifying_span_months"] == 3
    assert f["net_slope_per_month"] == 0.1
    assert f["net_fitted_change"] == 0.3
    assert f["pos_slope_per_month"] == 0.1
    assert f["pos_fitted_change"] == 0.3
    assert f["trend_direction"] == "positive"


def test_b2_excluded_low_sample_feb_mar_preserves_calendar_gap():
    msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=0, neg_count=0)
        + _make_month_msgs(2026, 2, total=2, pos_count=2, neg_count=0)
        + _make_month_msgs(2026, 3, total=3, pos_count=0, neg_count=3)
        + _make_month_msgs(2026, 4, total=10, pos_count=3, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert f["total_months"] == 4
    assert f["qualifying_months"] == 2
    assert f["low_sample_months"] == 2
    assert f["qualifying_span_months"] == 3
    assert f["net_slope_per_month"] == 0.1
    assert f["net_fitted_change"] == 0.3

    by_month = {row["month"]: row for row in f["timeline"]}
    assert by_month["2026-01"]["qualifying"] is True
    assert by_month["2026-01"]["low_sample"] is False
    assert by_month["2026-02"]["qualifying"] is False
    assert by_month["2026-02"]["low_sample"] is True
    assert by_month["2026-03"]["qualifying"] is False
    assert by_month["2026-03"]["low_sample"] is True
    assert by_month["2026-04"]["qualifying"] is True


def test_b2_cross_year_and_out_of_order_input_messages():
    # Supply 2026-02 before 2025-11 (gap = 3 calendar months)
    msgs = (
        _make_month_msgs(2026, 2, total=10, pos_count=3, neg_count=0)
        + _make_month_msgs(2025, 11, total=10, pos_count=0, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert [row["month"] for row in f["timeline"]] == ["2025-11", "2026-02"]
    assert f["qualifying_span_months"] == 3
    assert f["net_slope_per_month"] == 0.1
    assert f["net_fitted_change"] == 0.3


# ---------------------------------------------------------------------------
# 4. M1 — Category-Separated Unicode Normalization & Heart Variants
# ---------------------------------------------------------------------------


def test_m1_unicode_nbsp_tidak_senang_and_good_bye():
    assert _extract_lexical_signals("tidak\u202fsenang") == (0, 0)
    assert _extract_lexical_signals("good\u202fbye") == (1, 0)
    assert _extract_lexical_signals("goodbye") == (0, 0)
    assert _extract_lexical_signals("lovely") == (0, 0)
    assert _extract_lexical_signals("penyakit") == (0, 0)
    assert _extract_lexical_signals("terima\u00a0kasih") == (1, 0)
    assert _extract_lexical_signals("terima\u202fkasih") == (1, 0)


def test_case_insensitive_punctuation_multiline_and_no_content_leak():
    base = datetime(2026, 4, 1, 9, 0)
    msgs = [
        _make_msg(base + timedelta(hours=0), "Alice", "SENANG!!! Love? (MAKASIH, ya!)"),
        _make_msg(base + timedelta(hours=1), "Bob", "halo\nsenang\nbanget"),
        _make_msg(base + timedelta(hours=2), "Alice", "tidak\nsenang"),
        _make_msg(base + timedelta(hours=3), "Bob", "(sedih). secret_marker_token"),
        _make_msg(base + timedelta(hours=4), "Alice", "goodbye lovely penyakit"),
    ]
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    row = res.findings["timeline"][0]

    assert row["pos_messages"] == 3  # SENANG/Love/MAKASIH, halo\nsenang, and newline after tidak resets clause
    assert row["pos_hits"] == 5      # 3 from Alice + 1 from Bob + 1 from Alice newline
    assert row["neg_messages"] == 1
    assert row["neg_hits"] == 1
    assert row["pos_ratio"] == 0.6
    assert row["neg_ratio"] == 0.2
    # Aggregate outputs must not leak raw message snippets
    serialized = json.dumps(asdict(res), ensure_ascii=False)
    assert "secret_marker_token" not in serialized


def test_m1_zero_width_marks_and_heart_variation_selector():
    assert _extract_lexical_signals("\u200esenang\u200f") == (1, 0)
    assert _extract_lexical_signals("\ufeffbahagia\u200b") == (1, 0)
    # Variation selector U+FE0F is preserved by normalization
    assert "\ufe0f" in _normalize_text_for_lexicon("❤️")
    assert _extract_lexical_signals("❤️") == (1, 0)
    assert _extract_lexical_signals("❤") == (1, 0)


# ---------------------------------------------------------------------------
# 5. M2 — Wall-Clock Timezone Policy
# ---------------------------------------------------------------------------


def test_m2_mixed_naive_and_aware_wall_clock_month_buckets():
    tz_minus5 = timezone(timedelta(hours=-5))
    tz_plus7 = timezone(timedelta(hours=7))
    msgs = [
        _make_msg(datetime(2026, 1, 15, 10, 0), "Alice", "senang"),
        # 2026-01-31 23:30-05:00 is 2026-02-01 in UTC, but wall-clock month MUST remain 2026-01
        _make_msg(datetime(2026, 1, 31, 23, 30, tzinfo=tz_minus5), "Bob", "bagus"),
        # 2026-02-01 01:00+07:00 is 2026-01-31 in UTC, but wall-clock month MUST remain 2026-02
        _make_msg(datetime(2026, 2, 1, 1, 0, tzinfo=tz_plus7), "Alice", "sedih"),
    ]
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert f["mixed_timezone_timestamps"] is True
    assert f["timestamp_bucketing_policy"] == "wall_clock_month"
    assert [row["month"] for row in f["timeline"]] == ["2026-01", "2026-02"]
    assert f["timeline"][0]["total_messages"] == 2
    assert f["timeline"][1]["total_messages"] == 1
    assert "wall-clock" in res.insight.lower()


# ---------------------------------------------------------------------------
# 6. M3 — Lexical-Only Negation Guard & Emoji Policy
# ---------------------------------------------------------------------------


def test_m3_lexical_only_negation_and_adjacent_emojis():
    assert _extract_lexical_signals("tidak senang") == (0, 0)
    assert _extract_lexical_signals("tidak 😊") == (1, 0)
    assert _extract_lexical_signals("tidak senang 😊") == (1, 0)
    assert _extract_lexical_signals("makasih😊❤️") == (3, 0)
    # Negated negative word is suppressed, NEVER flipped to positive
    assert _extract_lexical_signals("tidak sedih") == (0, 0)
    assert _extract_lexical_signals("don't be happy") == (0, 0)
    assert _extract_lexical_signals("gak terlalu marah") == (0, 0)
    # Clause boundary resets negation window
    assert _extract_lexical_signals("tidak, aku senang") == (1, 0)
    assert _extract_lexical_signals("bukan. senang kok") == (1, 0)
    # 3 intervening words exceed 2-token negation window
    assert _extract_lexical_signals("tidak terlalu amat senang") == (1, 0)

    # Adjacent emoji message still yields pos_messages=1
    msgs = [_make_msg(datetime(2026, 3, 1, 12, 0), "Alice", "makasih😊❤️")]
    res = ChatAnalyzer(msgs, {"Alice"}).analyze_emotion_timeline()
    row = res.findings["timeline"][0]
    assert row["pos_hits"] == 3
    assert row["pos_messages"] == 1
    assert row["pos_ratio"] == 1.0


# ---------------------------------------------------------------------------
# 7. M4 — Provisional Minimum Sample Threshold Semantics
# ---------------------------------------------------------------------------


def test_m4_partial_boundary_months_and_all_below_threshold():
    assert MIN_MONTHLY_MESSAGES == 5
    assert ChatAnalyzer.MIN_MONTHLY_MESSAGES == 5

    # Extreme 1-msg boundary months (Jan: 100% neg, May: 100% pos) must NOT override flat qualifying core
    msgs = (
        _make_month_msgs(2026, 1, total=1, pos_count=0, neg_count=1)
        + _make_month_msgs(2026, 2, total=10, pos_count=2, neg_count=2)
        + _make_month_msgs(2026, 3, total=10, pos_count=2, neg_count=2)
        + _make_month_msgs(2026, 4, total=10, pos_count=2, neg_count=2)
        + _make_month_msgs(2026, 5, total=1, pos_count=1, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings
    assert f["total_months"] == 5
    assert f["qualifying_months"] == 3
    assert f["low_sample_months"] == 2
    assert f["net_fitted_change"] == 0.0
    assert f["trend_direction"] == "no_clear_linear_trend"

    # All months below threshold -> trend unavailable
    sparse_msgs = (
        _make_month_msgs(2026, 1, total=4, pos_count=4, neg_count=0)
        + _make_month_msgs(2026, 2, total=4, pos_count=0, neg_count=4)
    )
    res_sparse = ChatAnalyzer(sparse_msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    assert res_sparse.findings["trend_available"] is False
    assert res_sparse.findings["trend_direction"] is None
    assert res_sparse.findings["trend_unavailable_reason"] == "insufficient_qualifying_months"
    assert res_sparse.findings["qualifying_months"] == 0
    assert res_sparse.findings["low_sample_months"] == 2


def test_m4_no_statistical_reliability_claims_in_output():
    msgs = (
        _make_month_msgs(2026, 1, total=3, pos_count=2, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=4, neg_count=0)
        + _make_month_msgs(2026, 3, total=10, pos_count=1, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    md = _render_report([res], msgs)

    combined = "\n".join([res.description, res.insight, res.recommendation, md]).lower()
    assert "secara statistik andal" not in combined
    assert "statistically reliable" not in combined
    assert "biasanya titik balik hubungan" not in combined
    assert "3 (<5; di bawah ambang operasional)" in md


# ---------------------------------------------------------------------------
# 8. M5 — U-Shaped Nonlinear Trajectory & Report Caveat
# ---------------------------------------------------------------------------


def test_m5_u_shaped_series_no_clear_linear_trend_and_report_caveat():
    # Net ratios: [0.50, 0.10, 0.10, 0.50] => exact OLS slope = 0.0
    msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=5, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=1, neg_count=0)
        + _make_month_msgs(2026, 3, total=10, pos_count=1, neg_count=0)
        + _make_month_msgs(2026, 4, total=10, pos_count=5, neg_count=0)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    f = res.findings

    assert f["net_slope_per_month"] == 0.0
    assert f["net_fitted_change"] == 0.0
    assert f["trend"] == "Tidak ada tren linear yang jelas"
    assert f["trend_direction"] == "no_clear_linear_trend"

    md = _render_report([res], msgs)
    assert "non-linear" in md
    assert "berbentuk U" in md
    assert "Tren emosi stabil/positif" not in md
    assert "relatif sehat" not in md
    assert "Keseimbangan leksikal bersih (timeline):" not in md


# ---------------------------------------------------------------------------
# 9. M6 — Family-Bounded Laughter Elongation & Negative Boundaries
# ---------------------------------------------------------------------------


def test_m6_family_bounded_laughter_and_negative_boundaries():
    for token in ("haha", "hahah", "hahaha", "hahahaha", "wkwk", "wkwkw", "wkwkwk", "wkwkwkwk"):
        assert _extract_lexical_signals(token) == (1, 0), f"Expected match for {token!r}"

    # No generic elongation on non-laughter words and no substring/alphanumeric attachment
    for non_match in ("usaha", "ahaha", "haha123", "awkwk", "goodd", "senangg", "bahagiaa", "wkwk123"):
        assert _extract_lexical_signals(non_match) == (0, 0), f"Expected 0 hits for {non_match!r}"

    # 'bahagia' is an exact positive lexicon token (1 hit), not elongated laughter
    assert _extract_lexical_signals("bahagia") == (1, 0)


# ---------------------------------------------------------------------------
# 10. M7 / FR-1 / FR-7 / FR-8 — Non-TEXT Filter, Report Guards, JSON & CLI
# ---------------------------------------------------------------------------


def test_m7_media_deleted_system_excluded():
    base = datetime(2026, 1, 10, 10, 0)
    msgs = [
        # Legacy 7-arg Message defaults to MessageType.TEXT
        Message(base, "Alice", "halo kabar", "raw0", False, 2, 10),
        _make_msg(base + timedelta(minutes=1), "Bob", "senang ❤️", MessageType.MEDIA),
        _make_msg(base + timedelta(minutes=2), "Alice", "marah 😭", MessageType.DELETED),
        _make_msg(base + timedelta(minutes=3), "System", "senang bahagia", MessageType.SYSTEM),
    ]
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    assert len(res.findings["timeline"]) == 1
    row = res.findings["timeline"][0]
    assert row["total_messages"] == 1
    assert row["pos_hits"] == 0
    assert row["neg_hits"] == 0
    assert list(row["senders"].keys()) == ["Alice"]


def test_m7_report_empty_positive_legacy_and_caveat_line_595():
    # Empty timeline report
    empty_res = ChatAnalyzer([], set()).analyze_emotion_timeline()
    md_empty = _render_report([empty_res], [])
    assert "Belum ada pesan teks yang tersedia untuk timeline bulanan." in md_empty
    assert "belum memenuhi jumlah atau ambang sampel operasional minimal" in md_empty
    assert "relatif sehat" not in md_empty
    assert "Akurasi ~60-70%" not in md_empty
    assert "hitungan kata & emoji, bukan perasaan beneran" in md_empty

    # Positive trend report
    pos_msgs = (
        _make_month_msgs(2026, 1, total=10, pos_count=1, neg_count=0)
        + _make_month_msgs(2026, 2, total=10, pos_count=5, neg_count=0)
    )
    pos_res = ChatAnalyzer(pos_msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    md_pos = _render_report([pos_res], pos_msgs)
    assert "Keseimbangan leksikal bersih (timeline):" in md_pos
    assert "bergeser ke arah sinyal positif sepanjang rentang bulan berkualifikasi" in md_pos

    # Legacy AnalysisResult fallback (no trend_direction / trend_available keys)
    legacy_pos = AnalysisResult(
        key="",
        name="Timeline Emosi",
        description="legacy",
        findings={"timeline": [], "trend": "Menjadi lebih positif seiring waktu"},
        insight="legacy",
        recommendation="legacy",
    )
    md_legacy_pos = _render_report([legacy_pos], [])
    assert "Keseimbangan leksikal bersih (timeline): Menjadi lebih positif seiring waktu" in md_legacy_pos

    legacy_neg = AnalysisResult(
        key="",
        name="Timeline Emosi",
        description="legacy",
        findings={"timeline": [], "trend": "Menjadi lebih negatif seiring waktu"},
        insight="legacy",
        recommendation="legacy",
    )
    md_legacy_neg = _render_report([legacy_neg], [])
    assert "Keseimbangan leksikal bersih (timeline): Menjadi lebih negatif seiring waktu" in md_legacy_neg
    assert "berkurangnya sinyal positif, meningkatnya sinyal negatif, atau keduanya" in md_legacy_neg

    legacy_insuff = AnalysisResult(
        key=AnalysisKey.EMOTION_TIMELINE,
        name="Timeline Emosi",
        description="legacy",
        findings={"timeline": [], "trend": "Data tidak cukup untuk tren bulanan"},
        insight="legacy",
        recommendation="legacy",
    )
    md_legacy_insuff = _render_report([legacy_insuff], [])
    assert "Keseimbangan leksikal bersih (timeline):" not in md_legacy_insuff
    assert "relatif sehat" not in md_legacy_insuff


def test_json_serialization_all_findings_primitives():
    msgs = (
        _make_month_msgs(2026, 1, total=6, pos_count=3, neg_count=1)
        + _make_month_msgs(2026, 3, total=6, pos_count=1, neg_count=3)
    )
    res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_emotion_timeline()
    payload = json.dumps(asdict(res), ensure_ascii=False)
    loaded = json.loads(payload)

    expected_keys = {
        "timeline",
        "trend",
        "trend_direction",
        "trend_available",
        "trend_unavailable_reason",
        "min_monthly_messages",
        "total_months",
        "qualifying_months",
        "low_sample_months",
        "qualifying_span_months",
        "metric_definition",
        "trend_weighting_method",
        "pos_slope_per_month",
        "neg_slope_per_month",
        "net_slope_per_month",
        "pos_fitted_change",
        "neg_fitted_change",
        "net_fitted_change",
        "mixed_timezone_timestamps",
        "timestamp_bucketing_policy",
    }
    assert expected_keys.issubset(set(loaded["findings"].keys()))


def _write_sample_whatsapp_chat(path: Path) -> None:
    lines = [
        "[01/01/26, 09.00.00] Alice: senang banget hari ini",
        "[01/01/26, 09.05.00] Bob: mantap keren sekali",
        "[02/01/26, 10.00.00] Alice: makasih banyak ya",
        "[02/01/26, 10.05.00] Bob: sama sama senang",
        "[03/01/26, 11.00.00] Alice: bahagia banget hari ini",
        "[01/02/26, 09.00.00] Alice: sedih banget hari ini",
        "[01/02/26, 09.05.00] Bob: capek dan pusing",
        "[02/02/26, 10.00.00] Alice: kecewa sekali",
        "[02/02/26, 10.05.00] Bob: bosan dan lelah",
        "[03/02/26, 11.00.00] Alice: stres banget",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_cli_main_no_timeline_and_json_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    chat_file = tmp_path / "sample_chat.txt"
    _write_sample_whatsapp_chat(chat_file)

    # With timeline enabled
    out_with = tmp_path / "with_timeline.json"
    monkeypatch.setattr(sys, "argv", ["chat_analyzer", str(chat_file), "--json", "-o", str(out_with)])
    main_cli.main()
    data_with = json.loads(out_with.read_text(encoding="utf-8"))
    keys_with = [a["key"] for a in data_with["analyses"]]
    assert AnalysisKey.EMOTION_TIMELINE in keys_with

    # With --no-timeline
    out_without = tmp_path / "without_timeline.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["chat_analyzer", str(chat_file), "--json", "--no-timeline", "-o", str(out_without)],
    )
    main_cli.main()
    data_without = json.loads(out_without.read_text(encoding="utf-8"))
    keys_without = [a["key"] for a in data_without["analyses"]]
    assert AnalysisKey.EMOTION_TIMELINE not in keys_without


def test_cli_privacy_no_timeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    chat_file = tmp_path / "privacy_chat.txt"
    _write_sample_whatsapp_chat(chat_file)

    # Scenario A: JSON-only directory output under anonymization
    out_dir_json = tmp_path / "out_privacy_json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "privacy_cli",
            str(chat_file),
            "--anonymize",
            "--json",
            "--no-timeline",
            "-o",
            str(out_dir_json),
        ],
    )
    privacy_cli.main()

    json_file = out_dir_json / "chat_001.json"
    assert json_file.exists()
    assert list(out_dir_json.glob("*.md")) == []

    raw_json_text = json_file.read_text(encoding="utf-8")
    data = json.loads(raw_json_text)
    assert data["file"] == "[ANONYMIZED_SOURCE]"
    assert data["anonymized"] is True
    assert data["participants"] == ["A", "B"]
    assert isinstance(data["analyses"], list) and len(data["analyses"]) == 8
    assert all(isinstance(item, dict) and "key" in item and "findings" in item for item in data["analyses"])
    assert AnalysisKey.EMOTION_TIMELINE not in [a["key"] for a in data["analyses"]]
    assert "Alice" not in raw_json_text and "Bob" not in raw_json_text

    # Scenario B: Markdown directory output under anonymization with --no-timeline
    out_dir_md = tmp_path / "out_privacy_md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "privacy_cli",
            str(chat_file),
            "--anonymize",
            "--no-timeline",
            "-o",
            str(out_dir_md),
        ],
    )
    privacy_cli.main()

    md_file = out_dir_md / "chat_001.md"
    assert md_file.exists()
    assert list(out_dir_md.glob("*.json")) == []
    md_text = md_file.read_text(encoding="utf-8")
    assert "## " in md_text
    assert "**File Sumber:** `[ANONYMIZED_SOURCE]`" in md_text
    assert "Timeline Emosi" not in md_text
    assert "Alice" not in md_text and "Bob" not in md_text


# ---------------------------------------------------------------------------
# 11. Post-Implementation Review Fixes (Findings 1 & 2)
# ---------------------------------------------------------------------------


def test_finding1_equal_month_ols_weighting_metadata_and_report_caveat():
    # Jan has 5 messages (net 0.0), Feb has 50 messages (net +0.50), Mar has 5 messages (net +0.40)
    # Unweighted equal-month OLS gives slope = +0.20 per month, fitted_change = +0.40
    # regardless of Feb having 10x more messages than Jan and Mar.
    msgs = (
        _make_month_msgs(2026, 1, total=5, pos_count=0, neg_count=0)
        + _make_month_msgs(2026, 2, total=50, pos_count=25, neg_count=0)
        + _make_month_msgs(2026, 3, total=5, pos_count=2, neg_count=0)
    )
    analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
    res = analyzer.analyze_emotion_timeline()
    f = res.findings

    assert f["trend_weighting_method"] == "equal_month_weight"
    assert f["qualifying_months"] == 3
    assert f["net_slope_per_month"] == 0.2
    assert f["net_fitted_change"] == 0.4

    md = _render_report([res], msgs)
    assert "equal_month_weight" in md
    assert "diberi bobot yang sama" in md
    assert "bulan yang chat-nya lebih banyak tidak otomatis lebih dominan" in md


def test_finding2_mixed_tz_response_time_skipped_pairs_tracked_and_reported():
    tz_plus7 = timezone(timedelta(hours=7))

    # Homogeneous naive baseline: Alice(09:00) -> Bob(09:10) [10m] -> Alice(09:40) [30m]
    homo_msgs = [
        _make_msg(datetime(2026, 1, 10, 9, 0), "Alice", "halo"),
        _make_msg(datetime(2026, 1, 10, 9, 10), "Bob", "hai"),
        _make_msg(datetime(2026, 1, 10, 9, 40), "Alice", "oke"),
    ]
    homo_analyzer = ChatAnalyzer(homo_msgs, {"Alice", "Bob"})
    homo_rt = homo_analyzer.analyze_response_time()
    assert homo_rt.findings["Alice"]["avg_minutes"] == 30.0
    assert homo_rt.findings["Alice"]["skipped_mixed_tz_pairs"] == 0
    assert homo_rt.findings["Alice"]["total_skipped_mixed_tz_pairs"] == 0
    assert homo_rt.findings["Bob"]["avg_minutes"] == 10.0
    assert homo_rt.findings["Bob"]["skipped_mixed_tz_pairs"] == 0
    assert homo_rt.findings["Bob"]["total_skipped_mixed_tz_pairs"] == 0

    homo_md = _render_report([homo_rt], homo_msgs)
    assert "Pasangan Respons Dilewati (Zona Waktu Campuran)" not in homo_md
    assert "Catatan zona waktu:" not in homo_md

    # Mixed naive + aware: insert aware cross-sender exchanges while keeping the same valid naive pairs
    mixed_msgs = homo_msgs + [
        # Valid naive->naive stays unchanged, next pair Bob(naive 09:40? no Alice naive 09:40) -> Bob(aware 10:00+07) SKIPPED (Bob +1)
        _make_msg(datetime(2026, 1, 10, 10, 0, tzinfo=tz_plus7), "Bob", "cek aware"),
        # Bob(aware 10:00+07) -> Alice(naive 10:20) SKIPPED (Alice +1)
        _make_msg(datetime(2026, 1, 10, 10, 20), "Alice", "balas naive"),
    ]
    mixed_analyzer = ChatAnalyzer(mixed_msgs, {"Alice", "Bob"})
    mixed_rt = mixed_analyzer.analyze_response_time()

    assert mixed_analyzer.skipped_mixed_tz_response_pairs == 2
    assert mixed_rt.findings["Alice"]["avg_minutes"] == 30.0
    assert mixed_rt.findings["Alice"]["sample_size"] == 1
    assert mixed_rt.findings["Alice"]["skipped_mixed_tz_pairs"] == 1
    assert mixed_rt.findings["Alice"]["total_skipped_mixed_tz_pairs"] == 2
    assert mixed_rt.findings["Bob"]["avg_minutes"] == 10.0
    assert mixed_rt.findings["Bob"]["sample_size"] == 1
    assert mixed_rt.findings["Bob"]["skipped_mixed_tz_pairs"] == 1
    assert mixed_rt.findings["Bob"]["total_skipped_mixed_tz_pairs"] == 2
    assert "2 pasangan respons lintas pengirim dilewati" in mixed_rt.insight

    mixed_md = _render_report([mixed_rt], mixed_msgs)
    assert "| Pasangan Respons Dilewati (Zona Waktu Campuran) | 1 | 1 |" in mixed_md
    assert "| 2 dilewati |" in mixed_md
    assert "Catatan zona waktu: 2 pasangan respons lintas pengirim dilewati" in mixed_md
