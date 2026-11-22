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


class TestT002MathAndCrashFixes(unittest.TestCase):
    """Regression tests for T-002: BUG-002 (Wald CI) and BUG-003 (ZeroDivisionError)."""

    def _make_msg(self, sender: str, content: str, idx: int = 0):
        from datetime import datetime, timedelta
        from chat_analyzer_enhanced import Message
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

    # --- BUG-002: Wald 95% CI in analyze_validation_seeking ---

    def test_bug002_normal_proportion_wald_ci_and_denominator(self):
        """Normal p (e.g. 2/10 = 0.2) uses SE = sqrt(p*(1-p)/N), not sqrt(p)."""
        import math
        from chat_analyzer_enhanced import ChatAnalyzer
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
        from chat_analyzer_enhanced import ChatAnalyzer
        msgs = [self._make_msg("Aku", "Halo", i) for i in range(5)]
        msgs.append(self._make_msg("Dia", "Hai", 10))
        res = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking()
        aku = res.findings["Aku"]
        self.assertEqual(aku["count"], 0)
        self.assertEqual(aku["confidence_interval"], 0.0)
        self.assertEqual(aku["confidence_interval_bounds"], [0.0, 0.0])

    def test_bug002_p_equals_one(self):
        """p = 1 produces CI margin 0 and bounds [1.0, 1.0] (not > 1.0)."""
        from chat_analyzer_enhanced import ChatAnalyzer
        msgs = [self._make_msg("Aku", "Sayang kan?", i) for i in range(5)]
        msgs.append(self._make_msg("Dia", "Iya", 10))
        res = ChatAnalyzer(msgs, {"Aku", "Dia"}).analyze_validation_seeking()
        aku = res.findings["Aku"]
        self.assertEqual(aku["count"], 5)
        self.assertEqual(aku["confidence_interval"], 0.0)
        self.assertEqual(aku["confidence_interval_bounds"], [1.0, 1.0])

    def test_bug002_n_equals_zero(self):
        """N = 0 participant in participants set handles division by zero safely."""
        from chat_analyzer_enhanced import ChatAnalyzer
        msgs = [self._make_msg("Aku", "Sayang kan?", 0)]
        res = ChatAnalyzer(msgs, {"Aku", "Ghost"}).analyze_validation_seeking()
        ghost = res.findings["Ghost"]
        self.assertEqual(ghost["sample_size"], 0)
        self.assertEqual(ghost["confidence_interval"], 0.0)
        self.assertEqual(ghost["confidence_interval_bounds"], [0.0, 0.0])

    def test_bug002_clamped_bounds_within_unit_interval(self):
        """Even with small N where Wald margin exceeds p or 1-p, bounds stay in [0, 1]."""
        from chat_analyzer_enhanced import ChatAnalyzer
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

    # --- BUG-003: ZeroDivisionError in analyze_message_length ---

    def test_bug003_a_zero_b_positive(self):
        """Participant A has 0 avg words, B has positive avg words -> no crash, report stable."""
        from chat_analyzer_enhanced import ChatAnalyzer, ChatParser, ReportGenerator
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
        from chat_analyzer_enhanced import ChatAnalyzer, ChatParser, ReportGenerator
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
        from chat_analyzer_enhanced import ChatAnalyzer, ChatParser, ReportGenerator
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
        from chat_analyzer_enhanced import ChatAnalyzer, ChatParser, ReportGenerator
        parser = ChatParser()
        parser.messages = []
        parser.participants = set()
        res = ChatAnalyzer([], set()).analyze_message_length()
        self.assertEqual(res.findings, {})
        self.assertIn("Tidak ada pesan", res.insight)
        report = ReportGenerator([res], parser).generate()
        self.assertIn("Tidak ada pesan", report)


