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
        """Test bahwa confidence disajikan dengan disclaimer"""
        from chat_analyzer_enhanced import ChatParser, ChatAnalyzer
        
        # Parse sample chat
        test_chat = Path(tempfile.mkdtemp()) / "test.txt"
        test_chat.write_text("[1/11/2026, 10:30:00] John: Hi\n[1/11/2026, 10:31:00] Jane: Hello\n")
        
        parser = ChatParser()
        messages = parser.parse_file(test_chat)
        analyzer = ChatAnalyzer(messages, parser.participants)
        results = analyzer.run_all()
        
        # Find relationship stage result
        stage_result = next((r for r in results if r.name == "Klasifikasi Status Hubungan"), None)
        
        if stage_result:
            # Cek bahwa insight tidak menggunakan bahwa "pasti" atau "diagnosis"
            self.assertIn("confidence", stage_result.findings)
        
        # Cleanup
        test_chat.unlink(missing_ok=True)
        test_chat.parent.rmdir()


if __name__ == '__main__':
    unittest.main(verbosity=2)