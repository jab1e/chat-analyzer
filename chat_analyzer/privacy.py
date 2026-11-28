"""Privacy anonymization wrapper for chat exports."""

from datetime import datetime
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple
import unicodedata
import uuid

from .parsers import ChatParser
from .parsers.text_parser import (
    _URL_PREFIX_RE,
    _extract_header_candidate,
    _is_known_system_payload,
    _normalize_line,
    _normalize_line_with_index_map,
    _parse_time_parts,
    _split_physical_lines,
    _validate_slash_date,
)

# Heuristic limits (R2-02 / R3-01 / R3-02):
# Detects clearly identifiable timestamped participant headers (including both ': ' and
# no-space ':body' delimiters) in unsupported formats or with invalid calendar dates so
# PrivacyWrapper fails closed instead of passing an unmapped sender through in cleartext.
# Known system messages and full URLs (http://, https://, ftp://, mailto:) are excluded so
# URL payloads are not misclassified as sender headers. Intentionally does NOT classify
# non-timestamped formats (e.g., bare 'Name: text' lines indistinguishable from valid
# continuation lines, tab-delimited exports without ':', or multi-line banner formats such as
# Discord/Telegram web copy-paste).
_MONTH_TOKEN = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_TIME_TOKEN = r"\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s*[APap][Mm])?(?:Z|[+-]\d{2}:?\d{2})?"

_UNSUPPORTED_TIMESTAMPED_HEADER_RES = (
    # 1. Numeric date + time with unsupported separators, brackets, or ordering
    re.compile(
        rf"^[\[\(]?\s*\d{{1,4}}[/.\-]\d{{1,2}}[/.\-]\d{{1,4}}"
        rf"(?:,\s*|\s+|T|\s*-\s*){_TIME_TOKEN}\s*[\]\)]?\s*(?:-\s*)?(.+)$"
    ),
    # 2. Month-name date + time
    re.compile(
        rf"^[\[\(]?\s*(?:{_MONTH_TOKEN}\s+\d{{1,2}},?\s+\d{{2,4}}|\d{{1,2}}\s+{_MONTH_TOKEN}\s+\d{{2,4}})"
        rf"(?:,\s*|\s+){_TIME_TOKEN}\s*[\]\)]?\s*(?:-\s*)?(.+)$",
        re.IGNORECASE,
    ),
    # 3. Bracketed or parenthesized time-only message headers
    re.compile(rf"^[\[\(]\s*{_TIME_TOKEN}\s*[\]\)]\s*(?:-\s*)?(.+)$"),
)


def _extract_sender_from_payload(payload: str) -> Optional[str]:
    """Return non-empty sender token before ': ', trailing ':', or ':' unless payload starts with a full URL."""
    stripped = payload.lstrip(" \t")
    if not stripped or _URL_PREFIX_RE.match(stripped) or _is_known_system_payload(payload.strip()):
        return None
    if ": " in payload:
        sender = payload.partition(": ")[0].strip()
    elif payload.endswith(":") and len(payload) > 1:
        sender = payload[:-1].strip()
    elif ":" in payload:
        sender = payload.partition(":")[0].strip()
    else:
        return None
    return sender or None


def _is_suspicious_unsupported_header(raw_line: str) -> bool:
    """Return True iff raw_line is an invalid or unsupported timestamped participant header."""
    clean = _normalize_line(raw_line)
    if not clean.strip():
        return False

    cand = _extract_header_candidate(clean)
    if cand is not None:
        _fmt, kind, date_or_iso, time_str, payload = cand
        if _is_known_system_payload(payload.strip()) or _URL_PREFIX_RE.match(payload.lstrip(" \t")):
            return False
        if not _is_valid_header_timestamp(kind, date_or_iso, time_str):
            return _extract_sender_from_payload(payload) is not None
        return False

    for pattern in _UNSUPPORTED_TIMESTAMPED_HEADER_RES:
        match = pattern.match(clean)
        if match is None:
            continue
        payload = match.group(1).strip()
        if not payload or _is_known_system_payload(payload) or _URL_PREFIX_RE.match(payload):
            return False
        if _extract_sender_from_payload(payload) is not None:
            return True
    return False


def _is_valid_header_timestamp(kind: str, date_or_iso: str, time_str: Optional[str]) -> bool:
    """Validate candidate header timestamp using the same rules as ChatParser."""
    if kind == "iso":
        try:
            datetime.fromisoformat(date_or_iso.replace(" ", "T"))
            return True
        except ValueError:
            return False

    if time_str is None or _parse_time_parts(time_str) is None:
        return False

    parts = date_or_iso.split("/")
    if len(parts) != 3:
        return False
    a_s, b_s, y_s = parts
    try:
        a, b = int(a_s), int(b_s)
    except ValueError:
        return False
    return (
        _validate_slash_date(a, b, y_s, "dmy") is not None
        or _validate_slash_date(a, b, y_s, "mdy") is not None
    )


