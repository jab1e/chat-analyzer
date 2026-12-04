"""Comprehensive unit and invariant tests for T-006 Stage 1 segmentation engine (R3)."""

from __future__ import annotations

from typing import Optional

import copy
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from chat_analyzer.analysis import (
    Episode,
    SegmentationAnomaly,
    SegmentationConfig,
    SegmentationResult,
    SpeakerTransition,
    Turn,
    segment_conversation,
)
from chat_analyzer.models import Message, MessageType
from chat_analyzer.parsers import ChatParser


class TestConversationSegmentation(unittest.TestCase):
    """31 deterministic test cases covering the approved T-006 R3 test matrix and invariants."""

    def _msg(
        self,
        sender: str,
        ts: datetime,
        *,
        content: str = "hello",
        msg_type: MessageType = MessageType.TEXT,
        msg_id: str = "",
        line_number: int = 0,
        end_line_number: int = 0,
        tz_aware: Optional[bool] = None,
    ) -> Message:
        inferred_aware = ts.tzinfo is not None and ts.utcoffset() is not None
        return Message(
            timestamp=ts,
            sender=sender,
            content=content,
            raw_line=f"raw:{sender}:{content}",
            is_question=content.endswith("?"),
            word_count=len(content.split()) if msg_type == MessageType.TEXT else 0,
            char_count=len(content) if msg_type == MessageType.TEXT else 0,
            message_id=msg_id,
            message_type=msg_type,
            line_number=line_number,
            end_line_number=end_line_number or line_number,
            timezone_aware=inferred_aware if tz_aware is None else tz_aware,
        )

    def _assert_invariants(self, messages: list[Message], result: SegmentationResult) -> None:
        # 1. Total input message accounting
        self.assertEqual(result.total_input_messages, len(messages))
        self.assertEqual(
            result.total_input_messages,
            result.activity_message_count
            + result.system_message_count
            + result.invalid_sender_message_count,
        )
        self.assertEqual(
            result.activity_message_count,
            result.turn_eligible_message_count + result.excluded_activity_message_count,
        )

        # 2. Episode & Turn conservation
        self.assertEqual(
            sum(ep.activity_message_count for ep in result.episodes),
            result.activity_message_count,
        )
        self.assertEqual(
            sum(ep.turn_eligible_message_count for ep in result.episodes),
            result.turn_eligible_message_count,
        )
        self.assertEqual(
            sum(t.message_count for t in result.turns),
            result.turn_eligible_message_count,
        )
        self.assertEqual(
            sum(ep.turn_count for ep in result.episodes),
            len(result.turns),
        )

        # 3. Episode activity provenance partition (exact set + source order)
        expected_activity_indices = [
            idx
            for idx, m in enumerate(messages)
            if m.message_type in (MessageType.TEXT, MessageType.MEDIA, MessageType.DELETED)
            and isinstance(m.sender, str)
            and bool(m.sender.strip())
            and m.sender != "__system__"
        ]
        all_ep_indices: list[int] = []
        for ep in result.episodes:
            self.assertEqual(len(ep.activity_message_indices), ep.activity_message_count)
            self.assertEqual(len(ep.activity_message_ids), len(ep.activity_message_indices))
            self.assertEqual(list(ep.activity_message_indices), sorted(ep.activity_message_indices))
            for idx, mid in zip(ep.activity_message_indices, ep.activity_message_ids):
                self.assertEqual(mid, messages[idx].message_id)
            all_ep_indices.extend(ep.activity_message_indices)
        self.assertEqual(len(all_ep_indices), len(set(all_ep_indices)))
        self.assertEqual(set(all_ep_indices), set(expected_activity_indices))
        self.assertEqual(all_ep_indices, expected_activity_indices)
        self.assertEqual(len(all_ep_indices), result.activity_message_count)

        # 3b. Turn eligible provenance partition (exact set + source order + endpoints)
        expected_turn_indices = [
            idx
            for idx in expected_activity_indices
            if messages[idx].message_type == MessageType.TEXT
            or (
                messages[idx].message_type == MessageType.MEDIA
                and result.config.include_media_in_turns
            )
            or (
                messages[idx].message_type == MessageType.DELETED
                and result.config.include_deleted_in_turns
            )
        ]
        all_turn_indices: list[int] = []
        for turn in result.turns:
            self.assertEqual(turn.message_count, len(turn.message_indices))
            self.assertGreater(len(turn.message_indices), 0)
            self.assertEqual(turn.start_index, turn.message_indices[0])
            self.assertEqual(turn.end_index, turn.message_indices[-1])
            self.assertEqual(list(turn.message_indices), sorted(turn.message_indices))
            self.assertEqual(len(turn.message_ids), len(turn.message_indices))
            for idx, mid in zip(turn.message_indices, turn.message_ids):
                self.assertEqual(mid, messages[idx].message_id)
            all_turn_indices.extend(turn.message_indices)
        self.assertEqual(len(all_turn_indices), len(set(all_turn_indices)))
        self.assertEqual(set(all_turn_indices), set(expected_turn_indices))
        self.assertEqual(all_turn_indices, expected_turn_indices)

        # 4. Opening & left-censoring conservation
        self.assertEqual(
            sum(c for _, c in result.activity_openings_by_sender),
            len(result.episodes),
        )
        self.assertEqual(
            sum(c for _, c in result.gap_observed_episode_openings_by_sender),
            len(result.episodes) - result.left_censored_episode_count,
        )
        self.assertEqual(
            sum(c for _, c in result.turn_openings_by_sender),
            sum(1 for ep in result.episodes if ep.turn_count > 0),
        )
        self.assertEqual(
            sum(c for _, c in result.turn_counts_by_sender),
            len(result.turns),
        )

        # 5. Transition attribution reconciliation
        self.assertEqual(
            sum(c for _, c in result.transitions_sent_by_sender),
            len(result.transitions),
        )
        self.assertEqual(
            sum(c for _, c in result.transitions_received_by_sender),
            len(result.transitions),
        )
        self.assertEqual(
            sum(ep.speaker_transition_count for ep in result.episodes),
            len(result.transitions),
        )

    def test_01_empty_input(self):
        res = segment_conversation([])
        self.assertEqual(res.turns, ())
        self.assertEqual(res.episodes, ())
        self.assertEqual(res.transitions, ())
        self.assertEqual(res.left_censored_episode_count, 0)
        self._assert_invariants([], res)

    def test_02_single_message(self):
        msgs = [self._msg("Alice", datetime(2026, 1, 1, 8, 0), msg_id="m1", line_number=1)]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.turns), 1)
        self.assertEqual(len(res.episodes), 1)
        self.assertTrue(res.episodes[0].is_left_censored)
        self.assertEqual(res.activity_openings_by_sender, (("Alice", 1),))
        self.assertEqual(res.gap_observed_episode_openings_by_sender, ())
        self.assertEqual(res.transitions, ())
        self._assert_invariants(msgs, res)

    def test_03_left_censored_first_and_gap_observed_second(self):
        msgs = [
            self._msg("Alice", datetime(2026, 1, 1, 8, 0), msg_id="m1", line_number=1),
            self._msg("Bob", datetime(2026, 1, 1, 14, 0), msg_id="m2", line_number=2),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.episodes), 2)
        self.assertTrue(res.episodes[0].is_left_censored)
        self.assertIsNone(res.episodes[0].preceding_gap_seconds)
        self.assertFalse(res.episodes[1].is_left_censored)
        self.assertEqual(res.episodes[1].preceding_gap_seconds, 6 * 3600.0)
        self.assertEqual(res.activity_openings_by_sender, (("Alice", 1), ("Bob", 1)))
        self.assertEqual(res.gap_observed_episode_openings_by_sender, (("Bob", 1),))
        self._assert_invariants(msgs, res)

    def test_04_excluded_media_first_activity(self):
        msgs = [
            self._msg("Alice", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.MEDIA, msg_id="m1", line_number=1),
            self._msg("Bob", datetime(2026, 1, 1, 14, 0), msg_type=MessageType.TEXT, msg_id="m2", line_number=2),
        ]
        cfg = SegmentationConfig(episode_gap_minutes=240.0, include_media_in_turns=False)
        res = segment_conversation(msgs, cfg)
        self.assertEqual(len(res.episodes), 2)
        self.assertTrue(res.episodes[0].is_left_censored)
        self.assertEqual(res.episodes[0].opening_activity_sender, "Alice")
        self.assertEqual(res.episodes[0].turn_count, 0)
        self.assertFalse(res.episodes[1].is_left_censored)
        self.assertEqual(res.episodes[1].opening_activity_sender, "Bob")
        self.assertEqual(res.episodes[1].opening_turn_sender, "Bob")
        self.assertEqual(res.gap_observed_episode_openings_by_sender, (("Bob", 1),))
        self._assert_invariants(msgs, res)

    def test_05_excluded_deleted_first_activity(self):
        msgs = [
            self._msg("Alice", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.DELETED, msg_id="m1", line_number=1),
            self._msg("Bob", datetime(2026, 1, 1, 14, 0), msg_type=MessageType.TEXT, msg_id="m2", line_number=2),
        ]
        cfg = SegmentationConfig(episode_gap_minutes=240.0, include_deleted_in_turns=False)
        res = segment_conversation(msgs, cfg)
        self.assertEqual(len(res.episodes), 2)
        self.assertTrue(res.episodes[0].is_left_censored)
        self.assertEqual(res.episodes[0].turn_count, 0)
        self.assertFalse(res.episodes[1].is_left_censored)
        self.assertEqual(res.episodes[1].opening_activity_sender, "Bob")
        self._assert_invariants(msgs, res)

    def test_06_multiple_excluded_activity_boundaries(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.TEXT, msg_id="m1"),
            self._msg("B", datetime(2026, 1, 1, 13, 0), msg_type=MessageType.MEDIA, msg_id="m2"),
            self._msg("C", datetime(2026, 1, 1, 18, 0), msg_type=MessageType.DELETED, msg_id="m3"),
            self._msg("D", datetime(2026, 1, 1, 18, 5), msg_type=MessageType.TEXT, msg_id="m4"),
        ]
        cfg = SegmentationConfig(
            episode_gap_minutes=240.0,
            include_media_in_turns=False,
            include_deleted_in_turns=False,
        )
        res = segment_conversation(msgs, cfg)
        self.assertEqual(len(res.episodes), 3)
        self.assertEqual(res.episodes[0].opening_activity_sender, "A")
        self.assertEqual(res.episodes[1].opening_activity_sender, "B")
        self.assertEqual(res.episodes[1].turn_count, 0)
        self.assertEqual(res.episodes[2].opening_activity_sender, "C")
        self.assertEqual(res.episodes[2].opening_turn_sender, "D")
        self.assertEqual(res.gap_observed_episode_openings_by_sender, (("B", 1), ("C", 1)))
        self._assert_invariants(msgs, res)

    def test_07_different_activity_and_turn_openers(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.TEXT, msg_id="m1"),
            self._msg("B", datetime(2026, 1, 1, 14, 0), msg_type=MessageType.MEDIA, msg_id="m2"),
            self._msg("C", datetime(2026, 1, 1, 14, 2), msg_type=MessageType.TEXT, msg_id="m3"),
        ]
        cfg = SegmentationConfig(episode_gap_minutes=240.0, include_media_in_turns=False)
        res = segment_conversation(msgs, cfg)
        ep2 = res.episodes[1]
        self.assertEqual(ep2.opening_activity_sender, "B")
        self.assertEqual(ep2.opening_activity_index, 1)
        self.assertEqual(ep2.opening_turn_sender, "C")
        self.assertEqual(ep2.opening_turn_index, 2)
        self.assertEqual(res.activity_openings_by_sender, (("A", 1), ("B", 1)))
        self.assertEqual(res.turn_openings_by_sender, (("A", 1), ("C", 1)))
        self.assertEqual(res.gap_observed_episode_openings_by_sender, (("B", 1),))
        self._assert_invariants(msgs, res)

    def test_08_activity_only_zero_turn_episode(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.MEDIA, msg_id="m1"),
            self._msg("B", datetime(2026, 1, 1, 8, 5), msg_type=MessageType.DELETED, msg_id="m2"),
        ]
        cfg = SegmentationConfig(include_media_in_turns=False, include_deleted_in_turns=False)
        res = segment_conversation(msgs, cfg)
        self.assertEqual(len(res.episodes), 1)
        ep = res.episodes[0]
        self.assertEqual(ep.turn_ids, ())
        self.assertEqual(ep.turn_count, 0)
        self.assertIsNone(ep.opening_turn_sender)
        self.assertIsNone(ep.opening_turn_index)
        self.assertEqual(ep.activity_message_count, 2)
        self.assertEqual(ep.turn_eligible_message_count, 0)
        self.assertEqual(ep.activity_message_indices, (0, 1))
        self._assert_invariants(msgs, res)

    def test_09_independent_activity_and_turn_counters(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.TEXT),
            self._msg("A", datetime(2026, 1, 1, 8, 1), msg_type=MessageType.MEDIA),
            self._msg("__system__", datetime(2026, 1, 1, 8, 2), msg_type=MessageType.SYSTEM),
            self._msg("   ", datetime(2026, 1, 1, 8, 3), msg_type=MessageType.TEXT),
            self._msg("B", datetime(2026, 1, 1, 8, 4), msg_type=MessageType.DELETED),
        ]
        cfg = SegmentationConfig(include_media_in_turns=False, include_deleted_in_turns=True)
        res = segment_conversation(msgs, cfg)
        self.assertEqual(res.activity_message_count, 3)
        self.assertEqual(res.turn_eligible_message_count, 2)
        self.assertEqual(res.excluded_activity_message_count, 1)
        self.assertEqual(res.system_message_count, 1)
        self.assertEqual(res.invalid_sender_message_count, 1)
        self._assert_invariants(msgs, res)

    def test_10_excluded_media_and_deleted_reset_activity_clock(self):
        for excluded_type, kw in (
            (MessageType.MEDIA, {"include_media_in_turns": False}),
            (MessageType.DELETED, {"include_deleted_in_turns": False}),
        ):
            msgs = [
                self._msg("A", datetime(2026, 1, 1, 8, 0), msg_type=MessageType.TEXT),
                self._msg("A", datetime(2026, 1, 1, 11, 0), msg_type=excluded_type),
                self._msg("B", datetime(2026, 1, 1, 12, 0), msg_type=MessageType.TEXT),
            ]
            cfg = SegmentationConfig(episode_gap_minutes=240.0, **kw)
            res = segment_conversation(msgs, cfg)
            self.assertEqual(len(res.episodes), 1)
            self.assertEqual(len(res.turns), 2)
            self.assertEqual(len(res.transitions), 1)
            self._assert_invariants(msgs, res)

    def test_11_same_sender_bursts_and_alternating_senders(self):
        # Burst from A
        t0 = datetime(2026, 1, 1, 10, 0)
        burst = [self._msg("A", t0 + timedelta(minutes=i), content=f"hi {i}") for i in range(4)]
        res_b = segment_conversation(burst)
        self.assertEqual(len(res_b.turns), 1)
        self.assertEqual(res_b.turns[0].message_count, 4)
        self.assertEqual(len(res_b.episodes), 1)
        self.assertEqual(len(res_b.transitions), 0)
        self._assert_invariants(burst, res_b)

        # Alternating A/B within 10 minutes (BUG-004 regression)
        alt = [
            self._msg("A" if i % 2 == 0 else "B", t0 + timedelta(seconds=30 * i))
            for i in range(10)
        ]
        res_a = segment_conversation(alt)
        self.assertEqual(len(res_a.turns), 10)
        self.assertEqual(len(res_a.episodes), 1)
        self.assertEqual(len(res_a.transitions), 9)
        self.assertEqual(res_a.gap_observed_episode_openings_by_sender, ())
        self._assert_invariants(alt, res_a)

    def test_12_threshold_boundaries_and_same_sender_after_gap(self):
        t0 = datetime(2026, 1, 1, 8, 0, 0)
        msgs = [
            self._msg("A", t0),
            self._msg("B", t0 + timedelta(minutes=240) - timedelta(seconds=1)),  # < threshold
            self._msg("A", t0 + timedelta(minutes=480) - timedelta(seconds=1)),  # == threshold
            self._msg("A", t0 + timedelta(minutes=721)),  # > threshold, same sender
        ]
        res = segment_conversation(msgs, SegmentationConfig(episode_gap_minutes=240.0))
        self.assertEqual(len(res.episodes), 3)
        self.assertEqual(res.episodes[0].turn_count, 2)
        self.assertEqual(res.episodes[1].turn_count, 1)
        self.assertEqual(res.episodes[2].turn_count, 1)
        self.assertEqual(res.gap_observed_episode_openings_by_sender, (("A", 2),))
        self._assert_invariants(msgs, res)

    def test_13_system_turn_breaks_different_and_same_sender(self):
        t0 = datetime(2026, 1, 1, 9, 0)
        cfg = SegmentationConfig(system_breaks_turn=True)

        # A -> SYSTEM -> B
        msgs_diff = [
            self._msg("A", t0),
            self._msg("__system__", t0 + timedelta(minutes=1), msg_type=MessageType.SYSTEM),
            self._msg("B", t0 + timedelta(minutes=2)),
        ]
        res_d = segment_conversation(msgs_diff, cfg)
        self.assertEqual(len(res_d.episodes), 1)
        self.assertEqual(len(res_d.turns), 2)
        self.assertEqual(len(res_d.transitions), 1)
        self.assertEqual(res_d.transitions[0].from_sender, "A")
        self.assertEqual(res_d.transitions[0].to_sender, "B")
        self.assertEqual(res_d.transitions[0].gap_seconds, 120.0)
        self._assert_invariants(msgs_diff, res_d)

        # A1 -> SYSTEM -> A2
        msgs_same = [
            self._msg("A", t0),
            self._msg("__system__", t0 + timedelta(minutes=1), msg_type=MessageType.SYSTEM),
            self._msg("A", t0 + timedelta(minutes=2)),
        ]
        res_s = segment_conversation(msgs_same, cfg)
        self.assertEqual(len(res_s.episodes), 1)
        self.assertEqual(len(res_s.turns), 2)
        self.assertEqual(len(res_s.transitions), 0)
        self._assert_invariants(msgs_same, res_s)

    def test_14_system_default_does_not_break_turn(self):
        t0 = datetime(2026, 1, 1, 9, 0)
        msgs = [
            self._msg("A", t0, msg_id="m1"),
            self._msg("__system__", t0 + timedelta(minutes=1), msg_type=MessageType.SYSTEM, msg_id="sys1"),
            self._msg("A", t0 + timedelta(minutes=2), msg_id="m2"),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.turns), 1)
        self.assertEqual(res.turns[0].message_indices, (0, 2))
        self.assertEqual(res.system_message_indices, (1,))
        self.assertEqual(res.system_message_ids, ("sys1",))
        self._assert_invariants(msgs, res)

    def test_15_identical_timestamps(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        msgs = [self._msg("A", t0, msg_id="m1"), self._msg("B", t0, msg_id="m2")]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.episodes), 1)
        self.assertEqual(len(res.turns), 2)
        self.assertEqual(res.transitions[0].gap_seconds, 0.0)
        self._assert_invariants(msgs, res)

    def test_16_out_of_order_reliable_clock_non_regression(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 12, 0), msg_id="m1"),
            self._msg("B", datetime(2026, 1, 1, 11, 0), msg_id="m2"),
            self._msg("C", datetime(2026, 1, 1, 15, 59), msg_id="m3"),
        ]
        res = segment_conversation(msgs, SegmentationConfig(episode_gap_minutes=240.0))
        self.assertEqual(len(res.episodes), 1)
        self.assertEqual(res.episodes[0].latest_reliable_activity_timestamp, datetime(2026, 1, 1, 15, 59))
        self.assertTrue(any(a.reason == "timestamp_out_of_order" and a.index == 1 for a in res.anomalies))
        self._assert_invariants(msgs, res)

    def test_17_invalid_senders(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        msgs = [
            self._msg("", t0, msg_id="bad1"),
            self._msg("   ", t0 + timedelta(minutes=1), msg_id="bad2"),
            self._msg("Alice", t0 + timedelta(minutes=2), msg_id="ok1"),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(res.invalid_sender_message_count, 2)
        self.assertEqual(len(res.episodes), 1)
        self.assertEqual(res.episodes[0].opening_activity_sender, "Alice")
        self.assertEqual([a.reason for a in res.anomalies], ["invalid_sender", "invalid_sender"])
        self._assert_invariants(msgs, res)

    def test_18_missing_duplicate_ids_and_legacy_message(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        # Legacy 4-arg and 7-arg Message objects (default message_id="" and line_number=0)
        m0 = Message(t0, "Alice", "legacy 1", "raw1")
        m1 = Message(t0 + timedelta(minutes=1), "Alice", "legacy 2", "raw2", False, 2, 8)
        m2 = self._msg("Bob", t0 + timedelta(minutes=2), msg_id="dup")
        m3 = self._msg("Bob", t0 + timedelta(minutes=3), msg_id="dup")
        msgs = [m0, m1, m2, m3]
        snapshot = copy.deepcopy(msgs)
        res = segment_conversation(msgs)
        self.assertEqual(res.turns[0].message_indices, (0, 1))
        self.assertEqual(res.turns[0].message_ids, ("", ""))
        self.assertEqual(res.turns[0].line_start, 0)
        self.assertEqual(res.turns[0].line_end, 0)
        self.assertEqual(res.turns[1].message_indices, (2, 3))
        self.assertEqual(res.turns[1].message_ids, ("dup", "dup"))
        self.assertEqual(msgs, snapshot)
        self._assert_invariants(msgs, res)

    def test_19_threshold_validation(self):
        for bad in (
            0,
            -1,
            -0.5,
            math.nan,
            math.inf,
            -math.inf,
            10**1000,
            1e308,
            True,
            False,
            "240",
            None,
        ):
            with self.assertRaises(ValueError, msg=f"Should reject {bad!r}"):
                SegmentationConfig(episode_gap_minutes=bad)  # type: ignore[arg-type]

        # Ordinary valid integer and float configurations remain accepted
        self.assertEqual(SegmentationConfig(episode_gap_minutes=1).episode_gap_minutes, 1)
        self.assertEqual(SegmentationConfig(episode_gap_minutes=240).episode_gap_minutes, 240)
        self.assertEqual(SegmentationConfig(episode_gap_minutes=0.5).episode_gap_minutes, 0.5)

    def test_20_aware_naive_and_mixed_awareness_reanchoring(self):
        tz_p2 = timezone(timedelta(hours=2))
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 12, 0, tzinfo=tz_p2)),        # 10:00Z
            self._msg("B", datetime(2026, 1, 1, 10, 30, tzinfo=timezone.utc)),  # 10:30Z (+30m)
            self._msg("A", datetime(2026, 1, 1, 11, 0)),                        # naive -> re-anchor
            self._msg("B", datetime(2026, 1, 1, 16, 0)),                        # naive +300m -> new ep
        ]
        res = segment_conversation(msgs, SegmentationConfig(episode_gap_minutes=240.0))
        self.assertEqual(len(res.episodes), 2)
        self.assertEqual(res.transitions[0].gap_seconds, 1800.0)
        self.assertIsNone(res.transitions[1].gap_seconds)
        self.assertTrue(any(a.reason == "mixed_timezone_awareness" and a.index == 2 for a in res.anomalies))
        self._assert_invariants(msgs, res)

    def test_21_timezone_metadata_mismatch(self):
        # Aware datetime with timezone_aware=False, followed by naive with timezone_aware=True
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc), tz_aware=False),
            self._msg("B", datetime(2026, 1, 1, 11, 0), tz_aware=True),
        ]
        snapshot = copy.deepcopy(msgs)
        res = segment_conversation(msgs)
        reasons = [a.reason for a in res.anomalies]
        self.assertEqual(reasons.count("timezone_metadata_mismatch"), 2)
        self.assertIn("mixed_timezone_awareness", reasons)
        self.assertEqual(msgs, snapshot)
        self._assert_invariants(msgs, res)

    def test_22_deep_immutability_and_input_immutability(self):
        msgs = [
            self._msg("Alice", datetime(2026, 1, 1, 8, 0), msg_id="m1"),
            self._msg("Bob", datetime(2026, 1, 1, 8, 5), msg_id="m2"),
        ]
        snapshot = copy.deepcopy(msgs)
        res = segment_conversation(msgs)
        self.assertEqual(msgs, snapshot)

        with self.assertRaises(FrozenInstanceError):
            res.total_input_messages = 999  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            res.episodes[0].turn_count = 999  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            res.turns[0].sender = "Evil"  # type: ignore[misc]
        with self.assertRaises(TypeError):
            res.activity_openings_by_sender[0] = ("X", 1)  # type: ignore[index]
        self.assertIsInstance(res.activity_openings_by_sender, tuple)
        self.assertIsInstance(res.gap_observed_episode_openings_by_sender, tuple)
        self.assertIsInstance(res.transitions_sent_by_sender, tuple)
        self.assertIsInstance(res.transitions_received_by_sender, tuple)

    def test_23_transition_attribution_reconciliation(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        msgs = [
            self._msg("A", t0),
            self._msg("B", t0 + timedelta(minutes=1)),
            self._msg("C", t0 + timedelta(minutes=2)),
            self._msg("A", t0 + timedelta(minutes=3)),
            self._msg("B", t0 + timedelta(hours=6)),  # new episode -> no transition across boundary
            self._msg("A", t0 + timedelta(hours=6, minutes=1)),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.transitions), 4)
        self.assertEqual(res.transitions_sent_by_sender, (("A", 1), ("B", 2), ("C", 1)))
        self.assertEqual(res.transitions_received_by_sender, (("A", 2), ("B", 1), ("C", 1)))
        self._assert_invariants(msgs, res)

    def test_24_threshold_sensitivity_matrix(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("A", t0),
            self._msg("B", t0 + timedelta(minutes=150)),  # 2.5h
            self._msg("A", t0 + timedelta(minutes=450)),  # +5h
            self._msg("B", t0 + timedelta(minutes=1000)), # +9.17h
        ]
        counts = [
            len(segment_conversation(msgs, SegmentationConfig(episode_gap_minutes=th)).episodes)
            for th in (120, 240, 360, 720)
        ]
        # Monotonically non-increasing as threshold increases: [4, 3, 2, 1]
        self.assertEqual(counts, [4, 3, 2, 1])

    def test_25_end_to_end_mixed_parser_all_messages(self):
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            chat_file = tmp_dir / "mixed_wa.txt"
            chat_file.write_text(
                "[01/02/2026, 08:00:00] Messages and calls are end-to-end encrypted.\n"
                "[01/02/2026, 08:01:00] Alice: Halo\n"
                "[01/02/2026, 08:02:00] Alice: <Media omitted>\n"
                "[01/02/2026, 08:05:00] Bob: This message was deleted\n"
                "[01/02/2026, 15:00:00] Bob: Sore!\n",
                encoding="utf-8",
            )
            parser = ChatParser()
            parser.parse_file(chat_file)
            res = segment_conversation(parser.all_messages)
            self.assertEqual(res.system_message_count, 1)
            self.assertEqual(len(res.episodes), 2)
            self.assertEqual(res.episodes[0].opening_activity_sender, "Alice")
            self.assertEqual(res.episodes[1].opening_activity_sender, "Bob")
            self._assert_invariants(parser.all_messages, res)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_26_ordered_tracking_many_unique_senders(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        senders = [f"User_{i:03d}" for i in range(500)]
        msgs = [
            self._msg(s, t0 + timedelta(seconds=i), msg_id=f"m{i}")
            for i, s in enumerate(senders)
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.episodes), 1)
        self.assertEqual(res.episodes[0].activity_participants, tuple(senders))
        self.assertEqual(res.episodes[0].turn_participants, tuple(senders))
        self._assert_invariants(msgs, res)

    def test_27_complete_episode_activity_provenance(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("A", t0, msg_type=MessageType.MEDIA, msg_id="m0"),
            self._msg("B", t0 + timedelta(minutes=10), msg_type=MessageType.DELETED, msg_id="m1"),
            self._msg("A", t0 + timedelta(minutes=20), msg_type=MessageType.MEDIA, msg_id="m2"),
            self._msg("C", t0 + timedelta(hours=6), msg_type=MessageType.TEXT, msg_id="m3"),
        ]
        cfg = SegmentationConfig(include_media_in_turns=False, include_deleted_in_turns=False)
        res = segment_conversation(msgs, cfg)
        self.assertEqual(res.episodes[0].activity_message_indices, (0, 1, 2))
        self.assertEqual(res.episodes[0].activity_message_ids, ("m0", "m1", "m2"))
        self.assertEqual(res.episodes[1].activity_message_indices, (3,))
        self.assertEqual(res.episodes[1].activity_message_ids, ("m3",))
        self._assert_invariants(msgs, res)

    def test_28_out_of_order_episode_endpoints_at_eof(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 12, 0), msg_id="m1"),
            self._msg("B", datetime(2026, 1, 1, 11, 0), msg_id="m2"),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.episodes), 1)
        ep = res.episodes[0]
        self.assertEqual(ep.first_activity_timestamp, datetime(2026, 1, 1, 12, 0))
        self.assertEqual(ep.last_activity_timestamp, datetime(2026, 1, 1, 11, 0))
        self.assertEqual(ep.latest_reliable_activity_timestamp, datetime(2026, 1, 1, 12, 0))
        self._assert_invariants(msgs, res)

    def test_29_out_of_order_turn_endpoints(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 12, 0), msg_id="m1"),
            self._msg("A", datetime(2026, 1, 1, 11, 0), msg_id="m2"),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.turns), 1)
        t = res.turns[0]
        self.assertEqual(t.first_message_timestamp, datetime(2026, 1, 1, 12, 0))
        self.assertEqual(t.last_message_timestamp, datetime(2026, 1, 1, 11, 0))
        self.assertTrue(any(a.reason == "timestamp_out_of_order" for a in res.anomalies))
        self._assert_invariants(msgs, res)

    def test_30_negative_descriptive_transition_gap(self):
        msgs = [
            self._msg("A", datetime(2026, 1, 1, 12, 0), msg_id="m1"),
            self._msg("B", datetime(2026, 1, 1, 11, 0), msg_id="m2"),
        ]
        res = segment_conversation(msgs)
        self.assertEqual(len(res.episodes), 1)
        self.assertEqual(len(res.turns), 2)
        self.assertEqual(len(res.transitions), 1)
        self.assertEqual(res.transitions[0].gap_seconds, -3600.0)
        self._assert_invariants(msgs, res)

    def test_31_unsupported_message_type_rejection(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        for bad_type in ("poll", None, 999):
            bad_msg = Message(timestamp=t0, sender="A", content="x", raw_line="raw")
            bad_msg.message_type = bad_type  # type: ignore[assignment]
            with self.assertRaises(ValueError, msg=f"Should reject {bad_type!r}"):
                segment_conversation([bad_msg])
