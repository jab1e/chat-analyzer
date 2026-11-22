"""Text-based chat export parser."""

from datetime import datetime
from pathlib import Path
import re
from typing import List, Optional

from ..models import Message


class ChatParser:
    """Parse berbagai format chat export"""

    WHATSAPP_PATTERN = re.compile(
        r'^\[(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2}:\d{2})\]\s*([^:]+):\s*(.+)$'
    )

    WHATSAPP_ALT_PATTERN = re.compile(
        r'^(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2})\s*-\s*([^:]+):\s*(.+)$'
    )

    WHATSAPP_ID_PATTERN = re.compile(
        r'^(\d{1,2}/\d{1,2}/\d{2})\s+(\d{1,2}\.\d{2})\s*-\s*([^:]+):\s*(.+)$'
    )

    GENERIC_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})\s+([^:]+):\s*(.+)$'
    )

    def __init__(self):
        self.messages: List[Message] = []
        self.participants: set = set()
        self.format_detected: str = "unknown"

    def parse_file(self, filepath: Path) -> List[Message]:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
        lines = content.splitlines()

        for line in lines[:50]:
            line = line.strip()
            if not line:
                continue
            for pattern, fmt in [
                (self.WHATSAPP_PATTERN, "whatsapp"),
                (self.WHATSAPP_ALT_PATTERN, "whatsapp_alt"),
                (self.WHATSAPP_ID_PATTERN, "whatsapp_id"),
                (self.GENERIC_PATTERN, "generic")
            ]:
                match = pattern.match(line)
                if match:
                    self.format_detected = fmt
                    break
            if self.format_detected != "unknown":
                break

        if self.format_detected == "unknown":
            raise ValueError("Format chat tidak dikenali. Pastikan format WhatsApp export standar.")

        self.messages = []
        self.participants = set()
        current_msg: Optional[Message] = None

        for line in lines:
            line = line.rstrip('\n')
            if not line.strip():
                continue

            match = None
            if self.format_detected == "whatsapp":
                match = self.WHATSAPP_PATTERN.match(line)
            elif self.format_detected == "whatsapp_alt":
                match = self.WHATSAPP_ALT_PATTERN.match(line)
            elif self.format_detected == "whatsapp_id":
                match = self.WHATSAPP_ID_PATTERN.match(line)
            elif self.format_detected == "generic":
                match = self.GENERIC_PATTERN.match(line)

            if match:
                if current_msg:
                    self.messages.append(current_msg)

                if self.format_detected in ("whatsapp", "whatsapp_alt", "whatsapp_id"):
                    date_str, time_str, sender, content = match.groups()
                    if self.format_detected == "whatsapp_id":
                        dt = datetime.strptime(f"{date_str} {time_str}", "%d/%m/%y %H.%M")
                    else:
                        dt = datetime.strptime(
                            f"{date_str} {time_str}",
                            "%d/%m/%Y %H:%M:%S" if ":" in time_str and len(time_str) > 5 else "%d/%m/%Y %H:%M"
                        )
                else:
                    dt_str, sender, content = match.groups()
                    dt = datetime.fromisoformat(dt_str.replace('T', ' '))

                sender = sender.strip()
                content = content.strip()

                if self._is_system_message(sender, content):
                    current_msg = None
                    continue

                current_msg = Message(
                    timestamp=dt,
                    sender=sender,
                    content=content,
                    raw_line=line,
                    is_question=self._is_question(content),
                    word_count=len(content.split()),
                    char_count=len(content)
                )
                self.participants.add(sender)
            else:
                if current_msg:
                    current_msg.content += "\n" + line
                    current_msg.raw_line += "\n" + line
                    current_msg.word_count = len(current_msg.content.split())
                    current_msg.char_count = len(current_msg.content)
                    current_msg.is_question = self._is_question(current_msg.content)
        if current_msg:
            self.messages.append(current_msg)

        self.messages.sort(key=lambda m: m.timestamp)
        return self.messages

    def _is_system_message(self, sender: str, content: str) -> bool:
        system_indicators = [
            "created group", "added you", "left the group", "changed the subject",
            "changed this group", "security code", "messages and calls are end-to-end",
            "You're now an admin", "removed", "invited", "joined using this group",
            "Media omitted", "document omitted", "GIF omitted", "sticker omitted",
            "audio omitted", "video omitted", "image omitted", "contact omitted",
            "location omitted", "This message was deleted", "deleted this message"
        ]
        content_lower = content.lower()
        return any(ind.lower() in content_lower for ind in system_indicators)

    def _is_question(self, content: str) -> bool:
        cleaned = re.sub(r'https?://\S+', '', content)
        cleaned = re.sub(r'@\w+', '', cleaned)

        question_patterns = [
            r'\?$',
            r'^(apa|siapa|kapan|dimana|mengapa|kenapa|bagaimana|berapa)\b',
            r'^(what|who|when|where|why|how|which)\b',
            r'(kah|ya|tidak)\?$',
        ]
        return any(re.search(p, cleaned.strip(), re.IGNORECASE) for p in question_patterns)
