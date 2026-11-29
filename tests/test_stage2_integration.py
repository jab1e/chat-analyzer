"""Comprehensive regression tests for T-006 Stage 2 integration (BUG-004, R1.4)."""

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from chat_analyzer.analysis import (
    ChatAnalyzer,
    RelationshipClassifier,
    SegmentationConfig,
    segment_conversation,
)
from chat_analyzer.cli import main as cli_main
from chat_analyzer.cli import privacy_cli
from chat_analyzer.models import AnalysisKey, Message, MessageType
from chat_analyzer.parsers import ChatParser
from chat_analyzer.reporting import ReportGenerator


class TestStage2Integration(unittest.TestCase):
    """36 conceptual regression test cases from approved T-006 Stage 2 R1.4 Section 9 + R2 corrections."""

    def _msg(
        self,
        sender: str,
        ts: datetime,
        *,
        content: str = "halo",
        msg_type: MessageType = MessageType.TEXT,
        msg_id: str = "",
        line_number: int = 0,
    ) -> Message:
        return Message(
            timestamp=ts,
            sender=sender,
            content=content,
            raw_line=f"[{ts.strftime('%d/%m/%Y, %H:%M:%S')}] {sender}: {content}",
            is_question=content.endswith("?"),
            word_count=len(content.split()) if msg_type == MessageType.TEXT else 0,
            char_count=len(content) if msg_type == MessageType.TEXT else 0,
            message_id=msg_id,
            message_type=msg_type,
            line_number=line_number,
            end_line_number=line_number,
        )

    def _make_asymmetric_fixture(self):
        """Ep 1 (left-censored, Alice), Ep 2 (Alice +5h), Ep 3 (Bob +5h), Ep 4 (Alice +5h) -> Alice=2, Bob=1."""
        t0 = datetime(2026, 1, 1, 8, 0)
        return [
            self._msg("Alice", t0, content="ep1", msg_id="m0", line_number=1),
            self._msg("Bob", t0 + timedelta(minutes=2), content="reply1", msg_id="m1", line_number=2),
            self._msg("Alice", t0 + timedelta(hours=5), content="ep2", msg_id="m2", line_number=3),
            self._msg("Bob", t0 + timedelta(hours=10), content="ep3", msg_id="m3", line_number=4),
            self._msg("Alice", t0 + timedelta(hours=15), content="ep4", msg_id="m4", line_number=5),
        ]

    def test_01_alternating_ab_within_10_min_bug004_core(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        msgs = [
            self._msg("Alice" if i % 2 == 0 else "Bob", t0 + timedelta(seconds=30 * i), msg_id=f"m{i}")
            for i in range(12)
        ]
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        res = analyzer.analyze_balance()
        for s in ("Alice", "Bob"):
            self.assertEqual(res.findings[s]["gap_observed_episode_opening_count"], 0)
            self.assertEqual(res.findings[s]["initiations"], 0)
            self.assertEqual(res.findings[s]["episode_count"], 1)
            self.assertEqual(res.findings[s]["left_censored_episode_count"], 1)
            self.assertEqual(res.findings[s]["total_speaker_transition_count"], 11)

    def test_02_one_sender_opening_multiple_episodes_low_sample(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("Bob", t0, msg_id="m0"),  # left-censored
            self._msg("Alice", t0 + timedelta(hours=5), msg_id="m1"),
            self._msg("Bob", t0 + timedelta(hours=5, minutes=2), msg_id="m2"),
            self._msg("Alice", t0 + timedelta(hours=10), msg_id="m3"),
            self._msg("Alice", t0 + timedelta(hours=15), msg_id="m4"),
        ]
        res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_balance()
        self.assertEqual(res.findings["Alice"]["gap_observed_episode_opening_count"], 3)
        self.assertEqual(res.findings["Alice"]["percentage"], 100.0)
        self.assertEqual(res.findings["Bob"]["gap_observed_episode_opening_count"], 0)
        self.assertEqual(res.findings["Bob"]["percentage"], 0.0)
        self.assertTrue(res.findings["Alice"]["low_sample_caveat"])

    def test_03_different_senders_five_plus_openings_no_low_sample(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [self._msg("Alice", t0, msg_id="m0")]
        for k, sender in enumerate(["Alice", "Bob", "Alice", "Bob", "Alice", "Bob"], start=1):
            msgs.append(self._msg(sender, t0 + timedelta(hours=5 * k), msg_id=f"m{k}"))
        res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_balance()
        self.assertEqual(res.findings["Alice"]["gap_observed_episode_opening_count"], 3)
        self.assertEqual(res.findings["Bob"]["gap_observed_episode_opening_count"], 3)
        self.assertEqual(res.findings["Alice"]["percentage"], 50.0)
        self.assertEqual(res.findings["Bob"]["percentage"], 50.0)
        self.assertFalse(res.findings["Alice"]["low_sample_caveat"])

    def test_04_first_episode_left_censoring(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("Alice", t0, msg_id="m0"),
            self._msg("Bob", t0 + timedelta(hours=6), msg_id="m1"),
        ]
        res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_balance()
        self.assertEqual(res.findings["Alice"]["gap_observed_episode_opening_count"], 0)
        self.assertEqual(res.findings["Alice"]["activity_opening_count"], 1)
        self.assertEqual(res.findings["Bob"]["gap_observed_episode_opening_count"], 1)
        self.assertEqual(res.findings["Bob"]["activity_opening_count"], 1)

    def test_05_episode_opened_by_excluded_media_or_deleted_via_all_messages(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        # Subcase A: MEDIA excluded from turns still opens gap-observed episode and resets clock
        m0 = self._msg("Alice", t0, msg_type=MessageType.TEXT, msg_id="m0")
        m1 = self._msg("Bob", t0 + timedelta(hours=5), msg_type=MessageType.MEDIA, msg_id="m1")
        m2 = self._msg("Alice", t0 + timedelta(hours=5, minutes=2), msg_type=MessageType.TEXT, msg_id="m2")
        cfg_media = SegmentationConfig(include_media_in_turns=False)
        analyzer_media = ChatAnalyzer(
            [m0, m2],
            {"Alice", "Bob"},
            all_messages=[m0, m1, m2],
            segmentation_config=cfg_media,
        )
        res_media = analyzer_media.analyze_balance()
        self.assertEqual(res_media.findings["Bob"]["gap_observed_episode_opening_count"], 1)
        self.assertEqual(res_media.findings["Alice"]["gap_observed_episode_opening_count"], 0)
        self.assertEqual(res_media.findings["Bob"]["episode_count"], 2)

        # Subcase B: DELETED excluded from turns still opens gap-observed episode and resets clock
        d0 = self._msg("Alice", t0, msg_type=MessageType.TEXT, msg_id="d0")
        d1 = self._msg("Bob", t0 + timedelta(hours=5), content="This message was deleted", msg_type=MessageType.DELETED, msg_id="d1")
        d2 = self._msg("Alice", t0 + timedelta(hours=5, minutes=2), msg_type=MessageType.TEXT, msg_id="d2")
        cfg_del = SegmentationConfig(include_deleted_in_turns=False)
        analyzer_del = ChatAnalyzer(
            [d0, d2],
            {"Alice", "Bob"},
            all_messages=[d0, d1, d2],
            segmentation_config=cfg_del,
        )
        res_del = analyzer_del.analyze_balance()
        self.assertEqual(res_del.findings["Bob"]["gap_observed_episode_opening_count"], 1)
        self.assertEqual(res_del.findings["Alice"]["gap_observed_episode_opening_count"], 0)
        self.assertEqual(res_del.findings["Bob"]["episode_count"], 2)

    def test_06_same_sender_multiple_consecutive_gap_observed_episodes(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("Alice", t0, msg_id="m0"),
            self._msg("Alice", t0 + timedelta(hours=5), msg_id="m1"),
            self._msg("Alice", t0 + timedelta(hours=10), msg_id="m2"),
        ]
        res = ChatAnalyzer(msgs, {"Alice", "Bob"}).analyze_balance()
        self.assertEqual(res.findings["Alice"]["gap_observed_episode_opening_count"], 2)
        self.assertEqual(res.findings["Alice"]["episode_count"], 3)

    def test_07_empty_and_single_episode_zero_division_safe(self):
        empty_analyzer = ChatAnalyzer([], set())
        bal_empty = empty_analyzer.analyze_balance()
        self.assertEqual(bal_empty.findings, {})
        stage_empty = empty_analyzer.relationship_classifier.classify()
        self.assertEqual(stage_empty.evidence["initiation_ratio"], 0.0)
        self.assertFalse(stage_empty.evidence["initiation_ratio_available"])

        t0 = datetime(2026, 1, 1, 8, 0)
        single = [self._msg("Alice", t0), self._msg("Bob", t0 + timedelta(minutes=5))]
        a_single = ChatAnalyzer(single, {"Alice", "Bob"})
        bal_s = a_single.analyze_balance()
        self.assertEqual(bal_s.findings["Alice"]["percentage"], 0.0)
        stage_s = a_single.relationship_classifier.classify()
        self.assertEqual(stage_s.evidence["initiation_ratio"], 0.0)
        self.assertFalse(stage_s.evidence["initiation_ratio_available"])

    def test_08_threshold_configuration_propagation(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("Alice", t0, msg_id="m0"),
            self._msg("Bob", t0 + timedelta(hours=2), msg_id="m1"),
        ]
        res_60 = ChatAnalyzer(
            msgs, {"Alice", "Bob"}, segmentation_config=SegmentationConfig(episode_gap_minutes=60.0)
        ).analyze_balance()
        res_720 = ChatAnalyzer(
            msgs, {"Alice", "Bob"}, segmentation_config=SegmentationConfig(episode_gap_minutes=720.0)
        ).analyze_balance()
        self.assertEqual(res_60.findings["Bob"]["episode_gap_minutes"], 60.0)
        self.assertEqual(res_60.findings["Bob"]["episode_count"], 2)
        self.assertEqual(res_720.findings["Bob"]["episode_gap_minutes"], 720.0)
        self.assertEqual(res_720.findings["Bob"]["episode_count"], 1)

    def test_09_shared_segmentation_result_object_identity(self):
        msgs = self._make_asymmetric_fixture()
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        self.assertIs(
            analyzer.segmentation_result,
            analyzer.relationship_classifier.segmentation_result,
        )

    def test_10_direct_relationship_classifier_standalone_use(self):
        msgs = self._make_asymmetric_fixture()
        c1 = RelationshipClassifier(msgs, ["Alice", "Bob"])
        self.assertEqual(c1.classify().evidence["initiation_ratio"], 2.0)

        seg = segment_conversation(msgs)
        c2 = RelationshipClassifier(msgs, ["Alice", "Bob"], segmentation_result=seg)
        self.assertIs(c2.segmentation_result, seg)
        self.assertEqual(c2.classify().evidence["initiation_ratio"], 2.0)

        # Direct standalone call with all_messages=... validates TEXT projection and records scope.
        # Per-participant PO-MIN-1 gate: Alice has 2 TEXT msgs, Bob has 0 TEXT msgs (only MEDIA).
        # Classification is therefore fail-closed with insufficient_dyadic_evidence.
        t0 = datetime(2026, 1, 1, 8, 0)
        m0 = self._msg("Alice", t0, msg_type=MessageType.TEXT, msg_id="s0")
        m1 = self._msg("Bob", t0 + timedelta(hours=5), msg_type=MessageType.MEDIA, msg_id="s1")
        m2 = self._msg("Alice", t0 + timedelta(hours=5, minutes=5), msg_type=MessageType.TEXT, msg_id="s2")
        c3 = RelationshipClassifier([m0, m2], ["Alice", "Bob"], all_messages=[m0, m1, m2])
        self.assertEqual(c3.segmentation_input_scope, "all_messages")
        ev3 = c3.classify().evidence
        self.assertEqual(ev3["segmentation_input_scope"], "all_messages")
        # Bob has 0 TEXT msgs → per-participant gate fails → undefined stage + insufficient_dyadic_evidence
        self.assertEqual(ev3["gap_observed_openings_b"], 0)
        self.assertEqual(ev3["gap_observed_openings_a"], 0)
        self.assertEqual(ev3["classification_unavailable_reason"], "insufficient_dyadic_evidence")
        # initiation_ratio still populates from total msg counts even when unavailable
        self.assertEqual(ev3["initiation_ratio"], 0.0)

        # Mismatched TEXT projection in standalone RelationshipClassifier raises ValueError
        wrong_text = self._msg("Alice", t0 + timedelta(hours=5, minutes=5), content="different", msg_type=MessageType.TEXT, msg_id="s2")
        with self.assertRaises(ValueError):
            RelationshipClassifier([m0, m2], ["Alice", "Bob"], all_messages=[m0, m1, wrong_text])

    def test_11_legacy_two_arg_constructor_compatibility(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [Message(t0, "Alice", "hi", "raw1"), Message(t0 + timedelta(hours=5), "Bob", "hey", "raw2")]
        a = ChatAnalyzer(msgs, {"Alice", "Bob"})
        c = RelationshipClassifier(msgs, ["Alice", "Bob"])
        self.assertEqual(a.analyze_balance().findings["Bob"]["initiations"], 1)
        self.assertEqual(c.classify().evidence["gap_observed_openings_b"], 1)

    def test_12_messages_argument_only_vs_all_messages_scope(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        m0 = self._msg("Alice", t0, msg_type=MessageType.TEXT, msg_id="m0")
        m1 = self._msg("Alice", t0 + timedelta(hours=3), msg_type=MessageType.MEDIA, msg_id="m1")
        m2 = self._msg("Bob", t0 + timedelta(hours=4, minutes=30), msg_type=MessageType.TEXT, msg_id="m2")
        # Without all_messages: 4.5h gap splits into 2 episodes
        a_only = ChatAnalyzer([m0, m2], {"Alice", "Bob"})
        self.assertEqual(a_only.segmentation_input_scope, "messages_argument_only")
        self.assertEqual(a_only.analyze_balance().findings["Bob"]["episode_count"], 2)
        # With all_messages: MEDIA at +3h resets clock -> 1.5h gap -> 1 episode
        a_all = ChatAnalyzer([m0, m2], {"Alice", "Bob"}, all_messages=[m0, m1, m2])
        self.assertEqual(a_all.segmentation_input_scope, "all_messages")
        self.assertEqual(a_all.analyze_balance().findings["Bob"]["episode_count"], 1)

    def test_13_consistency_between_findings_and_report_output(self):
        msgs = self._make_asymmetric_fixture()
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"
        analyzer = ChatAnalyzer(msgs, parser.participants)
        results = analyzer.run_all()
        report = ReportGenerator(results, parser).generate()
        self.assertIn("| Pembukaan Episode (jeda ≥ 240 menit) | 2 | 1 |", report)
        self.assertIn("| Rasio Pembukaan Episode (Alice/Bob) | 2.00 |", report)

    def test_14_all_messages_empty_while_messages_non_empty_raises(self):
        msgs = self._make_asymmetric_fixture()
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, all_messages=[])

    def test_15_text_projection_mismatch_raises(self):
        msgs = self._make_asymmetric_fixture()
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, all_messages=msgs[:-1])

    def test_16_same_length_different_conversation_sequence_raises(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs_a = [self._msg("Alice", t0, content="one", msg_id="m0")]
        msgs_b = [self._msg("Alice", t0, content="DIFFERENT", msg_id="m0")]
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs_a, {"Alice"}, all_messages=msgs_b)

    def test_17_duplicate_message_ids_in_matching_text_projection_accepted(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        m0 = self._msg("Alice", t0, content="ok", msg_id="dup")
        m1 = self._msg("Alice", t0 + timedelta(minutes=1), content="ok", msg_id="dup")
        m_sys = self._msg("__system__", t0 + timedelta(minutes=2), msg_type=MessageType.SYSTEM, msg_id="sys")
        analyzer = ChatAnalyzer([m0, m1], {"Alice"}, all_messages=[m0, m_sys, m1])
        self.assertEqual(analyzer.segmentation_input_scope, "all_messages")

    def test_18_injected_result_mismatched_config_raises(self):
        msgs = self._make_asymmetric_fixture()
        seg = segment_conversation(msgs, SegmentationConfig(episode_gap_minutes=60.0))
        with self.assertRaises(ValueError):
            ChatAnalyzer(
                msgs,
                {"Alice", "Bob"},
                segmentation_config=SegmentationConfig(episode_gap_minutes=240.0),
                segmentation_result=seg,
            )

    def test_19_injected_result_incorrect_total_input_messages_raises(self):
        msgs = self._make_asymmetric_fixture()
        seg = segment_conversation(msgs[:-1])
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, segmentation_result=seg)

    def test_20_injected_result_out_of_range_or_misaligned_ids_raises(self):
        msgs = self._make_asymmetric_fixture()
        seg = segment_conversation(msgs)
        bad_ep_oob = replace(seg.episodes[0], activity_message_indices=(0, 999))
        bad_seg_oob = replace(seg, episodes=(bad_ep_oob,) + seg.episodes[1:])
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, segmentation_result=bad_seg_oob)

        bad_ep_id = replace(seg.episodes[0], activity_message_ids=("WRONG", "m1"))
        bad_seg_id = replace(seg, episodes=(bad_ep_id,) + seg.episodes[1:])
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, segmentation_result=bad_seg_id)

    def test_21_cli_main_passes_all_messages(self):
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            chat_file = tmp_dir / "cli_main_test.txt"
            chat_file.write_text(
                "[01/02/2026, 08:00:00] Alice: Halo\n"
                "[01/02/2026, 11:00:00] Alice: <Media omitted>\n"
                "[01/02/2026, 12:30:00] Bob: Hai\n",
                encoding="utf-8",
            )
            captured = {}
            orig_init = ChatAnalyzer.__init__

            def spy_init(self_obj, messages, participants, **kwargs):
                captured["all_messages"] = kwargs.get("all_messages")
                return orig_init(self_obj, messages, participants, **kwargs)

            out_file = tmp_dir / "out.md"
            with patch.object(ChatAnalyzer, "__init__", spy_init), patch(
                "sys.argv", ["chat-analyzer", str(chat_file), "--md", "-o", str(out_file)]
            ):
                cli_main.main()
            self.assertIsNotNone(captured.get("all_messages"))
            self.assertEqual(len(captured["all_messages"]), 3)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_22_cli_privacy_passes_all_messages(self):
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            chat_file = tmp_dir / "cli_priv_test.txt"
            chat_file.write_text(
                "[01/02/2026, 08:00:00] Alice: Halo\n"
                "[01/02/2026, 11:00:00] Alice: <Media omitted>\n"
                "[01/02/2026, 12:30:00] Bob: Hai\n",
                encoding="utf-8",
            )
            captured = {}
            orig_init = ChatAnalyzer.__init__

            def spy_init(self_obj, messages, participants, **kwargs):
                captured["all_messages"] = kwargs.get("all_messages")
                return orig_init(self_obj, messages, participants, **kwargs)

            out_file = tmp_dir / "out_priv.md"
            with patch.object(ChatAnalyzer, "__init__", spy_init), patch(
                "sys.argv",
                ["chat-analyzer-privacy", str(chat_file), "--anonymize", "-o", str(out_file)],
            ):
                privacy_cli.main()
            self.assertIsNotNone(captured.get("all_messages"))
            self.assertEqual(len(captured["all_messages"]), 3)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_23_dynamic_report_threshold_label(self):
        msgs = self._make_asymmetric_fixture()
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"

        rep_60 = ReportGenerator(
            ChatAnalyzer(
                msgs, {"Alice", "Bob"}, segmentation_config=SegmentationConfig(episode_gap_minutes=60.0)
            ).run_all(),
            parser,
        ).generate()
        self.assertIn("jeda ≥ 60 menit", rep_60)
        self.assertNotIn("jeda ≥ 240 menit", rep_60)

    def test_24_neutral_report_wording_no_intentional_initiation(self):
        msgs = self._make_asymmetric_fixture()
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"
        report = ReportGenerator(ChatAnalyzer(msgs, {"Alice", "Bob"}).run_all(), parser).generate()
        self.assertIn("Pembukaan Episode", report)
        self.assertIn("Rasio Pembukaan Episode", report)
        self.assertIn("bukan bukti niat inisiasi", report)

    def test_25_per_sender_transition_attribution_vs_global(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("Alice", t0),
            self._msg("Bob", t0 + timedelta(minutes=1)),
            self._msg("Alice", t0 + timedelta(minutes=2)),
        ]
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        f = analyzer.analyze_balance().findings
        total_sent = f["Alice"]["transitions_sent_count"] + f["Bob"]["transitions_sent_count"]
        total_recv = f["Alice"]["transitions_received_count"] + f["Bob"]["transitions_received_count"]
        self.assertEqual(total_sent, len(analyzer.segmentation_result.transitions))
        self.assertEqual(total_recv, len(analyzer.segmentation_result.transitions))
        self.assertEqual(f["Alice"]["total_speaker_transition_count"], 2)

    def test_26_classifier_evidence_global_speaker_transition_count(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        msgs = [
            self._msg("Alice", t0),
            self._msg("Bob", t0 + timedelta(minutes=1)),
            self._msg("Alice", t0 + timedelta(minutes=2)),
        ]
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        ev = analyzer.relationship_classifier.classify().evidence
        self.assertEqual(ev["speaker_transition_count"], len(analyzer.segmentation_result.transitions))
        self.assertEqual(ev["speaker_transition_count"], 2)

    def test_27_legacy_alias_and_ratio_semantic_alignment(self):
        msgs = self._make_asymmetric_fixture()
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        bal = analyzer.analyze_balance()
        for s, d in bal.findings.items():
            self.assertEqual(d["initiations"], d["gap_observed_episode_opening_count"])
        ev = analyzer.relationship_classifier.classify().evidence
        self.assertEqual(ev["initiation_ratio"], 2.0)

    def test_28_alternating_high_transition_chat_and_report_rendering(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        msgs = [
            self._msg("Alice" if i % 2 == 0 else "Bob", t0 + timedelta(seconds=20 * i))
            for i in range(20)
        ]
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        bal = analyzer.analyze_balance()
        self.assertEqual(bal.findings["Alice"]["initiations"], 0)
        self.assertEqual(bal.findings["Bob"]["initiations"], 0)
        report = ReportGenerator(analyzer.run_all(), parser).generate()
        self.assertIn("Tidak tersedia (N=0)", report)
        self.assertIn("Pembukaan Episode (jeda ≥ 240 menit)", report)

    def test_29_zero_gap_observed_openings_report_availability(self):
        t0 = datetime(2026, 1, 1, 10, 0)
        msgs = [self._msg("Alice", t0), self._msg("Bob", t0 + timedelta(minutes=5))]
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"
        analyzer = ChatAnalyzer(msgs, {"Alice", "Bob"})
        ev = analyzer.relationship_classifier.classify().evidence
        self.assertEqual(ev["initiation_ratio"], 0.0)
        self.assertFalse(ev["initiation_ratio_available"])
        report = ReportGenerator(analyzer.run_all(), parser).generate()
        self.assertIn("| Rasio Pembukaan Episode (Alice/Bob) | Tidak tersedia (N=0) |", report)
        self.assertNotIn("| Rasio Pembukaan Episode (Alice/Bob) | 0.00 |", report)

    def test_30_one_sided_gap_observed_openings_report_presentation(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        # Alice > 0, Bob == 0
        msgs_a_only = [
            self._msg("Bob", t0),
            self._msg("Alice", t0 + timedelta(hours=5)),
        ]
        parser = ChatParser()
        parser.messages = msgs_a_only
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"
        rep_a = ReportGenerator(ChatAnalyzer(msgs_a_only, {"Alice", "Bob"}).run_all(), parser).generate()
        self.assertIn("| Rasio Pembukaan Episode (Alice/Bob) | ∞ (Bob=0) |", rep_a)

        # Alice == 0, Bob > 0
        msgs_b_only = [
            self._msg("Alice", t0),
            self._msg("Bob", t0 + timedelta(hours=5)),
        ]
        parser.messages = msgs_b_only
        rep_b = ReportGenerator(ChatAnalyzer(msgs_b_only, {"Alice", "Bob"}).run_all(), parser).generate()
        self.assertIn("| Rasio Pembukaan Episode (Alice/Bob) | 0.00 |", rep_b)

    def test_31_deterministic_ab_mapping_asymmetric_fixture(self):
        msgs = self._make_asymmetric_fixture()

        # (a) ChatAnalyzer with set contract
        analyzer = ChatAnalyzer(msgs, {"Bob", "Alice"})
        ev_a = analyzer.relationship_classifier.classify().evidence
        self.assertEqual(ev_a["participant_a"], "Alice")
        self.assertEqual(ev_a["participant_b"], "Bob")
        self.assertEqual(ev_a["gap_observed_openings_a"], 2)
        self.assertEqual(ev_a["gap_observed_openings_b"], 1)
        self.assertEqual(ev_a["initiation_ratio"], 2.0)

        # (b) RelationshipClassifier with reversed List[str] orders
        ev_ba = RelationshipClassifier(msgs, ["Bob", "Alice"]).classify().evidence
        ev_ab = RelationshipClassifier(msgs, ["Alice", "Bob"]).classify().evidence
        for ev in (ev_ba, ev_ab):
            self.assertEqual(ev["participant_a"], "Alice")
            self.assertEqual(ev["participant_b"], "Bob")
            self.assertEqual(ev["gap_observed_openings_a"], 2)
            self.assertEqual(ev["gap_observed_openings_b"], 1)
            self.assertEqual(ev["initiation_ratio"], 2.0)

    def test_32_report_label_identifies_participant_a_and_b_explicitly(self):
        msgs = self._make_asymmetric_fixture()
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"Bob", "Alice"}
        parser.format_detected = "whatsapp"
        report = ReportGenerator(ChatAnalyzer(msgs, {"Bob", "Alice"}).run_all(), parser).generate()
        self.assertIn("| Rasio Pembukaan Episode (Alice/Bob) | 2.00 |", report)

    def test_33_injected_result_fewer_ids_than_indices_raises(self):
        msgs = self._make_asymmetric_fixture()
        seg = segment_conversation(msgs)
        bad_ep = replace(seg.episodes[0], activity_message_ids=("m0",))  # 1 id vs 2 indices
        bad_seg = replace(seg, episodes=(bad_ep,) + seg.episodes[1:])
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, segmentation_result=bad_seg)

    def test_34_injected_result_more_ids_than_indices_raises(self):
        msgs = self._make_asymmetric_fixture()
        seg = segment_conversation(msgs)
        bad_ep = replace(seg.episodes[0], activity_message_ids=("m0", "m1", "extra"))  # 3 ids vs 2 indices
        bad_seg = replace(seg, episodes=(bad_ep,) + seg.episodes[1:])
        with self.assertRaises(ValueError):
            ChatAnalyzer(msgs, {"Alice", "Bob"}, segmentation_result=bad_seg)

    def test_35_participant_cardinality_safety_scenarios_a_to_e(self):
        t0 = datetime(2026, 1, 1, 8, 0)

        def _assert_non_dyad(analyzer: ChatAnalyzer, classifier: RelationshipClassifier, expected_parts: list):
            stage = classifier.classify()
            self.assertEqual(stage.stage, "undefined")
            self.assertEqual(stage.confidence, 0.0)
            self.assertIn("membutuhkan tepat dua peserta unik", stage.description.lower())
            ev = stage.evidence
            self.assertIsNone(ev["participant_a"])
            self.assertIsNone(ev["participant_b"])
            self.assertEqual(ev["participants"], expected_parts)
            self.assertEqual(ev["initiation_ratio"], 0.0)
            self.assertFalse(ev["initiation_ratio_available"])
            self.assertEqual(ev["initiation_ratio_unavailable_reason"], "requires_exactly_two_participants")
            self.assertFalse(ev["classification_available"])
            self.assertEqual(ev["classification_unavailable_reason"], "requires_exactly_two_participants")
            # Exercise full public paths without IndexError / unpacking errors
            bal = analyzer.analyze_balance()
            self.assertIsNotNone(bal)
            st_res = analyzer.analyze_relationship_stage()
            self.assertIsNotNone(st_res)
            self.assertEqual(st_res.findings["pattern_key"], "undefined")
            self.assertFalse(st_res.findings["classification_available"])
            self.assertEqual(st_res.findings["classification_unavailable_reason"], "requires_exactly_two_participants")
            self.assertIsNone(st_res.findings["heuristic_confidence"])
            self.assertIsNone(st_res.findings["confidence_interval_95"])
            self.assertIn("tidak tersedia", st_res.insight.lower())
            self.assertIn("membutuhkan tepat dua peserta unik", st_res.insight.lower())
            self.assertNotIn("50%", st_res.insight)
            self.assertNotIn("CI 95%", st_res.insight)
            self.assertNotIn("Pola komunikasi terdeteksi", st_res.insight)
            results = analyzer.run_all()
            parser = ChatParser()
            parser.messages = analyzer.messages
            parser.participants = set(expected_parts)
            parser.format_detected = "whatsapp"
            report = ReportGenerator(results, parser).generate()
            self.assertIn("| Rasio Pembukaan Episode | Tidak tersedia (membutuhkan tepat dua peserta) |", report)
            self.assertNotIn("Rasio Pembukaan Episode (A/B)", report)
            self.assertNotIn("Status hubungan terdeteksi", report)
            self.assertIn("Klasifikasi pola komunikasi: **Tidak tersedia**", report)
            self.assertIn("| Indikasi Heuristik | Tidak tersedia |", report)
            self.assertIn("| Ratio Pesan | Tidak tersedia |", report)
            self.assertIn("| Asimetri Respons | Tidak tersedia |", report)
            self.assertNotIn("| Ratio Pesan | 0.00 |", report)
            self.assertNotIn("| Asimetri Respons | 0 menit |", report)
            self.assertIn("| Pola Komunikasi | Klasifikasi | Tidak tersedia (membutuhkan tepat dua peserta unik) |", report)
            self.assertNotIn("(50%)", report)
            self.assertNotIn("indikasi heuristik 50%", report.lower())

        # Scenario A — 0 participants
        a0 = ChatAnalyzer([], set())
        c0 = RelationshipClassifier([], [])
        _assert_non_dyad(a0, c0, [])

        # Scenario B — 1 participant with messages
        msgs_1 = [
            self._msg("Alice", t0, content="solo 1", msg_id="s1"),
            self._msg("Alice", t0 + timedelta(hours=5), content="solo 2", msg_id="s2"),
        ]
        a1 = ChatAnalyzer(msgs_1, {"Alice"})
        c1 = RelationshipClassifier(msgs_1, ["Alice"])
        _assert_non_dyad(a1, c1, ["Alice"])

        # Scenario C — 3 participants with messages
        msgs_3 = [
            self._msg("Alice", t0, content="hi all", msg_id="g1"),
            self._msg("Bob", t0 + timedelta(minutes=2), content="hello", msg_id="g2"),
            self._msg("Charlie", t0 + timedelta(hours=5), content="new ep", msg_id="g3"),
        ]
        a3 = ChatAnalyzer(msgs_3, {"Charlie", "Alice", "Bob"})
        c3 = RelationshipClassifier(msgs_3, ["Charlie", "Alice", "Bob"])
        _assert_non_dyad(a3, c3, ["Alice", "Bob", "Charlie"])

        # Scenario D — Duplicate participant names in RelationshipClassifier
        c_dup1 = RelationshipClassifier(msgs_1, ["Alice", "Alice"])
        self.assertEqual(c_dup1.participants, ["Alice"])
        _assert_non_dyad(a1, c_dup1, ["Alice"])

        msgs_asym = self._make_asymmetric_fixture()
        c_dup2 = RelationshipClassifier(msgs_asym, ["Bob", "Alice", "Alice"])
        self.assertEqual(c_dup2.participants, ["Alice", "Bob"])
        ev_dup2 = c_dup2.classify().evidence
        self.assertEqual(ev_dup2["participant_a"], "Alice")
        self.assertEqual(ev_dup2["participant_b"], "Bob")
        self.assertEqual(ev_dup2["initiation_ratio"], 2.0)

        # Scenario E — Normal asymmetric dyad (Alice = 2, Bob = 1 -> 2.00)
        a_dyad = ChatAnalyzer(msgs_asym, {"Bob", "Alice"})
        ev_dyad = a_dyad.relationship_classifier.classify().evidence
        self.assertEqual(ev_dyad["participant_a"], "Alice")
        self.assertEqual(ev_dyad["participant_b"], "Bob")
        self.assertEqual(ev_dyad["initiation_ratio"], 2.0)
        self.assertTrue(ev_dyad["initiation_ratio_available"])

    def test_36_activity_only_media_deleted_sender_not_in_response_time(self):
        t0 = datetime(2026, 1, 1, 8, 0)
        m0 = self._msg("Alice", t0, content="Halo", msg_type=MessageType.TEXT, msg_id="r0")
        m1 = self._msg("Bob", t0 + timedelta(minutes=10), content="Hai", msg_type=MessageType.TEXT, msg_id="r1")
        m2 = self._msg("Alice", t0 + timedelta(minutes=25), content="Apa kabar?", msg_type=MessageType.TEXT, msg_id="r2")
        # Charlie has NO TEXT messages, only MEDIA and DELETED activity after >= 4h gaps
        m3 = self._msg("Charlie", t0 + timedelta(hours=5), content="<Media omitted>", msg_type=MessageType.MEDIA, msg_id="r3")
        m4 = self._msg("Charlie", t0 + timedelta(hours=10), content="This message was deleted", msg_type=MessageType.DELETED, msg_id="r4")

        text_msgs = [m0, m1, m2]
        all_msgs = [m0, m1, m2, m3, m4]

        baseline = ChatAnalyzer(text_msgs, {"Alice", "Bob"})
        baseline_rt = baseline.analyze_response_time().findings

        analyzer = ChatAnalyzer(
            text_msgs,
            {"Alice", "Bob"},
            all_messages=all_msgs,
        )

        # Charlie is correctly attributed in Episode-opening findings
        bal = analyzer.analyze_balance()
        self.assertIn("Charlie", bal.findings)
        self.assertEqual(bal.findings["Charlie"]["gap_observed_episode_opening_count"], 2)
        self.assertEqual(bal.findings["Charlie"]["activity_opening_count"], 2)

        # Charlie is NOT added to sender_stats or analyze_response_time().findings
        self.assertNotIn("Charlie", analyzer.sender_stats)
        rt = analyzer.analyze_response_time().findings
        self.assertNotIn("Charlie", rt)
        self.assertEqual(set(rt.keys()), {"Alice", "Bob"})
        self.assertEqual(rt, baseline_rt)
