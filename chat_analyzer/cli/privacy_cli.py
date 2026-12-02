"""Privacy wrapper CLI entry point for Chat Analyzer."""

import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from ..analysis import ChatAnalyzer
from ..evidence import EvidenceConfig
from ..models import AnalysisKey
from ..parsers import ChatParser
from ..privacy import PrivacyWrapper
from ..reporting import DOCX_AVAILABLE, ReportGenerator, markdown_to_docx
from ..research import enrich_results_with_research

try:
    from ..html_reporting import HTML_REPORT_AVAILABLE, generate_html_report
except ImportError:
    HTML_REPORT_AVAILABLE = False
    generate_html_report = None


def _resolve_output_plan(
    args: argparse.Namespace,
    input_count: int,
) -> Tuple[Optional[Path], Optional[Path], bool, bool, bool, bool]:
    """Validate CLI flag combinations and return (output_dir, single_out, want_json, want_md, want_docx, want_html)."""
    want_json = bool(args.json)
    want_docx = bool(args.docx)
    want_html = bool(args.html)
    want_md = not want_json and not want_docx

    if args.include_map and not args.anonymize:
        print("❌ --include-map hanya dapat digunakan bersama --anonymize.", file=sys.stderr)
        sys.exit(1)
    if args.restore and not args.anonymize:
        print("❌ --restore hanya dapat digunakan bersama --anonymize.", file=sys.stderr)
        sys.exit(1)
    if args.include_map and args.restore:
        print("❌ --include-map dan --restore tidak boleh digabung.", file=sys.stderr)
        sys.exit(1)
    if want_html and args.restore:
        print("❌ --html dan --restore tidak boleh digabung.", file=sys.stderr)
        sys.exit(1)
    if want_html and args.include_map:
        print("❌ --html dan --include-map tidak boleh digabung.", file=sys.stderr)
        sys.exit(1)
    if want_html and (not HTML_REPORT_AVAILABLE or generate_html_report is None):
        print("❌ HTML laporan tidak tersedia; output HTML tidak dapat dibuat.", file=sys.stderr)
        sys.exit(1)

    output_dir: Optional[Path] = None
    single_out: Optional[Path] = None

    if args.output:
        out_str = str(args.output)
        out_path = Path(out_str)
        if out_path.exists() and out_path.is_dir():
            output_dir = out_path
        elif out_path.exists() and out_path.is_file():
            if input_count > 1:
                print("❌ Tujuan file tunggal tidak dapat digunakan untuk banyak input.", file=sys.stderr)
                sys.exit(1)
            single_out = out_path
        elif out_str.endswith(("/", "\\")) or out_path.suffix == "":
            output_dir = out_path
        else:
            if input_count > 1:
                print("❌ Untuk banyak input, tentukan direktori output (bukan file tunggal).", file=sys.stderr)
                sys.exit(1)
            single_out = out_path

        if single_out is not None:
            ext = single_out.suffix.lower()
            if want_json and want_docx:
                print("❌ File output tunggal tidak dapat mewakili format JSON dan DOCX sekaligus.", file=sys.stderr)
                sys.exit(1)
            if want_json and ext != ".json":
                print("❌ Ekstensi file output harus .json saat menggunakan --json.", file=sys.stderr)
                sys.exit(1)
            if want_docx and not want_json and ext != ".docx":
                print("❌ Ekstensi file output harus .docx saat menggunakan --docx.", file=sys.stderr)
                sys.exit(1)
            if not want_json and not want_docx:
                if want_html and ext == ".html":
                    want_md = False
                elif ext not in (".md", ".markdown"):
                    if want_html:
                        print("❌ Ekstensi file output harus .md atau .html.", file=sys.stderr)
                    else:
                        print("❌ Ekstensi file output harus .md untuk laporan Markdown.", file=sys.stderr)
                    sys.exit(1)
        elif output_dir is not None and want_docx and not want_json:
            # Preserve legacy non-JSON directory compatibility: --docx emits both Markdown and DOCX.
            want_md = True
    else:
        if want_docx:
            print("❌ --docx memerlukan tujuan -o berupa direktori atau file .docx.", file=sys.stderr)
            sys.exit(1)
        if want_html:
            print("❌ --html memerlukan tujuan -o berupa direktori atau file output.", file=sys.stderr)
            sys.exit(1)

    if args.include_map and not (want_md or want_docx):
        print("❌ --include-map hanya berlaku pada output laporan Markdown atau DOCX.", file=sys.stderr)
        sys.exit(1)
    if args.restore and not (want_md or want_docx):
        print("❌ --restore hanya berlaku pada output laporan Markdown atau DOCX.", file=sys.stderr)
        sys.exit(1)

    if want_docx and not want_md and not DOCX_AVAILABLE:
        print(
            "❌ python-docx tidak tersedia; output DOCX tidak dapat dibuat.",
            file=sys.stderr,
        )
        sys.exit(1)

    return output_dir, single_out, want_json, want_md, want_docx, want_html


