# 11 — T-004A: PACKAGE CONSOLIDATION & ARCHITECTURE AUDIT

**Repository:** `D:\AI Agent\Antigravity`  
**Phase:** 1B / Task T-004A (Read-Only Audit & Target Architecture Design)  
**Baseline HEAD:** `20e98828c6d4782625fe1cc906cbf51822eba5fc` (`20e9882`)  
**Date:** 2026-11-22

---

## 1. Executive Summary

`chat_analyzer/` is currently **not** a Python package (it has no `__init__.py`, `pyproject.toml`, or `requirements.txt`), but a flat directory of 10 Python scripts/modules, 4 documentation files, 2 JSON data files, and 2 synthetic fixtures. Core parsing, metric computation, and reporting are duplicated across `chat_analyzer.py` (v1) and `chat_analyzer_enhanced.py` (v2, 2,057 lines), while `chat_analyzer_privacy.py` and `test_chat_analyzer.py` rely on `sys.path.insert(0, ...)` hacks to import `chat_analyzer_enhanced`. Meanwhile, `TOOL_DOCUMENTATION.txt` documents a non-existent `chat_analyzer/` subpackage hierarchy.

This audit maps the current modules, imports, entry points, and shared models, and proposes a **lightweight, incremental package consolidation** (`chat_analyzer/` as a proper importable package with `pyproject.toml`, thin backward-compatible CLI shims, and clean separation of `models`, `parsers`, `privacy`, `analysis`, `research`, `reporting`, and `cli`) without altering analytical formulas or introducing enterprise over-abstraction.

---

## 2. Current Architecture Inventory

| File | Size (bytes) | Role | Package Status |
|---|---:|---|---|
| `chat_analyzer_enhanced.py` | 111,238 | Monolithic v2 core: models, `DeepResearcher`, `ChatParser`, `RelationshipClassifier`, `ChatAnalyzer`, `ReportGenerator`, `markdown_to_docx`, `main()` | Standalone script + imported module |
| `chat_analyzer.py` | 43,291 | Legacy v1 monolith duplicating `Message`, `AnalysisResult`, `ChatParser`, `ChatAnalyzer`, `ReportGenerator`, `main()` | Standalone script |
| `chat_analyzer_privacy.py` | 13,527 | `PrivacyWrapper` + CLI wrapper delegating analysis/reporting to `chat_analyzer_enhanced` | Standalone script |
| `research_stack.py` | 116,993 | `Domain` enum, `ResearchSource` dataclass, `ResearchStack` (68 sources across 9 populated domains) | Importable module |
| `test_chat_analyzer.py` | 33,145 | 40 `unittest` cases across 8 test classes | Test script |
| `fix_crlf.py`, `fix_output.py`, `fix_strings2.py` | 598 / 4,138 / 423 | Obsolete one-off dev patching scripts | Dead/obsolete |
| `markdown_to_docx.py`, `markdown_to_docx_v2.py` | 3,003 / 3,041 | Obsolete standalone DOCX converters superseded by `chat_analyzer_enhanced.markdown_to_docx` | Dead/obsolete |
| `research_references.json`, `research_stack.json` | 4,086 / 108,155 | Static JSON reference exports | Data artifacts |
| `README.md`, `SKILL.md`, `TOOL_DOCUMENTATION.txt`, `TOOL_DOCUMENTATION_paper.tex` | — | Project & aspirational documentation | Docs |
| `sample_chat.txt`, `test_input.txt` | 1,782 / 1,716 | Synthetic test fixtures | Fixtures |

---

## 3. Module Responsibility Matrix

