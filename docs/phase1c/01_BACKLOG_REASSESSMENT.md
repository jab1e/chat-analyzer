# 01 — PHASE 1C: BACKLOG REASSESSMENT & PRIORITY SELECTION

**Repository:** `D:\AI Agent\Antigravity`  
**Baseline HEAD:** `ac0e5e8e39330deda0f94e4ba685421d44fbf480` (`ac0e5e8`)  
**Predecessor Baseline:** `6dc2fc5` (Phase 1A) -> `ac0e5e8` (Phase 1B / T-004B Stage 4)  
**Date:** 2026-11-23

---

## 1. Executive Summary

Phase 1B successfully resolved all three P0 stabilization tasks (`T-001`, `T-002`, `T-003`) and completed full package consolidation (`T-004A` + `T-004B` Stages 1–4). The codebase has moved from monolithic scripts with 11 tests (1 vacuous) to a clean, modular `chat_analyzer/` package with `42 passing tests` (`0` failed, `0` skipped), zero `sys.path.insert` hacks in package/test code, and decoupled `analysis/` and `research/` layers.

Of the 14 original Phase 0 backlog items (`T-001`–`T-014`):
- **3 are RESOLVED** (`T-001`, `T-002`, `T-004`).
- **1 is PARTIALLY RESOLVED** (`T-003`: 4-format sender anonymization fixed; post-parse `NormalizedMessage` PII scrubbing remains for Phase 2).
- **10 remain STILL VALID** (`T-005`–`T-014`, plus `BUG-012` even-length median which was outside `T-002` scope).

**Recommended Next Task:** **T-005 — Normalized Message Data Model & Hardened WhatsApp Parser** (`BUG-014`), as it is the critical-path blocker for `T-006` (Turn/Episode Segmentation), `T-008` (Evidence Retrieval), `T-010` (General/Personal Modes), and `T-013` (Platform Adapters).

---

## 2. Repository Baseline & Git State

- **Current HEAD:** `ac0e5e8e39330deda0f94e4ba685421d44fbf480` (`refactor(pkg): add modular tests and update docs for stage 4`)
- **Tracked Working Tree:** Clean (`0` modified tracked files).
- **Untracked Files (Preserved):** `PROPOSAL_BAYU_COMPILED.md`, `briefings/`, and Phase 1B audit/approval docs `docs/phase1b/{08,10,11,12,13,14,16}_*.md`.
- **Test Baseline (`python -m pytest -v`):** **`42 passed in 2.33s`** (`0` failed, `0` skipped).

---

## 3. Source Records Reviewed

- **Phase 0:** `docs/phase0/01_CURRENT_STATE.md` through `08_ARCHITECTURE_BASELINE.md`.
- **Phase 1B:** `docs/phase1b/01`–`16` (T-001, T-001 Corrections, T-002, T-003, T-004A/R1/R2/R3, T-004B Stages 1–4 execution & independent audits).
- **Current Source & Config:** `pyproject.toml`, `chat_analyzer/{models,privacy,__init__,__main__}.py`, `chat_analyzer/{analysis,parsers,reporting,research,cli}/*.py`, `chat_analyzer/{README.md,TOOL_DOCUMENTATION.txt,SKILL.md}`, `tests/test_*.py`.

---

## 4. Backlog Item Status Matrix

