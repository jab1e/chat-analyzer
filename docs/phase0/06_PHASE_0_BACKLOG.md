# 06 — PHASE 0 BACKLOG

Prioritized technical backlog for transitioning from the current baseline to Chat Analyzer v3.  
Priority levels: **P0** (critical correctness, data integrity, security), **P1** (essential analytical functionality), **P2** (product experience & advanced capabilities), **P3** (future expansion).

---

## P0 — Critical Correctness, Data Integrity & Security

### T-001: Unify `AnalysisResult` Identifiers and Fix Broken Report/CLI/Test Wiring
- **Priority:** P0
- **Problem Statement:** `analyze_relationship_stage()` and `analyze_validation_seeking()` changed display `.name` strings, breaking `ReportGenerator`, `--no-stage`, `DeepResearcher.get_comprehensive_evidence()`, and `test_chat_analyzer.py` (BUG-001).
- **Proposed Solution:** Add a stable `key: str` field to `AnalysisResult` (e.g., `relationship_stage`, `initiation_balance`, `validation_seeking`, etc.) and dispatch all report rendering, CLI filtering, and research mapping on `result.key`.
- **Affected Files:** `chat_analyzer_enhanced.py`, `chat_analyzer_privacy.py`, `test_chat_analyzer.py`.
- **Dependencies:** None.
- **Acceptance Criteria:** All 9 analysis sections render in MD/DOCX/JSON; `--no-stage` excludes the stage section; `--deep-research` maps all supported keys; `TestConfidenceScoreDisclaimers` asserts on non-None result.
- **Suggested Test Cases:** Run `run_all()` + `ReportGenerator.generate()` + `--no-stage` on `sample_chat.txt` and assert every section header and table appears/disappears as expected.
- **Complexity:** S | **Confidence:** High

### T-002: Fix `ZeroDivisionError`, Binomial CI Formula, and Median Calculation
- **Priority:** P0
- **Problem Statement:** `analyze_message_length` crashes when `avg_words == 0` (BUG-002); `analyze_validation_seeking` uses `1.96 * sqrt(p)` instead of `sqrt(p*(1-p)/N)` (BUG-003); `analyze_response_time` uses off-by-one even median (BUG-012).
- **Proposed Solution:** Guard `ratio > 0` before `1/ratio`; replace CI with Wilson score interval (or valid binomial SE); use `statistics.median()`.
- **Affected Files:** `chat_analyzer_enhanced.py`.
- **Dependencies:** None.
- **Acceptance Criteria:** Zero-word / emoji-only sender does not crash; CI shrinks with `1/sqrt(N)` and stays in `[0, 1]`; even-length median equals average of two middle values.
- **Suggested Test Cases:** Unit tests for `[0, 10]` word senders, `N=100` vs `N=10000` validation CI, and `[10, 20, 30, 40]` median == `25.0`.
- **Complexity:** S | **Confidence:** High

### T-003: Fix Post-Parse Anonymization Across All Supported Formats
- **Priority:** P0
- **Problem Statement:** `PrivacyWrapper.anonymize()` only matches `[DD/MM/YYYY, HH:MM(:SS)]` (BUG-008), leaving `whatsapp_alt`, `whatsapp_id`, and `generic` sender names un-anonymized.
- **Proposed Solution:** Perform anonymization on normalized `Message` objects after parsing (plus optional in-memory PII scrubbing for phone numbers/emails/mentions in content), eliminating the fragile pre-parse regex pass.
- **Affected Files:** `chat_analyzer_privacy.py`, `chat_analyzer_enhanced.py`.
- **Dependencies:** T-004 / T-005 (or interim fix on current parser).
- **Acceptance Criteria:** `--anonymize` replaces all sender names with `A, B, C...` across all supported formats; zero real names appear in stdout or un-restored reports.
- **Suggested Test Cases:** Anonymization tests for `whatsapp`, `whatsapp_alt`, `whatsapp_id`, and `generic` exports.
- **Complexity:** M | **Confidence:** High

---

## P1 — Essential Analytical & Architectural Functionality