| Module | Primary Responsibility | Public Classes / Functions | Internal Dependencies | Consumers | Overlap / Issue | Future Location |
|---|---|---|---|---|---|---|
| `chat_analyzer_enhanced.py` | Everything in v2 (models, research, parsing, classification, 9 metrics, MD/DOCX/JSON reporting, CLI) | `AnalysisKey`, `AnalysisResult`, `Message`, `RelationshipStage`, `ResearchEvidence`, `DeepResearcher`, `ChatParser`, `RelationshipClassifier`, `ChatAnalyzer`, `ReportGenerator`, `markdown_to_docx`, `main` | `research_stack` (optional `try/except`) | `chat_analyzer_privacy.py`, `chat_analyzer.py` (`AnalysisKey`), `test_chat_analyzer.py` | **God module** (2,057 lines); duplicates `RelationshipClassifier._compute_metrics` vs `ChatAnalyzer._compute_sender_stats` | Split into `models.py`, `parsers/`, `analysis/`, `research/`, `reporting/`, `cli/` |
| `chat_analyzer.py` | Legacy v1 CLI (8 metrics, MD/JSON) | `AnalysisKey`, `AnalysisResult`, `Message`, `ChatParser`, `ChatAnalyzer`, `ReportGenerator`, `main` | `chat_analyzer_enhanced.AnalysisKey` (fallback inline) | Direct CLI users (if any) | **~85% duplicated** with `chat_analyzer_enhanced.py` | Thin backward-compatible shim or deprecated wrapper |
| `chat_analyzer_privacy.py` | Pre-parse sender pseudonymization + CLI | `PrivacyWrapper`, `main` | `chat_analyzer_enhanced` via `sys.path.insert` | `test_chat_analyzer.py`, privacy CLI users | Cleanly scoped, but relies on `sys.path` hack | `chat_analyzer/privacy.py` + thin CLI shim |
| `research_stack.py` | Curated academic reference catalog | `Domain`, `ResearchSource`, `ResearchStack` | None (stdlib only) | `chat_analyzer_enhanced.DeepResearcher` | Cleanest module in repo | `chat_analyzer/research/stack.py` |
| `test_chat_analyzer.py` | Unit + CLI integration tests | 8 `unittest.TestCase` classes (40 tests) | All 4 modules via `sys.path.insert` | `pytest` / `unittest` | Single monolithic test file | `tests/` directory split by layer |

---

## 4. Import and Dependency Analysis

- **Internal Imports:**
  - `chat_analyzer_enhanced.py` -> `research_stack` (`try/except ImportError`, line 41)
  - `chat_analyzer_privacy.py` -> `sys.path.insert(0, ...)` -> `chat_analyzer_enhanced` (lines 26–27)
  - `chat_analyzer.py` -> `try: from chat_analyzer_enhanced import AnalysisKey` (lines 30–44, inline fallback)
  - `test_chat_analyzer.py` -> `sys.path.insert(0, ...)` -> all modules (line 15)
- **Circular Dependencies:** None currently (strictly acyclic DAG), but `sys.path.insert` fragility means imports depend on working directory or file location.
- **External Dependencies:**
  - Runtime: Python stdlib + optional `python-docx` (`try/except ImportError`, `DOCX_AVAILABLE`).
  - Test/Dev: `pytest` (installed in environment: `9.2.0`), no pinned manifest.
- **High-Coupling Hotspots:** `chat_analyzer_enhanced.py` couples domain models, regex parsing, statistical metrics, research citation lookup, Markdown/DOCX/JSON formatting, and `argparse` CLI in one file.

---

## 5. Entry Point and CLI Analysis

| Entry Point | Invocation | Output Formats | Flags | Backward Compatibility Requirement |
|---|---|---|---|---|
| `chat_analyzer_enhanced.py` | `python chat_analyzer_enhanced.py <files>` | `.docx` (default), `--md`, `--json` | `-o`, `--lang`, `--no-timeline`, `--no-stage`, `--deep-research`, `--list-research` | **Must preserve** script path & all CLI flags |
| `chat_analyzer_privacy.py` | `python chat_analyzer_privacy.py <files>` | `.md` (default), `--json`, `--docx` | `-o`, `--anonymize`, `--no-cleanup`, `--restore`, `--lang`, `--no-timeline`, `--no-stage` | **Must preserve** script path & interactive prompt behavior |
| `chat_analyzer.py` | `python chat_analyzer.py <files>` | `.md` / stdout, `--json` | `-o`, `--lang`, `--no-timeline` | Preserve as thin shim or deprecate with warning |
| Future unified CLI | `python -m chat_analyzer ...` | Unified subcommands/flags | Superset of enhanced + `--anonymize` | New canonical entrypoint |

