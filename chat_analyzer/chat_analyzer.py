#!/usr/bin/env python3
"""Backward-compatible legacy v1 CLI entry point and re-export shim."""

from pathlib import Path
import sys

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from chat_analyzer.cli.basic_cli import (
    ChatAnalyzer,
    ChatParser,
    ReportGenerator,
    main,
)
from chat_analyzer.models import AnalysisKey, AnalysisResult, Message

__all__ = [
    "AnalysisKey",
    "AnalysisResult",
    "ChatAnalyzer",
    "ChatParser",
    "Message",
    "ReportGenerator",
    "main",
]

if __name__ == "__main__":
    main()
