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

    def test_bug002_normal_proportion_wald_ci_and_denominator(self):
        """Normal p (e.g. 2/10 = 0.2) uses SE = sqrt(p*(1-p)/N), not sqrt(p)."""
        msgs = [
            self._make_msg("Aku", "Sayang kan?", 0),
            self._make_msg("Aku", "Kamu sayang aku", 1),
        ] + [self._make_msg("Aku", f"Halo {i}", i + 2) for i in range(8)]
        msgs.append(self._make_msg("Dia", "Iya", 20))

        analyzer = ChatAnalyzer(msgs, {"Aku", "Dia"})
        res = analyzer.analyze_validation_seeking()
        aku = res.findings["Aku"]

        n = 10
        p = 2 / n
        expected_margin = round(1.96 * math.sqrt(p * (1 - p) / n), 3)
        self.assertEqual(aku["sample_size"], n)
        self.assertAlmostEqual(aku["proportion"], round(p, 4), places=4)
        self.assertAlmostEqual(aku["confidence_interval"], expected_margin, places=3)
        lo, hi = aku["confidence_interval_bounds"]
        self.assertGreaterEqual(lo, 0.0)
        self.assertLessEqual(hi, 1.0)
        self.assertLessEqual(lo, p)
        self.assertGreaterEqual(hi, p)

    def test_bug002_p_equals_zero(self):
        """p = 0 produces CI margin 0 and bounds [0.0, 0.0]."""
        msgs = [self._make_msg("Aku", "Halo", i) for i in range(5)]
        msgs.append(self._make_msg("Dia", "Hai", 10))
        res = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking()
        aku = res.findings["Aku"]
        self.assertEqual(aku["count"], 0)
        self.assertEqual(aku["confidence_interval"], 0.0)
        self.assertEqual(aku["confidence_interval_bounds"], [0.0, 0.0])

    def test_bug002_p_equals_one(self):
        """p = 1 produces CI margin 0 and bounds [1.0, 1.0] (not > 1.0)."""
        msgs = [self._make_msg("Aku", "Sayang kan?", i) for i in range(5)]
        msgs.append(self._make_msg("Dia", "Iya", 10))
        res = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking()
        aku = res.findings["Aku"]
        self.assertEqual(aku["count"], 5)
        self.assertEqual(aku["confidence_interval"], 0.0)
        self.assertEqual(aku["confidence_interval_bounds"], [1.0, 1.0])

    def test_bug002_n_equals_zero(self):
        """N = 0 participant in participants set handles division by zero safely."""
        msgs = [self._make_msg("Aku", "Sayang kan?", 0)]
        res = ChatAnalyzer(msgs, {"Aku", "Ghost"}).analyze_validation_seeking()
        ghost = res.findings["Ghost"]
        self.assertEqual(ghost["sample_size"], 0)
        self.assertEqual(ghost["confidence_interval"], 0.0)
        self.assertEqual(ghost["confidence_interval_bounds"], [0.0, 0.0])

    def test_bug002_clamped_bounds_within_unit_interval(self):
        """Even with small N where Wald margin exceeds p or 1-p, bounds stay in [0, 1]."""
        msgs = [
            self._make_msg("Aku", "Sayang kan?", 0),
            self._make_msg("Aku", "Halo", 1),
            self._make_msg("Aku", "Hai", 2),
            self._make_msg("Dia", "Ok", 3),
        ]
        res = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking()
        lo, hi = res.findings["Aku"]["confidence_interval_bounds"]
        self.assertGreaterEqual(lo, 0.0)
        self.assertLessEqual(hi, 1.0)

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