---

## 6. Data Model and Interface Analysis

- **`Message`** (`chat_analyzer_enhanced.py:48-56`): Clean dataclass (`timestamp`, `sender`, `content`, `raw_line`, `is_question`, `word_count`, `char_count`). Should become a shared domain model in `chat_analyzer/models.py`.
- **`AnalysisKey` & `AnalysisResult`** (`59-79`): `AnalysisKey` constants + `AnalysisResult(..., key: str = "")` established in T-001. Must remain in `chat_analyzer/models.py` with identical field order and defaults.
- **`RelationshipStage`** (`82-100`): Domain model for stage classification; belongs in `models.py`.
- **`ChatParser`** (`321-447`): Owns format regexes (`WHATSAPP_PATTERN`, etc.), parsing, system-message filtering, and question detection. Currently used by both `ChatAnalyzer` and `PrivacyWrapper._FORMAT_SPECS`. Should expose a clean `parse_file()` / `parse_lines()` interface in `parsers/`.
- **`PrivacyWrapper`** (`chat_analyzer_privacy.py:30-163`): Clean single-responsibility class; belongs in `privacy.py`.
- **`ReportGenerator`** (`1255-1719`): Too many responsibilities (summary formatting, 9 metric-table renderers, hardcoded Indonesian prose, TOC, disclaimers). Should be separated from `markdown_to_docx` inside `reporting/`.
- **`DeepResearcher`** (`173-318`): Couples `ResearchStack` retrieval with Markdown summary rendering (`generate_research_summary`). Retrieval belongs in `research/`, rendering in `reporting/`.

---

## 7. Packaging and Dependency Assessment

- **Current State:** No `pyproject.toml`, `requirements.txt`, or lockfile. Python 3.13.15 runtime; `README.md` targets Python 3.8+.
- **Recommended Strategy:**
  - **Single package at repo root (`chat_analyzer/`)** with `pyproject.toml` (PEP 621) rather than a `src/` layout or multi-package split. Why: keeps `python chat_analyzer/chat_analyzer_enhanced.py` and `python -m chat_analyzer` working naturally from repo root without forcing editable-install (`pip install -e .`) for simple local CLI usage.
  - Optional extra `[docx]` for `python-docx` (`pip install .[docx]`), keeping core zero-dependency stdlib.
  - Optional `[dev]` extra for `pytest`, `ruff`, `mypy`.

---

## 8. Test Architecture Assessment

- **Current State:** `chat_analyzer/test_chat_analyzer.py` (40 tests, all passing in `1.12s`) mixes unit tests (`PrivacyWrapper`, `ChatAnalyzer`) and subprocess CLI tests (`test_d_cli_no_stage_filtering`).
- **Issues:**
  - Relies on `sys.path.insert(0, ...)` and `Path(__file__).parent / "sample_chat.txt"`.
  - No `conftest.py` or shared message-builder fixture (helpers like `_make_msg` are inside `TestT002MathAndCrashFixes`).
- **Recommendation:** Move tests to top-level `tests/` (`test_models.py`, `test_parser.py`, `test_privacy.py`, `test_metrics.py`, `test_reporting.py`, `test_cli.py`) with shared synthetic fixtures in `tests/fixtures/` and `tests/conftest.py`, while keeping `pytest` discovery standard.

---

## 9. Documentation Gaps

1. **`TOOL_DOCUMENTATION.txt`:** Claims a modular `chat_analyzer/` package with `config.py`, `exceptions.py`, `HTMLReporter`, `ConflictDetection`, and `58 Metrik Total` — **none of which exist**. Must be archived or rewritten during consolidation.
2. **`README.md` & `SKILL.md`:** Document `python chat_analyzer_enhanced.py` and `python chat_analyzer_privacy.py` as separate CLIs, and mention Signal/Telegram in `SKILL.md` without parser support.
3. **`Phase 0` & `Phase 1B` docs:** Accurate historical records; preserve unmodified.

