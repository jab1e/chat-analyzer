# 08 — ARCHITECTURE BASELINE

This document clearly separates the **CURRENT ARCHITECTURE** (observed in `C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer`) from the **PROPOSED V3 ARCHITECTURE** (target design for Phase 1+ implementation).

---

## 1. CURRENT ARCHITECTURE (As-Built)

The current system is a **monolithic script collection** with duplicated logic across three entrypoints and no package boundary or intermediate conversation model.

```text
[WhatsApp / Generic .txt]
         │
         ├──(optional)──► chat_analyzer_privacy.py (PrivacyWrapper)
         │                   └─ Regex pass (ONLY 1 of 4 formats!)
         │                   └─ Writes *_anon_<uuid>.txt to disk
         │
         ▼
chat_analyzer_enhanced.py (or legacy chat_analyzer.py)
  ├─ ChatParser.parse_file()
  │    └─ 4 regexes (3 in v1), discards system/media msgs
  │    └─ Returns flat List[Message]
  │
  ├─ ChatAnalyzer.run_all()
  │    ├─ _compute_sender_stats()  [flat turn-switch initiation + rt <=1440m]
  │    ├─ RelationshipClassifier._compute_metrics()  [DUPLICATES stats!]
  │    ├─ 9 analyze_* methods  [regex + keyword .count() + broken CI/ratios]
  │    └─ Returns List[AnalysisResult] (dispatched by fragile display .name)
  │
  ├─ DeepResearcher (optional --deep-research)
  │    └─ Queries research_stack.py (68 sources) via broken name_to_keys map
  │
  └─ ReportGenerator.generate() + markdown_to_docx()
       └─ Hardcoded Indonesian templates (ignores --lang en)
       └─ Skips Stage & Validation sections due to .name mismatch
       └─ Outputs .docx (tables unparsed) / .md / .json
```

### Key Structural Weaknesses of Current Architecture
1. **Flat Message List:** No `Turn` or `Episode` abstraction; every metric re-loops `self.messages` with ad-hoc rules.
2. **Duplicated Logic:** `chat_analyzer.py`, `chat_analyzer_enhanced.py`, and `RelationshipClassifier` reimplement parsing and stats independently.
3. **String-Coupled Dispatch:** `ReportGenerator`, CLI flags, `DeepResearcher`, and tests couple to mutable Indonesian display titles.
4. **Pre-Parse Anonymization:** `PrivacyWrapper` operates on raw text before parsing, causing format-coverage gaps.

---

## 2. PROPOSED V3 ARCHITECTURE (Target Migration Path)

The v3 architecture separates concerns into 11 cohesive layers, supporting both **personal reflection** and **general conversation analysis**, with **local-first** execution by default and **opt-in** external AI interpretation.

```text
1. PARSERS & PLATFORM ADAPTERS
   (BaseChatParser -> WhatsAppAdapter, GenericAdapter, [Future: Telegram/Signal])
   └─ Emits ParseReport (diagnostics, skipped lines) + raw records
         │
         ▼
2. NORMALIZED DATA MODELS
   (NormalizedMessage, Participant, MessageType, ConversationMetadata)
   └─ Preserves system/media/deleted types instead of silently dropping
         │
         ▼
11. PRIVACY & SECURITY BOUNDARY (Applied post-parse, before analysis/AI)
   (Pseudonymizer: A/B/C; PII Scrubber: phones/emails/URLs; Consent Gate)
         │
         ▼
3. CONVERSATION ENGINE
   (TurnBuilder -> EpisodeSegmenter by configurable inactivity gap)
   └─ Produces Turns & Episodes
         │
         ├──► 4. DETERMINISTIC METRICS ENGINE
         │       (Initiations per episode, turn-paired response times,
         │        Wilson CIs, medians, volume/length, question-reply rates)
         │
         ├──► 5. RULE-BASED PATTERN ENGINE
         │       (Burst/double-texting, validation-seeking, repetition,
         │        asymmetry flags — parameterized for General vs Personal mode)
         │
         └──► 6. NLP ANALYSIS LAYER (Local)
                 (Word-boundary lexicons, negation-aware sentiment,
                  optional local embedding/topic helpers)
                         │
                         ▼
         7. EVIDENCE RETRIEVAL LAYER
            (Links every metric/pattern to NormalizedMessage IDs + context windows)
                         │
                         ▼
         8. AI INTERPRETATION ENGINE (Optional, Explicit User Consent Required)
            (Consumes ONLY structured metrics + anonymized evidence snippets;
             enforces Non-Goals: no diagnoses, no love scores, mandatory alternatives)
                         │
                         ▼
         9. REFLECTION ENGINE
            (Generates evidence-grounded, non-judgmental reflection prompts
             & alternative explanations; mode-aware: Personal vs General)
                         │
                         ▼
         10. REPORTING LAYER
            (i18n ID/EN; JSON schema v3, Markdown, native-table DOCX, offline HTML)
```

### Migration Strategy (Phase 0 → Phase 1+)
- **Phase 1 (Stabilization):** Fix P0 bugs (`T-001`..`T-003`) and consolidate into the modular `chat_analyzer/` package (`T-004`).
- **Phase 2 (Core Engine):** Build hardened parser (`T-005`), Conversation Engine (`T-006`), validated metrics (`T-007`), Evidence Retrieval (`T-008`), and fixed reporting (`T-009`).
- **Phase 3 (Hybrid Intelligence & Modes):** Add General vs Personal modes (`T-010`), consent-gated AI Interpretation (`T-011`), and HTML/visualizations (`T-012`).
- **Phase 4 (Expansion):** Additional platform adapters (`T-013`) and CI/linting (`T-014`).
