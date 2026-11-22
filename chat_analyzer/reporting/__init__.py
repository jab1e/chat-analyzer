"""Report generation and export adapters."""

from .docx import DOCX_AVAILABLE, markdown_to_docx
from .markdown import ReportGenerator

__all__ = ["DOCX_AVAILABLE", "ReportGenerator", "markdown_to_docx"]