---

## 10. Proposed Target Architecture

A practical, small-project package layout that separates domain models, parsing, privacy, analysis, research, reporting, and CLI without over-abstraction:

```text
Antigravity/
├── pyproject.toml                  # Package metadata, optional [docx], [dev] extras
├── chat_analyzer/
│   ├── __init__.py                 # Public package exports (AnalysisKey, Message, etc.)
│   ├── __main__.py                 # Enables `python -m chat_analyzer`
│   ├── models.py                   # AnalysisKey, AnalysisResult, Message, RelationshipStage
│   ├── parsers/
│   │   ├── __init__.py
│   │   └── text_parser.py          # ChatParser (4 formats, extensible in Phase 2)
│   ├── privacy.py                  # PrivacyWrapper (anonymize, cleanup, restore)
│   ├── analysis/
│   │   ├── __init__.py
│   │   ├── analyzer.py             # ChatAnalyzer (9 deterministic/heuristic metrics)
│   │   └── classifier.py           # RelationshipClassifier (reuses shared stats in Phase 2)
│   ├── research/
│   │   ├── __init__.py
│   │   ├── stack.py                # ResearchStack, Domain, ResearchSource (from research_stack.py)
│   │   └── evidence.py             # ResearchEvidence, DeepResearcher
│   ├── reporting/
│   │   ├── __init__.py
│   │   ├── markdown.py             # ReportGenerator (includes _LEGACY_NAME_TO_KEY)
│   │   └── docx.py                 # markdown_to_docx (optional python-docx)
│   ├── cli/
│   │   ├── __init__.py
│   │   ├── main.py                 # Unified CLI (enhanced + --anonymize)
│   │   └── privacy_cli.py          # Backward-compatible privacy CLI logic
│   ├── chat_analyzer_enhanced.py   # Thin shim re-exporting public symbols + calling cli.main
│   ├── chat_analyzer_privacy.py    # Thin shim re-exporting PrivacyWrapper + calling privacy_cli
│   └── chat_analyzer.py            # Thin legacy v1 shim (or deprecated wrapper)
├── tests/
│   ├── conftest.py
│   ├── fixtures/                   # sample_chat.txt, test_input.txt
│   └── test_*.py                   # Modular unit & CLI tests
└── archive/                        # Obsolete scripts (fix_*.py, markdown_to_docx*.py) if retained
```

### Import Dependency Rules (Strictly Acyclic)
1. `models` imports **nothing** internal (stdlib only).
2. `parsers`, `privacy`, `research` may import `models` (and `privacy` may import `parsers` patterns).
3. `analysis` imports **only `models`** (must not import `research`; optional research enrichment is invoked by `cli` or an explicit enrichment helper after `ChatAnalyzer.run_all()`).
4. `reporting` imports `models`, `parsers` (type/metadata), and `research`.
5. `cli` imports `parsers`, `privacy`, `analysis`, `reporting`, `research`.
6. No module may import `cli` or legacy shims.

---

## 11. Mermaid Dependency Graph

```mermaid
graph TD
    CLI["cli/ (main.py, privacy_cli.py)"] --> PARSER["parsers/text_parser.py"]
    CLI --> PRIVACY["privacy.py"]
    CLI --> ANALYSIS["analysis/ (analyzer.py, classifier.py)"]
    CLI --> REPORTING["reporting/ (markdown.py, docx.py)"]
    CLI --> RESEARCH["research/ (evidence.py, stack.py)"]

    PRIVACY --> PARSER
    ANALYSIS --> MODELS["models.py (Message, AnalysisKey, AnalysisResult)"]
    REPORTING --> MODELS
    REPORTING --> RESEARCH
    PARSER --> MODELS
    RESEARCH --> MODELS

    SHIMS["Legacy Shims (chat_analyzer_enhanced.py, chat_analyzer_privacy.py)"] --> CLI
```

---

## 12. Mermaid Data Flow Diagram

