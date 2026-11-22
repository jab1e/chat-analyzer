#!/usr/bin/env python3
"""Backward-compatible entry point and re-export shim for Chat Analyzer."""

from pathlib import Path
import sys

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from chat_analyzer.analysis import ChatAnalyzer, RelationshipClassifier
from chat_analyzer.cli.main import main
from chat_analyzer.models import AnalysisKey, AnalysisResult, Message, RelationshipStage
from chat_analyzer.parsers import ChatParser
from chat_analyzer.reporting import DOCX_AVAILABLE, ReportGenerator, markdown_to_docx
from chat_analyzer.research import (
    DeepResearcher,
    Domain,
    RESEARCH_STACK_AVAILABLE,
    ResearchEvidence,
    ResearchSource,
    ResearchStack,
    enrich_results_with_research,
)

__all__ = [
    "AnalysisKey",
    "AnalysisResult",
    "ChatAnalyzer",
    "ChatParser",
    "DOCX_AVAILABLE",
    "DeepResearcher",
    "Domain",
    "Message",
    "RESEARCH_STACK_AVAILABLE",
    "RelationshipClassifier",
    "RelationshipStage",
    "ReportGenerator",
    "ResearchEvidence",
    "ResearchSource",
    "ResearchStack",
    "enrich_results_with_research",
    "main",
    "markdown_to_docx",
]

if __name__ == "__main__":
    main()
