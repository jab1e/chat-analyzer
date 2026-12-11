# 04 — BUG REGISTER

All issues are classified as **CONFIRMED** (directly verified in source code), **OBSERVED** (reproduced via execution), **INFERRED**, or **UNKNOWN**.

---

## BUG-001: `AnalysisResult.name` Mismatch Breaks Report Generation, `--no-stage`, `DeepResearcher`, and Tests
- **Status:** CONFIRMED & OBSERVED
- **Severity:** **Critical (P0)**
- **Evidence:**
  - `chat_analyzer_enhanced.py:1193` returns `name="Pola Komunikasi Relasional (Deskriptif, Heuristik)"`.
  - `chat_analyzer_enhanced.py:1010` returns `name="Kecenderungan Pencarian Validasi Emosional"` (currently `"Hitungan Frasa Pola Konfirmasi"` in `chat_analyzer/analysis/analyzer.py:716`).
  - `ReportGenerator.generate()` checks legacy `r.name == "Klasifikasi Status Hubungan"` (`1277, 1337, 1452, 1512`) and `r.name == "Mencari Validasi Emosional"` (`1411, 1541`).
  - `main()` (`1850`) and `chat_analyzer_privacy.py:207` check `r.name != "Klasifikasi Status Hubungan"`.
  - `test_chat_analyzer.py:238` checks `r.name == "Klasifikasi Status Hubungan"` and silently skips assertions when `None`.
  - `DeepResearcher.get_comprehensive_evidence()` (`231-242`) uses 6 outdated keys (`'Response Time'`, `'Pertanyaan'`, `'Repetisi & Validasi'`, `'Double Text'`, `'Klasifikasi Status Hubungan'`, etc.).
- **Impact:** Relationship stage and validation-seeking tables/summaries are omitted from reports; `--no-stage` is a no-op; `--deep-research` drops 6 of 9 analyses; `TestConfidenceScoreDisclaimers` passes vacuously.
- **Suggested Correction:** Use stable canonical `id`/`key` constants on `AnalysisResult` instead of matching display strings.

## BUG-002: `ZeroDivisionError` in `analyze_message_length` and Summary Table
- **Status:** CONFIRMED
- **Severity:** **High (P0)**
- **Evidence:** `chat_analyzer_enhanced.py:861-865` and `chat_analyzer.py:310-314, 751-753`.
  - When `findings[b]['avg_words'] == 0` (or `findings[a]['avg_words'] == 0`), `ratio = 0`. Then `elif ratio < 0.33:` executes `1/ratio`, raising `ZeroDivisionError`.
- **Impact:** Crash on chats where one participant sends only empty/media-only or zero-whitespace-word messages.
- **Suggested Correction:** Guard `if ratio > 0` before computing `1/ratio`.

## BUG-003: Invalid Confidence Interval Formula in `analyze_validation_seeking`
- **Status:** CONFIRMED
- **Severity:** **High (P0)**
- **Evidence:** `chat_analyzer_enhanced.py:997`: `round(1.96 * (count / max(len(sender_msgs), 1)) ** 0.5, 3)`.
- **Impact:** Computes `1.96 * sqrt(p)` instead of `1.96 * sqrt(p * (1 - p) / N)`. Produces wildly inflated intervals independent of sample size `N`.
- **Suggested Correction:** Use Wilson score interval or proper binomial SE `sqrt(p * (1 - p) / n)` with minimum `N` guard.

## BUG-004: Initiation Metric Counts Every Turn Switch as an Initiation
- **Status:** CONFIRMED
- **Severity:** **High (P0)**
- **Evidence:** `chat_analyzer_enhanced.py:758-768`, `chat_analyzer.py:211-225`.
- **Impact:** In any alternating back-and-forth conversation, both participants get nearly identical initiation counts, making "Keseimbangan Inisiasi" mathematically invalid as a measure of who starts conversations.
- **Suggested Correction:** Segment messages into conversation episodes using an inactivity threshold (e.g., 4–6 hours) and count only episode-opening messages.

## BUG-005: `EmotionTimeline` Denominator Mismatch & Naive First/Last Month Trend
- **Status:** CONFIRMED
- **Severity:** **Medium-High (P1)**
- **Evidence:** `chat_analyzer_enhanced.py:1105-1115` (`pos_ratio = data['pos'] / total` overall vs `sd['pos'] / (sd['pos'] + sd['neg'])` per sender) and `1125-1136` (compares only `timeline[0]` and `timeline[-1]`).
- **Impact:** Overall and per-sender ratios are on incompatible scales; trend is dictated by partial first/last months.
- **Suggested Correction:** Standardize denominator, use word-boundary matching, and compute trend over all months (e.g., slope).

