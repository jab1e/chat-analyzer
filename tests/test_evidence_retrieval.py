"""Comprehensive test suite for T-008 Evidence Retrieval & Traceability Layer."""

from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
import pytest

from chat_analyzer import (
    AnalysisKey,
    AnalysisResult,
    ContextMessageRef,
    EvidenceRef,
    EvidenceSummary,
    Message,
    RelationshipStage,
    StageDriverProvenance,
)
from chat_analyzer.analysis.analyzer import ChatAnalyzer
from chat_analyzer.analysis.classifier import RelationshipClassifier
from chat_analyzer.analysis.segmentation import SegmentationConfig, segment_conversation
from chat_analyzer.evidence import (
    ALL_VALID_TZ_NOTES,
    ANALYSIS_KEYS,
    CANONICAL_SUBTYPE_SPECS,
    CLASSIFIER_VALIDATION_PATTERN_STRINGS,
    EvidenceConfig,
    EvidenceRetriever,
    FALLBACK_TZ_NOTES,
    RECOGNIZED_PARSER_TZ_NOTES,
    REPETITION_KEYWORDS,
    UNIT_TYPES,
    VALIDATION_PATTERN_STRINGS,
    _resolve_anchor_tz_metadata,
    sanitize_text_for_preview,
)
from chat_analyzer.models import MessageType


def _mk_msg(
    idx: int,
    sender: str,
    content: str,
    ts: datetime,
    *,
    msg_type: MessageType = MessageType.TEXT,
    prefix: str = "chat",
    legacy: bool = False,
    media_type: Optional[str] = None,
    timezone_aware: Optional[bool] = None,
    tz_note: Optional[str] = None,
) -> Message:
    is_q = "?" in content and msg_type == MessageType.TEXT
    words = len(content.split()) if msg_type == MessageType.TEXT else 0
    chars = len(content) if msg_type == MessageType.TEXT else 0
    if legacy:
        return Message(
            timestamp=ts,
            sender=sender,
            content=content,
            raw_line=f"{sender}: {content}",
            is_question=is_q,
            word_count=words,
            char_count=chars,
        )
    actual_aware = ts.tzinfo is not None and ts.utcoffset() is not None
    eff_aware = actual_aware if timezone_aware is None else timezone_aware
    if tz_note is None:
        if actual_aware:
            off = ts.utcoffset()
            eff_note = "explicit_utc" if off is not None and off.total_seconds() == 0 else "explicit_offset"
        else:
            eff_note = "naive_local_assumed"
    else:
        eff_note = tz_note
    return Message(
        timestamp=ts,
        sender=sender,
        content=content,
        raw_line=f"{sender}: {content}",
        is_question=is_q,
        word_count=words,
        char_count=chars,
        message_id=f"{prefix}:L{idx + 1}",
        message_type=msg_type,
        line_number=idx + 1,
        end_line_number=idx + 1,
        media_type=media_type,
        timezone_aware=eff_aware,
        tz_note=eff_note,
    )


def _build_rich_dyad_conversation(
    *,
    tz: Optional[timezone] = None,
    with_system: bool = True,
) -> Tuple[List[Message], List[Message], set]:
    base = datetime(2025, 1, 1, 9, 0, tzinfo=tz)
    specs: List[Tuple[int, str, str, MessageType]] = [
        # Episode 1 (left-censored): responses, validation, repetition, double-text, unanswered & answered Qs
        (0, "Aku", "Kamu masih sayang aku kan? maaf ya aku tanya terus", MessageType.TEXT),
        (5, "Aku", "Aku cuma mau memastikan kamu percaya aku sepenuhnya banget nih", MessageType.TEXT),
        (10, "Dia", "Iya aku senang banget dan bahagia dengar kabar kamu", MessageType.TEXT),
        (40, "Aku", "Kenapa kamu sibuk? maaf lagi nih yaudah deh", MessageType.TEXT),
        (42, "Aku", "Kamu tidak perlu sedih tapi jujur aku bingung sedikit nih", MessageType.TEXT),
        (48, "Dia", "Tidak apa apa kok, aku kerja sebentar saja hari ini", MessageType.TEXT),
        # Episode 2 (> 6h gap -> gap_observed_episode_opening)
        (480, "Dia", "Pagi sayang, udah makan belum? 😊", MessageType.TEXT),
        (482, "Aku", "Sudah makan kok, makasih ya udah nanya 😊", MessageType.TEXT),
        (484, "Aku", "Kamu cinta aku kan? maaf aku agak kecewa kemarin 😢", MessageType.TEXT),
        (486, "Aku", "Eh tunggu balasan ya 🙏", MessageType.TEXT),
        (490, "Dia", "Iya cinta kamu kok ❤️ benar kan semua baik", MessageType.TEXT),
        # Unanswered question later & system msg if enabled
        (960, "Aku", "Jadi besok kita ketemu jam berapa ya?", MessageType.TEXT),
    ]
    all_msgs: List[Message] = []
    idx = 0
    for step_i, (mins, sender, content, mtype) in enumerate(specs):
        ts = base + timedelta(minutes=mins)
        all_msgs.append(_mk_msg(idx, sender, content, ts, msg_type=mtype))
        idx += 1
        if with_system and step_i == 2:
            all_msgs.append(
                _mk_msg(
                    idx,
                    "__system__",
                    "Messages are end-to-end encrypted.",
                    ts + timedelta(minutes=1),
                    msg_type=MessageType.SYSTEM,
                )
            )
            idx += 1
            all_msgs.append(
                _mk_msg(
                    idx,
                    "Dia",
                    "<Media omitted>",
                    ts + timedelta(minutes=2),
                    msg_type=MessageType.MEDIA,
                    media_type="image",
                )
            )
            idx += 1

    # Add trailing second-month lexical entries (>= 5 msgs in month 2 for EMOTION_TIMELINE)
    m2 = datetime(2025, 2, 1, 10, 0, tzinfo=tz)
    for k in range(6):
        all_msgs.append(
            _mk_msg(
                idx,
                "Aku" if k % 2 == 0 else "Dia",
                "Aku sedih dan kecewa banget hari ini 😭" if k % 2 == 0 else "Semangat ya sayang ❤️",
                m2 + timedelta(hours=k * 10),
            )
        )
        idx += 1

    # Add more month-1 messages so month 1 also has >= 5 msgs
    text_msgs = [m for m in all_msgs if m.message_type == MessageType.TEXT]
    return all_msgs, text_msgs, {"Aku", "Dia"}


def test_01_individual_analyze_and_run_all_attach_evidence() -> None:
    all_msgs, text_msgs, participants = _build_rich_dyad_conversation()
    analyzer = ChatAnalyzer(text_msgs, participants, all_messages=all_msgs)

    individual = [
        analyzer.analyze_relationship_stage(),
        analyzer.analyze_balance(),
        analyzer.analyze_response_time(),
        analyzer.analyze_message_length(),
        analyzer.analyze_questions(),
        analyzer.analyze_repetition(),
        analyzer.analyze_validation_seeking(),
        analyzer.analyze_after_read(),
        analyzer.analyze_emotion_timeline(),
    ]
    assert {r.key for r in individual} == set(ANALYSIS_KEYS)
    for res in individual:
        assert isinstance(res.evidence_summary, EvidenceSummary)
        assert res.evidence_summary.evidence_available is True
        assert res.evidence_summary.returned_count == len(res.evidence_refs)
        for ref in res.evidence_refs:
            resolved = analyzer.evidence_retriever.resolve_ref(ref)
            assert len(resolved) >= 1

    all_res = analyzer.run_all()
    assert len(all_res) == 9
    for r_ind, r_all in zip(individual, all_res):
        assert r_ind.key == r_all.key
        assert r_ind.evidence_refs == r_all.evidence_refs
        assert r_ind.evidence_summary == r_all.evidence_summary

    # enabled=False disables cleanly
    disabled_analyzer = ChatAnalyzer(
        text_msgs,
        participants,
        all_messages=all_msgs,
        evidence_config=EvidenceConfig(enabled=False),
    )
    disabled_results = disabled_analyzer.run_all()
    for res in disabled_results:
        assert res.evidence_refs == []
        assert res.evidence_summary is not None
        assert res.evidence_summary.evidence_available is False
        assert res.evidence_summary.unavailable_reason == "evidence_retrieval_disabled"
        assert res.evidence_summary.coverage_status == "unavailable"
        assert res.evidence_summary.sufficiency_status == "unavailable"
        if res.key == AnalysisKey.RELATIONSHIP_STAGE:
            assert res.evidence_summary.classification_status == "unavailable"
        else:
            assert res.evidence_summary.classification_status is None

    # EvidenceRetriever.enrich_results contract
    retriever = EvidenceRetriever(text_msgs, participants, all_messages=all_msgs)
    fresh_results = [
        replace(r, evidence_refs=[], evidence_summary=None) for r in all_res
    ]
    enriched = retriever.enrich_results(fresh_results, classification_completed=True)
    assert len(enriched) == 9
    by_key = {r.key: r for r in enriched}
    assert by_key[AnalysisKey.RELATIONSHIP_STAGE].evidence_summary is not None
    assert by_key[AnalysisKey.RELATIONSHIP_STAGE].evidence_summary.classification_status == "completed"
    for key in ANALYSIS_KEYS - {AnalysisKey.RELATIONSHIP_STAGE}:
        assert by_key[key].evidence_summary is not None
        assert by_key[key].evidence_summary.classification_status is None

    # Duplicate RELATIONSHIP_STAGE rejected BEFORE mutating any AnalysisResult (under both False and True)
    for flag in (False, True):
        sentinel_refs = [all_res[0].evidence_refs[0]] if all_res[0].evidence_refs else []
        s1 = replace(all_res[1], evidence_refs=[], evidence_summary=None)
        s_stage1 = replace(all_res[0], evidence_refs=list(sentinel_refs), evidence_summary=None)
        s_stage2 = replace(all_res[0], evidence_refs=[], evidence_summary=None)
        with pytest.raises(ValueError):
            retriever.enrich_results([s1, s_stage1, s_stage2], classification_completed=flag)
        assert s1.evidence_refs == []
        assert s1.evidence_summary is None
        assert s_stage1.evidence_refs == sentinel_refs
        assert s_stage1.evidence_summary is None
        assert s_stage2.evidence_refs == []
        assert s_stage2.evidence_summary is None

    # Sequence without RELATIONSHIP_STAGE + classification_completed=True acts as deterministic no-op wrt classification status
    non_stage_only = [replace(r, evidence_refs=[], evidence_summary=None) for r in all_res[1:]]
    enriched_non_stage = retriever.enrich_results(non_stage_only, classification_completed=True)
    for res in enriched_non_stage:
        assert res.evidence_summary is not None
        assert res.evidence_summary.classification_status is None

    # Non-bool classification_completed fails closed first even on empty/non-stage sequences
    for bad_flag in (1, "true", None):  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            retriever.enrich_results([], classification_completed=bad_flag)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            retriever.enrich_results(non_stage_only, classification_completed=bad_flag)  # type: ignore[arg-type]


