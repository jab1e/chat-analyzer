"""Shared core domain models for Chat Analyzer."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class Message:
    timestamp: datetime
    sender: str
    content: str
    raw_line: str
    is_question: bool = False
    word_count: int = 0
    char_count: int = 0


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
