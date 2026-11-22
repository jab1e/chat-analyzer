"""Tests for ChatParser format detection and parsing."""

import shutil
import tempfile
import unittest
from pathlib import Path

from chat_analyzer.parsers import ChatParser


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