## BUG-006: `ReportGenerator` Header `File Sumber` Extracts Timestamp Instead of Filename
- **Status:** CONFIRMED
- **Severity:** **Medium (P1)**
- **Evidence:** `chat_analyzer_enhanced.py:1242` and `chat_analyzer.py:641`:
  `self.parser.messages[0].raw_line.split(']')[0][1:]`
- **Impact:** Prints the first message's timestamp (e.g., `15/01/2024, 10:30:15`) or truncated string (for non-bracket formats) as `**File Sumber:**` instead of the actual filename.
- **Suggested Correction:** Pass `filepath.name` (or anonymized label) to `ReportGenerator`.

## BUG-007: `--lang en` Flag Is Ignored
- **Status:** CONFIRMED
- **Severity:** **Medium (P1)**
- **Evidence:** `chat_analyzer_enhanced.py:1218-1676, 1796`, `chat_analyzer.py:632-790, 806`. `self.language` is assigned in `__init__` and never referenced anywhere.
- **Impact:** `--lang en` still outputs Indonesian headings, insights, recommendations, and disclaimers.
- **Suggested Correction:** Either implement i18n string catalogs or document `--lang en` as unimplemented until v3.

## BUG-008: `PrivacyWrapper.anonymize()` Fails on 3 of 4 Supported Formats
- **Status:** CONFIRMED
- **Severity:** **High (P0)**
- **Evidence:** `chat_analyzer_privacy.py:53-55` only matches `^\[(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2}(?::\d{2})?)\]\s*([^:]+):\s*(.+)$`.
- **Impact:** Files in `whatsapp_alt`, `whatsapp_id`, or `generic` format pass through `--anonymize` with **zero names anonymized** while printing `✅ File sudah dinormalisasi`.
- **Suggested Correction:** Anonymize post-parse on normalized `Message.sender` objects rather than via a separate single-format regex pass.

## BUG-009: `chat_analyzer_enhanced.py` Multi-File `-o output.md` Overwrites Same File
- **Status:** CONFIRMED
- **Severity:** **Medium (P1)**
- **Evidence:** `chat_analyzer_enhanced.py:1904-1906`: if `args.output` has a suffix (e.g. `out.md`) and multiple files are passed, `base_name = out_path.stem` is reused for every input file in the loop (`1877-1955`), overwriting previous outputs.
- **Suggested Correction:** Reject file-path `-o` with multiple inputs or auto-suffix per input file.

## BUG-010: `chat_analyzer.py` Multi-File Output Uses Last `filepath.stem`
- **Status:** CONFIRMED
- **Severity:** **Medium (P1)**
- **Evidence:** `chat_analyzer.py:815` sets `filepath` in the parsing loop, and lines `852, 855, 866` reference `filepath` in the reporting loop after the first loop has finished, so every report uses the last file's `filepath`.
- **Suggested Correction:** Store `(results, chat_parser, filepath)` tuples (as done in `enhanced.py`).

## BUG-011: `markdown_to_docx()` Drops Markdown Tables and Blockquotes
- **Status:** CONFIRMED
- **Severity:** **Medium (P1)**
- **Evidence:** `chat_analyzer_enhanced.py:1703-1755`. No handler for `|` tables or `>` blockquotes; tables render as raw pipe-delimited paragraphs.
- **Impact:** Default `.docx` reports render all metric tables as raw `| Metrik | ... |` text.
- **Suggested Correction:** Parse Markdown tables into `doc.add_table()` and blockquotes into styled paragraphs.

## BUG-012: Median Off-by-One for Even Sample Sizes
- **Status:** CONFIRMED
- **Severity:** **Low (P2)**
- **Evidence:** `chat_analyzer_enhanced.py:808`: `sorted(times)[len(times)//2]`.
- **Impact:** Slight upward bias for even `N`.
- **Suggested Correction:** Use `statistics.median(times)`.

## BUG-013: `chat_analyzer_privacy.py` JSON Output Drops Analysis Findings
- **Status:** CONFIRMED
- **Severity:** **Medium (P1)**
- **Evidence:** `chat_analyzer_privacy.py:245`: `'analyses': [r.name for r in results]` instead of `[asdict(r) for r in results]`.
- **Impact:** `--json` via `chat_analyzer_privacy.py` exports only analysis names, not metrics.

## BUG-014: Silent Message Dropping on Unparseable Lines & 2-Digit Year / AM-PM / US Date Formats
- **Status:** CONFIRMED
- **Severity:** **High (P0)**
- **Evidence:** `chat_analyzer_enhanced.py:318-397`.
  - Lines before the first matched message are silently dropped (`if current_msg:` is `False`).
  - AM/PM timestamps, `MM/DD/YYYY` US dates, and Unicode RTL/LTR marks (`\u200e`, `\u202f`) fail regex or `strptime("%d/%m/%Y ...")` (potentially raising `ValueError` mid-file on US exports).
