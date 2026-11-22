"""Tests for reporting, DOCX export, research evidence mapping, and legacy fallback."""

import shutil
import tempfile
import unittest
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import AnalysisKey, AnalysisResult
from chat_analyzer.parsers import ChatParser
from chat_analyzer.reporting import DOCX_AVAILABLE, ReportGenerator, markdown_to_docx
from chat_analyzer.research import DeepResearcher, RESEARCH_STACK_AVAILABLE

SAMPLE_CHAT_PATH = Path(__file__).resolve().parent / "fixtures" / "sample_chat.txt"


class TestPythonDocxHandling(unittest.TestCase):
    """Test penanganan ketika python-docx tidak tersedia."""

    def test_docx_raises_clear_error_when_unavailable(self):
        """Test bahwa DOCX raises error yang jelas ketika tidak tersedia."""
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "test_docx.docx"
            if not DOCX_AVAILABLE:
                with self.assertRaises(ImportError) as context:
                    markdown_to_docx("# Test", out_path)
                self.assertIn("python-docx", str(context.exception))
            else:
                markdown_to_docx("# Test", out_path)
                self.assertTrue(out_path.exists())


class TestOutputNaming(unittest.TestCase):
    """Test penamaan file output unik."""

    def test_unique_names_for_multiple_inputs(self):
        """Test bahwa beberapa file memiliki nama output yang berbeda."""
        test_files = [Path("chat1.txt"), Path("chat2.txt")]
        output_dir = Path(tempfile.mkdtemp())
        base_names = [
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{f.stem}_analysis"
            for f in test_files
        ]
        self.assertEqual(len(base_names), len(set(base_names)))
        shutil.rmtree(output_dir, ignore_errors=True)


class TestReportingAndResearchDispatch(unittest.TestCase):
    """Regression tests for T-001 reporting dispatch & DeepResearcher mapping."""

    def _run_sample(self):
        parser = ChatParser()
        messages = parser.parse_file(SAMPLE_CHAT_PATH)
        analyzer = ChatAnalyzer(messages, parser.participants)
        return parser, analyzer.run_all()

    def test_b_and_g_display_names_preserved_in_results_and_report(self):
        """Test B & G: Existing human-readable display names remain unchanged and appear in reports."""
        parser, results = self._run_sample()
        by_key = {r.key: r for r in results}
        self.assertEqual(
            by_key[AnalysisKey.RELATIONSHIP_STAGE].name,
            "Pola Komunikasi Relasional (Deskriptif, Heuristik)",
        )
        self.assertEqual(
            by_key[AnalysisKey.VALIDATION_SEEKING].name,
            "Kecenderungan Pencarian Validasi Emosional",
        )
        report = ReportGenerator(results, parser).generate()
        self.assertIn("## 1. Pola Komunikasi Relasional (Deskriptif, Heuristik)", report)
        self.assertIn("## 7. Kecenderungan Pencarian Validasi Emosional", report)

    def test_c_report_dispatch_uses_key_not_display_name(self):
        """Test C: ReportGenerator dispatches by .key even if .name changes."""
        parser, results = self._run_sample()

        real_report = ReportGenerator(results, parser).generate()
        self.assertIn("| Indikasi Heuristik |", real_report)
        self.assertIn("| Validasi emosional |", real_report)

        renamed = [
            replace(r, name="Custom Stage Title")
            if r.key == AnalysisKey.RELATIONSHIP_STAGE
            else replace(r, name="Custom Validation Title")
            if r.key == AnalysisKey.VALIDATION_SEEKING
            else r
            for r in results
        ]
        custom_report = ReportGenerator(renamed, parser).generate()
        self.assertIn("## 1. Custom Stage Title", custom_report)
        self.assertIn("| Indikasi Heuristik |", custom_report)
        self.assertIn("## 7. Custom Validation Title", custom_report)
        self.assertIn("| Validasi emosional |", custom_report)

    def test_e_deep_researcher_dispatches_all_keys(self):
        """Test E: DeepResearcher.get_comprehensive_evidence maps all evidence-backed analysis keys."""
        if not RESEARCH_STACK_AVAILABLE:
            self.skipTest("research_stack not available")
        _, results = self._run_sample()
        dr = DeepResearcher()
        bundle = dr.get_comprehensive_evidence([asdict(r) for r in results])
        for r in results:
            if r.key == AnalysisKey.QUESTION_PATTERNS:
                self.assertNotIn(r.name, bundle)
            else:
                self.assertIn(r.name, bundle)
                self.assertGreater(len(bundle[r.name]), 0)

    def test_h_unknown_key_handled_safely(self):
        """Test H: Unknown key does not crash ReportGenerator or mis-map in DeepResearcher."""
        parser, _ = self._run_sample()
        unknown = AnalysisResult(
            key="unknown_future_metric",
            name="Unknown Future Metric",
            description="Test unknown key",
            findings={"foo": 1},
            insight="Some insight",
            recommendation="Some recommendation",
        )
        report = ReportGenerator([unknown], parser).generate()
        self.assertIn("## 1. Unknown Future Metric", report)
        self.assertIn("Some insight", report)
        if RESEARCH_STACK_AVAILABLE:
            dr = DeepResearcher()
            bundle = dr.get_comprehensive_evidence([asdict(unknown)])
            self.assertEqual(bundle, {})