### T-004: Modular Package Layout & Retire Obsolete Scripts
- **Priority:** P1
- **Problem Statement:** Code is duplicated across `chat_analyzer.py`, `chat_analyzer_enhanced.py`, and `RelationshipClassifier._compute_metrics`, alongside obsolete `fix_*.py` and `markdown_to_docx*.py` scripts.
- **Proposed Solution:** Establish a clean `chat_analyzer/` package (`parsers/`, `models/`, `conversation/`, `metrics/`, `patterns/`, `evidence/`, `reporting/`, `privacy/`, `cli.py`) with `pyproject.toml` and pinned dependencies.
- **Affected Files:** New package structure; archive/remove legacy duplicates after parity tests pass.
- **Dependencies:** T-001, T-002.
- **Acceptance Criteria:** Single source of truth for parser, models, metrics, and reporting; `pytest` runs cleanly from project root.
- **Suggested Test Cases:** Smoke CLI tests via `python -m chat_analyzer`.
- **Complexity:** L | **Confidence:** High

### T-005: Normalized `Message` Data Model & Hardened WhatsApp Parser
- **Priority:** P1
- **Problem Statement:** Current parser drops system/media/deleted messages, fails on AM/PM, US dates, Unicode directional marks, and colons in sender names (BUG-014).
- **Proposed Solution:** Introduce `NormalizedMessage` (`id`, `timestamp`, `sender`, `content`, `message_type`, `line_number`, `is_multiline`), normalize Unicode control chars (`\u200e`, `\u202f`), support 12h AM/PM and configurable/auto-detected `DD/MM` vs `MM/DD`, and record parse warnings/skipped-line counts explicitly.
- **Affected Files:** `parsers/`, `models/`.
- **Dependencies:** T-004.
- **Acceptance Criteria:** Parses Android/iOS, 12h/24h, ID/EN WhatsApp exports without silent data loss; reports parse diagnostics (`total_lines`, `parsed_messages`, `system_messages`, `unparsed_lines`).
- **Suggested Test Cases:** Fixture suite covering iOS `[DD/MM/YY, HH:MM:SS AM/PM]`, Android `MM/DD/YY, HH:MM -`, multiline, media omitted (EN & ID), and colons in sender names.
- **Complexity:** L | **Confidence:** High

### T-006: Conversation Turn & Episode Segmentation Engine
- **Priority:** P1
- **Problem Statement:** Initiation counts every turn switch (BUG-004), and response times pair across arbitrary gaps without episode context.
- **Proposed Solution:** Group consecutive same-sender messages into `Turn`s, and group `Turn`s into `Episode`s using a configurable inactivity gap (e.g., default 4 hours / 240 min). Compute true episode initiations and turn-to-turn response times.
- **Affected Files:** `conversation/`, `metrics/`.
- **Dependencies:** T-005.
- **Acceptance Criteria:** Back-and-forth chat within 1 session yields 1 initiation (not N/2); response time pairs `turn_n.end -> turn_{n+1}.start` within episode bounds.
- **Suggested Test Cases:** Synthetic 3-episode chat verifying exact initiation counts and response-time distributions.
- **Complexity:** M | **Confidence:** High

### T-007: Fix Emotion Timeline Denominators, Word Boundaries & Trend Calculation
- **Priority:** P1
- **Problem Statement:** Overall vs per-sender sentiment ratios use incompatible denominators, `.count()` causes substring false positives, and trend compares only first and last month (BUG-005).
- **Proposed Solution:** Use word-boundary regexes, consistent per-message sentiment rates, minimum monthly sample thresholds, and linear trend / Mann-Kendall across all qualifying months.
- **Affected Files:** `metrics/`, `nlp/`.
- **Dependencies:** T-005.
- **Acceptance Criteria:** Overall and per-sender ratios share identical definitions; `"goodbye"` does not match `"good"`; trend reflects full series.
- **Suggested Test Cases:** Multi-month fixture with partial boundary months and substring traps (`goodbye`, `lovely`, `tidak`).
- **Complexity:** M | **Confidence:** High