```mermaid
flowchart LR
    A["Input Chat (.txt)"] --> B{"--anonymize?"}
    B -- Yes --> C["PrivacyWrapper.anonymize()<br/>(*_anon_uuid.txt)"]
    B -- No --> D["ChatParser.parse_file()"]
    C --> D
    D --> E["List[Message] + participants"]
    E --> F["ChatAnalyzer.run_all()<br/>(9 AnalysisResult w/ AnalysisKey)"]
    F --> G{"--deep-research?"}
    G -- Yes --> H["DeepResearcher.get_comprehensive_evidence()"]
    G -- No --> I["ReportGenerator.generate()"]
    H --> I
    I --> J{"Output Format"}
    J -- ".docx (default)" --> K["markdown_to_docx()"]
    J -- ".md" --> L["Markdown File"]
    J -- ".json" --> M["JSON Export"]
    C -. "cleanup()" .-> N["Delete temp anon file"]
```

---

## 13. Phased Migration Plan

| Stage | Objective | Files Affected | Dependencies | Regression Tests Required | Rollback Strategy |
|---|---|---|---|---|---|
| **Stage 1: Package Skeleton & `models.py` + `pyproject.toml`** | Add `pyproject.toml`, `chat_analyzer/__init__.py`, `models.py` (`AnalysisKey`, `AnalysisResult`, `Message`, `RelationshipStage`); re-export from `chat_analyzer_enhanced.py`. | `pyproject.toml`, `chat_analyzer/__init__.py`, `chat_analyzer/models.py`, `chat_analyzer_enhanced.py` | None | All 40 existing tests + import compatibility check (`from chat_analyzer_enhanced import ...` and `from chat_analyzer.models import ...`) | Revert single commit (`git revert`) |
| **Stage 2: Extract `parsers/`, `privacy.py`, `research/`** | Move `ChatParser`, `PrivacyWrapper`, `ResearchStack`/`DeepResearcher` into dedicated modules; remove `sys.path.insert` in `privacy.py`; keep re-exports in shims. | `parsers/`, `privacy.py`, `research/`, `chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py` | Stage 1 | Full 40-test suite + `PrivacyWrapper` 4-format tests + `DeepResearcher` tests | `git revert` |
| **Stage 3: Extract `analysis/`, `reporting/`, `cli/`** | Move `ChatAnalyzer`, `RelationshipClassifier`, `ReportGenerator`, `markdown_to_docx`, and CLIs; add `__main__.py`; keep `chat_analyzer_enhanced.py` & `chat_analyzer_privacy.py` as thin shims. | `analysis/`, `reporting/`, `cli/`, `__main__.py`, shims | Stage 2 | Full 40-test suite + CLI subprocess tests for both old scripts and `python -m chat_analyzer` | `git revert` |
| **Stage 4: Test Suite Split & Cleanup** | Split `test_chat_analyzer.py` into `tests/`, archive/remove obsolete `fix_*.py` and `markdown_to_docx*.py`, update `README.md` / `TOOL_DOCUMENTATION.txt`. | `tests/`, `archive/` or removals, docs | Stage 3 | `pytest` full suite in `tests/` + CLI smoke tests | `git revert` |

---

## 14. Risks and Mitigations

1. **Broken external imports (`from chat_analyzer_enhanced import ...`):** Mitigate by keeping `chat_analyzer_enhanced.py` and `chat_analyzer_privacy.py` as thin re-export shims throughout Stages 1–3.
2. **Working-directory import differences (`python chat_analyzer/chat_analyzer_enhanced.py` vs `python -m chat_analyzer`):** Mitigate by testing both invocation styles in Stage 3.
3. **Scope creep into Phase 2 metric/parser changes:** Mitigate by strictly forbidding formula or regex changes during consolidation; verify byte/behavior parity via existing 40 tests.

---

## 15. Acceptance Criteria (for Future T-004B Execution)

