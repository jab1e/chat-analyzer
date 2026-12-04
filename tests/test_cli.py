"""CLI integration tests for module execution and all three legacy entry points."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from chat_analyzer.models import AnalysisKey
from chat_analyzer.reporting import DOCX_AVAILABLE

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
            priv_text = priv_md.read_text(encoding="utf-8")
            self.assertIn("**File Sumber:** `[ANONYMIZED_SOURCE]`", priv_text)
            self.assertIn("| Metrik | A | B |", priv_text)
            self.assertNotIn("Pemetaan Anonimisasi", priv_text)
            self.assertNotIn("**Aku**", priv_text)
            self.assertNotIn("**Dia**", priv_text)
            self.assertNotIn("| Aku |", priv_text)
            self.assertNotIn("| Dia |", priv_text)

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


class TestT009PrivacyCLI(unittest.TestCase):
    """Subprocess CLI regression tests for T-009 privacy and JSON/output contracts."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _run_privacy_cli(self, cli_args, stdin_input=None):
        env = {"PYTHONIOENCODING": "utf-8", **subprocess.os.environ}
        return subprocess.run(
            [sys.executable, "-m", "chat_analyzer.cli.privacy_cli", *cli_args],
            cwd=str(REPO_ROOT),
            input=stdin_input,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )

    def _assert_no_temp_anon_files(self):
        self.assertEqual(list(self.tmp_dir.glob("chat_anonymized_*")), [])
        self.assertEqual(list(self.tmp_dir.glob("*_anon_*")), [])

    def _write_rich_chat(self, path: Path, name_a: str = "RahasiaBudi", name_b: str = "RahasiaAni") -> None:
        lines = [
            f"\u200e[15/01/24, 10:00:00\u202fAM] {name_a}: Kamu sayang {name_a} kan? " + ("x" * 70) + f" {name_a} end",
            f"\u200e[15/01/24, 10:02:00\u202fAM] {name_a}: Cerita soal {name_a} di awal kalimat lalu panjang sekali {name_b}",
            f"\u200e[15/01/24, 10:04:00\u202fAM] {name_a}: Panggil lagi {name_b} sebelum batas 50 char tercapai",
            f"\u200e[15/01/24, 10:06:00\u202fAM] {name_b}: Iya aku senang makasih {name_a}",
            f"\u200e[15/02/24, 10:00:00\u202fAM] {name_a}: Sedih dan kecewa banget {name_b}",
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_fail_closed_for_empty_system_only_unsupported_and_casefold_collision(self):
        cases = [
            ("empty_SecretBudi.txt", ""),
            ("whitespace_SecretBudi.txt", "   \n\n"),
            (
                "system_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] Messages and calls are end-to-end encrypted.\n"
                "[15/01/24, 10:01:00 AM] Missed voice call\n",
            ),
            ("unsupported_SecretBudi.txt", "Raw SecretBudi content without any header\n"),
            (
                "collision_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] SecretBudi: Halo\n"
                "[15/01/24, 10:01:00 AM] secretbudi: Hai\n",
            ),
            (
                "mixed_unsupported_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] SecretBudi: Halo\n"
                "[2024-01-15 10:01] SecretBudiAlt: Header format tidak didukung\n",
            ),
            (
                "mixed_invalid_date_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] SecretBudi: Halo\n"
                "[32/01/24, 10:01:00 AM] SecretBudiAlt: Tanggal invalid\n",
            ),
            (
                "mixed_nospace_collision_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] SecretBudi: Halo\n"
                "[15/01/24, 10:01:00 AM] secretbudi:tanpa_spasi\n",
            ),
            (
                "mixed_nospace_invalid_date_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] SecretBudi: Halo\n"
                "[32/01/24, 10:01:00 AM] SecretBudiAlt:tanpa_spasi\n",
            ),
            (
                "mixed_nospace_unsupported_SecretBudi.txt",
                "[15/01/24, 10:00:00 AM] SecretBudi: Halo\n"
                "[2024-01-15 10:01] SecretBudiAlt:tanpa_spasi\n",
            ),
        ]
        for idx, (fname, body) in enumerate(cases, start=1):
            src = self.tmp_dir / fname
            raw_bytes = body.encode("utf-8")
            src.write_bytes(raw_bytes)
            out_json = self.tmp_dir / f"should_not_exist_{idx}.json"
            proc = self._run_privacy_cli([str(src), "--anonymize", "--json", "-o", str(out_json)])
            self.assertNotEqual(proc.returncode, 0, msg=f"Expected failure for {fname}")
            self.assertFalse(out_json.exists(), msg=f"Output file leaked on failure for {fname}")
            self.assertEqual(proc.stdout.strip(), "")
            self.assertNotIn("File berhasil dianonimkan", proc.stderr)
            self.assertNotIn("File sudah dinormalisasi", proc.stderr)
            self.assertNotIn("SecretBudi", proc.stderr)
            self.assertNotIn("secretbudi", proc.stderr)
            self.assertNotIn(str(self.tmp_dir), proc.stderr)
            self.assertEqual(src.read_bytes(), raw_bytes)
            self._assert_no_temp_anon_files()

    def test_json_stdout_schema_redaction_and_emotion_invariant(self):
        chat_path = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        self._write_rich_chat(chat_path)

        proc = self._run_privacy_cli([str(chat_path), "--anonymize", "--json"])
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        # Stdout must parse directly as clean JSON (diagnostics go to stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["file"], "[ANONYMIZED_SOURCE]")
        self.assertTrue(data["anonymized"])
        self.assertEqual(data["format"], "whatsapp")
        self.assertEqual(data["participants"], ["A", "B"])
        self.assertEqual(data["message_count"], 5)
        self.assertIsInstance(data["date_range"], dict)
        self.assertIsNotNone(data["date_range"]["start"])
        self.assertIsNotNone(data["date_range"]["end"])

        analyses = data["analyses"]
        self.assertEqual(len(analyses), 9)
        for item in analyses:
            for req_key in (
                "key",
                "findings",
                "insight",
                "recommendation",
                "research_evidence",
                "evidence_refs",
                "evidence_summary",
            ):
                self.assertIn(req_key, item)

        by_key = {item["key"]: item for item in analyses}
        # Validation examples & double-text previews must have body names replaced by A/B before truncation
        val_examples = by_key[AnalysisKey.VALIDATION_SEEKING]["findings"]["A"]["examples"]
        self.assertTrue(any("A" in ex for ex in val_examples))
        dt_prevs = by_key[AnalysisKey.DOUBLE_TEXT]["findings"]["A"]["sequences"][0]["preview"]
        self.assertTrue(any("A" in p or "B" in p for p in dt_prevs))

        # EMOTION_TIMELINE unconditional no-snippet invariant
        emo = by_key[AnalysisKey.EMOTION_TIMELINE]
        self.assertEqual(
            emo["evidence_summary"]["snippet_policy"],
            "unconditional_no_snippet_t007_invariant",
        )
        self.assertTrue(all(ref["snippet"] is None for ref in emo["evidence_refs"]))

        # Message IDs must not expose original filename or temp anon suffix
        for item in analyses:
            for ref in item["evidence_refs"]:
                self.assertTrue(ref["message_id"].startswith("anonymized:L"))

        # Zero original name fragments or paths in stdout JSON or stderr
        combined_text = proc.stdout + "\n" + proc.stderr
        for forbidden in ("RahasiaBudi", "RahasiaAni", "Rahasia", str(self.tmp_dir), "_anon_", "chat_anonymized_"):
            self.assertNotIn(forbidden, combined_text)
        self._assert_no_temp_anon_files()

    def test_single_file_json_and_filtering_flags(self):
        chat_path = self.tmp_dir / "RahasiaBudi_export.txt"
        self._write_rich_chat(chat_path)
        out_json = self.tmp_dir / "result.json"

        proc = self._run_privacy_cli(
            [str(chat_path), "--anonymize", "--json", "--no-timeline", "--no-stage", "-o", str(out_json)]
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertTrue(out_json.exists())
        self.assertFalse((self.tmp_dir / "result.md").exists())
        self.assertFalse((self.tmp_dir / "chat_001.md").exists())

        data = json.loads(out_json.read_text(encoding="utf-8"))
        keys = [item["key"] for item in data["analyses"]]
        self.assertEqual(len(keys), 7)
        self.assertNotIn(AnalysisKey.EMOTION_TIMELINE, keys)
        self.assertNotIn(AnalysisKey.RELATIONSHIP_STAGE, keys)
        raw_out = out_json.read_text(encoding="utf-8")
        self.assertNotIn("RahasiaBudi", raw_out)
        self.assertNotIn("RahasiaAni", raw_out)
        self.assertNotIn("Rahasia", raw_out)

    def test_directory_multi_file_anonymized_neutral_names_and_docx_combo(self):
        f1 = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        f2 = self.tmp_dir / "WhatsApp Chat with RahasiaSiti.txt"
        self._write_rich_chat(f1, "RahasiaBudi", "RahasiaAni")
        self._write_rich_chat(f2, "RahasiaSiti", "RahasiaJoko")

        out_dir = self.tmp_dir / "out_multi"
        proc = self._run_privacy_cli([str(f1), str(f2), "--anonymize", "--json", "-o", str(out_dir)])
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)

        created = sorted(p.name for p in out_dir.iterdir())
        self.assertEqual(created, ["chat_001.json", "chat_002.json"])
        self.assertEqual(list(out_dir.glob("*.md")), [])

        for fname in created:
            txt = (out_dir / fname).read_text(encoding="utf-8")
            data = json.loads(txt)
            self.assertEqual(data["file"], "[ANONYMIZED_SOURCE]")
            for secret in ("RahasiaBudi", "RahasiaAni", "RahasiaSiti", "RahasiaJoko", "Rahasia"):
                self.assertNotIn(secret, txt)

        if DOCX_AVAILABLE:
            out_combo = self.tmp_dir / "out_combo"
            proc_combo = self._run_privacy_cli(
                [str(f1), "--anonymize", "--json", "--docx", "-o", str(out_combo)]
            )
            self.assertEqual(proc_combo.returncode, 0, msg=proc_combo.stderr)
            self.assertEqual(
                sorted(p.name for p in out_combo.iterdir()),
                ["chat_001.docx", "chat_001.json"],
            )

    def test_invalid_output_destinations_and_flag_combinations_rejected(self):
        chat_path = self.tmp_dir / "valid_chat.txt"
        self._write_rich_chat(chat_path)

        invalid_invocations = [
            [str(chat_path), "--anonymize", "--json", "-o", str(self.tmp_dir / "wrong.md")],
            [str(chat_path), "--anonymize", "--json", "--docx", "-o", str(self.tmp_dir / "both.json")],
            [str(chat_path), "--anonymize", "--docx"],
            [str(chat_path), "--include-map"],
            [str(chat_path), "--anonymize", "--include-map", "--json", "-o", str(self.tmp_dir / "m.json")],
            [str(chat_path), "--anonymize", "--include-map", "--restore", "-o", str(self.tmp_dir / "m.md")],
            [str(chat_path), "--anonymize", "--restore", "--json", "-o", str(self.tmp_dir / "r.json")],
            [str(chat_path), str(chat_path), "--anonymize", "--json", "-o", str(self.tmp_dir / "single.json")],
        ]
        for args in invalid_invocations:
            proc = self._run_privacy_cli(args)
            self.assertNotEqual(proc.returncode, 0, msg=f"Expected non-zero for {args}")
            self._assert_no_temp_anon_files()

    def test_include_map_opt_in_and_restore_and_non_anonymized_basename(self):
        chat_path = self.tmp_dir / "TopSecretChat.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        # Default --anonymize hides mapping appendix
        md_default = self.tmp_dir / "default.md"
        proc_def = self._run_privacy_cli([str(chat_path), "--anonymize", "-o", str(md_default)])
        self.assertEqual(proc_def.returncode, 0, msg=proc_def.stderr)
        default_text = md_default.read_text(encoding="utf-8")
        self.assertIn("**File Sumber:** `[ANONYMIZED_SOURCE]`", default_text)
        self.assertNotIn("Pemetaan Anonimisasi", default_text)
        self.assertNotIn("RahasiaBudi", default_text)
        self.assertNotIn("RahasiaAni", default_text)
        self.assertNotIn("Rahasia", default_text)

        # Explicit --include-map emits mapping appendix in Markdown only (never stdout/stderr)
        md_map = self.tmp_dir / "with_map.md"
        proc_map = self._run_privacy_cli(
            [str(chat_path), "--anonymize", "--include-map", "-o", str(md_map)]
        )
        self.assertEqual(proc_map.returncode, 0, msg=proc_map.stderr)
        map_text = md_map.read_text(encoding="utf-8")
        self.assertIn("## 🗝️ Pemetaan Anonimisasi", map_text)
        self.assertIn("- **A** → **RahasiaBudi**", map_text)
        self.assertIn("- **B** → **RahasiaAni**", map_text)
        self.assertNotIn("RahasiaBudi", proc_map.stdout + proc_map.stderr)
        self.assertNotIn("RahasiaAni", proc_map.stdout + proc_map.stderr)

        # --restore works cleanly without mapping appendix and reports honestly when template lacks **A**/**B** tokens
        md_restore = self.tmp_dir / "restored.md"
        proc_rest = self._run_privacy_cli(
            [str(chat_path), "--anonymize", "--restore", "-o", str(md_restore)]
        )
        self.assertEqual(proc_rest.returncode, 0, msg=proc_rest.stderr)
        self.assertNotIn("Pemetaan Anonimisasi", md_restore.read_text(encoding="utf-8"))
        self.assertNotIn("Nama dikembalikan di laporan", proc_rest.stderr)
        self.assertIn("tanpa perubahan", proc_rest.stderr)

        # Non-anonymized run exposes basename only (never absolute path) in JSON
        out_non_anon = self.tmp_dir / "non_anon.json"
        proc_plain = self._run_privacy_cli(
            [str(chat_path), "--json", "-o", str(out_non_anon)],
            stdin_input="y\n",
        )
        self.assertEqual(proc_plain.returncode, 0, msg=proc_plain.stderr)
        plain_data = json.loads(out_non_anon.read_text(encoding="utf-8"))
        self.assertEqual(plain_data["file"], "TopSecretChat.txt")
        self.assertFalse(plain_data["anonymized"])
        self.assertNotIn(str(self.tmp_dir), out_non_anon.read_text(encoding="utf-8"))

    def test_non_anonymized_json_stdout_clean_prompt_on_stderr(self):
        chat_path = self.tmp_dir / "plain_stdout.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        proc = self._run_privacy_cli([str(chat_path), "--json"], stdin_input="y\n")
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["file"], "plain_stdout.txt")
        self.assertFalse(data["anonymized"])
        self.assertIn("Lanjutkan? (y/N):", proc.stderr)
        self.assertNotIn("Lanjutkan?", proc.stdout)
        self.assertNotIn("Memproses:", proc.stdout)
        self.assertNotIn("Selesai.", proc.stdout)

    def test_all_inputs_declined_and_partial_acceptance(self):
        f1 = self.tmp_dir / "chat_one.txt"
        f2 = self.tmp_dir / "chat_two.txt"
        self._write_rich_chat(f1, "RahasiaBudi", "RahasiaAni")
        self._write_rich_chat(f2, "RahasiaSiti", "RahasiaJoko")

        # 1 input declined -> non-zero exit, empty JSON stdout, no file created
        proc_one = self._run_privacy_cli([str(f1), "--json"], stdin_input="n\n")
        self.assertNotEqual(proc_one.returncode, 0)
        self.assertEqual(proc_one.stdout.strip(), "")
        self.assertIn("Tidak ada file input yang diproses", proc_one.stderr)

        out_declined = self.tmp_dir / "declined.json"
        proc_one_file = self._run_privacy_cli(
            [str(f1), "--json", "-o", str(out_declined)],
            stdin_input="n\n",
        )
        self.assertNotEqual(proc_one_file.returncode, 0)
        self.assertFalse(out_declined.exists())
        self.assertEqual(proc_one_file.stdout.strip(), "")

        # Multiple inputs all declined -> non-zero exit, empty JSON stdout, dir stays absent
        out_dir = self.tmp_dir / "declined_dir"
        proc_all_declined = self._run_privacy_cli(
            [str(f1), str(f2), "--json", "-o", str(out_dir)],
            stdin_input="n\nn\n",
        )
        self.assertNotEqual(proc_all_declined.returncode, 0)
        self.assertEqual(proc_all_declined.stdout.strip(), "")
        self.assertFalse(out_dir.exists())

        # Multiple inputs with first declined and second accepted -> exit 0, valid JSON
        proc_partial = self._run_privacy_cli([str(f1), str(f2), "--json"], stdin_input="n\ny\n")
        self.assertEqual(proc_partial.returncode, 0, msg=proc_partial.stderr)
        partial_data = json.loads(proc_partial.stdout)
        self.assertEqual(partial_data["file"], "chat_two.txt")
        self.assertFalse(partial_data["anonymized"])

    def test_docx_unavailable_preflight_no_partial_output(self):
        chat_path = self.tmp_dir / "docx_preflight.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        out_dir = self.tmp_dir / "docx_unavail_dir"
        script_dir = (
            "import sys; "
            "import chat_analyzer.cli.privacy_cli as c; "
            "c.DOCX_AVAILABLE = False; "
            "sys.argv = ['privacy_cli', sys.argv[1], '--anonymize', '--json', '--docx', '-o', sys.argv[2]]; "
            "c.main()"
        )
        proc_dir = subprocess.run(
            [sys.executable, "-c", script_dir, str(chat_path), str(out_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertNotEqual(proc_dir.returncode, 0)
        self.assertFalse(out_dir.exists(), msg="Output directory must not be created when DOCX preflight fails")
        self.assertNotIn("Data JSON", proc_dir.stderr)
        self.assertNotIn("Laporan DOCX", proc_dir.stderr)
        self._assert_no_temp_anon_files()

        out_single = self.tmp_dir / "single_unavail.docx"
        script_single = (
            "import sys; "
            "import chat_analyzer.cli.privacy_cli as c; "
            "c.DOCX_AVAILABLE = False; "
            "sys.argv = ['privacy_cli', sys.argv[1], '--anonymize', '--docx', '-o', sys.argv[2]]; "
            "c.main()"
        )
        proc_single = subprocess.run(
            [sys.executable, "-c", script_single, str(chat_path), str(out_single)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertNotEqual(proc_single.returncode, 0)
        self.assertFalse(out_single.exists())
        self._assert_no_temp_anon_files()

        # Legacy DOCX-only directory mode still preserves Markdown fallback when markdown_to_docx raises ImportError
        legacy_dir = self.tmp_dir / "legacy_docx_fallback"
        script_legacy = (
            "import sys; "
            "import chat_analyzer.cli.privacy_cli as c; "
            "c.markdown_to_docx = lambda *a, **kw: (_ for _ in ()).throw(ImportError('no python-docx')); "
            "sys.argv = ['privacy_cli', sys.argv[1], '--anonymize', '--docx', '-o', sys.argv[2]]; "
            "c.main()"
        )
        proc_legacy = subprocess.run(
            [sys.executable, "-c", script_legacy, str(chat_path), str(legacy_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc_legacy.returncode, 0, msg=proc_legacy.stderr)
        self.assertEqual([p.name for p in legacy_dir.iterdir()], ["chat_001.md"])

    def test_no_cleanup_retains_neutral_temp_filename_only(self):
        chat_path = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")
        original_bytes = chat_path.read_bytes()
        out_json = self.tmp_dir / "kept.json"

        proc = self._run_privacy_cli(
            [str(chat_path), "--anonymize", "--no-cleanup", "--json", "-o", str(out_json)]
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        kept_files = list(self.tmp_dir.glob("chat_anonymized_*.txt"))
        self.assertEqual(len(kept_files), 1)
        self.assertNotIn("RahasiaBudi", kept_files[0].name)
        self.assertNotIn("WhatsApp", kept_files[0].name)
        self.assertEqual(list(self.tmp_dir.glob("*_anon_*")), [])
        self.assertEqual(chat_path.read_bytes(), original_bytes)

        combined = proc.stdout + "\n" + proc.stderr + "\n" + out_json.read_text(encoding="utf-8")
        self.assertNotIn(kept_files[0].name, combined)
        self.assertNotIn("chat_anonymized_", combined)

    def test_docx_runtime_import_error_atomic_no_partial_output_preserves_existing(self):
        chat_path = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        runtime_fail_script = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "c.DOCX_AVAILABLE = True",
                "def _partial_fail(md, out_path):",
                "    Path(out_path).write_bytes(b'partial-docx-junk')",
                "    raise ImportError('simulated runtime import error')",
                "c.markdown_to_docx = _partial_fail",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )

        # 1. New destination dir with --json --docx -o NEW_DIR: non-zero exit, dir removed, no artifacts, no leaked names/paths
        new_dir = self.tmp_dir / "new_runtime_fail_dir"
        proc_new = subprocess.run(
            [sys.executable, "-c", runtime_fail_script, str(chat_path), "--anonymize", "--json", "--docx", "-o", str(new_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertNotEqual(proc_new.returncode, 0)
        self.assertIn("python-docx tidak tersedia", proc_new.stderr)
        self.assertFalse(new_dir.exists())
        self.assertEqual(proc_new.stdout.strip(), "")
        self.assertNotIn("Data JSON", proc_new.stderr)
        self.assertNotIn("Laporan DOCX", proc_new.stderr)
        self.assertNotIn("RahasiaBudi", proc_new.stderr)
        self.assertNotIn("WhatsApp Chat", proc_new.stderr)
        self.assertNotIn("docx_tmp_", proc_new.stderr)
        self.assertNotIn(str(self.tmp_dir), proc_new.stderr)
        self._assert_no_temp_anon_files()

        # 2. Pre-existing destination dir with pre-existing chat_001.json and chat_001.docx:
        #    dir & pre-existing files stay completely intact, partial temp docx & json temps are removed.
        existing_dir = self.tmp_dir / "existing_runtime_fail_dir"
        existing_dir.mkdir(parents=True, exist_ok=True)
        pre_json = existing_dir / "chat_001.json"
        pre_docx = existing_dir / "chat_001.docx"
        pre_json_bytes = b'{"existing": true}'
        pre_docx_bytes = b"pre-existing-docx-bytes"
        pre_json.write_bytes(pre_json_bytes)
        pre_docx.write_bytes(pre_docx_bytes)

        proc_existing = subprocess.run(
            [sys.executable, "-c", runtime_fail_script, str(chat_path), "--anonymize", "--json", "--docx", "-o", str(existing_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertNotEqual(proc_existing.returncode, 0)
        self.assertIn("python-docx tidak tersedia", proc_existing.stderr)
        self.assertTrue(existing_dir.exists())
        self.assertEqual(sorted(p.name for p in existing_dir.iterdir()), ["chat_001.docx", "chat_001.json"])
        self.assertEqual(pre_json.read_bytes(), pre_json_bytes)
        self.assertEqual(pre_docx.read_bytes(), pre_docx_bytes)
        self.assertNotIn("Data JSON", proc_existing.stderr)
        self.assertNotIn("Laporan DOCX", proc_existing.stderr)
        self._assert_no_temp_anon_files()

        # 3. Single-file DOCX mode with pre-existing target file: never unlinks/overwrites pre-existing target
        existing_single = self.tmp_dir / "preexisting_single.docx"
        existing_single_bytes = b"keep-existing-single-docx"
        existing_single.write_bytes(existing_single_bytes)
        proc_single = subprocess.run(
            [sys.executable, "-c", runtime_fail_script, str(chat_path), "--anonymize", "--docx", "-o", str(existing_single)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertNotEqual(proc_single.returncode, 0)
        self.assertIn("python-docx tidak tersedia", proc_single.stderr)
        self.assertEqual(existing_single.read_bytes(), existing_single_bytes)
        self.assertEqual(list(self.tmp_dir.glob("docx_tmp_*")), [])
        self.assertNotIn("Laporan DOCX", proc_single.stderr)
        self._assert_no_temp_anon_files()

        # 4. Legacy DOCX-only directory fallback still creates Markdown and exits 0
        legacy_dir = self.tmp_dir / "legacy_runtime_fallback"
        proc_legacy = subprocess.run(
            [sys.executable, "-c", runtime_fail_script, str(chat_path), "--anonymize", "--docx", "-o", str(legacy_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc_legacy.returncode, 0, msg=proc_legacy.stderr)
        self.assertEqual([p.name for p in legacy_dir.iterdir()], ["chat_001.md"])
        self.assertEqual(list(legacy_dir.glob("docx_tmp_*")), [])
        self._assert_no_temp_anon_files()

    def test_json_docx_transaction_rollback_and_failure_injection(self):
        chat_path = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        def _run_injected(code: str, out_dir: Path):
            return subprocess.run(
                [sys.executable, "-c", code, str(chat_path), "--anonymize", "--json", "--docx", "-o", str(out_dir)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

        # 1. JSON temporary-file write failure: no partial outputs, new dir removed, zero temps, clean stderr
        json_fail_dir = self.tmp_dir / "tx_json_write_fail"
        json_fail_code = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "orig_wt = Path.write_text",
                "def _fail_json_tmp(self, *a, **kw):",
                "    if self.name.startswith('json_tmp_'):",
                "        raise OSError('disk full')",
                "    return orig_wt(self, *a, **kw)",
                "Path.write_text = _fail_json_tmp",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p1 = _run_injected(json_fail_code, json_fail_dir)
        self.assertNotEqual(p1.returncode, 0)
        self.assertIn("Gagal menulis file JSON sementara", p1.stderr)
        self.assertFalse(json_fail_dir.exists())
        self.assertNotIn("Data JSON", p1.stderr)
        self.assertNotIn("Laporan DOCX", p1.stderr)
        self.assertNotIn("RahasiaBudi", p1.stderr)
        self.assertNotIn(str(self.tmp_dir), p1.stderr)
        self._assert_no_temp_anon_files()

        # 2. DOCX conversion raises generic RuntimeError after writing partial bytes: no partial outputs
        docx_generic_dir = self.tmp_dir / "tx_docx_generic_fail"
        docx_generic_code = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "def _partial_runtime(md, out_path):",
                "    Path(out_path).write_bytes(b'corrupt-docx')",
                "    raise RuntimeError('converter crash')",
                "c.markdown_to_docx = _partial_runtime",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p2 = _run_injected(docx_generic_code, docx_generic_dir)
        self.assertNotEqual(p2.returncode, 0)
        self.assertIn("Gagal mengonversi laporan ke DOCX", p2.stderr)
        self.assertFalse(docx_generic_dir.exists())
        self.assertNotIn("Data JSON", p2.stderr)
        self.assertNotIn("Laporan DOCX", p2.stderr)
        self.assertNotIn("RahasiaBudi", p2.stderr)
        self._assert_no_temp_anon_files()

        # 3. JSON publication succeeds, DOCX publication fails (no previous outputs):
        #    published JSON is rolled back/removed, temp DOCX removed, new dir removed, zero success text.
        pub_fail_new_dir = self.tmp_dir / "tx_pub_fail_new"
        pub_fail_code = "\n".join(
            [
                "import sys",
                "import chat_analyzer.cli.privacy_cli as c",
                "orig_rep = c._replace_path",
                "def _fail_docx_pub(src, dst):",
                "    if src.name.startswith('docx_tmp_'):",
                "        raise PermissionError('locked docx')",
                "    return orig_rep(src, dst)",
                "c._replace_path = _fail_docx_pub",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p3 = _run_injected(pub_fail_code, pub_fail_new_dir)
        self.assertNotEqual(p3.returncode, 0)
        self.assertEqual(p3.stdout.strip(), "")
        self.assertIn("Publikasi output gagal; perubahan dibatalkan", p3.stderr)
        self.assertFalse(pub_fail_new_dir.exists())
        self.assertNotIn("Data JSON", p3.stderr)
        self.assertNotIn("Laporan DOCX", p3.stderr)
        self.assertNotIn("json_tmp_", p3.stderr)
        self.assertNotIn("docx_tmp_", p3.stderr)
        self.assertNotIn("locked docx", p3.stderr)
        self._assert_no_temp_anon_files()

        # 4. JSON publication succeeds, DOCX publication fails (WITH pre-existing outputs):
        #    rollback restores BOTH pre-existing JSON and DOCX byte-for-byte, removes backups/temps.
        pub_fail_existing_dir = self.tmp_dir / "tx_pub_fail_existing"
        pub_fail_existing_dir.mkdir(parents=True, exist_ok=True)
        orig_json_bytes = b'{"version": "previous"}'
        orig_docx_bytes = b"previous-docx-content"
        (pub_fail_existing_dir / "chat_001.json").write_bytes(orig_json_bytes)
        (pub_fail_existing_dir / "chat_001.docx").write_bytes(orig_docx_bytes)
        p4 = _run_injected(pub_fail_code, pub_fail_existing_dir)
        self.assertNotEqual(p4.returncode, 0)
        self.assertIn("Publikasi output gagal; perubahan dibatalkan", p4.stderr)
        self.assertTrue(pub_fail_existing_dir.exists())
        self.assertEqual(sorted(p.name for p in pub_fail_existing_dir.iterdir()), ["chat_001.docx", "chat_001.json"])
        self.assertEqual((pub_fail_existing_dir / "chat_001.json").read_bytes(), orig_json_bytes)
        self.assertEqual((pub_fail_existing_dir / "chat_001.docx").read_bytes(), orig_docx_bytes)
        self.assertNotIn("Data JSON", p4.stderr)
        self.assertNotIn("Laporan DOCX", p4.stderr)
        self._assert_no_temp_anon_files()

        # 5. Failure while backing up second pre-existing file (docx backup fails after json backup succeeded):
        #    rollback restores pre-existing JSON, leaves pre-existing DOCX untouched, cleans temps.
        bak_fail_dir = self.tmp_dir / "tx_backup_fail"
        bak_fail_dir.mkdir(parents=True, exist_ok=True)
        (bak_fail_dir / "chat_001.json").write_bytes(orig_json_bytes)
        (bak_fail_dir / "chat_001.docx").write_bytes(orig_docx_bytes)
        bak_fail_code = "\n".join(
            [
                "import sys",
                "import chat_analyzer.cli.privacy_cli as c",
                "orig_rep = c._replace_path",
                "def _fail_docx_bak(src, dst):",
                "    if dst.name.startswith('docx_bak_'):",
                "        raise PermissionError('cannot backup docx')",
                "    return orig_rep(src, dst)",
                "c._replace_path = _fail_docx_bak",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p5 = _run_injected(bak_fail_code, bak_fail_dir)
        self.assertNotEqual(p5.returncode, 0)
        self.assertIn("Publikasi output gagal; perubahan dibatalkan", p5.stderr)
        self.assertEqual(sorted(p.name for p in bak_fail_dir.iterdir()), ["chat_001.docx", "chat_001.json"])
        self.assertEqual((bak_fail_dir / "chat_001.json").read_bytes(), orig_json_bytes)
        self.assertEqual((bak_fail_dir / "chat_001.docx").read_bytes(), orig_docx_bytes)
        self.assertNotIn("Data JSON", p5.stderr)
        self.assertNotIn("Laporan DOCX", p5.stderr)
        self._assert_no_temp_anon_files()

        # 6. Rollback restoration failure: backups must NEVER be deleted when restore fails.
        restore_fail_dir = self.tmp_dir / "tx_restore_fail"
        restore_fail_dir.mkdir(parents=True, exist_ok=True)
        (restore_fail_dir / "chat_001.json").write_bytes(orig_json_bytes)
        (restore_fail_dir / "chat_001.docx").write_bytes(orig_docx_bytes)
        restore_fail_code = "\n".join(
            [
                "import sys",
                "import chat_analyzer.cli.privacy_cli as c",
                "orig_rep = c._replace_path",
                "def _fail_pub_and_restore(src, dst):",
                "    if src.name.startswith('docx_tmp_'):",
                "        raise PermissionError('publish failed')",
                "    if src.name.startswith('json_bak_') or src.name.startswith('docx_bak_'):",
                "        raise PermissionError('restore failed')",
                "    return orig_rep(src, dst)",
                "c._replace_path = _fail_pub_and_restore",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p6 = _run_injected(restore_fail_code, restore_fail_dir)
        self.assertNotEqual(p6.returncode, 0)
        retained_backups = list(restore_fail_dir.glob("*_bak_*"))
        self.assertEqual(len(retained_backups), 2)
        backup_contents = sorted(b.read_bytes() for b in retained_backups)
        self.assertEqual(backup_contents, sorted([orig_json_bytes, orig_docx_bytes]))
        self.assertIn("pemulihan belum lengkap", p6.stderr)
        self.assertIn("cadangan pemulihan dipertahankan", p6.stderr)
        self.assertNotIn("perubahan dibatalkan", p6.stderr)
        self.assertNotIn("restore failed", p6.stderr)
        self.assertNotIn("json_bak_", p6.stderr)
        self.assertNotIn("docx_bak_", p6.stderr)
        self.assertNotIn(str(self.tmp_dir), p6.stderr)
        self._assert_no_temp_anon_files()

        # 7. Backup cleanup failure after both final outputs published: exit 0, both final outputs updated,
        #    backup retained, generic cleanup warning emitted without misrepresenting publication as failed.
        bak_unlink_dir = self.tmp_dir / "tx_bak_unlink_warn"
        bak_unlink_dir.mkdir(parents=True, exist_ok=True)
        (bak_unlink_dir / "chat_001.json").write_bytes(orig_json_bytes)
        (bak_unlink_dir / "chat_001.docx").write_bytes(orig_docx_bytes)
        bak_unlink_code = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "orig_unlink = Path.unlink",
                "def _fail_bak_unlink(self, *a, **kw):",
                "    if '_bak_' in self.name:",
                "        raise PermissionError('locked backup')",
                "    return orig_unlink(self, *a, **kw)",
                "Path.unlink = _fail_bak_unlink",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p7 = _run_injected(bak_unlink_code, bak_unlink_dir)
        self.assertEqual(p7.returncode, 0, msg=p7.stderr)
        new_json = json.loads((bak_unlink_dir / "chat_001.json").read_text(encoding="utf-8"))
        self.assertEqual(new_json["file"], "[ANONYMIZED_SOURCE]")
        self.assertNotEqual((bak_unlink_dir / "chat_001.docx").read_bytes(), orig_docx_bytes)
        self.assertEqual(len(list(bak_unlink_dir.glob("*_bak_*"))), 2)
        self.assertIn("Data JSON", p7.stderr)
        self.assertIn("Laporan DOCX", p7.stderr)
        self.assertIn("cadangan sementara gagal dihapus", p7.stderr)
        self._assert_no_temp_anon_files()

    def test_json_docx_rollback_cleanup_integrity_failure_injection(self):
        chat_path = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        def _run_injected(code: str, out_dir: Path, marker: Path):
            return subprocess.run(
                [
                    sys.executable,
                    "-c",
                    code,
                    str(chat_path),
                    "--anonymize",
                    "--json",
                    "--docx",
                    "-o",
                    str(out_dir),
                    str(marker),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

        def _assert_private_stderr(stderr: str, *raw_errors: str):
            self.assertNotIn("Data JSON", stderr)
            self.assertNotIn("Laporan DOCX", stderr)
            self.assertNotIn("RahasiaBudi", stderr)
            self.assertNotIn("RahasiaAni", stderr)
            self.assertNotIn("WhatsApp Chat", stderr)
            self.assertNotIn(str(self.tmp_dir), stderr)
            self.assertNotIn("json_tmp_", stderr)
            self.assertNotIn("docx_tmp_", stderr)
            self.assertNotIn("json_bak_", stderr)
            self.assertNotIn("docx_bak_", stderr)
            for err_txt in raw_errors:
                self.assertNotIn(err_txt, stderr)

        # Test A: No pre-existing outputs; JSON publication succeeds; DOCX publication fails;
        #         rollback unlink of newly published chat_001.json raises PermissionError.
        dir_a = self.tmp_dir / "tx_r4_delete_published_json_fail"
        marker_a = self.tmp_dir / "marker_a.txt"
        code_a = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "marker_path = Path(sys.argv.pop())",
                "orig_rep = c._replace_path",
                "orig_unlink = Path.unlink",
                "def _fail_docx_pub(src, dst):",
                "    if src.name.startswith('docx_tmp_'):",
                "        raise PermissionError('locked docx pub')",
                "    return orig_rep(src, dst)",
                "def _fail_published_json_unlink(self, *a, **kw):",
                "    if self.name == 'chat_001.json' and self.parent.name == 'tx_r4_delete_published_json_fail':",
                "        marker_path.write_text('reached_json_unlink', encoding='utf-8')",
                "        raise PermissionError('locked published json')",
                "    return orig_unlink(self, *a, **kw)",
                "c._replace_path = _fail_docx_pub",
                "Path.unlink = _fail_published_json_unlink",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        pa = _run_injected(code_a, dir_a, marker_a)
        self.assertNotEqual(pa.returncode, 0)
        self.assertEqual(pa.stdout.strip(), "")
        self.assertTrue(marker_a.exists())
        self.assertEqual(marker_a.read_text(encoding="utf-8"), "reached_json_unlink")
        self.assertTrue(dir_a.exists())
        self.assertEqual([p.name for p in dir_a.iterdir()], ["chat_001.json"])
        self.assertFalse((dir_a / "chat_001.docx").exists())
        self.assertIn("Publikasi output gagal", pa.stderr)
        self.assertIn("pemulihan", pa.stderr)
        self.assertIn("belum lengkap", pa.stderr)
        self.assertNotIn("perubahan dibatalkan", pa.stderr)
        _assert_private_stderr(pa.stderr, "locked docx pub", "locked published json")
        self._assert_no_temp_anon_files()

        # Test B: No pre-existing outputs; JSON publication succeeds; DOCX publication fails;
        #         newly published JSON is removed, but docx_tmp_*.docx deletion raises PermissionError.
        dir_b = self.tmp_dir / "tx_r4_delete_tmp_docx_fail"
        marker_b = self.tmp_dir / "marker_b.txt"
        code_b = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "marker_path = Path(sys.argv.pop())",
                "orig_rep = c._replace_path",
                "orig_unlink = Path.unlink",
                "def _fail_docx_pub(src, dst):",
                "    if src.name.startswith('docx_tmp_'):",
                "        raise PermissionError('locked docx pub')",
                "    return orig_rep(src, dst)",
                "def _fail_docx_tmp_unlink(self, *a, **kw):",
                "    if self.name.startswith('docx_tmp_'):",
                "        marker_path.write_text('reached_docx_tmp_unlink', encoding='utf-8')",
                "        raise PermissionError('locked docx tmp')",
                "    return orig_unlink(self, *a, **kw)",
                "c._replace_path = _fail_docx_pub",
                "Path.unlink = _fail_docx_tmp_unlink",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        pb = _run_injected(code_b, dir_b, marker_b)
        self.assertNotEqual(pb.returncode, 0)
        self.assertEqual(pb.stdout.strip(), "")
        self.assertTrue(marker_b.exists())
        self.assertEqual(marker_b.read_text(encoding="utf-8"), "reached_docx_tmp_unlink")
        self.assertTrue(dir_b.exists())
        self.assertFalse((dir_b / "chat_001.json").exists())
        self.assertFalse((dir_b / "chat_001.docx").exists())
        remaining_b = list(dir_b.iterdir())
        self.assertEqual(len(remaining_b), 1)
        self.assertTrue(remaining_b[0].name.startswith("docx_tmp_"))
        self.assertIn("Publikasi output gagal; pembersihan sementara belum lengkap.", pb.stderr)
        self.assertNotIn("perubahan dibatalkan", pb.stderr)
        _assert_private_stderr(pb.stderr, "locked docx pub", "locked docx tmp")
        self._assert_no_temp_anon_files()

        # Test C: No pre-existing outputs; JSON publication itself fails while json_tmp_*.json exists;
        #         deletion of json_tmp_*.json raises PermissionError during rollback.
        dir_c = self.tmp_dir / "tx_r4_delete_tmp_json_fail"
        marker_c = self.tmp_dir / "marker_c.txt"
        code_c = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "marker_path = Path(sys.argv.pop())",
                "orig_rep = c._replace_path",
                "orig_unlink = Path.unlink",
                "def _fail_json_pub(src, dst):",
                "    if src.name.startswith('json_tmp_'):",
                "        raise PermissionError('locked json pub')",
                "    return orig_rep(src, dst)",
                "def _fail_json_tmp_unlink(self, *a, **kw):",
                "    if self.name.startswith('json_tmp_'):",
                "        marker_path.write_text('reached_json_tmp_unlink', encoding='utf-8')",
                "        raise PermissionError('locked json tmp')",
                "    return orig_unlink(self, *a, **kw)",
                "c._replace_path = _fail_json_pub",
                "Path.unlink = _fail_json_tmp_unlink",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        pc = _run_injected(code_c, dir_c, marker_c)
        self.assertNotEqual(pc.returncode, 0)
        self.assertEqual(pc.stdout.strip(), "")
        self.assertTrue(marker_c.exists())
        self.assertEqual(marker_c.read_text(encoding="utf-8"), "reached_json_tmp_unlink")
        self.assertTrue(dir_c.exists())
        self.assertFalse((dir_c / "chat_001.json").exists())
        self.assertFalse((dir_c / "chat_001.docx").exists())
        remaining_c = list(dir_c.iterdir())
        self.assertEqual(len(remaining_c), 1)
        self.assertTrue(remaining_c[0].name.startswith("json_tmp_"))
        self.assertEqual(list(dir_c.glob("docx_tmp_*")), [])
        self.assertIn("Publikasi output gagal; pembersihan sementara belum lengkap.", pc.stderr)
        self.assertNotIn("perubahan dibatalkan", pc.stderr)
        _assert_private_stderr(pc.stderr, "locked json pub", "locked json tmp")
        self._assert_no_temp_anon_files()

        # Additional directory cleanup failure check: new empty destination dir rmdir() raises PermissionError.
        dir_d = self.tmp_dir / "tx_r4_rmdir_new_dir_fail"
        marker_d = self.tmp_dir / "marker_d.txt"
        code_d = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "marker_path = Path(sys.argv.pop())",
                "orig_rep = c._replace_path",
                "orig_rmdir = Path.rmdir",
                "def _fail_docx_pub(src, dst):",
                "    if src.name.startswith('docx_tmp_'):",
                "        raise PermissionError('locked docx pub')",
                "    return orig_rep(src, dst)",
                "def _fail_new_dir_rmdir(self):",
                "    if self.name == 'tx_r4_rmdir_new_dir_fail':",
                "        marker_path.write_text('reached_new_dir_rmdir', encoding='utf-8')",
                "        raise PermissionError('locked new dir')",
                "    return orig_rmdir(self)",
                "c._replace_path = _fail_docx_pub",
                "Path.rmdir = _fail_new_dir_rmdir",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        pd = _run_injected(code_d, dir_d, marker_d)
        self.assertNotEqual(pd.returncode, 0)
        self.assertEqual(pd.stdout.strip(), "")
        self.assertTrue(marker_d.exists())
        self.assertEqual(marker_d.read_text(encoding="utf-8"), "reached_new_dir_rmdir")
        self.assertTrue(dir_d.exists())
        self.assertEqual(list(dir_d.iterdir()), [])
        self.assertIn("Publikasi output gagal; pembersihan sementara belum lengkap.", pd.stderr)
        self.assertNotIn("perubahan dibatalkan", pd.stderr)
        _assert_private_stderr(pd.stderr, "locked docx pub", "locked new dir")
        self._assert_no_temp_anon_files()

    def test_legacy_docx_generic_failure_reports_cleanup_failure(self):
        chat_path = self.tmp_dir / "WhatsApp Chat with RahasiaBudi.txt"
        self._write_rich_chat(chat_path, "RahasiaBudi", "RahasiaAni")

        def _run_legacy_injected(code: str, out_dir: Path, marker: Path):
            return subprocess.run(
                [
                    sys.executable,
                    "-c",
                    code,
                    str(chat_path),
                    "--anonymize",
                    "--docx",
                    "-o",
                    str(out_dir),
                    str(marker),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env={**subprocess.os.environ, "PYTHONIOENCODING": "utf-8"},
            )

        # 1. Generic DOCX conversion failure AND blocked unlink of docx_tmp_*.docx:
        #    exits non-zero cleanly without traceback, keeps Markdown fallback and pre-existing chat_001.docx.
        legacy_fail_dir = self.tmp_dir / "legacy_docx_cleanup_fail"
        legacy_fail_dir.mkdir(parents=True, exist_ok=True)
        pre_docx = legacy_fail_dir / "chat_001.docx"
        pre_docx_bytes = b"pre-existing-legacy-docx"
        pre_docx.write_bytes(pre_docx_bytes)
        marker_fail = self.tmp_dir / "legacy_marker_fail.txt"
        code_fail = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "marker_path = Path(sys.argv.pop())",
                "orig_unlink = Path.unlink",
                "def _partial_runtime_fail(md, out_path):",
                "    Path(out_path).write_bytes(b'partial-legacy-docx')",
                "    raise RuntimeError('legacy converter crash')",
                "def _fail_tmp_unlink(self, *a, **kw):",
                "    if self.name.startswith('docx_tmp_'):",
                "        marker_path.write_text('reached_legacy_docx_tmp_unlink', encoding='utf-8')",
                "        raise PermissionError('locked legacy docx tmp')",
                "    return orig_unlink(self, *a, **kw)",
                "c.markdown_to_docx = _partial_runtime_fail",
                "Path.unlink = _fail_tmp_unlink",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p_fail = _run_legacy_injected(code_fail, legacy_fail_dir, marker_fail)
        self.assertNotEqual(p_fail.returncode, 0)
        self.assertEqual(p_fail.stdout.strip(), "")
        self.assertTrue(marker_fail.exists())
        self.assertEqual(marker_fail.read_text(encoding="utf-8"), "reached_legacy_docx_tmp_unlink")

        md_fallback = legacy_fail_dir / "chat_001.md"
        self.assertTrue(md_fallback.exists())
        md_text = md_fallback.read_text(encoding="utf-8")
        self.assertIn("[ANONYMIZED_SOURCE]", md_text)
        self.assertNotIn("RahasiaBudi", md_text)
        self.assertNotIn("RahasiaAni", md_text)
        self.assertEqual(pre_docx.read_bytes(), pre_docx_bytes)

        tmp_docx_left = list(legacy_fail_dir.glob("docx_tmp_*.docx"))
        self.assertEqual(len(tmp_docx_left), 1)
        self.assertEqual(tmp_docx_left[0].read_bytes(), b"partial-legacy-docx")

        self.assertIn("❌ Gagal membuat laporan DOCX; pembersihan sementara belum lengkap.", p_fail.stderr)
        self.assertIn("Laporan:", p_fail.stderr)
        self.assertIn("chat_001.md", p_fail.stderr)
        self.assertNotIn("Laporan DOCX", p_fail.stderr)
        self.assertNotIn("Traceback", p_fail.stderr)
        self.assertNotIn("RuntimeError", p_fail.stderr)
        self.assertNotIn("legacy converter crash", p_fail.stderr)
        self.assertNotIn("PermissionError", p_fail.stderr)
        self.assertNotIn("locked legacy docx tmp", p_fail.stderr)
        self.assertNotIn("docx_tmp_", p_fail.stderr)
        self.assertNotIn("RahasiaBudi", p_fail.stderr)
        self.assertNotIn("RahasiaAni", p_fail.stderr)
        self.assertNotIn("WhatsApp Chat", p_fail.stderr)
        diag_lines = [ln for ln in p_fail.stderr.splitlines() if "Gagal membuat laporan DOCX" in ln]
        self.assertEqual(len(diag_lines), 1)
        self.assertNotIn(str(self.tmp_dir), diag_lines[0])
        self._assert_no_temp_anon_files()

        # 2. Compatibility: generic DOCX conversion failure when temporary deletion succeeds:
        #    removes docx_tmp_*.docx, keeps Markdown fallback and pre-existing chat_001.docx, preserves raise behavior.
        legacy_ok_dir = self.tmp_dir / "legacy_docx_cleanup_ok"
        legacy_ok_dir.mkdir(parents=True, exist_ok=True)
        pre_docx_ok = legacy_ok_dir / "chat_001.docx"
        pre_docx_ok_bytes = b"pre-existing-legacy-docx-ok"
        pre_docx_ok.write_bytes(pre_docx_ok_bytes)
        marker_ok = self.tmp_dir / "legacy_marker_ok.txt"
        code_ok = "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                "import chat_analyzer.cli.privacy_cli as c",
                "marker_path = Path(sys.argv.pop())",
                "orig_unlink = Path.unlink",
                "def _partial_runtime_ok(md, out_path):",
                "    Path(out_path).write_bytes(b'partial-legacy-docx-ok')",
                "    raise RuntimeError('legacy converter crash clean')",
                "def _track_tmp_unlink(self, *a, **kw):",
                "    if self.name.startswith('docx_tmp_'):",
                "        marker_path.write_text('reached_legacy_docx_clean_unlink', encoding='utf-8')",
                "    return orig_unlink(self, *a, **kw)",
                "c.markdown_to_docx = _partial_runtime_ok",
                "Path.unlink = _track_tmp_unlink",
                "sys.argv = ['privacy_cli', *sys.argv[1:]]",
                "c.main()",
            ]
        )
        p_ok = _run_legacy_injected(code_ok, legacy_ok_dir, marker_ok)
        self.assertNotEqual(p_ok.returncode, 0)
        self.assertEqual(p_ok.stdout.strip(), "")
        self.assertTrue(marker_ok.exists())
        self.assertEqual(marker_ok.read_text(encoding="utf-8"), "reached_legacy_docx_clean_unlink")
        self.assertEqual(list(legacy_ok_dir.glob("docx_tmp_*")), [])
        self.assertTrue((legacy_ok_dir / "chat_001.md").exists())
        self.assertIn("[ANONYMIZED_SOURCE]", (legacy_ok_dir / "chat_001.md").read_text(encoding="utf-8"))
        self.assertEqual(pre_docx_ok.read_bytes(), pre_docx_ok_bytes)
        self.assertIn("RuntimeError", p_ok.stderr)
        self.assertIn("legacy converter crash clean", p_ok.stderr)
        self.assertNotIn("pembersihan sementara belum lengkap", p_ok.stderr)
        self.assertNotIn("Laporan DOCX", p_ok.stderr)
        self._assert_no_temp_anon_files()

    def test_cli_no_space_delimiter_and_url_continuation_end_to_end(self):
        chat_path = self.tmp_dir / "nospace_and_url.txt"
        chat_path.write_text(
            "[15/01/24, 10:30:00 AM] RahasiaBudi:tanpa_spasi\n"
            "[10:31 AM] https://example.com: foo\n"
            "[15/01/24, 10:32:00 AM] RahasiaBudi: Cek https://example.com: ok\n",
            encoding="utf-8",
        )
        out_json = self.tmp_dir / "nospace_url.json"
        proc = self._run_privacy_cli([str(chat_path), "--anonymize", "--json", "-o", str(out_json)])
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        raw_out = out_json.read_text(encoding="utf-8")
        data = json.loads(raw_out)
        self.assertEqual(data["participants"], ["A"])
        self.assertNotIn("RahasiaBudi", raw_out)
        self.assertNotIn("https://example.com", data["participants"])
        self._assert_no_temp_anon_files()
