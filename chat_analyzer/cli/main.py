"""Primary CLI entry point for Chat Analyzer."""

import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys

from ..analysis import ChatAnalyzer
from ..models import AnalysisKey
from ..parsers import ChatParser
from ..reporting import DOCX_AVAILABLE, ReportGenerator, markdown_to_docx
from ..research import (
    DeepResearcher,
    RESEARCH_STACK_AVAILABLE,
    ResearchStack,
    enrich_results_with_research,
)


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
    parser.add_argument('--lang', choices=['id', 'en'], default='id', help='Bahasa laporan (default: id)')
    parser.add_argument('--json', action='store_true', help='Output JSON sebagai format laporan (alternatif DOCX/Markdown)')
    parser.add_argument('--no-timeline', action='store_true', help='Skip analisis timeline emosi (lebih cepat)')
    parser.add_argument('--no-stage', action='store_true', help='Skip klasifikasi status hubungan')
    parser.add_argument('--deep-research', action='store_true',
                        help='Deep-Researcher mode: Gunakan 68 sumber akademik untuk analisis lebih mendalam')
    parser.add_argument('--list-research', action='store_true',
                        help='Tampilkan daftar semua sumber penelitian yang tersedia')

    args = parser.parse_args()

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

    if args.json:
        output_format = 'json'
    elif args.md:
        output_format = 'md'
    else:
        output_format = 'docx'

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

        if args.output:
            out_path = Path(args.output)
            if out_path.suffix:
                base_name = out_path.stem
                out_path = out_path.parent
            elif out_path.is_dir() or len(args.files) > 1:
                out_path.mkdir(parents=True, exist_ok=True)
                base_name = f"{filepath.stem}_analysis"
            else:
                out_path.mkdir(parents=True, exist_ok=True)
                base_name = f"{filepath.stem}_analysis"
        else:
            out_path = Path.cwd()
            out_path.mkdir(parents=True, exist_ok=True)
            base_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filepath.stem}_analysis"

        if output_format == 'docx':
            if not DOCX_AVAILABLE:
                print("❌ python-docx tidak tersedia. Install dengan: pip install python-docx", file=sys.stderr)
                print("   Laporan tidak dapat disimpan sebagai DOCX.", file=sys.stderr)
                sys.exit(1)
            out_file = out_path / f"{base_name}.docx"
            try:
                markdown_to_docx(markdown, out_file)
                print(f"Laporan DOCX tersimpan: {out_file}", file=sys.stderr)
            except ImportError as e:
                print(f"❌ {e}", file=sys.stderr)
                sys.exit(1)
            except Exception as e:
                print(f"❌ Gagal membuat DOCX: {e}", file=sys.stderr)
                sys.exit(1)

        elif output_format == 'md':
            out_file = out_path / f"{base_name}.md"
            out_file.write_text(markdown, encoding='utf-8')
            print(f"Laporan Markdown tersimpan: {out_file}", file=sys.stderr)

        elif output_format == 'json':
            out_file = out_path / f"{base_name}.json"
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
            out_file.write_text(json.dumps(json_data, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"Data JSON tersimpan: {out_file}", file=sys.stderr)

    print("\nSelesai. Gunakan laporan ini untuk refleksi pribadi, bukan diagnosis.", file=sys.stderr)
