# 02 — T-001 TEST REPORT

## 1. Baseline Test Results (Pre-Edit)

- **Command:** `python -m pytest chat_analyzer/test_chat_analyzer.py -v`
- **Result:** `11 passed in 1.09s`
- **Baseline Caveat:** `TestConfidenceScoreDisclaimers.test_confidence_presented_as_heuristic` passed vacuously (`stage_result` was `None` because it queried `"Klasifikasi Status Hubungan"`).

## 2. New & Fixed Regression Tests

Updated `TestConfidenceScoreDisclaimers` (non-vacuous assertions on `AnalysisKey.RELATIONSHIP_STAGE`, `heuristic_confidence`, `limitations`, and heuristic disclaimer) and added `TestAnalysisResultKeys` (Tests A, B+G, C, D, E, H) in `chat_analyzer/test_chat_analyzer.py`:

- `test_a_stable_keys_exist_and_unique`: Verifies all 9 results have non-empty unique keys.
- `test_b_and_g_display_names_preserved_in_results_and_report`: Verifies original display names are unchanged and appear in generated Markdown reports.
- `test_c_report_dispatch_uses_key_not_display_name`: Verifies Stage & Validation tables render in `ReportGenerator.generate()` even when `.name` is mutated.
- `test_d_cli_no_stage_filtering`: Verifies `--no-stage` CLI excludes `relationship_stage` via subprocess JSON output.
- `test_e_deep_researcher_dispatches_all_keys`: Verifies `DeepResearcher.get_comprehensive_evidence()` maps all 9 results.
- `test_h_unknown_key_handled_safely`: Verifies unknown keys do not crash `ReportGenerator` or mis-map in `DeepResearcher`.

## 3. Final Test Results (Post-Edit)

- **Command:** `python -m pytest chat_analyzer/test_chat_analyzer.py -v`
- **Result:** `17 passed in 1.74s` (`0` failed, `0` skipped).