- `python -m pytest` passes all 40+ tests with `0` failures, `0` `sys.path.insert` hacks in internal package modules or the test suite.
- Minimal repository-root `sys.path` bootstrap is permitted only in the three documented legacy CLI shims (`chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py`, `chat_analyzer.py`) and must execute only when `__package__ in (None, "")`.
- All three legacy entry points pass direct-execution tests from repository root and arbitrary working directories.
- `python -m chat_analyzer` works cleanly from repository root.
- `pyproject.toml` defines package metadata, optional `[docx]`, and `[dev]` extras.
- No analytical formulas, `AnalysisKey` values, or privacy behaviors change.

---

## 16. Git Verification & Final Recommendation

- **HEAD:** `20e98828c6d4782625fe1cc906cbf51822eba5fc` (`20e9882`)
- **Pre-audit `git status --short`:** Untracked `PROPOSAL_BAYU_COMPILED.md`, `briefings/`, `docs/phase1b/08_T002_POST_IMPLEMENTATION_AUDIT.md`, `docs/phase1b/10_T003_POST_IMPLEMENTATION_AUDIT.md`. Zero tracked files modified.
- **Tests Executed:** `python -m pytest chat_analyzer/test_chat_analyzer.py -v` -> **`40 passed in 1.12s`** (`0` failed, `0` skipped).
- **Files Created:** Only `docs/phase1b/11_T004A_ARCHITECTURE_AUDIT.md`.

**Final Recommendation:** Proceed to **T-004B** (starting with Stage 1–2 incremental extraction) only after explicit human approval.

---

## 17. Architecture Review Corrections (T-004A-R1)

This section records the architecture review revisions requested in **T-004A-R1**. Sections 1–16 above are preserved verbatim as the original T-004A record.

### 17.1 Import and Backward-Compatibility Strategy

When Python executes a script directly (e.g., `python chat_analyzer/chat_analyzer_enhanced.py`), Python adds the script's parent directory (`chat_analyzer/`) to `sys.path[0]`, **not** the repository root (`D:\AI Agent\Antigravity`). Consequently, package imports like `from chat_analyzer.models import ...` would fail with `ModuleNotFoundError` unless the repository root is on `sys.path` or installed editable.

To support **all** execution modes without requiring `pip install -e .` as a runtime prerequisite:

1. **Internal package modules** (`models.py`, `parsers/`, `privacy.py`, `analysis/`, `research/`, `reporting/`, `cli/`) must use **explicit relative imports** (`from ..models import ...`, `from .stack import ...`).
2. **Legacy shim entry points only** (`chat_analyzer/chat_analyzer_enhanced.py`, `chat_analyzer/chat_analyzer_privacy.py`, `chat_analyzer/chat_analyzer.py`) bootstrap the repository root when executed directly (`__package__ in (None, "")`):
   ```python
   if __package__ in (None, ""):
       _repo_root = str(Path(__file__).resolve().parent.parent)
       if _repo_root not in sys.path:
           sys.path.insert(0, _repo_root)
   ```
   They then import from `chat_analyzer.*` and re-export legacy public symbols.

| Execution Mode | Example Command | Expected Behavior |
|---|---|---|
| Repo root -> legacy script | `python chat_analyzer/chat_analyzer_enhanced.py sample_chat.txt --md` | Shim adds repo root to `sys.path`, runs `cli.main()`, writes Markdown. |
| Inside `chat_analyzer/` -> legacy script | `cd chat_analyzer && python chat_analyzer_enhanced.py sample_chat.txt --md` | Shim adds parent (`Antigravity`) to `sys.path`, runs identically. |
| Arbitrary CWD -> legacy script | `cd C:\Temp && python "D:\AI Agent\Antigravity\chat_analyzer\chat_analyzer_enhanced.py" ...` | `Path(__file__).resolve().parent.parent` resolves `Antigravity` regardless of CWD. |
| Module execution | `python -m chat_analyzer sample_chat.txt --md` (from repo root) | Runs `chat_analyzer/__main__.py` -> `cli.main()`. |
| Legacy Python imports | `from chat_analyzer_enhanced import ChatParser, AnalysisKey` (with `chat_analyzer/` on `sys.path`) | Works via re-exports in `chat_analyzer_enhanced.py` shim. |

