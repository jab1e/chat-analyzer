"""Text-based chat export parser."""

from datetime import date, datetime
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from ..models import LineDiagnostic, Message, MessageType, ParseReport
from ..temporal_primitives import (
    compute_compatible_delta,
    is_actually_aware,
    compare_compatible_timestamps,
)


def _parse_iso_datetime(date_or_iso: str) -> Optional[datetime]:
    """Parse ISO 8601 datetime string, handling Z suffix for UTC and py3.10+ compatibility.

    ``datetime.fromisoformat()`` does not accept a trailing ``Z`` suffix in Python < 3.11,
    so this helper normalizes the input before parsing: the ``Z`` suffix is replaced with
    ``+00:00`` to obtain an equivalent UTC-aware datetime.
    """
    ts = date_or_iso.strip()
    # Replace Z with +00:00 for UTC handling across Python versions
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(ts.replace(" ", "T"))
    except ValueError:
        return None


_INVISIBLE_MARKS_RE = re.compile(r"[\ufeff\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_SPECIAL_SPACES_RE = re.compile(r"[\u202f\u00a0]")
_URL_PREFIX_RE = re.compile(r"^(?:https?://|ftp://|mailto:)", re.IGNORECASE)
_PHYSICAL_LINE_RE = re.compile(r"([^\r\n]*)(\r\n|\r|\n)?")


def _normalize_line_with_index_map(raw_line: str) -> Tuple[str, List[int]]:
    """Strip invisible marks and normalize special spaces while mapping clean indices to raw_line."""
    clean_chars: List[str] = []
    raw_indices: List[int] = []
    for idx, ch in enumerate(raw_line):
        if _INVISIBLE_MARKS_RE.match(ch):
            continue
        clean_chars.append(" " if _SPECIAL_SPACES_RE.match(ch) else ch)
        raw_indices.append(idx)
    return "".join(clean_chars), raw_indices


def _split_physical_lines(content: str) -> List[Tuple[str, str]]:
    """Split text strictly on physical ASCII line endings (CRLF, CR, LF), retaining each delimiter."""
    lines: List[Tuple[str, str]] = []
    pos = 0
    length = len(content)
    while pos < length:
        match = _PHYSICAL_LINE_RE.match(content, pos)
        assert match is not None
        body, eol = match.group(1), match.group(2) or ""
        lines.append((body, eol))
        pos = match.end()
    return lines

# Hardened header-shape patterns (used for detection, inference, and parsing)
_WHATSAPP_IOS_RE = re.compile(
    r"^\[(\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})),\s*(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s*[APap][Mm])?)\]\s*(.*)$"
)
_WHATSAPP_ALT_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})),\s*(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s*[APap][Mm])?)\s*-\s*(.*)$"
)
_WHATSAPP_ID_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/(?:\d{4}|\d{2}))\s+(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s*[APap][Mm])?)\s*-\s*(.*)$"
)
_GENERIC_ISO_RE = re.compile(
    r"^\[?(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\]?\s+(.*)$"
)

_DELETED_PLACEHOLDERS = {
    "this message was deleted",
    "you deleted this message",
    "pesan ini telah dihapus",
    "anda menghapus pesan ini",
}

_OMITTED_MEDIA_MAP: Dict[str, Tuple[str, str]] = {
    "<media omitted>": ("unknown", "generic_omitted"),
    "<media tidak disertakan>": ("unknown", "generic_omitted"),
    "image omitted": ("image", "omitted"),
    "gambar tidak disertakan": ("image", "omitted"),
    "video omitted": ("video", "omitted"),
    "video tidak disertakan": ("video", "omitted"),
    "audio omitted": ("audio", "omitted"),
    "audio tidak disertakan": ("audio", "omitted"),
    "document omitted": ("document", "omitted"),
    "dokumen tidak disertakan": ("document", "omitted"),
    "sticker omitted": ("sticker", "omitted"),
    "stiker tidak disertakan": ("sticker", "omitted"),
    "gif omitted": ("gif", "omitted"),
    "gif tidak disertakan": ("gif", "omitted"),
    "contact card omitted": ("contact", "omitted"),
    "kartu kontak tidak disertakan": ("contact", "omitted"),
}

