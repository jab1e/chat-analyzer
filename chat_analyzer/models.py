"""Shared core domain models for Chat Analyzer."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class MessageType(str, Enum):
    """Normalized record classification for parsed chat entries."""

    TEXT = "text"
    MEDIA = "media"
    SYSTEM = "system"
    DELETED = "deleted"


@dataclass
class Message:
    """Normalized chat message record preserving 7-field legacy constructor compatibility."""

    # --- Legacy fields (unchanged order & defaults) ---
    timestamp: datetime
    sender: str
    content: str
    raw_line: str
    is_question: bool = False
    word_count: int = 0
    char_count: int = 0

    # --- Normalized T-005 fields ---
    message_id: str = ""
    message_type: MessageType = MessageType.TEXT
    line_number: int = 0
    end_line_number: int = 0
    media_type: Optional[str] = None
    attachment_meta: Dict[str, Any] = field(default_factory=dict)
    timezone_aware: bool = False
    tz_note: str = "naive_local_assumed"
    parse_warnings: List[str] = field(default_factory=list)


@dataclass
class LineDiagnostic:
    """Privacy-safe structural diagnostic for an unparsed or erroneous input line."""

    line_number: int
    reason: str
    detail: str = ""
    line_length: int = 0


@dataclass
class ParseReport:
    """Line-level and record-level accounting report for a single parsed file."""

    source_file: str
    format_detected: str
    date_format_requested: str
    date_format_resolved: str
    date_ambiguity_detected: bool = False

    # --- 1. Physical Input Line Partition ---
    total_lines: int = 0
    blank_lines: int = 0
    header_lines_parsed: int = 0
    continuation_lines: int = 0
    unparsed_lines: int = 0

    # --- 2. Normalized Message Record Partition ---
    total_records: int = 0
    parsed_messages: int = 0
    system_messages: int = 0
    media_messages: int = 0
    deleted_messages: int = 0

    # --- 3. Diagnostic Event Counters ---
    ambiguous_dates: int = 0
    invalid_timestamps: int = 0
    warnings: List[str] = field(default_factory=list)
    diagnostics: List[LineDiagnostic] = field(default_factory=list)


class AnalysisKey:
    """Stable machine-readable identifiers for AnalysisResult dispatch."""

    RELATIONSHIP_STAGE = "relationship_stage"
    INITIATION_BALANCE = "initiation_balance"
    RESPONSE_TIME = "response_time"
    MESSAGE_LENGTH = "message_length"
    QUESTION_PATTERNS = "question_patterns"
    REPETITION_PATTERNS = "repetition_patterns"
    VALIDATION_SEEKING = "validation_seeking"
    DOUBLE_TEXT = "double_text"
    EMOTION_TIMELINE = "emotion_timeline"


@dataclass
class AnalysisResult:
    name: str
    description: str
    findings: Dict[str, Any]
    insight: str
    recommendation: str
    research_evidence: Optional[Dict] = None  # NEW: research-backed evidence
    key: str = ""


@dataclass
class RelationshipStage:
    """Klasifikasi tingkat kesesuaian status hubungan"""

    # Labels deskriptif (bukan kategori diagnostik) — menggambarkan pola komunikasi, bukan status hubungan
    STAGE_LABELS = {
        'dating_casual': 'Pola Komunikasi: Seimbang, Rendah Tekanan, Fase Kenal Awal',
        'dating_exclusive': 'Pola Komunikasi: Seimbang, Konsisten, Progresif',
        'situationship': 'Pola Komunikasi: Ambigu, Asimetris, Validasi Tinggi',
        'committed': 'Pola Komunikasi: Efisien, Toleran Keterlambatan, Validasi Rendah',
        'long_distance': 'Pola Komunikasi: Jarak Jauh (Perlu Konteks Tambahan)',
        'on_off': 'Pola Komunikasi: Siklik, Volatil, Validasi Tinggi Saat Rekonseilasi',
        'undefined': 'Pola Komunikasi: Tidak Jelas / Campuran (Perlu Data Lebih Banyak)'
    }

    stage: str
    confidence: float
    evidence: Dict[str, Any]
    description: str
    communication_implications: List[str]