def _parse_participant_line(
    raw_line: str,
) -> Optional[Tuple[str, str, Optional[str], str, str, bool, bool]]:
    """Parse a raw export line into header/sender components while preserving the raw body."""
    clean, raw_indices = _normalize_line_with_index_map(raw_line)
    if not clean.strip():
        return None

    cand = _extract_header_candidate(clean)
    if cand is None:
        return None

    fmt, kind, date_or_iso, time_str, payload = cand
    if not _is_valid_header_timestamp(kind, date_or_iso, time_str):
        return None
    if _is_known_system_payload(payload.strip()) or _URL_PREFIX_RE.match(payload.lstrip(" \t")):
        return None

    payload_start = len(clean) - len(payload)
    if ": " in payload:
        sep_rel = payload.index(": ")
        sender = payload[:sep_rel].strip()
        if not sender:
            return None
        sep_space_clean_idx = payload_start + sep_rel + 1
        content = raw_line[raw_indices[sep_space_clean_idx] + 1 :]
        has_trailing_space = True
    elif payload.endswith(":") and len(payload) > 1:
        sender = payload[:-1].strip()
        if not sender:
            return None
        colon_clean_idx = len(clean) - 1
        content = raw_line[raw_indices[colon_clean_idx] + 1 :]
        has_trailing_space = False
    elif ":" in payload:
        sep_rel = payload.index(":")
        sender = payload[:sep_rel].strip()
        if not sender:
            return None
        colon_clean_idx = payload_start + sep_rel
        content = raw_line[raw_indices[colon_clean_idx] + 1 :]
        has_trailing_space = False
    else:
        return None

    iso_bracketed = fmt == "generic" and clean.lstrip().startswith("[")
    return fmt, date_or_iso, time_str, sender, content, has_trailing_space, iso_bracketed


def _reconstruct_line(
    fmt: str,
    date_or_iso: str,
    time_str: Optional[str],
    anon_name: str,
    content: str,
    has_trailing_space: bool,
    iso_bracketed: bool,
) -> str:
    """Reconstruct a sanitized header line with the pseudonymized sender."""
    body = f"{anon_name}: {content}" if has_trailing_space else f"{anon_name}:{content}"
    if fmt == "whatsapp":
        return f"[{date_or_iso}, {time_str}] {body}"
    if fmt == "whatsapp_alt":
        return f"{date_or_iso}, {time_str} - {body}"
    if fmt == "whatsapp_id":
        return f"{date_or_iso} {time_str} - {body}"
    if iso_bracketed:
        return f"[{date_or_iso}] {body}"
    return f"{date_or_iso} {body}"