_ATTACHED_ANGLE_RE = re.compile(r"^<attached:\s*([^>]+)>$", re.IGNORECASE)
_ATTACHED_PAREN_RE = re.compile(r"^(.+?)\s*\(file attached\)$", re.IGNORECASE)

# Strict WhatsApp-convention actor/target token (no capitalization-only matching)
_WA_ACTOR = r"(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40})"
_WA_TARGET = r"(?:you|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40})"
_WA_NON_SELF_ACTOR = r"(?:\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40})"

_SYSTEM_EVENT_PATTERNS = [
    # 1. E2EE & Security Notices
    re.compile(
        r"^(?:Messages and calls are end-to-end encrypted\.|Pesan dan panggilan terenkripsi secara end-to-end\.)"
        r"(?: No one outside of this chat.*)?$"
    ),
    re.compile(
        rf"^(?:Your security code with {_WA_ACTOR} changed\.|Kode keamanan Anda dengan {_WA_ACTOR} telah berubah\.)"
        r"(?: Tap to learn more\.| Ketuk untuk info selengkapnya\.)?$"
    ),
    # 2. Group Creation
    re.compile(rf'^{_WA_ACTOR} (?:created group|membuat grup) "[^"]+"$'),
    # 3. Group Membership
    re.compile(r"^(?:You were added|Anda ditambahkan|You left|Anda keluar)$"),
    re.compile(
        rf"^{_WA_ACTOR} (?:added|menambahkan|removed|mengeluarkan) {_WA_TARGET}$"
    ),
    re.compile(
        rf"^{_WA_ACTOR} (?:joined using this group's invite link|joined from the community"
        r"|bergabung menggunakan tautan undangan grup ini|bergabung dari komunitas)$"
    ),
    re.compile(rf"^{_WA_NON_SELF_ACTOR} (?:left|keluar)$"),
    # 4. Group Metadata & Settings
    re.compile(
        rf'^{_WA_ACTOR} (?:changed the subject(?: from "[^"]+" to "[^"]+"| to "[^"]+")'
        r'|mengubah subjek(?: menjadi "[^"]+")?)$'
    ),
    re.compile(
        rf"^{_WA_ACTOR} (?:changed|deleted) this group's icon$"
        rf"|^{_WA_ACTOR} (?:mengubah|menghapus) ikon grup ini$"
    ),
    re.compile(
        rf"^{_WA_ACTOR} (?:changed|deleted) the group description$"
        rf"|^{_WA_ACTOR} (?:mengubah|menghapus) deskripsi grup$"
    ),
    re.compile(
        rf"^{_WA_ACTOR} (?:turned on|turned off|mengaktifkan|menonaktifkan) disappearing messages\.?.*$"
    ),
    # 5. Missed Call Notices
    re.compile(
        r"^(?:Missed (?:voice|video|group voice|group video) call|Panggilan (?:suara|video) tak terjawab)"
        r"(?:, (?:Tap to call back|Ketuk untuk menelepon kembali))?$"
    ),
]


def _normalize_line(raw_line: str) -> str:
    """Strip invisible Unicode marks and normalize special spaces without mutating raw_line."""
    cleaned = _INVISIBLE_MARKS_RE.sub("", raw_line)
    cleaned = _SPECIAL_SPACES_RE.sub(" ", cleaned)
    return cleaned.rstrip("\r\n")


def _expand_two_digit_year(yy: int) -> int:
    """Deterministic POSIX/strptime two-digit year pivot: 00-68 -> 2000-2068, 69-99 -> 1969-1999."""
    return 2000 + yy if yy <= 68 else 1900 + yy