def _unique_temp_sibling_path(directory: Path, prefix: str, suffix: str) -> Path:
    """Return a non-existing neutral temporary path inside directory."""
    while True:
        candidate = directory / f"{prefix}_{uuid.uuid4().hex[:8]}{suffix}"
        if not candidate.exists():
            return candidate


def _unique_temp_docx_path(directory: Path) -> Path:
    """Return a non-existing neutral temporary DOCX path inside directory."""
    return _unique_temp_sibling_path(directory, "docx_tmp", ".docx")


def _replace_path(src: Path, dst: Path) -> None:
    """Replace dst with src cleanly (isolated helper for filesystem transaction testing)."""
    src.replace(dst)


def _remove_temp_file(temp_path: Optional[Path]) -> bool:
    """Remove only the temporary or rolled-back file created by the current process.

    Returns True when temp_path is None, absent, or deleted; False if deletion fails with OSError.
    """
    if temp_path is None:
        return True
    try:
        temp_path.unlink()
        return True
    except FileNotFoundError:
        return True
    except OSError:
        return False


def _cleanup_new_empty_dir(directory: Path, existed_before: bool) -> bool:
    """Remove directory only if created by this process and completely empty.

    Returns True when directory existed beforehand, is already absent, or rmdir succeeds.
    Returns False if a newly created directory is non-empty or cannot be inspected/removed.
    """
    if existed_before:
        return True
    try:
        if any(directory.iterdir()):
            return False
        directory.rmdir()
        return True
    except FileNotFoundError:
        return True
    except OSError:
        return False


def _stage_failure_message(kind: str, is_import_error: bool, cleanup_ok: bool) -> str:
    """Return neutral Indonesian diagnostic for temp staging failures."""
    if kind == "docx":
        base = (
            "❌ python-docx tidak tersedia; output DOCX tidak dapat dibuat"
            if is_import_error
            else "❌ Gagal mengonversi laporan ke DOCX"
        )
    elif kind == "json":
        base = "❌ Gagal menulis file JSON sementara"
    elif kind == "html":
        base = "❌ Gagal menulis file HTML sementara"
    elif kind == "md":
        base = "❌ Gagal menulis file Markdown sementara"
    else:
        base = "❌ Gagal menulis output sementara"
    return f"{base}." if cleanup_ok else f"{base}; pembersihan sementara belum lengkap."


