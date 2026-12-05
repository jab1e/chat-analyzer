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

    def test_markdown_to_docx_headings_lists_formatting_and_footer_page_field(self):
        """Test markdown_to_docx renders headings h1-h3, lists, bold/italic, and PAGE footer."""
        if not DOCX_AVAILABLE:
            self.skipTest("python-docx not available")

        import zipfile
        from docx import Document

        md = "\n".join(
            [
                "# Heading Satu",
                "## Heading Dua",
                "### Heading Tiga",
                "- Bullet pertama",
                "1. Nomor pertama",
                "Teks **tebal** dan *miring* biasa.",
            ]
        )
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "formatted.docx"
            markdown_to_docx(md, out_path)
            self.assertTrue(out_path.exists())

            doc = Document(str(out_path))
            texts_and_styles = [(p.text, p.style.name) for p in doc.paragraphs]
            self.assertIn(("Heading Satu", "Heading 1"), texts_and_styles)
            self.assertIn(("Heading Dua", "Heading 2"), texts_and_styles)
            self.assertIn(("Heading Tiga", "Heading 3"), texts_and_styles)
            self.assertIn(("Bullet pertama", "List Bullet"), texts_and_styles)
            self.assertIn(("Nomor pertama", "List Number"), texts_and_styles)

            rich_para = next(p for p in doc.paragraphs if "biasa." in p.text)
            self.assertTrue(any(r.bold and r.text == "tebal" for r in rich_para.runs))
            self.assertTrue(any(r.italic and r.text == "miring" for r in rich_para.runs))

            with zipfile.ZipFile(out_path, "r") as zf:
                footer_xml = "".join(
                    zf.read(name).decode("utf-8", errors="ignore")
                    for name in zf.namelist()
                    if "footer" in name.lower()
                )
            self.assertIn("PAGE", footer_xml)
            self.assertIn("Halaman", footer_xml)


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


class TestT009SafeSourceHeader(unittest.TestCase):
    """Regression tests for T-009 (BUG-006 / OQ-9.3): safe **File Sumber:** header metadata."""

    def _run_parsed(self, path: Path, text: str, *, source_label=None):
        path.write_text(text, encoding="utf-8")
        parser = ChatParser()
        msgs = parser.parse_file(path, source_label=source_label)
        res = ChatAnalyzer(msgs, parser.participants, all_messages=parser.all_messages).run_all()
        return ReportGenerator(res, parser).generate(), res

    def test_all_four_formats_use_basename_only_and_never_leak_raw_line_or_timestamp(self):
        cases = [
            (
                "ios_secret_chat.txt",
                "[15/01/2024, 10:30:15] Alice: Kalimat rahasia pertama\n"
                "[15/01/2024, 10:31:20] Bob: Balasan kedua\n",
                "15/01/2024, 10:30:15",
                "Kalimat rahasia pertama",
            ),
            (
                "android_alt_chat.txt",
                "15/01/2024, 10:30 - Alice: Kalimat rahasia pertama\n"
                "15/01/2024, 10:31 - Bob: Balasan kedua\n",
                "15/01/2024, 10:30",
                "Kalimat rahasia pertama",
            ),
            (
                "indo_dot_chat.txt",
                "15/01/24 10.30 - Alice: Kalimat rahasia pertama\n"
                "15/01/24 10.31 - Bob: Balasan kedua\n",
                "15/01/24 10.30",
                "Kalimat rahasia pertama",
            ),
            (
                "generic_iso_chat.txt",
                "2024-01-15T10:30:15+07:00 Alice: Kalimat rahasia pertama\n"
                "2024-01-15T10:31:20+07:00 Bob: Balasan kedua\n",
                "2024-01-15T10:30:15",
                "Kalimat rahasia pertama",
            ),
        ]
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            for fname, text, leaked_ts, leaked_body in cases:
                fpath = td_path / fname
                report, _ = self._run_parsed(fpath, text)
                self.assertIn(f"**File Sumber:** `{fname}`", report)
                self.assertNotIn(str(td_path), report)
                self.assertNotIn(leaked_body, report)
                header_line = next(l for l in report.splitlines() if l.startswith("**File Sumber:**"))
                self.assertNotIn(leaked_ts, header_line)
                self.assertNotIn("Alice", header_line)

    def test_programmatic_parser_without_file_uses_neutral_na(self):
        parser = ChatParser()
        t0 = datetime(2025, 1, 1, 10, 0)
        from chat_analyzer.models import Message

        msgs = [
            Message(t0, "Alice", "Pesan rahasia programatik", "[01/01/2025, 10:00:00] Alice: Pesan rahasia programatik", False, 3, 26),
            Message(t0, "Bob", "Ya", "[01/01/2025, 10:00:00] Bob: Ya", False, 1, 2),
        ]
        parser.messages = msgs
        parser.participants = {"Alice", "Bob"}
        parser.format_detected = "whatsapp"
        res = ChatAnalyzer(msgs, parser.participants).run_all()
        report = ReportGenerator(res, parser).generate()
        self.assertIn("**File Sumber:** `N/A`", report)
        self.assertNotIn("Pesan rahasia programatik", report)

    def test_anonymized_source_label_overrides_header_and_message_id_stem(self):
        with tempfile.TemporaryDirectory() as td:
            secret_file = Path(td) / "WhatsApp Chat with RahasiaBudi.txt"
            report, res = self._run_parsed(
                secret_file,
                "[15/01/2024, 10:30:15] A: Halo\n[15/01/2024, 10:31:20] B: Hai\n",
                source_label="[ANONYMIZED_SOURCE]",
            )
            self.assertIn("**File Sumber:** `[ANONYMIZED_SOURCE]`", report)
            self.assertNotIn("WhatsApp Chat with RahasiaBudi", report)
            self.assertNotIn(str(td), report)
            all_ids = [ref.message_id for r in res for ref in r.evidence_refs]
            self.assertTrue(len(all_ids) > 0)
            self.assertTrue(all(mid.startswith("anonymized:L") for mid in all_ids))
            self.assertFalse(any("RahasiaBudi" in mid for mid in all_ids))

    def test_whitespace_only_source_label_and_metadata_fallback_to_na(self):
        with tempfile.TemporaryDirectory() as td:
            fpath = Path(td) / "RahasiaBudi_chat.txt"
            raw_line_marker = "Kalimat rahasia header tidak boleh bocor"
            fpath.write_text(
                f"[15/01/2024, 10:30:15] Alice: {raw_line_marker}\n"
                "[15/01/2024, 10:31:20] Bob: Balasan\n",
                encoding="utf-8",
            )
            parser = ChatParser()
            msgs = parser.parse_file(fpath, source_label="   \t  ")
            self.assertEqual(parser.source_file, "N/A")
            self.assertIsNotNone(parser.parse_report)
            self.assertEqual(parser.parse_report.source_file, "N/A")

            res = ChatAnalyzer(msgs, parser.participants, all_messages=parser.all_messages).run_all()
            all_ids = [ref.message_id for r in res for ref in r.evidence_refs]
            self.assertTrue(all(mid.startswith("anonymized:L") for mid in all_ids))

            parser.source_file = "   \n "
            parser.parse_report.source_file = "   "
            report = ReportGenerator(res, parser).generate()
            self.assertIn("**File Sumber:** `N/A`", report)
            self.assertNotIn(raw_line_marker, report)
            self.assertNotIn("RahasiaBudi_chat.txt", report)
            self.assertNotIn(str(td), report)
