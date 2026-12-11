"""Tests for T-002 mathematical and crash fixes (BUG-002 & BUG-003)."""

import math
import unittest
from datetime import datetime, timedelta

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import Message
from chat_analyzer.parsers import ChatParser
from chat_analyzer.reporting import ReportGenerator


class TestT002MathAndCrashFixes(unittest.TestCase):
    """Regression tests for T-002: BUG-002 (Wald CI) and BUG-003 (ZeroDivisionError)."""

    def _make_msg(self, sender: str, content: str, idx: int = 0) -> Message:
        ts = datetime(2026, 1, 1, 10, 0, 0) + timedelta(minutes=idx)
        return Message(
            timestamp=ts,
            sender=sender,
            content=content,
            raw_line=f"[01/01/2026, 10:00:00] {sender}: {content}",
            is_question=content.strip().endswith("?"),
            word_count=len(content.split()),
            char_count=len(content),
        )

    def test_validation_phrase_counts_do_not_claim_sampling_uncertainty(self):
        """Heuristic phrase matches are descriptive, not a population estimate."""
        msgs = [
            self._make_msg("Aku", "Sayang kan?", 0),
            self._make_msg("Aku", "Kamu sayang aku", 1),
        ] + [self._make_msg("Aku", f"Halo {i}", i + 2) for i in range(8)]
        msgs.append(self._make_msg("Dia", "Iya", 20))

        analyzer = ChatAnalyzer(msgs, {"Aku", "Dia"})
        res = analyzer.analyze_validation_seeking()
        aku = res.findings["Aku"]

        self.assertEqual(aku["sample_size"], 10)
        self.assertEqual(aku["proportion"], 0.2)
        self.assertNotIn("confidence_interval", aku)
        self.assertNotIn("confidence_interval_bounds", aku)
        self.assertIn("matching", aku["method_note"].lower())

    def test_validation_phrase_zero_matches_is_a_zero_count_not_a_ci(self):
        """No regex matches is reported descriptively without an inferential interval."""
        msgs = [self._make_msg("Aku", "Halo", i) for i in range(5)]
        msgs.append(self._make_msg("Dia", "Hai", 10))
        res = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking()
        aku = res.findings["Aku"]
        self.assertEqual(aku["count"], 0)
        self.assertEqual(aku["proportion"], 0.0)
        self.assertNotIn("confidence_interval", aku)
        self.assertNotIn("confidence_interval_bounds", aku)

    def test_all_messages_matching_reports_count_without_ci(self):
        msgs = [self._make_msg("Aku", "Sayang kan?", i) for i in range(5)]
        msgs.append(self._make_msg("Dia", "Iya", 10))
        aku = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking().findings["Aku"]
        self.assertEqual(aku["count"], aku["sample_size"])
        self.assertEqual(aku["proportion"], 1.0)
        self.assertNotIn("confidence_interval", aku)
        self.assertNotIn("confidence_interval_bounds", aku)

    def test_zero_message_participant_has_zero_count_without_ci(self):
        msgs = [self._make_msg("Aku", "Sayang kan?", 0)]
        ghost = ChatAnalyzer(msgs, {"Aku", "Ghost"}).analyze_validation_seeking().findings["Ghost"]
        self.assertEqual(ghost["sample_size"], 0)
        self.assertEqual(ghost["proportion"], 0.0)
        self.assertNotIn("confidence_interval", ghost)
        self.assertNotIn("confidence_interval_bounds", ghost)

    def test_bug003_a_zero_b_positive(self):
        """Participant A has 0 avg words, B has positive avg words -> no crash, report stable."""
        msgs = [
            self._make_msg("A", "", 0),
            self._make_msg("B", "Halo apa kabar kamu", 1),
        ]
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"A", "B"}
        res = ChatAnalyzer(msgs, parser.participants).analyze_message_length()
        self.assertIn("0", res.insight)
        report = ReportGenerator([res], parser).generate()
        self.assertIn("Tidak tersedia", report)

    def test_bug003_b_zero_a_positive(self):
        """Participant B has 0 avg words, A has positive avg words -> no crash, no misleading 0.0x."""
        msgs = [
            self._make_msg("A", "Halo apa kabar kamu", 0),
            self._make_msg("B", "", 1),
        ]
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"A", "B"}
        res = ChatAnalyzer(msgs, parser.participants).analyze_message_length()
        self.assertNotIn("0.0x", res.insight)
        report = ReportGenerator([res], parser).generate()
        self.assertIn("Tidak tersedia", report)

    def test_bug003_both_zero_words(self):
        """Both participants have 0 avg words -> no crash, unavailable ratio."""
        msgs = [
            self._make_msg("A", "", 0),
            self._make_msg("B", "   ", 1),
        ]
        parser = ChatParser()
        parser.messages = msgs
        parser.participants = {"A", "B"}
        res = ChatAnalyzer(msgs, parser.participants).analyze_message_length()
        self.assertIn("0", res.insight)
        report = ReportGenerator([res], parser).generate()
        self.assertIn("Tidak tersedia", report)

    def test_bug003_no_usable_messages(self):
        """Empty message list -> no crash, explicit unavailable insight."""
        parser = ChatParser()
        parser.messages = []
        parser.participants = set()
        res = ChatAnalyzer([], set()).analyze_message_length()
        self.assertEqual(res.findings, {})
        self.assertIn("Tidak ada pesan", res.insight)
        report = ReportGenerator([res], parser).generate()
        self.assertIn("Tidak ada pesan", report)