def test_02_provenance_and_resolver_integrity_checks() -> None:
    assert len(CANONICAL_SUBTYPE_SPECS) == 14
    base = datetime(2025, 3, 1, 8, 0)
    # Construct corpus guaranteed to exercise all 14 subtypes (including trailing & non-trailing double text)
    all_msgs: List[Message] = [
        _mk_msg(0, "Aku", "Kamu sayang aku kan?", base),  # validation_3pattern + validation + answered Q + ep1
        _mk_msg(1, "Dia", "Maaf ya aku lagi sibuk nih", base + timedelta(minutes=5)),  # repetition + response_pair
        # Non-trailing double text by Aku:
        _mk_msg(2, "Aku", "Halo?", base + timedelta(minutes=10)),
        _mk_msg(3, "Aku", "Kok belum bales?", base + timedelta(minutes=12)),
        _mk_msg(4, "Dia", "Ini baru balas ya 😊", base + timedelta(minutes=15)),
        # Episode 2 (> 6h later -> gap_observed_episode_opening + initiation_episode_opening)
        _mk_msg(5, "Dia", "Selamat pagi sayang ❤️", base + timedelta(hours=8)),
        # Unanswered question at end:
        _mk_msg(6, "Aku", "Besok jadi makan bersama?", base + timedelta(hours=8, minutes=5)),
    ]
    analyzer = ChatAnalyzer(all_msgs, {"Aku", "Dia"}, evidence_config=EvidenceConfig(max_refs_per_analysis=50))
    results = analyzer.run_all()
    seen_subtypes = {(ref.analysis_key, ref.evidence_subtype) for r in results for ref in r.evidence_refs}
    assert seen_subtypes == set(CANONICAL_SUBTYPE_SPECS.keys())

    # Formula & invariance across snippet modes
    retriever_none = EvidenceRetriever(
        all_msgs, {"Aku", "Dia"}, config=EvidenceConfig(snippet_mode="none", max_refs_per_analysis=50)
    )
    retriever_redact = EvidenceRetriever(
        all_msgs,
        {"Aku", "Dia"},
        config=EvidenceConfig(
            snippet_mode="redacted_bounded",
            anonymization_map={"Dia": "[PARTNER]"},
            max_refs_per_analysis=50,
        ),
    )
    for key in ANALYSIS_KEYS:
        refs_n, _ = retriever_none.build_evidence_for_analysis(key)
        refs_r, _ = retriever_redact.build_evidence_for_analysis(key)
        assert [ref.evidence_id for ref in refs_n] == [ref.evidence_id for ref in refs_r]
        for ref in refs_n:
            idx_part = "-".join(str(i) for i in ref.message_indices)
            assert ref.evidence_id == (
                f"{ref.analysis_key}:{ref.index_scope}:{ref.unit_type}:{ref.evidence_subtype}:{idx_part}"
            )
            assert retriever_none.resolve_ref(ref) == [all_msgs[i] for i in ref.message_indices]

    # _resolve_anchor_tz_metadata closed preservation + fallbacks + partial tzinfo failure
    utc_tz = timezone.utc
    plus7 = timezone(timedelta(hours=7))
    assert _resolve_anchor_tz_metadata(_mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0))) == (
        False,
        "naive_local_assumed",
    )
    assert _resolve_anchor_tz_metadata(_mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0, tzinfo=utc_tz))) == (
        True,
        "explicit_utc",
    )
    assert _resolve_anchor_tz_metadata(_mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0, tzinfo=plus7))) == (
        True,
        "explicit_offset",
    )
    assert _resolve_anchor_tz_metadata(
        _mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0), tz_note="   ")
    ) == (False, "unspecified_tz_metadata")
    assert _resolve_anchor_tz_metadata(
        _mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0), tz_note="Asia/Jakarta")
    ) == (False, "unrecognized_tz_metadata")
    assert _resolve_anchor_tz_metadata(
        _mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0, tzinfo=utc_tz), tz_note="UTC")
    ) == (True, "unrecognized_tz_metadata")
    assert _resolve_anchor_tz_metadata(
        _mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0, tzinfo=utc_tz), timezone_aware=False)
    ) == (True, "inconsistent_tz_metadata")
    assert _resolve_anchor_tz_metadata(
        _mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0, tzinfo=utc_tz), tz_note="naive_local_assumed")
    ) == (True, "inconsistent_tz_metadata")

    class _PartialTzInfo(timezone.__mro__[1]):  # datetime.tzinfo
        def utcoffset(self, dt):  # type: ignore[override]
            return None

        def dst(self, dt):  # type: ignore[override]
            return None

        def tzname(self, dt):  # type: ignore[override]
            return "BAD"

    bad_ts_msg = _mk_msg(0, "Aku", "a", datetime(2025, 1, 1, 9, 0))
    bad_ts_msg = replace(bad_ts_msg, timestamp=datetime(2025, 1, 1, 9, 0, tzinfo=_PartialTzInfo()))
    with pytest.raises(ValueError):
        _resolve_anchor_tz_metadata(bad_ts_msg)

    # All 16 resolve_ref failure modes + try_resolve_ref behavior
    sample_ref = [r for r in results if r.key == AnalysisKey.RESPONSE_TIME][0].evidence_refs[0]
    with pytest.raises(TypeError):
        retriever_none.resolve_ref("not_a_ref")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        retriever_none.try_resolve_ref("not_a_ref")  # type: ignore[arg-type]

    tamper_cases: List[Tuple[EvidenceRef, type]] = [
        (replace(sample_ref, analysis_key="unknown_key"), ValueError),  # Check 2
        (replace(sample_ref, index_scope="messages_argument_only" if retriever_none.index_scope == "all_messages" else "all_messages"), ValueError),  # Check 3
        (replace(sample_ref, message_indices=(1, 0)), ValueError),  # Check 4 non-increasing
        (replace(sample_ref, message_indices=(True, 1)), ValueError),  # Check 4 bool
        (replace(sample_ref, message_indices=(0, 999)), IndexError),  # Check 4 OOB
        (replace(sample_ref, message_indices=(0, 1, 2)), ValueError),  # Check 5 pair cardinality
        (replace(sample_ref, message_index=sample_ref.message_indices[0]), ValueError),  # Check 6 anchor pos
        (replace(sample_ref, evidence_id="bad:id"), ValueError),  # Check 7 id
        (replace(sample_ref, message_id="wrong:id"), KeyError),  # Check 8 anchor message_id
        (replace(sample_ref, message_ids=("wrong", sample_ref.message_ids[1])), KeyError),  # Check 8 span ids
        (replace(sample_ref, timestamp="not-iso"), ValueError),  # Check 9 bad ISO
        (replace(sample_ref, tz_note="Asia/Jakarta"), ValueError),  # Check 9 unclosed tz_note
        (replace(sample_ref, line_number=999), ValueError),  # Check 10 line_number
        (replace(sample_ref, sender="SomeoneElse"), ValueError),  # Check 10 sender
        (replace(sample_ref, participants=("OnlyAku",)), ValueError),  # Check 11 participants
        (replace(sample_ref, turn_id="turn_999"), ValueError),  # Check 12 turn_id
        (replace(sample_ref, provenance_complete=False), ValueError),  # Check 13 provenance_complete
        (replace(sample_ref, has_content_snippet=True), ValueError),  # Check 14 snippet flag
    ]
    for bad_ref, exc_type in tamper_cases:
        with pytest.raises(exc_type):
            retriever_none.resolve_ref(bad_ref)
        assert retriever_none.try_resolve_ref(bad_ref) is None

    # Check 14: EMOTION_TIMELINE zero-snippet/zero-context invariant
    emo_ref = [r for r in results if r.key == AnalysisKey.EMOTION_TIMELINE][0].evidence_refs[0]
    with pytest.raises(ValueError):
        retriever_none.resolve_ref(replace(emo_ref, snippet="leaked", has_content_snippet=True))