| Task ID | Original Title / Bug Refs | Priority | Current Status | Remaining Risk | Recommended Action |
|---|---|---|---|---|---|
| **T-001** | Unified `AnalysisResult` Keys (`BUG-001`) | P0 | **RESOLVED** | Low (minor: `analyze_questions` static `research_evidence` still cites `relational_aggression` in `DEFAULT_RESEARCH_KEYS`) | Done (`1bc4dcb`, `4aeedb5`) |
| **T-002** | `ZeroDivisionError` & Wald CI (`BUG-002`, `BUG-003`) | P0 | **RESOLVED** | Low (Wald CI vs Wilson for rare `p`; `BUG-012` even median not in T-002 scope) | Done (`7c528e7`); move `BUG-012` to `T-009`/Phase 2 |
| **T-003** | Privacy Anonymization (`BUG-008`) | P0 | **PARTIALLY RESOLVED** | Medium (4-format sender anonymization works, but body PII not scrubbed and temp file written unencrypted) | Keep current behavior; complete post-parse PII scrubbing after `T-005` |
| **T-004** | Modular Package Layout & Retire Obsolete Scripts | P1 | **RESOLVED** | Low (`cli/basic_cli.py` and `RelationshipClassifier._compute_metrics` still duplicate stats) | Done (`b522c3a`–`ac0e5e8`) |
| **T-005** | Normalized `Message` Model & Hardened Parser (`BUG-014`) | P1 | **STILL VALID** | **High** (silent line drops, fails on AM/PM, US dates, Unicode marks, colons in names) | **Execute next** (critical-path blocker) |
| **T-006** | Conversation Turn & Episode Segmentation (`BUG-004`) | P1 | **STILL VALID** | **High** (initiation metric counts every turn switch, invalidating balance %) | Execute after `T-005` |
| **T-007** | Emotion Timeline Denominators & Trend (`BUG-005`) | P1 | **STILL VALID** | Medium (incompatible overall vs per-sender denominators; first/last month trend) | Execute in Phase 2 |
| **T-008** | Evidence Retrieval & Traceability Layer | P1 | **STILL VALID** | Medium (no message-ID traceability for metrics/insights) | Execute after `T-005` & `T-006` |
| **T-009** | Report & CLI Bug Fixes (`BUG-006`, `007`, `009`, `010`, `011`, `013` + `012`) | P1 | **STILL VALID** | Medium (`File Sumber` prints timestamp; `--lang en` ignored; DOCX drops tables; privacy JSON drops findings; multi-file `-o` overwrites) | Execute in parallel or immediately around `T-005` |
| **T-010** | General vs. Personal Reflection Modes | P2 | **STILL VALID** | Medium (assumes romantic/situationship framing) | Defer until `T-006` & `T-008` |
| **T-011** | Opt-In Contextual AI Interpretation | P2 | **STILL VALID** | High if rushed without privacy/evidence gates | Defer until `T-003` (body PII), `T-008`, `T-010` |
| **T-012** | HTML Report Export & Visualizations | P2 | **STILL VALID** | Low (`TOOL_DOCUMENTATION.txt` no longer falsely claims HTML exists) | Defer to Phase 3 |
| **T-013** | Extensible Platform Adapters (Telegram/Signal) | P3 | **STILL VALID** | Low (`SKILL.md` still mentions Signal/Telegram) | Defer until `T-005` |
| **T-014** | Static Analysis, CI & Coverage Gates | P3 | **STILL VALID** | Low | Defer to Phase 3/4 |

---

## 5. Evidence for Resolved & Unresolved Issues

- **Resolved (`T-001`, `T-002`, `T-004`):** Verified by `42 passed in 2.33s` in `tests/test_{models,parser,privacy,metrics,reporting,cli}.py`, PEP 517 metadata build, and 5 archived scripts in `archive/` with matching SHA-256 hashes.
- **Unresolved Bugs Verified in Current Modular Code:**
  - `BUG-004` (turn-switch initiation): `chat_analyzer/analysis/analyzer.py:46`
  - `BUG-005` (emotion denominator & first/last month trend): `chat_analyzer/analysis/analyzer.py:410, 418, 431-433`
  - `BUG-006` (`File Sumber` extracts timestamp): `chat_analyzer/reporting/markdown.py:57`
  - `BUG-007` (`--lang en` ignored): `chat_analyzer/reporting/markdown.py:30`
  - `BUG-009` (multi-file `-o file.md` overwrites): `chat_analyzer/cli/main.py:153-155`
  - `BUG-010` (v1 multi-file `filepath` loop): `chat_analyzer/cli/basic_cli.py`
  - `BUG-011` (DOCX drops tables/blockquotes): `chat_analyzer/reporting/docx.py`
  - `BUG-012` (even-length median `sorted(times)[len(times)//2]`): `chat_analyzer/analysis/analyzer.py:89`
  - `BUG-013` (privacy JSON `'analyses': [r.name for r in results]`): `chat_analyzer/cli/privacy_cli.py:140`
  - `BUG-014` (parser drops leading lines, fails AM/PM, US dates, Unicode marks): `chat_analyzer/parsers/text_parser.py`

---

## 6. Newly Observed Issues

1. **Documentation Inconsistency:** `chat_analyzer/SKILL.md` (untouched in Stage 4) still references Signal/Telegram support and `chat_analyzer_enhanced.py` without `python -m chat_analyzer`.
2. **Test Coverage Gaps:** `analyze_balance`, `analyze_response_time`, `analyze_questions`, `analyze_repetition`, `analyze_after_read`, `analyze_emotion_timeline`, and `RelationshipClassifier` lack dedicated unit tests; `BUG-009` and `BUG-013` are untested.
3. **Technical Debt (Intentional Deferrals):** `RelationshipClassifier._compute_metrics()` duplicates `ChatAnalyzer._compute_sender_stats()`, and `cli/basic_cli.py` duplicates v1 logic.
4. **Repository Hygiene:** Phase 1B audit/proposal docs (`docs/phase1b/{08,10,11,12,13,14,16}_*.md`) are untracked in Git.

---

## 7. Prioritized Remaining Work (Ranked)