class TestT001Corrections(unittest.TestCase):
    """Regression tests for T-001 minor corrections C-001, C-002, C-003."""

    def _run_sample(self):
        parser = ChatParser()
        messages = parser.parse_file(SAMPLE_CHAT_PATH)
        analyzer = ChatAnalyzer(messages, parser.participants)
        return parser, analyzer.run_all()

    def test_c001_message_length_maps_to_attachment_communication(self):
        if not RESEARCH_STACK_AVAILABLE:
            self.skipTest("research_stack not available")
        _, results = self._run_sample()
        msg_len = next(r for r in results if r.key == AnalysisKey.MESSAGE_LENGTH)
        dr = DeepResearcher()
        bundle = dr.get_comprehensive_evidence([asdict(msg_len)])
        self.assertIn(msg_len.name, bundle)
        domains = {ev["domain"] for ev in bundle[msg_len.name]}
        self.assertIn("attachment_communication", domains)
        self.assertNotIn("ghosting_breadcrumbing", domains)

    def test_c002_question_patterns_uses_neutral_no_evidence_fallback(self):
        if not RESEARCH_STACK_AVAILABLE:
            self.skipTest("research_stack not available")
        _, results = self._run_sample()
        q_res = next(r for r in results if r.key == AnalysisKey.QUESTION_PATTERNS)
        dr = DeepResearcher()
        bundle = dr.get_comprehensive_evidence([asdict(q_res)])
        self.assertNotIn(q_res.name, bundle)

    def test_c003_legacy_five_arg_constructor_and_empty_key_report_dispatch(self):
        parser, _ = self._run_sample()
        legacy = AnalysisResult(
            "Panjang Pesan",
            "Rata-rata jumlah kata per pesan",
            {
                "Aku": {"total_messages": 10, "total_words": 50, "avg_words": 5.0, "avg_chars": 25.0},
                "Dia": {"total_messages": 10, "total_words": 40, "avg_words": 4.0, "avg_chars": 20.0},
            },
            "Panjang pesan seimbang.",
            "Rekomendasi.",
        )
        self.assertEqual(legacy.key, "")
        report = ReportGenerator([legacy], parser).generate()
        self.assertIn("| Rata-rata kata/pesan |", report)
        self.assertIn("| Panjang Pesan | Ratio Aku/Dia |", report)

    def test_c003_valid_key_takes_priority_over_display_name(self):
        parser, _ = self._run_sample()
        res = AnalysisResult(
            key=AnalysisKey.DOUBLE_TEXT,
            name="Panjang Pesan",
            description="Test priority",
            findings={
                "Aku": {"double_text_count": 4, "sequences": []},
                "Dia": {"double_text_count": 0, "sequences": []},
            },
            insight="Double text insight",
            recommendation="Rec",
        )
        report = ReportGenerator([res], parser).generate()
        self.assertIn("| Double/Triple Text |", report)
        self.assertNotIn("| Rata-rata kata/pesan |", report)

    def test_c003_unknown_non_empty_key_does_not_fallback_to_name(self):
        parser, _ = self._run_sample()
        res = AnalysisResult(
            key="unknown_custom_key",
            name="Panjang Pesan",
            description="Test unknown non-empty key",
            findings={"Aku": {"total_messages": 1, "total_words": 1, "avg_words": 1.0, "avg_chars": 1.0}},
            insight="Custom insight",
            recommendation="Custom rec",
        )
        report = ReportGenerator([res], parser).generate()
        self.assertIn("## 1. Panjang Pesan", report)
        self.assertNotIn("| Rata-rata kata/pesan |", report)