### 17.2 Revised Analysis and Research Layer Boundaries

In the original Section 11 diagram, `ANALYSIS` depended on `RESEARCH`. That dependency is **removed**:

- **`analysis/` (`ChatAnalyzer`, `RelationshipClassifier`) depends ONLY on `models.py`.** Deterministic metric computation and rule-based classification remain 100% pure and independent of academic reference data.
- **`research/` (`ResearchEvidence`, `ResearchStack`, `DeepResearcher`) is an optional enrichment layer** invoked by `cli/` (or an explicit `enrich_results()` helper) *after* `ChatAnalyzer.run_all()` returns `List[AnalysisResult]`.
- `ReportGenerator` in `reporting/` consumes `AnalysisResult.research_evidence` (if populated) and optional `evidence_bundle`, without `analysis/` ever importing `research/`.

### 17.3 Obsolete Script Verification

Read-only `Select-String` across `chat_analyzer/*.{py,md,txt}` and file inspection confirmed **zero** runtime callers for all five utility scripts:

| Script | Internal References | Known Execution Paths | Duplicated Functionality | Recommended Action | Evidence |
|---|---|---|---|---|---|
| `fix_crlf.py` | None (`0` imports/refs) | Manual one-off dev patch | No (already applied to `chat_analyzer_enhanced.py`) | **Archive** (move to `archive/` in Stage 4) | `fix_crlf.py:1-17` patches `markdown.split('\r\n')` in `chat_analyzer_enhanced.py` |
| `fix_output.py` | None (`0` imports/refs) | Manual one-off dev patch | Yes (output logic already present in `chat_analyzer_enhanced.py:1994+`) | **Archive** (Stage 4) | `fix_output.py:1-84` |
| `fix_strings2.py` | None (`0` imports/refs) | Manual one-off dev patch | No (already applied) | **Archive** (Stage 4) | `fix_strings2.py:1-10` |
| `markdown_to_docx.py` | None (`0` imports/refs) | Broken standalone (missing `docx` import) | Yes (superseded by `chat_analyzer_enhanced.py:1774-1875`) | **Archive** (Stage 4) | `markdown_to_docx.py:1-30` |
| `markdown_to_docx_v2.py` | None (`0` imports/refs) | Manual standalone | Yes (superseded by `chat_analyzer_enhanced.py:1774-1875`) | **Archive** (Stage 4) | `markdown_to_docx_v2.py:1-87` |

*(Note: Archiving to `archive/` rather than deleting preserves history safely; deletion requires explicit approval.)*

### 17.4 Legacy CLI Compatibility Contract

All three legacy entry points **must** remain functional and backward-compatible (no deprecation/removal of `chat_analyzer.py` without explicit approval):

| Entry Point | Path | Supported Flags | Default Output |
|---|---|---|---|
| Enhanced CLI | `chat_analyzer/chat_analyzer_enhanced.py` | `files`, `-o/--output`, `--docx`, `--md`, `--json`, `--lang {id,en}`, `--no-timeline`, `--no-stage`, `--deep-research`, `--list-research` | `.docx` (`<stem>_analysis.docx` or timestamped) |
| Privacy CLI | `chat_analyzer/chat_analyzer_privacy.py` | `files`, `-o/--output`, `--anonymize`, `--no-cleanup`, `--restore`, `--lang {id,en}`, `--json`, `--no-timeline`, `--no-stage`, `--docx` | `.md` (stdout if no `-o`, plus optional `--json` / `--docx`) |
| Basic v1 CLI | `chat_analyzer/chat_analyzer.py` | `files`, `-o/--output`, `--lang {id,en}`, `--json`, `--no-timeline` | `.md` (stdout if no `-o`, plus optional `--json`) |

### 17.5 Refined Stage 1–4 Acceptance Criteria

