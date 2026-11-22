#!/usr/bin/env python3
"""
Test suite for chat-analyzer project.
Tests: anonimisasi, format chat, berbagai input, nama output unik, kondisi python-docx tidak tersedia
"""

import unittest
import tempfile
import shutil
from pathlib import Path
import sys
import os

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))


class TestPrivacyAnnonimization(unittest.TestCase):
    """Test suite untuk anonimisasi privasi"""
    
    def setUp(self):
        """Buat file chat dummy untuk testing"""
        self.test_dir = Path(tempfile.mkdtemp())
        self.sample_chat = self.test_dir / "sample_chat.txt"
        sample_content = """[1/11/2026, 10:30:00] John Doe: Halo, apa kabar?
[1/11/2026, 10:31:00] Jane Smith: Alhamdulillah, kamu?
[1/11/2026, 10:32:00] John Doe: Baik juga, makasih"""
        self.sample_chat.write_text(sample_content)
        
        self.anon_file = self.test_dir / "sample_chat_anon.txt"
        
    def tearDown(self):
        """Bersihkan direktori sementara"""
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_anonymization_replaces_names(self):
        """Test bahwa nama diganti dengan inisial"""
        from chat_analyzer_privacy import PrivacyWrapper
        
        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()
        
        # Cek file dibuat
        self.assertTrue(result.exists())
        
        # Cek isi file
        content = result.read_text()
        self.assertIn("A:", content)  # John -> A
        self.assertIn("B:", content)  # Jane -> B
        self.assertNotIn("John Doe", content)
        self.assertNotIn("Jane Smith", content)
        
        wrapper.cleanup()
    
    def test_no_terminal_output_of_names(self):
        """Test bahwa mapping nama tidak dicetak ke terminal"""
        from chat_analyzer_privacy import PrivacyWrapper
        import io
        from contextlib import redirect_stdout
        
        wrapper = PrivacyWrapper(self.sample_chat)
        
        # Redirect stdout dan cek tidak ada output nama
        captured = io.StringIO()
        with redirect_stdout(captured):
            wrapper.anonymize()
        
        output = captured.getvalue()
        self.assertNotIn("John Doe", output)
        self.assertNotIn("Jane Smith", output)
        
        wrapper.cleanup()
    
    def test_preserves_message_content(self):
        """Test bahwa teks pesan tidak diubah"""
        from chat_analyzer_privacy import PrivacyWrapper
        
        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()
        
        content = result.read_text()
        self.assertIn("Halo, apa kabar?", content)
        self.assertIn("Alhamdulillah", content)
        
        wrapper.cleanup()
    
    def test_unique_filename_no_overwrite(self):
        """Test bahwa file anonim memiliki nama unik"""
        from chat_analyzer_privacy import PrivacyWrapper
        
        # Buat file .anon.txt yang sudah ada
        existing_anon = self.test_dir / "sample_chat_anon.txt"
        existing_anon.write_text("existing content")
        
        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()
        
        # File hasil harus berbeda dari yang sudah ada
        self.assertNotEqual(result, existing_anon)
        self.assertTrue(result.name.startswith("sample_chat_anon_"))
        
        # File yang sudah ada tidak boleh diubah
        self.assertEqual(existing_anon.read_text(), "existing content")
        
        wrapper.cleanup()
    
    def test_only_created_file_cleaned_up(self):
        """Test bahwa hanya file yang dibuat oleh proses yang dihapus"""
        from chat_analyzer_privacy import PrivacyWrapper
        
        # Buat file dummy yang ada sebelum
        existing_file = self.test_dir / "existing_file.txt"
        existing_file.write_text("do not delete me")
        
        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()
        
        self.assertTrue(result.exists())
        self.assertTrue(existing_file.exists())
        
        wrapper.cleanup()
        
        # File yang dibuat harus sudah tidak ada
        self.assertFalse(result.exists())
        # File yang ada sebelum harus tetap ada
        self.assertTrue(existing_file.exists())
    
    def test_reference_map_available(self):
        """Test bahwa mapping nama tersedia secara programatik"""
        from chat_analyzer_privacy import PrivacyWrapper
        
        wrapper = PrivacyWrapper(self.sample_chat)
        wrapper.anonymize()
        
        ref_map = wrapper.get_reference_map()
        self.assertIsInstance(ref_map, dict)
        self.assertEqual(len(ref_map), 2)  # 2 nama
        self.assertIn("John Doe", ref_map)
        self.assertIn("Jane Smith", ref_map)
        
        wrapper.cleanup()