def test_02b_anchor_and_subtype_tamper_rejected() -> None:
    base = datetime(2025, 4, 1, 10, 0)
    ep_gap = timedelta(hours=8)
    all_msgs = [
        _mk_msg(0, "Aku", "Halo dari ep1?", base),
        _mk_msg(1, "Dia", "Balasan ep1", base + timedelta(minutes=3)),
        _mk_msg(2, "__system__", "Encrypted", base + ep_gap - timedelta(minutes=1), msg_type=MessageType.SYSTEM),
        _mk_msg(3, "Aku", "Pembuka ep2", base + ep_gap),
        _mk_msg(4, "Aku", "Kamu tanya apa tadi?", base + ep_gap + timedelta(minutes=2)),
        _mk_msg(5, "Dia", "Jawab di ep2 nih", base + ep_gap + timedelta(minutes=5)),
        _mk_msg(6, "Aku", "Oke sip terima kasih", base + ep_gap + timedelta(minutes=7)),
    ]
    cfg = EvidenceConfig(context_before=1, context_after=1, max_context_between=10, respect_episode_boundaries=True)
    retriever = EvidenceRetriever(all_msgs, {"Aku", "Dia"}, config=cfg)

    rt_refs, _ = retriever.build_evidence_for_analysis(AnalysisKey.RESPONSE_TIME)
    rt_ref = rt_refs[0]  # (0, 1) with anchor 1
    first_src = all_msgs[rt_ref.message_indices[0]]
    # (a) Switch message_index to 0 AND rewrite anchor fields consistently while keeping indices & eid unchanged -> ValueError (Check 6)
    rewritten_anchor_ref = replace(
        rt_ref,
        message_index=rt_ref.message_indices[0],
        message_id=first_src.message_id,
        timestamp=first_src.timestamp.isoformat(),
        sender=first_src.sender,
        turn_id=retriever._turn_id_by_index[rt_ref.message_indices[0]],
        episode_id=retriever._episode_id_by_index[rt_ref.message_indices[0]],
    )
    with pytest.raises(ValueError):
        retriever.resolve_ref(rewritten_anchor_ref)

    # (b) answered_question_pair relabeled unanswered_question -> ValueError
    q_refs, _ = retriever.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    ans_ref = [r for r in q_refs if r.evidence_subtype == "answered_question_pair"][0]
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, evidence_subtype="unanswered_question"))

    # (c) Unknown analysis_key / unit_type / evidence_subtype -> ValueError
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, analysis_key="bogus"))
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, unit_type="bogus"))
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, evidence_subtype="bogus"))

    # (d) Tampered participants, end_timestamp, tz_note="Asia/Jakarta", aware mismatch, episode_id, between coords, intervening_total_count
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, participants=("Aku",)))
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, end_timestamp=(base + timedelta(days=2)).isoformat()))
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, tz_note="Asia/Jakarta"))
    with pytest.raises(ValueError):
        retriever.resolve_ref(
            replace(ans_ref, timestamp=ans_ref.timestamp + "+00:00", timezone_aware=True, tz_note="explicit_utc")
        )
    with pytest.raises(ValueError):
        retriever.resolve_ref(replace(ans_ref, episode_id="ep_fake"))

    # Ref with context_between across indices (e.g. stage or question pair over idx 3..5 has ctx_between at idx 4)
    q_cross = [r for r in q_refs if r.evidence_subtype == "answered_question_pair" and len(r.message_indices) == 2]
    assert q_cross
    # Build question at 3 answered at 5 (with 4 between): modify msg 3 temporarily in a second corpus for check 15/16
    span_msgs = list(all_msgs)
    span_msgs[3] = _mk_msg(3, "Aku", "Kapan ketemu lagi?", span_msgs[3].timestamp)
    span_retriever = EvidenceRetriever(span_msgs, {"Aku", "Dia"}, config=cfg)
    span_q_refs, _ = span_retriever.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    pair_ref = [r for r in span_q_refs if r.message_indices == (3, 5)][0]
    assert [c.message_index for c in pair_ref.context_between] == [4]
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(
            replace(pair_ref, context_between=(replace(pair_ref.context_between[0], line_number=999),))
        )
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(pair_ref, intervening_total_count=99))

    # (e) All 7 deterministic context-selection tamper cases:
    # (1) valid non-nearest context_before (anchor 6: nearest is 5, try 4)
    len_refs, _ = span_retriever.build_evidence_for_analysis(AnalysisKey.MESSAGE_LENGTH)
    ref_at_6 = [r for r in len_refs if r.message_index == 6][0]
    assert [c.message_index for c in ref_at_6.context_before] == [5]
    ctx_at_4 = span_retriever._make_context_ref(4, anchor_idx=6, position="before")
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(ref_at_6, context_before=(ctx_at_4,)))

    # (2) valid non-nearest context_after (anchor 4: nearest is 5, try 6)
    ref_at_4 = [r for r in len_refs if r.message_index == 4][0]
    ctx_at_6 = span_retriever._make_context_ref(6, anchor_idx=4, position="after")
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(ref_at_4, context_after=(ctx_at_6,)))

    # (3) SYSTEM entry when include_system_in_context=False (anchor 3: idx 2 is SYSTEM)
    ref_at_3 = [r for r in len_refs if r.message_index == 3][0]
    ctx_sys = span_retriever._make_context_ref(2, anchor_idx=3, position="before")
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(ref_at_3, context_before=(ctx_sys,)))

    # (4) Exceeding cap (2 context_before items when context_before=1)
    ctx_4_for_6 = span_retriever._make_context_ref(4, anchor_idx=6, position="before")
    ctx_5_for_6 = ref_at_6.context_before[0]
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(ref_at_6, context_before=(ctx_4_for_6, ctx_5_for_6)))

    # (5) Incomplete context_between when cap not reached
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(pair_ref, context_between=()))

    # (6) max_context_between == 0 checks
    zero_ret = EvidenceRetriever(
        span_msgs,
        {"Aku", "Dia"},
        config=EvidenceConfig(context_before=1, context_after=1, max_context_between=0),
    )
    zero_q_refs, _ = zero_ret.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    zero_pair = [r for r in zero_q_refs if r.message_indices == (3, 5)][0]
    assert zero_pair.context_between == ()
    assert zero_pair.intervening_total_count == 1
    assert zero_pair.intervening_context_truncated is True
    assert zero_ret.resolve_ref(zero_pair) == [span_msgs[3], span_msgs[5]]
    with pytest.raises(ValueError):
        zero_ret.resolve_ref(replace(zero_pair, intervening_context_truncated=False))
    with pytest.raises(ValueError):
        zero_ret.resolve_ref(replace(zero_pair, context_between=pair_ref.context_between))

    # (7) context_before crossing into previous episode when respect_episode_boundaries=True
    ctx_1_ep1 = span_retriever._make_context_ref(1, anchor_idx=3, position="before")
    with pytest.raises(ValueError):
        span_retriever.resolve_ref(replace(ref_at_3, context_before=(ctx_1_ep1,)))

    # (f) Section 8.3 Tier 3 explicit boundary verification:
    # - Changing derived rank_score or reason still resolves
    assert span_retriever.resolve_ref(replace(ref_at_6, rank_score=99999.0, reason="edited reason")) == [
        span_msgs[6]
    ]
    # - Different content sharing same filename stem/coordinates/timestamps/senders still resolves
    alt_msgs = [
        replace(m, content="Completely altered message body" if i == 6 else m.content)
        for i, m in enumerate(span_msgs)
    ]
    alt_ret = EvidenceRetriever(alt_msgs, {"Aku", "Dia"}, config=cfg)
    assert alt_ret.resolve_ref(ref_at_6) == [alt_msgs[6]]
    # - Schema-compatible semantically mislabeled subtype still resolves under resolve_ref
    sem_swap = replace(
        ref_at_6,
        analysis_key=AnalysisKey.VALIDATION_SEEKING,
        evidence_subtype="validation_pattern_message",
        evidence_id=_mk_eid_for_test(
            AnalysisKey.VALIDATION_SEEKING,
            ref_at_6.index_scope,
            "message",
            "validation_pattern_message",
            ref_at_6.message_indices,
        ),
    )
    assert span_retriever.resolve_ref(sem_swap) == [span_msgs[6]]


def _mk_eid_for_test(
    analysis_key: str,
    index_scope: str,
    unit_type: str,
    evidence_subtype: str,
    message_indices: Tuple[int, ...],
) -> str:
    return f"{analysis_key}:{index_scope}:{unit_type}:{evidence_subtype}:{'-'.join(map(str, message_indices))}"


def test_03_all_messages_vs_text_index_alignment() -> None:
    all_msgs, text_msgs, participants = _build_rich_dyad_conversation(with_system=True)
    ret_all = EvidenceRetriever(text_msgs, participants, all_messages=all_msgs)
    ret_text = EvidenceRetriever(text_msgs, participants)
    assert ret_all.index_scope == "all_messages"
    assert ret_text.index_scope == "messages_argument_only"

    refs_all, _ = ret_all.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    refs_txt, _ = ret_text.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    # Every resolved message object matches by message_id while indices differ after index 2
    assert [m.message_id for r in refs_all for m in ret_all.resolve_ref(r)] == [
        m.message_id for r in refs_txt for m in ret_text.resolve_ref(r)
    ]
    assert any(
        ra.message_index != rt.message_index and ra.message_id == rt.message_id
        for ra, rt in zip(refs_all, refs_txt)
    )

    # Mismatched all_messages projection -> ValueError
    with pytest.raises(ValueError):
        EvidenceRetriever(text_msgs[:-1], participants, all_messages=all_msgs)

    # Tampered SegmentationResult -> ValueError
    seg = segment_conversation(all_msgs)
    with pytest.raises(ValueError):
        EvidenceRetriever(
            text_msgs,
            participants,
            all_messages=all_msgs,
            segmentation_config=SegmentationConfig(episode_gap_minutes=999),
            segmentation_result=seg,
        )
    bad_seg_len = replace(seg, total_input_messages=seg.total_input_messages + 1)
    with pytest.raises(ValueError):
        EvidenceRetriever(
            text_msgs,
            participants,
            all_messages=all_msgs,
            segmentation_result=bad_seg_len,
        )
    bad_ep = replace(seg.episodes[0], activity_message_ids=("tampered:id", *seg.episodes[0].activity_message_ids[1:]))
    bad_seg_ep = replace(seg, episodes=(bad_ep, *seg.episodes[1:]))
    with pytest.raises(ValueError):
        EvidenceRetriever(
            text_msgs,
            participants,
            all_messages=all_msgs,
            segmentation_result=bad_seg_ep,
        )


def test_04_legacy_empty_and_duplicate_ids_no_fabrication() -> None:
    t0 = datetime(2025, 5, 1, 10, 0)
    msgs = [
        _mk_msg(0, "Aku", "Kamu sayang aku kan?", t0, legacy=True),
        _mk_msg(1, "Dia", "Iya sayang", t0 + timedelta(minutes=2), legacy=True),
        _mk_msg(2, "Aku", "Kamu sayang aku kan?", t0 + timedelta(minutes=5), legacy=True),
    ]
    retriever = EvidenceRetriever(msgs, {"Aku", "Dia"})
    refs, summary = retriever.build_evidence_for_analysis(AnalysisKey.VALIDATION_SEEKING)
    assert len(refs) == 2
    assert summary.provenance_complete_count == 0
    assert summary.provenance_incomplete_count == 2
    assert refs[0].message_id == "" and refs[0].line_number == 0
    assert refs[1].message_id == "" and refs[1].line_number == 0
    assert refs[0].provenance_complete is False
    assert refs[0].message_index != refs[1].message_index
    assert refs[0].evidence_id != refs[1].evidence_id
    assert retriever.resolve_ref(refs[0])[0] is msgs[0]
    assert retriever.resolve_ref(refs[1])[0] is msgs[2]


