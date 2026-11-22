"""CLI integration tests for module execution and all three legacy entry points."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PKG_DIR = REPO_ROOT / "chat_analyzer"
SAMPLE_CHAT_PATH = Path(__file__).resolve().parent / "fixtures" / "sample_chat.txt"


class TestCLIEntryPoints(unittest.TestCase):
    """Verify `python -m chat_analyzer` and all three legacy CLI shims."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_d_cli_no_stage_filtering(self):
        """Test D: --no-stage CLI flag excludes relationship stage using stable key."""
        out_json = self.tmp_dir / "out.json"
        subprocess.run(
            [
                sys.executable,
                str(PKG_DIR / "chat_analyzer_enhanced.py"),
                str(SAMPLE_CHAT_PATH),
                "--json",
                "--no-stage",
                "-o",
                str(out_json),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(out_json.read_text(encoding="utf-8"))
        keys = [a.get("key") for a in data["analyses"]]
        self.assertNotIn("relationship_stage", keys)
        self.assertEqual(len(keys), 8)

    def test_module_execution_from_repo_root(self):
        """Verify `python -m chat_analyzer` executes from repository root."""
        out_md = self.tmp_dir / "mod.md"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "chat_analyzer",
                str(SAMPLE_CHAT_PATH),
                "--md",
                "-o",
                str(out_md),
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertTrue(out_md.exists())
        self.assertIn("Laporan Analisis Pola Komunikasi Chat", out_md.read_text(encoding="utf-8"))

    def test_all_three_legacy_scripts_from_repo_root_and_external_cwd(self):
        """Verify all 3 legacy entry points work from both repo root and external CWD."""
        ext_cwd = Path(tempfile.gettempdir())
        for cwd in (REPO_ROOT, ext_cwd):
            # 1. chat_analyzer_enhanced.py
            enh_json = self.tmp_dir / f"enh_{cwd.name}.json"
            subprocess.run(
                [
                    sys.executable,
                    str(PKG_DIR / "chat_analyzer_enhanced.py"),
                    str(SAMPLE_CHAT_PATH),
                    "--json",
                    "-o",
                    str(enh_json),
                ],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(enh_json.read_text(encoding="utf-8"))
            self.assertEqual(len(data["analyses"]), 9)
            self.assertTrue(all(a["research_evidence"] is not None for a in data["analyses"]))

            # 2. chat_analyzer_privacy.py
            priv_md = self.tmp_dir / f"priv_{cwd.name}.md"
            subprocess.run(
                [
                    sys.executable,
                    str(PKG_DIR / "chat_analyzer_privacy.py"),
                    str(SAMPLE_CHAT_PATH),
                    "--anonymize",
                    "-o",
                    str(priv_md),
                ],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(priv_md.exists())
            self.assertIn("**A**", priv_md.read_text(encoding="utf-8"))

            # 3. chat_analyzer.py
            v1_md = self.tmp_dir / f"v1_{cwd.name}.md"
            subprocess.run(
                [
                    sys.executable,
                    str(PKG_DIR / "chat_analyzer.py"),
                    str(SAMPLE_CHAT_PATH),
                    "-o",
                    str(v1_md),
                ],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(v1_md.exists())
            self.assertIn("Laporan Analisis Pola Komunikasi Chat", v1_md.read_text(encoding="utf-8"))
