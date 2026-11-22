#!/usr/bin/env python3
"""Backward-compatible shim for chat_analyzer.research.stack."""

from pathlib import Path
import sys

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from chat_analyzer.research.stack import Domain, ResearchSource, ResearchStack

__all__ = ["Domain", "ResearchSource", "ResearchStack"]
