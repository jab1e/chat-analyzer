# 14 — T-004B STAGE 4 EXECUTION PROPOSAL
## Test-Suite Restructuring, Obsolete Script Archival & Documentation Sync

**Project:** Chat Analyzer v3  
**Repository:** `D:\AI Agent\Antigravity`  
**Base Commit:** `e29e60a25fbadb572a241ef36d26732d00c7882a` (`e29e60a`)  
**Architecture Reference:** `docs/phase1b/11_T004A_ARCHITECTURE_AUDIT.md` (Sections 8, 10, 15, 17.3, 17.5)  
**Status:** **PROPOSED — AWAITING EXPLICIT HUMAN AUTHORIZATION**

---

## 1. Objective & Scope

Complete the final stage of T-004B package consolidation:
1. Restructure the monolithic `chat_analyzer/test_chat_analyzer.py` (766 lines) into modular tests under `tests/` with shared synthetic fixtures and **zero `sys.path.insert` hacks**.
2. Archive the 5 verified-obsolete root scripts (`fix_crlf.py`, `fix_output.py`, `fix_strings2.py`, `markdown_to_docx.py`, `markdown_to_docx_v2.py`) into `archive/` (preserving history without deleting).
3. Synchronize `pyproject.toml` (`testpaths = ["tests"]`), `README.md`, and `TOOL_DOCUMENTATION.txt` with the actual consolidated package architecture.

### Strict Out-of-Scope Boundaries
- No changes to analytical formulas, thresholds, `AnalysisKey` values, parser regexes, privacy behavior, or CLI flags/outputs.
- No deletion or deprecation of the 3 legacy CLI shims (`chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py`, `chat_analyzer.py`) or `research_stack.py`.
- No new Phase 2 features (turn/episode segmentation, `--lang en` i18n, AI integration).
- No modification to unrelated untracked files (`PROPOSAL_BAYU_COMPILED.md`, `briefings/`).

---

## 2. File Targets

| Action | Path | Purpose |
|---|---|---|
| **Create** | `tests/conftest.py` | Shared synthetic fixtures (`sample_chat.txt` path, message factory) |
| **Create** | `tests/fixtures/sample_chat.txt`, `tests/fixtures/test_input.txt` | Copied synthetic fixtures (original `chat_analyzer/sample_chat.txt` & `test_input.txt` kept if referenced by docs/users, or referenced cleanly) |
| **Create** | `tests/test_models.py` | `AnalysisKey`, `AnalysisResult`, `Message`, `RelationshipStage` tests |
| **Create** | `tests/test_parser.py` | 4-format `ChatParser` tests |
| **Create** | `tests/test_privacy.py` | `PrivacyWrapper` 4-format & edge-case tests (`TestPrivacyAnnonimization` + `TestT003PrivacyAllFormats`) |
| **Create** | `tests/test_metrics.py` | T-002 Wald CI & zero-length ratio tests (`TestT002MathAndCrashFixes`) |
| **Create** | `tests/test_reporting.py` | `ReportGenerator`, `markdown_to_docx`, disclaimer, legacy fallback & T-001 correction tests |
| **Create** | `tests/test_cli.py` | Direct-execution tests for `python -m chat_analyzer` + all 3 legacy shims from repo root & external CWD |
| **Remove/Replace** | `chat_analyzer/test_chat_analyzer.py` | Retired once 100% of its 40 test cases are migrated and passing in `tests/` |
| **Move (`git mv`)** | `chat_analyzer/{fix_crlf,fix_output,fix_strings2,markdown_to_docx,markdown_to_docx_v2}.py` -> `archive/` | Archive obsolete one-off scripts (`0` internal references verified in T-004A-R1) |
| **Update** | `pyproject.toml` | Update `testpaths = ["tests"]` (and `pythonpath = ["."]` if needed for `pytest`) |
| **Update** | `chat_analyzer/README.md`, `chat_analyzer/TOOL_DOCUMENTATION.txt` | Document actual package structure, `python -m chat_analyzer`, and legacy shims accurately |

---

## 3. Migration Sequence

1. **Pre-check:** Verify `HEAD == e29e60a`, clean tracked working tree, and 40/40 baseline `pytest` pass.
2. **Create `tests/` & migrate all 40 tests:** Split the 8 existing test classes into `tests/test_*.py` using clean package imports (`from chat_analyzer...` — zero `sys.path.insert`), plus add direct-execution tests for all 3 legacy shims from repo root and external CWD.
3. **Update `pyproject.toml`:** Point `testpaths` to `["tests"]`, verify `python -m pytest -v` passes all 40+ tests, then remove `chat_analyzer/test_chat_analyzer.py`.
4. **Archive obsolete scripts:** Move the 5 verified-obsolete scripts to `archive/`.
5. **Sync documentation:** Update `chat_analyzer/README.md` and `chat_analyzer/TOOL_DOCUMENTATION.txt` (marking historical v2 notes clearly).
6. **Verify & Commit:** Run full `pytest`, `Select-String` `sys.path.insert` audit, external-CWD CLI checks, and commit as `chore(pkg): organize tests and archive obsolete scripts`.

---

## 4. Acceptance Criteria (Aligned with T-004A-R2)

1. `python -m pytest -v` discovers and passes **all >=40 migrated tests** in `tests/` with `0` failures and `0` skipped.
2. **Zero** `sys.path.insert` calls in any internal package module or in `tests/`.
3. Minimal repo-root `sys.path` bootstrap exists **only** in the documented legacy shims under `if __package__ in (None, ""):`.
4. All three legacy CLI entry points (`chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py`, `chat_analyzer.py`) plus `python -m chat_analyzer` pass direct-execution tests from both repository root and an arbitrary external CWD.
5. `archive/` contains the 5 obsolete scripts with zero broken imports anywhere in the codebase.
6. `pyproject.toml` metadata check passes (`setuptools.build_meta.prepare_metadata_for_build_wheel` in temp dir).

---

## 5. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| `pytest` import resolution without `pip install -e .` | `python -m pytest` (or `pythonpath = ["."]` in `pyproject.toml`) puts repo root on `sys.path` automatically without `sys.path.insert` in test files. |
| Missing/weakened test case during split of 40 tests | Map every existing test method 1:1 to its target `tests/test_*.py` file and verify `collected == 40+` before removing `test_chat_analyzer.py`. |
| External fixture path breaks (`sample_chat.txt`) | Keep `chat_analyzer/sample_chat.txt` in place (for README/CLI examples) and copy/reference fixtures cleanly in `tests/conftest.py`. |

---

## 6. Rollback Strategy

- Stage 4 will be committed as a single isolated commit (`chore(pkg): organize tests and archive obsolete scripts`).
- Full rollback requires only `git revert <stage4-commit-hash>`, restoring `chat_analyzer/test_chat_analyzer.py`, the 5 archived scripts, `pyproject.toml`, and docs to `e29e60a`.
