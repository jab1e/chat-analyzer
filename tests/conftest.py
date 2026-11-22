"""Shared pytest fixtures and helpers for Chat Analyzer tests."""

from datetime import datetime, timedelta
from pathlib import Path
import pytest

from chat_analyzer.models import Message

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SAMPLE_CHAT_PATH = FIXTURES_DIR / "sample_chat.txt"


@pytest.fixture
def sample_chat_path() -> Path:
    return SAMPLE_CHAT_PATH


def make_message(sender: str, content: str, idx: int = 0) -> Message:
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
