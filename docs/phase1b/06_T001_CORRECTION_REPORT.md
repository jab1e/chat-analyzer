# 06 — T-001 CORRECTION REPORT

**Task:** T-001 Post-Implementation Corrections (C-001, C-002, C-003)  
**Baseline Commit:** `1bc4dcb`  
**Date:** 2026-11-22

---

## 1. Findings Addressed

1. **C-001 (`AnalysisKey.MESSAGE_LENGTH` evidence mapping):**
   - **Before:** Mapped to `'response_time_asymmetry'`, pulling in `Domain.GHOSTING_BREADCRUMBING`.
   - **After:** Added `'attachment_communication': [Domain.ATTACHMENT_COMMUNICATION]` to `DeepResearcher.get_evidence_for_finding()` and mapped `AnalysisKey.MESSAGE_LENGTH` to `'attachment_communication'`.
   - **Rationale:** `analyze_message_length()` measures average words/characters per message and cites `attachment_communication` (e.g., `morey_etal_2013` links reply length to attachment style), which is unrelated to ghosting/breadcrumbing.

2. **C-002 (`AnalysisKey.QUESTION_PATTERNS` evidence mapping):**
   - **Before:** Mapped to `'validation_seeking'` (and `analyze_questions()` cited `relational_aggression`).
   - **After:** Mapped `AnalysisKey.QUESTION_PATTERNS: None` in `key_to_finding_key` (neutral/no-evidence fallback).
   - **Rationale:** Inspection of `ResearchStack` `Domain.RELATIONAL_AGGRESSION` (`linder_etal_2002`, `werner_wilson_2005`, `pettee_etal_2017`) shows it covers post-conflict silent treatment, jealousy/monitoring, and digital control—not general question counts or 24-hour reply heuristics. Using a neutral no-evidence fallback avoids forcing an unrelated or judgmental domain.

3. **C-003 (Safe legacy fallback for empty keys):**
   - **Before:** `ReportGenerator.generate()` matched `r.key == AnalysisKey.*` directly, silently skipping metric tables and summary rows for legacy 5-argument `AnalysisResult(...)` objects with `key == ""`.
   - **After:** Added `ReportGenerator._LEGACY_NAME_TO_KEY` and `ReportGenerator._resolve_key(result)` in both `chat_analyzer_enhanced.py` and `chat_analyzer.py`. When `result.key` is non-empty (valid or unknown), `result.key` is returned with strict priority; only when `result.key == ""` does `_resolve_key` fall back to `_LEGACY_NAME_TO_KEY.get(result.name, "")`.

---

## 2. Tests Added & Results

- **Pre-fix run:** `python -m pytest chat_analyzer/test_chat_analyzer.py -v` -> **3 failed, 19 passed** (new tests for C-001, C-002, and C-003 empty-key dispatch failed as expected).
- **Added 5 tests in `TestT001Corrections`** (`chat_analyzer/test_chat_analyzer.py`):
  1. `test_c001_message_length_maps_to_attachment_communication`
  2. `test_c002_question_patterns_uses_neutral_no_evidence_fallback`
  3. `test_c003_legacy_five_arg_constructor_and_empty_key_report_dispatch`
  4. `test_c003_valid_key_takes_priority_over_display_name`
  5. `test_c003_unknown_non_empty_key_does_not_fallback_to_name`
- **Updated `test_e_deep_researcher_dispatches_all_keys`** to reflect the C-002 neutral fallback for `QUESTION_PATTERNS` while asserting all 8 evidence-mapped keys.
- **Post-fix run:** `python -m pytest chat_analyzer/test_chat_analyzer.py -v` -> **22 passed in 1.08s** (`0` failed, `0` skipped).

---

## 3. Files Changed

- `chat_analyzer/chat_analyzer_enhanced.py`
- `chat_analyzer/chat_analyzer.py`
- `chat_analyzer/test_chat_analyzer.py`
- `docs/phase1b/05_T001_POST_IMPLEMENTATION_AUDIT.md` (from read-only audit)
- `docs/phase1b/06_T001_CORRECTION_REPORT.md`

---

## 4. Remaining Limitations

- `analyze_questions()` still has `research_evidence=self.research.format_evidence(["relational_aggression"])` on its `AnalysisResult` constructor (left untouched as non-key-mapping behavior; can be revisited in Phase 2).
- `ReportGenerator` dispatch for the other 7 keys individually and `--no-timeline` CLI remain candidates for broader test expansion in later tasks.
