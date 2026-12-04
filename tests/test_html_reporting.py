"""HTML reporting module tests.

Tests actual HTML generation behavior, CLI integration, and security.
"""

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from chat_analyzer.models import AnalysisKey
from chat_analyzer.parsers import ChatParser
from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.reporting import DOCX_AVAILABLE
from chat_analyzer.html_reporting import generate_html_report, HTML_REPORT_AVAILABLE

REPO_ROOT = Path(__file__).resolve().parent.parent
PKG_DIR = REPO_ROOT / "chat_analyzer"
SAMPLE_CHAT_PATH = Path(__file__).resolve().parent / "fixtures" / "sample_chat.txt"


def _run_cli_html(tmp_path, extra_args=None, input_file=None, include_html_flag=True):
    """Run CLI and optionally include --html flag.

    Args:
        tmp_path: Temporary directory for output
        extra_args: Additional CLI arguments
        input_file: Input file path (defaults to sample)
        include_html_flag: Whether to include --html in the command
    """
    out_path = tmp_path / "report.html"
    cmd = [
        sys.executable,
        "-m",
        "chat_analyzer",
        str(input_file or SAMPLE_CHAT_PATH),
        "-o",
        str(out_path),
    ]
    if include_html_flag:
        cmd.extend(["--html"])
    if extra_args:
        cmd.extend(extra_args)
    result = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    return out_path, result


def _make_parser_and_results():
    """Build a real parser and analysis results from the sample fixture."""
    p = ChatParser()
    msgs = p.parse_file(SAMPLE_CHAT_PATH)
    participants = {m.sender for m in msgs}
    analyzer = ChatAnalyzer(msgs, participants)
    return p, analyzer.run_all()


def test_html_cli_opt_in(tmp_path):
    """HTML generation is opt-in - default should not generate HTML."""
    # Without --html flag, HTML should NOT be generated (file should not exist)
    out_path, result = _run_cli_html(tmp_path, include_html_flag=False)
    assert not out_path.exists()
    # The default run still succeeded; check stderr for warning
    # without --html flag, HTML generation should not proceed

    # With --html flag, HTML should be generated
    out_path, result = _run_cli_html(tmp_path, include_html_flag=True)
    assert out_path.exists()
    html_content = out_path.read_text(encoding="utf-8")
    assert "<html" in html_content
    assert "<title>Laporan Analisis Pola Komunikasi Chat</title>" in html_content


def test_html_cli_output_path(tmp_path):
    """Test correct output path handling for HTML."""
    # File output: HTML goes to the given path
    out_file = tmp_path / "report.html"
    out_path, result = _run_cli_html(tmp_path, extra_args=["--html"])
    assert out_path.exists()
    html_content = out_path.read_text(encoding="utf-8")
    assert "<html" in html_content


def test_html_cli_invalid_input(tmp_path):
    """Test HTML behavior with invalid input file."""
    invalid_path = tmp_path / "nonexistent.txt"
    out_path = tmp_path / "report.html"
    cmd = [
        sys.executable,
        "-m",
        "chat_analyzer",
        str(invalid_path),
        "--html",
        "-o",
        str(out_path),
    ]
    result = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert not out_path.exists()


def test_html_report_structure(tmp_path):
    """Verify HTML document structure and security."""
    parser, results = _make_parser_and_results()

    out_path = tmp_path / "test.html"
    html_content = generate_html_report(results, parser, "en", str(out_path))
    assert out_path.exists()

    assert "<!DOCTYPE html>" in html_content
    assert '<html lang="en">' in html_content
    assert "<title>Laporan Analisis Pola Komunikasi Chat</title>" in html_content
    # The actual HTML uses newline between </body> and </html>
    assert "</body>\n</html>" in html_content

    # Security: no script injection, inline CSS only
    assert "<script" not in html_content
    assert "<style" in html_content
    assert "stylesheet" not in html_content

    # Chart containers present because emotion timeline has data
    assert 'class="chart-container">' in html_content
    assert 'class="emotion-bar"' in html_content


