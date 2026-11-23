"""Tests for ChatParser format detection and parsing."""

import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import MessageType
from chat_analyzer.parsers import ChatParser
from chat_analyzer.privacy import PrivacyWrapper
from chat_analyzer.reporting import ReportGenerator


class TestChatFormatSupport(unittest.TestCase):
    """Test dukungan format chat."""

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_whatsapp_format(self):
        """Test format WhatsApp standar."""
        chat_file = self.test_dir / "wa_standard.txt"
        chat_file.write_text("[11/1/2026, 10:30:00] John: Hello\n", encoding="utf-8")

        parser = ChatParser()
        messages = parser.parse_file(chat_file)

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].sender, "John")
        self.assertEqual(parser.format_detected, "whatsapp")

    def test_generic_format(self):
        """Test format generic dengan timestamp ISO."""
        chat_file = self.test_dir / "generic.txt"
        chat_file.write_text("2026-11-01 10:30:00 John: Hello\n", encoding="utf-8")

        parser = ChatParser()
        messages = parser.parse_file(chat_file)

        self.assertEqual(len(messages), 1)
        self.assertEqual(parser.format_detected, "generic")


class TestHardenedWhatsAppParser(unittest.TestCase):
    """Comprehensive T-005 R6 tests for normalized parsing, diagnostics, and recovery."""

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _assert_report_invariants(self, parser: ChatParser, returned: list):
        report = parser.parse_report
        self.assertIsNotNone(report)
        self.assertEqual(
            report.total_lines,
            report.blank_lines
            + report.header_lines_parsed
            + report.continuation_lines
            + report.unparsed_lines,
        )
        self.assertEqual(
            report.header_lines_parsed,
            report.total_records,
        )
        self.assertEqual(
            report.total_records,
            report.parsed_messages
            + report.system_messages
            + report.media_messages
            + report.deleted_messages,
        )
        self.assertEqual(len(returned), len(parser.messages))
        self.assertEqual(len(returned), report.parsed_messages)
        self.assertLessEqual(report.invalid_timestamps, report.unparsed_lines)

    def test_unicode_normalization_and_12h_dot_time_variants(self):
        chat_file = self.test_dir / "unicode_variants.txt"
        chat_file.write_text(
            "\ufeff\u200e[1/2/24, 9:05:12\u202fAM] Alice: Morning\u200f\n"
            "[15/02/2024, 14.30.05] Bob: Sore\n"
            "15/02/2024, 2:35 PM - Alice: Hi!\n",
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(len(msgs), 3)
        self.assertEqual(msgs[0].timestamp, datetime(2024, 2, 1, 9, 5, 12))
        self.assertEqual(msgs[1].timestamp, datetime(2024, 2, 15, 14, 30, 5))
        self.assertEqual(msgs[2].timestamp, datetime(2024, 2, 15, 14, 35, 0))
        self.assertTrue(msgs[0].raw_line.startswith("\ufeff"))
        self._assert_report_invariants(parser, msgs)

    def test_late_format_detection_beyond_50_lines(self):
        chat_file = self.test_dir / "late_header.txt"
        preamble = [f"Preamble note line {i}" for i in range(1, 61)]
        lines = preamble + ["[01/02/2024, 10:00] Alice: Finally a message"]
        chat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(parser.format_detected, "whatsapp")
        self.assertEqual(len(msgs), 1)
        self.assertEqual(parser.parse_report.unparsed_lines, 60)
        self.assertTrue(
            all(d.reason == "leading_unparsed" for d in parser.parse_report.diagnostics)
        )
        self._assert_report_invariants(parser, msgs)

    def test_no_format_detected_populates_report_without_raw_content(self):
        chat_file = self.test_dir / "no_format.txt"
        secret_text = "CONFIDENTIAL_BODY_SECRET_123"
        chat_file.write_text(f"{secret_text}\nAnother plain line\n", encoding="utf-8")

        parser = ChatParser()
        with self.assertRaises(ValueError) as ctx:
            parser.parse_file(chat_file)
        self.assertNotIn(secret_text, str(ctx.exception))
        self.assertEqual(parser.format_detected, "unknown")
        self.assertIsNotNone(parser.parse_report)
        self.assertEqual(parser.parse_report.format_detected, "unknown")
        self.assertEqual(parser.parse_report.date_format_resolved, "none")
        self.assertEqual(parser.parse_report.unparsed_lines, 2)
        for diag in parser.parse_report.diagnostics:
            self.assertNotIn(secret_text, diag.detail)

    def test_colons_in_sender_names_and_media_deleted_classification(self):
        chat_file = self.test_dir / "sender_media.txt"
        chat_file.write_text(
            "[01/02/2024, 10:00] Support:Tier1: Hello: world\n"
            "[01/02/2024, 10:01] Alice: <Media omitted>\n"
            "[01/02/2024, 10:02] Alice: <attached: 00001-PHOTO.jpg>\n"
            "[01/02/2024, 10:03] Bob: This message was deleted\n",
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0].sender, "Support:Tier1")
        self.assertEqual(msgs[0].content, "Hello: world")

        self.assertEqual(len(parser.all_messages), 4)
        self.assertEqual(parser.all_messages[1].message_type, MessageType.MEDIA)
        self.assertEqual(parser.all_messages[1].media_type, "unknown")
        self.assertEqual(
            parser.all_messages[1].attachment_meta,
            {"marker_style": "generic_omitted", "has_filename": False},
        )
        self.assertEqual(parser.all_messages[2].message_type, MessageType.MEDIA)
        self.assertEqual(parser.all_messages[2].media_type, "image")
        self.assertEqual(
            parser.all_messages[2].attachment_meta,
            {"marker_style": "attached", "has_filename": True, "extension": ".jpg"},
        )
        self.assertEqual(parser.all_messages[3].message_type, MessageType.DELETED)
        self.assertEqual(parser.parse_report.media_messages, 2)
        self.assertEqual(parser.parse_report.deleted_messages, 1)
        self._assert_report_invariants(parser, msgs)

    def test_system_events_positive_and_prose_negatives(self):
        chat_file = self.test_dir / "system_events.txt"
        chat_file.write_text(
            "[01/02/2024, 10:00] Messages and calls are end-to-end encrypted.\n"
            "[01/02/2024, 10:01] You added +62 812-3456-7890\n"
            "[01/02/2024, 10:02] ~Rina joined using this group's invite link\n"
            "[01/02/2024, 10:03] +62 812-3456-7890 left\n"
            "[01/02/2024, 10:04] Your security code with +62 812-3456-7890 changed.\n"
            "[01/02/2024, 10:05] Your security code with Alice changed.\n"
            "[01/02/2024, 10:06] I added milk\n"
            "[01/02/2024, 10:07] They removed chairs\n"
            "[01/02/2024, 10:08] Someone joined the meeting\n"
            "[01/02/2024, 10:09] She left her keys\n"
            "[01/02/2024, 10:10] Alice added some notes\n"
            "[01/02/2024, 10:11] Alice: Real user message\n",
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(len(msgs), 1)
        self.assertEqual(parser.participants, {"Alice"})
        self.assertEqual(parser.parse_report.system_messages, 5)
        self.assertEqual(parser.parse_report.unparsed_lines, 6)
        for sys_rec in parser.all_messages[:-1]:
            self.assertEqual(sys_rec.message_type, MessageType.SYSTEM)
            self.assertEqual(sys_rec.sender, "__system__")
            self.assertEqual(sys_rec.word_count, 0)
            self.assertEqual(sys_rec.char_count, 0)
            self.assertFalse(sys_rec.is_question)
        unclassified = [
            d for d in parser.parse_report.diagnostics if d.reason == "unclassified_header"
        ]
        self.assertEqual(len(unclassified), 6)
        self._assert_report_invariants(parser, msgs)

    def test_multiline_and_blank_line_accounting(self):
        chat_file = self.test_dir / "multiline_blanks.txt"
        chat_file.write_text(
            "[01/02/2024, 10:00] Alice: Hello\n"
            "\n"
            "world?\n"
            "\n"
            "[01/02/2024, 10:01] Bob: Hi\n"
            "\n",
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0].content, "Hello\n\nworld?")
        self.assertEqual(msgs[0].line_number, 1)
        self.assertEqual(msgs[0].end_line_number, 3)
        self.assertTrue(msgs[0].is_question)
        self.assertEqual(msgs[0].word_count, 2)
        self.assertEqual(msgs[1].line_number, 5)
        self.assertEqual(msgs[1].end_line_number, 5)
        self.assertEqual(parser.parse_report.total_lines, 6)
        self.assertEqual(parser.parse_report.blank_lines, 3)
        self.assertEqual(parser.parse_report.header_lines_parsed, 2)
        self.assertEqual(parser.parse_report.continuation_lines, 1)
        self.assertEqual(parser.parse_report.unparsed_lines, 0)
        self._assert_report_invariants(parser, msgs)

    def test_recovery_state_blank_line_malformed_and_orphaned_lines(self):
        chat_file = self.test_dir / "recovery.txt"
        chat_file.write_text(
            "Leading preamble\n"
            "[01/02/2024, 10:00] Alice: Active message\n"
            "\n"
            "[99/99/2024, 10:05] Bob: Broken header\n"
            "\n"
            "extra body after error\n"
            "[01/02/2024, 10:06] Alice: Recovered\n",
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0].content, "Active message")
        self.assertEqual(msgs[0].end_line_number, 2)
        self.assertEqual(msgs[1].content, "Recovered")
        reasons = [d.reason for d in parser.parse_report.diagnostics]
        self.assertEqual(
            reasons, ["leading_unparsed", "invalid_timestamp", "orphaned_after_error"]
        )
        self.assertEqual(parser.parse_report.blank_lines, 2)
        self.assertEqual(parser.parse_report.invalid_timestamps, 1)
        self._assert_report_invariants(parser, msgs)

    def test_safe_timestamp_order_comparison_and_source_order_preservation(self):
        chat_file = self.test_dir / "tz_order.txt"
        chat_file.write_text(
            "2024-02-01T12:00:00+02:00 Alice: First aware\n"
            "2024-02-01T09:30:00Z Bob: Earlier instant (09:30Z < 10:00Z)\n"
            "2024-02-01T11:00:00 Alice: Naive after aware\n"
            "2024-02-01T10:30:00 Bob: Naive out of order\n",
            encoding="utf-8",
        )
        parser = ChatParser(date_format="auto")
        msgs = parser.parse_file(chat_file)
        self.assertEqual(parser.parse_report.date_format_resolved, "iso")
        self.assertEqual([m.sender for m in msgs], ["Alice", "Bob", "Alice", "Bob"])
        self.assertTrue(msgs[0].timezone_aware)
        self.assertEqual(msgs[0].tz_note, "explicit_offset")
        self.assertEqual(msgs[1].tz_note, "explicit_utc")
        self.assertIn("timestamp_out_of_order", msgs[1].parse_warnings)
        self.assertFalse(msgs[2].timezone_aware)
        self.assertEqual(msgs[2].tz_note, "naive_local_assumed")
        self.assertIn("mixed_timezone_awareness_order_skipped", msgs[2].parse_warnings)
        self.assertIn("timestamp_out_of_order", msgs[3].parse_warnings)
        # Warning consistency: present in ParseReport.warnings without duplication
        self.assertIn("timestamp_out_of_order", parser.parse_report.warnings)
        self.assertEqual(parser.parse_report.warnings.count("timestamp_out_of_order"), 1)
        self.assertIn("mixed_timezone_awareness_order_skipped", parser.parse_report.warnings)
        self.assertEqual(
            parser.parse_report.warnings.count("mixed_timezone_awareness_order_skipped"), 1
        )
        self._assert_report_invariants(parser, msgs)

    def test_date_resolution_auto_mdy_no_valid_slash_mixed_and_two_digit_years(self):
        # 1. no_valid_slash_dates
        f_invalid = self.test_dir / "invalid_slash.txt"
        f_invalid.write_text(
            "[31/02/2024, 10:00] Alice: Feb 31\n"
            "[13/13/2024, 10:01] Bob: Month 13\n",
            encoding="utf-8",
        )
        p1 = ChatParser(date_format="auto")
        msgs1 = p1.parse_file(f_invalid)
        self.assertEqual(len(msgs1), 0)
        self.assertEqual(p1.parse_report.date_format_resolved, "no_valid_slash_dates")
        self.assertFalse(p1.parse_report.date_ambiguity_detected)
        self.assertEqual(p1.parse_report.ambiguous_dates, 0)
        self.assertEqual(p1.parse_report.invalid_timestamps, 2)

        # 2. mixed_conflict_default_dmy
        f_mixed = self.test_dir / "mixed_slash.txt"
        f_mixed.write_text(
            "[25/01/2024, 10:00] Alice: DMY only\n"
            "[01/25/2024, 10:01] Bob: MDY only\n"
            "[01/02/2024, 10:02] Alice: Ambiguous\n",
            encoding="utf-8",
        )
        p2 = ChatParser(date_format="auto")
        msgs2 = p2.parse_file(f_mixed)
        self.assertEqual(p2.parse_report.date_format_resolved, "mixed_conflict_default_dmy")
        self.assertTrue(p2.parse_report.date_ambiguity_detected)
        self.assertEqual(p2.parse_report.invalid_timestamps, 1)
        self.assertEqual(p2.parse_report.ambiguous_dates, 1)
        self.assertEqual(len(msgs2), 2)

        # 3. ambiguous_default_dmy
        f_amb = self.test_dir / "ambig.txt"
        f_amb.write_text(
            "[01/02/2024, 10:00] Alice: A\n"
            "[05/06/2024, 10:01] Bob: B\n",
            encoding="utf-8",
        )
        p3 = ChatParser(date_format="auto")
        msgs3 = p3.parse_file(f_amb)
        self.assertEqual(p3.parse_report.date_format_resolved, "ambiguous_default_dmy")
        self.assertTrue(p3.parse_report.date_ambiguity_detected)
        self.assertEqual(p3.parse_report.ambiguous_dates, 2)
        self.assertEqual(msgs3[0].timestamp, datetime(2024, 2, 1, 10, 0, 0))

        # 4. explicit mdy & two-digit year boundary (68 -> 2068, 69 -> 1969, 00 leap vs 99 non-leap)
        f_yy = self.test_dir / "two_digit_years.txt"
        f_yy.write_text(
            "[12/31/68, 10:00] Alice: End 2068\n"
            "[01/01/69, 10:01] Bob: Start 1969\n"
            "[02/29/00, 10:02] Alice: Leap 2000\n"
            "[02/29/99, 10:03] Bob: Invalid 1999 leap\n",
            encoding="utf-8",
        )
        p4 = ChatParser(date_format="mdy")
        msgs4 = p4.parse_file(f_yy)
        self.assertEqual(msgs4[0].timestamp.year, 2068)
        self.assertEqual(msgs4[1].timestamp.year, 1969)
        self.assertEqual(msgs4[2].timestamp, datetime(2000, 2, 29, 10, 2, 0))
        self.assertEqual(p4.parse_report.invalid_timestamps, 1)

    def test_sequential_reuse_message_id_stability_and_instance_sharing(self):
        f1 = self.test_dir / "chat_one.txt"
        f1.write_text("[01/02/2024, 10:00] Alice: First file\n", encoding="utf-8")
        f2 = self.test_dir / "chat_two.txt"
        f2.write_text("2024-02-01 11:00:00 Charlie: Second file\n", encoding="utf-8")

        parser = ChatParser()
        m1_a = parser.parse_file(f1)
        m1_b = parser.parse_file(f1)
        self.assertEqual(m1_a[0].message_id, m1_b[0].message_id)
        self.assertEqual(m1_a[0].message_id, "chat_one:L1")

        # Instance sharing check: distinct list container, same Message object
        self.assertIsNot(m1_b, parser.messages)
        self.assertIs(m1_b[0], parser.messages[0])
        self.assertIs(m1_b[0], parser.all_messages[0])

        # Sequential second file must have zero state leakage from f1
        m2 = parser.parse_file(f2)
        self.assertEqual(len(m2), 1)
        self.assertEqual(parser.format_detected, "generic")
        self.assertEqual(parser.participants, {"Charlie"})
        self.assertEqual(m2[0].message_id, "chat_two:L1")
        self.assertEqual(parser.parse_report.source_file, "chat_two.txt")

    def test_downstream_compatibility_analyzer_reporter_privacy(self):
        chat_file = self.test_dir / "compat.txt"
        chat_file.write_text(
            "[01/02/2024, 10:00:00] Alice: Halo, apa kabar?\n"
            "[01/02/2024, 10:05:00] Bob: Baik! Kamu gimana?\n",
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        results = ChatAnalyzer(msgs, parser.participants).run_all()
        report_md = ReportGenerator(results, parser).generate()
        self.assertIn("Alice", report_md)

        wrapper = PrivacyWrapper(chat_file)
        anon_path = wrapper.anonymize()
        try:
            self.assertTrue(anon_path.exists())
            anon_text = anon_path.read_text(encoding="utf-8")
            self.assertNotIn("Alice", anon_text)
            self.assertNotIn("Bob", anon_text)
            self.assertIn("Halo, apa kabar?", anon_text)
            self.assertIn("Baik! Kamu gimana?", anon_text)

            anon_parser = ChatParser()
            anon_msgs = anon_parser.parse_file(anon_path)
            self.assertEqual(len(anon_msgs), 2)
            self.assertEqual(anon_parser.participants, {"A", "B"})
            self.assertEqual([m.sender for m in anon_msgs], ["A", "B"])
            self._assert_report_invariants(anon_parser, anon_msgs)
        finally:
            wrapper.cleanup()

    def test_three_digit_year_rejected(self):
        # Alone: no supported header format should be detected
        f_only_3d = self.test_dir / "three_digit_only.txt"
        f_only_3d.write_text(
            "[01/02/202, 10:00] Alice: Three digit iOS year\n"
            "01/02/202, 10:01 - Bob: Three digit Android year\n"
            "01/02/202 10.02 - Charlie: Three digit ID year\n",
            encoding="utf-8",
        )
        p_only = ChatParser()
        with self.assertRaises(ValueError):
            p_only.parse_file(f_only_3d)
        self.assertEqual(p_only.format_detected, "unknown")
        self.assertEqual(p_only.parse_report.unparsed_lines, 3)

        # Leading 3-digit line before a valid 4-digit header must be leading_unparsed
        f_mixed = self.test_dir / "three_digit_mixed.txt"
        f_mixed.write_text(
            "[01/02/202, 10:00] Alice: Bad 3-digit year\n"
            "[01/02/2024, 10:05] Bob: Valid 4-digit year\n",
            encoding="utf-8",
        )
        p_mixed = ChatParser()
        msgs = p_mixed.parse_file(f_mixed)
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0].sender, "Bob")
        self.assertEqual(p_mixed.parse_report.unparsed_lines, 1)
        self.assertEqual(p_mixed.parse_report.diagnostics[0].reason, "leading_unparsed")
        self._assert_report_invariants(p_mixed, msgs)

    def test_system_events_extended_categories_and_indonesian_variants(self):
        chat_file = self.test_dir / "system_events_extended.txt"
        chat_file.write_text(
            # Positive EN & ID system events across all supported templates
            '[01/02/2024, 10:00] Pesan dan panggilan terenkripsi secara end-to-end.\n'
            '[01/02/2024, 10:01] Kode keamanan Anda dengan +62 812-3456-7890 telah berubah. Ketuk untuk info selengkapnya.\n'
            '[01/02/2024, 10:02] +62 812-3456-7890 membuat grup "Keluarga"\n'
            '[01/02/2024, 10:03] Anda ditambahkan\n'
            '[01/02/2024, 10:04] ~Rina bergabung menggunakan tautan undangan grup ini\n'
            '[01/02/2024, 10:05] ~Rina keluar\n'
            '[01/02/2024, 10:06] You changed the subject from "Old" to "New"\n'
            '[01/02/2024, 10:07] ~Budi mengubah subjek menjadi "Tim Inti"\n'
            "[01/02/2024, 10:08] ~Bob deleted this group's icon\n"
            '[01/02/2024, 10:09] Anda mengubah ikon grup ini\n'
            '[01/02/2024, 10:10] You changed the group description\n'
            '[01/02/2024, 10:11] +62 812-3456-7890 menghapus deskripsi grup\n'
            '[01/02/2024, 10:12] You turned on disappearing messages.\n'
            '[01/02/2024, 10:13] Anda menonaktifkan disappearing messages.\n'
            '[01/02/2024, 10:14] Missed voice call\n'
            '[01/02/2024, 10:15] Missed video call, Tap to call back\n'
            '[01/02/2024, 10:16] Panggilan suara tak terjawab\n'
            '[01/02/2024, 10:17] Panggilan video tak terjawab, Ketuk untuk menelepon kembali\n'
            # Negative ordinary prose (must NOT be classified as SYSTEM)
            '[01/02/2024, 10:18] Alice changed the subject during lunch\n'
            '[01/02/2024, 10:19] They changed the description of the task\n'
            '[01/02/2024, 10:20] I missed voice call practice\n'
            '[01/02/2024, 10:21] Budi mengubah ikon aplikasi di laptop\n'
            # Real user text message
            '[01/02/2024, 10:22] Alice: Halo semua!\n',
            encoding="utf-8",
        )
        parser = ChatParser()
        msgs = parser.parse_file(chat_file)
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0].sender, "Alice")
        self.assertEqual(parser.participants, {"Alice"})
        self.assertEqual(parser.parse_report.system_messages, 18)
        self.assertEqual(parser.parse_report.unparsed_lines, 4)

        system_records = [m for m in parser.all_messages if m.message_type == MessageType.SYSTEM]
        self.assertEqual(len(system_records), 18)
        for rec in system_records:
            self.assertEqual(rec.sender, "__system__")
            self.assertEqual(rec.word_count, 0)
            self.assertEqual(rec.char_count, 0)
            self.assertFalse(rec.is_question)

        unclassified = [
            d for d in parser.parse_report.diagnostics if d.reason == "unclassified_header"
        ]
        self.assertEqual(len(unclassified), 4)
        self._assert_report_invariants(parser, msgs)
