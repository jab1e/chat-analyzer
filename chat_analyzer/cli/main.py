"""Primary CLI entry point for Chat Analyzer."""

import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Optional, Tuple
import uuid

from ..analysis import ChatAnalyzer
from ..models import AnalysisKey
from ..parsers import ChatParser
from ..reporting import DOCX_AVAILABLE, HtmlReportGenerator, ReportGenerator, markdown_to_docx
from ..web import run_web_server
from ..research import (
    DeepResearcher,
    RESEARCH_STACK_AVAILABLE,
    ResearchStack,
    enrich_results_with_research,
)

try:
    from ..html_reporting import HTML_REPORT_AVAILABLE, generate_html_report
except ImportError:
    HTML_REPORT_AVAILABLE = False
    generate_html_report = None


def _is_directory_target(out_str: str, out_path: Path) -> bool:
    """Return True when -o refers to a directory rather than an explicit file path."""
    if out_path.exists() and out_path.is_dir():
        return True
    if out_str.endswith(("/", "\\")):
        return True
    return out_path.suffix == "" and not out_path.is_file()


def _resolve_main_output_spec(
    args: argparse.Namespace,
    input_count: int,
) -> Tuple[Optional[Path], bool, str, bool]:
    """Validate -o and format flags; return (single_file_target, is_dir_target, output_format, write_primary)."""
    explicit_primary = bool(args.json or args.md or args.docx)
    if args.json:
        output_format = "json"
    elif args.md:
        output_format = "md"
    else:
        output_format = "docx"

    if not args.output:
        return None, False, output_format, True

    out_str = str(args.output)
    out_p = Path(out_str)
    if _is_directory_target(out_str, out_p):
        return out_p, True, output_format, True

    if input_count > 1:
        print("❌ Untuk banyak input, tentukan direktori output (bukan file tunggal).", file=sys.stderr)
        sys.exit(1)

    if not args.html:
        return out_p, False, output_format, True

    ext = out_p.suffix.lower()
    if not explicit_primary:
        if ext == ".html":
            return out_p, False, output_format, False
        if ext == ".docx":
            return out_p, False, "docx", True
        print(
            f"❌ Ekstensi output '{out_p.suffix}' tidak jelas dengan --html. "
            "Gunakan .html, .docx, atau tambahkan --md/--json.",
            file=sys.stderr,
        )
        sys.exit(1)

    valid_exts = {
        "json": (".json", ".html"),
        "md": (".md", ".markdown", ".html"),
        "docx": (".docx", ".html"),
    }[output_format]
    if ext not in valid_exts:
        print(
            f"❌ Ekstensi output '{out_p.suffix}' tidak sesuai dengan format --{output_format} dan --html.",
            file=sys.stderr,
        )
        sys.exit(1)
    return out_p, False, output_format, True


