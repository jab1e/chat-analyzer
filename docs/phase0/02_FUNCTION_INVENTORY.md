# 02 — FUNCTION INVENTORY

Source inventory of all significant modules, classes, and functions in `C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer`.

---

## Module 1: `chat_analyzer_enhanced.py` (Primary Entry Point, 1960 lines)

| Symbol | Responsibility | Inputs | Outputs | Dependencies | Status | Evidence |
|---|---|---|---|---|---|---|
| `Message` | Dataclass for a single parsed message | `timestamp`, `sender`, `content`, `raw_line`, `is_question`, `word_count`, `char_count` | `Message` instance | `dataclasses`, `datetime` | Working | `chat_analyzer_enhanced.py:47-56` |
| `AnalysisResult` | Dataclass for one analysis dimension | `name`, `description`, `findings`, `insight`, `recommendation`, `research_evidence` | `AnalysisResult` instance | `dataclasses` | Working | `chat_analyzer_enhanced.py:58-66` |
| `RelationshipStage` | Dataclass + `STAGE_LABELS` map for heuristic stage | `stage`, `confidence`, `evidence`, `description`, `communication_implications` | `RelationshipStage` instance | `dataclasses` | Working | `chat_analyzer_enhanced.py:68-87` |
| `ResearchEvidence` | Static dictionary of 8 peer-reviewed citations + formatter | `keys: List[str]` | `Dict[str, Dict]` | None | Working | `chat_analyzer_enhanced.py:89-151` |
| `DeepResearcher` | Queries `ResearchStack` for `--deep-research` mode | `finding_key`, `analysis_results: List[Dict]` | Evidence bundle `Dict` & Markdown summary `str` | `research_stack.ResearchStack`, `Domain`, `ResearchSource` | **Broken** (key mismatch in `name_to_keys`) | `chat_analyzer_enhanced.py:158-288` |
| `ChatParser.parse_file` | Auto-detects format from first 50 lines, parses messages, sorts by timestamp | `filepath: Path` | `List[Message]` | `re`, `datetime`, `Message` | **Partial** (4 formats, fragile regex/date) | `chat_analyzer_enhanced.py:314-402` |
| `ChatParser._is_system_message` | Filters 22 hardcoded English WhatsApp system/media strings | `sender: str`, `content: str` | `bool` | None | **Partial** (misses Indonesian/custom system msgs; false positives on user text) | `chat_analyzer_enhanced.py:404-414` |
| `ChatParser._is_question` | Heuristic question detection via `?$` and ID/EN interrogatives | `content: str` | `bool` | `re` | **Partial** (misses mid-message `?` or multiline questions) | `chat_analyzer_enhanced.py:416-426` |
| `RelationshipClassifier.classify` | Scores 7 heuristic relationship stages for 2-participant chats | `messages`, `participants` | `RelationshipStage` | `_compute_metrics`, `_score_stages`, `_get_implications` | **Partial** (heuristics unvalidated; `long_distance` unimplemented) | `chat_analyzer_enhanced.py:436-465` |
| `RelationshipClassifier._compute_metrics` | Recomputes stats independently of `ChatAnalyzer._compute_sender_stats` | `a: str`, `b: str` | `Dict` of 16 metrics | `re`, `self.messages` | **Partial** (duplicates logic; misses trailing double-text; hardcoded 3-pattern validation) | `chat_analyzer_enhanced.py:467-596` |
| `RelationshipClassifier._score_stages` | Rule-based additive scoring across stages | `metrics: Dict` | `Dict[str, float]` normalized | `defaultdict` | **Partial** (arbitrary thresholds, `long_distance` dead) | `chat_analyzer_enhanced.py:598-681` |
| `ChatAnalyzer._compute_sender_stats` | Aggregates per-sender counts, response times (`<=1440m`), initiations | `self.messages` | `Dict[str, Dict]` | `defaultdict` | **Partial** (counts every turn switch as initiation) | `chat_analyzer_enhanced.py:739-770` |
| `ChatAnalyzer.analyze_balance` | Initiation percentage per sender | `self.sender_stats` | `AnalysisResult` | `ResearchEvidence` | Working (subject to initiation def) | `chat_analyzer_enhanced.py:772-800` |
| `ChatAnalyzer.analyze_response_time` | Mean, median, 95% normal CI of response times | `self.sender_stats` | `AnalysisResult` | `ResearchEvidence` | **Partial** (even-length median off by 1; skewed normal CI) | `chat_analyzer_enhanced.py:802-843` |
| `ChatAnalyzer.analyze_message_length` | Avg words & chars per message; word ratio | `self.sender_stats` | `AnalysisResult` | `ResearchEvidence` | **Partial** (ZeroDivisionError if `ratio == 0` when `avg_words == 0`) | `chat_analyzer_enhanced.py:845-878` |
| `ChatAnalyzer.analyze_questions` | Questions asked & answered within 24h by next other-sender msg | `self.messages`, `self.sender_stats` | `AnalysisResult` | `defaultdict`, `ResearchEvidence` | **Partial** (looks ahead max 10 msgs; assumes any reply answers) | `chat_analyzer_enhanced.py:880-927` |
| `ChatAnalyzer.analyze_repetition` | Substring `.count()` across 9 hardcoded phrase categories | `self.messages`, `self.participants` | `AnalysisResult` | `ResearchEvidence` | **Partial** (substring overcounting) | `chat_analyzer_enhanced.py:929-969` |
| `ChatAnalyzer.analyze_validation_seeking` | Regex match across 6 validation patterns + CI | `self.messages`, `self.participants` | `AnalysisResult` | `re`, `ResearchEvidence` | **Partial** (name mismatch breaks ReportGenerator; wrong CI formula) | `chat_analyzer_enhanced.py:971-1016` |
| `ChatAnalyzer.analyze_after_read` | Consecutive same-sender msgs with all gaps `<30` min | `self.messages`, `self.participants` | `AnalysisResult` | `ResearchEvidence` | Working (heuristic; misnamed "after read") | `chat_analyzer_enhanced.py:1018-1078` |
| `ChatAnalyzer.analyze_emotion_timeline` | Monthly positive/negative keyword & emoji counts | `self.messages` | `AnalysisResult` | `defaultdict`, `ResearchEvidence` | **Partial** (denominator mismatch: total msgs vs pos+neg) | `chat_analyzer_enhanced.py:1080-1156` |
| `ChatAnalyzer.analyze_relationship_stage` | Wraps `RelationshipClassifier.classify()` with disclaimers & CI | `self.relationship_classifier` | `AnalysisResult` | `RelationshipClassifier`, `ResearchEvidence` | **Broken** (name mismatch breaks ReportGenerator & `--no-stage`) | `chat_analyzer_enhanced.py:1158-1199` |
| `ChatAnalyzer.run_all` | Executes all 9 analyses in sequence | None | `List[AnalysisResult]` | All `analyze_*` methods | Working | `chat_analyzer_enhanced.py:1201-1212` |
| `ReportGenerator.generate` | Renders Markdown report with disclaimers, tables, insights, references | `evidence_bundle`, `deep_researcher` | `str` (Markdown) | `self.results`, `self.parser` | **Broken** (skips Stage & Validation tables; `--lang` ignored; header bug) | `chat_analyzer_enhanced.py:1223-1676` |
| `markdown_to_docx` | Converts Markdown string to `.docx` file | `markdown: str`, `out_path: Path` | File written to `out_path` | `python-docx`, `re` | **Partial** (drops Markdown tables & blockquotes into plain text) | `chat_analyzer_enhanced.py:1677-1778` |
| `main` | CLI entrypoint for enhanced analyzer | CLI `args` | `.docx`, `.md`, or `.json` files | `argparse`, `ChatParser`, `ChatAnalyzer`, `ReportGenerator`, `DeepResearcher` | **Broken** (`--no-stage` dead; multi-file `-o file.md` overwrites) | `chat_analyzer_enhanced.py:1779-1960` |

