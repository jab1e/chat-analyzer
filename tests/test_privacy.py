"""Tests for PrivacyWrapper anonymization across all supported parser formats."""

import io
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.evidence import EvidenceConfig
from chat_analyzer.models import MessageType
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
        """Test bahwa file anonim memiliki nama netral yang unik dan tidak menimpa file yang ada."""
        existing_anon = self.test_dir / "sample_chat_anon.txt"
        existing_anon.write_text("existing content", encoding="utf-8")

        colliding_neutral = self.test_dir / "chat_anonymized_deadbeef.txt"
        colliding_neutral.write_text("do not overwrite neutral", encoding="utf-8")

        wrapper1 = PrivacyWrapper(self.sample_chat)
        wrapper1._unique_id = "deadbeef"
        result1 = wrapper1.anonymize()

        wrapper2 = PrivacyWrapper(self.sample_chat)
        result2 = wrapper2.anonymize()

        try:
            for res in (result1, result2):
                self.assertTrue(res.name.startswith("chat_anonymized_"))
                self.assertEqual(res.suffix, ".txt")
                self.assertNotIn("sample_chat", res.name)
            self.assertNotEqual(result1, existing_anon)
            self.assertNotEqual(result1, colliding_neutral)
            self.assertNotEqual(result1, result2)
            self.assertEqual(existing_anon.read_text(encoding="utf-8"), "existing content")
            self.assertEqual(colliding_neutral.read_text(encoding="utf-8"), "do not overwrite neutral")
        finally:
            wrapper1.cleanup()
            wrapper2.cleanup()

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