def test_html_empty_data_behavior(tmp_path):
    """Test HTML generation when emotion timeline data is empty."""
    parser, results = _make_parser_and_results()

    for r in results:
        if r.key == AnalysisKey.EMOTION_TIMELINE:
            r.findings["timeline"] = []
        if r.key == AnalysisKey.RESPONSE_TIME:
            r.findings.clear()

    out_path = tmp_path / "empty.html"
    html_content = generate_html_report(results, parser, "en", str(out_path))
    assert out_path.exists()
    # With empty emotion timeline AND empty response_time, no actual SVG chart divs generated.
    # Note: ".chart-container" still appears as a CSS class definition in <style>, so we
    # must check for actual chart container divs, not the CSS selector string.
    # Also "Timeline Emosi" appears as a Markdown section heading (section 9) even when
    # the emotion data is empty, so we check for the SVG chart title specifically.
    assert 'class="chart-container">' not in html_content
    assert "<svg" not in html_content
    assert "Timeline Emosi (Bulan)" not in html_content


def test_html_cli_missing_dependency(tmp_path):
    """Test HTML behavior when the module is unavailable."""
    original_module = PKG_DIR / "html_reporting" / "__init__.py"
    backup_path = original_module.with_suffix(".bak")
    original_module.rename(backup_path)
    try:
        out_path, result = _run_cli_html(tmp_path, extra_args=["--html"])
        assert "HTML laporan tidak tersedia" in result.stderr or "ImportError" in result.stderr
    finally:
        backup_path.rename(original_module)


def test_html_escaping(tmp_path):
    """Test HTML escaping of untrusted content."""
    parser, results = _make_parser_and_results()

    for r in results:
        if r.key == AnalysisKey.EMOTION_TIMELINE and "timeline" in r.findings:
            for item in r.findings["timeline"]:
                item["month"] = "<script>alert('xss')</script>"

    out_path = tmp_path / "xss.html"
    html_content = generate_html_report(results, parser, "en", str(out_path))
    assert out_path.exists()
    assert "<script>alert" not in html_content
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_content