def _validate_slash_date(a: int, b: int, y_str: str, order: str) -> Optional[date]:
    """Validate slash-separated date components under explicit 'dmy' or 'mdy' order."""
    year = _expand_two_digit_year(int(y_str)) if len(y_str) == 2 else int(y_str)
    day, month = (a, b) if order == "dmy" else (b, a)
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _parse_time_parts(time_str: str) -> Optional[Tuple[int, int, int]]:
    """Parse 12h/24h time strings with ':' or '.' separators and optional seconds."""
    ts = time_str.strip()
    ampm = None
    m_ampm = re.match(r"^(.+?)\s*([APap][Mm])$", ts)
    if m_ampm:
        ts = m_ampm.group(1).strip()
        ampm = m_ampm.group(2).upper()

    parts = re.split(r"[:.]", ts)
    if len(parts) not in (2, 3):
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        second = int(parts[2]) if len(parts) == 3 else 0
    except ValueError:
        return None

    if ampm is not None:
        if not (1 <= hour <= 12):
            return None
        if ampm == "AM":
            hour = 0 if hour == 12 else hour
        else:
            hour = 12 if hour == 12 else hour + 12
    else:
        if not (0 <= hour <= 23):
            return None

    if not (0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return hour, minute, second


def _classify_media_content(content: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Return (media_type, attachment_meta) if content is a known media placeholder."""
    stripped = content.strip()
    lowered = stripped.lower()

    if lowered in _OMITTED_MEDIA_MAP:
        media_type, style = _OMITTED_MEDIA_MAP[lowered]
        return media_type, {"marker_style": style, "has_filename": False}

    m_angle = _ATTACHED_ANGLE_RE.match(stripped)
    if m_angle:
        filename = m_angle.group(1).strip()
        return _media_from_filename(filename)

    m_paren = _ATTACHED_PAREN_RE.match(stripped)
    if m_paren:
        filename = m_paren.group(1).strip()
        return _media_from_filename(filename)

    return None


def _media_from_filename(filename: str) -> Tuple[str, Dict[str, Any]]:
    ext = Path(filename).suffix.lower() if "." in filename else ""
    ext_map = {
        ".jpg": "image",
        ".jpeg": "image",
        ".png": "image",
        ".webp": "sticker",
        ".gif": "gif",
        ".mp4": "video",
        ".mov": "video",
        ".opus": "audio",
        ".mp3": "audio",
        ".m4a": "audio",
        ".ogg": "audio",
        ".pdf": "document",
        ".docx": "document",
        ".doc": "document",
        ".xlsx": "document",
        ".vcf": "contact",
    }
    media_type = ext_map.get(ext, "attachment")
    meta: Dict[str, Any] = {"marker_style": "attached", "has_filename": True}
    if ext:
        meta["extension"] = ext
    return media_type, meta


def _is_known_system_payload(payload: str) -> bool:
    """Return True iff payload matches an explicit WhatsApp-convention system template."""
    return any(pat.match(payload) for pat in _SYSTEM_EVENT_PATTERNS)


def _extract_header_candidate(clean_line: str) -> Optional[Tuple[str, str, str, Optional[str], str]]:
    """Match any supported header format. Returns (format_name, kind, date_or_iso, time_or_none, payload)."""
    for pattern, fmt in (
        (_WHATSAPP_IOS_RE, "whatsapp"),
        (_WHATSAPP_ALT_RE, "whatsapp_alt"),
        (_WHATSAPP_ID_RE, "whatsapp_id"),
    ):
        match = pattern.match(clean_line)
        if match:
            date_str, time_str, payload = match.groups()
            return fmt, "slash", date_str, time_str, payload

    match = _GENERIC_ISO_RE.match(clean_line)
    if match:
        iso_str, payload = match.groups()
        return "generic", "iso", iso_str, None, payload

    return None


class ChatParser:
    """Parse berbagai format chat export dengan model ternormalisasi dan diagnostik lengkap."""

    # Retained for PrivacyWrapper._FORMAT_SPECS compatibility
    WHATSAPP_PATTERN = re.compile(
        r"^\[(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2}:\d{2})\]\s*([^:]+):\s*(.+)$"
    )
    WHATSAPP_ALT_PATTERN = re.compile(
        r"^(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2})\s*-\s*([^:]+):\s*(.+)$"
    )
    WHATSAPP_ID_PATTERN = re.compile(
        r"^(\d{1,2}/\d{1,2}/\d{2})\s+(\d{1,2}\.\d{2})\s*-\s*([^:]+):\s*(.+)$"
    )
    GENERIC_PATTERN = re.compile(
        r"^(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})\s+([^:]+):\s*(.+)$"
    )

    VALID_DATE_FORMATS = ("dmy", "mdy", "auto")

    def __init__(self, date_format: str = "dmy"):
        if date_format not in self.VALID_DATE_FORMATS:
            raise ValueError(f"Unsupported date_format '{date_format}'. Must be one of {self.VALID_DATE_FORMATS}.")
        self.date_format: str = date_format
        self.messages: List[Message] = []
        self.all_messages: List[Message] = []
        self.participants: set = set()
        self.format_detected: str = "unknown"
        self.parse_report: Optional[ParseReport] = None
        self.source_file: Optional[str] = None

    def _reset_state(self) -> None:
        self.messages = []
        self.all_messages = []
        self.participants = set()
        self.format_detected = "unknown"
        self.parse_report = None
        self.source_file = None

    def parse_file(
        self,
        filepath: Path,
        date_format: Optional[str] = None,
        *,
        source_label: Optional[str] = None,
    ) -> List[Message]:
        requested_fmt = self.date_format if date_format is None else date_format
        if requested_fmt not in self.VALID_DATE_FORMATS:
            raise ValueError(
                f"Unsupported date_format '{requested_fmt}'. Must be one of {self.VALID_DATE_FORMATS}."
            )

        self._reset_state()
        filepath = Path(filepath)
        if source_label is not None:
            stripped_label = str(source_label).strip()
            if stripped_label == "[ANONYMIZED_SOURCE]":
                safe_source_file = "[ANONYMIZED_SOURCE]"
            elif stripped_label:
                safe_source_file = Path(stripped_label).name.strip() or "N/A"
            else:
                safe_source_file = "N/A"
        else:
            safe_source_file = filepath.name.strip() or "N/A"
        self.source_file = safe_source_file

        with open(filepath, "r", encoding="utf-8", errors="ignore", newline="") as f:
            raw_text = f.read()
        raw_lines = [body for body, _ in _split_physical_lines(raw_text)]
        total_lines = len(raw_lines)

        candidates: List[Optional[Tuple[str, str, str, Optional[str], str]]] = []
        clean_lines: List[str] = []
        raw_indices_list: List[List[int]] = []
        first_format = "unknown"

        for raw_line in raw_lines:
            clean, raw_indices = _normalize_line_with_index_map(raw_line)
            clean_lines.append(clean)
            raw_indices_list.append(raw_indices)
            if not clean.strip():
                candidates.append(None)
                continue
            cand = _extract_header_candidate(clean)
            candidates.append(cand)
            if cand is not None and first_format == "unknown":
                first_format = cand[0]

        self.format_detected = first_format

        if self.format_detected == "unknown":
            blank_count = sum(1 for c in clean_lines if not c.strip())
            diagnostics = [
                LineDiagnostic(
                    line_number=idx,
                    reason="leading_unparsed",
                    detail="No supported header format detected in line.",
                    line_length=len(raw_lines[idx - 1]),
                )
                for idx, c in enumerate(clean_lines, start=1)
                if c.strip()
            ]
            self.parse_report = ParseReport(
                source_file=safe_source_file,
                format_detected="unknown",
                date_format_requested=requested_fmt,
                date_format_resolved="none",
                date_ambiguity_detected=False,
                total_lines=total_lines,
                blank_lines=blank_count,
                header_lines_parsed=0,
                continuation_lines=0,
                unparsed_lines=total_lines - blank_count,
                diagnostics=diagnostics,
            )
            raise ValueError("No supported chat format detected in file.")

        resolved_fmt, slash_parse_order, ambiguity_detected, warnings = self._resolve_date_format(
            candidates, requested_fmt
        )

        report = ParseReport(
            source_file=safe_source_file,
            format_detected=self.format_detected,
            date_format_requested=requested_fmt,
            date_format_resolved=resolved_fmt,
            date_ambiguity_detected=ambiguity_detected,
            total_lines=total_lines,
            warnings=warnings,
        )

        if source_label is not None:
            stripped_label = str(source_label).strip()
            if stripped_label == "[ANONYMIZED_SOURCE]":
                source_stem = "anonymized"
            elif stripped_label:
                source_stem = Path(stripped_label).stem.strip() or "anonymized"
            else:
                source_stem = "anonymized"
        else:
            source_stem = filepath.stem
        current_msg: Optional[Message] = None
        pending_blank_lines = 0
        recovery_after_error = False

        def _finalize_current() -> None:
            if current_msg is None:
                return
            if current_msg.message_type == MessageType.TEXT:
                current_msg.word_count = len(current_msg.content.split())
                current_msg.char_count = len(current_msg.content)
                current_msg.is_question = self._is_question(current_msg.content)
            else:
                current_msg.word_count = 0
                current_msg.char_count = 0
                current_msg.is_question = False

        for line_num, (raw_line, clean_line, raw_indices, cand) in enumerate(
            zip(raw_lines, clean_lines, raw_indices_list, candidates), start=1
        ):
            raw_clean_eol = raw_line.rstrip("\r\n")
            if not clean_line.strip():
                report.blank_lines += 1
                if current_msg is not None:
                    pending_blank_lines += 1
                continue

            if cand is not None:
                _finalize_current()
                pending_blank_lines = 0

                _fmt, kind, date_or_iso, time_str, payload = cand
                parsed_dt = self._parse_timestamp(kind, date_or_iso, time_str, slash_parse_order)
                if parsed_dt is None:
                    current_msg = None
                    recovery_after_error = True
                    report.unparsed_lines += 1
                    report.invalid_timestamps += 1
                    report.diagnostics.append(
                        LineDiagnostic(
                            line_number=line_num,
                            reason="invalid_timestamp",
                            detail=f"Invalid timestamp for resolved order '{resolved_fmt}'.",
                            line_length=len(raw_clean_eol),
                        )
                    )
                    continue

                dt, tz_aware, tz_note, slash_both_valid = parsed_dt
                classified = self._classify_payload(
                    payload,
                    raw_line=raw_line,
                    clean_line=clean_line,
                    raw_indices=raw_indices,
                )
                if classified is None:
                    current_msg = None
                    recovery_after_error = True
                    report.unparsed_lines += 1
                    report.diagnostics.append(
                        LineDiagnostic(
                            line_number=line_num,
                            reason="unclassified_header",
                            detail="Timestamped header lacks sender delimiter and matched no system template.",
                            line_length=len(raw_clean_eol),
                        )
                    )
                    continue

                msg_type, sender, msg_content, media_type, attachment_meta = classified
                recovery_after_error = False
                report.header_lines_parsed += 1
                if ambiguity_detected and slash_both_valid:
                    report.ambiguous_dates += 1

                msg_id = f"{source_stem}:L{line_num}" if source_stem else f"L{line_num}"
                new_msg = Message(
                    timestamp=dt,
                    sender=sender,
                    content=msg_content,
                    raw_line=raw_clean_eol,
                    is_question=False,
                    word_count=0,
                    char_count=0,
                    message_id=msg_id,
                    message_type=msg_type,
                    line_number=line_num,
                    end_line_number=line_num,
                    media_type=media_type,
                    attachment_meta=attachment_meta,
                    timezone_aware=tz_aware,
                    tz_note=tz_note,
                )

                self._check_timestamp_order(new_msg, report)
                self.all_messages.append(new_msg)
                if msg_type == MessageType.TEXT:
                    self.messages.append(new_msg)
                    report.parsed_messages += 1
                elif msg_type == MessageType.SYSTEM:
                    report.system_messages += 1
                elif msg_type == MessageType.MEDIA:
                    report.media_messages += 1
                elif msg_type == MessageType.DELETED:
                    report.deleted_messages += 1

                if msg_type != MessageType.SYSTEM:
                    self.participants.add(sender)

                current_msg = new_msg
            else:
                if current_msg is not None:
                    sep = "\n" * (1 + pending_blank_lines)
                    current_msg.content += sep + raw_clean_eol
                    current_msg.raw_line += sep + raw_clean_eol
                    current_msg.end_line_number = line_num
                    pending_blank_lines = 0
                    report.continuation_lines += 1
                elif recovery_after_error:
                    pending_blank_lines = 0
                    report.unparsed_lines += 1
                    report.diagnostics.append(
                        LineDiagnostic(
                            line_number=line_num,
                            reason="orphaned_after_error",
                            detail="Non-header line encountered during post-error recovery.",
                            line_length=len(raw_clean_eol),
                        )
                    )
                else:
                    pending_blank_lines = 0
                    report.unparsed_lines += 1
                    report.diagnostics.append(
                        LineDiagnostic(
                            line_number=line_num,
                            reason="leading_unparsed",
                            detail="Unmatched line before first valid header.",
                            line_length=len(raw_clean_eol),
                        )
                    )

        _finalize_current()
        report.total_records = len(self.all_messages)
        self.parse_report = report
        return list(self.messages)

    def _resolve_date_format(
        self,
        candidates: List[Optional[Tuple[str, str, str, Optional[str], str]]],
        requested_fmt: str,
    ) -> Tuple[str, str, bool, List[str]]:
        slash_tokens = [c[2] for c in candidates if c is not None and c[1] == "slash"]
        has_iso = any(c is not None and c[1] == "iso" for c in candidates)
        warnings: List[str] = []

        if not slash_tokens:
            return ("iso" if has_iso else requested_fmt), "dmy", False, warnings

        if requested_fmt in ("dmy", "mdy"):
            return requested_fmt, requested_fmt, False, warnings

        # requested_fmt == "auto"
        has_dmy_only = False
        has_mdy_only = False
        has_any_valid = False

        for token in slash_tokens:
            a_s, b_s, y_s = token.split("/")
            a, b = int(a_s), int(b_s)
            valid_dmy = _validate_slash_date(a, b, y_s, "dmy") is not None
            valid_mdy = _validate_slash_date(a, b, y_s, "mdy") is not None
            if valid_dmy or valid_mdy:
                has_any_valid = True
            if valid_dmy and not valid_mdy:
                has_dmy_only = True
            elif valid_mdy and not valid_dmy:
                has_mdy_only = True

        if not has_any_valid:
            msg = "All slash-separated date tokens failed calendar validation; defaulting to DMY fallback."
            if has_iso:
                msg = "ISO headers parsed; all slash-separated date tokens failed calendar validation."
            warnings.append(msg)
            return "no_valid_slash_dates", "dmy", False, warnings

        if has_dmy_only and has_mdy_only:
            warnings.append(
                "Mixed DMY and MDY date tokens detected; falling back to DMY (MDY-only dates flagged invalid)."
            )
            return "mixed_conflict_default_dmy", "dmy", True, warnings

        if has_dmy_only:
            return "dmy", "dmy", False, warnings

        if has_mdy_only:
            return "mdy", "mdy", False, warnings

        warnings.append(
            "All valid slash-separated dates are ambiguous (day and month <= 12); defaulted to DMY."
        )
        return "ambiguous_default_dmy", "dmy", True, warnings

    def _parse_timestamp(
        self,
        kind: str,
        date_or_iso: str,
        time_str: Optional[str],
        slash_order: str,
    ) -> Optional[Tuple[datetime, bool, str, bool]]:
        if kind == "iso":
            dt = _parse_iso_datetime(date_or_iso)
            if dt is None:
                return None
            aware = dt.tzinfo is not None and dt.utcoffset() is not None
            if not aware:
                return dt, False, "naive_local_assumed", False
            tz_note = "explicit_utc" if dt.utcoffset().total_seconds() == 0 else "explicit_offset"
            return dt, True, tz_note, False

        assert time_str is not None
        a_s, b_s, y_s = date_or_iso.split("/")
        a, b = int(a_s), int(b_s)
        parsed_date = _validate_slash_date(a, b, y_s, slash_order)
        if parsed_date is None:
            return None
        parsed_time = _parse_time_parts(time_str)
        if parsed_time is None:
            return None

        both_valid = (
            1 <= a <= 12
            and 1 <= b <= 12
            and _validate_slash_date(a, b, y_s, "dmy") is not None
            and _validate_slash_date(a, b, y_s, "mdy") is not None
        )
        dt = datetime(
            parsed_date.year,
            parsed_date.month,
            parsed_date.day,
            parsed_time[0],
            parsed_time[1],
            parsed_time[2],
        )
        return dt, False, "naive_local_assumed", both_valid

    def _classify_payload(
        self,
        payload: str,
        *,
        raw_line: Optional[str] = None,
        clean_line: Optional[str] = None,
        raw_indices: Optional[List[int]] = None,
    ) -> Optional[Tuple[MessageType, str, str, Optional[str], Dict[str, Any]]]:
        if _is_known_system_payload(payload.strip()):
            return MessageType.SYSTEM, "__system__", payload.strip(), None, {}
        if _URL_PREFIX_RE.match(payload.lstrip(" \t")):
            return None

        has_raw_mapping = (
            raw_line is not None and clean_line is not None and raw_indices is not None
        )
        payload_start = (len(clean_line) - len(payload)) if has_raw_mapping else 0

        if ": " in payload:
            sep_rel = payload.index(": ")
            sender = payload[:sep_rel].strip()
            if has_raw_mapping:
                sep_space_clean_idx = payload_start + sep_rel + 1
                raw_body = raw_line[raw_indices[sep_space_clean_idx] + 1 :]
            else:
                raw_body = payload[sep_rel + 2 :]
            content = raw_body.strip(" \t")
        elif payload.endswith(":") and len(payload) > 1:
            sender = payload[:-1].strip()
            if has_raw_mapping:
                raw_body = raw_line[raw_indices[len(clean_line) - 1] + 1 :]
            else:
                raw_body = ""
            content = raw_body.strip(" \t")
        elif ":" in payload:
            sep_rel = payload.index(":")
            sender = payload[:sep_rel].strip()
            if has_raw_mapping:
                colon_clean_idx = payload_start + sep_rel
                raw_body = raw_line[raw_indices[colon_clean_idx] + 1 :]
            else:
                raw_body = payload[sep_rel + 1 :]
            content = raw_body.strip(" \t")
        else:
            return None

        if not sender:
            return None

        normalized_content = _normalize_line(content).strip()
        if normalized_content.lower() in _DELETED_PLACEHOLDERS:
            return MessageType.DELETED, sender, content, None, {}

        media = _classify_media_content(normalized_content)
        if media is not None:
            media_type, attachment_meta = media
            return MessageType.MEDIA, sender, content, media_type, attachment_meta

        return MessageType.TEXT, sender, content, None, {}

    def _check_timestamp_order(self, new_msg: Message, report: ParseReport) -> None:
        """Check timestamp order while preserving source order.

        Invariants:
        - Preserve source order: never sort self.messages automatically before analysis.
        - Naive timestamps: direct wall-clock comparison.
        - Aware timestamps: use UTC-normalized comparison.
        - Mixed naive-aware: skip ordering check, expose exclusion counter.
        - Out-of-order detection only triggers when awareness matches.
        """
        if not self.all_messages:
            return

        # Optimization: only compare with the immediate predecessor instead of re-scanning all_messages every time
        prev_msg = self.all_messages[-1]
        if prev_msg.timezone_aware == new_msg.timezone_aware:
            from ..temporal_primitives import compare_compatible_timestamps
            res = compare_compatible_timestamps(prev_msg.timestamp, new_msg.timestamp)
            if res is not None and res > 0:
                warn = "timestamp_out_of_order"
                if warn not in new_msg.parse_warnings:
                    new_msg.parse_warnings.append(warn)
                    if warn not in report.warnings:
                        report.warnings.append(warn)
        else:
            if "mixed_timezone_awareness_order_skipped" not in new_msg.parse_warnings:
                new_msg.parse_warnings.append("mixed_timezone_awareness_order_skipped")
                if "mixed_timezone_awareness_order_skipped" not in report.warnings:
                    report.warnings.append("mixed_timezone_awareness_order_skipped")
        return

        # Same awareness: use canonical temporal utilities
        # compute_compatible_delta returns None for mixed awareness, but we already
        # know awareness matches here, so we can safely compare
        delta = compute_compatible_delta(prev_msg.timestamp, new_msg.timestamp)

        if delta is None:
            # Should not happen since awareness matches, but fail safe
            return

        # delta > 0 means new_msg is after prev_msg (correct order)
        # delta <= 0 means out of order
        if delta <= 0:
            warn = "timestamp_out_of_order"
            if warn not in new_msg.parse_warnings:
                new_msg.parse_warnings.append(warn)
                if warn not in report.warnings:
                    report.warnings.append(warn)

    def _is_system_message(self, sender: str, content: str) -> bool:
        """Legacy helper retained for compatibility checks."""
        if content.strip().lower() in _DELETED_PLACEHOLDERS:
            return True
        if _classify_media_content(content) is not None:
            return True
        return _is_known_system_payload(content.strip())

    def _is_question(self, content: str) -> bool:
        cleaned = re.sub(r"https?://\S+", "", content)
        cleaned = re.sub(r"@\w+", "", cleaned).strip()
        if not cleaned:
            return False
        if "?" in cleaned:
            return True
        if re.match(r"^(?:apa\s+adanya|kapan[\s-]+kapan|siapa\s+(?:saja|aja|pun)|mana\s+aja)\b", cleaned, re.IGNORECASE):
            return False

        question_patterns = [
            r"^(?:apakah|apa|siapa|kapan|di\s*mana|dimana|ke\s*mana|kemana|dari\s*mana|mengapa|kenapa|knp|bagaimana|gimana|gmn|berapa|brp|ngapain|kok|what|who|when|where|why|how|which)\b",
            r"\b(?:udah|sudah|masih|jadi|bisa|mau|boleh|ada|suka|kangen|sayang|beneran|serius|pernah|lagi|nyampe|sampai)\b.+\b(?:ga|gak|nggak|enggak|tdk|tidak|belum|blm|kan|tah)\s*$",
            r"\S+\s+(?:gasi|gasih|ga\s+sih|gak\s+sih|nggak\s+sih|bukan\s+sih|iyakah)\b",
            r"\b[a-z]{3,}kah\s*$",
            r"\b(?:lagi\s+apa|apa\s+kabar|gimana\s+tadi|gimana\s+kabarmu|udah\s+nyampe|sudah\s+sampai)\b",
            r"\b(?:kamu|kmu|lu|lo|kalian)\s+(?:lagi\s+|mau\s+|udah\s+)?(?:dimana|di\s*mana|kemana|ke\s*mana|ngapain|kenapa|knp|gimana|gmn)\b",
            r"\b(?:lagi|mau)\s+(?:dimana|di\s*mana|kemana|ke\s*mana|ngapain)\s*$",
        ]
        return any(re.search(p, cleaned, re.IGNORECASE) for p in question_patterns)
