"""Shared core domain models for Chat Analyzer."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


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
    LINGUISTIC_STYLE_MATCHING = "linguistic_style_matching"
    CONFLICT_REPAIR_RATIO = "conflict_repair_ratio"
    RESPONSIVENESS_CLOSENESS = "responsiveness_closeness"
    DEMAND_WITHDRAW_DRY_TEXT = "demand_withdraw_dry_text"
    SHARED_HUMOR_AFFECTION = "shared_humor_affection"


@dataclass(frozen=True)
class VariableDefinition:
    """Metadata describing a selectable scientific analysis variable."""

    key: str
    name: str
    category: str
    description: str
    scientific_basis: str
    citation: str
    doi: str
    default_enabled: bool = True
    focus_conflict_closeness: bool = False


VARIABLE_CATALOG: Tuple[VariableDefinition, ...] = (
    VariableDefinition(
        key=AnalysisKey.CONFLICT_REPAIR_RATIO,
        name="Rasio Afek Positif–Negatif & Perbaikan Konflik",
        category="Konflik & Perbaikan",
        description="Mengukur keseimbangan ekspresi positif vs negatif (benchmark Gottman 5:1 vs 0.8:1), episode konflik, upaya perbaikan (repair attempts), dan pemulihan pascakonflik.",
        scientific_basis="Teori keseimbangan afek dan mekanisme repair/rebound dalam interaksi pasangan.",
        citation="Gottman & Levenson (2004/1999); Meunier & Bumberry (2017); Gottman & Tabares (2017)",
        doi="10.1111/j.1545-5300.1999.00143.x",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.LINGUISTIC_STYLE_MATCHING,
        name="Linguistic Style Matching (Sinkronisasi Gaya Bahasa)",
        category="Keakraban & Sinkronisasi",
        description="Mengukur seberapa selaras penggunaan kata fungsi (kata ganti, preposisi, konjungsi, negasi) antar pasangan sebagai indikator keterlibatan & keakraban psikologis.",
        scientific_basis="Synchrony kata fungsi mencerminkan atensi bersama dan kedekatan relasional.",
        citation="Gonzales, Hancock, & Pennebaker (2010) dalam Ireland & Henderson (2014); Gonzales & Hancock (2011)",
        doi="10.1111/ncmr.12025",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.RESPONSIVENESS_CLOSENESS,
        name="Responsivitas Emosional & Keakraban (Bids & Peak-End)",
        category="Keakraban & Sinkronisasi",
        description="Mengukur keterbukaan diri (self-disclosure/bids), responsivitas pasangan ('turning toward'), serta selisih puncak vs akhir emosi saat konflik.",
        scientific_basis="Model proses keintiman interpersonal & dinamika Peak-End pascakonflik.",
        citation="Sels, Ceulemans, & Kuppens (2018); Reis & Shaver (1988)",
        doi="10.1002/ejsp.2547",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.EMOTION_TIMELINE,
        name="Timeline Emosi & Pergeseran Afek Bulanan",
        category="Konflik & Perbaikan",
        description="Melacak tren ekspresi emosi positif dan negatif per bulan untuk melihat periode hangat vs periode tegang.",
        scientific_basis="Pelacakan longitudinal afek dalam komunikasi termediasi teks.",
        citation="Christensen & Malae (2026); Hampel & Dailey (2010)",
        doi="10.1177/0093650210362678",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.VALIDATION_SEEKING,
        name="Pencarian Validasi & Kepastian Emosional",
        category="Konflik & Perbaikan",
        description="Mendeteksi frekuensi permintaan kepastian/validasi emosional dan ketidakpastian relasional.",
        scientific_basis="Korelasi kecemasan attachment dan kebutuhan kepastian dalam komunikasi teks.",
        citation="Freedman et al. (2020); Riggs (2010)",
        doi="10.3390/ijerph17031116",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.INITIATION_BALANCE,
        name="Keseimbangan Inisiasi Percakapan",
        category="Pola Komunikasi Dasar",
        description="Menghitung siapa yang lebih sering memulai percakapan setelah jeda hening antar sesi.",
        scientific_basis="Asimetri inisiasi mencerminkan dinamika ketertarikan & gaya attachment.",
        citation="Zhang & Zheng (2021)",
        doi="10.1080/0092623x.2020.1869125",
        default_enabled=True,
        focus_conflict_closeness=False,
    ),
    VariableDefinition(
        key=AnalysisKey.RESPONSE_TIME,
        name="Waktu Respons & Variabilitas Balasan",
        category="Pola Komunikasi Dasar",
        description="Menghitung rata-rata, median, dan variabilitas waktu balas antar pasangan.",
        scientific_basis="Ekspektasi latensi respons dan pelanggaran ekspektasi relasional.",
        citation="Coyne et al. (2017); Zhang & Zheng (2021)",
        doi="10.1080/0092623x.2020.1869125",
        default_enabled=True,
        focus_conflict_closeness=False,
    ),
    VariableDefinition(
        key=AnalysisKey.MESSAGE_LENGTH,
        name="Panjang Pesan & Rasio Usaha Menulis",
        category="Pola Komunikasi Dasar",
        description="Membandingkan rata-rata jumlah kata dan karakter per pesan tiap pengirim.",
        scientific_basis="Keseimbangan investasi verbal dalam percakapan diadik.",
        citation="Zhang & Zheng (2021)",
        doi="10.1080/0092623x.2020.1869125",
        default_enabled=False,
        focus_conflict_closeness=False,
    ),
    VariableDefinition(
        key=AnalysisKey.QUESTION_PATTERNS,
        name="Pola Pertanyaan & Tingkat Jawaban",
        category="Pola Komunikasi Dasar",
        description="Mengukur seberapa sering masing-masing pihak bertanya dan seberapa sering pertanyaan dijawab.",
        scientific_basis="Responsivitas percakapan dan indikasi pengabaian/relational aggression.",
        citation="Linder et al. (2002)",
        doi="10.1111/1467-9507.00187",
        default_enabled=False,
        focus_conflict_closeness=False,
    ),
    VariableDefinition(
        key=AnalysisKey.REPETITION_PATTERNS,
        name="Pola Kata/Frasa Berulang",
        category="Pola Komunikasi Dasar",
        description="Menghitung pengulangan frasa kunci (permintaan maaf, kepastian, kelelahan, dll.).",
        scientific_basis="Penanda kognitif-emosional berulang dalam interaksi relasional.",
        citation="Riggs (2010)",
        doi="10.1080/10926770903475968",
        default_enabled=False,
        focus_conflict_closeness=False,
    ),
    VariableDefinition(
        key=AnalysisKey.DOUBLE_TEXT,
        name="Pola Double-Text (Pesan Berturut-turut)",
        category="Pola Komunikasi Dasar",
        description="Mengukur frekuensi pengiriman pesan beruntun sebelum pasangan membalas.",
        scientific_basis="Respons terhadap ketidakkonsistenan balasan dan kecemasan komunikasi.",
        citation="Navarro et al. (2021); Freedman et al. (2020)",
        doi="10.24310/espsiescpsi.v13i2.9960",
        default_enabled=False,
        focus_conflict_closeness=False,
    ),
    VariableDefinition(
        key=AnalysisKey.RELATIONSHIP_STAGE,
        name="Ringkasan Pola Komunikasi Hubungan (Komposit)",
        category="Keakraban & Sinkronisasi",
        description="Menggabungkan metrik dasar untuk menggambarkan profil pola komunikasi secara menyeluruh (deskriptif, bukan diagnosis).",
        scientific_basis="Sintesis indikator ambiguitas, konsistensi, dan validasi relasional.",
        citation="Rathode & Bhad (2023); Christensen & Malae (2026)",
        doi="10.1111/soc4.70260",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.DEMAND_WITHDRAW_DRY_TEXT,
        name="Dry Text & Pola Kejar-Tarik (Demand-Withdraw)",
        category="Konflik & Perbaikan",
        description="Mengukur seberapa sering balasan singkat (dry text) muncul serta momen kejar-tarik saat satu pihak mengejar dan pihak lain menarik diri.",
        scientific_basis="Pola demand-withdraw dalam komunikasi termediasi teks dan kepuasan pasangan.",
        citation="Mosley, Yoshida, & Turner (2025); Pollmann et al. (2020)",
        doi="10.1111/jmft.70053",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
    VariableDefinition(
        key=AnalysisKey.SHARED_HUMOR_AFFECTION,
        name="Humor Bersama & Kehangatan Ringan",
        category="Keakraban & Sinkronisasi",
        description="Mengukur tawa berbalas (shared laughter) serta ekspresi afeksi hangat di sela-sela obrolan harian.",
        scientific_basis="Meta-analisis humor positif bersama dan affectionate texting dalam hubungan romantis.",
        citation="Hall (2017); Coyne et al. (2011)",
        doi="10.1111/pere.12183",
        default_enabled=True,
        focus_conflict_closeness=True,
    ),
)


@dataclass(frozen=True)
class ContextMessageRef:
    """Bounded contextual message reference attached to an evidence item."""

    message_index: int
    message_id: str
    line_number: int
    end_line_number: int
    timestamp: str
    sender: str
    message_type: str
    snippet: Optional[str]
    relative_offset: int
    position: str = "before"
    episode_id: Optional[str] = None
    turn_id: Optional[str] = None
    has_content_snippet: bool = False
    provenance_complete: bool = True


@dataclass(frozen=True)
class StageDriverProvenance:
    """Driver-level provenance record for composite relationship stage metrics."""

    driver_key: str
    provenance_status: str
    used_in_stage_scoring: bool
    candidate_count: int
    returned_count: int
    metric_value_summary: str
    note: str


@dataclass(frozen=True)
class EvidenceRef:
    """Traceable reference linking an analytical finding back to source messages."""

    evidence_id: str
    analysis_key: str
    unit_type: str
    evidence_subtype: str
    attribution_scope: str
    evidence_role: str
    reason: str
    rule_detail: str
    index_scope: str
    message_index: int
    message_indices: Tuple[int, ...]
    message_id: str
    message_ids: Tuple[str, ...]
    line_number: int
    end_line_number: int
    timestamp: str
    end_timestamp: str
    timezone_aware: bool
    tz_note: str
    message_type: str
    sender: str
    participants: Tuple[str, ...]
    turn_id: Optional[str] = None
    episode_id: Optional[str] = None
    snippet: Optional[str] = None
    has_content_snippet: bool = False
    context_before: Tuple[ContextMessageRef, ...] = ()
    context_between: Tuple[ContextMessageRef, ...] = ()
    context_after: Tuple[ContextMessageRef, ...] = ()
    intervening_total_count: int = 0
    intervening_context_truncated: bool = False
    skipped_system_between_count: int = 0
    provenance_complete: bool = True
    rank_score: float = 0.0


@dataclass(frozen=True)
class EvidenceSummary:
    """Coverage, provenance, and boundedness summary for one analysis output."""

    analysis_key: str
    evidence_role: str
    total_evaluated_units: int
    total_candidate_count: int
    non_candidate_count: Optional[int]
    returned_count: int
    is_truncated: bool
    coverage_ratio: Optional[float]
    coverage_status: str
    untraced_metric_count: int
    anomaly_candidate_count: int
    counterexample_count: Optional[int]
    counterexample_semantics: Optional[str]
    sufficiency_status: str
    evidence_available: bool
    unavailable_reason: Optional[str]
    index_scope: str
    snippet_policy: str
    provenance_note: str
    provenance_complete_count: int
    provenance_incomplete_count: int
    driver_coverage: Optional[Tuple[StageDriverProvenance, ...]] = None
    distinct_scoring_direct_driver_count: Optional[int] = None
    returned_scoring_direct_driver_count: Optional[int] = None
    subgroup_counts: Optional[Tuple[Tuple[str, int], ...]] = None
    returned_subgroup_counts: Optional[Tuple[Tuple[str, int], ...]] = None
    classification_status: Optional[str] = None


@dataclass
class AnalysisResult:
    name: str
    description: str
    findings: Dict[str, Any]
    insight: str
    recommendation: str
    research_evidence: Optional[Dict] = None  # NEW: research-backed evidence
    key: str = ""
    evidence_refs: List[EvidenceRef] = field(default_factory=list)
    evidence_summary: Optional[EvidenceSummary] = None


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