1. **Rank 1 — `T-005`: Normalized Message Model & Hardened Parser (`BUG-014`)** — Unblocks `T-006`, `T-008`, `T-013`, and post-parse PII scrubbing. Highest architectural leverage.
2. **Rank 2 — `T-009` + `BUG-012`: Reporting & CLI Bug Fixes (`BUG-006`, `009`, `010`, `011`, `012`, `013`, + `SKILL.md` sync; `--lang en` i18n scoped cleanly)** — High user-facing impact, zero blockers.
3. **Rank 3 — `T-006`: Conversation Turn & Episode Segmentation (`BUG-004`)** — Fixes the core initiation metric defect; blocked on `T-005`.
4. **Rank 4 — `T-007`: Emotion Timeline Fix (`BUG-005`)** — Fixes sentiment denominators, word boundaries, and full-series trend.
5. **Rank 5 — `T-008`: Evidence Retrieval & Traceability Layer** — Blocked on `T-005` & `T-006`.
6. **Rank 6–10 — `T-010` (Modes) -> `T-011` (Opt-in AI) -> `T-012` (HTML) -> `T-013` (Adapters) -> `T-014` (CI/Linting).**

---

## 8. Dependency Analysis

```text
T-005 (NormalizedMessage + Hardened Parser)
  ├──► T-006 (Turn & Episode Engine) ──► T-008 (Evidence Retrieval) ──► T-010 (Modes) ──► T-011 (Opt-in AI)
  └──► T-013 (Telegram/Signal Adapters)
T-009 (Report/CLI Fixes) ──► T-012 (HTML Export)
T-007 (Emotion Timeline) — independent of T-006, cleaner after T-005
```

**Should NOT start yet:** `T-006`, `T-008`, `T-010`, `T-011`, `T-013` (all depend on `T-005`).

---

## 9. Recommended Next Task

**Task:** **T-005 — Normalized Message Data Model & Hardened WhatsApp Parser (`BUG-014`)**

- **Objective:** Replace brittle silent-drop parsing with a normalized `Message` model (preserving message types & line numbers) and a hardened WhatsApp/generic parser supporting 12h AM/PM, `DD/MM` vs `MM/DD`, Unicode directional marks (`\u200e`, `\u202f`), ID/EN system/media indicators, and explicit parse diagnostics (`ParseReport`).
- **Scope:** `chat_analyzer/models.py`, `chat_analyzer/parsers/text_parser.py`, `chat_analyzer/parsers/__init__.py`, `tests/test_parser.py`, `tests/test_models.py` (preserving backward-compatible attributes on `Message` for existing `ChatAnalyzer` & `ReportGenerator`).
- **Explicit Exclusions:** No Turn/Episode segmentation (`T-006`), no metric formula changes (`T-007`), no Telegram/Signal adapters (`T-013`), no AI integration (`T-011`).
- **Acceptance Criteria:**
  1. Parses iOS/Android 12h AM/PM, 24h, 2-digit/4-digit year, and Unicode-marked exports without silent drops.
  2. Emits explicit `ParseReport` (`total_lines`, `parsed_messages`, `system_messages`, `media_messages`, `unparsed_lines`).
  3. Existing 42 tests continue to pass + new parser edge-case tests pass.
- **Required Tests:** Fixtures for iOS `[DD/MM/YY, HH:MM:SS AM/PM]`, Android `MM/DD/YY, HH:MM -`, Unicode `\u200e`/`\u202f`, Indonesian & English media/system messages, colons in sender names, and leading unparsed lines.
- **Risks:** Changing `Message` fields/filtering of system/media messages could alter downstream counts if `ChatAnalyzer` does not filter `message_type == TEXT` by default (mitigated by keeping default `parse_file()` return compatible or filtering non-text messages cleanly).
- **Independent Audit Needed:** **Yes** (verifies zero silent data loss and backward compatibility with all existing metrics).

---

## 10. Explicitly Deferred Work

- `T-010` (General/Personal Modes), `T-011` (Opt-in AI Interpretation), `T-012` (HTML Export), `T-013` (Platform Adapters), `T-014` (CI/Linting) — all deferred until Phase 2 core parser/conversation/evidence layers are complete.

---

## 11. Limitations & Unresolved Questions

1. Should `T-009` (quick reporting/CLI fixes) be executed right before or right after `T-005`?
2. For ambiguous `01/02/2024` dates, should `ChatParser` default to `DD/MM` (Indonesian locale) with an explicit `--date-format {auto,dmy,mdy}` CLI flag?
3. Should the untracked Phase 1B audit/proposal docs (`docs/phase1b/{08,10,11,12,13,14,16}_*.md`) be committed in a docs hygiene commit before Phase 2 begins?
