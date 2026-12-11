# 01 — CURRENT STATE

**Audit Date:** 2026-11-22  
**Project Root:** `C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer`  
**Audit Workspace:** `d:\AI Agent\Antigravity`  
**Git Status:** Not a Git repository (`fatal: not a git repository`) in either the project root or the audit workspace.

---

## 1. Project Overview

Chat Analyzer is a local Python CLI tool for analyzing exported text-based chat logs (primarily WhatsApp `.txt` exports) to surface communication metrics, heuristic relational patterns, and self-reflection prompts.

There is **no** packaged application, dependency manifest (`requirements.txt`, `pyproject.toml`, `setup.py`), lockfile, CI configuration, or linter configuration in the project root. Instead, the project root contains three primary Python scripts (`chat_analyzer.py`, `chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py`), one research reference database module (`research_stack.py`), one `unittest` suite (`test_chat_analyzer.py`), several ad-hoc patch/conversion scripts (`fix_crlf.py`, `fix_output.py`, `fix_strings2.py`, `markdown_to_docx.py`, `markdown_to_docx_v2.py`), documentation files (`README.md`, `SKILL.md`, `TOOL_DOCUMENTATION.txt`, `TOOL_DOCUMENTATION_paper.tex`), a backup file (`chat_analyzer_enhanced.py.backup`), synthetic sample inputs (`sample_chat.txt`, `test_input.txt`), and generated output/private artifacts.

> **Important Documentation Discrepancy (CONFIRMED):**  
> `TOOL_DOCUMENTATION.txt` (lines 95–120) describes a modular package (`chat_analyzer/config.py`, `exceptions.py`, `models.py`, `base.py`, `parser/whatsapp.py`, `analysis/*.py`, `reporter/json.py`, `reporter/html.py`, `58 Metrik Total`). **None of those files or modules exist** in the project root. The actual implementation consists of standalone monolithic scripts.

---

## 2. Actual Capabilities (CONFIRMED & OBSERVED)

Based on source inspection and execution against `sample_chat.txt`:

1. **Multi-format Regex Chat Parsing** (`ChatParser` in `chat_analyzer.py` and `chat_analyzer_enhanced.py`):
   - Parses 4 regex-matched line formats in `chat_analyzer_enhanced.py` (`whatsapp`, `whatsapp_alt`, `whatsapp_id`, `generic`) and 3 in `chat_analyzer.py` (without `whatsapp_id`).
   - Supports multiline continuation lines and filters 22 hardcoded English WhatsApp system/media strings.
2. **Deterministic / Heuristic Metric Computation** (`ChatAnalyzer`):
   - Initiation balance (`analyze_balance`)
   - Response time mean, median, and 95% normal-approximation CI (`analyze_response_time`)
   - Message length & word/char averages (`analyze_message_length`)
   - Question count & 24-hour reply heuristic (`analyze_questions`)
   - Lexical phrase repetition across 9 hardcoded categories (`analyze_repetition`)
   - Regex-based validation-seeking detection (`analyze_validation_seeking`)
   - Double/triple-text sequence detection (`<30 min` intra-sequence gap, `analyze_after_read`)
   - Monthly positive/negative lexicon & emoji timeline (`analyze_emotion_timeline`)
   - Heuristic 7-category relational communication pattern scoring (`RelationshipClassifier` / `analyze_relationship_stage` in `chat_analyzer_enhanced.py` only)
3. **Research Evidence Attachment** (`ResearchEvidence` & `DeepResearcher` + `research_stack.py`):
   - `ResearchEvidence` embeds 8 hardcoded academic references.
   - `ResearchStack` (`research_stack.py`) provides 68 curated `ResearchSource` entries across 9 populated `Domain`s (10 enum members defined).
4. **Report Export**:
   - Markdown (`.md`), JSON (`.json`), and Word (`.docx` via optional `python-docx`).
   - No HTML or PDF generator exists in the codebase.
5. **Sender-Name Anonymization** (`PrivacyWrapper` in `chat_analyzer_privacy.py`):
   - Replaces sender names with `A`, `B`, `C`, ... in a temporary `*_anon_<uuid>.txt` file for standard `[DD/MM/YYYY, HH:MM(:SS)] Name: msg` lines only, with optional `--no-cleanup` and `--restore`.

---

## 3. Technology Stack