class TestT009PrivacyHardeningAndFailClosed(unittest.TestCase):
    """T-009 parity, fail-closed anonymization, mapping direction, and collision tests."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _assert_parity_with_chat_parser(self, filename: str, text: str, expected_map: dict):
        src = self.tmp_dir / filename
        src.write_text(text, encoding="utf-8")

        raw_parser = ChatParser()
        raw_text_msgs = raw_parser.parse_file(src)
        raw_all_msgs = list(raw_parser.all_messages)

        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        try:
            self.assertEqual(wrapper.get_reference_map(), expected_map)
            anon_parser = ChatParser()
            anon_text_msgs = anon_parser.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")
            anon_all_msgs = list(anon_parser.all_messages)

            self.assertEqual(anon_parser.format_detected, raw_parser.format_detected)
            self.assertEqual(len(anon_all_msgs), len(raw_all_msgs))
            self.assertEqual(len(anon_text_msgs), len(raw_text_msgs))

            for raw_m, anon_m in zip(raw_all_msgs, anon_all_msgs):
                self.assertEqual(anon_m.message_type, raw_m.message_type)
                self.assertEqual(anon_m.timestamp, raw_m.timestamp)
                self.assertEqual(anon_m.content, raw_m.content)
                if raw_m.message_type == MessageType.SYSTEM:
                    self.assertEqual(anon_m.sender, "__system__")
                else:
                    self.assertEqual(anon_m.sender, expected_map[raw_m.sender])

            anon_file_text = anon_path.read_text(encoding="utf-8")
            parsed_senders = {
                m.sender for m in anon_all_msgs if m.message_type != MessageType.SYSTEM
            }
            self.assertEqual(parsed_senders, set(expected_map.values()))
            self.assertTrue(parsed_senders.isdisjoint(set(expected_map.keys())))
            for real_name in expected_map:
                self.assertNotIn(f"] {real_name}:", anon_file_text)
                self.assertNotIn(f" - {real_name}:", anon_file_text)
                self.assertNotRegex(
                    anon_file_text,
                    rf"(?m)^\[?\d{{4}}-\d{{2}}-\d{{2}}[^\r\n]*\s+{re.escape(real_name)}:",
                )
        finally:
            wrapper.cleanup()

    def test_ios_invisible_marks_nnbsp_2digit_year_ampm_parity(self):
        text = (
            "\ufeff\u200e[15/01/24, 10:30:05\u202fAM] RahasiaBudi: Messages stay\n"
            "\u200e[15/01/24, 12:45:10\u202fPM] RahasiaAni: Messages and calls are end-to-end encrypted.\n"
            "\u200f[15/01/24, 12:46:00\u202fPM] RahasiaAni: Halo lagi\n"
        )
        # Note line 2 has "RahasiaAni: Messages and calls..." -> TEXT by ChatParser rule
        self._assert_parity_with_chat_parser(
            "ios_hardened.txt",
            text,
            {"RahasiaBudi": "A", "RahasiaAni": "B"},
        )

    def test_ios_system_notices_not_mapped_as_senders(self):
        text = (
            "\u200e[15/01/24, 10:29:00\u202fAM] Messages and calls are end-to-end encrypted.\n"
            "\u200e[15/01/24, 10:30:05\u202fAM] RahasiaBudi: Halo\n"
            "\u200e[15/01/24, 10:31:00\u202fAM] ~RahasiaAni joined using this group's invite link\n"
            "\u200e[15/01/24, 10:32:00\u202fAM] RahasiaAni: Hai\n"
        )
        self._assert_parity_with_chat_parser(
            "ios_with_sys.txt",
            text,
            {"RahasiaBudi": "A", "RahasiaAni": "B"},
        )

    def test_android_alt_and_indonesian_2digit_year_dot_ampm_parity(self):
        android_text = (
            "15/01/24, 9:05\u202fAM - RahasiaBudi: Pagi\n"
            "15/01/24, 9:06\u202fPM - RahasiaAni: Malam\n"
        )
        self._assert_parity_with_chat_parser(
            "android_hardened.txt",
            android_text,
            {"RahasiaBudi": "A", "RahasiaAni": "B"},
        )

        indo_text = (
            "15/01/24 09.05 - RahasiaBudi: Pagi dot\n"
            "15/01/2024 21:06 - RahasiaAni: Malam colon 4digit\n"
        )
        self._assert_parity_with_chat_parser(
            "indo_hardened.txt",
            indo_text,
            {"RahasiaBudi": "A", "RahasiaAni": "B"},
        )

    def test_generic_iso_with_offsets_and_z_and_brackets_parity(self):
        iso_text = (
            "2025-02-01T10:00:00Z RahasiaBudi: UTC Z\n"
            "[2025-02-01T17:05:00+07:00] RahasiaAni: Offset +07\n"
        )
        self._assert_parity_with_chat_parser(
            "iso_offsets.txt",
            iso_text,
            {"RahasiaBudi": "A", "RahasiaAni": "B"},
        )

    def test_continuation_lines_and_sender_with_colon_without_space(self):
        text = (
            "[15/01/24, 10:30:00 AM] Dr:RahasiaBudi: Baris pertama\n"
            "RahasiaBudi: ini baris lanjutan bukan header\n"
            "[15/01/24, 10:31:00 AM] RahasiaAni: Oke siap\n"
        )
        self._assert_parity_with_chat_parser(
            "colon_cont.txt",
            text,
            {"Dr:RahasiaBudi": "A", "RahasiaAni": "B"},
        )

    def test_fail_closed_on_unsupported_system_only_and_zero_mapping_inputs(self):
        for fname, content in (
            ("unsupported.txt", "Ini teks biasa tanpa header\nBukan format chat: RahasiaBudi\n"),
            ("whitespace_only.txt", "   \n\t\n"),
            (
                "system_only.txt",
                "[15/01/24, 10:30:00 AM] Messages and calls are end-to-end encrypted.\n"
                "[15/01/24, 10:31:00 AM] Missed voice call\n",
            ),
            ("empty_sender_only.txt", "15/01/2024, 10:30 -   : Pesan tanpa pengirim RahasiaBudi\n"),
        ):
            src = self.tmp_dir / fname
            src.write_text(content, encoding="utf-8")
            wrapper = PrivacyWrapper(src)
            with self.assertRaises(ValueError) as ctx:
                wrapper.anonymize()
            err = str(ctx.exception)
            self.assertNotIn("RahasiaBudi", err)
            self.assertNotIn(str(self.tmp_dir), err)
            self.assertNotIn("Bukan format chat", err)
            self.assertEqual(list(self.tmp_dir.glob("chat_anonymized_*")), [])
            self.assertEqual(list(self.tmp_dir.glob("*_anon_*")), [])

    def test_mapping_direction_and_evidence_config_redacts_body_names_before_truncation(self):
        src = self.tmp_dir / "body_name.txt"
        val_body = "Kamu sayang RahasiaBudi kan? " + ("x" * 70) + " RahasiaBudi akhir"
        dt_body_1 = "Aku cerita tentang RahasiaBudi kemarin di kantor sekali"
        dt_body_2 = "Tolong RahasiaBudi balas pesan ini cepat ya nanti sore"
        src.write_text(
            f"[15/01/24, 10:30:00 AM] RahasiaBudi: {val_body}\n"
            f"[15/01/24, 10:31:00 AM] RahasiaBudi: {dt_body_1}\n"
            f"[15/01/24, 10:32:00 AM] RahasiaBudi: {dt_body_2}\n"
            f"[15/01/24, 10:40:00 AM] RahasiaAni: Iya\n",
            encoding="utf-8",
        )
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        try:
            ref_map = wrapper.get_reference_map()
            self.assertEqual(ref_map, {"RahasiaBudi": "A", "RahasiaAni": "B"})
            anon_map = wrapper.build_evidence_anonymization_map()
            self.assertEqual(anon_map, {"RahasiaBudi": "A", "RahasiaAni": "B"})

            parser = ChatParser()
            msgs = parser.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")
            ana = ChatAnalyzer(
                msgs,
                parser.participants,
                all_messages=parser.all_messages,
                evidence_config=EvidenceConfig(anonymization_map=anon_map),
            )
            val_res = ana.analyze_validation_seeking()
            dt_res = ana.analyze_after_read()

            ex = val_res.findings["A"]["examples"][0]
            self.assertIn("Kamu sayang A kan?", ex)
            self.assertNotIn("RahasiaBudi", ex)
            self.assertNotIn("Rahasia", ex)

            dt_prevs = dt_res.findings["A"]["sequences"][0]["preview"]
            self.assertIn("tentang A", dt_prevs[1])
            self.assertIn("Tolong A", dt_prevs[2])
            for prev in dt_prevs:
                self.assertNotIn("RahasiaBudi", prev)
                self.assertNotIn("Rahasia", prev)
        finally:
            wrapper.cleanup()

    def test_casefold_mapping_collision_raises_safe_generic_error(self):
        collision_cases = [
            ("collision_upper_first.txt", "Budi", "budi", ("Budi", "budi")),
            ("collision_lower_first.txt", "budi", "Budi", ("Budi", "budi")),
            ("collision_nfc_nfd.txt", "Caf\u00e9", "Cafe\u0301", ("Caf\u00e9", "Cafe\u0301", "Cafe", "Caf")),
        ]
        for fname, first_name, second_name, forbidden_fragments in collision_cases:
            src = self.tmp_dir / fname
            src.write_text(
                f"[15/01/24, 10:30:00 AM] {first_name}: Halo\n"
                f"[15/01/24, 10:31:00 AM] {second_name}: Hai\n",
                encoding="utf-8",
            )
            wrapper = PrivacyWrapper(src)
            wrapper.anonymize()
            try:
                with self.assertRaises(ValueError) as ctx:
                    wrapper.build_evidence_anonymization_map()
                err = str(ctx.exception)
                for fragment in forbidden_fragments:
                    self.assertNotIn(fragment, err)
            finally:
                wrapper.cleanup()

    def test_preserves_line_endings_and_unicode_line_separators_byte_for_byte(self):
        cases = [
            (
                "crlf.txt",
                b"[15/01/24, 10:30:00 AM] RahasiaBudi: Halo CRLF\r\n"
                b"baris lanjutan tetap CRLF\r\n"
                b"[15/01/24, 10:31:00 AM] RahasiaAni: Balas CRLF\r\n",
                b"[15/01/24, 10:30:00 AM] A: Halo CRLF\r\n"
                b"baris lanjutan tetap CRLF\r\n"
                b"[15/01/24, 10:31:00 AM] B: Balas CRLF\r\n",
            ),
            (
                "lf.txt",
                b"[15/01/24, 10:30:00 AM] RahasiaBudi: Halo LF\n"
                b"[15/01/24, 10:31:00 AM] RahasiaAni: Balas LF\n",
                b"[15/01/24, 10:30:00 AM] A: Halo LF\n"
                b"[15/01/24, 10:31:00 AM] B: Balas LF\n",
            ),
            (
                "mixed_no_eol.txt",
                b"[15/01/24, 10:30:00 AM] RahasiaBudi: Satu CRLF\r\n"
                b"[15/01/24, 10:30:30 AM] Missed voice call\r\n"
                b"lanjutan LF\n"
                b"[15/01/24, 10:31:00 AM] RahasiaAni: Tanpa EOL",
                b"[15/01/24, 10:30:00 AM] A: Satu CRLF\r\n"
                b"[15/01/24, 10:30:30 AM] Missed voice call\r\n"
                b"lanjutan LF\n"
                b"[15/01/24, 10:31:00 AM] B: Tanpa EOL",
            ),
            (
                "u2028_inside_body.txt",
                (
                    "[15/01/24, 10:30:00 AM] RahasiaBudi: Baris satu\u2028Baris dua dalam pesan\r\n"
                    "[15/01/24, 10:31:00 AM] RahasiaAni: Balasan akhir"
                ).encode("utf-8"),
                (
                    "[15/01/24, 10:30:00 AM] A: Baris satu\u2028Baris dua dalam pesan\r\n"
                    "[15/01/24, 10:31:00 AM] B: Balasan akhir"
                ).encode("utf-8"),
            ),
        ]
        for fname, raw_bytes, expected_bytes in cases:
            src = self.tmp_dir / fname
            src.write_bytes(raw_bytes)
            wrapper = PrivacyWrapper(src)
            anon_path = wrapper.anonymize()
            try:
                self.assertEqual(anon_path.read_bytes(), expected_bytes, msg=f"EOL mismatch for {fname}")
            finally:
                wrapper.cleanup()

    def test_boundary_crossing_body_names_replaced_before_truncation(self):
        # Position 'RahasiaBudi' (len 11) with a word boundary so it straddles both 50-char and 100-char limits:
        # index 44..55 -> raw[:50] contains 'Rahasi' (partial fragment)
        dt_boundary = ("a" * 43) + " RahasiaBudi selesai ya"
        self.assertEqual(dt_boundary.index("RahasiaBudi"), 44)
        self.assertIn("Rahasi", dt_boundary[:50])
        self.assertNotIn("RahasiaBudi", dt_boundary[:50])

        # index 94..105 -> raw[:100] contains 'Rahasi' (partial fragment)
        prefix = "Kamu sayang aku kan? "
        val_boundary = prefix + ("b" * (93 - len(prefix))) + " RahasiaBudi selesai ya"
        self.assertEqual(val_boundary.index("RahasiaBudi"), 94)
        self.assertIn("Rahasi", val_boundary[:100])
        self.assertNotIn("RahasiaBudi", val_boundary[:100])

        src = self.tmp_dir / "boundary_cross.txt"
        src.write_text(
            f"[15/01/24, 10:30:00 AM] RahasiaBudi: {val_boundary}\n"
            f"[15/01/24, 10:31:00 AM] RahasiaBudi: {dt_boundary}\n"
            f"[15/01/24, 10:32:00 AM] RahasiaBudi: Balasan kedua pendek\n"
            f"[15/01/24, 10:40:00 AM] RahasiaAni: Ya\n",
            encoding="utf-8",
        )
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        try:
            anon_map = wrapper.build_evidence_anonymization_map()
            parser = ChatParser()
            msgs = parser.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")

            # Source message bodies stay intact in parsed anonymized input; mapping happens in analysis preview.
            self.assertIn("RahasiaBudi", msgs[0].content)
            self.assertIn("RahasiaBudi", msgs[1].content)

            ana = ChatAnalyzer(
                msgs,
                parser.participants,
                all_messages=parser.all_messages,
                evidence_config=EvidenceConfig(anonymization_map=anon_map),
            )
            val_res = ana.analyze_validation_seeking()
            dt_res = ana.analyze_after_read()

            ex = val_res.findings["A"]["examples"][0]
            self.assertLessEqual(len(ex), 100)
            self.assertIn("A", ex)
            self.assertNotIn("RahasiaBudi", ex)
            self.assertNotIn("Rahasi", ex)
            self.assertNotIn("Raha", ex)

            dt_prevs = dt_res.findings["A"]["sequences"][0]["preview"]
            self.assertLessEqual(len(dt_prevs[1]), 50)
            self.assertIn("A", dt_prevs[1])
            for prev in dt_prevs:
                self.assertLessEqual(len(prev), 50)
                self.assertNotIn("RahasiaBudi", prev)
                self.assertNotIn("Rahasi", prev)
                self.assertNotIn("Raha", prev)

            # Bracketed [REDACTED_...] placeholder crossing truncation limit retreats cleanly (never split mid-placeholder).
            ana_redacted = ChatAnalyzer(
                msgs,
                parser.participants,
                all_messages=parser.all_messages,
                evidence_config=EvidenceConfig(
                    anonymization_map={"RahasiaBudi": "[REDACTED_SENDER_A]"}
                ),
            )
            ex_red = ana_redacted.analyze_validation_seeking().findings["A"]["examples"][0]
            self.assertLessEqual(len(ex_red), 100)
            self.assertNotIn("[REDACTED_", ex_red.replace("[REDACTED_SENDER_A]", ""))
            self.assertNotIn("Rahasi", ex_red)
            dt_prev_red = ana_redacted.analyze_after_read().findings["A"]["sequences"][0]["preview"][1]
            self.assertLessEqual(len(dt_prev_red), 50)
            self.assertNotIn("[REDACTED_", dt_prev_red.replace("[REDACTED_SENDER_A]", ""))
            self.assertNotIn("Rahasi", dt_prev_red)
        finally:
            wrapper.cleanup()

    def test_restore_report_single_pass_non_cascading(self):
        src = self.tmp_dir / "restore_src.txt"
        src.write_text("[15/01/24, 10:30:00 AM] B: Halo\n", encoding="utf-8")
        wrapper = PrivacyWrapper(src)
        wrapper.reverse_mapping = {"A": "B", "B": "C"}
        restored = wrapper.restore_report("**A** and **B**")
        self.assertEqual(restored, "**B** and **C**")
        self.assertNotEqual(restored, "**C** and **C**")

    def test_preserves_unicode_marks_nbsp_nnbsp_in_message_body_byte_for_byte(self):
        # 1. Clean ASCII headers across formats: ONLY sender name changes; NBSP, NNBSP, U+200E, U+200F, U+200B
        # at start, middle, and end of body are preserved byte-for-byte.
        raw_clean_header = (
            "[15/01/24, 10:30:00 AM] RahasiaBudi: \u200eAwal\u00a0tengah\u202fakhir\u200f\r\n"
            "[15/01/24, 10:31:00 AM] RahasiaAni: \u200bMulai\u200eLalu\u200b\u00a0dan\u202fselesai\u200b\n"
        ).encode("utf-8")
        expected_clean_header = (
            "[15/01/24, 10:30:00 AM] A: \u200eAwal\u00a0tengah\u202fakhir\u200f\r\n"
            "[15/01/24, 10:31:00 AM] B: \u200bMulai\u200eLalu\u200b\u00a0dan\u202fselesai\u200b\n"
        ).encode("utf-8")

        src_clean = self.tmp_dir / "body_unicode_clean_header.txt"
        src_clean.write_bytes(raw_clean_header)
        w_clean = PrivacyWrapper(src_clean)
        anon_clean = w_clean.anonymize()
        try:
            self.assertEqual(anon_clean.read_bytes(), expected_clean_header)
        finally:
            w_clean.cleanup()

        # 2. Headers carrying BOM/LRM/NNBSP still normalize header metadata while keeping all body marks intact.
        raw_marked_header = (
            "\ufeff\u200e[15/01/24, 10:30:05\u202fAM] RahasiaBudi: \u200fSatu\u00a0\u202fDua\u200b\r\n"
            "\u200f15/01/24, 11:00\u202fAM - RahasiaAni: \u200eTiga\u200bEmpat\u200f"
        ).encode("utf-8")
        expected_marked_header = (
            "[15/01/24, 10:30:05 AM] A: \u200fSatu\u00a0\u202fDua\u200b\r\n"
            "15/01/24, 11:00 AM - B: \u200eTiga\u200bEmpat\u200f"
        ).encode("utf-8")

        src_marked = self.tmp_dir / "body_unicode_marked_header.txt"
        src_marked.write_bytes(raw_marked_header)
        w_marked = PrivacyWrapper(src_marked)
        anon_marked = w_marked.anonymize()
        try:
            self.assertEqual(anon_marked.read_bytes(), expected_marked_header)
        finally:
            w_marked.cleanup()

    def test_mixed_format_and_invalid_timestamp_headers_fail_closed(self):
        fail_cases = [
            (
                "mixed_bracket_iso_no_sec.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "[2024-01-15 10:31] UnmappedSiti: Pesan format tidak didukung\n",
                ("RahasiaBudi", "UnmappedSiti", "Pesan valid", "Pesan format"),
            ),
            (
                "mixed_dot_date_sep.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "15.01.2024, 10:31 - UnmappedSiti: Pemisah titik tidak didukung\n",
                ("RahasiaBudi", "UnmappedSiti", "Pemisah titik"),
            ),
            (
                "mixed_month_name.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "Jan 15, 2024 10:31 AM - UnmappedSiti: Nama bulan tidak didukung\n",
                ("RahasiaBudi", "UnmappedSiti", "Nama bulan"),
            ),
            (
                "mixed_bracketed_time_only.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "[10:31 AM] UnmappedSiti: Jam saja dalam kurung\n",
                ("RahasiaBudi", "UnmappedSiti", "Jam saja"),
            ),
            (
                "mixed_invalid_calendar_date.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "[32/01/24, 10:31:00 AM] UnmappedSiti: Tanggal kalender invalid\n",
                ("RahasiaBudi", "UnmappedSiti", "Tanggal kalender"),
            ),
        ]
        for fname, content, forbidden_terms in fail_cases:
            src = self.tmp_dir / fname
            raw_bytes = content.encode("utf-8")
            src.write_bytes(raw_bytes)
            wrapper = PrivacyWrapper(src)
            with self.assertRaises(ValueError) as ctx:
                wrapper.anonymize()
            err = str(ctx.exception)
            self.assertNotIn(str(self.tmp_dir), err)
            self.assertNotIn(fname, err)
            for term in forbidden_terms:
                self.assertNotIn(term, err)
            self.assertEqual(src.read_bytes(), raw_bytes)
            self.assertEqual(list(self.tmp_dir.glob("chat_anonymized_*")), [])
            self.assertEqual(list(self.tmp_dir.glob("*_anon_*")), [])

        # Valid continuation text (even with ':') and known system notices must still succeed.
        valid_mixed = (
            "[15/01/24, 10:29:00 AM] Messages and calls are end-to-end encrypted.\n"
            "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan pembuka\n"
            "Catatan: ini hanya baris lanjutan\n"
            "[15/01/24, 10:31:00 AM] Missed voice call\n"
            "[15/01/24, 10:32:00 AM] RahasiaAni: Oke siap\n"
        )
        ok_src = self.tmp_dir / "valid_cont_and_system.txt"
        ok_src.write_text(valid_mixed, encoding="utf-8")
        ok_wrapper = PrivacyWrapper(ok_src)
        ok_anon = ok_wrapper.anonymize()
        try:
            self.assertEqual(ok_wrapper.get_reference_map(), {"RahasiaBudi": "A", "RahasiaAni": "B"})
            anon_text = ok_anon.read_text(encoding="utf-8")
            self.assertIn("Catatan: ini hanya baris lanjutan", anon_text)
            self.assertIn("Messages and calls are end-to-end encrypted.", anon_text)
            self.assertIn("Missed voice call", anon_text)
            self.assertNotIn("RahasiaBudi", anon_text)
            self.assertNotIn("RahasiaAni", anon_text)
        finally:
            ok_wrapper.cleanup()

    def test_chat_parser_preserves_u2028_u2029_u0085_and_physical_line_numbers(self):
        # Directly verify ChatParser keeps U+2028, U+2029, U+0085 inside the same physical message
        # and keeps exact physical line numbers/IDs/totals across CRLF, LF, CR, mixed, blank, no-final-EOL.
        cases = [
            (
                "u2028_crlf.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Baris\u2028Pisah\u2029Paragraf\u0085Nel\r\n"
                "[15/01/24, 10:31:00 AM] RahasiaAni: Pesan kedua\r\n",
            ),
            (
                "u2028_mixed_cr_no_eol.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Satu\u2028Dua\r"
                "[15/01/24, 10:31:00 AM] RahasiaAni: Tanpa EOL",
            ),
        ]
        for fname, raw_text in cases:
            src = self.tmp_dir / fname
            src.write_bytes(raw_text.encode("utf-8"))

            direct_parser = ChatParser()
            direct_msgs = direct_parser.parse_file(src, source_label="[ANONYMIZED_SOURCE]")
            self.assertEqual(len(direct_msgs), 2)
            self.assertIn("\u2028", direct_msgs[0].content)
            self.assertEqual(direct_msgs[0].line_number, 1)
            self.assertEqual(direct_msgs[0].end_line_number, 1)
            self.assertEqual(direct_msgs[1].line_number, 2)
            self.assertEqual(direct_msgs[1].message_id, "anonymized:L2")
            self.assertEqual(direct_parser.parse_report.total_lines, 2)
            self.assertEqual(direct_parser.parse_report.continuation_lines, 0)

            wrapper = PrivacyWrapper(src)
            anon_path = wrapper.anonymize()
            try:
                anon_parser = ChatParser()
                anon_msgs = anon_parser.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")
                self.assertEqual(len(anon_msgs), 2)
                self.assertEqual(anon_msgs[0].content, direct_msgs[0].content)
                self.assertIn("\u2028", anon_msgs[0].content)
                self.assertEqual(anon_msgs[1].line_number, 2)
                self.assertEqual(anon_msgs[1].message_id, "anonymized:L2")
                self.assertEqual(anon_parser.parse_report.total_lines, 2)
                self.assertEqual(anon_parser.parse_report.continuation_lines, 0)
            finally:
                wrapper.cleanup()

        # Verify physical blank lines & physical continuation lines still count accurately under CRLF/LF/no-EOL
        phys_text = (
            "[15/01/24, 10:30:00 AM] A: Pertama\u2028masih baris satu\r\n"
            "\n"
            "lanjutan baris tiga\r\n"
            "[15/01/24, 10:32:00 AM] B: Keempat"
        )
        phys_src = self.tmp_dir / "phys_counts.txt"
        phys_src.write_bytes(phys_text.encode("utf-8"))
        phys_parser = ChatParser()
        phys_msgs = phys_parser.parse_file(phys_src)
        self.assertEqual(len(phys_msgs), 2)
        self.assertEqual(phys_msgs[0].content, "Pertama\u2028masih baris satu\n\nlanjutan baris tiga")
        self.assertEqual(phys_msgs[0].end_line_number, 3)
        self.assertEqual(phys_msgs[1].line_number, 4)
        self.assertTrue(phys_msgs[1].message_id.endswith(":L4"))
        self.assertEqual(phys_parser.parse_report.total_lines, 4)
        self.assertEqual(phys_parser.parse_report.blank_lines, 1)
        self.assertEqual(phys_parser.parse_report.continuation_lines, 1)

    def test_no_space_colon_header_anonymized_and_body_preserved(self):
        # 1. Valid supported header with :body (no intervening space) + raw NBSP/U+200E in body
        raw_bytes = (
            "[15/01/24, 10:30:00 AM] RahasiaAni:tanpa_spasi\u00a0\u200e!\r\n"
            "[15/01/24, 10:31:00 AM] Rahasia\u00a0Budi:\r\n"
        ).encode("utf-8")
        expected_bytes = (
            "[15/01/24, 10:30:00 AM] A:tanpa_spasi\u00a0\u200e!\r\n"
            "[15/01/24, 10:31:00 AM] B:\r\n"
        ).encode("utf-8")

        src = self.tmp_dir / "no_space_valid.txt"
        src.write_bytes(raw_bytes)
        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        try:
            self.assertEqual(
                wrapper.get_reference_map(),
                {"RahasiaAni": "A", "Rahasia Budi": "B"},
            )
            self.assertEqual(anon_path.read_bytes(), expected_bytes)

            parser = ChatParser()
            msgs = parser.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")
            self.assertEqual(len(msgs), 2)
            self.assertEqual(msgs[0].sender, "A")
            self.assertEqual(msgs[0].content, "tanpa_spasi\u00a0\u200e!")
            self.assertEqual(msgs[1].sender, "B")
            self.assertEqual(msgs[1].content, "")
        finally:
            wrapper.cleanup()

        # 2. Unmapped/ambiguous sender with :body delimiter fails closed via EvidenceConfig map check
        coll_src = self.tmp_dir / "no_space_collision.txt"
        coll_src.write_text(
            "[15/01/24, 10:30:00 AM] RahasiaAni: Halo\n"
            "[15/01/24, 10:31:00 AM] rahasiaani:tanpa_spasi\n",
            encoding="utf-8",
        )
        coll_wrapper = PrivacyWrapper(coll_src)
        coll_wrapper.anonymize()
        try:
            with self.assertRaises(ValueError) as ctx:
                coll_wrapper.build_evidence_anonymization_map()
            self.assertNotIn("RahasiaAni", str(ctx.exception))
            self.assertNotIn("rahasiaani", str(ctx.exception))
        finally:
            coll_wrapper.cleanup()

        # 3. Invalid & unsupported timestamped headers using :no_space delimiter must fail closed
        fail_cases = [
            (
                "invalid_date_nospace.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "[32/01/24, 10:31:00 AM] UnmappedSiti:tanpa_spasi\n",
            ),
            (
                "unsupported_iso_nospace.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "[2024-01-15 10:31] UnmappedSiti:tanpa_spasi\n",
            ),
            (
                "unsupported_time_only_nospace.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "[10:31 AM] UnmappedSiti:tanpa_spasi\n",
            ),
            (
                "unsupported_month_nospace.txt",
                "[15/01/24, 10:30:00 AM] RahasiaBudi: Pesan valid\n"
                "Jan 15, 2024 10:31 AM - UnmappedSiti:tanpa_spasi\n",
            ),
        ]
        for fname, text in fail_cases:
            fsrc = self.tmp_dir / fname
            raw = text.encode("utf-8")
            fsrc.write_bytes(raw)
            fw = PrivacyWrapper(fsrc)
            with self.assertRaises(ValueError) as ctx:
                fw.anonymize()
            err = str(ctx.exception)
            self.assertNotIn("UnmappedSiti", err)
            self.assertNotIn("RahasiaBudi", err)
            self.assertNotIn("tanpa_spasi", err)
            self.assertNotIn(str(self.tmp_dir), err)
            self.assertEqual(fsrc.read_bytes(), raw)
            self.assertEqual(list(self.tmp_dir.glob("chat_anonymized_*")), [])

        # 4. Ordinary continuations (even with ':') and known system notices still pass
        safe_src = self.tmp_dir / "nospace_safe_cont.txt"
        safe_src.write_text(
            "[15/01/24, 10:29:00 AM] Messages and calls are end-to-end encrypted.\n"
            "[15/01/24, 10:30:00 AM] RahasiaBudi: Halo\n"
            "Catatan: ini hanya baris lanjutan\n"
            "Label:tanpa_spasi_pada_continuation\n"
            "[15/01/24, 10:31:00 AM] Missed voice call\n",
            encoding="utf-8",
        )
        sw = PrivacyWrapper(safe_src)
        s_anon = sw.anonymize()
        try:
            s_text = s_anon.read_text(encoding="utf-8")
            self.assertIn("Catatan: ini hanya baris lanjutan", s_text)
            self.assertIn("Label:tanpa_spasi_pada_continuation", s_text)
            self.assertIn("Missed voice call", s_text)
        finally:
            sw.cleanup()

    def test_full_url_prefixes_not_confused_with_senders(self):
        # Test exact '[10:30 AM] https://example.com: foo', all schemes, mixed case, and genuine senders.
        text = (
            "[15/01/24, 10:30:00 AM] RahasiaBudi: Lihat tautan berikut\n"
            "[10:30 AM] https://example.com: foo\n"
            "[10:31 AM] HTTP://example.com: upper\n"
            "[10:32 AM] HtTpS://MiXeD.example/path: mixed\n"
            "[10:33 AM] FTP://files.example.com/a: b\n"
            "[10:34 AM] MailTo:user@example.com: note\n"
            "[15/01/24, 10:35:00 AM] https://example.com: foo\n"
            "[15/01/24, 10:36:00 AM] RahasiaBudi:https://example.com:tanpa_spasi\n"
        )
        src = self.tmp_dir / "url_payloads.txt"
        src.write_text(text, encoding="utf-8")

        wrapper = PrivacyWrapper(src)
        anon_path = wrapper.anonymize()
        try:
            self.assertEqual(wrapper.get_reference_map(), {"RahasiaBudi": "A"})
            parser = ChatParser()
            msgs = parser.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")
            self.assertEqual(parser.participants, {"A"})
            self.assertEqual(len(msgs), 2)
            self.assertIn("[10:30 AM] https://example.com: foo", msgs[0].content)
            self.assertIn("HTTP://example.com: upper", msgs[0].content)
            self.assertIn("HtTpS://MiXeD.example/path: mixed", msgs[0].content)
            self.assertIn("FTP://files.example.com/a: b", msgs[0].content)
            self.assertIn("MailTo:user@example.com: note", msgs[0].content)
            self.assertEqual(msgs[1].sender, "A")
            self.assertEqual(msgs[1].content, "https://example.com:tanpa_spasi")
            self.assertNotIn("https://example.com", parser.participants)
        finally:
            wrapper.cleanup()

    def test_chat_parser_preserves_unicode_separators_and_nbsp_at_all_boundaries(self):
        # Verify Message.content retains U+2028, U+2029, U+0085, U+00A0, U+202F at start, end, both, and middle.
        for label, ch in (
            ("u2028", "\u2028"),
            ("u2029", "\u2029"),
            ("u0085", "\u0085"),
            ("u00a0", "\u00a0"),
            ("u202f", "\u202f"),
        ):
            payload_text = (
                f"[15/01/24, 10:30:00 AM] RahasiaBudi: {ch}awal\n"
                f"[15/01/24, 10:31:00 AM] RahasiaAni: akhir{ch}\n"
                f"[15/01/24, 10:32:00 AM] RahasiaBudi: {ch}keduanya{ch}\n"
                f"[15/01/24, 10:33:00 AM] RahasiaAni: kiri{ch}kanan\n"
            )
            src = self.tmp_dir / f"boundary_{label}.txt"
            src.write_bytes(payload_text.encode("utf-8"))

            direct_p = ChatParser()
            direct_msgs = direct_p.parse_file(src, source_label="[ANONYMIZED_SOURCE]")
            self.assertEqual(len(direct_msgs), 4, msg=f"count mismatch for {label}")
            self.assertEqual(direct_msgs[0].content, f"{ch}awal")
            self.assertEqual(direct_msgs[1].content, f"akhir{ch}")
            self.assertEqual(direct_msgs[2].content, f"{ch}keduanya{ch}")
            self.assertEqual(direct_msgs[3].content, f"kiri{ch}kanan")
            self.assertEqual([m.line_number for m in direct_msgs], [1, 2, 3, 4])
            self.assertEqual([m.message_id for m in direct_msgs], ["anonymized:L1", "anonymized:L2", "anonymized:L3", "anonymized:L4"])
            self.assertEqual(direct_p.parse_report.total_lines, 4)
            self.assertEqual(direct_p.parse_report.continuation_lines, 0)

            wrapper = PrivacyWrapper(src)
            anon_path = wrapper.anonymize()
            try:
                anon_p = ChatParser()
                anon_msgs = anon_p.parse_file(anon_path, source_label="[ANONYMIZED_SOURCE]")
                self.assertEqual([m.content for m in anon_msgs], [m.content for m in direct_msgs])
                self.assertEqual(anon_p.parse_report.total_lines, 4)
                self.assertEqual(anon_p.parse_report.continuation_lines, 0)
            finally:
                wrapper.cleanup()

        # Verify empty messages and ordinary ASCII spaces/tabs trimming still work as expected.
        ascii_trim_src = self.tmp_dir / "ascii_trim.txt"
        ascii_trim_src.write_text(
            "[15/01/24, 10:30:00 AM] A:\n"
            "[15/01/24, 10:31:00 AM] A:   \t  \n"
            "[15/01/24, 10:32:00 AM] B:  \tHalo dunia\t  \n",
            encoding="utf-8",
        )
        trim_p = ChatParser()
        trim_msgs = trim_p.parse_file(ascii_trim_src)
        self.assertEqual([m.content for m in trim_msgs], ["", "", "Halo dunia"])