def _write_text_safely(target_path: Path, content: str) -> None:
    """Write text via a sibling temporary file so existing destinations are preserved on error."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.parent / f".tmp_{uuid.uuid4().hex[:8]}{target_path.suffix}"
    try:
        tmp_path.write_text(content, encoding="utf-8")
        tmp_path.replace(target_path)
    except Exception as exc:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        print(f"❌ Gagal menyimpan output {target_path}: {exc}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Chat Communication Pattern Analyzer - DOCX default, Markdown via --md, JSON via --json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Contoh penggunaan:
  python chat_analyzer_enhanced.py chat.txt              # DOCX (default)
  python chat_analyzer_enhanced.py chat.txt --md         # Markdown
  python chat_analyzer_enhanced.py chat.txt --json       # JSON
  python chat_analyzer_enhanced.py chat.txt -o out/      # DOCX ke direktori
  python chat_analyzer_enhanced.py chat1.txt chat2.txt -o out/  # Multi-file"""

    )
    parser.add_argument('files', nargs='*', help='File chat export (WhatsApp .txt atau format lain)')
    parser.add_argument('-o', '--output', help='File output atau direktori. Default: <nama_file>_analysis.docx di direktori kerja')
    parser.add_argument('--docx', action='store_true', help='Export laporan ke format DOCX (Word) -- ini adalah DEFAULT')
    parser.add_argument('--md', action='store_true', help='Export laporan ke format Markdown (ganti default DOCX)')
    parser.add_argument('--web', action='store_true', help='Buka Web UI lokal untuk memilih variabel & menganalisis chat')
    parser.add_argument('--port', type=int, default=8765, help='Port Web UI lokal (default: 8765)')
    parser.add_argument('--vars', help='Daftar variabel dipisah koma (mis. conflict_repair_ratio,linguistic_style_matching)')
    parser.add_argument('--lang', choices=['id', 'en'], default='id', help='Bahasa laporan (default: id)')
    parser.add_argument('--json', action='store_true', help='Output JSON sebagai format laporan (alternatif DOCX/Markdown)')
    parser.add_argument('--html', action='store_true', default=False, help='Output laporan HTML (opt-in, tidak otomatis)')
    parser.add_argument('--no-timeline', action='store_true', help='Skip analisis timeline emosi (lebih cepat)')
    parser.add_argument('--no-stage', action='store_true', help='Skip klasifikasi status hubungan')
    parser.add_argument('--deep-research', action='store_true',
                        help='Deep-Researcher mode: Gunakan 68 sumber akademik untuk analisis lebih mendalam')
    parser.add_argument('--list-research', action='store_true',
                        help='Tampilkan daftar semua sumber penelitian yang tersedia')

    args = parser.parse_args()

    if args.web:
        run_web_server(port=args.port)
        sys.exit(0)

    if args.list_research:
        if RESEARCH_STACK_AVAILABLE:
            stack = ResearchStack()
            domains = stack.get_domains()
            print(f"\n📚 Research Stack: {len(stack.sources)} sources across {len(domains)} domains\n")
            for domain in domains:
                domain_sources = stack.get_sources(domain)
                print(f"\n### {domain.value} ({len(domain_sources)} sources)")
                for src in domain_sources:
                    print(f"  [{src.key}] {src.citation} ({src.year})")
                    print(f"    Finding: {src.key_finding[:150]}...")
                    print(f"    Applied: {src.application_to_chat_analysis[:150]}...")
        else:
            print("Research stack tidak tersedia.")
        sys.exit(0)

    if args.html and (not HTML_REPORT_AVAILABLE or generate_html_report is None):
        print(
            "❌ HTML laporan tidak tersedia. Pastikan modul chat_analyzer.html_reporting terpasang.",
            file=sys.stderr,
        )
        sys.exit(1)

    target_spec, is_dir_target, output_format, write_primary = _resolve_main_output_spec(
        args, len(args.files)
    )

    all_results = []
    all_parsers = []
    all_sources = []

    for filepath_str in args.files:
        filepath = Path(filepath_str)
        if not filepath.exists():
            print(f"File tidak ditemukan: {filepath}", file=sys.stderr)
            continue

        print(f"Memparse: {filepath.name}...", file=sys.stderr)
        chat_parser = ChatParser()
        try:
            messages = chat_parser.parse_file(filepath)
        except ValueError as e:
            print(f"Gagal parse {filepath.name}: {e}", file=sys.stderr)
            continue

        print(f"   {len(messages)} pesan, {len(chat_parser.participants)} peserta", file=sys.stderr)

        analyzer = ChatAnalyzer(
            messages,
            chat_parser.participants,
            all_messages=chat_parser.all_messages,
        )
        if args.vars:
            selected_keys = [v.strip() for v in args.vars.split(',') if v.strip()]
            results = analyzer.run_selected(selected_keys)
        else:
            results = analyzer.run_all()
        enrich_results_with_research(results)

        if args.no_timeline:
            results = [r for r in results if r.key != AnalysisKey.EMOTION_TIMELINE]
        if args.no_stage:
            results = [r for r in results if r.key != AnalysisKey.RELATIONSHIP_STAGE]

        all_results.append(results)
        all_parsers.append(chat_parser)
        all_sources.append(filepath)

    if not all_results:
        print("Tidak ada file yang berhasil diproses", file=sys.stderr)
        sys.exit(1)

    deep_researcher = None
    if args.deep_research:
        if RESEARCH_STACK_AVAILABLE:
            print("Menginisialisasi Deep-Researcher mode (68 sumber akademik)...", file=sys.stderr)
            deep_researcher = DeepResearcher()
        else:
            print("Peringatan: --deep-research diminta tapi research_stack tidak tersedia", file=sys.stderr)

    for i, (results, chat_parser, filepath) in enumerate(zip(all_results, all_parsers, all_sources)):
        evidence_bundle = None
        if deep_researcher:
            print("Mengumpulkan bukti penelitian...", file=sys.stderr)
            results_dict = [asdict(r) for r in results]
            evidence_bundle = deep_researcher.get_comprehensive_evidence(results_dict)

        report_gen = ReportGenerator(results, chat_parser, args.lang)
        markdown = report_gen.generate(evidence_bundle=evidence_bundle, deep_researcher=deep_researcher)

        if hasattr(chat_parser, 'anonymization_map') and chat_parser.anonymization_map:
            reference_map = chat_parser.anonymization_map
            lines = markdown.split('\n')
            lines.append("\n## 🗝️ Pemetaan Anonimisasi")
            lines.append("\nNama pengirim telah diganti untuk melindungi privasi:")
            for real, anon in reference_map.items():
                lines.append(f"- **{anon}** → **{real}**")
            lines.append("\n*Anda dapat menghapus bagian ini sebelum membagikan laporan.*")
            markdown = '\n'.join(lines)

        if target_spec is None:
            out_dir = Path.cwd()
            out_dir.mkdir(parents=True, exist_ok=True)
            base_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filepath.stem}_analysis"
            primary_file = out_dir / f"{base_name}.{output_format}"
            html_path = out_dir / f"{base_name}.html"
        elif is_dir_target:
            out_dir = target_spec
            out_dir.mkdir(parents=True, exist_ok=True)
            base_name = f"{filepath.stem}_analysis"
            primary_file = out_dir / f"{base_name}.{output_format}"
            html_path = out_dir / f"{base_name}.html"
        else:
            target_spec.parent.mkdir(parents=True, exist_ok=True)
            if args.html:
                html_path = target_spec if target_spec.suffix.lower() == ".html" else target_spec.with_suffix(".html")
                primary_file = (
                    target_spec.with_suffix(f".{output_format}")
                    if target_spec.suffix.lower() == ".html"
                    else target_spec
                )
            else:
                primary_file = target_spec.parent / f"{target_spec.stem}.{output_format}"
                html_path = None

        if write_primary:
            if output_format == 'docx':
                if not DOCX_AVAILABLE:
                    print("❌ python-docx tidak tersedia. Install dengan: pip install python-docx", file=sys.stderr)
                    print("   Laporan tidak dapat disimpan sebagai DOCX.", file=sys.stderr)
                    sys.exit(1)
                try:
                    markdown_to_docx(markdown, primary_file)
                    print(f"Laporan DOCX tersimpan: {primary_file}", file=sys.stderr)
                except ImportError as e:
                    print(f"❌ {e}", file=sys.stderr)
                    sys.exit(1)
                except Exception as e:
                    print(f"❌ Gagal membuat DOCX: {e}", file=sys.stderr)
                    sys.exit(1)

            elif output_format == 'md':
                _write_text_safely(primary_file, markdown)
                print(f"Laporan Markdown tersimpan: {primary_file}", file=sys.stderr)

            elif output_format == 'json':
                from ..temporal_primitives import compute_chronological_bounds
                start_dt, end_dt, _, _ = compute_chronological_bounds(
                    [m.timestamp for m in chat_parser.messages]
                )
                json_data = {
                    'file': str(filepath),
                    'format': chat_parser.format_detected,
                    'participants': list(chat_parser.participants),
                    'message_count': len(chat_parser.messages),
                    'date_range': {
                        'start': start_dt.isoformat() if start_dt else None,
                        'end': end_dt.isoformat() if end_dt else None
                    },
                    'analyses': [asdict(r) for r in results]
                }
                _write_text_safely(primary_file, json.dumps(json_data, ensure_ascii=False, indent=2))
                print(f"Data JSON tersimpan: {primary_file}", file=sys.stderr)

        if args.html and html_path is not None:
            html_content = generate_html_report(results, chat_parser, args.lang)
            _write_text_safely(html_path, html_content)
            print(f"Laporan HTML tersimpan: {html_path}", file=sys.stderr)

    print("\n✅ Analisis selesai.", file=sys.stderr)
    print("Gunakan laporan ini untuk refleksi pribadi, bukan diagnosis.", file=sys.stderr)