def test_05_selection_policies_attribution_and_mixed_tz_scope() -> None:
    t0 = datetime(2025, 6, 1, 8, 0)
    msgs: List[Message] = []
    # Multi-sender balanced selection & extreme delay RESPONSE_TIME
    for i in range(12):
        sender = "Aku" if i % 2 == 0 else "Dia"
        gap_min = 10 + i * 5
        ts = (msgs[-1].timestamp if msgs else t0) + timedelta(minutes=gap_min)
        content = f"Pesan ke-{i} cukup panjang untuk sampel analisis ?" if i % 3 == 0 else f"Balasan normal {i}"
        msgs.append(_mk_msg(i, sender, content, ts))
    # Alternating cross-sender negative delta pair + trailing unanswered question at last index
    msgs.append(_mk_msg(12, "Aku", "Balasan mundur jam", msgs[-1].timestamp - timedelta(minutes=5)))
    msgs.append(_mk_msg(13, "Dia", "Balasan berikut", msgs[-1].timestamp + timedelta(minutes=30)))
    msgs.append(_mk_msg(14, "Aku", "Apakah ada jawaban terakhir?", msgs[-1].timestamp + timedelta(minutes=1)))

    ret_k4 = EvidenceRetriever(msgs, {"Aku", "Dia"}, config=EvidenceConfig(max_refs_per_analysis=4))
    rt_refs_a, rt_sum_a = ret_k4.build_evidence_for_analysis(AnalysisKey.RESPONSE_TIME)
    rt_refs_b, rt_sum_b = ret_k4.build_evidence_for_analysis(AnalysisKey.RESPONSE_TIME)
    assert rt_refs_a == rt_refs_b and rt_sum_a == rt_sum_b
    assert len(rt_refs_a) == 4
    assert rt_sum_a.sufficiency_status == "sufficient_pair_count"
    assert rt_sum_a.anomaly_candidate_count == 1
    assert {r.sender for r in rt_refs_a} == {"Aku", "Dia"}
    for ref in rt_refs_a:
        assert ref.sender == msgs[ref.message_indices[1]].sender
        assert ref.message_index == ref.message_indices[1]

    # Negative timestamp delta appears across full cap too
    ret_full = EvidenceRetriever(msgs, {"Aku", "Dia"}, config=EvidenceConfig(max_refs_per_analysis=50))
    rt_full, _ = ret_full.build_evidence_for_analysis(AnalysisKey.RESPONSE_TIME)
    assert any(";anomaly=negative_timestamp_delta" in r.rule_detail for r in rt_full)

    # QUESTION_PATTERNS quota split (ceil=2, floor=2 for K=4 -> spills deterministically), anchor=0
    q_refs, q_sum = ret_k4.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    assert len(q_refs) == 4
    assert q_sum.returned_subgroup_counts is not None
    assert any(r.message_index == 14 and r.evidence_subtype == "unanswered_question" for r in q_refs)
    for ref in q_refs:
        assert ref.message_index == ref.message_indices[0]
        assert ref.sender == msgs[ref.message_indices[0]].sender

    # QUESTION_PATTERNS negative reply delta tagged
    neg_q = [
        _mk_msg(0, "Aku", "Tanya dulu?", t0 + timedelta(minutes=10)),
        _mk_msg(1, "Dia", "Jawab sebelum timestamp tanya", t0 + timedelta(minutes=5)),
    ]
    nq_refs, nq_sum = EvidenceRetriever(neg_q, {"Aku", "Dia"}).build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    assert nq_refs[0].evidence_subtype == "answered_question_pair"
    assert ";anomaly=negative_timestamp_delta" in nq_refs[0].rule_detail
    assert nq_sum.anomaly_candidate_count == 1

    # EMOTION_TIMELINE month + sender round-robin fairness
    emo_msgs = []
    idx_e = 0
    for m_off, month_num in enumerate((1, 2)):
        m_start = datetime(2025, month_num, 1, 9, 0)
        for k in range(5):
            sender_e = "Aku" if k < 3 else "Dia"
            emo_msgs.append(_mk_msg(idx_e, sender_e, f"senang {month_num}-{k}", m_start + timedelta(hours=k)))
            idx_e += 1
    emo_ret = EvidenceRetriever(emo_msgs, {"Aku", "Dia"}, config=EvidenceConfig(max_refs_per_analysis=4))
    emo_refs, emo_sum = emo_ret.build_evidence_for_analysis(AnalysisKey.EMOTION_TIMELINE)
    assert len(emo_refs) == 4
    assert emo_sum.sufficiency_status == "qualifying_timeline_provenance"
    assert {r.timestamp[:7] for r in emo_refs} == {"2025-01", "2025-02"}
    assert {r.sender for r in emo_refs} == {"Aku", "Dia"}

    # Standalone mixed-TZ safe extraction across ALL 9 extractors
    mixed_msgs = [
        _mk_msg(0, "Aku", "Kamu sayang aku kan? ❤️", datetime(2025, 1, 1, 9, 0)),  # naive
        _mk_msg(1, "Dia", "Maaf lagi sibuk", datetime(2025, 1, 1, 9, 5, tzinfo=timezone.utc)),  # aware
        _mk_msg(2, "Aku", "Kenapa sibuk?", datetime(2025, 1, 1, 9, 10)),  # naive
        _mk_msg(3, "Aku", "Halo lagi", datetime(2025, 1, 1, 9, 12, tzinfo=timezone.utc)),  # aware
    ]
    mixed_ret = EvidenceRetriever(mixed_msgs, {"Aku", "Dia"})
    for key in ANALYSIS_KEYS:
        m_refs, m_sum = mixed_ret.build_evidence_for_analysis(key)
        assert m_sum.evidence_available is True
        for ref in m_refs:
            mixed_ret.resolve_ref(ref)
    _, mixed_stage_sum = mixed_ret.build_evidence_for_analysis(AnalysisKey.RELATIONSHIP_STAGE)
    assert mixed_stage_sum.classification_status == "standalone_not_executed"
    assert mixed_stage_sum.sufficiency_status == "standalone_extraction_only"
    assert mixed_stage_sum.distinct_scoring_direct_driver_count is None
    assert mixed_stage_sum.returned_scoring_direct_driver_count is None

    # Supported integrated baselines: homogeneous naive + homogeneous aware
    for tz_opt in (None, timezone(timedelta(hours=7))):
        a_all, a_txt, a_part = _build_rich_dyad_conversation(tz=tz_opt)
        res_all = ChatAnalyzer(a_txt, a_part, all_messages=a_all).run_all()
        assert len(res_all) == 9

    # Mixed-TZ-safe individual integrated methods
    mixed_analyzer = ChatAnalyzer(mixed_msgs, {"Aku", "Dia"})
    for safe_call in (
        mixed_analyzer.analyze_balance,
        mixed_analyzer.analyze_response_time,
        mixed_analyzer.analyze_message_length,
        mixed_analyzer.analyze_emotion_timeline,
    ):
        res = safe_call()
        assert res.evidence_summary is not None

    # 4 separate isolated mixed-TZ fixtures (fail-closed: no TypeError, graceful skip instead)
    # 1. analyze_questions() isolated fixture (question + different-sender reply within lookahead have mixed TZ)
    #    New behavior: returns answer_rate=None instead of raising TypeError
    q_mixed = [
        _mk_msg(0, "Aku", "Sudah makan?", datetime(2025, 1, 1, 9, 0)),
        _mk_msg(1, "Dia", "Sudah", datetime(2025, 1, 1, 9, 5, tzinfo=timezone.utc)),
    ]
    res = ChatAnalyzer(q_mixed, {"Aku", "Dia"}).analyze_questions()
    assert res.findings["Aku"]["questions_asked"] == 1
    assert res.findings["Aku"]["estimated_answered"] == 0
    assert res.findings["Aku"]["answer_rate"] == 0.0
    assert res.findings["Aku"]["excluded_mixed_awareness"] >= 1
    # 2. analyze_after_read() isolated fixture (2 consecutive same-sender msgs with mixed TZ flushed by another sender)
    #    New behavior: returns findings instead of raising TypeError (fail-closed)
    dt_mixed = [
        _mk_msg(0, "Aku", "Halo 1", datetime(2025, 1, 1, 9, 0)),
        _mk_msg(1, "Aku", "Halo 2", datetime(2025, 1, 1, 9, 5, tzinfo=timezone.utc)),
        _mk_msg(2, "Dia", "Hai", datetime(2025, 1, 1, 9, 10, tzinfo=timezone.utc)),
    ]
    res2 = ChatAnalyzer(dt_mixed, {"Aku", "Dia"}).analyze_after_read()
    assert res2.findings["Aku"]["double_text_count"] == 0

    # 3. analyze_relationship_stage() isolated fixture (calls classify() BEFORE attachment)
    stage_mixed = [
        _mk_msg(0, "Aku", "Mulai", datetime(2025, 1, 1, 9, 0)),
        _mk_msg(1, "Dia", "Jawab", datetime(2025, 1, 1, 9, 5, tzinfo=timezone.utc)),
    ]
    res_stage = ChatAnalyzer(stage_mixed, {"Aku", "Dia"}).analyze_relationship_stage()
    assert res_stage.findings["pattern_key"] == "undefined"

    # 4. run_all() isolated fixture
    res_all_mixed = ChatAnalyzer(stage_mixed, {"Aku", "Dia"}).run_all()
    stage_res_from_all = next(r for r in res_all_mixed if r.key == AnalysisKey.RELATIONSHIP_STAGE)
    assert stage_res_from_all.findings["pattern_key"] == "undefined"



