# 01 — T-001 IMPLEMENTATION REPORT

**Task:** T-001 — Unified `AnalysisResult` Keys (BUG-001)  
**Date:** 2026-11-22  

---

## 1. Problem Summary & Root Cause

`AnalysisResult` previously used `.name` as both a human-readable Indonesian display title and a machine-readable dispatch key. When display titles were updated to `"Pola Komunikasi Relasional (Deskriptif, Heuristik)"` and `"Kecenderungan Pencarian Validasi Emosional"` (now `"Hitungan Frasa Pola Konfirmasi"`), downstream consumers (`ReportGenerator.generate()`, `--no-stage`, `DeepResearcher.get_comprehensive_evidence()`, and `TestConfidenceScoreDisclaimers`) continued comparing against legacy strings (`"Klasifikasi Status Hubungan"`, `"Mencari Validasi Emosional"`, etc.), silently skipping report sections, disabling `--no-stage`, dropping 6 of 9 deep-research mappings, and making `TestConfidenceScoreDisclaimers` pass vacuously.

---

## 2. Design Decision for Stable Keys

- Added a lightweight `AnalysisKey` class with 9 explicit string constants (`relationship_stage`, `initiation_balance`, `response_time`, `message_length`, `question_patterns`, `repetition_patterns`, `validation_seeking`, `double_text`, `emotion_timeline`) in `chat_analyzer_enhanced.py` (with a matching fallback in `chat_analyzer.py` for standalone execution).
- Added `key: str = ""` as a defaulted trailing field on `AnalysisResult` so positional and keyword callers remain backward-compatible.
- Preserved all existing `.name` display strings verbatim.

---

## 3. Files Modified

- `chat_analyzer/chat_analyzer_enhanced.py`
- `chat_analyzer/chat_analyzer_privacy.py`
- `chat_analyzer/chat_analyzer.py`
- `chat_analyzer/test_chat_analyzer.py`

---

## 4. Compatibility Considerations

- `AnalysisResult(name, description, findings, insight, recommendation)` continues to work without requiring `key` at construction time.
- JSON output via `asdict(r)` retains `name` and adds `key`.
- `DeepResearcher.get_comprehensive_evidence()` checks `result.get('key')` first and falls back to `name_to_keys` only when `key` is absent/empty; unknown keys are ignored safely without mis-mapping.
- `ReportGenerator.generate()` reads `pattern_label` / `heuristic_confidence` with fallback to `stage_label` / `confidence` for `RELATIONSHIP_STAGE`.