def _publish_output_bundle(
    target_dir: Path,
    specs: List[Tuple[str, str, Path, Callable[[Path], None], str, str]],
    *,
    dir_existed_before: bool,
) -> None:
    """Publish 1..N files in target_dir using a rollback-aware best-effort temp+backup protocol.

    Each item in specs is (prefix_base, suffix, target_path, write_fn, kind, success_prefix).
    """
    temp_paths: List[Path] = []
    for prefix_base, suffix, _target, write_fn, kind, _label in specs:
        tmp_path = _unique_temp_sibling_path(target_dir, f"{prefix_base}_tmp", suffix)
        temp_paths.append(tmp_path)
        try:
            write_fn(tmp_path)
        except ImportError:
            temps_ok = all(_remove_temp_file(tp) for tp in temp_paths)
            dir_ok = _cleanup_new_empty_dir(target_dir, dir_existed_before)
            print(_stage_failure_message(kind, True, temps_ok and dir_ok), file=sys.stderr)
            sys.exit(1)
        except Exception:
            temps_ok = all(_remove_temp_file(tp) for tp in temp_paths)
            dir_ok = _cleanup_new_empty_dir(target_dir, dir_existed_before)
            print(_stage_failure_message(kind, False, temps_ok and dir_ok), file=sys.stderr)
            sys.exit(1)

    had_existing = [target.exists() for _p, _s, target, _w, _k, _l in specs]
    bak_paths: List[Optional[Path]] = [None] * len(specs)
    backed_up = [False] * len(specs)
    published = [False] * len(specs)

    try:
        for idx, (prefix_base, suffix, target, _w, _k, _l) in enumerate(specs):
            if had_existing[idx]:
                bak = _unique_temp_sibling_path(target_dir, f"{prefix_base}_bak", suffix)
                bak_paths[idx] = bak
                _replace_path(target, bak)
                backed_up[idx] = True

        for idx, (_p, _s, target, _w, _k, _l) in enumerate(specs):
            _replace_path(temp_paths[idx], target)
            published[idx] = True
    except Exception:
        recovery_failed = False
        cleanup_failed = False

        for idx in range(len(specs) - 1, -1, -1):
            target = specs[idx][2]
            if published[idx] and not had_existing[idx]:
                if not _remove_temp_file(target):
                    recovery_failed = True

        for idx in range(len(specs) - 1, -1, -1):
            bak = bak_paths[idx]
            target = specs[idx][2]
            if backed_up[idx] and bak is not None:
                try:
                    _replace_path(bak, target)
                except OSError:
                    recovery_failed = True

        for tp in temp_paths:
            if not _remove_temp_file(tp):
                cleanup_failed = True
        if not _cleanup_new_empty_dir(target_dir, dir_existed_before):
            cleanup_failed = True

        backups_retained = False
        for idx, was_backed_up in enumerate(backed_up):
            bak = bak_paths[idx]
            if was_backed_up and bak is not None:
                try:
                    if bak.exists():
                        backups_retained = True
                except OSError:
                    backups_retained = True

        if recovery_failed and cleanup_failed:
            msg = (
                "❌ Publikasi output gagal; pemulihan dan pembersihan belum lengkap; cadangan pemulihan dipertahankan."
                if backups_retained
                else "❌ Publikasi output gagal; pemulihan dan pembersihan belum lengkap."
            )
        elif recovery_failed:
            msg = (
                "❌ Publikasi output gagal; pemulihan belum lengkap dan cadangan pemulihan dipertahankan."
                if backups_retained
                else "❌ Publikasi output gagal; pemulihan belum lengkap."
            )
        elif cleanup_failed:
            msg = "❌ Publikasi output gagal; pembersihan sementara belum lengkap."
        else:
            msg = "❌ Publikasi output gagal; perubahan dibatalkan."
        print(msg, file=sys.stderr)
        sys.exit(1)

    backup_cleanup_failed = False
    for bak in bak_paths:
        if bak is not None and bak.exists():
            try:
                bak.unlink()
            except OSError:
                backup_cleanup_failed = True

    if backup_cleanup_failed:
        print(
            "  ⚠️ Peringatan: cadangan sementara gagal dihapus setelah publikasi berhasil.",
            file=sys.stderr,
        )

    for _p, _s, target, _w, _k, success_prefix in specs:
        print(f"  {success_prefix}: {target.name}", file=sys.stderr)