def test_06_repetition_parity_and_relationship_stage_multi_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    # Parity constant checks
    assert len(VALIDATION_PATTERN_STRINGS) == 6
    assert len(CLASSIFIER_VALIDATION_PATTERN_STRINGS) == 3
    assert len(REPETITION_KEYWORDS) == 9

    # REPETITION_PATTERNS join-boundary mismatch
    t0 = datetime(2025, 7, 1, 9, 0)
    join_msgs = [
        _mk_msg(0, "Aku", "Aku coba dulu ya", t0),
        _mk_msg(1, "Aku", "udah besok saja", t0 + timedelta(minutes=1)),  # "ya" + " " + "udah" -> "ya udah"
        _mk_msg(2, "Dia", "Oke baik", t0 + timedelta(minutes=2)),
    ]
    join_analyzer = ChatAnalyzer(join_msgs, {"Aku", "Dia"})
    rep_res = join_analyzer.analyze_repetition()
    assert rep_res.findings["Aku"]["ya_udah"] == 1
    assert rep_res.evidence_summary is not None
    assert rep_res.evidence_summary.total_candidate_count == 0
    assert rep_res.evidence_summary.untraced_metric_count == 1
    assert rep_res.evidence_summary.coverage_status == "partial_provenance_join_boundary_mismatch"

    # Standalone RELATIONSHIP_STAGE: default False never infers completed classification
    all_msgs, text_msgs, participants = _build_rich_dyad_conversation()
    st_ret = EvidenceRetriever(text_msgs, participants, all_messages=all_msgs)
    st_refs, st_sum = st_ret.build_evidence_for_analysis(AnalysisKey.RELATIONSHIP_STAGE)
    assert len(st_refs) > 0
    assert st_sum.classification_status == "standalone_not_executed"
    assert st_sum.evidence_available is True
    assert st_sum.coverage_status == "partial_provenance_classifier_drivers"
    assert st_sum.sufficiency_status == "standalone_extraction_only"
    assert st_sum.sufficiency_status not in (
        "multi_driver_heuristic_support",
        "multi_driver_candidates_not_all_returned",
        "sparse_driver_evidence",
    )
    assert st_sum.distinct_scoring_direct_driver_count is None
    assert st_sum.returned_scoring_direct_driver_count is None
    assert st_sum.driver_coverage is not None and len(st_sum.driver_coverage) == 7

    # Standalone mixed-TZ skip & structural duration_span
    mixed_dyad = [
        _mk_msg(0, "Aku", "Pesan 1 naive", datetime(2025, 1, 1, 9, 0)),
        _mk_msg(1, "Dia", "Pesan 2 aware", datetime(2025, 1, 1, 9, 5, tzinfo=timezone.utc)),
    ]
    mixed_ret = EvidenceRetriever(mixed_dyad, {"Aku", "Dia"})
    m_refs, m_sum = mixed_ret.build_evidence_for_analysis(AnalysisKey.RELATIONSHIP_STAGE)
    assert len(m_refs) == 1
    assert m_refs[0].evidence_subtype == "duration_span"
    assert "anomaly=mixed_timezone_endpoints" in m_refs[0].rule_detail
    assert m_sum.driver_coverage is not None
    assert m_sum.driver_coverage[0].metric_value_summary == "unavailable (mixed_timezone_endpoints)"
    assert m_sum.classification_status == "standalone_not_executed"
    assert m_sum.sufficiency_status == "standalone_extraction_only"
    assert m_sum.distinct_scoring_direct_driver_count is None
    assert m_sum.returned_scoring_direct_driver_count is None

    # Malformed caller declarations fail closed
    for kwargs in (
        {"classification_completed": 1},
        {"classification_completed": "true"},
    ):
        with pytest.raises(ValueError):
            st_ret.build_evidence_for_analysis(AnalysisKey.RELATIONSHIP_STAGE, **kwargs)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        st_ret.build_evidence_for_analysis(
            AnalysisKey.RESPONSE_TIME,
            findings={"classification_available": True},
            classification_completed=True,
        )
    for bad_findings in (None, {}, {"classification_available": "yes"}):
        with pytest.raises(ValueError):
            st_ret.build_evidence_for_analysis(
                AnalysisKey.RELATIONSHIP_STAGE,
                findings=bad_findings,  # type: ignore[arg-type]
                classification_completed=True,
            )

    # Non-dyad unavailable in both standalone & explicit False
    triad_ret = EvidenceRetriever(text_msgs, {"Aku", "Dia", "Budi"})
    t_refs, t_sum = triad_ret.build_evidence_for_analysis(AnalysisKey.RELATIONSHIP_STAGE)
    assert t_refs == []
    assert t_sum.classification_status == "unavailable"
    assert t_sum.evidence_available is False
    assert t_sum.unavailable_reason == "non_dyad_classification_unavailable"
    assert t_sum.coverage_status == "unavailable"
    assert t_sum.sufficiency_status == "unavailable"
    assert t_sum.driver_coverage == ()
    assert t_sum.distinct_scoring_direct_driver_count is None
    assert t_sum.returned_scoring_direct_driver_count is None

    # enrich_results routing & spy verification
    analyzer = ChatAnalyzer(text_msgs, participants, all_messages=all_msgs)
    template_results = analyzer.run_all()
    spy_calls: List[Tuple[str, bool]] = []
    orig_build = st_ret.build_evidence_for_analysis

    def _spy(key: str, *, findings=None, classification_completed: bool = False):
        spy_calls.append((key, classification_completed))
        return orig_build(key, findings=findings, classification_completed=classification_completed)

    monkeypatch.setattr(st_ret, "build_evidence_for_analysis", _spy)
    fresh = [replace(r, evidence_refs=[], evidence_summary=None) for r in template_results]
    st_ret.enrich_results(fresh, classification_completed=True)
    assert spy_calls == [
        (r.key, r.key == AnalysisKey.RELATIONSHIP_STAGE) for r in fresh
    ]
    assert fresh[0].evidence_summary is not None
    assert fresh[0].evidence_summary.classification_status == "completed"
    # Non-dyad stage result passed through enrich_results(..., classification_completed=True) -> "unavailable"
    non_dyad_stage = replace(
        template_results[0],
        findings={"classification_available": False},
        evidence_refs=[],
        evidence_summary=None,
    )
    st_ret.enrich_results([non_dyad_stage], classification_completed=True)
    assert non_dyad_stage.evidence_summary is not None
    assert non_dyad_stage.evidence_summary.classification_status == "unavailable"

    # Duplicate non-stage key allowed
    dup_len = [
        replace(template_results[3], evidence_refs=[], evidence_summary=None),
        replace(template_results[3], evidence_refs=[], evidence_summary=None),
    ]
    st_ret.enrich_results(dup_len, classification_completed=True)
    assert all(r.evidence_summary is not None and r.evidence_summary.classification_status is None for r in dup_len)

    # Integrated K=1 -> multi_driver_candidates_not_all_returned, K=10 -> multi_driver_heuristic_support, sparse < 2
    ana_k1 = ChatAnalyzer(text_msgs, participants, all_messages=all_msgs, evidence_config=EvidenceConfig(max_refs_per_analysis=1))
    s_k1 = ana_k1.analyze_relationship_stage().evidence_summary
    assert s_k1 is not None
    assert s_k1.classification_status == "completed"
    assert s_k1.distinct_scoring_direct_driver_count is not None and s_k1.distinct_scoring_direct_driver_count >= 2
    assert s_k1.returned_scoring_direct_driver_count == 1
    assert s_k1.sufficiency_status == "multi_driver_candidates_not_all_returned"

    ana_k10 = ChatAnalyzer(text_msgs, participants, all_messages=all_msgs, evidence_config=EvidenceConfig(max_refs_per_analysis=10))
    res_k10 = ana_k10.analyze_relationship_stage()
    s_k10 = res_k10.evidence_summary
    assert s_k10 is not None
    assert s_k10.sufficiency_status == "multi_driver_heuristic_support"
    assert sum(d.returned_count for d in s_k10.driver_coverage) == s_k10.returned_count
    # Trailing double-text must NOT be flushed into double_text_non_trailing
    dt_only_msgs = [
        _mk_msg(0, "Aku", "Satu", datetime(2025, 1, 1, 10, 0)),
        _mk_msg(1, "Dia", "Jawab", datetime(2025, 1, 1, 10, 5)),
        _mk_msg(2, "Aku", "Trailing 1", datetime(2025, 1, 1, 10, 10)),
        _mk_msg(3, "Aku", "Trailing 2", datetime(2025, 1, 1, 10, 12)),
    ]
    trail_stage = ChatAnalyzer(dt_only_msgs, {"Aku", "Dia"}).analyze_relationship_stage()
    assert not any(r.evidence_subtype == "double_text_non_trailing" for r in trail_stage.evidence_refs)

    # Sparse (<2 scoring direct drivers): single msg -> only duration_span
    # Updated for T-010 Stage 2: classify() now returns undefined stage with unavailable reason
    sparse_stage = ChatAnalyzer([dt_only_msgs[0]], {"Aku", "Dia"}).analyze_relationship_stage()
    assert sparse_stage.evidence_summary is not None
    assert sparse_stage.evidence_summary.classification_status == "unavailable"
    # With fail-closed, distinct_scoring_direct_driver_count is None when no drivers returned
    assert sparse_stage.evidence_summary.distinct_scoring_direct_driver_count is None
    assert sparse_stage.evidence_summary.sufficiency_status == "unavailable"

    # Non-dyad integrated -> unavailable
    triad_stage = ChatAnalyzer(dt_only_msgs, {"Aku", "Dia", "Cici"}).analyze_relationship_stage()
    assert triad_stage.evidence_summary is not None
    assert triad_stage.evidence_summary.classification_status == "unavailable"

    # Mixed-TZ classify() failure propagates before build_evidence_for_analysis receives True
    broken_ana = ChatAnalyzer(mixed_dyad, {"Aku", "Dia"})
    calls_on_error: List[Any] = []
    monkeypatch.setattr(broken_ana.evidence_retriever, "build_evidence_for_analysis", lambda *a, **kw: calls_on_error.append((a, kw)))
    res = broken_ana.analyze_relationship_stage()
    # classify() now returns undefined stage instead of raising TypeError
    assert calls_on_error == []
    assert res.findings["pattern_key"] == "undefined"


