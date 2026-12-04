"""Tests for zero-dependency public GitHub Pages web assets."""

from pathlib import Path
import shutil
import subprocess


PUBLIC_DIR = Path("public_web")


def test_public_web_assets_exist_and_zero_cdn():
    index_html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    analyzer_js = (PUBLIC_DIR / "analyzer.js").read_text(encoding="utf-8")
    exporters_js = (PUBLIC_DIR / "exporters.js").read_text(encoding="utf-8")

    assert "<!DOCTYPE html>" in index_html
    assert "./analyzer.js" in index_html
    assert "./exporters.js" in index_html
    assert '<script src="http' not in index_html
    assert '<link href="http' not in index_html

    assert "conflict_repair_ratio" in analyzer_js
    assert "linguistic_style_matching" in analyzer_js
    assert "responsiveness_closeness" in analyzer_js
    assert "inspectParticipants" in analyzer_js
    assert "dropBackdatedBlocks" in analyzer_js
    assert "escHtml" in index_html
    assert "catmullRomToBezierPath" in exporters_js
    assert "buildBalanceMeter" in exporters_js
    assert "bindChartTooltips" in exporters_js
    assert "buildSocialSummary" in analyzer_js
    assert "EXTERNAL_STRESSOR_RE" in analyzer_js
    assert "generateShareCardPngBlob" in exporters_js
    assert "shareCardPreview" in index_html
    assert "Sedang membaca chat" in index_html
    assert "generateStandaloneHtml" in exporters_js
    assert "generateDocxBlob" in exporters_js


def test_public_web_external_stressor_curhat_excluded_from_conflict():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '01/04/25 09.00 - A: Aku capek banget sama kerjaan dan bos di kantor hari ini',
      '01/04/25 09.02 - B: Semangat ya, istirahat dulu',
      '01/04/25 09.05 - A: Makasih sayang, senang banget didengerin'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const res = analyzeSelected(parsed, ['conflict_repair_ratio'])[0];
    if (res.findings.negative_messages !== 0 || res.findings.external_stress_messages !== 1) {
      throw new Error('Unexpected counts: ' + JSON.stringify(res.findings));
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_new_social_research_variables():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 19.00 - A: Kenapa sih kamu diem?',
      '05/04/25 19.01 - A: Aku kecewa nih',
      '05/04/25 19.02 - B: ok',
      '05/04/25 21.00 - A: Aku lulus sidang alhamdulillah!',
      '05/04/25 21.01 - B: Selamat ya keren banget ikut senang!',
      '05/04/25 21.02 - A: wkwkwk makasih ya',
      '05/04/25 21.03 - B: hahaha sama-sama sayang'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const res = analyzeSelected(parsed, ['demand_withdraw_dry_text', 'responsiveness_closeness', 'shared_humor_affection']);
    const byKey = Object.fromEntries(res.map(r => [r.key, r.findings]));
    if (byKey.demand_withdraw_dry_text.demand_withdraw_episodes !== 1) throw new Error('DW mismatch');
    if (byKey.responsiveness_closeness.capitalization_celebrated !== 1) throw new Error('Cap mismatch');
    if (byKey.shared_humor_affection.reciprocal_laughter_count !== 1) throw new Error('Humor mismatch');
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_date_range_filtering():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { inspectParticipants, parseWhatsAppText } = window.ChatAnalyzerWeb;
    const chat = [
      '01/03/25 09.00 - Budi: Awal Maret',
      '15/03/25 10.00 - Ani: Pertengahan Maret',
      '16/03/25 10.05 - Budi: Masih Maret',
      '01/04/25 11.00 - Ani: Awal April'
    ].join('\\n');
    const info = inspectParticipants(chat);
    if (info.minDate !== '2025-03-01' || info.maxDate !== '2025-04-01') {
      throw new Error('Unexpected min/maxDate: ' + JSON.stringify(info));
    }
    const parsed = parseWhatsAppText(chat, false, { startDate: '2025-03-10', endDate: '2025-03-20' });
    if (parsed.messages.length !== 2 || parsed.filterStats.filteredByDateCount !== 2) {
      throw new Error('Unexpected date filter result: ' + JSON.stringify({ len: parsed.messages.length, stats: parsed.filterStats }));
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_js_syntax_if_node_available():
    node = shutil.which("node")
    if not node:
        return
    for js_file in ("analyzer.js", "exporters.js"):
        res = subprocess.run([node, "--check", str(PUBLIC_DIR / js_file)], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