def _publish_json_and_docx_directory(
    output_dir: Path,
    json_file: Path,
    docx_file: Path,
    json_data: Dict[str, Any],
    markdown: str,
    *,
    dir_existed_before: bool,
    html_file: Optional[Path] = None,
    html_content: Optional[str] = None,
) -> None:
    """Publish JSON, DOCX, and optional HTML using a rollback-aware best-effort transaction."""
    json_text = json.dumps(json_data, ensure_ascii=False, indent=2)
    specs: List[Tuple[str, str, Path, Callable[[Path], None], str, str]] = [
        ("json", ".json", json_file, lambda p: p.write_text(json_text, encoding="utf-8"), "json", "✅ Data JSON"),
        ("docx", ".docx", docx_file, lambda p: markdown_to_docx(markdown, p), "docx", "✅ Laporan DOCX"),
    ]
    if html_file is not None and html_content is not None:
        specs.append(
            ("html", ".html", html_file, lambda p: p.write_text(html_content, encoding="utf-8"), "html", "✅ Laporan HTML")
        )
    _publish_output_bundle(output_dir, specs, dir_existed_before=dir_existed_before)


def _build_json_payload(
    source_label: str,
    chat_parser: ChatParser,
    anonymized: bool,
    results: list,
) -> Dict[str, Any]:
    from ..temporal_primitives import compute_chronological_bounds
    start_dt, end_dt, _, _ = compute_chronological_bounds(
        [m.timestamp for m in chat_parser.messages]
    )
    return {
        "file": source_label,
        "format": chat_parser.format_detected,
        "participants": sorted(chat_parser.participants),
        "message_count": len(chat_parser.messages),
        "date_range": {
            "start": start_dt.isoformat() if start_dt else None,
            "end": end_dt.isoformat() if end_dt else None,
        },
        "anonymized": anonymized,
        "analyses": [asdict(r) for r in results],
    }