---

## Module 2: `chat_analyzer_privacy.py` (Privacy Wrapper CLI, 282 lines)

| Symbol | Responsibility | Inputs | Outputs | Dependencies | Status | Evidence |
|---|---|---|---|---|---|---|
| `PrivacyWrapper.anonymize` | Replaces sender names with `A, B, C...` in temp file | `self.original_file` | `Path` to `*_anon_<uuid>.txt` | `re`, `uuid` | **Partial** (only supports `[DD/MM/YYYY, HH:MM(:SS)]` format; skips other formats) | `chat_analyzer_privacy.py:47-94` |
| `PrivacyWrapper.cleanup` | Deletes only the created temp anon file | None | None | `Path.unlink` | Working | `chat_analyzer_privacy.py:96-107` |
| `PrivacyWrapper.restore_report` | Replaces `**A**` with `**RealName**` | `report: str` | `str` | `self.reverse_mapping` | **Partial** (misses table cells/insights without `**`) | `chat_analyzer_privacy.py:109-113` |
| `main` | CLI wrapper with interactive prompt if `--anonymize` omitted | CLI `args` | `.md`, optional `.json`, optional `.docx` | `chat_analyzer_enhanced.*`, `PrivacyWrapper` | **Partial** (JSON schema drops `analyses` details; `--no-stage` dead) | `chat_analyzer_privacy.py:120-282` |