class PrivacyWrapper:
    """Anonymize chat data before analysis

    Mengganti nama pengirim dengan inisial (A, B, C) untuk melindungi privasi.
    Teks pesan tetap dipertahankan - hanya nama pengirim yang diganti.
    """

    def __init__(self, original_file: Path):
        self.original_file = Path(original_file)
        # Gunakan file sementara unik untuk menghindari conflict dengan file yang ada
        self._unique_id = str(uuid.uuid4())[:8]
        self.anonymized_file: Optional[Path] = None  # Diisi saat anonimisasi
        self.keep_original = True
        self.name_mapping: Dict[str, str] = {}  # real_name -> letter
        self.reverse_mapping: Dict[str, str] = {}  # letter -> real_name
        self._cleanup_requested = False  # Track apakah cleanup diminta

    _FORMAT_SPECS = [
        ("whatsapp", ChatParser.WHATSAPP_PATTERN),
        ("whatsapp_alt", ChatParser.WHATSAPP_ALT_PATTERN),
        ("whatsapp_id", ChatParser.WHATSAPP_ID_PATTERN),
        ("generic", ChatParser.GENERIC_PATTERN),
    ]

    @staticmethod
    def _next_label(index: int) -> str:
        if index < 26:
            return chr(65 + index)
        return f"P{index + 1}"

    def _detect_format(self, lines) -> Optional[tuple]:
        for line in lines[:50]:
            stripped = _normalize_line(line).strip()
            if not stripped:
                continue
            for fmt, pattern in self._FORMAT_SPECS:
                if pattern.match(stripped):
                    return fmt, pattern
        return None

    @staticmethod
    def _format_line(fmt: str, groups: tuple, anon_name: str) -> str:
        if fmt == "whatsapp":
            date, time_str, _, message = groups
            return f"[{date}, {time_str}] {anon_name}: {message}"
        if fmt == "whatsapp_alt":
            date, time_str, _, message = groups
            return f"{date}, {time_str} - {anon_name}: {message}"
        if fmt == "whatsapp_id":
            date, time_str, _, message = groups
            return f"{date} {time_str} - {anon_name}: {message}"
        dt_str, _, message = groups
        return f"{dt_str} {anon_name}: {message}"

    def _temp_output_path(self) -> Path:
        candidate = self.original_file.parent / f"chat_anonymized_{self._unique_id}.txt"
        while candidate.exists():
            self._unique_id = str(uuid.uuid4())[:8]
            candidate = self.original_file.parent / f"chat_anonymized_{self._unique_id}.txt"
        return candidate

    def anonymize(self) -> Path:
        """Replace real names with A, B, C... across all T-005 parser header formats."""
        with open(self.original_file, "r", encoding="utf-8", errors="ignore", newline="") as f:
            content = f.read()

        self.name_mapping = {}
        self.reverse_mapping = {}
        self.anonymized_file = None

        # Compatibility no-op for direct API callers on truly empty files (OQ-9.1).
        if content == "":
            self.anonymized_file = self._temp_output_path()
            with open(self.anonymized_file, "w", encoding="utf-8", newline="") as f:
                f.write("")
            return self.anonymized_file

        physical_lines = _split_physical_lines(content)
        parsed_per_line = [_parse_participant_line(body) for body, _ in physical_lines]

        # First pass: fail closed on suspicious unsupported/invalid headers and discover mappable senders
        for (line_body, _), parsed in zip(physical_lines, parsed_per_line):
            if parsed is None:
                if _is_suspicious_unsupported_header(line_body):
                    raise ValueError(
                        "Anonymization failed: unsupported or invalid timestamped participant header detected."
                    )
                continue
            name = parsed[3]
            if name not in self.name_mapping:
                label = self._next_label(len(self.name_mapping))
                self.name_mapping[name] = label
                self.reverse_mapping[label] = name

        # Fail closed on non-empty inputs with zero mapped participant senders
        if not self.name_mapping:
            raise ValueError(
                "Anonymization failed: no supported participant senders detected in input."
            )

        # Second pass: replace sender names while preserving timestamps, content, and line endings
        anonymized_chunks = []
        for (line_body, eol), parsed in zip(physical_lines, parsed_per_line):
            if parsed is None:
                anonymized_chunks.append(line_body + eol)
                continue
            fmt, date_or_iso, time_str, name, msg_content, has_trailing_space, iso_bracketed = parsed
            anon_name = self.name_mapping.get(name, name)
            anonymized_chunks.append(
                _reconstruct_line(
                    fmt,
                    date_or_iso,
                    time_str,
                    anon_name,
                    msg_content,
                    has_trailing_space,
                    iso_bracketed,
                )
                + eol
            )

        self.anonymized_file = self._temp_output_path()
        with open(self.anonymized_file, "w", encoding="utf-8", newline="") as f:
            f.write("".join(anonymized_chunks))

        # NOTA: Kami tidak mencetak mapping nama ke terminal untuk melindungi privasi
        # Mapping hanya tersedia secara programatik jika diperlukan

        return self.anonymized_file

    def cleanup(self):
        """Remove anonymized file

        Hanya menghapus file yang SEBENARINYA dibuat oleh proses ini.
        File yang sudah ada sebelumnya tidak akan dihapus.
        """
        if self.anonymized_file and self.anonymized_file.exists():
            try:
                self.anonymized_file.unlink()
                # Tidak mencetak nama file ke terminal untuk melindungi log
            except Exception:
                pass  # Abaikan error saat cleanup

    def restore_report(self, report: str) -> str:
        """Replace **A**, **B** with original names in a single non-cascading pass (optional)."""
        if not self.reverse_mapping:
            return report
        token_map = {f"**{anon}**": f"**{real}**" for anon, real in self.reverse_mapping.items()}
        pattern = re.compile("|".join(re.escape(tok) for tok in sorted(token_map, key=len, reverse=True)))
        return pattern.sub(lambda m: token_map[m.group(0)], report)

    def get_reference_map(self) -> Dict[str, str]:
        """Get the name mapping for reference tracking (original -> pseudonym)."""
        return self.name_mapping.copy()

    def build_evidence_anonymization_map(self) -> Dict[str, str]:
        """Validate and return original -> pseudonym mapping compatible with EvidenceConfig."""
        ref_map = self.get_reference_map()
        if not ref_map:
            raise ValueError("Anonymization failed: no participant mapping available.")

        by_folded: Dict[str, str] = {}
        for raw_key, replacement in ref_map.items():
            if (
                not isinstance(raw_key, str)
                or not isinstance(replacement, str)
                or not raw_key.strip()
                or not replacement.strip()
            ):
                raise ValueError("Anonymization failed: invalid participant mapping entry.")
            folded = unicodedata.normalize("NFC", raw_key).casefold()
            if folded in by_folded and by_folded[folded] != replacement:
                raise ValueError(
                    "Anonymization failed: ambiguous participant name mapping cannot be safely constructed."
                )
            by_folded[folded] = replacement
        return ref_map