def test_07_evidence_summary_counts_thresholds_and_coverage_ratio() -> None:
    empty_ana = ChatAnalyzer([], {"Aku", "Dia"})
    for res in empty_ana.run_all():
        s = res.evidence_summary
        assert s is not None
        assert s.counterexample_count is None
        assert s.counterexample_semantics is None
        # T-010 Stage 2: empty message list fails PA-MIN-1, returns unavailable
        assert s.coverage_status in ("none", "unavailable")
        assert s.coverage_ratio is None
        assert s.returned_count == 0
        assert s.is_truncated is False

    all_msgs, text_msgs, participants = _build_rich_dyad_conversation()
    zero_cap_ana = ChatAnalyzer(
        text_msgs,
        participants,
        all_messages=all_msgs,
        evidence_config=EvidenceConfig(max_refs_per_analysis=0),
    )
    for res in zero_cap_ana.run_all():
        s = res.evidence_summary
        assert s is not None
        if s.total_candidate_count > 0:
            assert s.returned_count == 0
            assert s.is_truncated is True
            assert s.coverage_ratio == 0.0
            if res.key == AnalysisKey.RELATIONSHIP_STAGE:
                assert s.coverage_status == "partial_provenance_classifier_drivers"
            elif res.key == AnalysisKey.MESSAGE_LENGTH:
                assert s.coverage_status == "illustrative_sample"
            elif res.key == AnalysisKey.REPETITION_PATTERNS and s.untraced_metric_count > 0:
                assert s.coverage_status == "partial_provenance_join_boundary_mismatch"
            else:
                assert s.coverage_status == "capped_sample"

    # min_pattern_threshold affects ONLY the 3 pattern detectors
    t0 = datetime(2025, 8, 1, 9, 0)
    pat_msgs = [
        _mk_msg(0, "Aku", "Kamu sayang aku kan? maaf", t0),
        _mk_msg(1, "Aku", "Benar ya kan? sorry", t0 + timedelta(minutes=1)),  # double text #1 + val #2 + rep #2
        _mk_msg(2, "Dia", "Ok", t0 + timedelta(minutes=2)),
        _mk_msg(3, "Aku", "Kamu cinta aku kan? maaf", t0 + timedelta(minutes=3)),
        _mk_msg(4, "Aku", "Lanjutan cepat nih", t0 + timedelta(minutes=4)),  # double text #2 + val #3 + rep #3
        _mk_msg(5, "Dia", "Iya", t0 + timedelta(minutes=5)),
    ]
    ana_t2 = ChatAnalyzer(pat_msgs, {"Aku", "Dia"}, evidence_config=EvidenceConfig(min_pattern_threshold=2))
    ana_t5 = ChatAnalyzer(pat_msgs, {"Aku", "Dia"}, evidence_config=EvidenceConfig(min_pattern_threshold=5))
    r2 = {r.key: r.evidence_summary for r in ana_t2.run_all()}
    r5 = {r.key: r.evidence_summary for r in ana_t5.run_all()}
    assert r2[AnalysisKey.VALIDATION_SEEKING].sufficiency_status == "repeated_pattern"
    assert r5[AnalysisKey.VALIDATION_SEEKING].sufficiency_status == "low_sample"
    assert r2[AnalysisKey.DOUBLE_TEXT].sufficiency_status == "repeated_pattern"
    assert r5[AnalysisKey.DOUBLE_TEXT].sufficiency_status == "low_sample"
    assert r2[AnalysisKey.REPETITION_PATTERNS].sufficiency_status == "repeated_pattern"
    assert r5[AnalysisKey.REPETITION_PATTERNS].sufficiency_status == "low_sample"
    # Non-pattern keys unaffected by min_pattern_threshold
    assert r2[AnalysisKey.RESPONSE_TIME].sufficiency_status == r5[AnalysisKey.RESPONSE_TIME].sufficiency_status
    assert r2[AnalysisKey.MESSAGE_LENGTH].sufficiency_status == r5[AnalysisKey.MESSAGE_LENGTH].sufficiency_status


def test_08_context_window_bounds_and_system_filtering() -> None:
    t0 = datetime(2025, 9, 1, 8, 0)
    all_msgs = [
        _mk_msg(0, "Aku", "Pesan ep1 awal", t0),
        _mk_msg(1, "Aku", "Pesan ep1 lanjutan", t0 + timedelta(minutes=2)),
        _mk_msg(2, "__system__", "System divider", t0 + timedelta(hours=8), msg_type=MessageType.SYSTEM),
        _mk_msg(3, "Dia", "<Media omitted>", t0 + timedelta(hours=8, minutes=1), msg_type=MessageType.MEDIA, media_type="photo"),
        _mk_msg(4, "Dia", "Pembuka teks ep2", t0 + timedelta(hours=8, minutes=2)),
        _mk_msg(5, "Aku", "This message was deleted", t0 + timedelta(hours=8, minutes=3), msg_type=MessageType.DELETED),
    ]
    ret_filtered = EvidenceRetriever(
        [m for m in all_msgs if m.message_type == MessageType.TEXT],
        {"Aku", "Dia"},
        all_messages=all_msgs,
        config=EvidenceConfig(
            context_before=2,
            context_after=2,
            respect_episode_boundaries=True,
            include_system_in_context=False,
            snippet_mode="redacted_bounded",
        ),
    )
    # Anchor at idx 4 (Dia TEXT): before skips SYSTEM(2) and hits MEDIA(3), stops before ep1(0,1)!
    cb, ca = ret_filtered.get_context_window(4)
    assert [c.message_index for c in cb] == [3]
    assert cb[0].snippet == "[MEDIA:photo]"
    assert cb[0].relative_offset == -1
    assert [c.message_index for c in ca] == [5]
    assert ca[0].snippet == "[DELETED_MESSAGE]"
    assert ca[0].relative_offset == 1

    # Response pair (1, 4) anchored at second message (4): context_before is idx 0 with offset 0 - 4 = -4!
    rt_refs, _ = ret_filtered.build_evidence_for_analysis(AnalysisKey.RESPONSE_TIME)
    rt_ref = rt_refs[0]
    assert rt_ref.message_indices == (1, 4)
    assert rt_ref.message_index == 4
    assert [c.message_index for c in rt_ref.context_before] == [0]
    assert rt_ref.context_before[0].relative_offset == -4
    assert [c.message_index for c in rt_ref.context_between] == [3]
    assert rt_ref.context_between[0].relative_offset == -1
    assert rt_ref.skipped_system_between_count == 1
    assert [c.message_index for c in rt_ref.context_after] == [5]
    assert rt_ref.context_after[0].relative_offset == 1

    # With include_system_in_context=True and respect_episode_boundaries=False, SYSTEM(2) & ep1(0,1) are visible
    ret_open = EvidenceRetriever(
        [m for m in all_msgs if m.message_type == MessageType.TEXT],
        {"Aku", "Dia"},
        all_messages=all_msgs,
        config=EvidenceConfig(
            context_before=3,
            context_after=2,
            respect_episode_boundaries=False,
            include_system_in_context=True,
            snippet_mode="redacted_bounded",
        ),
    )
    cb_open, _ = ret_open.get_context_window(4)
    assert [c.message_index for c in cb_open] == [1, 2, 3]
    assert cb_open[1].snippet == "[SYSTEM_EVENT]"


def test_09b_intervening_pair_context_between_question_and_reply() -> None:
    t0 = datetime(2025, 10, 1, 9, 0)
    all_msgs = [
        _mk_msg(0, "Aku", "Kapan kamu pulang?", t0),
        _mk_msg(1, "Aku", "Tolong kabari ya", t0 + timedelta(minutes=2)),
        _mk_msg(2, "Aku", "<Media omitted>", t0 + timedelta(minutes=3), msg_type=MessageType.MEDIA, media_type="audio"),
        _mk_msg(3, "Aku", "Oh hampir lupa", t0 + timedelta(hours=7)),  # New episode (> 6h)
        _mk_msg(4, "Dia", "Sore nanti aku pulang", t0 + timedelta(hours=7, minutes=5)),
    ]
    text_msgs = [m for m in all_msgs if m.message_type == MessageType.TEXT]
    ret_cap2 = EvidenceRetriever(
        text_msgs,
        {"Aku", "Dia"},
        all_messages=all_msgs,
        config=EvidenceConfig(respect_episode_boundaries=True, max_context_between=2),
    )
    q_refs, _ = ret_cap2.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    pair = q_refs[0]
    assert pair.message_indices == (0, 4)
    assert pair.message_index == 0
    assert pair.intervening_total_count == 3
    assert pair.intervening_context_truncated is True
    assert [c.message_index for c in pair.context_between] == [1, 2]
    assert [c.relative_offset for c in pair.context_between] == [1, 2]

    ret_cap10 = EvidenceRetriever(
        text_msgs,
        {"Aku", "Dia"},
        all_messages=all_msgs,
        config=EvidenceConfig(respect_episode_boundaries=True, max_context_between=10),
    )
    pair_full = ret_cap10.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)[0][0]
    assert [c.message_index for c in pair_full.context_between] == [1, 2, 3]
    assert pair_full.context_between[2].episode_id != pair_full.episode_id
    assert pair_full.intervening_context_truncated is False