| Component | Status | Evidence |
|---|---|---|
| Language | Python 3.13.15 (observed runtime); `README.md` states Python 3.8+ | `python --version` -> `Python 3.13.15` |
| Standard Library | `re`, `sys`, `json`, `argparse`, `datetime`, `collections`, `pathlib`, `typing`, `dataclasses`, `uuid`, `tempfile`, `unittest` | Imports in `*.py` |
| Optional Third-Party | `python-docx` (installed in current environment: `DOCX_AVAILABLE: True`) | `chat_analyzer_enhanced.py:30-36` |
| NLP / ML / LLM | **None** — no `nltk`, `spacy`, `transformers`, `openai`, `anthropic`, or HTTP client | Confirmed across all `.py` files |
| Packaging / Manifests | **None** — no `requirements.txt`, `pyproject.toml`, `setup.py`, `Pipfile`, or lockfiles | Directory listing |
| Linting / Type Checking | **None** — no `ruff`, `flake8`, `mypy`, `black`, or config files | Directory listing |

---

## 4. Repository Structure

Project root: `C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer`

```text
chat-analyzer/
├── chat_analyzer.py                 (885 lines)  v1 CLI + parser + 8 analyses + MD/JSON
├── chat_analyzer_enhanced.py        (1960 lines) v2 CLI + parser + 9 analyses + DeepResearcher + DOCX/MD/JSON
├── chat_analyzer_enhanced.py.backup              Backup of earlier enhanced script
├── chat_analyzer_privacy.py         (282 lines)  PrivacyWrapper CLI delegating to chat_analyzer_enhanced
├── research_stack.py                (1136 lines) 68 ResearchSource records across Domain enum
├── test_chat_analyzer.py            (250 lines)  11 unittest cases
├── fix_crlf.py / fix_output.py / fix_strings2.py Ad-hoc one-off patching scripts
├── markdown_to_docx.py / markdown_to_docx_v2.py  Standalone DOCX helper scripts
├── README.md / SKILL.md                          User & skill documentation
├── TOOL_DOCUMENTATION.txt / TOOL_DOCUMENTATION_paper.tex  Outdated/aspirational technical docs
├── sample_chat.txt / test_input.txt              Synthetic Indonesian/English sample chats
├── research_references.json / research_stack.json Reference JSON exports
├── output/                                       Generated test & private analysis outputs
└── <private export & generated reports>          User chat export & generated HTML/MD/JSON reports (excluded from inspection)
```

---

## 5. Main Execution Workflow

### Entry Points
1. `chat_analyzer_enhanced.py` (`main()`, lines 1779–1960) — Primary CLI; defaults to `.docx`, supports `--md`, `--json`, `--deep-research`, `--list-research`, `--no-timeline`, `--no-stage`, `--lang`, `-o`.
2. `chat_analyzer_privacy.py` (`main()`, lines 120–282) — Privacy wrapper CLI; supports `--anonymize`, `--no-cleanup`, `--restore`, `--docx`, `--md` (not present! only `--json` and `--docx`; writes `.md` always), `--no-timeline`, `--no-stage`.
3. `chat_analyzer.py` (`main()`, lines 792–885) — Legacy v1 CLI; outputs `.md` (or stdout) and optional `.json`.

### Data Flow (`chat_analyzer_enhanced.py`)
1. `argparse` parses `files` and flags.
2. `ChatParser.parse_file(filepath)` reads entire file into memory, detects format from first 50 non-empty lines, parses lines into `Message` dataclasses, filters system messages, and sorts by `timestamp`.
3. `ChatAnalyzer(messages, participants).run_all()` runs 9 `analyze_*` methods and returns `List[AnalysisResult]`.
4. Optional `DeepResearcher.get_comprehensive_evidence()` maps result names to `ResearchStack` sources.
5. `ReportGenerator.generate()` builds Markdown string; `markdown_to_docx()` or file write outputs `.docx`, `.md`, or `.json`.

---

## 6. High-Level Existing Limitations

- **Broken report & CLI wiring** due to renamed `AnalysisResult.name` values (`Pola Komunikasi Relasional (Deskriptif, Heuristik)` vs legacy `"Klasifikasi Status Hubungan"`, and `Hitungan Frasa Pola Konfirmasi` (formerly `"Kecenderungan Pencarian Validasi Emosional"`) vs legacy `"Mencari Validasi Emosional"`).
- **Non-functional `--lang en` flag**: `lang` is stored on `ReportGenerator` but never checked; all output is hardcoded Indonesian.
- **Naive conversation modeling**: no session/episode segmentation; every sender switch is counted as both a response and an initiation.
- **Fragile regex-only parser**: fails on 12-hour AM/PM exports, US `MM/DD/YYYY` dates, Unicode directional marks, or sender names containing `:`.
- **No external AI/NLP**: despite product goals, all interpretation is static template strings + keyword/regex matching.
- **Privacy gaps**: `PrivacyWrapper` only anonymizes one of the 4 supported formats, does not scrub names inside message bodies, and writes unencrypted temporary files to the source directory.