### T-008: Evidence Retrieval & Traceability Layer
- **Priority:** P1
- **Problem Statement:** Metrics lack source-message IDs and context windows, violating Principle #1 (Evidence-first).
- **Proposed Solution:** Attach `evidence_refs` (message IDs, timestamps, redacted/bounded snippets) to pattern detections, validation events, and episode highlights.
- **Affected Files:** `evidence/`, `models/`.
- **Dependencies:** T-005, T-006.
- **Acceptance Criteria:** Every reported pattern or red-flag insight links to verifiable message IDs and timestamps.
- **Suggested Test Cases:** Verify JSON output includes `evidence_refs` resolving to valid `NormalizedMessage.id`s.
- **Complexity:** M | **Confidence:** High

### T-009: Fix Report Output Bugs (`File Sumber`, `--lang en`, DOCX Tables, Multi-file `-o`, Privacy JSON)
- **Priority:** P1
- **Problem Statement:** BUG-006, BUG-007, BUG-009, BUG-010, BUG-011, BUG-013.
- **Proposed Solution:** Pass real source filename; implement EN/ID i18n strings; parse Markdown tables & blockquotes in `markdown_to_docx`; fix multi-file `-o` collision; export full `analyses` in privacy JSON.
- **Affected Files:** `reporting/`, `cli.py`.
- **Dependencies:** T-004.
- **Acceptance Criteria:** `--lang en` produces English report; DOCX renders native Word tables; multi-file output never overwrites; JSON schemas match across entrypoints.
- **Suggested Test Cases:** CLI integration tests for `--md`, `--docx`, `--json`, `--lang en`, and multi-file `-o`.
- **Complexity:** M | **Confidence:** High

---

## P2 — Product Experience & Advanced Capabilities

### T-010: General (Non-Romantic) Conversation Mode + Personal Reflection Mode
- **Priority:** P2
- **Problem Statement:** Current `RelationshipClassifier` and recommendations assume romantic/situationship context, excluding general conversation users (work, friends, family).
- **Proposed Solution:** Add `--mode {general,personal}` (defaulting to descriptive general communication dynamics; personal mode adds optional reflection prompts without clinical/romantic assumptions).
- **Affected Files:** `patterns/`, `reflection/`, `reporting/`.
- **Dependencies:** T-006, T-008.
- **Acceptance Criteria:** General mode produces neutral communication dynamics without dating/situationship framing.
- **Complexity:** L | **Confidence:** Medium

### T-011: Opt-In Contextual AI Interpretation & Alternative Explanations Engine
- **Priority:** P2
- **Problem Statement:** No AI interpretation exists; insights are static templates.
- **Proposed Solution:** Build an optional AI interpretation adapter that is **disabled by default** (local-first), requires explicit user consent flag, receives only anonymized/structured metrics + selected evidence snippets (never raw full exports by default), and enforces Non-Goals (no diagnoses, no love scores, mandatory alternative explanations).
- **Affected Files:** `interpretation/`, `privacy/`.
- **Dependencies:** T-003, T-008, T-010.
- **Acceptance Criteria:** Default run makes zero network calls; AI mode requires explicit opt-in and passes schema/guardrail validation.
- **Complexity:** XL | **Confidence:** Medium

### T-012: HTML Report Export & Visualizations
- **Priority:** P2
- **Problem Statement:** `TOOL_DOCUMENTATION.txt` claims HTML reports exist, but no HTML generator is implemented.
- **Proposed Solution:** Add self-contained offline HTML report generator with timeline/response-time charts.
- **Affected Files:** `reporting/`.
- **Dependencies:** T-009.
- **Complexity:** M | **Confidence:** High

---

## P3 — Future Expansion

### T-013: Extensible Platform Adapters (Telegram JSON, Signal, Instagram/Messenger)
- **Priority:** P3
- **Problem Statement:** `SKILL.md` mentions Signal and Telegram, but only WhatsApp `.txt` and generic ISO are implemented.
- **Proposed Solution:** Implement `BaseChatParser` adapter registry for Telegram Desktop JSON and Signal exports.
- **Affected Files:** `parsers/`.
- **Dependencies:** T-005.
- **Complexity:** M | **Confidence:** High

### T-014: Static Analysis, CI & Coverage Gates
- **Priority:** P3
- **Problem Statement:** No linter, type checker (`mypy`/`ruff`), or CI pipeline exists.
- **Proposed Solution:** Add `ruff`, `mypy`, and `pytest` configuration in `pyproject.toml`.
- **Dependencies:** T-004.
- **Complexity:** S | **Confidence:** High
