#!/usr/bin/env python3
"""
Privacy-Safe Chat Analyzer
Anonymizes names → runs analysis → optionally cleans up
No data ever leaves your machine.

Privacy principles:
- Names are replaced with inisial (A, B, C) untuk melindungi identitas
- Teks pesan tidak diubah - hanya nama pengirim yang diganti
- Anonimisasi hanya mengganti nama pengirim; teks pesan mungkin tetap memuat informasi pribadi lain
- File .anon.txt yang sudah ada tidak di-overwrite
- Hanya file yang dibuat oleh proses ini yang akan dihapus di cleanup
"""

import re
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional
import tempfile
import uuid

# Import the enhanced analyzer
sys.path.insert(0, str(Path(__file__).parent))
from chat_analyzer_enhanced import AnalysisKey, ChatParser, ChatAnalyzer, ReportGenerator, markdown_to_docx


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


def main():
    parser = argparse.ArgumentParser(
        description="Privacy-Safe Chat Analyzer",
        epilog="""
Mode privasi:
  --anonymize     Ganti nama dengan A, B, C sebelum analisis
  --no-cleanup    Simpan file anonim (untuk debugging)
  --restore       Kembalikan nama asli di laporan
  --docx          Export ke format DOCX (butuh python-docx)
        """
    )
    parser.add_argument('files', nargs='+', help='File chat export')
    parser.add_argument('-o', '--output', help='File output atau direktori')
    parser.add_argument('--anonymize', action='store_true', help='Anonymize names before analysis')
    parser.add_argument('--no-cleanup', action='store_true', help='Keep anonymized file')
    parser.add_argument('--restore', action='store_true', help='Restore names in final report')
    parser.add_argument('--lang', choices=['id', 'en'], default='id')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--no-timeline', action='store_true')
    parser.add_argument('--no-stage', action='store_true')
    parser.add_argument('--docx', action='store_true', help='Export to DOCX format')

    args = parser.parse_args()

    input_files = []
    for filepath_str in args.files:
        filepath = Path(filepath_str)
        if not filepath.exists():
            print(f"❌ File tidak ditemukan: {filepath}", file=sys.stderr)
            continue
        input_files.append(filepath)

    if not input_files:
        print("❌ Tidak ada file yang valid", file=sys.stderr)
        sys.exit(1)

    # Determine output target. A path with no suffix (or an existing dir) is a directory.
    output_dir = None
    single_out = None
    if args.output:
        out_path = Path(args.output)
        if out_path.is_dir() or out_path.suffix == '' or len(input_files) > 1:
            output_dir = out_path
            output_dir.mkdir(parents=True, exist_ok=True)
        else:
            single_out = out_path
            single_out.parent.mkdir(parents=True, exist_ok=True)

    warnings = []

    for filepath in input_files:
        print(f"📄 Memproses: {filepath.name}")

        wrapper = None
        analyze_file = filepath

        if args.anonymize:
            wrapper = PrivacyWrapper(filepath)
            analyze_file = wrapper.anonymize()
            print(f"  ✅ File sudah dinormalisasi")
        else:
            print("  ⚠️  RUNNING WITHOUT ANONYMIZATION - NAMA ADA DI LAPORAN", file=sys.stderr)
            warnings.append(f"{filepath.name}: tanpa anonimisasi")
            confirm = input("   Lanjutkan? (y/N): ").strip().lower()
            if confirm != 'y':
                print("   Dilewati.")
                if wrapper:
                    wrapper.cleanup()
                continue

        chat_parser = ChatParser()
        try:
            messages = chat_parser.parse_file(analyze_file)
        except ValueError as e:
            print(f"❌ Gagal parse: {e}", file=sys.stderr)
            if wrapper:
                wrapper.cleanup()
            continue

        print(f"  {len(messages)} pesan, {len(chat_parser.participants)} peserta")

        analyzer = ChatAnalyzer(messages, chat_parser.participants)
        results = analyzer.run_all()

        if args.no_timeline:
            results = [r for r in results if r.key != AnalysisKey.EMOTION_TIMELINE]
        if args.no_stage:
            results = [r for r in results if r.key != AnalysisKey.RELATIONSHIP_STAGE]

        report_gen = ReportGenerator(results, chat_parser, args.lang)
        markdown = report_gen.generate()

        # Tambahkan pemetaan anonimisasi (referensi nama asli -> inisial)
        if wrapper:
            ref_map = wrapper.get_reference_map()
            if ref_map:
                md_lines = markdown.split('\n')
                md_lines.append("\n## 🗝️ Pemetaan Anonimisasi")
                md_lines.append("\nNama pengirim telah diganti untuk melindungi privasi:")
                for real, anon in ref_map.items():
                    md_lines.append(f"- **{anon}** → **{real}**")
                md_lines.append("\n*Anda dapat menghapus bagian ini sebelum membagikan laporan.*")
                markdown = '\n'.join(md_lines)

        if wrapper and args.restore:
            markdown = wrapper.restore_report(markdown)
            print("  ✅ Nama dikembalikan di laporan")

        # Penamaan output unik
        if output_dir:
            base_name = filepath.stem
            if len(input_files) > 1:
                base_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filepath.stem}_analysis"
            try:
                out_file = output_dir / f"{base_name}.md"
                out_file.write_text(markdown, encoding='utf-8')
                print(f"  ✅ Laporan: {out_file}")
                if args.json:
                    json_file = out_file.with_suffix('.json')
                    json_data = {
                        'file': str(filepath),
                        'format': chat_parser.format_detected,
                        'participants': list(chat_parser.participants),
                        'message_count': len(chat_parser.messages),
                        'anonymized': args.anonymize,
                        'analyses': [r.name for r in results]
                    }
                    json_file.write_text(json.dumps(json_data, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(f"  ✅ Data JSON: {json_file}")
                if args.docx:
                    try:
                        docx_file = output_dir / f"{base_name}.docx"
                        markdown_to_docx(markdown, docx_file)
                        print(f"  ✅ Laporan DOCX: {docx_file}")
                    except ImportError as e:
                        print(f"  ❌ python-docx tidak tersedia: {e}", file=sys.stderr)
                        print("     Laporan tetap tersimpan sebagai Markdown saja.")
                        warnings.append(f"{filepath.name}: DOCX gagal (python-docx tidak tersedia)")
            except Exception as e:
                print(f"  ❌ Gagal menyimpan laporan: {e}", file=sys.stderr)
                warnings.append(f"{filepath.name}: gagal menyimpan output")
        elif single_out:
            out_file = single_out
            out_file.write_text(markdown, encoding='utf-8')
            print(f"  ✅ Laporan: {out_file}")
        else:
            print(markdown)

        if wrapper and not args.no_cleanup:
            wrapper.cleanup()

        print()

    if warnings:
        print("=== PERINGATAN ===", file=sys.stderr)
        for w in warnings:
            print(f"  ⚠️ {w}", file=sys.stderr)

    print("\nSelesai. Gunakan laporan ini untuk refleksi pribadi, bukan diagnosis.", file=sys.stderr)


if __name__ == '__main__':
    main()
