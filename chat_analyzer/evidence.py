"""Evidence retrieval, provenance indexing, PII redaction, and resolver integrity for Chat Analyzer."""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from datetime import datetime
import re
import unicodedata
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

from .models import (
    AnalysisKey,
    AnalysisResult,
    ContextMessageRef,
    EvidenceRef,
    EvidenceSummary,
    Message,
    MessageType,
    StageDriverProvenance,
)

if TYPE_CHECKING:
    from .analysis.segmentation import SegmentationConfig, SegmentationResult


# ---------------------------------------------------------------------------
# Closed vocabularies & canonical schema table (T-008 Sections 7 & 8)
# ---------------------------------------------------------------------------

ANALYSIS_KEYS: FrozenSet[str] = frozenset(
    {
        AnalysisKey.INITIATION_BALANCE,
        AnalysisKey.RESPONSE_TIME,
        AnalysisKey.MESSAGE_LENGTH,
        AnalysisKey.QUESTION_PATTERNS,
        AnalysisKey.REPETITION_PATTERNS,
        AnalysisKey.VALIDATION_SEEKING,
        AnalysisKey.DOUBLE_TEXT,
        AnalysisKey.EMOTION_TIMELINE,
        AnalysisKey.RELATIONSHIP_STAGE,
    }
)

UNIT_TYPES: FrozenSet[str] = frozenset(
    {"message", "message_pair", "message_sequence", "episode_opening"}
)

ATTRIBUTION_SCOPES: FrozenSet[str] = frozenset({"participant", "conversation"})

RECOGNIZED_PARSER_TZ_NOTES: FrozenSet[str] = frozenset(
    {"naive_local_assumed", "explicit_utc", "explicit_offset"}
)

FALLBACK_TZ_NOTES: FrozenSet[str] = frozenset(
    {"unspecified_tz_metadata", "inconsistent_tz_metadata", "unrecognized_tz_metadata"}
)

ALL_VALID_TZ_NOTES: FrozenSet[str] = RECOGNIZED_PARSER_TZ_NOTES | FALLBACK_TZ_NOTES

SCORING_DIRECT_DRIVER_ORDER: Tuple[str, ...] = (
    "validation_3pattern",
    "double_text_non_trailing",
    "response_asymmetry_pair",
    "duration_span",
)

STAGE_DRIVER_ORDER: Tuple[str, ...] = (
    "duration_span",
    "response_asymmetry_pair",
    "double_text_non_trailing",
    "validation_3pattern",
    "initiation_episode_opening",
    "message_volume_ratio",
    "sentiment_lexical_polarity",
)


@dataclass(frozen=True)
class SubtypeSpec:
    """Canonical specification for one supported (analysis_key, evidence_subtype) pair."""

    analysis_key: str
    evidence_subtype: str
    allowed_unit_types: FrozenSet[str]
    anchor_position: int
    attribution_scope: str
    evidence_role: str