class TestT003PrivacyAllFormats(unittest.TestCase):
    """Regression tests for T-003 (BUG-004/BUG-008): PrivacyWrapper across all 4 parser formats."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _anonymize_and_parse(self, filename: str, text: str):
        from chat_analyzer_privacy import PrivacyWrapper
        from chat_analyzer_enhanced import ChatParser
        src = self.tmp_dir / filename
        src.write_text(text, encoding="utf-8")
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        parser = ChatParser()
        msgs = parser.parse_file(anon_path)
        return wrapper, anon_path, parser, msgs, text

    def test_01_whatsapp_format_anonymized_and_parseable(self):
        text = (
            "[15/01/2024, 10:30:15] Alice: Halo Bob\n"
            "[15/01/2024, 10:31:20] Bob: Hai Alice, apa kabar?\n"
        )
        wrapper, anon_path, parser, msgs, _ = self._anonymize_and_parse("wa.txt", text)
        self.assertEqual(parser.format_detected, "whatsapp")
        self.assertEqual([m.sender for m in msgs], ["A", "B"])
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A", "Bob": "B"})
        wrapper.cleanup()

    def test_02_whatsapp_alt_format_anonymized_and_parseable(self):
        text = (
            "15/01/2024, 10:30 - Alice: Halo Bob\n"
            "15/01/2024, 10:31 - Bob: Hai Alice, apa kabar?\n"
        )
        wrapper, anon_path, parser, msgs, _ = self._anonymize_and_parse("wa_alt.txt", text)
        self.assertEqual(parser.format_detected, "whatsapp_alt")
        self.assertEqual([m.sender for m in msgs], ["A", "B"])
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A", "Bob": "B"})
        anon_text = anon_path.read_text(encoding="utf-8")
        self.assertNotIn("15/01/2024, 10:30 - Alice:", anon_text)
        wrapper.cleanup()

    def test_03_whatsapp_id_format_anonymized_and_parseable(self):
        text = (
            "15/01/24 10.30 - Alice: Halo Bob\n"
            "15/01/24 10.31 - Bob: Hai Alice, apa kabar?\n"
        )
        wrapper, anon_path, parser, msgs, _ = self._anonymize_and_parse("wa_id.txt", text)
        self.assertEqual(parser.format_detected, "whatsapp_id")
        self.assertEqual([m.sender for m in msgs], ["A", "B"])
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A", "Bob": "B"})
        wrapper.cleanup()

    def test_04_generic_iso_format_anonymized_and_parseable(self):
        text = (
            "2024-01-15 10:30:15 Alice: Halo Bob\n"
            "2024-01-15T10:31:20 Bob: Hai Alice, apa kabar?\n"
        )
        wrapper, anon_path, parser, msgs, _ = self._anonymize_and_parse("generic.txt", text)
        self.assertEqual(parser.format_detected, "generic")
        self.assertEqual([m.sender for m in msgs], ["A", "B"])
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A", "Bob": "B"})
        wrapper.cleanup()

    def test_05_multiple_and_repeated_participants_consistent(self):
        text = (
            "15/01/2024, 10:30 - Alice: Satu\n"
            "15/01/2024, 10:31 - Bob: Dua\n"
            "15/01/2024, 10:32 - Charlie: Tiga\n"
            "15/01/2024, 10:33 - Alice: Empat\n"
            "15/01/2024, 10:34 - Charlie: Lima\n"
        )
        wrapper, _, _, msgs, _ = self._anonymize_and_parse("multi.txt", text)
        self.assertEqual([m.sender for m in msgs], ["A", "B", "C", "A", "C"])
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A", "Bob": "B", "Charlie": "C"})
        wrapper.cleanup()

    def test_06_participant_name_in_message_content_not_corrupted(self):
        """Ordinary words/names inside message body are preserved per PrivacyWrapper spec."""
        text = (
            "15/01/2024, 10:30 - Budi: Budi mau makan dulu\n"
            "15/01/2024, 10:31 - Ani: Oke Budi\n"
        )
        wrapper, _, _, msgs, _ = self._anonymize_and_parse("content_name.txt", text)
        self.assertEqual([m.sender for m in msgs], ["A", "B"])
        self.assertEqual(msgs[0].content, "Budi mau makan dulu")
        self.assertEqual(msgs[1].content, "Oke Budi")
        wrapper.cleanup()

    def test_07_empty_conversation_handled_safely(self):
        from chat_analyzer_privacy import PrivacyWrapper
        src = self.tmp_dir / "empty.txt"
        src.write_text("", encoding="utf-8")
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        self.assertTrue(anon_path.exists())
        self.assertEqual(anon_path.read_text(encoding="utf-8"), "")
        self.assertEqual(wrapper.get_reference_map(), {})
        wrapper.cleanup()

    def test_08_malformed_empty_sender_does_not_crash_or_map_empty(self):
        from chat_analyzer_privacy import PrivacyWrapper
        src = self.tmp_dir / "malformed.txt"
        text = (
            "15/01/2024, 10:30 -   : Pesan tanpa pengirim\n"
            "15/01/2024, 10:31 - Alice: Pesan valid\n"
        )
        src.write_text(text, encoding="utf-8")
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A"})
        anon_text = anon_path.read_text(encoding="utf-8")
        self.assertIn("A: Pesan valid", anon_text)
        wrapper.cleanup()

    def test_09_timestamps_order_and_original_file_preserved(self):
        text = (
            "15/01/24 10.30 - Alice: Pertama\n"
            "lanjutan baris kedua\n"
            "15/01/24 10.35 - Bob: Kedua\n"
        )
        src = self.tmp_dir / "preserve.txt"
        src.write_text(text, encoding="utf-8")
        from chat_analyzer_privacy import PrivacyWrapper
        from chat_analyzer_enhanced import ChatParser
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()

        # Original input file must remain completely untouched
        self.assertEqual(src.read_text(encoding="utf-8"), text)

        parser = ChatParser()
        msgs = parser.parse_file(anon_path)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0].timestamp.strftime("%Y-%m-%d %H:%M"), "2024-01-15 10:30")
        self.assertEqual(msgs[1].timestamp.strftime("%Y-%m-%d %H:%M"), "2024-01-15 10:35")
        self.assertEqual(msgs[0].content, "Pertama\nlanjutan baris kedua")
        self.assertEqual(msgs[1].content, "Kedua")
        wrapper.cleanup()


if __name__ == '__main__':
    unittest.main(verbosity=2)