def test_10_privacy_config_redaction_regex_and_legacy_previews() -> None:
    # Config validation: bool rejection, bounds, NFC+casefold collisions, duplicate collapse
    for bad_cfg in (
        {"enabled": 1},
        {"max_refs_per_analysis": True},
        {"max_refs_per_analysis": -1},
        {"max_snippet_chars": 11},
        {"min_pattern_threshold": 1},
        {"snippet_mode": "raw"},
        {"anonymization_map": {"Budi": "[P1]", "budi": "[P2]"}},
        {"anonymization_map": {"Straße": "[P1]", "STRASSE": "[P2]"}},
        {"anonymization_map": {"": "[P1]"}},
    ):
        with pytest.raises(ValueError):
            EvidenceConfig(**bad_cfg)  # type: ignore[arg-type]

    dedup_cfg = EvidenceConfig(anonymization_map=[("budi", "[P1]"), ("Budi", "[P1]")])
    assert dedup_cfg.anonymization_map == (("Budi", "[P1]"),)

    # Ordered PII scrub, Unicode NFC + casefold (Turkic & sharp-s & metacharacters), no rescanning, pipe escape
    anon_cfg = EvidenceConfig(
        max_snippet_chars=200,
        snippet_mode="redacted_bounded",
        anonymization_map={
            "Irfan": "[PERSON_1]",
            "İlham": "[PERSON_2]",
            "Strauß": "[PERSON_3]",
            "Budi Santoso": "[FULL_BUDI]",
            "Budi": "Budi [TAG]",  # Contains key itself: verifies zero rescanning
            "C++": "[LANG]",
            "A.B.": "[INIT]",
        },
    )
    out = sanitize_text_for_preview(
        "IRFAN ırfan İrfan İLHAM i\u0307lham STRAUSS strauß Budi Santoso Budi C++ A.B. | https://a.com/x@y?q=1. a+1@b.id +62 812-3456-7890 @admin",
        max_chars=400,
        config=anon_cfg,
    )
    assert "[PERSON_1] ırfan İrfan [PERSON_2] [PERSON_2] [PERSON_3] [PERSON_3] [FULL_BUDI] Budi [TAG] [LANG] [INIT] \\|" in out
    assert "[REDACTED_URL]." in out
    assert "[REDACTED_EMAIL]" in out
    assert "[REDACTED_PHONE]" in out
    assert "[REDACTED_MENTION]" in out
    assert "812-3456-7890" not in out
    assert "a+1@b.id" not in out

    # Unicode-sequence-aware truncation (variation selector U+FE0F, ZWJ, placeholder retreat)
    zwj_str = "Halo dunia 👩\u200d🔬 lagi ❤️"
    trunc_zwj = sanitize_text_for_preview(zwj_str, max_chars=15, config=anon_cfg)
    assert len(trunc_zwj) <= 15
    assert not trunc_zwj.endswith("\u200d...")
    ph_cross = "Kata pembuka panjang sekali sebelum +62 812-3456-7890 selesai"
    trunc_ph = sanitize_text_for_preview(ph_cross, max_chars=48, config=anon_cfg)
    assert len(trunc_ph) <= 48
    assert "[REDACTED_" not in trunc_ph or "[REDACTED_PHONE]" in trunc_ph

    # EMOTION_TIMELINE unconditional no-snippet invariant even under redacted_bounded
    t0 = datetime(2025, 1, 1, 9, 0)
    emo_msgs = [
        _mk_msg(0, "Aku", "Aku senang secret_marker_token irfan@mail.com", t0),
    ]
    emo_ana = ChatAnalyzer(
        emo_msgs,
        {"Aku", "Dia"},
        evidence_config=EvidenceConfig(snippet_mode="redacted_bounded"),
    )
    emo_res = emo_ana.analyze_emotion_timeline()
    assert "secret_marker_token" not in json.dumps(asdict(emo_res), ensure_ascii=False)
    assert emo_res.evidence_refs[0].snippet is None
    assert emo_res.evidence_summary is not None
    assert emo_res.evidence_summary.snippet_policy == "unconditional_no_snippet_t007_invariant"

    # OQ-1: redact_legacy_findings_previews=True default sanitizes full text BEFORE 100/50-char truncation
    # Phone crossing char 100 in validation example; email & URL crossing char 50 in double text preview
    val_msg = (
        "Kamu sayang aku kan? " + ("a" * 74) + " +62 812-3456-7890 end"
    )
    dt_msg_1 = "Aku cerita dulu ya panjang sekali " + ("x" * 10) + " rahasia.test@example.com lanjut"
    dt_msg_2 = "Klik tautan penting ini sekarang juga ya " + "https://example.org/secret/token"
    assert "+62" in val_msg[:100] and "+62 812-3456-7890" not in val_msg[:100]
    assert "rahas" in dt_msg_1[:50] and "rahasia.test@example.com" not in dt_msg_1[:50]
    assert "https://e" in dt_msg_2[:50] and "https://example.org" not in dt_msg_2[:50]

    legacy_msgs = [
        _mk_msg(0, "Aku", val_msg, t0),
        _mk_msg(1, "Aku", dt_msg_1, t0 + timedelta(minutes=2)),
        _mk_msg(2, "Aku", dt_msg_2, t0 + timedelta(minutes=4)),
    ]
    default_ana = ChatAnalyzer(legacy_msgs, {"Aku", "Dia"})
    assert default_ana._evidence_config.redact_legacy_findings_previews is True
    val_res = default_ana.analyze_validation_seeking()
    dt_res = default_ana.analyze_after_read()
    ex = val_res.findings["Aku"]["examples"][0]
    assert len(ex) <= 100
    assert ex != val_msg[:100]
    assert "+62 812-3456-7890" not in ex
    assert "+62" not in ex and "812" not in ex and "3456" not in ex and "7890" not in ex
    assert "[REDACTED_" not in ex or "[REDACTED_PHONE]" in ex
    dt_prevs = dt_res.findings["Aku"]["sequences"][0]["preview"]
    assert all(len(p) <= 50 for p in dt_prevs)
    assert dt_prevs[1] != dt_msg_1[:50]
    assert dt_prevs[2] != dt_msg_2[:50]
    assert "rahasia.test@example.com" not in dt_prevs[1]
    assert "rahas" not in dt_prevs[1] and "@example" not in dt_prevs[1]
    assert "https://example.org" not in dt_prevs[2]
    assert "https://" not in dt_prevs[2] and "http" not in dt_prevs[2] and "example" not in dt_prevs[2]
    assert all(
        "[REDACTED_" not in p
        or any(tok in p for tok in ("[REDACTED_EMAIL]", "[REDACTED_URL]", "[REDACTED_PHONE]"))
        for p in dt_prevs
    )

    # Explicit opt-out False preserves exact historical raw slices msg[:100] & m.content[:50]
    opt_out_ana = ChatAnalyzer(
        legacy_msgs,
        {"Aku", "Dia"},
        evidence_config=EvidenceConfig(redact_legacy_findings_previews=False),
    )
    assert opt_out_ana.analyze_validation_seeking().findings["Aku"]["examples"][0] == val_msg[:100]
    assert opt_out_ana.analyze_after_read().findings["Aku"]["sequences"][0]["preview"] == [
        val_msg[:50],
        dt_msg_1[:50],
        dt_msg_2[:50],
    ]


def test_10b_legacy_preview_in_loop_and_trailing_flush_b01_regression() -> None:
    t0 = datetime(2025, 1, 1, 9, 0)

    # A. Phone crossing 100-char boundary in analyze_validation_seeking()
    val_retreat = "Kamu sayang aku kan? " + ("a" * 74) + " +62 812-3456-7890 end"
    val_fit = "Kamu sayang aku kan? " + ("b" * 62) + " +62 812-3456-7890"
    assert "+62" in val_retreat[:100] and "+62 812-3456-7890" not in val_retreat[:100]
    assert "+62 812-3456-789" in val_fit[:100] and "+62 812-3456-7890" not in val_fit[:100]

    val_msgs = [
        _mk_msg(0, "Aku", val_retreat, t0),
        _mk_msg(1, "Aku", val_fit, t0 + timedelta(minutes=1)),
    ]
    default_val_ana = ChatAnalyzer(val_msgs, {"Aku", "Dia"})
    assert default_val_ana._evidence_config.redact_legacy_findings_previews is True
    val_examples = default_val_ana.analyze_validation_seeking().findings["Aku"]["examples"]
    ex_retreat, ex_fit = val_examples[0], val_examples[1]
    assert len(ex_retreat) <= 100
    assert ex_retreat != val_retreat[:100]
    assert "+62" not in ex_retreat and "812" not in ex_retreat and "3456" not in ex_retreat and "7890" not in ex_retreat
    assert ex_retreat.endswith("...")
    assert "[REDACTED_" not in ex_retreat
    assert len(ex_fit) <= 100
    assert ex_fit != val_fit[:100]
    assert "[REDACTED_PHONE]" in ex_fit
    assert "+62" not in ex_fit and "812" not in ex_fit and "3456" not in ex_fit

    opt_out_val_ana = ChatAnalyzer(
        val_msgs,
        {"Aku", "Dia"},
        evidence_config=EvidenceConfig(redact_legacy_findings_previews=False),
    )
    assert opt_out_val_ana.analyze_validation_seeking().findings["Aku"]["examples"] == [
        val_retreat[:100],
        val_fit[:100],
    ]

    # B. Boundary-crossing PII messages for analyze_after_read() (50-char preview cap)
    email_retreat = "Aku cerita dulu ya panjang sekali " + ("x" * 10) + " rahasia.test@example.com lanjut"
    url_retreat = "Klik tautan penting ini sekarang juga ya " + "https://example.org/secret/token"
    email_fit = "Kontak rahasia aku sekarang ini: rahasia.test@example.com"
    url_fit = "Buka halaman rahasia ini segera: https://example.org/secret/token"
    phone_fit = "Nomor pribadiku yang aktif ini ya +62 812-3456-7890"

    assert "rahas" in email_retreat[:50] and "rahasia.test@example.com" not in email_retreat[:50]
    assert "https://e" in url_retreat[:50] and "https://example.org" not in url_retreat[:50]
    assert "rahasia.test@exam" in email_fit[:50] and "rahasia.test@example.com" not in email_fit[:50]
    assert "https://example.o" in url_fit[:50] and "https://example.org/secret/token" not in url_fit[:50]
    assert "+62 812-3456-789" in phone_fit[:50] and "+62 812-3456-7890" not in phone_fit[:50]

    def _assert_clean_preview(preview: str, raw: str, kind: str) -> None:
        assert len(preview) <= 50
        assert preview != raw[:50]
        if kind == "email_retreat":
            assert "rahas" not in preview and "@exam" not in preview and "[REDACTED_" not in preview
            assert preview.endswith("...")
        elif kind == "url_retreat":
            assert "https://" not in preview and "http" not in preview and "example" not in preview and "secret" not in preview
            assert "[REDACTED_" not in preview
            assert preview.endswith("...")
        elif kind == "email_fit":
            assert "[REDACTED_EMAIL]" in preview
            assert "rahasia.test" not in preview and "@exam" not in preview and "example" not in preview
        elif kind == "url_fit":
            assert "[REDACTED_URL]" in preview
            assert "https://" not in preview and "example" not in preview and "secret" not in preview
        elif kind == "phone_fit":
            assert "[REDACTED_PHONE]" in preview
            assert "+62" not in preview and "812" not in preview and "3456" not in preview
        else:
            raise AssertionError(f"Unknown preview kind: {kind}")

    # Scenario 1: In-loop flush ONLY (run closed by another sender, no trailing run)
    in_loop_only_msgs = [
        _mk_msg(0, "Aku", email_retreat, t0),
        _mk_msg(1, "Aku", url_retreat, t0 + timedelta(minutes=2)),
        _mk_msg(2, "Aku", email_fit, t0 + timedelta(minutes=4)),
        _mk_msg(3, "Dia", "Oke sip", t0 + timedelta(minutes=6)),
    ]
    res_in_loop_default = ChatAnalyzer(in_loop_only_msgs, {"Aku", "Dia"}).analyze_after_read()
    assert res_in_loop_default.findings["Aku"]["double_text_count"] == 1
    assert len(res_in_loop_default.findings["Aku"]["sequences"]) == 1
    in_loop_prevs = res_in_loop_default.findings["Aku"]["sequences"][0]["preview"]
    for prev, raw, kind in zip(
        in_loop_prevs,
        (email_retreat, url_retreat, email_fit),
        ("email_retreat", "url_retreat", "email_fit"),
    ):
        _assert_clean_preview(prev, raw, kind)

    res_in_loop_opt_out = ChatAnalyzer(
        in_loop_only_msgs,
        {"Aku", "Dia"},
        evidence_config=EvidenceConfig(redact_legacy_findings_previews=False),
    ).analyze_after_read()
    assert res_in_loop_opt_out.findings["Aku"]["sequences"][0]["preview"] == [
        email_retreat[:50],
        url_retreat[:50],
        email_fit[:50],
    ]

    # Scenario 2: Trailing flush ONLY (run stays open until EOF, exercises B-01 line 656)
    trailing_only_msgs = [
        _mk_msg(0, "Aku", email_retreat, t0),
        _mk_msg(1, "Aku", url_retreat, t0 + timedelta(minutes=2)),
        _mk_msg(2, "Aku", url_fit, t0 + timedelta(minutes=4)),
    ]
    res_trailing_default = ChatAnalyzer(trailing_only_msgs, {"Aku", "Dia"}).analyze_after_read()
    assert res_trailing_default.findings["Aku"]["double_text_count"] == 1
    assert len(res_trailing_default.findings["Aku"]["sequences"]) == 1
    trailing_prevs = res_trailing_default.findings["Aku"]["sequences"][0]["preview"]
    for prev, raw, kind in zip(
        trailing_prevs,
        (email_retreat, url_retreat, url_fit),
        ("email_retreat", "url_retreat", "url_fit"),
    ):
        _assert_clean_preview(prev, raw, kind)

    res_trailing_opt_out = ChatAnalyzer(
        trailing_only_msgs,
        {"Aku", "Dia"},
        evidence_config=EvidenceConfig(redact_legacy_findings_previews=False),
    ).analyze_after_read()
    assert res_trailing_opt_out.findings["Aku"]["sequences"][0]["preview"] == [
        email_retreat[:50],
        url_retreat[:50],
        url_fit[:50],
    ]

    # Scenario 3: Combined in-loop flush (sequences[0]) + trailing flush (sequences[1]) in one conversation
    combined_msgs = [
        _mk_msg(0, "Aku", email_fit, t0),
        _mk_msg(1, "Aku", url_fit, t0 + timedelta(minutes=2)),
        _mk_msg(2, "Aku", phone_fit, t0 + timedelta(minutes=4)),
        _mk_msg(3, "Dia", "Noted", t0 + timedelta(minutes=6)),
        _mk_msg(4, "Aku", email_retreat, t0 + timedelta(minutes=10)),
        _mk_msg(5, "Aku", url_retreat, t0 + timedelta(minutes=12)),
        _mk_msg(6, "Aku", email_fit, t0 + timedelta(minutes=14)),
    ]
    res_combined_default = ChatAnalyzer(combined_msgs, {"Aku", "Dia"}).analyze_after_read()
    assert res_combined_default.findings["Aku"]["double_text_count"] == 2
    combined_seqs = res_combined_default.findings["Aku"]["sequences"]
    assert len(combined_seqs) == 2
    for prev, raw, kind in zip(
        combined_seqs[0]["preview"],
        (email_fit, url_fit, phone_fit),
        ("email_fit", "url_fit", "phone_fit"),
    ):
        _assert_clean_preview(prev, raw, kind)
    for prev, raw, kind in zip(
        combined_seqs[1]["preview"],
        (email_retreat, url_retreat, email_fit),
        ("email_retreat", "url_retreat", "email_fit"),
    ):
        _assert_clean_preview(prev, raw, kind)

    res_combined_opt_out = ChatAnalyzer(
        combined_msgs,
        {"Aku", "Dia"},
        evidence_config=EvidenceConfig(redact_legacy_findings_previews=False),
    ).analyze_after_read()
    combined_opt_out_seqs = res_combined_opt_out.findings["Aku"]["sequences"]
    assert len(combined_opt_out_seqs) == 2
    assert combined_opt_out_seqs[0]["preview"] == [email_fit[:50], url_fit[:50], phone_fit[:50]]
    assert combined_opt_out_seqs[1]["preview"] == [email_retreat[:50], url_retreat[:50], email_fit[:50]]


