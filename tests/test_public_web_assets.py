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
    assert "generateShareCardPngBlob" in exporters_js
    assert "generateStandaloneHtml" in exporters_js
    assert "generateDocxBlob" in exporters_js


def test_public_web_js_syntax_if_node_available():
    node = shutil.which("node")
    if not node:
        return
    for js_file in ("analyzer.js", "exporters.js"):
        res = subprocess.run([node, "--check", str(PUBLIC_DIR / js_file)], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