def _write_distinct_chat(path: Path) -> Path:
    """Write a sample WhatsApp chat with distinctive participant names for leak checks."""
    path.write_text(
        "\n".join(
            [
                "[15/01/2024, 10:30:15] RakaPratama: Hai, apa kabar?",
                "[15/01/2024, 10:31:20] SintaDewi: Hai! Kabar baik, kamu?",
                "[15/01/2024, 10:32:00] RakaPratama: Baik juga. Lagi sibuk?",
                "[15/01/2024, 10:33:10] SintaDewi: Lumayan sibuk kerja hari ini.",
                "[16/01/2024, 09:00:00] RakaPratama: Selamat pagi, semangat kerjanya.",
                "[16/01/2024, 09:05:00] SintaDewi: Pagi juga, terima kasih banyak!",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _run_module(module: str, args, cwd=REPO_ROOT):
    """Run a Python module CLI subprocess and return CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )


def test_main_cli_html_only_single_file_does_not_create_docx(tmp_path):
    """Passing -o report.html --html writes only HTML without silently creating a DOCX."""
    out_html = tmp_path / "only_report.html"
    result = _run_module(
        "chat_analyzer",
        [str(SAMPLE_CHAT_PATH), "--html", "-o", str(out_html)],
    )
    assert result.returncode == 0, result.stderr
    assert out_html.exists()
    assert "<!DOCTYPE html>" in out_html.read_text(encoding="utf-8")
    assert not out_html.with_suffix(".docx").exists()


def test_main_cli_html_preserves_primary_formats_and_rejects_bad_ext(tmp_path):
    """Combining --html with --md/--json/--docx preserves primary outputs and rejects ambiguous extensions."""
    md_out = tmp_path / "combo.md"
    res_md = _run_module(
        "chat_analyzer",
        [str(SAMPLE_CHAT_PATH), "--md", "--html", "-o", str(md_out)],
    )
    assert res_md.returncode == 0, res_md.stderr
    assert md_out.exists()
    assert md_out.with_suffix(".html").exists()
    assert not md_out.read_text(encoding="utf-8").lstrip().startswith("<!DOCTYPE html>")
    assert "<!DOCTYPE html>" in md_out.with_suffix(".html").read_text(encoding="utf-8")

    json_out = tmp_path / "combo.json"
    res_json = _run_module(
        "chat_analyzer",
        [str(SAMPLE_CHAT_PATH), "--json", "--html", "-o", str(json_out)],
    )
    assert res_json.returncode == 0, res_json.stderr
    assert json_out.exists()
    assert json_out.with_suffix(".html").exists()
    parsed = json.loads(json_out.read_text(encoding="utf-8"))
    assert "analyses" in parsed
    assert "<!DOCTYPE html>" in json_out.with_suffix(".html").read_text(encoding="utf-8")

    if DOCX_AVAILABLE:
        docx_out = tmp_path / "combo.docx"
        res_docx = _run_module(
            "chat_analyzer",
            [str(SAMPLE_CHAT_PATH), "--docx", "--html", "-o", str(docx_out)],
        )
        assert res_docx.returncode == 0, res_docx.stderr
        assert docx_out.exists()
        assert docx_out.with_suffix(".html").exists()
        assert docx_out.read_bytes().startswith(b"PK")

    bad_out = tmp_path / "bad.txt"
    res_bad = _run_module(
        "chat_analyzer",
        [str(SAMPLE_CHAT_PATH), "--html", "-o", str(bad_out)],
    )
    assert res_bad.returncode != 0
    assert not bad_out.exists()
    assert not bad_out.with_suffix(".html").exists()

    dir_out = tmp_path / "dir_out"
    res_dir = _run_module(
        "chat_analyzer",
        [str(SAMPLE_CHAT_PATH), "--md", "--html", "-o", str(dir_out) + "/"],
    )
    assert res_dir.returncode == 0, res_dir.stderr
    assert (dir_out / f"{SAMPLE_CHAT_PATH.stem}_analysis.md").exists()
    assert (dir_out / f"{SAMPLE_CHAT_PATH.stem}_analysis.html").exists()


def test_privacy_cli_html_anonymized_directory_and_single_file_modes(tmp_path):
    """Privacy CLI --html supports directory, HTML-only, JSON+HTML, and DOCX+JSON+HTML without leaking PII."""
    chat_path = _write_distinct_chat(tmp_path / "secret_raka_sinta_chat.txt")

    # 1. Directory Markdown + HTML
    anon_dir = tmp_path / "anon_dir"
    res_dir = _run_module(
        "chat_analyzer.cli.privacy_cli",
        [str(chat_path), "--anonymize", "--html", "-o", str(anon_dir)],
    )
    assert res_dir.returncode == 0, res_dir.stderr
    md_file = anon_dir / "chat_001.md"
    html_file = anon_dir / "chat_001.html"
    assert md_file.exists()
    assert html_file.exists()
    html_text = html_file.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_text
    assert "[ANONYMIZED_SOURCE]" in html_text
    for secret in ("RakaPratama", "SintaDewi", "secret_raka_sinta_chat"):
        assert secret not in html_text
        assert secret not in md_file.read_text(encoding="utf-8")

    # 2. Single-file HTML-only
    solo_html = tmp_path / "solo.html"
    res_solo = _run_module(
        "chat_analyzer.cli.privacy_cli",
        [str(chat_path), "--anonymize", "--html", "-o", str(solo_html)],
    )
    assert res_solo.returncode == 0, res_solo.stderr
    assert solo_html.exists()
    assert not solo_html.with_suffix(".md").exists()
    solo_text = solo_html.read_text(encoding="utf-8")
    for secret in ("RakaPratama", "SintaDewi", "secret_raka_sinta_chat"):
        assert secret not in solo_text

    # 3. Single-file JSON + HTML
    bundle_json = tmp_path / "bundle.json"
    res_json = _run_module(
        "chat_analyzer.cli.privacy_cli",
        [str(chat_path), "--anonymize", "--json", "--html", "-o", str(bundle_json)],
    )
    assert res_json.returncode == 0, res_json.stderr
    assert bundle_json.exists()
    assert bundle_json.with_suffix(".html").exists()
    json_raw = bundle_json.read_text(encoding="utf-8")
    payload = json.loads(json_raw)
    assert payload["anonymized"] is True
    assert payload["file"] == "[ANONYMIZED_SOURCE]"
    for secret in ("RakaPratama", "SintaDewi", "secret_raka_sinta_chat"):
        assert secret not in json_raw
        assert secret not in bundle_json.with_suffix(".html").read_text(encoding="utf-8")

    # 4. Directory DOCX + JSON + HTML
    if DOCX_AVAILABLE:
        combo_dir = tmp_path / "combo_dir"
        res_combo = _run_module(
            "chat_analyzer.cli.privacy_cli",
            [str(chat_path), "--anonymize", "--docx", "--json", "--html", "-o", str(combo_dir)],
        )
        assert res_combo.returncode == 0, res_combo.stderr
        assert (combo_dir / "chat_001.json").exists()
        assert (combo_dir / "chat_001.docx").exists()
        assert (combo_dir / "chat_001.html").exists()
        assert (combo_dir / "chat_001.docx").read_bytes().startswith(b"PK")


def test_privacy_cli_html_rejects_invalid_combinations(tmp_path):
    """Privacy CLI rejects --html with --restore, --include-map, missing -o, or invalid single-file extension."""
    chat_path = _write_distinct_chat(tmp_path / "input_chat.txt")

    bad_cases = [
        (["--anonymize", "--html", "--restore", "-o", str(tmp_path / "r1")], None),
        (["--anonymize", "--html", "--include-map", "-o", str(tmp_path / "r2")], None),
        (["--anonymize", "--html"], None),
        (["--anonymize", "--html", "-o", str(tmp_path / "bad.txt")], tmp_path / "bad.txt"),
    ]
    for extra, forbidden_path in bad_cases:
        res = _run_module("chat_analyzer.cli.privacy_cli", [str(chat_path), *extra])
        assert res.returncode != 0
        if forbidden_path is not None:
            assert not forbidden_path.exists()


def test_privacy_cli_html_bundle_rollback_preserves_existing(tmp_path):
    """Atomic bundle rollback restores existing JSON and HTML files if publishing fails mid-transaction."""
    from chat_analyzer.cli import privacy_cli

    chat_path = _write_distinct_chat(tmp_path / "rollback_chat.txt")
    out_json = tmp_path / "existing.json"
    out_html = tmp_path / "existing.html"
    out_json.write_text('{"sentinel": "json"}', encoding="utf-8")
    out_html.write_text("<html>sentinel-html</html>", encoding="utf-8")

    real_replace = privacy_cli._replace_path
    calls = {"count": 0}

    def flaky_replace(src: Path, dst: Path) -> None:
        calls["count"] += 1
        # Fail on the second publish replacement (after backups + 1st publish)
        if calls["count"] == 4:
            raise OSError("simulated publish failure")
        real_replace(src, dst)

    with mock.patch.object(privacy_cli, "_replace_path", side_effect=flaky_replace):
        with mock.patch.object(
            sys,
            "argv",
            ["privacy_cli", str(chat_path), "--anonymize", "--json", "--html", "-o", str(out_json)],
        ):
            with pytest.raises(SystemExit) as exc:
                privacy_cli.main()
            assert exc.value.code == 1

    assert out_json.read_text(encoding="utf-8") == '{"sentinel": "json"}'
    assert out_html.read_text(encoding="utf-8") == "<html>sentinel-html</html>"
    leftovers = [p.name for p in tmp_path.iterdir() if "_tmp_" in p.name or "_bak_" in p.name]
    assert leftovers == []


def test_html_report_is_standalone_and_has_citations():
    from chat_analyzer.analysis import ChatAnalyzer
    from chat_analyzer.models import AnalysisKey
    from chat_analyzer.parsers import ChatParser
    from chat_analyzer.reporting import HtmlReportGenerator
    from chat_analyzer.research import enrich_results_with_research

    sample = Path("chat_analyzer/sample_chat.txt")
    parser = ChatParser()
    messages = parser.parse_file(sample)
    analyzer = ChatAnalyzer(messages, parser.participants, all_messages=parser.all_messages)
    results = analyzer.run_selected(
        [
            AnalysisKey.CONFLICT_REPAIR_RATIO,
            AnalysisKey.LINGUISTIC_STYLE_MATCHING,
            AnalysisKey.RESPONSIVENESS_CLOSENESS,
            AnalysisKey.EMOTION_TIMELINE,
        ]
    )
    enrich_results_with_research(results)

    html = HtmlReportGenerator(results, parser).generate()
    assert "<!DOCTYPE html>" in html
    assert '<script src="http' not in html
    assert '<link href="http' not in html
    assert "Daftar Pustaka Ilmiah" in html
    assert "10.1111/j.1545-5300.1999.00143.x" in html
    assert "Linguistic Style Matching" in html