def test_11_import_orders_and_standalone_retriever_without_injected_segmentation() -> None:
    repo_root = str(Path(__file__).resolve().parents[1])
    for cmd_code in (
        "import chat_analyzer.evidence; import chat_analyzer.analysis",
        "import chat_analyzer.analysis; import chat_analyzer.evidence",
    ):
        proc = subprocess.run(
            [sys.executable, "-c", cmd_code],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

    all_msgs, text_msgs, participants = _build_rich_dyad_conversation()
    standalone = EvidenceRetriever(text_msgs, participants)  # no segmentation_result injected
    refs_q, sum_q = standalone.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    assert sum_q.returned_count == len(refs_q)

    # Legacy 5/6/7-arg AnalysisResult construction compatibility
    r5 = AnalysisResult("n", "d", {"x": 1}, "i", "r")
    assert r5.evidence_refs == [] and r5.evidence_summary is None
    r7 = AnalysisResult("n", "d", {"x": 1}, "i", "r", None, AnalysisKey.MESSAGE_LENGTH)
    assert r7.evidence_refs == [] and r7.evidence_summary is None

    # CLI JSON serialization smoke test
    json_payload = json.dumps(
        [asdict(r) for r in ChatAnalyzer(text_msgs, participants, all_messages=all_msgs).run_all()],
        ensure_ascii=False,
    )
    parsed = json.loads(json_payload)
    assert len(parsed) == 9
    assert all("evidence_refs" in item and "evidence_summary" in item for item in parsed)

    # 10k-message scale performance sanity check
    t0 = datetime(2025, 1, 1, 0, 0)
    scale_msgs = [
        _mk_msg(i, "Aku" if i % 2 == 0 else "Dia", f"Pesan ke {i} ya?" if i % 10 == 0 else f"Halo {i}", t0 + timedelta(minutes=i))
        for i in range(10000)
    ]
    start = time.perf_counter()
    scale_ret = EvidenceRetriever(scale_msgs, {"Aku", "Dia"})
    for k in ANALYSIS_KEYS:
        scale_ret.build_evidence_for_analysis(k)
    elapsed = time.perf_counter() - start
    assert elapsed < 10.0


def test_12_bounded_context_with_long_system_runs() -> None:
    t0 = datetime(2025, 11, 1, 8, 0)
    all_msgs: List[Message] = []
    idx = 0

    def _add_sys(count: int, cur_t: datetime) -> datetime:
        nonlocal idx
        for _ in range(count):
            all_msgs.append(_mk_msg(idx, "__system__", "System log", cur_t, msg_type=MessageType.SYSTEM))
            idx += 1
            cur_t += timedelta(seconds=1)
        return cur_t

    cur_t = _add_sys(5000, t0)
    q1_idx = idx
    all_msgs.append(_mk_msg(idx, "Aku", "Pertanyaan langsung?", cur_t))
    idx += 1
    cur_t = _add_sys(5000, cur_t + timedelta(seconds=1))
    r1_idx = idx
    all_msgs.append(_mk_msg(idx, "Dia", "Balasan langsung setelah 5000 system", cur_t))
    idx += 1

    # Question with EXACTLY 1 eligible intervening message
    cur_t += timedelta(minutes=1)
    q2_idx = idx
    all_msgs.append(_mk_msg(idx, "Aku", "Pertanyaan dengan 1 intervening?", cur_t))
    idx += 1
    cur_t = _add_sys(2000, cur_t + timedelta(seconds=1))
    mid1_idx = idx
    all_msgs.append(_mk_msg(idx, "Aku", "Satu pesan sisipan", cur_t))
    idx += 1
    cur_t = _add_sys(3000, cur_t + timedelta(seconds=1))
    r2_idx = idx
    all_msgs.append(_mk_msg(idx, "Dia", "Balasan ke-2", cur_t))
    idx += 1
    _add_sys(5000, cur_t + timedelta(seconds=1))

    text_msgs = [m for m in all_msgs if m.message_type == MessageType.TEXT]

    # (a, b, c) max_context_between=0 -> never returns any context_between items
    ret_zero = EvidenceRetriever(
        text_msgs,
        {"Aku", "Dia"},
        all_messages=all_msgs,
        config=EvidenceConfig(max_refs_per_analysis=10, max_context_between=0, include_system_in_context=False),
    )
    q_zero_refs, _ = ret_zero.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    by_indices = {r.message_indices: r for r in q_zero_refs}

    pair_zero_elig = by_indices[(q1_idx, r1_idx)]
    assert pair_zero_elig.context_between == ()
    assert pair_zero_elig.intervening_total_count == 0
    assert pair_zero_elig.skipped_system_between_count == 5000
    assert pair_zero_elig.intervening_context_truncated is False
    ret_zero.resolve_ref(pair_zero_elig)

    pair_one_elig = by_indices[(q2_idx, r2_idx)]
    assert pair_one_elig.context_between == ()
    assert pair_one_elig.intervening_total_count == 1
    assert pair_one_elig.skipped_system_between_count == 5000
    assert pair_one_elig.intervening_context_truncated is True
    ret_zero.resolve_ref(pair_one_elig)

    # (d) Positive max_context_between > 0 returns exact eligible intervening item across 5000 SYSTEM msgs
    ret_pos = EvidenceRetriever(
        text_msgs,
        {"Aku", "Dia"},
        all_messages=all_msgs,
        config=EvidenceConfig(max_refs_per_analysis=10, max_context_between=5, include_system_in_context=False),
    )
    q_pos_refs, _ = ret_pos.build_evidence_for_analysis(AnalysisKey.QUESTION_PATTERNS)
    pair_pos = {r.message_indices: r for r in q_pos_refs}[(q2_idx, r2_idx)]
    assert [c.message_index for c in pair_pos.context_between] == [mid1_idx]
    assert pair_pos.intervening_total_count == 1
    assert pair_pos.skipped_system_between_count == 5000
    assert pair_pos.intervening_context_truncated is False
    ret_pos.resolve_ref(pair_pos)
