"""Synthetic tests for Indonesian 2024-era slang coverage in the lexical heuristics.

Each case is a hand-written message pair; none comes from a real chat.
"""

from datetime import datetime

import pytest

from chat_analyzer.analysis.analyzer import _extract_lexical_signals
from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import AnalysisKey, Message, MessageType


@pytest.mark.parametrize(
    "text",
    [
        "awokawok ngakak banget",
        "kwkwkwk lucu banget",
        "slay banget sih ini",
        "cuan bgt hari ini gaskeun",
        "gacor abis, mantap",
        "gws ya semoga cepat sembuh",
        "ily banget deh",
        "josjis, mantul abis",
        "gokil sih ini keren banget",
        "wadidaw, cakep banget",
        "hoki banget hari ini",
        "mantep, kece parah",
    ],
)
def test_positive_slang_yields_positive_hits(text):
    pos, neg = _extract_lexical_signals(text)
    assert pos > neg, f"expected positive dominance in {text!r}, got pos={pos} neg={neg}"


@pytest.mark.parametrize(
    "text",
    [
        "gabut banget hari ini",
        "zonk total rencananya",
        "cringe bgt kelakuannya",
        "garing, gak lucu sama sekali",
        "kzl banget hari ini",
        "salty abis, toxic pula",
        "gajelas banget obrolannya",
        "ancur nih rencana",
    ],
)
def test_negative_slang_yields_negative_hits(text):
    pos, neg = _extract_lexical_signals(text)
    assert neg > pos, f"expected negative dominance in {text!r}, got pos={pos} neg={neg}"


def test_negated_positive_does_not_count():
    pos, neg = _extract_lexical_signals("gak mantap sama sekali")
    assert pos == 0, f"negated positive should not count, got pos={pos}"


@pytest.mark.parametrize(
    "text",
    [
        "wkwkwk seru banget",
        "kata-kata netral tanpa sinyal",
    ],
)
def test_neutral_or_existing_cases_still_parse(text):
    pos, neg = _extract_lexical_signals(text)
    assert pos >= 0 and neg >= 0


def _mk(ts, sender, content):
    return Message(
        timestamp=ts,
        sender=sender,
        content=content,
        raw_line=f"{ts} {sender}: {content}",
        message_type=MessageType.TEXT,
    )


def test_conflict_marker_ratio_counts_slang_markers():
    base = datetime(2026, 3, 1, 10, 0)
    msgs = [
        _mk(base, "A", "slay banget hari ini!"),
        _mk(base.replace(minute=5), "B", "gabut dan cringe banget sih itu"),
    ]
    analyzer = ChatAnalyzer(msgs, {"A", "B"})
    res = analyzer.analyze_conflict_repair_ratio()
    assert res.key == AnalysisKey.CONFLICT_REPAIR_RATIO
    assert res.findings["positive_messages"] >= 1
    assert res.findings["negative_messages"] >= 1
