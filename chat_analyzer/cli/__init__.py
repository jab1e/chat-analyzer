"""CLI entry points for Chat Analyzer."""

from .basic_cli import main as basic_main
from .main import main as enhanced_main
from .privacy_cli import main as privacy_main

__all__ = ["basic_main", "enhanced_main", "privacy_main"]