def main():
    parser = argparse.ArgumentParser(
        description="Privacy-Safe Chat Analyzer",
        epilog="""
Mode privasi:
  --anonymize     Ganti nama dengan A, B, C sebelum analisis
  --no-cleanup    Simpan file anonim (untuk debugging)
  --restore       Kembalikan nama asli di laporan Markdown/DOCX
  --include-map   Sertakan lampiran pemetaan anonimisasi di Markdown/DOCX
  --docx          Export ke format DOCX (butuh python-docx)
        """
    )
    parser.add_argument('files', nargs='+', help='File chat export')
    parser.add_argument('-o', '--output', help='File output atau direktori')
    parser.add_argument('--anonymize', action='store_true', help='Anonymize names before analysis')
    parser.add_argument('--no-cleanup', action='store_true', help='Keep anonymized file')
    parser.add_argument('--restore', action='store_true', help='Restore names in final report')
    parser.add_argument(
        '--include-map',
        action='store_true',
        help='Include anonymization mapping appendix in anonymized Markdown/DOCX report',
    )
    parser.add_argument('--lang', choices=['id', 'en'], default='id')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--no-timeline', action='store_true')
    parser.add_argument('--no-stage', action='store_true')
    parser.add_argument('--html', action='store_true', help='Export HTML report (self-contained with SVG charts)')
    parser.add_argument('--docx', action='store_true', help='Export to DOCX format')

    args = parser.parse_args()

    input_files: List[Path] = []
    for filepath_str in args.files:
        filepath = Path(filepath_str)
        if not filepath.exists() or not filepath.is_file():
            if args.anonymize:
                print("❌ File input tidak ditemukan atau tidak valid.", file=sys.stderr)
            else:
                print(f"❌ File tidak ditemukan: {filepath.name}", file=sys.stderr)
            sys.exit(1)
        input_files.append(filepath)

    if not input_files:
        print("❌ Tidak ada file yang valid", file=sys.stderr)
        sys.exit(1)

    output_dir, single_out, want_json, want_md, want_docx, want_html = _resolve_output_plan(
        args, len(input_files)
    )

    warnings: List[str] = []
    stdout_json_payloads: List[Dict[str, Any]] = []
    processed_count = 0

    for file_idx, filepath in enumerate(input_files, start=1):
        if args.anonymize:
            print(f"📄 Memproses input #{file_idx} ([ANONYMIZED_SOURCE])", file=sys.stderr)
        else:
            print(f"📄 Memproses: {filepath.name}", file=sys.stderr)

        wrapper: Optional[PrivacyWrapper] = None
        evidence_config: Optional[EvidenceConfig] = None
        source_label = "[ANONYMIZED_SOURCE]" if args.anonymize else filepath.name

        try:
            if args.anonymize:
                raw_text = filepath.read_text(encoding='utf-8', errors='ignore')
                if not raw_text.strip():
                    print("❌ Anonimisasi gagal: file input kosong.", file=sys.stderr)
                    sys.exit(1)

                wrapper = PrivacyWrapper(filepath)
                try:
                    analyze_file = wrapper.anonymize()
                    safe_anon_map = wrapper.build_evidence_anonymization_map()
                    evidence_config = EvidenceConfig(anonymization_map=safe_anon_map)
                except ValueError:
                    print(
                        "❌ Anonimisasi gagal: format tidak didukung atau pemetaan peserta tidak aman.",
                        file=sys.stderr,
                    )
                    sys.exit(1)

                print("  ✅ File berhasil dianonimkan", file=sys.stderr)
            else:
                analyze_file = filepath
                print("  ⚠️  RUNNING WITHOUT ANONYMIZATION - NAMA ADA DI LAPORAN", file=sys.stderr)
                print("   Lanjutkan? (y/N): ", end="", file=sys.stderr, flush=True)
                try:
                    confirm = input().strip().lower()
                except EOFError:
                    confirm = ""
                if confirm != 'y':
                    print("   Dilewati.", file=sys.stderr)
                    continue
                warnings.append(f"{filepath.name}: tanpa anonimisasi")

            chat_parser = ChatParser()
            try:
                messages = chat_parser.parse_file(
                    analyze_file,
                    source_label="[ANONYMIZED_SOURCE]" if args.anonymize else None,
                )
            except ValueError as e:
                if args.anonymize:
                    print("❌ Gagal memparse file hasil anonimisasi.", file=sys.stderr)
                    sys.exit(1)
                print(f"❌ Gagal parse: {e}", file=sys.stderr)
                sys.exit(1)

            if args.anonymize and not chat_parser.participants:
                print("❌ Anonimisasi gagal: tidak ada pengirim valid setelah parsing.", file=sys.stderr)
                sys.exit(1)

            print(f"  {len(messages)} pesan, {len(chat_parser.participants)} peserta", file=sys.stderr)

            analyzer = ChatAnalyzer(
                messages,
                chat_parser.participants,
                all_messages=chat_parser.all_messages,
                evidence_config=evidence_config,
            )
            results = analyzer.run_all()
            enrich_results_with_research(results)

            if args.no_timeline:
                results = [r for r in results if r.key != AnalysisKey.EMOTION_TIMELINE]
            if args.no_stage:
                results = [r for r in results if r.key != AnalysisKey.RELATIONSHIP_STAGE]

            markdown = ""
            if want_md or want_docx:
                report_gen = ReportGenerator(results, chat_parser, args.lang)
                markdown = report_gen.generate()

                if wrapper and args.include_map:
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
                    restored = wrapper.restore_report(markdown)
                    if restored != markdown:
                        markdown = restored
                        print("  ✅ Nama dikembalikan di laporan", file=sys.stderr)
                    else:
                        print(
                            "  ℹ️ --restore selesai tanpa perubahan: template laporan tidak memuat token pseudonim tebal (**A**, **B**).",
                            file=sys.stderr,
                        )

            json_data: Optional[Dict[str, Any]] = None
            if want_json:
                json_data = _build_json_payload(source_label, chat_parser, args.anonymize, results)

            html_content: Optional[str] = None
            if want_html:
                try:
                    html_content = generate_html_report(results, chat_parser, args.lang)
                except Exception:
                    print("❌ Gagal membuat konten laporan HTML.", file=sys.stderr)
                    sys.exit(1)

            if output_dir is not None:
                dir_existed_before = output_dir.exists()
                output_dir.mkdir(parents=True, exist_ok=True)
                if args.anonymize:
                    base_name = f"chat_{file_idx:03d}"
                elif len(input_files) > 1:
                    base_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filepath.stem}_analysis"
                else:
                    base_name = filepath.stem

                if want_docx and want_md:
                    # Legacy non-JSON directory compatibility: publish MD (and optional HTML) first, then DOCX.
                    legacy_specs: List[Tuple[str, str, Path, Callable[[Path], None], str, str]] = [
                        (
                            "md",
                            ".md",
                            output_dir / f"{base_name}.md",
                            lambda p, txt=markdown: p.write_text(txt, encoding="utf-8"),
                            "md",
                            "✅ Laporan",
                        )
                    ]
                    if want_html and html_content is not None:
                        legacy_specs.append(
                            (
                                "html",
                                ".html",
                                output_dir / f"{base_name}.html",
                                lambda p, txt=html_content: p.write_text(txt, encoding="utf-8"),
                                "html",
                                "✅ Laporan HTML",
                            )
                        )
                    _publish_output_bundle(output_dir, legacy_specs, dir_existed_before=dir_existed_before)

                    docx_file = output_dir / f"{base_name}.docx"
                    tmp_docx = _unique_temp_docx_path(output_dir)
                    try:
                        markdown_to_docx(markdown, tmp_docx)
                        _replace_path(tmp_docx, docx_file)
                        print(f"  ✅ Laporan DOCX: {docx_file.name}", file=sys.stderr)
                    except ImportError:
                        if not _remove_temp_file(tmp_docx):
                            print(
                                "  ⚠️ Peringatan: file sementara DOCX gagal dihapus.",
                                file=sys.stderr,
                            )
                        print("❌ python-docx tidak tersedia.", file=sys.stderr)
                        print("     Laporan tetap tersimpan sebagai Markdown saja.", file=sys.stderr)
                        warnings.append(f"{source_label}: DOCX gagal (python-docx tidak tersedia)")
                    except Exception:
                        if not _remove_temp_file(tmp_docx):
                            print(
                                "❌ Gagal membuat laporan DOCX; pembersihan sementara belum lengkap.",
                                file=sys.stderr,
                            )
                            sys.exit(1)
                        raise
                elif want_json and want_docx and json_data is not None:
                    _publish_json_and_docx_directory(
                        output_dir,
                        output_dir / f"{base_name}.json",
                        output_dir / f"{base_name}.docx",
                        json_data,
                        markdown,
                        dir_existed_before=dir_existed_before,
                        html_file=(output_dir / f"{base_name}.html") if want_html else None,
                        html_content=html_content,
                    )
                else:
                    dir_specs: List[Tuple[str, str, Path, Callable[[Path], None], str, str]] = []
                    if want_md:
                        dir_specs.append(
                            (
                                "md",
                                ".md",
                                output_dir / f"{base_name}.md",
                                lambda p, txt=markdown: p.write_text(txt, encoding="utf-8"),
                                "md",
                                "✅ Laporan",
                            )
                        )
                    if want_json and json_data is not None:
                        json_text = json.dumps(json_data, ensure_ascii=False, indent=2)
                        dir_specs.append(
                            (
                                "json",
                                ".json",
                                output_dir / f"{base_name}.json",
                                lambda p, txt=json_text: p.write_text(txt, encoding="utf-8"),
                                "json",
                                "✅ Data JSON",
                            )
                        )
                    if want_docx:
                        dir_specs.append(
                            (
                                "docx",
                                ".docx",
                                output_dir / f"{base_name}.docx",
                                lambda p, md_txt=markdown: markdown_to_docx(md_txt, p),
                                "docx",
                                "✅ Laporan DOCX",
                            )
                        )
                    if want_html and html_content is not None:
                        dir_specs.append(
                            (
                                "html",
                                ".html",
                                output_dir / f"{base_name}.html",
                                lambda p, txt=html_content: p.write_text(txt, encoding="utf-8"),
                                "html",
                                "✅ Laporan HTML",
                            )
                        )
                    _publish_output_bundle(output_dir, dir_specs, dir_existed_before=dir_existed_before)
            elif single_out is not None:
                parent_existed_before = single_out.parent.exists()
                single_out.parent.mkdir(parents=True, exist_ok=True)
                if want_docx and not want_html:
                    tmp_docx = _unique_temp_docx_path(single_out.parent)
                    try:
                        markdown_to_docx(markdown, tmp_docx)
                        _replace_path(tmp_docx, single_out)
                        print(f"  ✅ Laporan DOCX: {single_out.name}", file=sys.stderr)
                    except ImportError:
                        docx_ok = _remove_temp_file(tmp_docx)
                        dir_ok = _cleanup_new_empty_dir(single_out.parent, parent_existed_before)
                        if docx_ok and dir_ok:
                            print(
                                "❌ python-docx tidak tersedia; output DOCX tidak dapat dibuat.",
                                file=sys.stderr,
                            )
                        else:
                            print(
                                "❌ python-docx tidak tersedia; output DOCX tidak dapat dibuat; pembersihan sementara belum lengkap.",
                                file=sys.stderr,
                            )
                        sys.exit(1)
                    except Exception:
                        docx_ok = _remove_temp_file(tmp_docx)
                        dir_ok = _cleanup_new_empty_dir(single_out.parent, parent_existed_before)
                        if docx_ok and dir_ok:
                            print("❌ Gagal membuat laporan DOCX.", file=sys.stderr)
                        else:
                            print(
                                "❌ Gagal membuat laporan DOCX; pembersihan sementara belum lengkap.",
                                file=sys.stderr,
                            )
                        sys.exit(1)
                else:
                    single_specs: List[Tuple[str, str, Path, Callable[[Path], None], str, str]] = []
                    if want_json and json_data is not None:
                        json_text = json.dumps(json_data, ensure_ascii=False, indent=2)
                        single_specs.append(
                            (
                                "json",
                                ".json",
                                single_out,
                                lambda p, txt=json_text: p.write_text(txt, encoding="utf-8"),
                                "json",
                                "✅ Data JSON",
                            )
                        )
                    elif want_docx:
                        single_specs.append(
                            (
                                "docx",
                                ".docx",
                                single_out,
                                lambda p, md_txt=markdown: markdown_to_docx(md_txt, p),
                                "docx",
                                "✅ Laporan DOCX",
                            )
                        )
                    elif want_md:
                        single_specs.append(
                            (
                                "md",
                                ".md",
                                single_out,
                                lambda p, txt=markdown: p.write_text(txt, encoding="utf-8"),
                                "md",
                                "✅ Laporan",
                            )
                        )
                    if want_html and html_content is not None:
                        html_target = (
                            single_out
                            if (not want_json and not want_docx and not want_md)
                            else single_out.with_suffix(".html")
                        )
                        single_specs.append(
                            (
                                "html",
                                ".html",
                                html_target,
                                lambda p, txt=html_content: p.write_text(txt, encoding="utf-8"),
                                "html",
                                "✅ Laporan HTML",
                            )
                        )
                    _publish_output_bundle(
                        single_out.parent,
                        single_specs,
                        dir_existed_before=parent_existed_before,
                    )
            else:
                if want_json and json_data is not None:
                    stdout_json_payloads.append(json_data)
                else:
                    print(markdown)

            processed_count += 1
        finally:
            if wrapper and not args.no_cleanup:
                wrapper.cleanup()

        print(file=sys.stderr)

    if processed_count == 0:
        print("❌ Tidak ada file input yang diproses.", file=sys.stderr)
        sys.exit(1)

    if want_json and output_dir is None and single_out is None:
        out_payload: Any = (
            stdout_json_payloads[0] if len(stdout_json_payloads) == 1 else stdout_json_payloads
        )
        print(json.dumps(out_payload, ensure_ascii=False, indent=2))

    if warnings:
        print("=== PERINGATAN ===", file=sys.stderr)
        for w in warnings:
            print(f"  ⚠️ {w}", file=sys.stderr)

    print("\nSelesai. Gunakan laporan ini untuk refleksi pribadi, bukan diagnosis.", file=sys.stderr)


if __name__ == "__main__":
    main()