---

## Module 3: `chat_analyzer.py` (Legacy v1 CLI, 885 lines)

| Symbol | Responsibility | Inputs | Outputs | Dependencies | Status | Evidence |
|---|---|---|---|---|---|---|
| `ChatParser` | v1 parser (3 formats: `whatsapp`, `whatsapp_alt`, `generic`) | `filepath: Path` | `List[Message]` | `re`, `datetime` | **Partial** (duplicated in `chat_analyzer_enhanced.py`) | `chat_analyzer.py:39-181` |
| `ChatAnalyzer` | v1 analyzer (8 analyses, no `RelationshipClassifier`) | `messages`, `participants` | `List[AnalysisResult]` | `defaultdict`, `re` | **Partial** (duplicated in `chat_analyzer_enhanced.py`) | `chat_analyzer.py:183-627` |
| `ReportGenerator` | v1 Markdown generator (simpler, no scientific disclaimers) | `results`, `parser`, `language` | `str` | None | **Partial** (`language` ignored; `file` header bug) | `chat_analyzer.py:629-790` |
| `main` | v1 CLI entrypoint | CLI `args` | `.md` + optional `.json` | `argparse` | **Partial** (`filepath` loop variable bug on line 852/855) | `chat_analyzer.py:792-885` |

---

## Module 4: `research_stack.py` (Curated Academic References, 1136 lines)

| Symbol | Responsibility | Inputs | Outputs | Dependencies | Status | Evidence |
|---|---|---|---|---|---|---|
| `Domain` | Enum of 10 research domains | N/A | Enum values | `enum.Enum` | Working | `research_stack.py:21-31` |
| `ResearchSource` | Dataclass for academic reference metadata | Metadata fields | `ResearchSource` / `dict` | `dataclasses` | Working | `research_stack.py:34-64` |
| `ResearchStack` | Holds 68 curated `ResearchSource` entries across 9 populated domains | `domain` / `key` | Filtered lists/sources | None | Working (verified: 68 sources, 9 domains) | `research_stack.py:67-1136` |

---

## Module 5: `test_chat_analyzer.py` & Utility Scripts

| File | Responsibility | Status | Evidence |
|---|---|---|---|
| `test_chat_analyzer.py` | 11 `unittest` cases covering `PrivacyWrapper`, 2 parser formats, `DOCX_AVAILABLE`, filename uniqueness, and a vacuous stage test | Working (11/11 pass, narrow scope) | `test_chat_analyzer.py:1-250` |
| `fix_crlf.py`, `fix_output.py`, `fix_strings2.py` | One-off dev patching scripts left in root | Obsolete clutter | Root directory |
| `markdown_to_docx.py`, `markdown_to_docx_v2.py` | Standalone DOCX converters superseded by `chat_analyzer_enhanced.markdown_to_docx` | Obsolete clutter | Root directory |