- **Stage 1 — Package Skeleton, `pyproject.toml`, `models.py`:**
  - *Scope:* Create `pyproject.toml`, `chat_analyzer/__init__.py`, `chat_analyzer/models.py`; re-export models from `chat_analyzer_enhanced.py`. No logic/formula changes.
  - *Allowed files:* `pyproject.toml`, `chat_analyzer/__init__.py`, `chat_analyzer/models.py`, `chat_analyzer/chat_analyzer_enhanced.py`.
  - *Required checks:* `pytest` (40/40 pass); import checks from repo root (`from chat_analyzer.models import AnalysisKey`) and legacy path (`from chat_analyzer_enhanced import AnalysisKey`).
  - *Commit:* `refactor(pkg): add pyproject.toml and extract core models`.
  - *Rollback / Stop:* `git revert`; stop if any existing test fails or legacy import breaks.

- **Stage 2 — Extract `parsers/`, `privacy.py`, `research/`:**
  - *Scope:* Move `ChatParser`, `PrivacyWrapper`, `ResearchStack`/`ResearchEvidence`/`DeepResearcher`; eliminate `sys.path` hack in `privacy.py`; shims re-export symbols.
  - *Allowed files:* `chat_analyzer/parsers/*`, `chat_analyzer/privacy.py`, `chat_analyzer/research/*`, `chat_analyzer/chat_analyzer_enhanced.py`, `chat_analyzer/chat_analyzer_privacy.py`.
  - *Required checks:* `pytest` (40/40 pass); direct execution of `chat_analyzer_privacy.py` from repo root and external CWD.
  - *Commit:* `refactor(pkg): extract parsers, privacy, and research modules`.
  - *Rollback / Stop:* `git revert`; stop if `PrivacyWrapper` or `DeepResearcher` behavior diverges.

- **Stage 3 — Extract `analysis/`, `reporting/`, `cli/`, `__main__.py`:**
  - *Scope:* Move `ChatAnalyzer` (decoupled from `research/`), `RelationshipClassifier`, `ReportGenerator`, `markdown_to_docx`, and CLIs; convert `chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py`, and `chat_analyzer.py` into thin backward-compatible shims.
  - *Allowed files:* `chat_analyzer/analysis/*`, `chat_analyzer/reporting/*`, `chat_analyzer/cli/*`, `chat_analyzer/__main__.py`, legacy shims.
  - *Required checks:* `pytest` (40/40 pass) + CLI smoke tests for `python -m chat_analyzer` and all 3 legacy scripts from repo root and external CWD.
  - *Commit:* `refactor(pkg): extract analysis, reporting, and cli layers`.
  - *Rollback / Stop:* `git revert`; stop if any CLI flag or output format regresses.

- **Stage 4 — Test Split, Archive Obsolete Scripts & Docs Sync:**
  - *Scope:* Split `test_chat_analyzer.py` into `tests/`, move 5 obsolete scripts to `archive/`, update `README.md` / `TOOL_DOCUMENTATION.txt`.
  - *Allowed files:* `tests/*`, `archive/*`, `chat_analyzer/test_chat_analyzer.py` (moved/replaced), `README.md`, `TOOL_DOCUMENTATION.txt`.
  - *Required checks:* `python -m pytest` passes all tests from `tests/` with zero `sys.path.insert` in internal package modules or `tests/`; minimal repo-root bootstrap is restricted to the 3 legacy shims under `if __package__ in (None, ""):`, and all 3 legacy entry points pass direct-execution tests from repo root and arbitrary working directories.
  - *Commit:* `chore(pkg): organize tests and archive obsolete scripts`.
  - *Rollback / Stop:* `git revert`; stop if test discovery or fixture paths fail.

### 17.6 Git Verification (T-004A-R1)

- **HEAD (before & after revision):** `20e98828c6d4782625fe1cc906cbf51822eba5fc` (`20e9882`)
- **Modified files:** Only `docs/phase1b/11_T004A_ARCHITECTURE_AUDIT.md`. All Python source, tests, manifests, Phase 0 docs, and untracked user files (`PROPOSAL_BAYU_COMPILED.md`, `briefings/`) remain untouched.
