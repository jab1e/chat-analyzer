"""Tests for PrivacyWrapper anonymization across all supported parser formats."""

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from chat_analyzer.parsers import ChatParser
from chat_analyzer.privacy import PrivacyWrapper


class TestPrivacyAnnonimization(unittest.TestCase):
    """Test suite untuk anonimisasi privasi."""

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        self.sample_chat = self.test_dir / "sample_chat.txt"
        sample_content = (
            "[1/11/2026, 10:30:00] John Doe: Halo, apa kabar?\n"
            "[1/11/2026, 10:31:00] Jane Smith: Alhamdulillah, kamu?\n"
            "[1/11/2026, 10:32:00] John Doe: Baik juga, makasih"
        )
        self.sample_chat.write_text(sample_content, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_anonymization_replaces_names(self):
        """Test bahwa nama diganti dengan inisial."""
        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()

        self.assertTrue(result.exists())
        content = result.read_text(encoding="utf-8")
        self.assertIn("A:", content)
        self.assertIn("B:", content)
        self.assertNotIn("John Doe", content)
        self.assertNotIn("Jane Smith", content)
        wrapper.cleanup()

    def test_no_terminal_output_of_names(self):
        """Test bahwa mapping nama tidak dicetak ke terminal."""
        wrapper = PrivacyWrapper(self.sample_chat)
        captured = io.StringIO()
        with redirect_stdout(captured):
            wrapper.anonymize()

        output = captured.getvalue()
        self.assertNotIn("John Doe", output)
        self.assertNotIn("Jane Smith", output)
        wrapper.cleanup()

    def test_preserves_message_content(self):
        """Test bahwa teks pesan tidak diubah."""
        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()

        content = result.read_text(encoding="utf-8")
        self.assertIn("Halo, apa kabar?", content)
        self.assertIn("Alhamdulillah", content)
        wrapper.cleanup()

    def test_unique_filename_no_overwrite(self):
        """Test bahwa file anonim memiliki nama unik."""
        existing_anon = self.test_dir / "sample_chat_anon.txt"
        existing_anon.write_text("existing content", encoding="utf-8")

        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()

        self.assertNotEqual(result, existing_anon)
        self.assertTrue(result.name.startswith("sample_chat_anon_"))
        self.assertEqual(existing_anon.read_text(encoding="utf-8"), "existing content")
        wrapper.cleanup()

    def test_only_created_file_cleaned_up(self):
        """Test bahwa hanya file yang dibuat oleh proses yang dihapus."""
        existing_file = self.test_dir / "existing_file.txt"
        existing_file.write_text("do not delete me", encoding="utf-8")

        wrapper = PrivacyWrapper(self.sample_chat)
        result = wrapper.anonymize()

        self.assertTrue(result.exists())
        self.assertTrue(existing_file.exists())

        wrapper.cleanup()
        self.assertFalse(result.exists())
        self.assertTrue(existing_file.exists())

    def test_reference_map_available(self):
        """Test bahwa mapping nama tersedia secara programatik."""
        wrapper = PrivacyWrapper(self.sample_chat)
        wrapper.anonymize()

        ref_map = wrapper.get_reference_map()
        self.assertIsInstance(ref_map, dict)
        self.assertEqual(len(ref_map), 2)
        self.assertIn("John Doe", ref_map)
        self.assertIn("Jane Smith", ref_map)
        wrapper.cleanup()


class TestT003PrivacyAllFormats(unittest.TestCase):
    """Regression tests for T-003 (BUG-004/BUG-008): PrivacyWrapper across all 4 parser formats."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _anonymize_and_parse(self, filename: str, text: str):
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
        wrapper, _, parser, msgs, _ = self._anonymize_and_parse("wa.txt", text)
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
        wrapper, _, parser, msgs, _ = self._anonymize_and_parse("wa_id.txt", text)
        self.assertEqual(parser.format_detected, "whatsapp_id")
        self.assertEqual([m.sender for m in msgs], ["A", "B"])
        self.assertEqual(wrapper.get_reference_map(), {"Alice": "A", "Bob": "B"})
        wrapper.cleanup()

    def test_04_generic_iso_format_anonymized_and_parseable(self):
        text = (
            "2024-01-15 10:30:15 Alice: Halo Bob\n"
            "2024-01-15T10:31:20 Bob: Hai Alice, apa kabar?\n"
        )
        wrapper, _, parser, msgs, _ = self._anonymize_and_parse("generic.txt", text)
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
        self.assertEqual(
            wrapper.get_reference_map(), {"Alice": "A", "Bob": "B", "Charlie": "C"}
        )
        wrapper.cleanup()

    def test_06_participant_name_in_message_content_not_corrupted(self):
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
        src = self.tmp_dir / "empty.txt"
        src.write_text("", encoding="utf-8")
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        self.assertTrue(anon_path.exists())
        self.assertEqual(anon_path.read_text(encoding="utf-8"), "")
        self.assertEqual(wrapper.get_reference_map(), {})
        wrapper.cleanup()

    def test_08_malformed_empty_sender_does_not_crash_or_map_empty(self):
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
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()

        self.assertEqual(src.read_text(encoding="utf-8"), text)

        parser = ChatParser()
        msgs = parser.parse_file(anon_path)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0].timestamp.strftime("%Y-%m-%d %H:%M"), "2024-01-15 10:30")
        self.assertEqual(msgs[1].timestamp.strftime("%Y-%m-%d %H:%M"), "2024-01-15 10:35")
        self.assertEqual(msgs[0].content, "Pertama\nlanjutan baris kedua")
        self.assertEqual(msgs[1].content, "Kedua")
        wrapper.cleanup()
