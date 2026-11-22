# 05 — TECHNICAL GAP ANALYSIS

Comparison of the verified current codebase (`C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer`) against the approved Chat Analyzer v3 product direction.

---

## 1. v3 Target Capability Matrix

| # | Target Capability | Current Status | Recommended Action | Rationale & Evidence | Dependencies |
|---|---|---|---|---|---|
| 1 | **Reliable parser architecture** | **PARTIAL** | **REFACTOR** | `ChatParser` (`chat_analyzer_enhanced.py:290-427`) supports 4 regexes, but fails on AM/PM, US `MM/DD/YYYY`, Unicode marks, and silently drops unmatched leading lines. | None (foundation) |
| 2 | **Normalized message data model** | **PARTIAL** | **REFACTOR** | `Message` (`47-56`) lacks `message_id`, `message_type` (text/media/system/deleted), `reply_to`, `is_edited`, `source_line_number`, `parse_confidence`. System/media messages are discarded instead of modeled. | #1 Parser |
| 3 | **Conversation turn detection** | **MISSING** | **BUILD** | Currently treats every `Message` independently; bursts of consecutive messages from the same sender are not grouped into turns. | #2 Data Model |
| 4 | **Conversation episode detection** | **MISSING** | **BUILD** | No session/episode segmentation by inactivity gap. Directly causes BUG-004 (every turn switch counted as an initiation). | #3 Turn Detection |
| 5 | **Correct response pairing** | **BROKEN** | **REPLACE** | Response time (`758-765`) pairs every `prev.sender != curr.sender` switch `<=1440` min; ignores bursts, unanswered messages, and episode boundaries. | #3 Turns, #4 Episodes |
| 6 | **Validated statistical metrics** | **BROKEN** | **FIX** | BUG-002 (`ZeroDivisionError`), BUG-003 (wrong binomial CI formula), BUG-005 (emotion denominator mismatch), BUG-012 (even median). | #3–#5 Conversation Engine |
| 7 | **Relationship pattern detection** | **PARTIAL** | **REFACTOR** | `RelationshipClassifier` (`429-727`) has good descriptive disclaimers & non-diagnostic labels, but duplicates metric computation, has arbitrary thresholds, and is broken in `ReportGenerator` (BUG-001). Also must support general (non-romantic) conversations for v3. | #6 Metrics Engine |
| 8 | **Personal self-reflection analysis** | **PARTIAL** | **REFACTOR** | `ReportGenerator` includes 6 static reflection questions (`1571-1581`) and pattern-specific recommendations, but they are hardcoded templates rather than tied to user-specific evidence. | #7 Patterns, #9 Evidence |
| 9 | **Evidence retrieval** | **PARTIAL** | **BUILD** | `analyze_validation_seeking` (`990-991`) and `analyze_after_read` (`1035-1041`) store 3–5 truncated previews without message IDs or context windows; other metrics have zero message-level traceability. | #2 Data Model |
| 10 | **Contextual AI interpretation** | **MISSING** | **BUILD** | Zero LLM/AI integration exists; all insights are hardcoded `if/else` strings. Needs opt-in, privacy-gated AI layer consuming structured metrics + evidence IDs only. | #6, #7, #9, #12 Privacy |
| 11 | **Alternative explanations and uncertainty** | **PARTIAL** | **REFACTOR** | `ReportGenerator` (`1247-1264, 1646-1674`) has strong scientific/methodological caveats, and `1450-1492` lists brief possibilities, but per-finding alternative explanations and sample-size gating are missing. | #6, #10 |
| 12 | **Privacy and security** | **PARTIAL** | **REFACTOR** | Local-first by default (good), but `PrivacyWrapper` (`chat_analyzer_privacy.py:53-55`) only anonymizes 1 of 4 formats (BUG-008), leaves PII in message bodies, and writes unencrypted temp files to disk. | #1 Parser, #2 Model |
| 13 | **Reporting and visualization** | **BROKEN** | **REFACTOR** | `ReportGenerator` skips Stage & Validation sections (BUG-001), ignores `--lang en` (BUG-007), `markdown_to_docx` drops tables (BUG-011), and no HTML/charts exist. | #6–#11 |
| 14 | **Extensible platform adapters** | **MISSING** | **BUILD** | Only WhatsApp `.txt` variants and 1 generic ISO format are implemented despite `SKILL.md` mentioning Signal/Telegram. No adapter interface exists. | #1, #2 |
| 15 | **Testing and reproducibility** | **PARTIAL** | **REFACTOR** | 11 unit tests exist (`test_chat_analyzer.py`), all passing, but zero coverage of metrics math, parser edge cases, multiline/system messages, or report content; `TestConfidenceScoreDisclaimers` passes vacuously (BUG-001). | All |

---

## 2. Reusability Assessment

- **KEEP / REUSE WITH MINIMAL CHANGES:**
  - `research_stack.py` (`ResearchStack`, `Domain`, `ResearchSource`) — 68 curated peer-reviewed sources; clean dataclass design. Only `DeepResearcher.name_to_keys` needs fixing.
  - Scientific disclaimers & non-diagnostic framing (`chat_analyzer_enhanced.py:1247-1264, 1646-1674`) — aligns closely with v3 Core Principles & Non-Goals.
  - `TestPrivacyAnnonimization` test patterns in `test_chat_analyzer.py` — good foundation to expand.
- **REFACTOR / CONSOLIDATE:**
  - `ChatParser`, `ChatAnalyzer`, `ReportGenerator`, `PrivacyWrapper` — eliminate duplication between `chat_analyzer.py` and `chat_analyzer_enhanced.py` and `RelationshipClassifier._compute_metrics`.
- **RETIRE / ARCHIVE:**
  - `chat_analyzer.py` (v1), `chat_analyzer_enhanced.py.backup`, `fix_crlf.py`, `fix_output.py`, `fix_strings2.py`, `markdown_to_docx.py`, `markdown_to_docx_v2.py`, outdated `TOOL_DOCUMENTATION.txt`.
