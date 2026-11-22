"""Privacy anonymization wrapper for chat exports."""

from pathlib import Path
from typing import Dict, Optional
import uuid

from .parsers import ChatParser


class PrivacyWrapper:
    """Anonymize chat data before analysis

    Mengganti nama pengirim dengan inisial (A, B, C) untuk melindungi privasi.
    Teks pesan tetap dipertahankan - hanya nama pengirim yang diganti.
    """

    def __init__(self, original_file: Path):
        self.original_file = original_file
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
            stripped = line.strip()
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

    def anonymize(self) -> Path:
        """Replace real names with A, B, C... across all supported parser formats."""
        content = self.original_file.read_text(encoding='utf-8', errors='ignore')
        lines = content.splitlines()

        self.name_mapping = {}
        self.reverse_mapping = {}

        detected = self._detect_format(lines)
        if detected is not None:
            fmt, pattern = detected
            sender_idx = 2 if fmt == "generic" else 3

            # First pass: discover non-empty sender names
            for line in lines:
                match = pattern.match(line.strip())
                if match:
                    name = match.group(sender_idx).strip()
                    if not name:
                        continue
                    if name not in self.name_mapping:
                        label = self._next_label(len(self.name_mapping))
                        self.name_mapping[name] = label
                        self.reverse_mapping[label] = name

            # Second pass: replace sender names while preserving timestamps and content
            anonymized_lines = []
            for line in lines:
                match = pattern.match(line.strip())
                if match:
                    name = match.group(sender_idx).strip()
                    if name:
                        anon_name = self.name_mapping.get(name, name)
                        anonymized_lines.append(self._format_line(fmt, match.groups(), anon_name))
                    else:
                        anonymized_lines.append(line)
                else:
                    anonymized_lines.append(line)
        else:
            anonymized_lines = lines

        # Buat file anonim dengan nama unik di folder yang sama
        # Hindari overwrite file yang sudah ada
        original_stem = self.original_file.stem
        if self.original_file.suffix:
            anon_name = self.original_file.with_name(f"{original_stem}_anon_{self._unique_id}.txt")
        else:
            anon_name = self.original_file.parent / f"{original_stem}_anon_{self._unique_id}.txt"

        self.anonymized_file = anon_name
        self.anonymized_file.write_text('\n'.join(anonymized_lines), encoding='utf-8')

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
        """Replace A, B with original names in the final report (optional)"""
        for anon, real in self.reverse_mapping.items():
            report = report.replace(f"**{anon}**", f"**{real}**")
        return report

    def get_reference_map(self) -> Dict[str, str]:
        """Get the name mapping for reference tracking"""
        return self.name_mapping.copy()