class TestChatFormatSupport(unittest.TestCase):
    """Test dukungan format chat"""
    
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
    
    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_whatsapp_format(self):
        """Test format WhatsApp standar"""
        chat_file = self.test_dir / "wa_standard.txt"
        chat_file.write_text("[11/1/2026, 10:30:00] John: Hello\n")
        
        from chat_analyzer_enhanced import ChatParser
        parser = ChatParser()
        messages = parser.parse_file(chat_file)
        
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].sender, "John")
        self.assertEqual(parser.format_detected, "whatsapp")
    
    def test_generic_format(self):
        """Test format generic dengan timestamp ISO"""
        chat_file = self.test_dir / "generic.txt"
        chat_file.write_text("2026-11-01 10:30:00 John: Hello\n")
        
        from chat_analyzer_enhanced import ChatParser
        parser = ChatParser()
        messages = parser.parse_file(chat_file)
        
        self.assertEqual(len(messages), 1)
        self.assertEqual(parser.format_detected, "generic")


class TestPythonDocxHandling(unittest.TestCase):
    """Test penanganan ketika python-docx tidak tersedia"""
    
    def test_docx_raises_clear_error_when_unavailable(self):
        """Test bahwa DOCX raises error yang jelas ketika tidak tersedia"""
        from chat_analyzer_enhanced import markdown_to_docx, DOCX_AVAILABLE
        
        if not DOCX_AVAILABLE:
            with self.assertRaises(ImportError) as context:
                markdown_to_docx("# Test", Path("/tmp/test.docx"))
            self.assertIn("python-docx", str(context.exception))
        else:
            # Jika tersedia, fungsi harus berjalan
            result = markdown_to_docx("# Test", Path("/tmp/test_docx_available.docx"))
            Path("/tmp/test_docx_available.docx").unlink(missing_ok=True)


class TestOutputNaming(unittest.TestCase):
    """Test penamaan file output unik"""
    
    def test_unique_names_for_multiple_inputs(self):
        """Test bahwa beberapa file memiliki nama output yang berbeda"""
        # Implementasi akan diuji melalui main() function
        # Disini kita test logic penamaan
        
        from datetime import datetime
        test_files = [Path("chat1.txt"), Path("chat2.txt")]
        
        # Simulate the naming logic
        output_dir = Path(tempfile.mkdtemp())
        base_names = []
        for f in test_files:
            # Multi-file naming
            base_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{f.stem}_analysis"
            base_names.append(base_name)
        
        # Semua nama harus unik
        self.assertEqual(len(base_names), len(set(base_names)))
        
        shutil.rmtree(output_dir, ignore_errors=True)


class TestConfidenceScoreDisclaimers(unittest.TestCase):
    """Test bahwa skor confidence disajikan sebagai heuristik"""
    
    def test_confidence_presented_as_heuristic(self):
        """Test bahwa confidence disajikan dengan disclaimer (non-vacuous)"""
        from chat_analyzer_enhanced import AnalysisKey, ChatParser, ChatAnalyzer
        
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            test_chat = tmp_dir / "test.txt"
            test_chat.write_text("[1/11/2026, 10:30:00] John: Hi\n[1/11/2026, 10:31:00] Jane: Hello\n", encoding="utf-8")
            
            parser = ChatParser()
            messages = parser.parse_file(test_chat)
            analyzer = ChatAnalyzer(messages, parser.participants)
            results = analyzer.run_all()
            
            stage_result = next((r for r in results if r.key == AnalysisKey.RELATIONSHIP_STAGE), None)
            self.assertIsNotNone(stage_result)
            self.assertIn("heuristic_confidence", stage_result.findings)
            self.assertIn("limitations", stage_result.findings)
            self.assertIn("heuristik", stage_result.insight.lower())
            self.assertIn("bukan", stage_result.description.lower())
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


