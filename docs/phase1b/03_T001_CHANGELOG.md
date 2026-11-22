# 03 — T-001 CHANGELOG

## Files Changed

- `chat_analyzer/chat_analyzer_enhanced.py`:
  - Added `AnalysisKey` class and `AnalysisResult.key: str = ""`.
  - Updated all 9 `ChatAnalyzer.analyze_*` constructors to set explicit `key` values.
  - Updated `DeepResearcher.get_comprehensive_evidence()` to dispatch on `key` (with legacy `name` fallback when `key` is empty).
  - Updated `ReportGenerator.generate()` (summary, metric tables, interpretations, quantitative summary) and `main()` (`--no-timeline`, `--no-stage`) to dispatch on `r.key`.
- `chat_analyzer/chat_analyzer_privacy.py`:
  - Imported `AnalysisKey` and updated `--no-timeline` / `--no-stage` filters to use `r.key`.
- `chat_analyzer/chat_analyzer.py`:
  - Added `AnalysisKey` import/fallback and `AnalysisResult.key: str = ""`.
  - Updated all 8 `ChatAnalyzer.analyze_*` constructors, `ReportGenerator.generate()`, and `--no-timeline` to use `r.key`.
- `chat_analyzer/test_chat_analyzer.py`:
  - Fixed `TestConfidenceScoreDisclaimers` (non-vacuous) and added `TestAnalysisResultKeys` (6 tests).

## Explicitly Excluded Work (Deferred to T-002+)

- No changes to CI formulas, `ZeroDivisionError` in message length, initiation counting, emotion denominators, or `PrivacyWrapper` format coverage.
