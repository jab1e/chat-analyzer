"""Tests for core domain models, AnalysisKey assignments, and disclaimers."""

import shutil
import tempfile
import unittest
from pathlib import Path

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import AnalysisKey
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
