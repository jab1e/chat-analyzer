"""Tests for core domain models, AnalysisKey assignments, and disclaimers."""

import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import (
    AnalysisKey,
    LineDiagnostic,
    Message,
    MessageType,
    ParseReport,
)
from chat_analyzer.parsers import ChatParser

SAMPLE_CHAT_PATH = Path(__file__).resolve().parent / "fixtures" / "sample_chat.txt"


class TestConfidenceScoreDisclaimers(unittest.TestCase):
    """Test bahwa skor confidence disajikan sebagai heuristik."""

    def test_confidence_presented_as_heuristic(self):
        """Test bahwa confidence disajikan dengan disclaimer (non-vacuous)."""
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            test_chat = tmp_dir / "test.txt"
            test_chat.write_text(
                "[1/11/2026, 10:30:00] John: Hi\n[1/11/2026, 10:31:00] Jane: Hello\n",
                encoding="utf-8",
            )

            parser = ChatParser()
            messages = parser.parse_file(test_chat)
            analyzer = ChatAnalyzer(messages, parser.participants)
            results = analyzer.run_all()

            stage_result = next(
                (r for r in results if r.key == AnalysisKey.RELATIONSHIP_STAGE), None
            )
            self.assertIsNotNone(stage_result)
            self.assertIn("heuristic_confidence", stage_result.findings)
            self.assertIn("limitations", stage_result.findings)
            self.assertIn("heuristik", stage_result.insight.lower())
            self.assertIn("bukan", stage_result.description.lower())
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


class TestModelKeys(unittest.TestCase):
    """Verify every AnalysisResult has a unique non-empty AnalysisKey."""

    def test_a_stable_keys_exist_and_unique(self):
        """Test A: Every AnalysisResult has a non-empty unique stable key."""
        parser = ChatParser()
        messages = parser.parse_file(SAMPLE_CHAT_PATH)
        results = ChatAnalyzer(messages, parser.participants).run_all()
        keys = [r.key for r in results]
        self.assertEqual(len(keys), 9)
        self.assertTrue(all(isinstance(k, str) and len(k) > 0 for k in keys))
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn(AnalysisKey.RELATIONSHIP_STAGE, keys)
        self.assertIn(AnalysisKey.VALIDATION_SEEKING, keys)


class TestNormalizedMessageModel(unittest.TestCase):
    """Verify backward-compatible Message construction and T-005 normalized models."""

    def test_legacy_positional_and_keyword_construction(self):
        ts = datetime(2026, 1, 15, 10, 30, 0)

        msg_pos = Message(ts, "Alice", "Hello?", "raw", True, 1, 6)
        self.assertEqual(msg_pos.timestamp, ts)
        self.assertEqual(msg_pos.sender, "Alice")
        self.assertEqual(msg_pos.content, "Hello?")
        self.assertEqual(msg_pos.raw_line, "raw")
        self.assertTrue(msg_pos.is_question)
        self.assertEqual(msg_pos.word_count, 1)
        self.assertEqual(msg_pos.char_count, 6)
        self.assertEqual(msg_pos.message_type, MessageType.TEXT)
        self.assertEqual(msg_pos.message_id, "")
        self.assertEqual(msg_pos.line_number, 0)
        self.assertEqual(msg_pos.end_line_number, 0)
        self.assertIsNone(msg_pos.media_type)
        self.assertEqual(msg_pos.attachment_meta, {})
        self.assertFalse(msg_pos.timezone_aware)
        self.assertEqual(msg_pos.tz_note, "naive_local_assumed")
        self.assertEqual(msg_pos.parse_warnings, [])

        msg_kw = Message(timestamp=ts, sender="Bob", content="Hi", raw_line="raw2")
        self.assertFalse(msg_kw.is_question)
        self.assertEqual(msg_kw.word_count, 0)
        self.assertEqual(msg_kw.char_count, 0)
        # Ensure mutable default fields are not shared across instances
        msg_pos.parse_warnings.append("w1")
        msg_pos.attachment_meta["k"] = "v"
        self.assertEqual(msg_kw.parse_warnings, [])
        self.assertEqual(msg_kw.attachment_meta, {})

    def test_message_type_string_values(self):
        self.assertEqual(MessageType.TEXT.value, "text")
        self.assertEqual(MessageType.MEDIA.value, "media")
        self.assertEqual(MessageType.SYSTEM.value, "system")
        self.assertEqual(MessageType.DELETED.value, "deleted")
        self.assertEqual(MessageType.TEXT, "text")

    def test_parse_report_and_diagnostic_defaults(self):
        diag = LineDiagnostic(line_number=3, reason="invalid_timestamp", detail="bad date", line_length=24)
        self.assertEqual(diag.line_number, 3)
        self.assertEqual(diag.reason, "invalid_timestamp")
        self.assertEqual(diag.line_length, 24)

        report = ParseReport(
            source_file="chat.txt",
            format_detected="whatsapp",
            date_format_requested="auto",
            date_format_resolved="dmy",
        )
        self.assertFalse(report.date_ambiguity_detected)
        self.assertEqual(report.total_lines, 0)
        self.assertEqual(report.ambiguous_dates, 0)
        self.assertEqual(report.diagnostics, [])
        self.assertEqual(report.warnings, [])