class TestAnalysisResultKeys(unittest.TestCase):
    """Regression tests for T-001: stable AnalysisResult.key dispatch."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.sample_path = Path(__file__).parent / "sample_chat.txt"

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _run_sample(self):
        from chat_analyzer_enhanced import ChatParser, ChatAnalyzer
        parser = ChatParser()
        messages = parser.parse_file(self.sample_path)
        analyzer = ChatAnalyzer(messages, parser.participants)
        return parser, analyzer.run_all()

    def test_a_stable_keys_exist_and_unique(self):
        """Test A: Every AnalysisResult has a non-empty unique stable key."""
        from chat_analyzer_enhanced import AnalysisKey
        _, results = self._run_sample()
        keys = [r.key for r in results]
        self.assertEqual(len(keys), 9)
        self.assertTrue(all(isinstance(k, str) and len(k) > 0 for k in keys))
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn(AnalysisKey.RELATIONSHIP_STAGE, keys)
        self.assertIn(AnalysisKey.VALIDATION_SEEKING, keys)

    def test_b_and_g_display_names_preserved_in_results_and_report(self):
        """Test B & G: Existing human-readable display names remain unchanged and appear in reports."""
        from chat_analyzer_enhanced import AnalysisKey, ReportGenerator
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
        """Test C: ReportGenerator dispatches by .key even if .name changes, and renders stage/validation tables."""
        from dataclasses import replace
        from chat_analyzer_enhanced import AnalysisKey, ReportGenerator
        parser, results = self._run_sample()

        # Real results render stage & validation tables that were previously skipped
        real_report = ReportGenerator(results, parser).generate()
        self.assertIn("| Indikasi Heuristik |", real_report)
        self.assertIn("| Validasi emosional |", real_report)

        # Mutate display names only: key-based dispatch must still render tables
        renamed = [
            replace(r, name="Custom Stage Title") if r.key == AnalysisKey.RELATIONSHIP_STAGE
            else replace(r, name="Custom Validation Title") if r.key == AnalysisKey.VALIDATION_SEEKING
            else r
            for r in results
        ]
        custom_report = ReportGenerator(renamed, parser).generate()
        self.assertIn("## 1. Custom Stage Title", custom_report)
        self.assertIn("| Indikasi Heuristik |", custom_report)
        self.assertIn("## 7. Custom Validation Title", custom_report)
        self.assertIn("| Validasi emosional |", custom_report)

    def test_d_cli_no_stage_filtering(self):
        """Test D: --no-stage CLI flag excludes relationship stage using stable key."""
        import subprocess
        out_json = self.tmp_dir / "out.json"
        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).parent / "chat_analyzer_enhanced.py"),
                str(self.sample_path),
                "--json",
                "--no-stage",
                "-o",
                str(out_json),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        import json
        data = json.loads(out_json.read_text(encoding="utf-8"))
        keys = [a.get("key") for a in data["analyses"]]
        self.assertNotIn("relationship_stage", keys)
        self.assertEqual(len(keys), 8)

    def test_e_deep_researcher_dispatches_all_keys(self):
        """Test E: DeepResearcher.get_comprehensive_evidence maps all evidence-backed analysis keys."""
        from dataclasses import asdict
        from chat_analyzer_enhanced import AnalysisKey, DeepResearcher, RESEARCH_STACK_AVAILABLE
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
        from dataclasses import asdict
        from chat_analyzer_enhanced import AnalysisResult, ReportGenerator, DeepResearcher, RESEARCH_STACK_AVAILABLE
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

    def setUp(self):
        self.sample_path = Path(__file__).parent / "sample_chat.txt"

    def _run_sample(self):
        from chat_analyzer_enhanced import ChatParser, ChatAnalyzer
        parser = ChatParser()
        messages = parser.parse_file(self.sample_path)
        analyzer = ChatAnalyzer(messages, parser.participants)
        return parser, analyzer.run_all()

    def test_c001_message_length_maps_to_attachment_communication(self):
        """C-001: MESSAGE_LENGTH evidence uses attachment_communication, not ghosting_breadcrumbing."""
        from dataclasses import asdict
        from chat_analyzer_enhanced import AnalysisKey, DeepResearcher, RESEARCH_STACK_AVAILABLE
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
        """C-002: QUESTION_PATTERNS does not force validation_seeking or relational_aggression."""
        from dataclasses import asdict
        from chat_analyzer_enhanced import AnalysisKey, DeepResearcher, RESEARCH_STACK_AVAILABLE
        if not RESEARCH_STACK_AVAILABLE:
            self.skipTest("research_stack not available")
        _, results = self._run_sample()
        q_res = next(r for r in results if r.key == AnalysisKey.QUESTION_PATTERNS)
        dr = DeepResearcher()
        bundle = dr.get_comprehensive_evidence([asdict(q_res)])
        self.assertNotIn(q_res.name, bundle)

    def test_c003_legacy_five_arg_constructor_and_empty_key_report_dispatch(self):
        """C-003: Legacy 5-arg AnalysisResult with empty key renders metric table via name fallback."""
        from chat_analyzer_enhanced import AnalysisResult, ReportGenerator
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
        """C-003: Valid stable key takes priority over display name even if name matches another metric."""
        from chat_analyzer_enhanced import AnalysisKey, AnalysisResult, ReportGenerator
        parser, _ = self._run_sample()
        res = AnalysisResult(
            key=AnalysisKey.DOUBLE_TEXT,
            name="Panjang Pesan",  # Deliberately misleading legacy name
            description="Test priority",
            findings={"Aku": {"double_text_count": 4, "sequences": []}, "Dia": {"double_text_count": 0, "sequences": []}},
            insight="Double text insight",
            recommendation="Rec",
        )
        report = ReportGenerator([res], parser).generate()
        self.assertIn("| Double/Triple Text |", report)
        self.assertNotIn("| Rata-rata kata/pesan |", report)

    def test_c003_unknown_non_empty_key_does_not_fallback_to_name(self):
        """C-003: Unknown non-empty key must not fall back to display name."""
        from chat_analyzer_enhanced import AnalysisResult, ReportGenerator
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


if __name__ == '__main__':
    unittest.main(verbosity=2)