CANONICAL_SUBTYPE_SPECS: Dict[Tuple[str, str], SubtypeSpec] = {
    (AnalysisKey.INITIATION_BALANCE, "gap_observed_episode_opening"): SubtypeSpec(
        analysis_key=AnalysisKey.INITIATION_BALANCE,
        evidence_subtype="gap_observed_episode_opening",
        allowed_unit_types=frozenset({"episode_opening"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.RESPONSE_TIME, "response_pair"): SubtypeSpec(
        analysis_key=AnalysisKey.RESPONSE_TIME,
        evidence_subtype="response_pair",
        allowed_unit_types=frozenset({"message_pair"}),
        anchor_position=1,
        attribution_scope="participant",
        evidence_role="extreme_delay_distribution_sample",
    ),
    (AnalysisKey.MESSAGE_LENGTH, "long_message"): SubtypeSpec(
        analysis_key=AnalysisKey.MESSAGE_LENGTH,
        evidence_subtype="long_message",
        allowed_unit_types=frozenset({"message"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="illustrative_distribution_example",
    ),
    (AnalysisKey.QUESTION_PATTERNS, "unanswered_question"): SubtypeSpec(
        analysis_key=AnalysisKey.QUESTION_PATTERNS,
        evidence_subtype="unanswered_question",
        allowed_unit_types=frozenset({"message"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.QUESTION_PATTERNS, "answered_question_pair"): SubtypeSpec(
        analysis_key=AnalysisKey.QUESTION_PATTERNS,
        evidence_subtype="answered_question_pair",
        allowed_unit_types=frozenset({"message_pair"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.REPETITION_PATTERNS, "repetition_keyword_message"): SubtypeSpec(
        analysis_key=AnalysisKey.REPETITION_PATTERNS,
        evidence_subtype="repetition_keyword_message",
        allowed_unit_types=frozenset({"message"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.VALIDATION_SEEKING, "validation_pattern_message"): SubtypeSpec(
        analysis_key=AnalysisKey.VALIDATION_SEEKING,
        evidence_subtype="validation_pattern_message",
        allowed_unit_types=frozenset({"message"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.DOUBLE_TEXT, "double_text_run"): SubtypeSpec(
        analysis_key=AnalysisKey.DOUBLE_TEXT,
        evidence_subtype="double_text_run",
        allowed_unit_types=frozenset({"message_sequence"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.EMOTION_TIMELINE, "lexical_signal_message"): SubtypeSpec(
        analysis_key=AnalysisKey.EMOTION_TIMELINE,
        evidence_subtype="lexical_signal_message",
        allowed_unit_types=frozenset({"message"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="direct_enumerative_support",
    ),
    (AnalysisKey.RELATIONSHIP_STAGE, "duration_span"): SubtypeSpec(
        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
        evidence_subtype="duration_span",
        allowed_unit_types=frozenset({"message_pair", "message"}),
        anchor_position=0,
        attribution_scope="conversation",
        evidence_role="composite_heuristic_driver_support",
    ),
    (AnalysisKey.RELATIONSHIP_STAGE, "response_asymmetry_pair"): SubtypeSpec(
        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
        evidence_subtype="response_asymmetry_pair",
        allowed_unit_types=frozenset({"message_pair"}),
        anchor_position=1,
        attribution_scope="participant",
        evidence_role="composite_heuristic_driver_support",
    ),
    (AnalysisKey.RELATIONSHIP_STAGE, "double_text_non_trailing"): SubtypeSpec(
        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
        evidence_subtype="double_text_non_trailing",
        allowed_unit_types=frozenset({"message_sequence"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="composite_heuristic_driver_support",
    ),
    (AnalysisKey.RELATIONSHIP_STAGE, "validation_3pattern"): SubtypeSpec(
        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
        evidence_subtype="validation_3pattern",
        allowed_unit_types=frozenset({"message"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="composite_heuristic_driver_support",
    ),
    (AnalysisKey.RELATIONSHIP_STAGE, "initiation_episode_opening"): SubtypeSpec(
        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
        evidence_subtype="initiation_episode_opening",
        allowed_unit_types=frozenset({"episode_opening"}),
        anchor_position=0,
        attribution_scope="participant",
        evidence_role="composite_heuristic_driver_support",
    ),
}

ANALYSIS_ROLE_MAP: Dict[str, str] = {
    AnalysisKey.INITIATION_BALANCE: "direct_enumerative_support",
    AnalysisKey.RESPONSE_TIME: "extreme_delay_distribution_sample",
    AnalysisKey.MESSAGE_LENGTH: "illustrative_distribution_example",
    AnalysisKey.QUESTION_PATTERNS: "direct_enumerative_support",
    AnalysisKey.REPETITION_PATTERNS: "direct_enumerative_support",
    AnalysisKey.VALIDATION_SEEKING: "direct_enumerative_support",
    AnalysisKey.DOUBLE_TEXT: "direct_enumerative_support",
    AnalysisKey.EMOTION_TIMELINE: "direct_enumerative_support",
    AnalysisKey.RELATIONSHIP_STAGE: "composite_heuristic_driver_support",
}


# ---------------------------------------------------------------------------
# Independent metric-parity constants & helpers (no .analysis top-level import)
# ---------------------------------------------------------------------------

MIN_MONTHLY_MESSAGES: int = 5

VALIDATION_PATTERN_STRINGS: Tuple[str, ...] = (
    r"(sayang|cinta|love).*?(kan\?|yah\?|right\?)",
    r"(kamu|you).*?(sayang|cinta|love).*?(aku|me|saya)",
    r"(benar|betul|ya).*?(kan|yah|right)\?",
    r"(janji|promise).*?(tidak|not).*?(pergi|leave|putus)",
    r"(percaya|trust).*?(aku|me|saya)",
    r"(penting|importan).*?(bagi|for).*?(aku|me|saya)",
)

CLASSIFIER_VALIDATION_PATTERN_STRINGS: Tuple[str, ...] = (
    r"(sayang|cinta|love).*?(kan\?|yah\?|right\?)",
    r"(kamu|you).*?(sayang|cinta|love).*?(aku|me|saya)",
    r"(benar|betul|ya).*?(kan|yah|right)\?",
)

_COMPILED_VALIDATION_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(pat, re.IGNORECASE) for pat in VALIDATION_PATTERN_STRINGS
)

_COMPILED_CLASSIFIER_VALIDATION_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(pat, re.IGNORECASE) for pat in CLASSIFIER_VALIDATION_PATTERN_STRINGS
)

REPETITION_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "maaf": ("maaf", "maap", "sorry"),
    "ya_udah": ("ya udah", "yaudah", "yah udah", "ok deh", "oke deh"),
    "kamu_sibuk": ("kamu sibuk", "sibuk ya", "lagi sibuk", "bz ya"),
    "validasi_cinta": ("sayang kan", "cinta kan", "mencintaiku", "sayangku", "love you"),
    "nanya_kabar": ("kabar?", "apa kabar", "gimana kabar", "how are you"),
    "nanya_makan": ("udah makan", "makan belum", "makan apa", "dah makan"),
    "pergi": ("pergi dulu", "gue pergi", "aku pergi", "bye", "dadah"),
    "tidak_tahu": ("ga tau", "gatau", "idk", "i don't know"),
    "biasa_aja": ("biasa aja", "biasa saja", "nothing special", "biasa doang"),
}

_ZERO_WIDTH_FORMAT_RE = re.compile(r"[\u200b\u200c\u200d\u200e\u200f\ufeff]")
_UNICODE_SPACE_RE = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")

_POSITIVE_LEXICAL_PATTERNS: Tuple[str, ...] = (
    r"terima\s+kasih",
    r"senang",
    r"bahagia",
    r"syukur",
    r"cinta",
    r"sayang",
    r"love",
    r"happy",
    r"great",
    r"good",
    r"mantap",
    r"keren",
    r"bagus",
    r"hebat",
    r"makasih",
    r"thanks",
    r"senyum",
    r"tawa",
    r"ha(?:ha)+h?",
    r"wk(?:wk)+w?k?",
)

_NEGATIVE_LEXICAL_PATTERNS: Tuple[str, ...] = (
    r"sedih",
    r"kecewa",
    r"marah",
    r"sakit",
    r"pusing",
    r"stress",
    r"capek",
    r"lelah",
    r"bosan",
    r"jenuh",
    r"benci",
    r"munyak",
    r"tolol",
    r"bodoh",
    r"goblok",
    r"anjing",
    r"bangsat",
    r"fuck",
    r"shit",
    r"damn",
)

_POS_LEXICAL_RE = re.compile(
    rf"(?<!\w)(?:{'|'.join(_POSITIVE_LEXICAL_PATTERNS)})(?!\w)",
    re.IGNORECASE,
)
_NEG_LEXICAL_RE = re.compile(
    rf"(?<!\w)(?:{'|'.join(_NEGATIVE_LEXICAL_PATTERNS)})(?!\w)",
    re.IGNORECASE,
)
_POS_EMOJI_RE = re.compile(r"(?:\u2764\ufe0f?|😊|😍|🥰|😘)")
_NEG_EMOJI_RE = re.compile(r"(?:😭|😢|😡|😤|💔|😞|😔)")

_NEGATION_WORDS: FrozenSet[str] = frozenset(
    {
        "tidak", "tak", "ga", "gak", "nggak", "enggak", "tdk",
        "bukan", "jangan", "kurang", "belum",
        "not", "no", "never",
        "don't", "dont", "didn't", "didnt",
        "isn't", "isnt", "wasn't", "wasnt",
        "won't", "wont",
    }
)

_CLAUSE_SPLIT_RE = re.compile(r"[.!?,;:\n]+")
_WORD_TOKEN_RE = re.compile(r"[\w']+")

_CLASSIFIER_POS_WORDS: Tuple[str, ...] = (
    "senang", "bahagia", "syukur", "cinta", "sayang", "love", "happy",
    "great", "good", "mantap", "keren", "bagus", "hebat", "terima kasih",
    "makasih", "thanks", "senyum", "tawa", "haha", "wkwk",
    "😊", "😍", "❤️", "🥰", "😘",
)
_CLASSIFIER_NEG_WORDS: Tuple[str, ...] = (
    "sedih", "kecewa", "marah", "sakit", "pusing", "stress", "capek",
    "lelah", "bosan", "jenuh", "benci", "munyak", "tolol", "bodoh",
    "goblok", "anjing", "bangsat", "fuck", "shit", "damn",
    "😭", "😢", "😡", "😤", "💔", "😞", "😔",
)


def _is_actually_aware(ts: datetime) -> bool:
    """Derive actual timezone awareness directly from a datetime instance."""
    return ts.tzinfo is not None and ts.utcoffset() is not None


def _compute_compatible_delta(ts_prev: datetime, ts_curr: datetime) -> Optional[float]:
    """Compute (ts_curr - ts_prev).total_seconds() iff awareness matches; else None."""
    if _is_actually_aware(ts_prev) != _is_actually_aware(ts_curr):
        return None
    return (ts_curr - ts_prev).total_seconds()


def _validate_wellformed_datetime(ts: Any) -> datetime:
    """Validate ts is a datetime without partial tzinfo (tzinfo set but utcoffset is None)."""
    if not isinstance(ts, datetime):
        raise ValueError(f"Expected datetime instance, got {type(ts).__name__}")
    if ts.tzinfo is not None and ts.utcoffset() is None:
        raise ValueError("Malformed partial tzinfo: utcoffset() returned None")
    return ts


def _resolve_anchor_tz_metadata(anchor: Message) -> Tuple[bool, str]:
    """Normalize anchor (timezone_aware, tz_note) into the closed vocabulary without mutation."""
    ts = _validate_wellformed_datetime(anchor.timestamp)
    actual_aware = _is_actually_aware(ts)
    offset_sec: Optional[float] = None
    if actual_aware:
        offset = ts.utcoffset()
        assert offset is not None
        offset_sec = offset.total_seconds()

    if type(anchor.timezone_aware) is not bool or anchor.timezone_aware != actual_aware:
        return actual_aware, "inconsistent_tz_metadata"

    if not isinstance(anchor.tz_note, str) or anchor.tz_note.strip() == "":
        return actual_aware, "unspecified_tz_metadata"

    if anchor.tz_note not in RECOGNIZED_PARSER_TZ_NOTES:
        return actual_aware, "unrecognized_tz_metadata"

    if not actual_aware and anchor.tz_note in ("explicit_utc", "explicit_offset"):
        return actual_aware, "inconsistent_tz_metadata"
    if actual_aware and anchor.tz_note == "naive_local_assumed":
        return actual_aware, "inconsistent_tz_metadata"
    if anchor.tz_note == "explicit_utc" and offset_sec != 0:
        return actual_aware, "inconsistent_tz_metadata"
    if anchor.tz_note == "explicit_offset" and offset_sec == 0:
        return actual_aware, "inconsistent_tz_metadata"

    return actual_aware, anchor.tz_note


def _normalize_text_for_lexicon(text: str) -> str:
    """Strip zero-width marks (preserving U+FE0F) and normalize Unicode spaces."""
    cleaned = _ZERO_WIDTH_FORMAT_RE.sub("", text)
    return _UNICODE_SPACE_RE.sub(" ", cleaned)


def _count_unnegated_lexical_matches(normalized_text: str, pattern: re.Pattern[str]) -> int:
    """Count lexical hits not negated within 1-2 preceding tokens in the same clause."""
    count = 0
    for match in pattern.finditer(normalized_text):
        clause = _CLAUSE_SPLIT_RE.split(normalized_text[: match.start()])[-1]
        tokens = _WORD_TOKEN_RE.findall(clause.lower())
        if any(tok in _NEGATION_WORDS for tok in tokens[-2:]):
            continue
        count += 1
    return count


def _extract_lexical_signals(text: str) -> Tuple[int, int]:
    """Return (pos_hits, neg_hits) matching ChatAnalyzer lexical polarity logic."""
    normalized = _normalize_text_for_lexicon(text)
    pos_hits = (
        _count_unnegated_lexical_matches(normalized, _POS_LEXICAL_RE)
        + len(_POS_EMOJI_RE.findall(normalized))
    )
    neg_hits = (
        _count_unnegated_lexical_matches(normalized, _NEG_LEXICAL_RE)
        + len(_NEG_EMOJI_RE.findall(normalized))
    )
    return pos_hits, neg_hits


def _validate_injected_inputs(
    messages: Sequence[Message],
    all_messages: Optional[Sequence[Message]],
    segmentation_config: Optional[SegmentationConfig],
    segmentation_result: SegmentationResult,
) -> Tuple[SegmentationResult, str]:
    """Validate injected segmentation_result without importing .analysis modules."""
    if all_messages is not None:
        text_projection = [m for m in all_messages if m.message_type == MessageType.TEXT]
        if len(text_projection) != len(messages) or any(
            a != b for a, b in zip(text_projection, messages)
        ):
            raise ValueError(
                "all_messages TEXT projection does not match messages in length, order, and Message equality."
            )
        seg_input: Sequence[Message] = all_messages
        scope = "all_messages"
    else:
        seg_input = messages
        scope = "messages_argument_only"

    if segmentation_config is not None and segmentation_result.config != segmentation_config:
        raise ValueError(
            "Injected segmentation_result.config does not match provided segmentation_config."
        )
    if segmentation_result.total_input_messages != len(seg_input):
        raise ValueError(
            f"Injected segmentation_result.total_input_messages ({segmentation_result.total_input_messages}) "
            f"does not match segmentation input length ({len(seg_input)})."
        )
    for ep in segmentation_result.episodes:
        if len(ep.activity_message_indices) != len(ep.activity_message_ids):
            raise ValueError(
                f"Episode {ep.episode_id} has mismatched activity_message_indices "
                f"({len(ep.activity_message_indices)}) and activity_message_ids "
                f"({len(ep.activity_message_ids)})."
            )
        for idx, mid in zip(ep.activity_message_indices, ep.activity_message_ids):
            if not (0 <= idx < len(seg_input)):
                raise ValueError(
                    f"Episode {ep.episode_id} activity index {idx} is out of bounds "
                    f"for input length {len(seg_input)}."
                )
            if seg_input[idx].message_id != mid:
                raise ValueError(
                    f"Episode {ep.episode_id} activity message_id at index {idx} does not match input."
                )
    for turn in segmentation_result.turns:
        if len(turn.message_indices) != len(turn.message_ids):
            raise ValueError(
                f"Turn {turn.turn_id} has mismatched message_indices and message_ids."
            )
        for idx, mid in zip(turn.message_indices, turn.message_ids):
            if not (0 <= idx < len(seg_input)):
                raise ValueError(
                    f"Turn {turn.turn_id} index {idx} is out of bounds for input length {len(seg_input)}."
                )
            if seg_input[idx].message_id != mid:
                raise ValueError(
                    f"Turn {turn.turn_id} message_id at index {idx} does not match input."
                )

    return segmentation_result, scope


# ---------------------------------------------------------------------------
# Configuration & Privacy / PII Sanitization
# ---------------------------------------------------------------------------

_SANITIZE_STRIP_RE = re.compile(r"[\ufeff\u200b\u200c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_COLLAPSE_WS_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?<!\[)(?<!\w)(?:\+?\d[\d\s\-().]{6,}\d)(?!\w)")
_MENTION_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_.\-]+")
_REDACTED_SPAN_RE = re.compile(r"\[REDACTED_[A-Z0-9_]+\]")
_PROTECTED_PLACEHOLDER_RE = re.compile(
    r"\[(?:REDACTED_[A-Z0-9_]+|MEDIA:[^\]]+|DELETED_MESSAGE|SYSTEM_EVENT)\]"
)
_WORD_CHAR_RE = re.compile(r"\w")
_URL_TRAILING_PUNCT = frozenset(".,;:!?)]}\"'")


def _normalize_anonymization_entries(raw: Any) -> Tuple[Tuple[str, str], ...]:
    """Validate, NFC+casefold deduplicate/check collisions, and sort longest-first."""
    if raw is None:
        return ()
    if isinstance(raw, (str, bytes)):
        raise ValueError("anonymization_map must be a mapping or iterable of (key, value) pairs")
    if isinstance(raw, Mapping):
        pairs = raw.items()
    elif isinstance(raw, Iterable):
        pairs = raw
    else:
        raise ValueError("anonymization_map must be a mapping or iterable of (key, value) pairs")

    by_folded: Dict[str, Tuple[str, str]] = {}
    for entry in pairs:
        if not isinstance(entry, (tuple, list)) or len(entry) != 2:
            raise ValueError("Each anonymization_map entry must be a 2-tuple (key, replacement)")
        key, replacement = entry
        if not isinstance(key, str) or not isinstance(replacement, str):
            raise ValueError("anonymization_map keys and replacements must be strings")
        if key.strip() == "" or replacement.strip() == "":
            raise ValueError("anonymization_map keys and replacements must be non-empty")

        nfc_key = unicodedata.normalize("NFC", key)
        folded_key = nfc_key.casefold()
        if folded_key in by_folded:
            prev_nfc, prev_label = by_folded[folded_key]
            if prev_label != replacement:
                raise ValueError(
                    f"anonymization_map folded key collision for {key!r}: "
                    f"{prev_label!r} vs {replacement!r}"
                )
            if nfc_key < prev_nfc:
                by_folded[folded_key] = (nfc_key, prev_label)
        else:
            by_folded[folded_key] = (nfc_key, replacement)

    ordered = sorted(
        by_folded.items(),
        key=lambda item: (-len(item[0]), item[0], item[1][0]),
    )
    return tuple((item[1][0], item[1][1]) for item in ordered)


def _compile_anonymization_patterns(
    normalized_entries: Tuple[Tuple[str, str], ...],
) -> Tuple[Tuple[str, re.Pattern[str], str], ...]:
    """Compile literal casefolded patterns sorted longest-first for Step 7 matching."""
    compiled: List[Tuple[str, re.Pattern[str], str]] = []
    for nfc_key, label in normalized_entries:
        folded_key = unicodedata.normalize("NFC", nfc_key).casefold()
        compiled.append((folded_key, re.compile(re.escape(folded_key)), label))
    compiled.sort(key=lambda entry: (-len(entry[0]), entry[0]))
    return tuple(compiled)


@dataclass(frozen=True)
class EvidenceConfig:
    """Validated privacy, context-window, and bounded-selection configuration."""

    enabled: bool = True
    max_refs_per_analysis: int = 10
    context_before: int = 1
    context_after: int = 1
    max_context_between: int = 10
    max_snippet_chars: int = 120
    respect_episode_boundaries: bool = True
    include_system_in_context: bool = False
    min_pattern_threshold: int = 5
    snippet_mode: str = "none"
    redact_legacy_findings_previews: bool = True
    anonymization_map: Tuple[Tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        bool_fields = (
            ("enabled", self.enabled),
            ("respect_episode_boundaries", self.respect_episode_boundaries),
            ("include_system_in_context", self.include_system_in_context),
            ("redact_legacy_findings_previews", self.redact_legacy_findings_previews),
        )
        for name, val in bool_fields:
            if type(val) is not bool:
                raise ValueError(f"{name} must be a strict bool, got {type(val).__name__}")

        int_bounds = (
            ("max_refs_per_analysis", self.max_refs_per_analysis, 0),
            ("context_before", self.context_before, 0),
            ("context_after", self.context_after, 0),
            ("max_context_between", self.max_context_between, 0),
            ("max_snippet_chars", self.max_snippet_chars, 12),
            ("min_pattern_threshold", self.min_pattern_threshold, 2),
        )
        for name, val, minimum in int_bounds:
            if isinstance(val, bool) or not isinstance(val, int):
                raise ValueError(f"{name} must be an int (not bool), got {type(val).__name__}")
            if val < minimum:
                raise ValueError(f"{name} must be >= {minimum}, got {val}")

        if not isinstance(self.snippet_mode, str) or self.snippet_mode not in (
            "none",
            "redacted_bounded",
        ):
            raise ValueError(
                f"snippet_mode must be 'none' or 'redacted_bounded', got {self.snippet_mode!r}"
            )

        normalized_map = _normalize_anonymization_entries(self.anonymization_map)
        object.__setattr__(self, "anonymization_map", normalized_map)


def _is_cluster_extender(ch: str) -> bool:
    """Return True for combining marks, variation selectors, Fitzpatrick tones, or ZWJ."""
    if ch == "\u200d":
        return True
    if unicodedata.combining(ch) > 0:
        return True
    if unicodedata.category(ch) in ("Mn", "Mc", "Me"):
        return True
    if "\ufe00" <= ch <= "\ufe0f":
        return True
    if "\U000e0100" <= ch <= "\U000e01ef":
        return True
    if "\U0001f3fb" <= ch <= "\U0001f3ff":
        return True
    return False


def _truncate_unicode_safe(sanitized: str, max_chars: int) -> str:
    """Truncate sanitized string cleanly without splitting placeholders or modifier sequences."""
    if len(sanitized) <= max_chars:
        return sanitized
    if max_chars <= 3:
        return "." * max(0, max_chars)

    cut = max_chars - 3
    placeholder_spans = [m.span() for m in _PROTECTED_PLACEHOLDER_RE.finditer(sanitized)]

    while cut > 0:
        moved = False
        if cut < len(sanitized) and _is_cluster_extender(sanitized[cut]):
            while cut > 0 and _is_cluster_extender(sanitized[cut - 1]):
                cut -= 1
            if cut > 0:
                cut -= 1
            moved = True
            continue
        if sanitized[cut - 1] == "\u200d":
            while cut > 0 and sanitized[cut - 1] == "\u200d":
                cut -= 1
                while cut > 0 and _is_cluster_extender(sanitized[cut - 1]):
                    cut -= 1
                if cut > 0:
                    cut -= 1
            moved = True
            continue
        if cut < len(sanitized) and sanitized[cut - 1] == "\\" and sanitized[cut] == "|":
            cut -= 1
            moved = True
            continue
        for p_start, p_end in placeholder_spans:
            if p_start < cut < p_end:
                cut = p_start
                moved = True
                break
        if not moved:
            break

    prefix = sanitized[:cut].rstrip(" ") if cut > 0 else ""
    return f"{prefix}..."


def _overlaps_protected(start: int, end: int, spans: Sequence[Tuple[int, int]]) -> bool:
    for p_start, p_end in spans:
        if start < p_end and p_start < end:
            return True
    return False


def _apply_anonymization_map(
    text: str,
    compiled_anon: Tuple[Tuple[str, re.Pattern[str], str], ...],
) -> str:
    """Left-to-right non-rescanning NFC + casefold replacement respecting segment & word boundaries."""
    if not compiled_anon or not text:
        return text

    protected_spans = [m.span() for m in _REDACTED_SPAN_RE.finditer(text)]
    folded_chars: List[str] = []
    fold_to_orig: List[int] = []
    is_seg_start: List[bool] = []
    orig_cf_lens: List[int] = []

    for orig_idx, ch in enumerate(text):
        cf = ch.casefold()
        orig_cf_lens.append(len(cf))
        for sub_idx, cf_ch in enumerate(cf):
            folded_chars.append(cf_ch)
            fold_to_orig.append(orig_idx)
            is_seg_start.append(sub_idx == 0)

    folded = "".join(folded_chars)
    f_len = len(folded)
    is_seg_end = [True if idx == f_len else is_seg_start[idx] for idx in range(f_len + 1)]

    out: List[str] = []
    orig_cursor = 0
    f_pos = 0
    n_orig = len(text)

    while orig_cursor < n_orig:
        matched = False
        if f_pos < f_len and is_seg_start[f_pos]:
            for _folded_key, pattern, label in compiled_anon:
                m = pattern.match(folded, f_pos)
                if m is None:
                    continue
                f_end = m.end()
                if f_end > f_len or not is_seg_end[f_end]:
                    continue
                orig_start = fold_to_orig[f_pos]
                orig_end = fold_to_orig[f_end - 1] + 1
                left_ok = orig_start == 0 or _WORD_CHAR_RE.match(text[orig_start - 1]) is None
                right_ok = orig_end == n_orig or _WORD_CHAR_RE.match(text[orig_end]) is None
                if not (left_ok and right_ok):
                    continue
                if _overlaps_protected(orig_start, orig_end, protected_spans):
                    continue
                out.append(label)
                orig_cursor = orig_end
                f_pos = f_end
                matched = True
                break
        if not matched:
            out.append(text[orig_cursor])
            f_pos += orig_cf_lens[orig_cursor]
            orig_cursor += 1

    return "".join(out)


def _sanitize_text_steps_2_to_7(
    text: str,
    *,
    max_chars: int,
    compiled_anon: Tuple[Tuple[str, re.Pattern[str], str], ...],
) -> str:
    """Execute Section 14.2 Steps 2-7 on a full string before truncation."""
    cleaned = _SANITIZE_STRIP_RE.sub("", text)
    cleaned = _COLLAPSE_WS_RE.sub(" ", cleaned).strip()
    cleaned = unicodedata.normalize("NFC", cleaned)

    # Step 3: URLs first
    def _replace_url(match: re.Match[str]) -> str:
        raw = match.group(0)
        trimmed = raw
        tail_chars: List[str] = []
        while trimmed and trimmed[-1] in _URL_TRAILING_PUNCT:
            tail_chars.append(trimmed[-1])
            trimmed = trimmed[:-1]
        if not trimmed:
            return raw
        return "[REDACTED_URL]" + "".join(reversed(tail_chars))

    cleaned = _URL_RE.sub(_replace_url, cleaned)

    # Step 4: Emails second (skipping protected spans)
    protected = [m.span() for m in _REDACTED_SPAN_RE.finditer(cleaned)]

    def _replace_email(match: re.Match[str]) -> str:
        if _overlaps_protected(match.start(), match.end(), protected):
            return match.group(0)
        return "[REDACTED_EMAIL]"

    cleaned = _EMAIL_RE.sub(_replace_email, cleaned)

    # Step 5: Phone numbers (8-15 digits, skipping protected spans)
    protected = [m.span() for m in _REDACTED_SPAN_RE.finditer(cleaned)]

    def _replace_phone(match: re.Match[str]) -> str:
        if _overlaps_protected(match.start(), match.end(), protected):
            return match.group(0)
        digit_count = sum(1 for ch in match.group(0) if ch.isdigit())
        if not (8 <= digit_count <= 15):
            return match.group(0)
        return "[REDACTED_PHONE]"

    cleaned = _PHONE_RE.sub(_replace_phone, cleaned)

    # Step 6: @mentions (skipping protected spans)
    protected = [m.span() for m in _REDACTED_SPAN_RE.finditer(cleaned)]

    def _replace_mention(match: re.Match[str]) -> str:
        if _overlaps_protected(match.start(), match.end(), protected):
            return match.group(0)
        return "[REDACTED_MENTION]"

    cleaned = _MENTION_RE.sub(_replace_mention, cleaned)

    # Step 7: NFC + casefold anonymization_map + escape pipes + Unicode-safe truncation
    if compiled_anon:
        cleaned = _apply_anonymization_map(cleaned, compiled_anon)
    cleaned = cleaned.replace("|", "\\|")
    return _truncate_unicode_safe(cleaned, max_chars)


def sanitize_text_for_preview(
    text: str,
    *,
    max_chars: int,
    config: Optional[EvidenceConfig] = None,
    compiled_anon: Optional[Tuple[Tuple[str, re.Pattern[str], str], ...]] = None,
) -> str:
    """Sanitize complete text via ordered Steps 2-7 prior to bounded legacy/snippet truncation."""
    if compiled_anon is None:
        eff_cfg = config if config is not None else EvidenceConfig()
        compiled_anon = _compile_anonymization_patterns(eff_cfg.anonymization_map)
    return _sanitize_text_steps_2_to_7(text, max_chars=max_chars, compiled_anon=compiled_anon)


def _format_message_snippet(
    msg: Message,
    *,
    config: EvidenceConfig,
    compiled_anon: Tuple[Tuple[str, re.Pattern[str], str], ...],
    force_none: bool = False,
) -> Optional[str]:
    """Return content-minimized or redacted/bounded snippet for one Message."""
    if force_none or config.snippet_mode == "none":
        return None
    if msg.message_type == MessageType.MEDIA:
        mtype = (msg.media_type or "media").strip() or "media"
        raw_placeholder = f"[MEDIA:{mtype.replace('|', '_')}]"
        return _truncate_unicode_safe(raw_placeholder, config.max_snippet_chars)
    if msg.message_type == MessageType.DELETED:
        return _truncate_unicode_safe("[DELETED_MESSAGE]", config.max_snippet_chars)
    if msg.message_type == MessageType.SYSTEM:
        return _truncate_unicode_safe("[SYSTEM_EVENT]", config.max_snippet_chars)
    return _sanitize_text_steps_2_to_7(
        msg.content,
        max_chars=config.max_snippet_chars,
        compiled_anon=compiled_anon,
    )


# ---------------------------------------------------------------------------
# Deterministic ID & internal candidate representation
# ---------------------------------------------------------------------------


def _build_evidence_id(
    analysis_key: str,
    index_scope: str,
    unit_type: str,
    evidence_subtype: str,
    message_indices: Tuple[int, ...],
) -> str:
    """Build deterministic content-independent identifier."""
    indices_part = "-".join(str(idx) for idx in message_indices)
    return f"{analysis_key}:{index_scope}:{unit_type}:{evidence_subtype}:{indices_part}"


@dataclass(frozen=True)
class _CandidateSpec:
    """Internal pre-selection candidate before ContextMessageRef materialization."""

    analysis_key: str
    unit_type: str
    evidence_subtype: str
    attribution_scope: str
    evidence_role: str
    message_indices: Tuple[int, ...]
    anchor_position: int
    sender: str
    reason: str
    rule_detail: str
    rank_score: float
    group_bucket: str


# ---------------------------------------------------------------------------
# EvidenceRetriever
# ---------------------------------------------------------------------------


class EvidenceRetriever:
    """Deterministic provenance extractor, context-window builder, and integrity resolver."""

    def __init__(
        self,
        messages: Sequence[Message],
        participants: Iterable[str] = (),
        *,
        all_messages: Optional[Sequence[Message]] = None,
        segmentation_config: Optional[SegmentationConfig] = None,
        segmentation_result: Optional[SegmentationResult] = None,
        config: Optional[EvidenceConfig] = None,
    ) -> None:
        self._config = config if config is not None else EvidenceConfig()
        self._compiled_anon = _compile_anonymization_patterns(self._config.anonymization_map)
        self._messages: Tuple[Message, ...] = tuple(messages)
        self._participants: Tuple[str, ...] = tuple(sorted(dict.fromkeys(participants)))
        self._participant_set: FrozenSet[str] = frozenset(self._participants)

        if segmentation_result is not None:
            seg_res, scope = _validate_injected_inputs(
                self._messages,
                all_messages,
                segmentation_config,
                segmentation_result,
            )
        else:
            from .analysis.classifier import _resolve_segmentation

            seg_res, scope = _resolve_segmentation(
                self._messages,
                all_messages=all_messages,
                segmentation_config=segmentation_config,
                segmentation_result=None,
            )

        self._segmentation_result: SegmentationResult = seg_res
        self._index_scope: str = scope

        if all_messages is not None:
            self._source_messages: Tuple[Message, ...] = tuple(all_messages)
            self._text_to_source_index: Tuple[int, ...] = tuple(
                idx
                for idx, msg in enumerate(self._source_messages)
                if msg.message_type == MessageType.TEXT
            )
        else:
            self._source_messages = self._messages
            self._text_to_source_index = tuple(range(len(self._messages)))

        n_src = len(self._source_messages)
        ep_by_idx: List[Optional[str]] = [None] * n_src
        turn_by_idx: List[Optional[str]] = [None] * n_src
        for ep in self._segmentation_result.episodes:
            for idx in ep.activity_message_indices:
                ep_by_idx[idx] = ep.episode_id
        for turn in self._segmentation_result.turns:
            for idx in turn.message_indices:
                turn_by_idx[idx] = turn.turn_id
                ep_by_idx[idx] = turn.episode_id
        self._episode_id_by_index: Tuple[Optional[str], ...] = tuple(ep_by_idx)
        self._turn_id_by_index: Tuple[Optional[str], ...] = tuple(turn_by_idx)

        # Length N + 1 half-open [0, i) prefix arrays + O(1) eligible jump arrays
        include_sys = self._config.include_system_in_context
        eligible_flags: List[bool] = []
        eligible_prefix: List[int] = [0] * (n_src + 1)
        system_prefix: List[int] = [0] * (n_src + 1)
        eligible_positions: List[int] = []

        for idx, msg in enumerate(self._source_messages):
            is_sys = msg.message_type == MessageType.SYSTEM
            is_elig = include_sys or not is_sys
            eligible_flags.append(is_elig)
            eligible_prefix[idx + 1] = eligible_prefix[idx] + (1 if is_elig else 0)
            system_prefix[idx + 1] = system_prefix[idx] + (1 if is_sys else 0)
            if is_elig:
                eligible_positions.append(idx)

        prev_eligible: List[int] = [-1] * n_src
        last_elig = -1
        for idx in range(n_src):
            prev_eligible[idx] = last_elig
            if eligible_flags[idx]:
                last_elig = idx

        next_eligible: List[int] = [-1] * n_src
        next_elig = -1
        for idx in range(n_src - 1, -1, -1):
            next_eligible[idx] = next_elig
            if eligible_flags[idx]:
                next_elig = idx

        self._eligible_flags: Tuple[bool, ...] = tuple(eligible_flags)
        self._eligible_prefix: Tuple[int, ...] = tuple(eligible_prefix)
        self._system_prefix: Tuple[int, ...] = tuple(system_prefix)
        self._eligible_positions: Tuple[int, ...] = tuple(eligible_positions)
        self._prev_eligible: Tuple[int, ...] = tuple(prev_eligible)
        self._next_eligible: Tuple[int, ...] = tuple(next_eligible)

    @property
    def config(self) -> EvidenceConfig:
        """Return bound EvidenceConfig."""
        return self._config

    @property
    def index_scope(self) -> str:
        """Return index coordinate basis ('all_messages' or 'messages_argument_only')."""
        return self._index_scope

    @property
    def participants(self) -> Tuple[str, ...]:
        """Return sorted unique participants bound to this retriever."""
        return self._participants

    def _is_eligible_index(self, idx: int) -> bool:
        return self._eligible_flags[idx]

    # ------------------------------------------------------------------
    # Context Selection & ContextMessageRef Materialization (Section 11)
    # ------------------------------------------------------------------

    def _expected_before_indices(self, start_idx: int, limit: int) -> Tuple[int, ...]:
        if limit <= 0 or start_idx <= 0:
            return ()
        anchor_ep = self._episode_id_by_index[start_idx]
        respect_ep = self._config.respect_episode_boundaries
        collected: List[int] = []
        cur = self._prev_eligible[start_idx]
        while cur != -1 and len(collected) < limit:
            if respect_ep and self._episode_id_by_index[cur] != anchor_ep:
                break
            collected.append(cur)
            cur = self._prev_eligible[cur]
        collected.reverse()
        return tuple(collected)

    def _expected_after_indices(self, end_idx: int, limit: int) -> Tuple[int, ...]:
        n_src = len(self._source_messages)
        if limit <= 0 or end_idx >= n_src - 1:
            return ()
        anchor_ep = self._episode_id_by_index[end_idx]
        respect_ep = self._config.respect_episode_boundaries
        collected: List[int] = []
        cur = self._next_eligible[end_idx]
        while cur != -1 and len(collected) < limit:
            if respect_ep and self._episode_id_by_index[cur] != anchor_ep:
                break
            collected.append(cur)
            cur = self._next_eligible[cur]
        return tuple(collected)

    def _expected_between_indices(
        self,
        first_idx: int,
        last_idx: int,
        member_set: FrozenSet[int],
        max_between: int,
    ) -> Tuple[int, ...]:
        lo = first_idx + 1
        hi = last_idx
        if max_between <= 0 or hi <= lo:
            return ()
        collected: List[int] = []
        pos = bisect.bisect_right(self._eligible_positions, first_idx)
        n_elig = len(self._eligible_positions)
        for scan_i in range(pos, n_elig):
            idx = self._eligible_positions[scan_i]
            if idx >= last_idx:
                break
            if idx in member_set:
                continue
            collected.append(idx)
            if len(collected) >= max_between:
                break
        return tuple(collected)

    def _make_context_ref(
        self,
        ctx_idx: int,
        *,
        anchor_idx: int,
        position: str,
    ) -> ContextMessageRef:
        src = self._source_messages[ctx_idx]
        end_line = src.end_line_number if src.end_line_number > 0 else src.line_number
        snippet = _format_message_snippet(
            src,
            config=self._config,
            compiled_anon=self._compiled_anon,
            force_none=False,
        )
        return ContextMessageRef(
            message_index=ctx_idx,
            message_id=src.message_id,
            line_number=src.line_number,
            end_line_number=end_line,
            timestamp=src.timestamp.isoformat(),
            sender=src.sender,
            message_type=src.message_type.value,
            snippet=snippet,
            relative_offset=ctx_idx - anchor_idx,
            position=position,
            episode_id=self._episode_id_by_index[ctx_idx],
            turn_id=self._turn_id_by_index[ctx_idx],
            has_content_snippet=(snippet is not None),
            provenance_complete=(bool(src.message_id) and src.line_number > 0),
        )

    def _materialize_candidate(self, cand: _CandidateSpec) -> EvidenceRef:
        indices = cand.message_indices
        anchor_idx = indices[cand.anchor_position]
        resolved = [self._source_messages[i] for i in indices]
        anchor = self._source_messages[anchor_idx]

        # Validate timestamps fail-closed and resolve normalized timezone metadata
        _validate_wellformed_datetime(resolved[-1].timestamp)
        anchor_aware, anchor_tz_note = _resolve_anchor_tz_metadata(anchor)

        end_line = resolved[-1].end_line_number if resolved[-1].end_line_number > 0 else resolved[-1].line_number
        participants = tuple(dict.fromkeys(m.sender for m in resolved))
        provenance_complete = all(bool(m.message_id) and m.line_number > 0 for m in resolved)
        evidence_id = _build_evidence_id(
            cand.analysis_key,
            self._index_scope,
            cand.unit_type,
            cand.evidence_subtype,
            indices,
        )

        is_timeline = cand.analysis_key == AnalysisKey.EMOTION_TIMELINE
        if is_timeline:
            snippet: Optional[str] = None
            ctx_before: Tuple[ContextMessageRef, ...] = ()
            ctx_between: Tuple[ContextMessageRef, ...] = ()
            ctx_after: Tuple[ContextMessageRef, ...] = ()
            intervening_total = 0
            intervening_truncated = False
            skipped_sys_between = 0
        else:
            snippet = _format_message_snippet(
                anchor,
                config=self._config,
                compiled_anon=self._compiled_anon,
                force_none=False,
            )
            first_idx = indices[0]
            last_idx = indices[-1]
            member_set = frozenset(indices)

            before_indices = self._expected_before_indices(first_idx, self._config.context_before)
            between_indices = self._expected_between_indices(
                first_idx,
                last_idx,
                member_set,
                self._config.max_context_between,
            )
            after_indices = self._expected_after_indices(last_idx, self._config.context_after)

            ctx_before = tuple(
                self._make_context_ref(i, anchor_idx=anchor_idx, position="before")
                for i in before_indices
            )
            ctx_between = tuple(
                self._make_context_ref(i, anchor_idx=anchor_idx, position="between")
                for i in between_indices
            )
            ctx_after = tuple(
                self._make_context_ref(i, anchor_idx=anchor_idx, position="after")
                for i in after_indices
            )

            lo = first_idx + 1
            hi = last_idx
            if hi <= lo:
                intervening_total = 0
                skipped_sys_between = 0
            else:
                eligible_in_span = self._eligible_prefix[hi] - self._eligible_prefix[lo]
                eligible_members_in_span = sum(
                    1 for i in indices if lo <= i < hi and self._is_eligible_index(i)
                )
                intervening_total = eligible_in_span - eligible_members_in_span
                skipped_sys_between = (
                    0
                    if self._config.include_system_in_context
                    else (self._system_prefix[hi] - self._system_prefix[lo])
                )
            intervening_truncated = len(ctx_between) < intervening_total

        return EvidenceRef(
            evidence_id=evidence_id,
            analysis_key=cand.analysis_key,
            unit_type=cand.unit_type,
            evidence_subtype=cand.evidence_subtype,
            attribution_scope=cand.attribution_scope,
            evidence_role=cand.evidence_role,
            reason=cand.reason,
            rule_detail=cand.rule_detail,
            index_scope=self._index_scope,
            message_index=anchor_idx,
            message_indices=indices,
            message_id=anchor.message_id,
            message_ids=tuple(m.message_id for m in resolved),
            line_number=resolved[0].line_number,
            end_line_number=end_line,
            timestamp=anchor.timestamp.isoformat(),
            end_timestamp=resolved[-1].timestamp.isoformat(),
            timezone_aware=anchor_aware,
            tz_note=anchor_tz_note,
            message_type=anchor.message_type.value,
            sender=cand.sender,
            participants=participants,
            turn_id=self._turn_id_by_index[anchor_idx],
            episode_id=self._episode_id_by_index[anchor_idx],
            snippet=snippet,
            has_content_snippet=(snippet is not None),
            context_before=ctx_before,
            context_between=ctx_between,
            context_after=ctx_after,
            intervening_total_count=intervening_total,
            intervening_context_truncated=intervening_truncated,
            skipped_system_between_count=skipped_sys_between,
            provenance_complete=provenance_complete,
            rank_score=cand.rank_score,
        )

    def get_context_window(
        self,
        message_index: int,
        *,
        before: Optional[int] = None,
        after: Optional[int] = None,
    ) -> Tuple[Tuple[ContextMessageRef, ...], Tuple[ContextMessageRef, ...]]:
        """Return bounded (context_before, context_after) anchored at source message_index."""
        if isinstance(message_index, bool) or not isinstance(message_index, int):
            raise ValueError(f"message_index must be an int (not bool), got {type(message_index).__name__}")
        if message_index < 0 or message_index >= len(self._source_messages):
            raise IndexError(
                f"message_index {message_index} out of bounds for {len(self._source_messages)} messages"
            )

        b_limit = self._config.context_before if before is None else before
        a_limit = self._config.context_after if after is None else after
        if isinstance(b_limit, bool) or not isinstance(b_limit, int) or b_limit < 0:
            raise ValueError("before must be a non-negative int")
        if isinstance(a_limit, bool) or not isinstance(a_limit, int) or a_limit < 0:
            raise ValueError("after must be a non-negative int")

        b_indices = self._expected_before_indices(message_index, b_limit)
        a_indices = self._expected_after_indices(message_index, a_limit)
        return (
            tuple(self._make_context_ref(i, anchor_idx=message_index, position="before") for i in b_indices),
            tuple(self._make_context_ref(i, anchor_idx=message_index, position="after") for i in a_indices),
        )

    # ------------------------------------------------------------------
    # Selection Helpers
    # ------------------------------------------------------------------

    def _candidate_sort_key(self, cand: _CandidateSpec) -> Tuple[float, int, str]:
        anchor_idx = cand.message_indices[cand.anchor_position]
        eid = _build_evidence_id(
            cand.analysis_key,
            self._index_scope,
            cand.unit_type,
            cand.evidence_subtype,
            cand.message_indices,
        )
        return (-cand.rank_score, anchor_idx, eid)

    def _select_sender_round_robin(
        self,
        candidates: Sequence[_CandidateSpec],
        limit: int,
    ) -> List[_CandidateSpec]:
        if limit <= 0 or not candidates:
            return []
        by_group: Dict[str, List[_CandidateSpec]] = {}
        for c in candidates:
            by_group.setdefault(c.group_bucket, []).append(c)
        ordered_groups = sorted(by_group.keys())
        queues = {
            g: sorted(by_group[g], key=self._candidate_sort_key) for g in ordered_groups
        }
        cursors = {g: 0 for g in ordered_groups}
        selected: List[_CandidateSpec] = []
        active = list(ordered_groups)
        while active and len(selected) < limit:
            next_active: List[str] = []
            for g in active:
                if len(selected) >= limit:
                    break
                cur = cursors[g]
                q = queues[g]
                if cur < len(q):
                    selected.append(q[cur])
                    cursors[g] = cur + 1
                    if cursors[g] < len(q):
                        next_active.append(g)
            active = next_active
        selected.sort(
            key=lambda c: (
                c.message_indices[c.anchor_position],
                _build_evidence_id(
                    c.analysis_key,
                    self._index_scope,
                    c.unit_type,
                    c.evidence_subtype,
                    c.message_indices,
                ),
            )
        )
        return selected

    def _flatten_sender_round_robin_queue(
        self,
        candidates: Sequence[_CandidateSpec],
    ) -> List[_CandidateSpec]:
        """Build full interleaved queue ordered by sorted(group_bucket) round-robin."""
        if not candidates:
            return []
        by_group: Dict[str, List[_CandidateSpec]] = {}
        for c in candidates:
            by_group.setdefault(c.group_bucket, []).append(c)
        ordered_groups = sorted(by_group.keys())
        queues = {g: sorted(by_group[g], key=self._candidate_sort_key) for g in ordered_groups}
        cursors = {g: 0 for g in ordered_groups}
        interleaved: List[_CandidateSpec] = []
        active = list(ordered_groups)
        while active:
            next_active: List[str] = []
            for g in active:
                cur = cursors[g]
                q = queues[g]
                if cur < len(q):
                    interleaved.append(q[cur])
                    cursors[g] = cur + 1
                    if cursors[g] < len(q):
                        next_active.append(g)
            active = next_active
        return interleaved

    def _select_questions(
        self,
        candidates: Sequence[_CandidateSpec],
        limit: int,
    ) -> List[_CandidateSpec]:
        if limit <= 0 or not candidates:
            return []
        unans = [c for c in candidates if c.evidence_subtype == "unanswered_question"]
        ans = [c for c in candidates if c.evidence_subtype == "answered_question_pair"]
        unans_queue = self._flatten_sender_round_robin_queue(unans)
        ans_queue = self._flatten_sender_round_robin_queue(ans)

        unans_quota = (limit + 1) // 2
        ans_quota = limit // 2

        chosen_unans = unans_queue[:unans_quota]
        chosen_ans = ans_queue[:ans_quota]
        selected: List[_CandidateSpec] = list(chosen_unans) + list(chosen_ans)

        u_idx = len(chosen_unans)
        a_idx = len(chosen_ans)
        # Spill unused quota deterministically while preserving total <= limit
        while len(selected) < limit and (u_idx < len(unans_queue) or a_idx < len(ans_queue)):
            if u_idx < len(unans_queue):
                selected.append(unans_queue[u_idx])
                u_idx += 1
            elif a_idx < len(ans_queue):
                selected.append(ans_queue[a_idx])
                a_idx += 1

        selected.sort(
            key=lambda c: (
                c.message_indices[c.anchor_position],
                _build_evidence_id(
                    c.analysis_key,
                    self._index_scope,
                    c.unit_type,
                    c.evidence_subtype,
                    c.message_indices,
                ),
            )
        )
        return selected

    def _select_emotion_timeline(
        self,
        candidates: Sequence[_CandidateSpec],
        limit: int,
    ) -> List[_CandidateSpec]:
        if limit <= 0 or not candidates:
            return []
        # group_bucket encodes "{yyyy_mm}|{sender}"
        by_month: Dict[str, Dict[str, List[_CandidateSpec]]] = {}
        for c in candidates:
            month_key, sender = c.group_bucket.split("\x00", 1)
            by_month.setdefault(month_key, {}).setdefault(sender, []).append(c)

        month_queues: Dict[str, List[_CandidateSpec]] = {}
        for month_key in sorted(by_month.keys()):
            sender_map = by_month[month_key]
            sorted_senders = sorted(sender_map.keys())
            s_queues = {
                s: sorted(sender_map[s], key=self._candidate_sort_key) for s in sorted_senders
            }
            s_cursors = {s: 0 for s in sorted_senders}
            flat: List[_CandidateSpec] = []
            active_s = list(sorted_senders)
            while active_s:
                next_s: List[str] = []
                for s in active_s:
                    cur = s_cursors[s]
                    if cur < len(s_queues[s]):
                        flat.append(s_queues[s][cur])
                        s_cursors[s] = cur + 1
                        if s_cursors[s] < len(s_queues[s]):
                            next_s.append(s)
                active_s = next_s
            month_queues[month_key] = flat

        months = sorted(month_queues.keys())
        m_cursors = {m: 0 for m in months}
        selected: List[_CandidateSpec] = []
        active_m = list(months)
        while active_m and len(selected) < limit:
            next_m: List[str] = []
            for m in active_m:
                if len(selected) >= limit:
                    break
                cur = m_cursors[m]
                q = month_queues[m]
                if cur < len(q):
                    selected.append(q[cur])
                    m_cursors[m] = cur + 1
                    if m_cursors[m] < len(q):
                        next_m.append(m)
            active_m = next_m

        selected.sort(
            key=lambda c: (
                c.message_indices[c.anchor_position],
                _build_evidence_id(
                    c.analysis_key,
                    self._index_scope,
                    c.unit_type,
                    c.evidence_subtype,
                    c.message_indices,
                ),
            )
        )
        return selected

    def _select_relationship_stage(
        self,
        candidates_by_driver: Dict[str, List[_CandidateSpec]],
        limit: int,
    ) -> List[_CandidateSpec]:
        if limit <= 0:
            return []

        driver_queues: Dict[str, List[_CandidateSpec]] = {}
        for driver in SCORING_DIRECT_DRIVER_ORDER:
            cands = candidates_by_driver.get(driver, ())
            if driver == "duration_span":
                driver_queues[driver] = sorted(cands, key=self._candidate_sort_key)
            else:
                driver_queues[driver] = self._flatten_sender_round_robin_queue(cands)

        init_queue = self._flatten_sender_round_robin_queue(
            candidates_by_driver.get("initiation_episode_opening", ())
        )

        cursors = {d: 0 for d in SCORING_DIRECT_DRIVER_ORDER}
        selected: List[_CandidateSpec] = []

        # Phase A — Pass 1+ (Coverage pass + Quota spill round-robin across scoring direct drivers)
        active_drivers = [d for d in SCORING_DIRECT_DRIVER_ORDER if len(driver_queues[d]) > 0]
        while active_drivers and len(selected) < limit:
            next_active: List[str] = []
            for d in active_drivers:
                if len(selected) >= limit:
                    break
                cur = cursors[d]
                q = driver_queues[d]
                if cur < len(q):
                    selected.append(q[cur])
                    cursors[d] = cur + 1
                    if cursors[d] < len(q):
                        next_active.append(d)
            active_drivers = next_active

        # Phase B — Non-scoring initiation tail fill ONLY after all 4 Phase A queues exhaust
        if len(selected) < limit and not active_drivers:
            for item in init_queue:
                if len(selected) >= limit:
                    break
                selected.append(item)

        selected.sort(
            key=lambda c: (
                c.message_indices[c.anchor_position],
                _build_evidence_id(
                    c.analysis_key,
                    self._index_scope,
                    c.unit_type,
                    c.evidence_subtype,
                    c.message_indices,
                ),
            )
        )
        return selected

    # ------------------------------------------------------------------
    # Summary Status & Snippet Policy Helpers (Section 13)
    # ------------------------------------------------------------------

    def _snippet_policy_for(self, analysis_key: str, evidence_available: bool) -> str:
        if analysis_key == AnalysisKey.EMOTION_TIMELINE:
            return "unconditional_no_snippet_t007_invariant"
        if not evidence_available:
            return "unavailable"
        if self._config.snippet_mode == "none":
            return "content_minimized_none"
        return f"redacted_bounded(max_chars={self._config.max_snippet_chars})"

    def _compute_coverage_fields(
        self,
        *,
        analysis_key: str,
        evidence_available: bool,
        total_candidate_count: int,
        returned_count: int,
        untraced_metric_count: int,
    ) -> Tuple[Optional[float], str, bool]:
        if not evidence_available:
            return None, "unavailable", False

        is_truncated = total_candidate_count > 0 and returned_count < total_candidate_count
        coverage_ratio = (
            round(returned_count / total_candidate_count, 4)
            if total_candidate_count > 0
            else None
        )

        # Exact 7-rule coverage_status priority order (Section 13)
        if analysis_key == AnalysisKey.REPETITION_PATTERNS and untraced_metric_count > 0:
            cov_status = "partial_provenance_join_boundary_mismatch"
        elif total_candidate_count == 0:
            cov_status = "none"
        elif analysis_key == AnalysisKey.RELATIONSHIP_STAGE:
            cov_status = "partial_provenance_classifier_drivers"
        elif analysis_key == AnalysisKey.MESSAGE_LENGTH:
            cov_status = "illustrative_sample"
        elif returned_count == total_candidate_count:
            cov_status = "exact_full"
        else:
            cov_status = "capped_sample"

        return coverage_ratio, cov_status, is_truncated

    def _build_summary(
        self,
        *,
        analysis_key: str,
        total_evaluated_units: int,
        total_candidate_count: int,
        non_candidate_count: Optional[int],
        refs: Sequence[EvidenceRef],
        untraced_metric_count: int,
        anomaly_candidate_count: int,
        sufficiency_status: str,
        evidence_available: bool,
        unavailable_reason: Optional[str],
        provenance_note: str,
        driver_coverage: Optional[Tuple[StageDriverProvenance, ...]] = None,
        distinct_scoring_direct_driver_count: Optional[int] = None,
        returned_scoring_direct_driver_count: Optional[int] = None,
        subgroup_counts: Optional[Tuple[Tuple[str, int], ...]] = None,
        returned_subgroup_counts: Optional[Tuple[Tuple[str, int], ...]] = None,
        classification_status: Optional[str] = None,
    ) -> EvidenceSummary:
        returned_count = len(refs)
        coverage_ratio, cov_status, is_truncated = self._compute_coverage_fields(
            analysis_key=analysis_key,
            evidence_available=evidence_available,
            total_candidate_count=total_candidate_count,
            returned_count=returned_count,
            untraced_metric_count=untraced_metric_count,
        )
        complete_count = sum(1 for r in refs if r.provenance_complete)
        incomplete_count = returned_count - complete_count

        return EvidenceSummary(
            analysis_key=analysis_key,
            evidence_role=ANALYSIS_ROLE_MAP[analysis_key],
            total_evaluated_units=total_evaluated_units,
            total_candidate_count=total_candidate_count,
            non_candidate_count=non_candidate_count,
            returned_count=returned_count,
            is_truncated=is_truncated,
            coverage_ratio=coverage_ratio,
            coverage_status=cov_status,
            untraced_metric_count=untraced_metric_count,
            anomaly_candidate_count=anomaly_candidate_count,
            counterexample_count=None,
            counterexample_semantics=None,
            sufficiency_status=sufficiency_status,
            evidence_available=evidence_available,
            unavailable_reason=unavailable_reason,
            index_scope=self._index_scope,
            snippet_policy=self._snippet_policy_for(analysis_key, evidence_available),
            provenance_note=provenance_note,
            provenance_complete_count=complete_count,
            provenance_incomplete_count=incomplete_count,
            driver_coverage=driver_coverage,
            distinct_scoring_direct_driver_count=distinct_scoring_direct_driver_count,
            returned_scoring_direct_driver_count=returned_scoring_direct_driver_count,
            subgroup_counts=subgroup_counts,
            returned_subgroup_counts=returned_subgroup_counts,
            classification_status=classification_status,
        )

    # ------------------------------------------------------------------
    # Per-Analysis Extractors (Section 9)
    # ------------------------------------------------------------------

    def _extract_initiation_balance(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        episodes = self._segmentation_result.episodes
        total_evaluated = len(episodes)
        candidates: List[_CandidateSpec] = []
        for ep in episodes:
            if ep.is_left_censored:
                continue
            gap_sec = float(ep.preceding_gap_seconds if ep.preceding_gap_seconds is not None else 0.0)
            candidates.append(
                _CandidateSpec(
                    analysis_key=AnalysisKey.INITIATION_BALANCE,
                    unit_type="episode_opening",
                    evidence_subtype="gap_observed_episode_opening",
                    attribution_scope="participant",
                    evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.INITIATION_BALANCE],
                    message_indices=(ep.opening_activity_index,),
                    anchor_position=0,
                    sender=ep.opening_activity_sender,
                    reason=(
                        f"{ep.opening_activity_sender} membuka episode {ep.episode_id} "
                        f"setelah jeda {gap_sec / 3600.0:.2f} jam"
                    ),
                    rule_detail=f"episode={ep.episode_id};preceding_gap_seconds={gap_sec:.2f}",
                    rank_score=gap_sec,
                    group_bucket=ep.opening_activity_sender,
                )
            )

        c_count = len(candidates)
        l_count = total_evaluated - c_count
        selected = self._select_sender_round_robin(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        if total_evaluated == 0:
            suff = "no_episodes"
        elif c_count == 0:
            suff = "left_censored_only"
        elif c_count < 5:
            suff = "low_episode_sample"
        else:
            suff = "sufficient_episode_sample"

        summary = self._build_summary(
            analysis_key=AnalysisKey.INITIATION_BALANCE,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=l_count,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=0,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Bukti inisiasi diambil dari episode dengan jeda antar-episode teramati (bukan left-censored).",
            subgroup_counts=(("gap_observed", c_count), ("left_censored", l_count)),
        )
        return refs, summary

    def _extract_response_time(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        total_evaluated = 0
        exceeds_1440m = 0
        mixed_tz_skipped = 0
        anomaly_count = 0
        candidates: List[_CandidateSpec] = []

        for t_idx in range(1, len(self._messages)):
            prev_m = self._messages[t_idx - 1]
            curr_m = self._messages[t_idx]
            if prev_m.sender == curr_m.sender:
                continue
            total_evaluated += 1
            delta_sec = _compute_compatible_delta(prev_m.timestamp, curr_m.timestamp)
            if delta_sec is None:
                mixed_tz_skipped += 1
                continue
            if delta_sec > 86400.0:
                exceeds_1440m += 1
                continue
            is_neg = delta_sec < 0.0
            if is_neg:
                anomaly_count += 1
            src_prev = self._text_to_source_index[t_idx - 1]
            src_curr = self._text_to_source_index[t_idx]
            detail = f"delta_seconds={delta_sec:.2f};delta_minutes={delta_sec / 60.0:.2f}"
            if is_neg:
                detail += ";anomaly=negative_timestamp_delta"
            candidates.append(
                _CandidateSpec(
                    analysis_key=AnalysisKey.RESPONSE_TIME,
                    unit_type="message_pair",
                    evidence_subtype="response_pair",
                    attribution_scope="participant",
                    evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.RESPONSE_TIME],
                    message_indices=(src_prev, src_curr),
                    anchor_position=1,
                    sender=curr_m.sender,
                    reason=(
                        f"Respons {curr_m.sender} terhadap {prev_m.sender} "
                        f"({delta_sec / 60.0:.2f} menit)"
                    ),
                    rule_detail=detail,
                    rank_score=float(delta_sec),
                    group_bucket=curr_m.sender,
                )
            )

        c_count = len(candidates)
        non_cand = exceeds_1440m + mixed_tz_skipped
        selected = self._select_sender_round_robin(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        if c_count == 0:
            suff = "no_response_pairs"
        elif c_count == 1:
            suff = "single_response_pair"
        elif c_count < 5:
            suff = "low_pair_count"
        else:
            suff = "sufficient_pair_count"

        summary = self._build_summary(
            analysis_key=AnalysisKey.RESPONSE_TIME,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=non_cand,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=anomaly_count,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Sampel waktu respons memprioritaskan jeda valid terpanjang <= 24 jam per pengirim balasan.",
            subgroup_counts=(
                ("exceeds_1440m", exceeds_1440m),
                ("mixed_timezone_skipped", mixed_tz_skipped),
                ("valid_pair", c_count),
            ),
        )
        return refs, summary

    def _extract_message_length(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        total_evaluated = len(self._messages)
        candidates: List[_CandidateSpec] = []
        for t_idx, msg in enumerate(self._messages):
            if msg.word_count > 0 or msg.content.strip() != "":
                src_idx = self._text_to_source_index[t_idx]
                candidates.append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.MESSAGE_LENGTH,
                        unit_type="message",
                        evidence_subtype="long_message",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.MESSAGE_LENGTH],
                        message_indices=(src_idx,),
                        anchor_position=0,
                        sender=msg.sender,
                        reason=f"Pesan {msg.sender} dengan {msg.word_count} kata ({msg.char_count} karakter)",
                        rule_detail=f"word_count={msg.word_count};char_count={msg.char_count}",
                        rank_score=float(msg.word_count) + min(msg.char_count, 999999) / 1_000_000.0,
                        group_bucket=msg.sender,
                    )
                )

        c_count = len(candidates)
        non_cand = total_evaluated - c_count
        selected = self._select_sender_round_robin(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]
        suff = "no_messages" if c_count == 0 else "illustrative_distribution_sample"

        summary = self._build_summary(
            analysis_key=AnalysisKey.MESSAGE_LENGTH,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=non_cand,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=0,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Contoh pesan panjang bersifat ilustratif dari ujung atas distribusi panjang pesan.",
        )
        return refs, summary

    def _extract_question_patterns(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        total_evaluated = len(self._messages)
        candidates: List[_CandidateSpec] = []
        answered_total = 0
        unanswered_total = 0
        anomaly_count = 0

        for t_idx, msg in enumerate(self._messages):
            if not msg.is_question:
                continue
            src_q = self._text_to_source_index[t_idx]
            reply_j: Optional[int] = None
            mixed_tz_reply = False
            delta_sec: Optional[float] = None

            if t_idx < len(self._messages) - 1:
                for j in range(t_idx + 1, min(t_idx + 10, len(self._messages))):
                    cand_reply = self._messages[j]
                    if cand_reply.sender != msg.sender:
                        delta_sec = _compute_compatible_delta(msg.timestamp, cand_reply.timestamp)
                        if delta_sec is None:
                            mixed_tz_reply = True
                        elif delta_sec <= 86400.0:
                            reply_j = j
                        break

            if reply_j is not None and delta_sec is not None:
                answered_total += 1
                is_neg = delta_sec < 0.0
                if is_neg:
                    anomaly_count += 1
                src_r = self._text_to_source_index[reply_j]
                reply_msg = self._messages[reply_j]
                detail = f"reply_delay_seconds={delta_sec:.2f};lookahead_steps={reply_j - t_idx}"
                if is_neg:
                    detail += ";anomaly=negative_timestamp_delta"
                candidates.append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.QUESTION_PATTERNS,
                        unit_type="message_pair",
                        evidence_subtype="answered_question_pair",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.QUESTION_PATTERNS],
                        message_indices=(src_q, src_r),
                        anchor_position=0,
                        sender=msg.sender,
                        reason=(
                            f"Pertanyaan {msg.sender} dijawab oleh {reply_msg.sender} "
                            f"({delta_sec / 60.0:.2f} menit)"
                        ),
                        rule_detail=detail,
                        rank_score=round(min(max(delta_sec, 0.0), 86400.0) / 86400.0, 6),
                        group_bucket=msg.sender,
                    )
                )
            else:
                unanswered_total += 1
                if mixed_tz_reply:
                    anomaly_count += 1
                detail = "unanswered=true"
                if mixed_tz_reply:
                    detail += ";anomaly=mixed_timezone_reply"
                candidates.append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.QUESTION_PATTERNS,
                        unit_type="message",
                        evidence_subtype="unanswered_question",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.QUESTION_PATTERNS],
                        message_indices=(src_q,),
                        anchor_position=0,
                        sender=msg.sender,
                        reason=f"Pertanyaan {msg.sender} tanpa balasan dalam batas 10 pesan / 24 jam",
                        rule_detail=detail,
                        rank_score=2.0,
                        group_bucket=msg.sender,
                    )
                )

        c_count = len(candidates)
        non_cand = total_evaluated - c_count
        selected = self._select_questions(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        ret_ans = sum(1 for r in refs if r.evidence_subtype == "answered_question_pair")
        ret_unans = sum(1 for r in refs if r.evidence_subtype == "unanswered_question")

        if c_count == 0:
            suff = "no_questions"
        elif c_count == 1:
            suff = "single_question"
        elif c_count < 5:
            suff = "low_question_sample"
        else:
            suff = "sufficient_question_sample"

        summary = self._build_summary(
            analysis_key=AnalysisKey.QUESTION_PATTERNS,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=non_cand,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=anomaly_count,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Bukti pertanyaan menyeimbangkan pertanyaan tak terjawab dan pasangan pertanyaan-jawaban.",
            subgroup_counts=(("answered", answered_total), ("unanswered", unanswered_total)),
            returned_subgroup_counts=(("answered", ret_ans), ("unanswered", ret_unans)),
        )
        return refs, summary

    def _extract_repetition_patterns(
        self,
        findings: Optional[Dict[str, Any]],
    ) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        total_evaluated = 0
        in_message_occurrence_sum = 0
        candidates: List[_CandidateSpec] = []

        for t_idx, msg in enumerate(self._messages):
            if msg.sender not in self._participant_set or msg.message_type != MessageType.TEXT:
                continue
            total_evaluated += 1
            cl = msg.content.lower()
            matched_cats: List[str] = []
            msg_occ_hits = 0
            for cat, keywords in REPETITION_KEYWORDS.items():
                hits = sum(cl.count(kw) for kw in keywords)
                if hits > 0:
                    matched_cats.append(cat)
                    msg_occ_hits += hits
            if msg_occ_hits > 0:
                in_message_occurrence_sum += msg_occ_hits
                matched_cats.sort()
                src_idx = self._text_to_source_index[t_idx]
                candidates.append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.REPETITION_PATTERNS,
                        unit_type="message",
                        evidence_subtype="repetition_keyword_message",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.REPETITION_PATTERNS],
                        message_indices=(src_idx,),
                        anchor_position=0,
                        sender=msg.sender,
                        reason=(
                            f"Kecocokan kata kunci repetisi {msg.sender} "
                            f"pada {len(matched_cats)} kategori"
                        ),
                        rule_detail=(
                            f"categories={','.join(matched_cats)};in_message_hits={msg_occ_hits}"
                        ),
                        rank_score=float(len(matched_cats) * 1000 + msg_occ_hits),
                        group_bucket=msg.sender,
                    )
                )

        if isinstance(findings, dict):
            metric_total = 0
            for sender in self._participants:
                s_cats = findings.get(sender)
                if isinstance(s_cats, dict):
                    for count in s_cats.values():
                        if isinstance(count, (int, float)) and not isinstance(count, bool):
                            metric_total += int(count)
        else:
            metric_total = 0
            for sender in self._participants:
                joined = " ".join(
                    m.content.lower()
                    for m in self._messages
                    if m.sender == sender and m.message_type == MessageType.TEXT
                )
                for keywords in REPETITION_KEYWORDS.values():
                    metric_total += sum(joined.count(kw) for kw in keywords)

        untraced_metric_count = max(0, metric_total - in_message_occurrence_sum)
        c_count = len(candidates)
        non_cand = total_evaluated - c_count
        selected = self._select_sender_round_robin(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        if c_count == 0:
            suff = "none"
        elif c_count == 1:
            suff = "single_observation"
        elif c_count < self._config.min_pattern_threshold:
            suff = "low_sample"
        else:
            suff = "repeated_pattern"

        note = (
            "Metrik repetisi baseline menggabungkan teks per pengirim (' '.join); "
            f"{untraced_metric_count} kemunculan lintas batas pesan tidak berasal dari satu pesan tunggal."
            if untraced_metric_count > 0
            else "Seluruh hitungan kata kunci repetisi tertelusuri ke masing-masing pesan tunggal."
        )

        summary = self._build_summary(
            analysis_key=AnalysisKey.REPETITION_PATTERNS,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=non_cand,
            refs=refs,
            untraced_metric_count=untraced_metric_count,
            anomaly_candidate_count=0,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note=note,
        )
        return refs, summary

    def _extract_validation_seeking(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        total_evaluated = 0
        candidates: List[_CandidateSpec] = []

        for t_idx, msg in enumerate(self._messages):
            if msg.sender not in self._participant_set:
                continue
            total_evaluated += 1
            matched_indices = [
                p_idx
                for p_idx, pat in enumerate(_COMPILED_VALIDATION_PATTERNS)
                if pat.search(msg.content)
            ]
            if matched_indices:
                src_idx = self._text_to_source_index[t_idx]
                candidates.append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.VALIDATION_SEEKING,
                        unit_type="message",
                        evidence_subtype="validation_pattern_message",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.VALIDATION_SEEKING],
                        message_indices=(src_idx,),
                        anchor_position=0,
                        sender=msg.sender,
                        reason=(
                            f"Pola pencarian validasi {msg.sender} "
                            f"({len(matched_indices)} pola)"
                        ),
                        rule_detail=f"pattern_indices={','.join(map(str, matched_indices))}",
                        rank_score=float(len(matched_indices) * 1000 + min(msg.word_count, 999)),
                        group_bucket=msg.sender,
                    )
                )

        c_count = len(candidates)
        non_cand = total_evaluated - c_count
        selected = self._select_sender_round_robin(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        if c_count == 0:
            suff = "none"
        elif c_count == 1:
            suff = "single_observation"
        elif c_count < self._config.min_pattern_threshold:
            suff = "low_sample"
        else:
            suff = "repeated_pattern"

        summary = self._build_summary(
            analysis_key=AnalysisKey.VALIDATION_SEEKING,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=non_cand,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=0,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Kandidat validasi emosional cocok 1-ke-1 dengan pesan pencocokan 6 pola regex.",
        )
        return refs, summary

    def _extract_double_text(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        total_evaluated = 0
        single_runs = 0
        multi_non_qualifying = 0
        anomaly_count = 0
        candidates: List[_CandidateSpec] = []

        for sender in self._participants:
            current_run: List[int] = []

            def _flush_run(run_t_indices: List[int]) -> None:
                nonlocal total_evaluated, single_runs, multi_non_qualifying, anomaly_count
                if not run_t_indices:
                    return
                total_evaluated += 1
                if len(run_t_indices) == 1:
                    single_runs += 1
                    return
                gaps_min: List[float] = []
                incompatible = False
                for j in range(len(run_t_indices) - 1):
                    m1 = self._messages[run_t_indices[j]]
                    m2 = self._messages[run_t_indices[j + 1]]
                    delta_sec = _compute_compatible_delta(m1.timestamp, m2.timestamp)
                    if delta_sec is None:
                        incompatible = True
                        break
                    gaps_min.append(delta_sec / 60.0)
                if incompatible or not all(g < 30.0 for g in gaps_min):
                    multi_non_qualifying += 1
                    return
                has_neg = any(g < 0.0 for g in gaps_min)
                if has_neg:
                    anomaly_count += 1
                m_first = self._messages[run_t_indices[0]]
                m_last = self._messages[run_t_indices[-1]]
                span_sec = (m_last.timestamp - m_first.timestamp).total_seconds()
                max_gap = max(gaps_min)
                src_indices = tuple(self._text_to_source_index[t] for t in run_t_indices)
                detail = (
                    f"run_len={len(run_t_indices)};max_gap_minutes={max_gap:.2f};"
                    f"span_seconds={span_sec:.2f}"
                )
                if has_neg:
                    detail += ";anomaly=negative_timestamp_delta"
                candidates.append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.DOUBLE_TEXT,
                        unit_type="message_sequence",
                        evidence_subtype="double_text_run",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.DOUBLE_TEXT],
                        message_indices=src_indices,
                        anchor_position=0,
                        sender=sender,
                        reason=(
                            f"Rangkaian kirim ulang {sender} ({len(run_t_indices)} pesan, "
                            f"rentang {span_sec / 60.0:.2f} menit)"
                        ),
                        rule_detail=detail,
                        rank_score=float(len(run_t_indices) * 10000) - min(max(span_sec, 0.0), 9999.0),
                        group_bucket=sender,
                    )
                )

            for t_idx, msg in enumerate(self._messages):
                if msg.sender == sender:
                    current_run.append(t_idx)
                else:
                    _flush_run(current_run)
                    current_run = []
            _flush_run(current_run)

        c_count = len(candidates)
        non_cand = multi_non_qualifying + single_runs
        selected = self._select_sender_round_robin(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        if c_count == 0:
            suff = "none"
        elif c_count == 1:
            suff = "single_observation"
        elif c_count < self._config.min_pattern_threshold:
            suff = "low_sample"
        else:
            suff = "repeated_pattern"

        summary = self._build_summary(
            analysis_key=AnalysisKey.DOUBLE_TEXT,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=non_cand,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=anomaly_count,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Rangkaian kirim ulang <30 menit mencakup flush akhir per peserta.",
            subgroup_counts=(
                ("multi_message_run_not_qualifying", multi_non_qualifying),
                ("qualifying_run", c_count),
                ("single_message_run", single_runs),
            ),
        )
        return refs, summary

    def _extract_emotion_timeline(self) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        month_totals: Dict[str, int] = {}
        text_items: List[Tuple[int, Message]] = []
        for t_idx, msg in enumerate(self._messages):
            if getattr(msg, "message_type", MessageType.TEXT) != MessageType.TEXT:
                continue
            text_items.append((t_idx, msg))
            mk = msg.timestamp.strftime("%Y-%m")
            month_totals[mk] = month_totals.get(mk, 0) + 1

        qualifying_months = {mk for mk, cnt in month_totals.items() if cnt >= MIN_MONTHLY_MESSAGES}
        total_evaluated = len(text_items)
        candidates: List[_CandidateSpec] = []

        for t_idx, msg in text_items:
            pos_hits, neg_hits = _extract_lexical_signals(msg.content)
            if pos_hits == 0 and neg_hits == 0:
                continue
            mk = msg.timestamp.strftime("%Y-%m")
            is_qual = mk in qualifying_months
            src_idx = self._text_to_source_index[t_idx]
            candidates.append(
                _CandidateSpec(
                    analysis_key=AnalysisKey.EMOTION_TIMELINE,
                    unit_type="message",
                    evidence_subtype="lexical_signal_message",
                    attribution_scope="participant",
                    evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.EMOTION_TIMELINE],
                    message_indices=(src_idx,),
                    anchor_position=0,
                    sender=msg.sender,
                    reason=(
                        f"Sinyal leksikal bulan {mk} ({msg.sender}: pos={pos_hits}, neg={neg_hits})"
                    ),
                    rule_detail=(
                        f"month={mk};qualifying={str(is_qual).lower()};"
                        f"pos_hits={pos_hits};neg_hits={neg_hits}"
                    ),
                    rank_score=float(
                        (10000 if is_qual else 0)
                        + (pos_hits + neg_hits) * 100
                        + (1 if (pos_hits > 0 and neg_hits > 0) else 0)
                    ),
                    group_bucket=f"{mk}\x00{msg.sender}",
                )
            )

        c_count = len(candidates)
        neutral_count = total_evaluated - c_count
        selected = self._select_emotion_timeline(candidates, self._config.max_refs_per_analysis)
        refs = [self._materialize_candidate(c) for c in selected]

        if c_count == 0:
            suff = "no_lexical_signals"
        elif len(qualifying_months) < 2:
            suff = "insufficient_qualifying_months"
        else:
            suff = "qualifying_timeline_provenance"

        summary = self._build_summary(
            analysis_key=AnalysisKey.EMOTION_TIMELINE,
            total_evaluated_units=total_evaluated,
            total_candidate_count=c_count,
            non_candidate_count=neutral_count,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=0,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note="Referensi lini masa emosi hanya menyertakan metadata struktural tanpa cuplikan isi pesan.",
            subgroup_counts=(("lexical_signal", c_count), ("neutral_text", neutral_count)),
        )
        return refs, summary

    def _extract_relationship_stage(
        self,
        *,
        findings: Optional[Dict[str, Any]],
        classification_completed: bool,
    ) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        if classification_completed:
            assert isinstance(findings, dict)
            classification_available = bool(findings["classification_available"])
            if not classification_available:
                summary = self._build_summary(
                    analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                    total_evaluated_units=0,
                    total_candidate_count=0,
                    non_candidate_count=None,
                    refs=(),
                    untraced_metric_count=0,
                    anomaly_candidate_count=0,
                    sufficiency_status="unavailable",
                    evidence_available=False,
                    unavailable_reason="non_dyad_classification_unavailable",
                    provenance_note="Klasifikasi pola relasional tidak tersedia karena jumlah peserta bukan tepat dua.",
                    driver_coverage=(),
                    distinct_scoring_direct_driver_count=None,
                    returned_scoring_direct_driver_count=None,
                    classification_status="unavailable",
                )
                return [], summary
            classification_status = "completed"
        else:
            if len(self._participants) != 2:
                summary = self._build_summary(
                    analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                    total_evaluated_units=0,
                    total_candidate_count=0,
                    non_candidate_count=None,
                    refs=(),
                    untraced_metric_count=0,
                    anomaly_candidate_count=0,
                    sufficiency_status="unavailable",
                    evidence_available=False,
                    unavailable_reason="non_dyad_classification_unavailable",
                    provenance_note="Ekstraksi mandiri tidak tersedia karena membutuhkan tepat dua peserta unik.",
                    driver_coverage=(),
                    distinct_scoring_direct_driver_count=None,
                    returned_scoring_direct_driver_count=None,
                    classification_status="unavailable",
                )
                return [], summary
            classification_status = "standalone_not_executed"

        a, b = self._participants[0], self._participants[1]
        is_completed = classification_status == "completed"
        candidates_by_driver: Dict[str, List[_CandidateSpec]] = {
            d: [] for d in STAGE_DRIVER_ORDER[:5]
        }
        anomaly_count = 0

        # 1. duration_span
        dur_mixed_tz = False
        dur_days: Optional[int] = None
        if len(self._messages) >= 1:
            first_m = self._messages[0]
            last_m = self._messages[-1]
            span_compat = _compute_compatible_delta(first_m.timestamp, last_m.timestamp)
            src_first = self._text_to_source_index[0]
            src_last = self._text_to_source_index[-1]
            unit_type_dur = "message_pair" if len(self._messages) >= 2 else "message"
            indices_dur = (src_first, src_last) if len(self._messages) >= 2 else (src_first,)
            if span_compat is None:
                dur_mixed_tz = True
                anomaly_count += 1
                dur_detail = "driver=duration_span;duration_days=unavailable;anomaly=mixed_timezone_endpoints"
                dur_reason = "Rentang waktu percakapan memiliki zona waktu campuran pada ujung awal/akhir"
            else:
                dur_days = (last_m.timestamp - first_m.timestamp).days
                dur_detail = f"driver=duration_span;duration_days={dur_days}"
                if dur_days < 0:
                    anomaly_count += 1
                    dur_detail += ";anomaly=negative_timestamp_delta"
                dur_reason = f"Rentang percakapan dari awal ke akhir ({dur_days} hari)"
            candidates_by_driver["duration_span"].append(
                _CandidateSpec(
                    analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                    unit_type=unit_type_dur,
                    evidence_subtype="duration_span",
                    attribution_scope="conversation",
                    evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.RELATIONSHIP_STAGE],
                    message_indices=indices_dur,
                    anchor_position=0,
                    sender=first_m.sender,
                    reason=dur_reason,
                    rule_detail=dur_detail,
                    rank_score=1.0,
                    group_bucket="__conversation__",
                )
            )

        # 2. response_asymmetry_pair (adjacent pairs, <= 1440m, no lower-bound guard)
        skipped_rt_mixed = 0
        rt_a_vals: List[float] = []
        rt_b_vals: List[float] = []
        for t_idx in range(1, len(self._messages)):
            prev_m = self._messages[t_idx - 1]
            curr_m = self._messages[t_idx]
            if prev_m.sender == curr_m.sender:
                continue
            delta_sec = _compute_compatible_delta(prev_m.timestamp, curr_m.timestamp)
            if delta_sec is None:
                skipped_rt_mixed += 1
                continue
            delta_min = delta_sec / 60.0
            if delta_min <= 1440.0:
                if delta_min < 0.0:
                    anomaly_count += 1
                if curr_m.sender == a:
                    rt_a_vals.append(delta_min)
                elif curr_m.sender == b:
                    rt_b_vals.append(delta_min)
                src_prev = self._text_to_source_index[t_idx - 1]
                src_curr = self._text_to_source_index[t_idx]
                detail = f"driver=response_asymmetry_pair;delta_minutes={delta_min:.2f}"
                if delta_min < 0.0:
                    detail += ";anomaly=negative_timestamp_delta"
                candidates_by_driver["response_asymmetry_pair"].append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                        unit_type="message_pair",
                        evidence_subtype="response_asymmetry_pair",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.RELATIONSHIP_STAGE],
                        message_indices=(src_prev, src_curr),
                        anchor_position=1,
                        sender=curr_m.sender,
                        reason=(
                            f"Pasangan asimetri respons {curr_m.sender} "
                            f"terhadap {prev_m.sender} ({delta_min:.2f} menit)"
                        ),
                        rule_detail=detail,
                        rank_score=float(delta_sec),
                        group_bucket=curr_m.sender,
                    )
                )

        # 3. double_text_non_trailing (trailing run intentionally NOT flushed; parity with classifier.py)
        skipped_dt_mixed = 0
        dt_a_count = 0
        dt_b_count = 0
        for sender in (a, b):
            current_seq: List[int] = []
            for t_idx, msg in enumerate(self._messages):
                if msg.sender == sender:
                    current_seq.append(t_idx)
                else:
                    if len(current_seq) >= 2:
                        gaps_min: List[float] = []
                        incompatible = False
                        for j in range(len(current_seq) - 1):
                            d_sec = _compute_compatible_delta(
                                self._messages[current_seq[j]].timestamp,
                                self._messages[current_seq[j + 1]].timestamp,
                            )
                            if d_sec is None:
                                incompatible = True
                                break
                            gaps_min.append(d_sec / 60.0)
                        if incompatible:
                            skipped_dt_mixed += 1
                        elif all(g < 30.0 for g in gaps_min):
                            if sender == a:
                                dt_a_count += 1
                            else:
                                dt_b_count += 1
                            has_neg = any(g < 0.0 for g in gaps_min)
                            if has_neg:
                                anomaly_count += 1
                            m_first = self._messages[current_seq[0]]
                            m_last = self._messages[current_seq[-1]]
                            span_sec = (m_last.timestamp - m_first.timestamp).total_seconds()
                            max_gap = max(gaps_min)
                            src_indices = tuple(self._text_to_source_index[t] for t in current_seq)
                            detail = (
                                f"driver=double_text_non_trailing;run_len={len(current_seq)};"
                                f"max_gap_minutes={max_gap:.2f}"
                            )
                            if has_neg:
                                detail += ";anomaly=negative_timestamp_delta"
                            candidates_by_driver["double_text_non_trailing"].append(
                                _CandidateSpec(
                                    analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                                    unit_type="message_sequence",
                                    evidence_subtype="double_text_non_trailing",
                                    attribution_scope="participant",
                                    evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.RELATIONSHIP_STAGE],
                                    message_indices=src_indices,
                                    anchor_position=0,
                                    sender=sender,
                                    reason=(
                                        f"Rangkaian non-trailing {sender} ({len(current_seq)} pesan)"
                                    ),
                                    rule_detail=detail,
                                    rank_score=float(len(current_seq) * 10000)
                                    - min(max(span_sec, 0.0), 9999.0),
                                    group_bucket=sender,
                                )
                            )
                    current_seq = []

        # 4. validation_3pattern (3 regexes matching classifier.py:194-207)
        val_a_count = 0
        val_b_count = 0
        for t_idx, msg in enumerate(self._messages):
            if msg.sender not in (a, b):
                continue
            hits = [
                idx
                for idx, pat in enumerate(_COMPILED_CLASSIFIER_VALIDATION_PATTERNS)
                if pat.search(msg.content)
            ]
            if hits:
                if msg.sender == a:
                    val_a_count += 1
                else:
                    val_b_count += 1
                src_idx = self._text_to_source_index[t_idx]
                candidates_by_driver["validation_3pattern"].append(
                    _CandidateSpec(
                        analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                        unit_type="message",
                        evidence_subtype="validation_3pattern",
                        attribution_scope="participant",
                        evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.RELATIONSHIP_STAGE],
                        message_indices=(src_idx,),
                        anchor_position=0,
                        sender=msg.sender,
                        reason=f"Pola validasi 3-aturan {msg.sender} ({len(hits)} pola)",
                        rule_detail=f"driver=validation_3pattern;pattern_indices={','.join(map(str, hits))}",
                        rank_score=float(len(hits) * 1000 + min(msg.word_count, 999)),
                        group_bucket=msg.sender,
                    )
                )

        # 5. initiation_episode_opening (non-scoring auxiliary driver)
        for ep in self._segmentation_result.episodes:
            if ep.is_left_censored:
                continue
            gap_sec = float(ep.preceding_gap_seconds if ep.preceding_gap_seconds is not None else 0.0)
            candidates_by_driver["initiation_episode_opening"].append(
                _CandidateSpec(
                    analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
                    unit_type="episode_opening",
                    evidence_subtype="initiation_episode_opening",
                    attribution_scope="participant",
                    evidence_role=ANALYSIS_ROLE_MAP[AnalysisKey.RELATIONSHIP_STAGE],
                    message_indices=(ep.opening_activity_index,),
                    anchor_position=0,
                    sender=ep.opening_activity_sender,
                    reason=(
                        f"Pembukaan episode {ep.episode_id} oleh {ep.opening_activity_sender} "
                        f"(diagnostik non-skor)"
                    ),
                    rule_detail=(
                        f"driver=initiation_episode_opening;episode={ep.episode_id};"
                        f"preceding_gap_seconds={gap_sec:.2f}"
                    ),
                    rank_score=gap_sec,
                    group_bucket=ep.opening_activity_sender,
                )
            )

        selected = self._select_relationship_stage(
            candidates_by_driver, self._config.max_refs_per_analysis
        )
        refs = [self._materialize_candidate(c) for c in selected]

        # Count disjoint returned refs per driver_key
        returned_by_driver: Dict[str, int] = {d: 0 for d in STAGE_DRIVER_ORDER}
        for r in refs:
            returned_by_driver[r.evidence_subtype] = returned_by_driver.get(r.evidence_subtype, 0) + 1

        # Aggregate-only driver counts (matching classifier.py:209-231)
        total_a = sum(1 for m in self._messages if m.sender == a)
        total_b = sum(1 for m in self._messages if m.sender == b)
        pos_total = 0
        neg_total = 0
        for msg in self._messages:
            cl = msg.content.lower()
            pos_total += sum(cl.count(w) for w in _CLASSIFIER_POS_WORDS)
            neg_total += sum(cl.count(w) for w in _CLASSIFIER_NEG_WORDS)

        # Build 7-driver StageDriverProvenance tuple
        driver_entries: List[StageDriverProvenance] = []

        # duration_span
        if len(self._messages) == 0:
            dur_summary = "no_messages"
            dur_note = "Tidak ada pesan untuk rentang durasi percakapan."
        elif dur_mixed_tz:
            dur_summary = "unavailable (mixed_timezone_endpoints)"
            dur_note = (
                "Ujung awal/akhir bertipe zona waktu campuran; ekstraksi mandiri menyertakan pointer "
                "struktural, sedangkan classifier.py:226 menimbulkan TypeError pada eksekusi terintegrasi."
            )
        elif is_completed:
            dur_summary = f"duration_days={dur_days}"
            dur_note = "Rentang waktu percakapan tingkat obrolan (__conversation__)."
        else:
            dur_summary = f"unexecuted_standalone (structural_span_days={dur_days})"
            dur_note = "Ekstraksi struktural mandiri; skor classifier belum dieksekusi."
        driver_entries.append(
            StageDriverProvenance(
                driver_key="duration_span",
                provenance_status="direct_message_refs",
                used_in_stage_scoring=True,
                candidate_count=len(candidates_by_driver["duration_span"]),
                returned_count=returned_by_driver["duration_span"],
                metric_value_summary=dur_summary,
                note=dur_note,
            )
        )

        # response_asymmetry_pair
        rt_note = (
            f"Pasangan lintas pengirim valid <=1440m; {skipped_rt_mixed} pasangan zona waktu campuran dilewati "
            "(classifier.py:171 menimbulkan TypeError jika terintegrasi)."
            if skipped_rt_mixed > 0
            else "Pasangan balasan bersebelahan <=1440m dengan anchor pengirim balasan."
        )
        driver_entries.append(
            StageDriverProvenance(
                driver_key="response_asymmetry_pair",
                provenance_status="direct_message_refs",
                used_in_stage_scoring=True,
                candidate_count=len(candidates_by_driver["response_asymmetry_pair"]),
                returned_count=returned_by_driver["response_asymmetry_pair"],
                metric_value_summary=(
                    f"pairs_{a}={len(rt_a_vals)};pairs_{b}={len(rt_b_vals)}"
                    if is_completed
                    else f"unexecuted_standalone (pairs_{a}={len(rt_a_vals)}, pairs_{b}={len(rt_b_vals)})"
                ),
                note=rt_note,
            )
        )

        # double_text_non_trailing
        dt_note = (
            f"Run non-trailing <30m; {skipped_dt_mixed} run zona waktu campuran dilewati "
            "(classifier.py:185 menimbulkan TypeError jika terintegrasi)."
            if skipped_dt_mixed > 0
            else "Run berurutan pengirim sama non-trailing dengan semua jeda <30m."
        )
        driver_entries.append(
            StageDriverProvenance(
                driver_key="double_text_non_trailing",
                provenance_status="direct_message_refs",
                used_in_stage_scoring=True,
                candidate_count=len(candidates_by_driver["double_text_non_trailing"]),
                returned_count=returned_by_driver["double_text_non_trailing"],
                metric_value_summary=(
                    f"runs_{a}={dt_a_count};runs_{b}={dt_b_count}"
                    if is_completed
                    else f"unexecuted_standalone (runs_{a}={dt_a_count}, runs_{b}={dt_b_count})"
                ),
                note=dt_note,
            )
        )

        # validation_3pattern
        driver_entries.append(
            StageDriverProvenance(
                driver_key="validation_3pattern",
                provenance_status="direct_message_refs",
                used_in_stage_scoring=True,
                candidate_count=len(candidates_by_driver["validation_3pattern"]),
                returned_count=returned_by_driver["validation_3pattern"],
                metric_value_summary=(
                    f"hits_{a}={val_a_count};hits_{b}={val_b_count}"
                    if is_completed
                    else f"unexecuted_standalone (hits_{a}={val_a_count}, hits_{b}={val_b_count})"
                ),
                note="3 pola validasi spesifik classifier.py:194-207.",
            )
        )

        # initiation_episode_opening (NON-scoring)
        driver_entries.append(
            StageDriverProvenance(
                driver_key="initiation_episode_opening",
                provenance_status="direct_message_refs",
                used_in_stage_scoring=False,
                candidate_count=len(candidates_by_driver["initiation_episode_opening"]),
                returned_count=returned_by_driver["initiation_episode_opening"],
                metric_value_summary=(
                    f"gap_openings={len(candidates_by_driver['initiation_episode_opening'])}"
                    if is_completed
                    else f"unexecuted_standalone (gap_openings={len(candidates_by_driver['initiation_episode_opening'])})"
                ),
                note="Dimensi pembukaan episode non-skor (Fase B saja jika Fase A habis).",
            )
        )

        # message_volume_ratio (aggregate_only | unavailable)
        vol_status = "aggregate_only" if total_b > 0 else "unavailable"
        driver_entries.append(
            StageDriverProvenance(
                driver_key="message_volume_ratio",
                provenance_status=vol_status,
                used_in_stage_scoring=True,
                candidate_count=0,
                returned_count=0,
                metric_value_summary=(
                    f"total_{a}={total_a};total_{b}={total_b}"
                    if is_completed
                    else f"unexecuted_standalone (total_{a}={total_a}, total_{b}={total_b})"
                ),
                note="Rasio volume pesan dihitung pada tingkat agregat percakapan.",
            )
        )

        # sentiment_lexical_polarity (aggregate_only | unavailable)
        sent_status = "aggregate_only" if (pos_total + neg_total) > 0 else "unavailable"
        driver_entries.append(
            StageDriverProvenance(
                driver_key="sentiment_lexical_polarity",
                provenance_status=sent_status,
                used_in_stage_scoring=True,
                candidate_count=0,
                returned_count=0,
                metric_value_summary=(
                    f"pos={pos_total};neg={neg_total}"
                    if is_completed
                    else f"unexecuted_standalone (pos={pos_total}, neg={neg_total})"
                ),
                note="Polaritas leksikal dihitung pada tingkat agregat seluruh pesan.",
            )
        )

        driver_coverage = tuple(driver_entries)
        total_cand = sum(
            len(candidates_by_driver[d]) for d in STAGE_DRIVER_ORDER[:5]
        )

        if is_completed:
            scoring_direct = [
                d
                for d in driver_coverage
                if d.provenance_status == "direct_message_refs" and d.used_in_stage_scoring
            ]
            distinct_scoring = sum(1 for d in scoring_direct if d.candidate_count >= 1)
            returned_scoring = sum(1 for d in scoring_direct if d.returned_count >= 1)
            if distinct_scoring < 2:
                suff = "sparse_driver_evidence"
            elif returned_scoring < 2:
                suff = "multi_driver_candidates_not_all_returned"
            else:
                suff = "multi_driver_heuristic_support"
            note = (
                "Pemanggil terpercaya menyatakan klasifikasi selesai; bukti pesan terpisah per driver "
                "dengan metrik agregat tercatat pada driver_coverage."
            )
        else:
            distinct_scoring = None
            returned_scoring = None
            suff = "standalone_extraction_only"
            note = (
                "Ekstraksi mandiri tanpa deklarasi eksekusi classifier (classification_completed=False); "
                "scoring tidak dijalankan dan hitungan driver skor diset None."
            )

        summary = self._build_summary(
            analysis_key=AnalysisKey.RELATIONSHIP_STAGE,
            total_evaluated_units=7,
            total_candidate_count=total_cand,
            non_candidate_count=None,
            refs=refs,
            untraced_metric_count=0,
            anomaly_candidate_count=anomaly_count,
            sufficiency_status=suff,
            evidence_available=True,
            unavailable_reason=None,
            provenance_note=note,
            driver_coverage=driver_coverage,
            distinct_scoring_direct_driver_count=distinct_scoring,
            returned_scoring_direct_driver_count=returned_scoring,
            classification_status=classification_status,
        )
        return refs, summary

    # ------------------------------------------------------------------
    # Public Retrieval, Batch Enrichment, & Resolver API
    # ------------------------------------------------------------------

    def build_evidence_for_analysis(
        self,
        analysis_key: str,
        *,
        findings: Optional[Dict[str, Any]] = None,
        classification_completed: bool = False,
    ) -> Tuple[List[EvidenceRef], EvidenceSummary]:
        """Validate caller contract and deterministically build (evidence_refs, evidence_summary)."""
        if not isinstance(analysis_key, str) or analysis_key not in ANALYSIS_KEYS:
            raise ValueError(f"Unsupported or unknown analysis_key: {analysis_key!r}")
        if type(classification_completed) is not bool:
            raise ValueError(
                f"classification_completed must be a strict bool, got {type(classification_completed).__name__}"
            )

        if classification_completed:
            if analysis_key != AnalysisKey.RELATIONSHIP_STAGE:
                raise ValueError(
                    f"classification_completed=True is only permitted for {AnalysisKey.RELATIONSHIP_STAGE!r}, "
                    f"got {analysis_key!r}"
                )
            if not isinstance(findings, dict) or type(findings.get("classification_available")) is not bool:
                raise ValueError(
                    "classification_completed=True requires findings dict with boolean 'classification_available'"
                )

        if not self._config.enabled:
            is_stage = analysis_key == AnalysisKey.RELATIONSHIP_STAGE
            summary = self._build_summary(
                analysis_key=analysis_key,
                total_evaluated_units=0,
                total_candidate_count=0,
                non_candidate_count=None if is_stage else 0,
                refs=(),
                untraced_metric_count=0,
                anomaly_candidate_count=0,
                sufficiency_status="unavailable",
                evidence_available=False,
                unavailable_reason="evidence_retrieval_disabled",
                provenance_note="Pengambilan bukti dinonaktifkan oleh EvidenceConfig(enabled=False).",
                driver_coverage=() if is_stage else None,
                distinct_scoring_direct_driver_count=None,
                returned_scoring_direct_driver_count=None,
                classification_status="unavailable" if is_stage else None,
            )
            return [], summary

        if analysis_key == AnalysisKey.INITIATION_BALANCE:
            return self._extract_initiation_balance()
        if analysis_key == AnalysisKey.RESPONSE_TIME:
            return self._extract_response_time()
        if analysis_key == AnalysisKey.MESSAGE_LENGTH:
            return self._extract_message_length()
        if analysis_key == AnalysisKey.QUESTION_PATTERNS:
            return self._extract_question_patterns()
        if analysis_key == AnalysisKey.REPETITION_PATTERNS:
            return self._extract_repetition_patterns(findings)
        if analysis_key == AnalysisKey.VALIDATION_SEEKING:
            return self._extract_validation_seeking()
        if analysis_key == AnalysisKey.DOUBLE_TEXT:
            return self._extract_double_text()
        if analysis_key == AnalysisKey.EMOTION_TIMELINE:
            return self._extract_emotion_timeline()
        return self._extract_relationship_stage(
            findings=findings,
            classification_completed=classification_completed,
        )

    def enrich_results(
        self,
        results: Sequence[AnalysisResult],
        *,
        classification_completed: bool = False,
    ) -> List[AnalysisResult]:
        """Validate signal + duplicate RELATIONSHIP_STAGE, then enrich results without partial mutation."""
        if type(classification_completed) is not bool:
            raise ValueError(
                f"classification_completed must be a strict bool, got {type(classification_completed).__name__}"
            )
        stage_count = sum(
            1 for result in results if result.key == AnalysisKey.RELATIONSHIP_STAGE
        )
        if stage_count > 1:
            raise ValueError(
                f"enrich_results() accepts at most one {AnalysisKey.RELATIONSHIP_STAGE} result, "
                f"got {stage_count}"
            )

        computed: List[Tuple[List[EvidenceRef], EvidenceSummary]] = []
        for result in results:
            is_stage = result.key == AnalysisKey.RELATIONSHIP_STAGE
            per_result_completed = classification_completed if is_stage else False
            refs, summary = self.build_evidence_for_analysis(
                result.key,
                findings=result.findings,
                classification_completed=per_result_completed,
            )
            computed.append((refs, summary))

        enriched: List[AnalysisResult] = []
        for result, (refs, summary) in zip(results, computed):
            result.evidence_refs = refs
            result.evidence_summary = summary
            enriched.append(result)
        return enriched

    def resolve_ref(self, ref: EvidenceRef) -> List[Message]:
        """Strict 16-step verification against bound in-memory _source_messages and config."""
        # Check 1: Type check (TypeError propagates out of try_resolve_ref)
        if not isinstance(ref, EvidenceRef):
            raise TypeError(f"Expected EvidenceRef, got {type(ref).__name__}")

        # Check 2: Closed vocabularies, subtype spec, unit type, attribution scope
        if ref.analysis_key not in ANALYSIS_KEYS:
            raise ValueError(f"Unknown analysis_key: {ref.analysis_key!r}")
        if ref.unit_type not in UNIT_TYPES:
            raise ValueError(f"Unknown unit_type: {ref.unit_type!r}")
        spec = CANONICAL_SUBTYPE_SPECS.get((ref.analysis_key, ref.evidence_subtype))
        if spec is None:
            raise ValueError(
                f"Unsupported (analysis_key, evidence_subtype) pair: "
                f"({ref.analysis_key!r}, {ref.evidence_subtype!r})"
            )
        if ref.unit_type not in spec.allowed_unit_types:
            raise ValueError(
                f"unit_type {ref.unit_type!r} not allowed for subtype {ref.evidence_subtype!r}"
            )
        if ref.attribution_scope not in ATTRIBUTION_SCOPES or ref.attribution_scope != spec.attribution_scope:
            raise ValueError(
                f"attribution_scope {ref.attribution_scope!r} does not match expected {spec.attribution_scope!r}"
            )

        # Check 3: index_scope match
        if ref.index_scope != self._index_scope:
            raise ValueError(
                f"index_scope {ref.index_scope!r} does not match retriever index_scope {self._index_scope!r}"
            )

        # Check 4: Indices validity & bounds
        if (
            isinstance(ref.message_indices, (str, bytes))
            or not isinstance(ref.message_indices, (tuple, list))
            or len(ref.message_indices) == 0
        ):
            raise ValueError("message_indices must be a non-empty sequence of ints")
        for idx in ref.message_indices:
            if isinstance(idx, bool) or not isinstance(idx, int):
                raise ValueError(f"message_indices entries must be ints (not bool), got {idx!r}")
        for k in range(len(ref.message_indices) - 1):
            if ref.message_indices[k] >= ref.message_indices[k + 1]:
                raise ValueError("message_indices must be strictly increasing")
        if isinstance(ref.message_index, bool) or not isinstance(ref.message_index, int):
            raise ValueError(f"message_index must be an int (not bool), got {ref.message_index!r}")

        n_src = len(self._source_messages)
        for idx in ref.message_indices:
            if idx < 0 or idx >= n_src:
                raise IndexError(f"message index {idx} out of bounds for {n_src} source messages")
        if ref.message_index < 0 or ref.message_index >= n_src:
            raise IndexError(f"anchor message_index {ref.message_index} out of bounds for {n_src} source messages")

        # Check 5: Unit cardinality & message_ids length
        n_mem = len(ref.message_indices)
        if ref.unit_type in ("message", "episode_opening") and n_mem != 1:
            raise ValueError(f"{ref.unit_type} requires exactly 1 index, got {n_mem}")
        if ref.unit_type == "message_pair" and n_mem != 2:
            raise ValueError(f"message_pair requires exactly 2 indices, got {n_mem}")
        if ref.unit_type == "message_sequence" and n_mem < 2:
            raise ValueError(f"message_sequence requires >= 2 indices, got {n_mem}")
        if isinstance(ref.message_ids, (str, bytes)) or not isinstance(ref.message_ids, (tuple, list)):
            raise ValueError("message_ids must be a tuple or list")
        if len(ref.message_ids) != n_mem:
            raise ValueError(
                f"message_ids length ({len(ref.message_ids)}) != message_indices length ({n_mem})"
            )

        # Check 6: Canonical anchor position
        expected_anchor_idx = ref.message_indices[spec.anchor_position]
        if ref.message_index != expected_anchor_idx:
            raise ValueError(
                f"message_index {ref.message_index} != expected anchor at position "
                f"{spec.anchor_position} ({expected_anchor_idx})"
            )

        # Check 7: Deterministic evidence_id
        expected_eid = _build_evidence_id(
            ref.analysis_key,
            ref.index_scope,
            ref.unit_type,
            ref.evidence_subtype,
            tuple(ref.message_indices),
        )
        if ref.evidence_id != expected_eid:
            raise ValueError(f"evidence_id mismatch: {ref.evidence_id!r} != {expected_eid!r}")

        # Check 8: Member & anchor source message_id
        resolved = [self._source_messages[i] for i in ref.message_indices]
        anchor = self._source_messages[ref.message_index]
        if [m.message_id for m in resolved] != list(ref.message_ids):
            raise KeyError("message_ids do not match source messages")
        if anchor.message_id != ref.message_id:
            raise KeyError(
                f"anchor message_id mismatch: {ref.message_id!r} != {anchor.message_id!r}"
            )

        # Check 9: Anchor & end-message timestamp / closed tz_note (fail-closed)
        try:
            exp_aware, exp_tz_note = _resolve_anchor_tz_metadata(anchor)
            _validate_wellformed_datetime(resolved[-1].timestamp)
        except Exception as exc:
            raise ValueError(f"Invalid source timestamp metadata: {exc}") from exc

        if (
            not isinstance(ref.timestamp, str)
            or not isinstance(ref.end_timestamp, str)
            or type(ref.timezone_aware) is not bool
            or not isinstance(ref.tz_note, str)
        ):
            raise ValueError("Timestamp/tz metadata fields on EvidenceRef have invalid types")
        if ref.tz_note not in ALL_VALID_TZ_NOTES:
            raise ValueError(f"Unclosed/disallowed tz_note: {ref.tz_note!r}")
        try:
            parsed_anchor_ts = datetime.fromisoformat(ref.timestamp)
            parsed_end_ts = datetime.fromisoformat(ref.end_timestamp)
        except ValueError as exc:
            raise ValueError(f"Malformed ISO-8601 timestamp on EvidenceRef: {exc}") from exc

        if parsed_anchor_ts.tzinfo is not None and parsed_anchor_ts.utcoffset() is None:
            raise ValueError("Anchor timestamp has partial tzinfo without utcoffset")
        if parsed_end_ts.tzinfo is not None and parsed_end_ts.utcoffset() is None:
            raise ValueError("End timestamp has partial tzinfo without utcoffset")

        if ref.timestamp != anchor.timestamp.isoformat():
            raise ValueError("timestamp string does not match source anchor timestamp")
        if ref.end_timestamp != resolved[-1].timestamp.isoformat():
            raise ValueError("end_timestamp string does not match source end message timestamp")
        if _is_actually_aware(parsed_anchor_ts) != exp_aware:
            raise ValueError("Parsed anchor timestamp awareness mismatches source awareness")
        if _is_actually_aware(parsed_end_ts) != _is_actually_aware(resolved[-1].timestamp):
            raise ValueError("Parsed end_timestamp awareness mismatches source end message awareness")
        if ref.timezone_aware != exp_aware:
            raise ValueError("timezone_aware does not match resolved anchor awareness")
        if ref.tz_note != exp_tz_note:
            raise ValueError(f"tz_note {ref.tz_note!r} does not match expected {exp_tz_note!r}")

        # Check 10: Span coordinates, anchor message_type, anchor sender
        exp_start_line = resolved[0].line_number
        exp_end_line = (
            resolved[-1].end_line_number
            if resolved[-1].end_line_number > 0
            else resolved[-1].line_number
        )
        if ref.line_number != exp_start_line or ref.end_line_number != exp_end_line:
            raise ValueError("line_number / end_line_number do not match source span")
        if ref.message_type != anchor.message_type.value:
            raise ValueError("message_type does not match source anchor message_type")
        if ref.sender != anchor.sender:
            raise ValueError("sender does not match source anchor sender")

        # Check 11: Span-derived participants tuple
        exp_participants = tuple(dict.fromkeys(m.sender for m in resolved))
        if ref.participants != exp_participants:
            raise ValueError(
                f"participants {ref.participants!r} != expected {exp_participants!r}"
            )

        # Check 12: Anchor turn_id & episode_id
        if ref.turn_id != self._turn_id_by_index[ref.message_index]:
            raise ValueError("turn_id does not match segmentation assignment")
        if ref.episode_id != self._episode_id_by_index[ref.message_index]:
            raise ValueError("episode_id does not match segmentation assignment")

        # Check 13: provenance_complete
        exp_complete = all(bool(m.message_id) and m.line_number > 0 for m in resolved)
        if type(ref.provenance_complete) is not bool or ref.provenance_complete != exp_complete:
            raise ValueError("provenance_complete does not match source completeness")

        # Check 14: Snippet flag & EMOTION_TIMELINE invariant
        if type(ref.has_content_snippet) is not bool or ref.has_content_snippet != (
            ref.snippet is not None
        ):
            raise ValueError("has_content_snippet must equal (snippet is not None)")
        if ref.analysis_key == AnalysisKey.EMOTION_TIMELINE:
            if (
                ref.snippet is not None
                or ref.has_content_snippet
                or ref.context_before != ()
                or ref.context_between != ()
                or ref.context_after != ()
            ):
                raise ValueError(
                    "EMOTION_TIMELINE EvidenceRef must carry no snippet and empty context tuples"
                )

        # Check 15: ContextMessageRef per-element + deterministic selection check
        first_idx = ref.message_indices[0]
        last_idx = ref.message_indices[-1]
        member_set = frozenset(ref.message_indices)

        for group_name, group, pos_label in (
            ("context_before", ref.context_before, "before"),
            ("context_between", ref.context_between, "between"),
            ("context_after", ref.context_after, "after"),
        ):
            if isinstance(group, (str, bytes)) or not isinstance(group, (tuple, list)):
                raise ValueError(f"{group_name} must be a sequence")
            for ctx in group:
                if not isinstance(ctx, ContextMessageRef):
                    raise ValueError(f"Expected ContextMessageRef in {group_name}")
                if isinstance(ctx.message_index, bool) or not isinstance(ctx.message_index, int):
                    raise ValueError("ContextMessageRef.message_index must be int (not bool)")
                if ctx.message_index < 0 or ctx.message_index >= n_src:
                    raise IndexError(
                        f"ContextMessageRef index {ctx.message_index} out of bounds"
                    )
                if ctx.message_index in member_set:
                    raise ValueError("ContextMessageRef cannot point to a member message")
                if pos_label == "before" and not (ctx.message_index < first_idx):
                    raise ValueError("context_before index must be < first member index")
                if pos_label == "between" and not (first_idx < ctx.message_index < last_idx):
                    raise ValueError("context_between index must lie strictly inside member span")
                if pos_label == "after" and not (ctx.message_index > last_idx):
                    raise ValueError("context_after index must be > last member index")
                if ctx.position != pos_label:
                    raise ValueError(f"ContextMessageRef.position {ctx.position!r} != {pos_label!r}")
                if ctx.relative_offset != ctx.message_index - ref.message_index:
                    raise ValueError("ContextMessageRef.relative_offset must equal ctx_idx - anchor_idx")
                if type(ctx.has_content_snippet) is not bool or ctx.has_content_snippet != (
                    ctx.snippet is not None
                ):
                    raise ValueError("ContextMessageRef.has_content_snippet mismatches snippet presence")

                src = self._source_messages[ctx.message_index]
                if ctx.message_id != src.message_id:
                    raise KeyError("ContextMessageRef.message_id mismatches source message")
                src_end_line = src.end_line_number if src.end_line_number > 0 else src.line_number
                src_complete = bool(src.message_id) and src.line_number > 0
                if (
                    ctx.line_number != src.line_number
                    or ctx.end_line_number != src_end_line
                    or ctx.timestamp != src.timestamp.isoformat()
                    or ctx.sender != src.sender
                    or ctx.message_type != src.message_type.value
                    or ctx.episode_id != self._episode_id_by_index[ctx.message_index]
                    or ctx.turn_id != self._turn_id_by_index[ctx.message_index]
                    or ctx.provenance_complete != src_complete
                ):
                    raise ValueError("ContextMessageRef metadata mismatches source message or segmentation")

        if ref.analysis_key == AnalysisKey.EMOTION_TIMELINE:
            exp_before: Tuple[int, ...] = ()
            exp_between: Tuple[int, ...] = ()
            exp_after: Tuple[int, ...] = ()
        else:
            exp_before = self._expected_before_indices(first_idx, self._config.context_before)
            exp_between = self._expected_between_indices(
                first_idx,
                last_idx,
                member_set,
                self._config.max_context_between,
            )
            exp_after = self._expected_after_indices(last_idx, self._config.context_after)

        if tuple(c.message_index for c in ref.context_before) != exp_before:
            raise ValueError("context_before selection does not match bound config policy")
        if tuple(c.message_index for c in ref.context_between) != exp_between:
            raise ValueError("context_between selection does not match bound config policy")
        if tuple(c.message_index for c in ref.context_after) != exp_after:
            raise ValueError("context_after selection does not match bound config policy")

        # Check 16: Half-open [lo, hi) intervening counts & truncation flag
        lo = first_idx + 1
        hi = last_idx
        if hi <= lo:
            exp_total = 0
            exp_skipped = 0
        else:
            eligible_in_span = self._eligible_prefix[hi] - self._eligible_prefix[lo]
            eligible_members_in_span = sum(
                1 for i in ref.message_indices if lo <= i < hi and self._is_eligible_index(i)
            )
            exp_total = eligible_in_span - eligible_members_in_span
            exp_skipped = (
                0
                if self._config.include_system_in_context
                else (self._system_prefix[hi] - self._system_prefix[lo])
            )

        if (
            isinstance(ref.intervening_total_count, bool)
            or not isinstance(ref.intervening_total_count, int)
            or ref.intervening_total_count != exp_total
        ):
            raise ValueError("intervening_total_count does not match [lo, hi) eligible count")
        if (
            isinstance(ref.skipped_system_between_count, bool)
            or not isinstance(ref.skipped_system_between_count, int)
            or ref.skipped_system_between_count != exp_skipped
        ):
            raise ValueError("skipped_system_between_count does not match [lo, hi) system count")
        if type(ref.intervening_context_truncated) is not bool or ref.intervening_context_truncated != (
            len(ref.context_between) < exp_total
        ):
            raise ValueError("intervening_context_truncated does not match len(context_between) < exp_total")

        return resolved

    def try_resolve_ref(self, ref: EvidenceRef) -> Optional[List[Message]]:
        """Safe wrapper returning None on resolution errors while propagating TypeError."""
        try:
            return self.resolve_ref(ref)
        except (ValueError, KeyError, IndexError):
            return None


__all__ = [
    "ALL_VALID_TZ_NOTES",
    "ANALYSIS_KEYS",
    "ATTRIBUTION_SCOPES",
    "CANONICAL_SUBTYPE_SPECS",
    "CLASSIFIER_VALIDATION_PATTERN_STRINGS",
    "EvidenceConfig",
    "EvidenceRetriever",
    "FALLBACK_TZ_NOTES",
    "RECOGNIZED_PARSER_TZ_NOTES",
    "REPETITION_KEYWORDS",
    "SCORING_DIRECT_DRIVER_ORDER",
    "STAGE_DRIVER_ORDER",
    "SubtypeSpec",
    "UNIT_TYPES",
    "VALIDATION_PATTERN_STRINGS",
    "sanitize_text_for_preview",
]
