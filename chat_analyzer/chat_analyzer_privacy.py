#!/usr/bin/env python3
"""Backward-compatible privacy CLI entry point and re-export shim."""

from pathlib import Path
import sys

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.cli.privacy_cli import main
from chat_analyzer.models import AnalysisKey
from chat_analyzer.parsers import ChatParser
from chat_analyzer.privacy import PrivacyWrapper
from chat_analyzer.reporting import ReportGenerator, markdown_to_docx

__all__ = [
    "AnalysisKey",
    "ChatAnalyzer",
    "ChatParser",
    "PrivacyWrapper",
    "ReportGenerator",
    "main",
    "markdown_to_docx",
]

if __name__ == "__main__":
    main()
